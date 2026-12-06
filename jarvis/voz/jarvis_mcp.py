"""Servidor MCP do Jarvis (Jarvis Imobi) · o Claude Code do Jarvis inicia este arquivo sozinho.

Ferramentas:
  aprovar            portão de aprovação: toda ação com efeito (comando, edição, envio…) aparece
                     na tela do Jarvis com Permitir / Negar. Nada roda sem o clique do usuário.
  tela_capturar      tira um print da tela do computador (para o Claude "ver" o que está aberto)
  navegador_*        navegador próprio do Jarvis (Edge invisível, controlado pelo Claude e
                     mostrado ao vivo dentro da tela do Jarvis, onde também dá para clicar)
  lembrete           o Jarvis fala um aviso daqui a N minutos

Protocolo: MCP por stdio (JSON-RPC, uma mensagem por linha). Só biblioteca padrão + playwright/mss.
"""

from __future__ import annotations

import json
import os
import queue
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HUD = os.environ.get("JARVIS_HUD_URL", "http://127.0.0.1:8765").rstrip("/")
AQUI = Path(__file__).resolve().parent
CAPTURAS = AQUI / "capturas"
NAV_JPG = AQUI / "hud" / "nav.jpg"
LOG = AQUI / "capturas" / "jarvis_mcp.log"
CAPTURAS.mkdir(exist_ok=True)


def log(msg: str) -> None:
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except OSError:
        pass


