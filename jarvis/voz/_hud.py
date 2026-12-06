"""Ligação entre a voz (Windows) e a tela do Jarvis (Docker em localhost:8765).

- ESTADO.set(...) envia o estado para a tela (em segundo plano, ~15 vezes por segundo).
- monitor_mic() mede o volume do microfone  → a esfera reage quando você fala.
- ligar_saida()  mede o volume da fala do Jarvis → a esfera mexe junto com o áudio.
- Se o container não estiver de pé, sobe o mesmo servidor aqui mesmo (reserva).
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Envio interno por 127.0.0.1 ("localhost" no Windows tenta IPv6 primeiro e atrasa ~1 s por envio).
URL = os.environ.get("JARVIS_HUD_URL", "http://127.0.0.1:8765").rstrip("/")
TELA = os.environ.get("JARVIS_TELA_URL", "http://localhost:8765/")
TELE_SEG = float(os.environ.get("JARVIS_TELE_SEG", "3"))  # intervalo da telemetria da tela
ENVIO_SEG = float(os.environ.get("JARVIS_ENVIO_SEG", "0.16"))  # intervalo mínimo entre envios do estado
import _config  # noqa: E402

ESCRITORIO = _config.ESCRITORIO
NOMES = {
    "diretoria": "Diretoria", "atendimento-e-vendas": "Atendimento", "captacao": "Captação",
    "inteligencia-de-mercado": "Inteligência", "marketing": "Marketing",
    "trafego-pago": "Tráfego pago", "juridico-e-documentacao": "Jurídico",
    "financeiro": "Financeiro", "administracao-de-locacao": "Locação",
    "tecnologia": "Tecnologia", "avaliacao-de-imoveis": "Avaliação",
}


def contar_caixas() -> list[dict]:
    out = []
    try:
        for sala in sorted(ESCRITORIO.iterdir()):
            cx = sala / "caixa-de-entrada"
            if cx.is_dir():
                n = sum(1 for f in cx.iterdir() if f.is_file() and not f.name.startswith(".")
                        and not f.name.upper().startswith(("LEIA-ME", "README")))
                if n:
                    out.append({"sala": NOMES.get(sala.name, sala.name), "n": n})
    except OSError:
        pass
    return sorted(out, key=lambda c: -c["n"])


def ultimas_entregas(n: int = 8) -> list[dict]:
    """Arquivos mais recentes nas pastas entregas/ das salas (só nome, sala e data)."""
    itens = []
    try:
        for sala in ESCRITORIO.iterdir():
            pasta = sala / "entregas"
            if not pasta.is_dir():
                continue
            for f in pasta.iterdir():
                if f.is_file() and not f.name.startswith("."):
                    itens.append((f.stat().st_mtime, NOMES.get(sala.name, sala.name), f.stem))
    except OSError:
        pass
    itens.sort(reverse=True)
    return [{"sala": s, "nome": nome[:90], "quando": time.strftime("%d/%m %H:%M", time.localtime(t))}
            for t, s, nome in itens[:n]]


def resumo_escritorio() -> dict:
    """Salas, agentes e skills do escritório virtual (o mesmo que o Habblaud mostra), lido das pastas."""
    raiz = ESCRITORIO.parent
    salas = []
    total_ag = 0
    try:
        for sala in sorted(ESCRITORIO.iterdir()):
            if not sala.is_dir() or sala.name.startswith("."):
                continue
            ag = sorted(f.stem for f in (sala / ".claude" / "agents").glob("*.md"))
            total_ag += len(ag)
            cx = sala / "caixa-de-entrada"
            ent = sala / "entregas"
            salas.append({"sala": NOMES.get(sala.name, sala.name), "agentes": len(ag), "nomes": ag[:12],
                          "caixa": sum(1 for f in cx.iterdir() if f.is_file() and not f.name.upper().startswith(("LEIA-ME", "README"))) if cx.is_dir() else 0,
                          "entregas": sum(1 for f in ent.iterdir() if f.is_file()) if ent.is_dir() else 0})
    except OSError:
        pass
    ag_raiz = list((raiz / ".claude" / "agents").glob("*.md"))
    skills = set()
    for base in (ESCRITORIO,):  # só as skills das salas, como o Habblaud conta
        try:
            for f in base.rglob("SKILL.md"):
                skills.add(f.parent.name)
        except OSError:
            pass
    hoje = time.strftime("%Y-%m-%d")
    return {"salas": len(salas) + 1, "lista": salas, "agentes": total_ag + len(ag_raiz),
            "skills": len(skills), "skills_nomes": sorted(skills)[:40],
            "entregas_hoje": sum(1 for e in ultimas_entregas(200) if e.get("quando", "").startswith(time.strftime("%d/%m"))),
            "hora": time.strftime("%H:%M")}


def uso_claude() -> dict:
    """Estimativa LOCAL do uso do Claude Code (soma os tokens registrados nas conversas deste PC).
    Só lê o campo "usage" de cada resposta; o limite exato do plano só aparece em claude.ai."""
    import datetime as _dt

    base = Path.home() / ".claude" / "projects"
    agora = time.time()
    janela = agora - 5 * 3600
    hoje = _dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    semana = agora - 7 * 86400
    soma = {"5h": [0, 0], "hoje": [0, 0], "7d": [0, 0]}  # [mensagens, tokens]
    modelos: dict[str, int] = {}
    vistos = set()
    try:
        arquivos = [f for f in base.rglob("*.jsonl") if f.stat().st_mtime >= semana]
    except OSError:
        arquivos = []
    for f in arquivos:
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for linha in fh:
                    if '"usage"' not in linha or '"assistant"' not in linha:
                        continue
                    try:
                        d = json.loads(linha)
                        m = d.get("message") or {}
                        u = m.get("usage") or {}
                        mid = m.get("id") or d.get("uuid")
                        if mid in vistos:
                            continue
                        vistos.add(mid)
                        ts = _dt.datetime.fromisoformat(str(d.get("timestamp")).replace("Z", "+00:00")).timestamp()
                    except Exception:  # noqa: BLE001
                        continue
                    tok = (u.get("input_tokens") or 0) + (u.get("output_tokens") or 0) + \
                          (u.get("cache_creation_input_tokens") or 0)
                    for k, lim in (("5h", janela), ("hoje", hoje), ("7d", semana)):
                        if ts >= lim:
                            soma[k][0] += 1
                            soma[k][1] += tok
                    if ts >= hoje:
                        nome = str(m.get("model") or "?").replace("claude-", "")
                        modelos[nome] = modelos.get(nome, 0) + 1
        except OSError:
            continue
    return {k: {"msgs": v[0], "tokens": v[1]} for k, v in soma.items()} | {
        "modelos": dict(sorted(modelos.items(), key=lambda x: -x[1])[:4]), "hora": time.strftime("%H:%M")}


def dicas_maquina(tele: dict, procs: list[dict]) -> list[str]:
    dicas = []
    if tele.get("ram", 0) >= 85:
        pesado = next((p for p in procs if p["nome"].lower() not in ("python.exe", "claude.exe")), None)
        dicas.append(f"Memória em {tele['ram']}%: fechar {pesado['nome']} libera ~{pesado['gb']} GB" if pesado
                     else f"Memória em {tele['ram']}%: feche abas e programas parados")
    if tele.get("cpu", 0) >= 90:
        dicas.append("Processador no limite: evite abrir vídeos e muitas abas enquanto o Jarvis trabalha")
    if tele.get("disco_livre", 99) < 15:
        dicas.append(f"Só {tele['disco_livre']} GB livres no C: (limpeza recomendada)")
    if tele.get("bateria") is not None and tele["bateria"] < 25 and not tele.get("na_tomada"):
        dicas.append(f"Bateria em {tele['bateria']}%: ligue o carregador")
    return dicas or ["Tudo em ordem"]


# Notícias: Google Notícias (RSS público, sem chave). Só os termos de busca saem do computador.
NOTICIAS_PADRAO = ("Mercado imobiliário=mercado imobiliário;"
                   f"{_config.CIDADE} e região={_config.CIDADE};"
                   "Juros e financiamento=financiamento imobiliário juros;"
                   "Tecnologia e IA=inteligência artificial")


def categorias_noticias() -> list[tuple[str, str]]:
    cats = []
    for parte in os.environ.get("JARVIS_NOTICIAS", NOTICIAS_PADRAO).split(";"):
        if "=" in parte:
            nome, busca = parte.split("=", 1)
            cats.append((nome.strip(), busca.strip()))
    return cats


def buscar_noticias(busca: str, n: int = 6) -> list[dict]:
    import email.utils
    import urllib.parse
    import xml.etree.ElementTree as ET

    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(busca + " when:7d")
           + "&hl=pt-BR&gl=BR&ceid=BR:pt-419")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Jarvis HUD)"})
    with urllib.request.urlopen(req, timeout=12) as r:
        raiz = ET.fromstring(r.read())
    out = []
    for item in raiz.iter("item"):
        titulo = (item.findtext("title") or "").strip()
        fonte = (item.findtext("source") or "").strip()
        if fonte and titulo.endswith(" - " + fonte):
            titulo = titulo[: -len(fonte) - 3]
        quando = ""
        try:
            dt = email.utils.parsedate_to_datetime(item.findtext("pubDate") or "")
            quando = dt.astimezone().strftime("%d/%m %H:%M")
        except (TypeError, ValueError):
            pass
        link = item.findtext("link") or ""
        if titulo and link.startswith("https://"):
            out.append({"titulo": titulo[:160], "fonte": fonte[:40], "link": link, "quando": quando})
        if len(out) >= n:
            break
    return out


class Estado:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._d: dict = {"status": "aguardando", "nivel": 0.0, "saida": 0.0, "historico": []}
        self._dirty = threading.Event()
        self._started = False

    def set(self, **kw) -> None:
        with self._lock:
            self._d.update(kw)
        self._dirty.set()

    def registrar(self, quem: str, texto: str) -> None:
        """Histórico da conversa para o widget "Canal Jarvis" (últimas 30 falas)."""
        with self._lock:
            h = list(self._d.get("historico", []))
            h.append({"q": quem, "t": texto[:600], "h": time.strftime("%H:%M")})
            self._d["historico"] = h[-30:]
        self._dirty.set()

    def iniciar_dados(self) -> None:
        """Threads de telemetria (2 s) e notícias (20 min) para os widgets da tela."""
        def tele():
            import psutil

            ultimo = psutil.net_io_counters()
            t_ant = time.time()
            psutil.cpu_percent(None)
            ciclo = {"n": 0, "procs": []}
            while True:
                time.sleep(TELE_SEG)
                try:
                    agora = psutil.net_io_counters()
                    dt = max(0.5, time.time() - t_ant)
                    kbs = ((agora.bytes_recv - ultimo.bytes_recv) + (agora.bytes_sent - ultimo.bytes_sent)) / 1024 / dt
                    ultimo, t_ant = agora, time.time()
                    mem = psutil.virtual_memory()
                    dsk = psutil.disk_usage("C:\\")
                    t = {
                        "cpu": round(psutil.cpu_percent(None)), "ram": round(mem.percent),
                        "ram_usado": round(mem.used / 2**30, 1), "ram_total": round(mem.total / 2**30, 1),
                        "disco": round(dsk.percent), "disco_livre": round(dsk.free / 2**30),
                        "net_kbs": round(kbs), "hora": time.strftime("%H:%M:%S"),
                        "ligado_h": round((time.time() - psutil.boot_time()) / 3600, 1),
                    }
                    bat = psutil.sensors_battery()
                    if bat is not None:
                        t["bateria"], t["na_tomada"] = round(bat.percent), bool(bat.power_plugged)
                    ciclo["n"] += 1
                    if ciclo["n"] % 5 == 1:  # lista de processos a cada ~10 s (é a parte mais cara)
                        agrup: dict[str, float] = {}
                        for pr in psutil.process_iter(["name", "memory_info"]):
                            try:
                                agrup[pr.info["name"]] = agrup.get(pr.info["name"], 0) + pr.info["memory_info"].rss
                            except Exception:  # noqa: BLE001
                                pass
                        ciclo["procs"] = [{"nome": n, "gb": round(b / 2**30, 1)}
                                          for n, b in sorted(agrup.items(), key=lambda x: -x[1])[:6]]
                    t["procs"] = ciclo["procs"]
                    t["dicas"] = dicas_maquina(t, ciclo["procs"])
                    if ciclo["n"] % 15 == 1:  # dados da instalação para a tela (empresa, cidade, sistemas)
                        self.set(tele=t, cfg=_config.para_tela())
                    else:
                        self.set(tele=t)
                except Exception:  # noqa: BLE001
                    pass

        def noticias():
            while True:
                dados = {}
                for nome, busca in categorias_noticias():
                    try:
                        dados[nome] = buscar_noticias(busca)
                    except Exception:  # noqa: BLE001
                        dados[nome] = []
                if any(dados.values()):
                    self.set(noticias=dados, noticias_hora=time.strftime("%H:%M"))
                time.sleep(20 * 60)

        def escritorio_e_uso():
            volta = 0
            while True:
                volta += 1
                try:
                    self.set(escritorio=resumo_escritorio())
                except Exception:  # noqa: BLE001
                    pass
                if volta % 3 == 1:  # uso do Claude a cada 6 min (lê os registros do disco, ~8 s)
                    try:
                        self.set(uso_claude=uso_claude())
                    except Exception:  # noqa: BLE001
                        pass
                time.sleep(120)

        threading.Thread(target=tele, daemon=True, name="hud-tele").start()
        threading.Thread(target=escritorio_e_uso, daemon=True, name="hud-escritorio").start()
        threading.Thread(target=noticias, daemon=True, name="hud-noticias").start()

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self) -> None:
        last_beat = last_cx = 0.0
        while True:
            self._dirty.wait(timeout=2.0)
            self._dirty.clear()
            now = time.time()
            if now - last_cx > 60:
                last_cx = now
                cx, ent = contar_caixas(), ultimas_entregas()
                with self._lock:
                    self._d["caixas"] = cx
                    self._d["entregas"] = ent
            with self._lock:
                body = json.dumps(self._d).encode()
            try:
                req = urllib.request.Request(f"{URL}/estado", data=body, method="POST",
                                             headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=1).close()
                last_beat = now
            except Exception:
                if now - last_beat > 10:
                    time.sleep(1)
            time.sleep(ENVIO_SEG)  # no máximo ~6 envios/s (cada envio leva o estado inteiro)


ESTADO = Estado()


def _hud_ok() -> bool:
    try:
        return urllib.request.urlopen(f"{URL}/health", timeout=1.5).status == 200
    except Exception:
        return False


def pegar_comandos() -> list[str]:
    """Comandos digitados ou clicados na tela (barra de comandos), em ordem."""
    try:
        req = urllib.request.Request(f"{URL}/comando/pegar", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            itens = json.loads(r.read() or b"[]")
        return [str(t) for t in itens if str(t).strip()]
    except Exception:
        return []


SIM = {"sim", "pode", "permitir", "permito", "pode fazer", "autorizo", "ok", "sim pode", "aprovado", "pode sim"}
NAO = {"nao", "negar", "nego", "nao pode", "cancela", "cancelar", "para"}


SIM_VOZ = {"sim", "pode", "permitir", "permito", "permite", "autorizo", "autorizado", "ok", "okay",
           "aprovado", "aprovo", "manda", "vai", "faz", "faca", "claro", "positivo", "libera", "liberado"}
NAO_VOZ = {"nao", "negar", "nego", "nega", "cancela", "cancelar", "para", "pare", "negativo", "espera"}


def _normalizar(t: str) -> str:
    import unicodedata
    n = unicodedata.normalize("NFKD", t.lower())
    return " ".join("".join(c for c in n if c.isalnum() or c == " " and not unicodedata.combining(c)).split())


def resposta_sim_nao(t: str, falado: bool = False) -> bool | None:
    """True = sim, False = não, None = não é resposta de aprovação.
    falado=True aceita frases do Whisper como "Sim, pode fazer, Jarvis." ou "Não, cancela isso"."""
    n = _normalizar(t)
    if n in SIM:
        return True
    if n in NAO:
        return False
    if not falado or not n or len(n.split()) > 8:
        return None
    pal = n.split()
    if any(p in NAO_VOZ for p in pal[:3]):
        return False
    if pal[0] in SIM_VOZ or (pal[0] in ("jarvis", "chefe") and len(pal) > 1 and pal[1] in SIM_VOZ):
        return True
    return None


def decidir_primeira(ok: bool) -> bool:
    """Decide o primeiro pedido de aprovação pendente na tela. True se havia um."""
    try:
        with urllib.request.urlopen(f"{URL}/estado", timeout=2) as r:
            pend = json.loads(r.read()).get("aprovacoes") or []
        if not pend:
            return False
        req = urllib.request.Request(f"{URL}/aprovacao/decidir", method="POST",
                                     data=json.dumps({"id": pend[0]["id"], "ok": ok}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).close()
        return True
    except Exception:
        return False


def aprovar_por_texto(t: str) -> bool:
    """Se há um pedido de aprovação na tela e o usuário digitou "sim"/"não", decide por ele."""
    r = resposta_sim_nao(t)
    return r is not None and decidir_primeira(r)


def escutar_comandos(fila, especiais: dict | None = None) -> None:
    """Thread: a cada 0,3 s busca comandos da tela e coloca na fila.
    `especiais` ({"__mic_off__": função, ...}) roda na hora, sem passar pela fila."""
    especiais = especiais or {}

    def loop():
        while True:
            for t in pegar_comandos():
                if t in especiais:
                    especiais[t]()
                elif aprovar_por_texto(t):
                    pass  # respondeu ao pedido de aprovação da tela
                else:
                    fila.put(t)
            time.sleep(0.3)

    threading.Thread(target=loop, daemon=True, name="hud-comandos").start()


def iniciar(abrir: bool = True) -> str:
    """Garante a tela de pé (Docker; se não, local) e abre no navegador."""
    if not _hud_ok():
        # tenta subir o container (Docker Desktop já liga sozinho no Windows)
        try:
            subprocess.run(["docker", "compose", "-f", str(HERE / "docker-compose.yml"),
                            "up", "-d"], capture_output=True, timeout=60)
        except Exception:
            pass
        for _ in range(10):
            if _hud_ok():
                break
            time.sleep(0.5)
    if not _hud_ok():
        print("[tela] Docker indisponível: usando servidor local de reserva.")
        sys.path.insert(0, str(HERE))
        import hud_server

        srv = hud_server.serve("127.0.0.1", int(URL.rsplit(":", 1)[-1]))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    ESTADO.start()
    if abrir:
        abrir_tela(TELA)
    return TELA


def abrir_tela(url: str) -> None:
    for edge in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(edge):
            subprocess.Popen([edge, f"--app={url}", "--start-fullscreen"])
            return
    webbrowser.open(url)


def monitor_mic(device: int | None) -> None:
    """Volume do microfone → esfera reage à sua voz (só enquanto está ouvindo)."""
    def run():
        try:
            import numpy as np
            import sounddevice as sd

            def cb(data, *_):
                ESTADO.set(nivel=round(float(np.sqrt(np.mean(data * data))), 4))

            with sd.InputStream(samplerate=16000, channels=1, blocksize=1024,
                                device=device, callback=cb):
                while True:
                    time.sleep(1)
        except Exception as exc:
            print(f"[tela] sem nível do microfone: {exc}")
    threading.Thread(target=run, daemon=True).start()


def ligar_saida() -> None:
    """Substitui o play_wav do OpenJarvis por um que também manda o volume da fala para a tela."""
    import numpy as np
    import sounddevice as sd
    import soundfile as sf

    from openjarvis.speech import voice_io

    def _envelope(data, sr):
        mono = data if data.ndim == 1 else data.mean(axis=1)
        step = max(1, int(sr * 0.04))  # 40 ms
        n = len(mono) // step
        if n == 0:
            return []
        blocks = mono[: n * step].reshape(n, step)
        return np.sqrt((blocks ** 2).mean(axis=1)).tolist()

    def _anima(env, stop):
        t0 = time.time()
        while not stop.is_set():
            i = int((time.time() - t0) / 0.04)
            if i >= len(env):
                break
            ESTADO.set(saida=round(env[i], 4))
            time.sleep(0.04)
        ESTADO.set(saida=0.0)

    def play_wav(audio: bytes, sample_rate: int = 24000) -> None:
        try:
            data, sr = sf.read(io.BytesIO(audio), dtype="float32")
        except Exception:
            data = np.frombuffer(audio[: len(audio) // 2 * 2], dtype=np.int16).astype("float32") / 32768.0
            sr = sample_rate
        stop = threading.Event()
        th = threading.Thread(target=_anima, args=(_envelope(data, sr), stop), daemon=True)
        sd.play(data, sr)
        th.start()
        try:
            sd.wait()
        finally:
            stop.set()

    voice_io.play_wav = play_wav
