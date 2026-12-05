"""Visão do Jarvis: webcam, rostos (uniface, github.com/yakhyo/uniface) e fotos para o Claude reconhecer produtos.

- webcam_foto()        tira uma foto da webcam, salva em capturas/ e mostra na tela do Jarvis (hud/cam.jpg)
- reconhecer()         foto + rostos: quantos há e quem é (compara com os rostos cadastrados)
- cadastrar(nome)      guarda o rosto de alguém (só a "assinatura" numérica, nunca a foto) em voz/rostos/

Privacidade (LGPD: rosto é dado biométrico): tudo fica neste PC. Nenhuma foto ou assinatura sai daqui;
o cadastro só acontece por pedido do usuário e passa pelo cartão de aprovação. Apagar = apagar voz/rostos/<nome>.npy.
Modelos leves (CPU): RetinaFace MobileNet 0.25 (detecção) + ArcFace MobileNet (reconhecimento), baixados uma vez
do repositório oficial do uniface.
"""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
CAPTURAS = AQUI / "capturas"
ROSTOS = AQUI / "rostos"
CAM_JPG = AQUI / "hud" / "cam.jpg"
HUD = os.environ.get("JARVIS_HUD_URL", "http://127.0.0.1:8765").rstrip("/")
CAMERA = int(os.environ.get("JARVIS_CAMERA", "0"))
LIMIAR = float(os.environ.get("JARVIS_ROSTO_LIMIAR", "0.45"))  # similaridade mínima para dizer "é fulano"
CAPTURAS.mkdir(exist_ok=True)
ROSTOS.mkdir(exist_ok=True)

_lock = threading.Lock()
_carga = threading.Lock()  # só uma thread carrega o uniface por vez
_modelos: dict = {}
PORTA = int(os.environ.get("JARVIS_VISAO_PORTA", "8767"))


def _estado(**kw) -> None:
    try:
        req = urllib.request.Request(HUD + "/estado", data=json.dumps(kw).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).close()
    except Exception:  # noqa: BLE001
        pass


def _modelos_carregar():
    with _carga:
        return _modelos_carregar_()


def _modelos_carregar_():
    if not _modelos:
        os.environ.setdefault("TQDM_DISABLE", "1")
        from uniface import ArcFace, RetinaFace
        from uniface.constants import ArcFaceWeights, RetinaFaceWeights

        _modelos["det"] = RetinaFace(model_name=RetinaFaceWeights.MNET_025, confidence_threshold=0.6)
        _modelos["rec"] = ArcFace(model_name=ArcFaceWeights.MNET)
    return _modelos["det"], _modelos["rec"]


def preaquecer() -> None:
    """Carrega o uniface em segundo plano (a importação leva ~40 s nesta máquina; depois, a foto sai em ~6 s)."""
    def _f():
        try:
            import cv2  # noqa: F401
            _modelos_carregar()
        except Exception:  # noqa: BLE001
            pass
    threading.Thread(target=_f, daemon=True, name="visao-preaquecer").start()


# ---------- câmera ao vivo (só enquanto a peça Visão está aberta na tela; desliga ~6 s depois) ----------
_vivo = {"ate": 0.0, "quadro": None, "quando": 0.0, "pausa": 0.0, "t": None}


def ao_vivo() -> None:
    """A tela pediu imagem ao vivo: mantém a webcam ligada por mais 6 s."""
    _vivo["ate"] = time.time() + 6
    t = _vivo["t"]
    if t is None or not t.is_alive():
        _vivo["t"] = threading.Thread(target=_vivo_loop, daemon=True, name="visao-ao-vivo")
        _vivo["t"].start()