def http(caminho: str, dados: dict | None = None, timeout: float = 3):
    req = urllib.request.Request(
        HUD + caminho, data=json.dumps(dados).encode() if dados is not None else None,
        method="POST" if dados is not None else "GET", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        corpo = r.read()
    return json.loads(corpo) if corpo else None


# ------------------------------------------------------------------ aprovação

_sempre: set[str] = set()  # ferramentas liberadas "sempre" pelo usuário nesta sessão


def detalhar(ferramenta: str, entrada: dict) -> str:
    e = entrada or {}
    if ferramenta in ("Bash", "PowerShell"):
        d = e.get("description") or ""
        return (d + "\n" if d else "") + "$ " + str(e.get("command", ""))
    if ferramenta == "Edit":
        return (f"Arquivo: {e.get('file_path')}\n— trocar:\n{str(e.get('old_string', ''))[:400]}"
                f"\n— por:\n{str(e.get('new_string', ''))[:400]}")
    if ferramenta == "Write":
        return f"Criar/sobrescrever: {e.get('file_path')}\n{str(e.get('content', ''))[:500]}"
    return json.dumps(e, ensure_ascii=False, indent=1)[:1400]


def aprovar(args: dict) -> dict:
    ferramenta = str(args.get("tool_name", ""))
    entrada = args.get("input") or {}
    if ferramenta in _sempre:
        return {"behavior": "allow", "updatedInput": entrada}
    pid = uuid.uuid4().hex[:12]
    detalhe = detalhar(ferramenta, entrada)
    log(f"pedido {pid} {ferramenta}: {detalhe[:200]!r}")
    try:
        http("/aprovacao", {"id": pid, "ferramenta": ferramenta, "detalhe": detalhe})
    except Exception as exc:  # noqa: BLE001
        return {"behavior": "deny", "message": f"Tela do Jarvis fora do ar; não consigo pedir aprovação ({exc})."}
    fim = time.time() + 600
    while time.time() < fim:
        time.sleep(0.5)
        try:
            r = http(f"/aprovacao/{pid}")
        except Exception:  # noqa: BLE001
            continue
        if r and r.get("decisao") == "sim":
            if r.get("sempre"):
                _sempre.add(ferramenta)
            log(f"aprovado {pid}")
            return {"behavior": "allow", "updatedInput": entrada}
        if r and r.get("decisao") == "nao":
            log(f"negado {pid}")
            return {"behavior": "deny", "message": "O usuário negou esta ação na tela do Jarvis. "
                                                   "Não tente de novo; explique o que faria e pergunte."}
    return {"behavior": "deny", "message": "Sem resposta do usuário em 10 minutos; ação cancelada."}


# ------------------------------------------------------------------ print da tela

def tela_capturar(_args: dict) -> str:
    import mss
    import mss.tools

    caminho = CAPTURAS / time.strftime("tela-%Y%m%d-%H%M%S.png")
    with getattr(mss, "MSS", mss.mss)() as m:
        mon = m.monitors[0]  # todos os monitores juntos
        img = m.grab(mon)
        mss.tools.to_png(img.rgb, img.size, output=str(caminho))
    # mantém só as 10 capturas mais recentes
    for velho in sorted(CAPTURAS.glob("tela-*.png"))[:-10]:
        velho.unlink(missing_ok=True)
    return f"Print salvo em {caminho} ({img.size[0]}x{img.size[1]}). Use a ferramenta Read nesse caminho para ver a imagem."


# ------------------------------------------------------------------ navegador do Jarvis

class Navegador:
    """Edge invisível (Playwright) numa thread própria, com VÁRIAS ABAS e perfil salvo em
    voz/perfil-navegador (os logins que o usuário fizer ficam guardados neste PC).
    A tela do Jarvis mostra cada aba ao vivo (hud/nav-<aba>.jpg) e pode abrir cada uma numa janela
    separada, para arrastar para outro monitor."""

    PERFIL = AQUI / "perfil-navegador"

    def __init__(self) -> None:
        self._fila: queue.Queue = queue.Queue()
        self._t = None
        self.abas: dict[str, object] = {}
        self.visto: dict[str, float] = {}  # aba -> última vez que a tela pediu a imagem
        self.ctx = None
        self.browser = None  # preenchido quando conectado ao navegador sempre ligado (CDP)
        self.vivo: dict[str, float] = {}  # aba -> última vez que a tela a mostrou AO VIVO (CDP direto, sem print)
        self._alvos: dict = {}  # página -> id do alvo CDP (a tela do Jarvis conecta direto nele)

    def _garantir(self) -> None:
        if self._t is None or not self._t.is_alive():
            self._t = threading.Thread(target=self._loop, daemon=True, name="navegador")
            self._t.start()

    def fazer(self, func, timeout: float = 60):
        self._garantir()
        res: queue.Queue = queue.Queue()
        self._fila.put((func, res))
        ok, val = res.get(timeout=timeout)
        if not ok:
            raise RuntimeError(val)
        return val

    def pagina(self, aba: str | None = None, criar: bool = True):
        aba = str(aba or "1")
        p = self.abas.get(aba)
        if (p is None or p.is_closed()) and criar:
            p = self._nova_pagina()
            self._tamanho(p)
            self.abas[aba] = p
        return p

    def _nova_pagina(self):
        """Aba nova. No Chrome sempre ligado cada aba ganha a PRÓPRIA janela, fora da tela: numa janela real o
        Chrome só desenha a aba da frente, e trazer uma aba para a frente roubaria o foco do teclado no PC."""
        if self.browser is None:
            return self.ctx.new_page()
        b = self.browser.new_browser_cdp_session()
        try:
            with self.ctx.expect_page(timeout=10000) as nova:
                b.send("Target.createTarget", {"url": "about:blank", "newWindow": True, "background": True,
                                               "left": -32000, "top": -32000, "width": 1300, "height": 900})
        finally:
            b.detach()
        return nova.value

    @staticmethod
    def _tamanho(p) -> None:
        # cliques da tela do Jarvis usam frações de 1280x800; o Edge sempre ligado abre em outro tamanho
        try:
            p.set_viewport_size({"width": 1280, "height": 800})
        except Exception:  # noqa: BLE001
            pass

    def nova_aba(self) -> str:
        n = 1
        while str(n) in self.abas and not self.abas[str(n)].is_closed():
            n += 1
        self.pagina(str(n))
        return str(n)

    def _alvo(self, p) -> str:
        """Id do alvo CDP da página: a tela do Jarvis usa para ver ao vivo e digitar direto no Chrome."""
        if p not in self._alvos:
            try:
                s = self.ctx.new_cdp_session(p)
                self._alvos[p] = s.send("Target.getTargetInfo")["targetInfo"]["targetId"]
                s.detach()
            except Exception:  # noqa: BLE001
                return ""
        return self._alvos[p]

    def _publicar(self) -> None:
        abas = {}
        for k, p in sorted(self.abas.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 999):
            if p.is_closed():
                self._alvos.pop(p, None)
                continue
            try:
                abas[k] = {"url": p.url, "titulo": p.title()[:80], "alvo": self._alvo(p) if self.browser else ""}
            except Exception:  # noqa: BLE001
                abas[k] = {"url": "", "titulo": "", "alvo": ""}
        http("/estado", {"nav_abas": abas})

    def _janela_real(self, p, mostrar: bool) -> None:
        """Traz a janela do Chrome para o monitor (login à mão, 2FA) ou devolve para fora da tela."""
        if self.browser is None:
            raise RuntimeError("só funciona com o navegador sempre ligado")
        b = self.browser.new_browser_cdp_session()
        try:
            w = b.send("Browser.getWindowForTarget", {"targetId": self._alvo(p)})["windowId"]
            b.send("Browser.setWindowBounds", {"windowId": w, "bounds": {"windowState": "normal"}})
            caixa = {"left": 40, "top": 40, "width": 1320, "height": 900} if mostrar else {"left": -32000, "top": -32000}
            b.send("Browser.setWindowBounds", {"windowId": w, "bounds": caixa})
        finally:
            b.detach()
        if mostrar:
            p.bring_to_front()

    def _loop(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            self.PERFIL.mkdir(exist_ok=True)
            self.abas = {}
            self.browser = None
            # 1º: Chrome "sempre ligado" (navegador-sempre.ps1, porta CDP 9333): não fecha quando o Jarvis
            #     reinicia, então os logins (CRM, redes sociais…) continuam valendo.
            # 2º (reserva): abre um Edge próprio, como antes, se o serviço não estiver no ar.
            cdp = os.environ.get("JARVIS_NAV_CDP", "http://127.0.0.1:9333")
            try:
                for tentativa in range(4):  # ao ligar o PC o Edge sempre ligado pode subir uns segundos depois
                    try:
                        self.browser = pw.chromium.connect_over_cdp(cdp, timeout=5000)
                        break
                    except Exception:  # noqa: BLE001
                        if tentativa == 3:
                            raise
                        time.sleep(5)
                self.ctx = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
                log(f"navegador: conectado ao Chrome sempre ligado ({cdp})")
            except Exception as exc:  # noqa: BLE001
                self.browser = None
                log(f"navegador: Chrome sempre ligado fora do ar ({type(exc).__name__}); abrindo um próprio")
                self.ctx = pw.chromium.launch_persistent_context(
                    str(self.PERFIL), channel="msedge", headless=True,
                    viewport={"width": 1280, "height": 800}, locale="pt-BR")
            for p in list(self.ctx.pages):
                self.abas[str(len(self.abas) + 1)] = p
                self._tamanho(p)
            novas: list = []
            self.ctx.on("page", lambda pg: novas.append(pg))
            p1 = self.pagina("1")
            if p1.url in ("", "about:blank"):
                p1.goto("https://www.google.com/", wait_until="domcontentloaded")
            self._publicar()
            ultimo: dict[str, float] = {}
            while True:
                if self.browser is not None and not self.browser.is_connected():
                    # o Chrome sempre ligado reiniciou: encerra esta thread; o próximo pedido reconecta
                    log("navegador: conexão com o Chrome caiu; reconecta no próximo uso")
                    self.abas = {}
                    return
                try:
                    func, res = self._fila.get(timeout=0.3)
                    try:
                        res.put((True, func(self)))
                    except Exception as exc:  # noqa: BLE001
                        res.put((False, str(exc)[:300]))
                    ultimo.clear()  # depois de uma ação, atualiza as imagens na hora
                    try:
                        self._publicar()
                    except Exception:  # noqa: BLE001
                        pass
                except queue.Empty:
                    pass
                # link que abre "em nova aba/janela" (target=_blank): abre na MESMA aba que o usuário está vendo,
                # senão o clique parecia não fazer nada (a página nova ficava escondida)
                while novas:
                    pg = novas.pop(0)
                    if pg in self.abas.values() or pg.is_closed():
                        continue
                    try:
                        pg.wait_for_load_state("commit", timeout=10000)
                        origem = pg.opener()
                        url = pg.url
                        dona = next((k for k, v in self.abas.items() if v is origem), None)
                        if dona and url.startswith(("http://", "https://")):
                            pg.close()
                            self.abas[dona].goto(url, timeout=40000, wait_until="domcontentloaded")
                        else:
                            n = 1
                            while str(n) in self.abas and not self.abas[str(n)].is_closed():
                                n += 1
                            self.abas[str(n)] = pg
                            self._tamanho(pg)
                        ultimo.clear()
                        self._publicar()
                    except Exception as exc:  # noqa: BLE001
                        log(f"nav aba nova: {type(exc).__name__} {exc}")
                # print ao vivo só das abas que alguma tela do Jarvis está mostrando
                agora = time.time()
                if agora - ultimo.get("_abas", 0) > 3 and any(agora - v < 6 for v in self.visto.values()):
                    ultimo["_abas"] = agora  # título e endereço das abas (a página muda sozinha depois do Enter)
                    try:
                        self._publicar()
                    except Exception:  # noqa: BLE001
                        pass
                for aba, p in list(self.abas.items()):
                    if aba == "_abas" or p.is_closed() or agora - self.visto.get(aba, 0) > 6 or agora - ultimo.get(aba, 0) < 0.8:
                        continue
                    if agora - self.vivo.get(aba, 0) < 6:
                        continue  # a tela já vê esta aba ao vivo direto no Chrome: não precisa de print no disco
                    ultimo[aba] = agora
                    try:
                        jpg = NAV_JPG.with_name(f"nav-{aba}.jpg")
                        tmp = jpg.with_suffix(".tmp")
                        tmp.write_bytes(p.screenshot(type="jpeg", quality=60))
                        os.replace(tmp, jpg)
                        if aba == "1":  # compatível com a tela antiga
                            NAV_JPG.write_bytes(jpg.read_bytes())
                        http("/estado", {f"nav_print_{aba}": agora, "nav_url": p.url if aba == "1" else None,
                                         "nav_titulo": p.title()[:120] if aba == "1" else None,
                                         "nav_print": agora if aba == "1" else None} if aba == "1" else
                             {f"nav_print_{aba}": agora})
                    except Exception:  # noqa: BLE001
                        pass

    def _acao_tela(self, a: dict) -> None:
        acao = a.get("acao")
        aba = str(a.get("aba") or "1")
        if acao == "nova_aba":
            aba = self.nova_aba()
            a = {**a, "acao": "abrir"}
            acao = "abrir"
            self.visto[aba] = time.time()
        if acao == "fechar_aba":
            p = self.abas.pop(aba, None)
            if p is not None and not p.is_closed():
                self._alvos.pop(p, None)
                p.close()
            if not any(not q.is_closed() for q in self.abas.values()):  # fechou a última: deixa uma em branco
                self.pagina("1").goto("https://www.google.com/", wait_until="domcontentloaded")
            return
        if acao == "tamanho":  # a tela do Jarvis pede a proporção do painel: sem faixa preta e clique no lugar
            h = max(400, min(1600, int(float(a.get("h", 800)))))
            p = self.pagina(aba, criar=False)
            if p is not None and not p.is_closed() and (p.viewport_size or {}).get("height") != h:
                p.set_viewport_size({"width": 1280, "height": h})
            return
        if acao == "janela_real":
            p = self.pagina(aba, criar=False)
            if p is not None and not p.is_closed():
                self._janela_real(p, bool(a.get("mostrar", True)))
            return

        p = self.pagina(aba)
        if acao == "abrir":
            url = str(a.get("url", "")).strip()
            if url and "://" not in url:
                url = ("https://" + url) if "." in url and " " not in url else \
                    "https://www.google.com/search?hl=pt-BR&q=" + urllib.request.quote(url)
            if url.startswith(("http://", "https://")):
                p.goto(url, timeout=40000, wait_until="domcontentloaded")
        elif acao == "clique":
            vp = p.viewport_size or {"width": 1280, "height": 800}
            p.mouse.click(float(a.get("x", 0)) * vp["width"], float(a.get("y", 0)) * vp["height"],
                          click_count=2 if a.get("duplo") else 1,
                          button="right" if a.get("direito") else "left")
        elif acao == "digitar":
            p.keyboard.insert_text(str(a.get("texto", ""))[:2000])  # de uma vez, sem tecla por tecla
            if a.get("enter"):
                p.keyboard.press("Enter")
        elif acao == "tecla":
            # teclas que o usuário aperta com a imagem do navegador em foco (como num navegador normal)
            import re as _re
            tecla = str(a.get("tecla", ""))[:40]
            simples = {"Backspace", "Tab", "Enter", "Escape", "ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight",
                       "Delete", "Home", "End", "PageUp", "PageDown", "Shift+Tab", "F5"}
            if tecla in simples or _re.fullmatch(r"(Control\+)?(Shift\+)?(Alt\+)?([A-Za-z0-9]|ArrowLeft|ArrowRight"
                                                 r"|Backspace|Delete|Home|End|Enter)", tecla):
                p.keyboard.press(tecla)
        elif acao == "rolar":
            p.mouse.wheel(0, 500 if a.get("dir") != "cima" else -500)
        elif acao == "voltar":
            p.go_back()
        elif acao == "avancar":
            p.go_forward()
        elif acao == "recarregar":
            p.reload()


NAV = Navegador()


def vigiar_tela() -> None:
    """Pega cliques/endereços que o usuário faz nos painéis do navegador, nas telas do Jarvis.
    O Edge invisível só é iniciado quando algum painel do navegador está aberto (poupa memória)."""
    while True:
        time.sleep(0.4)
        try:
            acoes = http("/nav/pegar", {}) or []
        except Exception:  # noqa: BLE001
            continue
        for a in acoes:
            if a.get("acao") == "cam_ver":  # peça Visão aberta: mantém a webcam ao vivo (roda no processo do Jarvis)
                threading.Thread(target=lambda: _visao_ping(), daemon=True).start()
                continue
            if a.get("acao") == "ver":
                NAV.visto[str(a.get("aba") or "1")] = time.time()
                if a.get("vivo"):
                    NAV.vivo[str(a.get("aba") or "1")] = time.time()
                NAV._garantir()
                continue
            try:
                NAV.fazer(lambda n, a=a: n._acao_tela(a), timeout=60)
            except Exception as exc:  # noqa: BLE001
                log(f"nav tela: {type(exc).__name__} {exc}")


def _texto_pagina(p) -> str:
    t = p.inner_text("body")
    linhas = [ln.strip() for ln in t.splitlines() if ln.strip()]
    return "\n".join(linhas)[:12000]


def _aba(args: dict) -> str:
    return str(args.get("aba") or "1")


def navegador_abrir(args: dict) -> str:
    url = str(args.get("url", "")).strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    def f(n):
        aba = n.nova_aba() if args.get("nova_aba") else _aba(args)
        p = n.pagina(aba)
        p.goto(url, timeout=45000, wait_until="domcontentloaded")
        p.wait_for_timeout(800)
        return f"[aba {aba}] Aberto: {p.title()} ({p.url})\n\n{_texto_pagina(p)[:6000]}"
    return NAV.fazer(f)


def navegador_abas(_args: dict) -> str:
    def f(n):
        linhas = [f"aba {k}: {p.title()[:80]} ({p.url})" for k, p in sorted(n.abas.items()) if not p.is_closed()]
        return "\n".join(linhas) or "Nenhuma aba aberta."
    return NAV.fazer(f)


def navegador_ler(args: dict) -> str:
    return NAV.fazer(lambda n: (lambda p: f"{p.title()} ({p.url})\n\n{_texto_pagina(p)}")(n.pagina(_aba(args))))


def navegador_clicar(args: dict) -> str:
    alvo = str(args.get("texto", "")).strip()

    def f(n):
        p = n.pagina(_aba(args))
        p.get_by_text(alvo, exact=False).first.click(timeout=8000)
        p.wait_for_timeout(1000)
        return f"Cliquei em '{alvo}'. Agora: {p.title()} ({p.url})"
    return NAV.fazer(f)


def navegador_digitar(args: dict) -> str:
    campo = str(args.get("campo", "")).strip()
    texto = str(args.get("texto", ""))

    def f(n):
        p = n.pagina(_aba(args))
        if campo:
            p.get_by_placeholder(campo).or_(p.get_by_label(campo)).first.fill(texto, timeout=8000)
        else:
            p.keyboard.type(texto)
        if args.get("enter"):
            p.keyboard.press("Enter")
            p.wait_for_timeout(1500)
        return f"Digitado. Agora: {p.title()} ({p.url})"
    return NAV.fazer(f)


def navegador_print(args: dict) -> str:
    caminho = CAPTURAS / time.strftime("nav-%Y%m%d-%H%M%S.png")
    NAV.fazer(lambda n: n.pagina(_aba(args)).screenshot(path=str(caminho)))
    return f"Print do navegador salvo em {caminho}. Use Read nesse caminho para ver."


# ------------------------------------------------------------------ webcam e rostos (uniface)

def _visao_http(caminho: str, dados: dict | None = None) -> dict:
    """A visão roda no processo do Jarvis (uniface já carregado); aqui só pedimos por 127.0.0.1:8767."""
    req = urllib.request.Request("http://127.0.0.1:" + os.environ.get("JARVIS_VISAO_PORTA", "8767") + caminho,
                                 data=json.dumps(dados or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=170) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}")


def _visao_ping() -> None:
    try:
        req = urllib.request.Request("http://127.0.0.1:" + os.environ.get("JARVIS_VISAO_PORTA", "8767") + "/ao_vivo",
                                     data=b"{}", method="POST", headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).close()
    except Exception:  # noqa: BLE001
        pass


def webcam_ver(_args: dict) -> str:
    try:
        http("/estado", {"passo": "Olhando pela webcam"})
    except Exception:  # noqa: BLE001
        pass
    r = _visao_http("/reconhecer")
    if r.get("erro"):
        return "Não consegui usar a webcam: " + r["erro"]
    return (f"Foto da webcam: {r['foto']} (use Read nesse caminho para VER a imagem e reconhecer objetos/produtos). "
            f"Rostos: {r['rostos']}; pessoas: {json.dumps(r['pessoas'], ensure_ascii=False)}; "
            f"cadastrados: {r['cadastrados']}. A foto também aparece na tela do Jarvis.")


def rosto_cadastrar(args: dict) -> str:
    r = _visao_http("/cadastrar", {"nome": str(args.get("nome", ""))})
    return r.get("texto") or ("Erro: " + str(r.get("erro")))


def jarvis_config_ler(_args: dict) -> str:
    sys.path.insert(0, str(AQUI))
    import _config

    _config._carregar(_config.AJUSTES_ARQ, vencer=True)
    linhas = [f"{k} = {v or '(padrão)'}  — {_config.AJUSTES[k]}" for k, v in _config.ler_ajustes().items()]
    return "Ajustes do Jarvis que posso mudar (valem depois de reiniciar):\n" + "\n".join(linhas)


def jarvis_config_mudar(args: dict) -> str:
    sys.path.insert(0, str(AQUI))
    import _config

    try:
        v = _config.gravar_ajuste(str(args.get("chave", "")), str(args.get("valor", "")))
    except ValueError as exc:
        return f"Não mudei: {exc}."
    return (f"Salvo: {str(args.get('chave')).upper()} = {v}. Vale depois de reiniciar o Jarvis "
            "(use jarvis_reiniciar quando terminar as mudanças).")


def jarvis_reiniciar(_args: dict) -> str:
    http("/comando", {"texto": "__reiniciar__"})
    return "Reinício pedido: o Jarvis reinicia assim que esta resposta terminar (sem música)."


def voz_cadastrar(_args: dict) -> str:
    http("/comando", {"texto": "__cadastrar_voz__"})
    return ("Cadastro de voz pedido: assim que esta resposta terminar, o Jarvis pede 3 frases em voz "
            "alta ao dono e guarda só a impressão numérica da voz neste PC.")


def lembrete(args: dict) -> str:
    minutos = float(args.get("minutos", 0))
    texto = str(args.get("texto", "")).strip()[:300]

    def disparar():
        try:
            http("/comando", {"texto": "__falar__:Lembrete, chefe: " + texto})
        except Exception:  # noqa: BLE001
            pass
    threading.Timer(max(0.0, minutos * 60), disparar).start()
    return f"Lembrete marcado para daqui a {minutos:g} minuto(s): {texto}"


# ------------------------------------------------------------------ MCP (stdio)

def _obj(props: dict, req: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": req or []}


FERRAMENTAS = {
    "aprovar": (aprovar, "Portão de aprovação do Jarvis (uso interno do Claude Code).",
                _obj({"tool_name": {"type": "string"}, "input": {"type": "object"},
                      "tool_use_id": {"type": "string"}}, ["tool_name", "input"])),
    "tela_capturar": (tela_capturar, "Tira um print da tela inteira do computador do usuário e devolve o caminho do PNG "
                                     "(depois use Read no caminho para ver). Use quando ele pedir para olhar a tela.",
                      _obj({})),
    "navegador_abrir": (navegador_abrir, "Abre uma URL no navegador próprio do Jarvis (aparece ao vivo na tela do Jarvis) "
                                         "e devolve o texto da página. nova_aba=true abre numa aba nova; aba=N usa a aba N.",
                        _obj({"url": {"type": "string"}, "aba": {"type": "string"}, "nova_aba": {"type": "boolean"}}, ["url"])),
    "navegador_abas": (navegador_abas, "Lista as abas abertas no navegador do Jarvis (número, título e URL).", _obj({})),
    "navegador_ler": (navegador_ler, "Devolve o título, a URL e o texto da página de uma aba do navegador do Jarvis.",
                      _obj({"aba": {"type": "string"}})),
    "webcam_ver": (webcam_ver, "Tira uma foto pela webcam do usuário, reconhece os rostos cadastrados (uniface) e devolve o "
                               "caminho da foto. Depois use Read na foto para ver objetos e produtos. Só use quando ele pedir.",
                   _obj({})),
    "rosto_cadastrar": (rosto_cadastrar, "Cadastra o rosto da pessoa na frente da webcam com o nome dado (fica só neste PC).",
                        _obj({"nome": {"type": "string"}}, ["nome"])),
    "navegador_clicar": (navegador_clicar, "Clica no elemento que contém o texto informado, no navegador do Jarvis.",
                         _obj({"texto": {"type": "string"}, "aba": {"type": "string"}}, ["texto"])),
    "navegador_digitar": (navegador_digitar, "Digita no campo (pelo placeholder ou rótulo; vazio = onde está o foco) "
                                             "do navegador do Jarvis. enter=true envia.",
                          _obj({"campo": {"type": "string"}, "texto": {"type": "string"}, "enter": {"type": "boolean"},
                                     "aba": {"type": "string"}},
                               ["texto"])),
    "navegador_print": (navegador_print, "Salva um print de uma aba do navegador do Jarvis e devolve o caminho.",
                        _obj({"aba": {"type": "string"}})),
    "jarvis_config_ler": (jarvis_config_ler, "Lista os ajustes do próprio Jarvis (voz, microfone, sensibilidade, "
                                             "transcrição, senha, saudação, música, modelo) e os valores atuais.",
                          _obj({})),
    "jarvis_config_mudar": (jarvis_config_mudar, "Muda um ajuste do próprio Jarvis (chave da lista de jarvis_config_ler). "
                                                 "Vale depois de jarvis_reiniciar.",
                            _obj({"chave": {"type": "string"}, "valor": {"type": "string"}}, ["chave", "valor"])),
    "jarvis_reiniciar": (jarvis_reiniciar, "Reinicia o Jarvis para aplicar ajustes (sem música, já ativo).", _obj({})),
    "voz_cadastrar": (voz_cadastrar, "Cadastra/atualiza a voz do dono para o Jarvis reconhecer quem fala "
                                     "(o Jarvis pede 3 frases em voz alta).", _obj({})),
    "lembrete": (lembrete, "O Jarvis fala um lembrete em voz alta daqui a N minutos.",
                 _obj({"minutos": {"type": "number"}, "texto": {"type": "string"}}, ["minutos", "texto"])),
}


_saida = threading.Lock()


def responder(mid, resultado=None, erro=None) -> None:
    msg = {"jsonrpc": "2.0", "id": mid}
    if erro is not None:
        msg["error"] = {"code": -32000, "message": erro}
    else:
        msg["result"] = resultado
    with _saida:
        sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def tratar(msg: dict) -> None:
    metodo, mid = msg.get("method"), msg.get("id")
    if metodo == "initialize":
        versao = (msg.get("params") or {}).get("protocolVersion", "2024-11-05")
        responder(mid, {"protocolVersion": versao, "capabilities": {"tools": {}},
                        "serverInfo": {"name": "jarvis", "version": "1.0"}})
    elif metodo == "tools/list":
        responder(mid, {"tools": [{"name": n, "description": d, "inputSchema": s}
                                  for n, (_f, d, s) in FERRAMENTAS.items()]})
    elif metodo == "tools/call":
        p = msg.get("params") or {}
        nome, args = p.get("name"), p.get("arguments") or {}
        if nome not in FERRAMENTAS:
            return responder(mid, erro=f"ferramenta desconhecida: {nome}")
        try:
            r = FERRAMENTAS[nome][0](args)
            texto = json.dumps(r, ensure_ascii=False) if isinstance(r, dict) else str(r)
            responder(mid, {"content": [{"type": "text", "text": texto}]})
        except Exception as exc:  # noqa: BLE001
            log(f"erro {nome}: {exc}")
            responder(mid, {"content": [{"type": "text", "text": f"Erro: {exc}"}], "isError": True})
    elif metodo == "ping":
        responder(mid, {})
    elif mid is not None:
        responder(mid, erro=f"método não suportado: {metodo}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
    log("servidor MCP do Jarvis iniciado")
    threading.Thread(target=vigiar_tela, daemon=True, name="vigiar-tela").start()
    for linha in sys.stdin:
        linha = linha.strip()
        if not linha:
            continue
        try:
            msg = json.loads(linha)
        except ValueError:
            continue
        # cada chamada numa thread: a aprovação pode esperar minutos sem travar as outras
        threading.Thread(target=tratar, args=(msg,), daemon=True).start()


if __name__ == "__main__":
    main()