def _vivo_loop() -> None:
    import cv2

    with _lock:  # espera uma foto em andamento terminar
        cap = cv2.VideoCapture(CAMERA, cv2.CAP_DSHOW)
    try:
        if not cap.isOpened():
            _estado(cam_erro="não encontrei a webcam (ligada ou em uso por outro programa?)")
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        _estado(cam_erro="")
        ultimo_envio = 0.0
        while time.time() < _vivo["ate"]:
            ok, q = cap.read()
            if not ok:
                time.sleep(0.1)
                continue
            agora = time.time()
            _vivo["quadro"], _vivo["quando"] = q, agora
            # ~3 imagens por segundo para a tela (pausa depois de mostrar rostos marcados)
            if agora - ultimo_envio >= 0.33 and agora > _vivo["pausa"]:
                ultimo_envio = agora
                h, w = q.shape[:2]
                peq = cv2.resize(q, (960, int(h * 960 / w))) if w > 960 else q
                ok2, buf = cv2.imencode(".jpg", peq, [cv2.IMWRITE_JPEG_QUALITY, 65])
                if ok2:
                    tmp = CAM_JPG.with_suffix(".tmp")
                    tmp.write_bytes(buf.tobytes())
                    os.replace(tmp, CAM_JPG)
                    _estado(cam_vivo=agora)
    finally:
        cap.release()
        _vivo["quadro"] = None


def webcam_foto(mostrar: bool = True) -> tuple[Path, np.ndarray]:
    """Liga a webcam só pelo tempo da foto (a luz da câmera acende ~1 s) e desliga.
    Se a imagem ao vivo já está ligada, usa o quadro dela (não abre a câmera duas vezes)."""
    import cv2

    if _vivo["quadro"] is not None and time.time() - _vivo["quando"] < 1.5:
        img = _vivo["quadro"].copy()
        caminho = CAPTURAS / time.strftime("webcam-%Y%m%d-%H%M%S.jpg")
        cv2.imwrite(str(caminho), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        for velho in sorted(CAPTURAS.glob("webcam-*.jpg"))[:-10]:
            velho.unlink(missing_ok=True)
        if mostrar:
            _mostrar(img)
        return caminho, img

    with _lock:
        cap = cv2.VideoCapture(CAMERA, cv2.CAP_DSHOW)
        try:
            if not cap.isOpened():
                raise RuntimeError("não encontrei a webcam (ela está ligada ou em uso por outro programa?)")
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            img = None
            for _ in range(8):  # os primeiros quadros saem escuros (ajuste automático de luz)
                ok, quadro = cap.read()
                if ok:
                    img = quadro
                time.sleep(0.05)
        finally:
            cap.release()
    if img is None:
        raise RuntimeError("a webcam não devolveu imagem")
    caminho = CAPTURAS / time.strftime("webcam-%Y%m%d-%H%M%S.jpg")
    cv2.imwrite(str(caminho), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    for velho in sorted(CAPTURAS.glob("webcam-*.jpg"))[:-10]:  # guarda só as 10 últimas
        velho.unlink(missing_ok=True)
    if mostrar:
        _mostrar(img)
    return caminho, img


def _mostrar(img: np.ndarray, rotulos: list[tuple] | None = None) -> None:
    import cv2

    vis = img.copy()
    for (x1, y1, x2, y2), txt, cor in rotulos or []:
        cv2.rectangle(vis, (x1, y1), (x2, y2), cor, 2)
        cv2.putText(vis, txt, (x1, max(18, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, cor, 2)
    tmp = CAM_JPG.with_suffix(".tmp")
    ok, buf = cv2.imencode(".jpg", vis, [cv2.IMWRITE_JPEG_QUALITY, 70])
    if ok:
        _vivo["pausa"] = time.time() + 8  # deixa a foto (com os rostos marcados) na tela uns segundos
        tmp.write_bytes(buf.tobytes())
        os.replace(tmp, CAM_JPG)
        _estado(cam_print=time.time())


def _cadastrados() -> dict[str, np.ndarray]:
    return {p.stem: np.load(p) for p in ROSTOS.glob("*.npy")}


def _rostos(img: np.ndarray):
    det, rec = _modelos_carregar()
    faces = det.detect(img)
    saida = []
    for f in faces:
        emb = rec.get_normalized_embedding(img, f.landmarks).ravel()
        saida.append((f, emb))
    return saida


def reconhecer() -> dict:
    """Foto + quem está na frente da câmera."""
    caminho, img = webcam_foto(mostrar=False)
    gente = _cadastrados()
    pessoas, rotulos = [], []
    for f, emb in _rostos(img):
        nome, melhor = "desconhecido", 0.0
        for n, ref in gente.items():
            s = float(np.dot(emb, ref.ravel()))
            if s > melhor:
                nome, melhor = n, s
        if melhor < LIMIAR:
            nome = "desconhecido"
        x1, y1, x2, y2 = (int(v) for v in f.bbox[:4])
        pessoas.append({"nome": nome, "semelhanca": round(melhor, 2)})
        rotulos.append(((x1, y1, x2, y2), nome if nome != "desconhecido" else "?",
                        (0, 220, 120) if nome != "desconhecido" else (0, 170, 255)))
    _mostrar(img, rotulos)
    return {"foto": str(caminho), "rostos": len(pessoas), "pessoas": pessoas,
            "cadastrados": sorted(gente)}


def cadastrar(nome: str) -> str:
    nome = "".join(c for c in nome.strip().lower().replace(" ", "-") if c.isalnum() or c == "-")[:40]
    if not nome:
        return "Faltou o nome da pessoa."
    caminho, img = webcam_foto(mostrar=False)
    rs = _rostos(img)
    if len(rs) != 1:
        _mostrar(img)
        return (f"Preciso de exatamente um rosto na frente da câmera; vi {len(rs)}. "
                "Fique sozinho de frente para a webcam e peça de novo.")
    f, emb = rs[0]
    np.save(ROSTOS / f"{nome}.npy", emb.astype(np.float32))
    x1, y1, x2, y2 = (int(v) for v in f.bbox[:4])
    _mostrar(img, [((x1, y1, x2, y2), nome, (0, 220, 120))])
    caminho.unlink(missing_ok=True)  # do cadastro fica só a assinatura numérica, não a foto
    return f"Rosto de {nome} cadastrado neste PC (só a assinatura numérica, sem a foto)."


def frase_reconhecimento(r: dict) -> str:
    if r["rostos"] == 0:
        return "Não vejo ninguém na frente da câmera, chefe."
    nomes = [p["nome"] for p in r["pessoas"] if p["nome"] != "desconhecido"]
    estranhos = r["rostos"] - len(nomes)
    partes = []
    if nomes:
        partes.append("Estou vendo " + ", ".join(n.replace("-", " ").title() for n in nomes))
    if estranhos:
        partes.append(f"{estranhos} pessoa{'s' if estranhos > 1 else ''} que eu não conheço" if nomes
                      else f"Vejo {estranhos} pessoa{'s' if estranhos > 1 else ''}, mas não reconheço"
                      + ("" if r["cadastrados"] else ". Ainda não tenho ninguém cadastrado; diga 'cadastra meu rosto como' e o seu nome"))
    return (" e ".join(partes) + ".").replace("..", ".")


def servir() -> None:
    """Serviço local (127.0.0.1) para o servidor de ferramentas do Claude usar a MESMA visão já carregada
    no processo do Jarvis (carregar o uniface duas vezes pesa demais nesta máquina)."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # silencioso
            pass

        def do_POST(self):  # noqa: N802
            try:
                n = int(self.headers.get("Content-Length") or 0)
                d = json.loads(self.rfile.read(n) or b"{}") if 0 < n < 4096 else {}
                if self.path == "/ao_vivo":
                    ao_vivo()
                    r = {"ok": True}
                elif self.path == "/reconhecer":
                    r = reconhecer()
                elif self.path == "/cadastrar":
                    r = {"texto": cadastrar(str(d.get("nome", "")))}
                else:
                    self.send_response(404); self.end_headers(); return
                corpo, cod = json.dumps(r, ensure_ascii=False).encode(), 200
            except Exception as exc:  # noqa: BLE001
                corpo, cod = json.dumps({"erro": str(exc)[:300]}, ensure_ascii=False).encode(), 500
            self.send_response(cod)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(corpo)

    srv = ThreadingHTTPServer(("127.0.0.1", PORTA), H)
    threading.Thread(target=srv.serve_forever, daemon=True, name="visao-http").start()


def pedir(caminho: str, dados: dict | None = None, timeout: float = 180) -> dict:
    req = urllib.request.Request(f"http://127.0.0.1:{PORTA}{caminho}", data=json.dumps(dados or {}).encode(),
                                 method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


if __name__ == "__main__":
    print(json.dumps(reconhecer(), ensure_ascii=False, indent=1))
