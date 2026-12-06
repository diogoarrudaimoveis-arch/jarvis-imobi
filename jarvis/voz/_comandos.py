"""Comandos locais do Jarvis (resolvidos no próprio computador, sem passar pelo Claude).

detectar(texto) → Comando ou None. Cada comando devolve a frase que o Jarvis fala.
Frases aceitas (com ou sem "Jarvis," na frente), por exemplo:
  "abrir navegador" · "abrir Claude Code" · "pesquisar na internet [assunto]"
  "abrir meu projeto de inteligência artificial" · "verificar processamento"
  "iniciar treinamento" · "desligar música" · "entrar em modo de espera"
  "aumenta o volume" · "volume em 30" · "próxima música" · "timer de 5 minutos"
  "me lembra em 10 minutos de ligar pro cliente" · "anota que ..." · "lê minhas notas"
  "o que eu copiei" · "que horas são" · "abre a calculadora" · "tira um print"
  "bloqueia o computador" · "abre no navegador do Jarvis o site da Caixa"
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unicodedata
import urllib.parse
import webbrowser
from dataclasses import dataclass
from typing import Callable

import _config  # noqa: E402  (configuração local: voz/config.local.env)

WORKDIR = _config.PROJETO
PROJETO_IA = os.environ.get("JARVIS_PROJETO_IA", r"C:\jarvis")
CMD_TREINO = os.environ.get("JARVIS_CMD_TREINAMENTO", "")  # ex.: python treinar.py (rodado em PROJETO_IA)

SENHA_PADRAO = _config.SENHA


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def senha_ok(texto: str, senha: str | None = None) -> bool:
    """Aceita variações que o reconhecimento costuma escrever (vírgulas, acentos e pontuação)."""
    import difflib

    alvo = normalizar(senha or os.environ.get("JARVIS_SENHA", SENHA_PADRAO))
    t = normalizar(texto)
    if not t:
        return False
    if alvo in t:
        return True
    palavras = alvo.split()
    acertos = sum(1 for p in palavras if p in t.split() or any(
        difflib.SequenceMatcher(None, p, w).ratio() >= 0.8 for w in t.split()))
    return acertos >= max(3, len(palavras) - 1) or difflib.SequenceMatcher(None, alvo, t).ratio() >= 0.72


@dataclass
class Comando:
    nome: str
    acao: Callable[[str], str]
    arg: str = ""

    def executar(self) -> str:
        return self.acao(self.arg)


# ---------------- ações ----------------

def _abrir_navegador(_: str) -> str:
    webbrowser.open("https://www.google.com.br")
    return "Navegador aberto, chefe."


def _abrir_claude_code(_: str) -> str:
    # Abre o Claude Code no terminal, na pasta do escritório.
    subprocess.Popen(
        ["powershell.exe", "-NoExit", "-Command",
         f"Set-Location '{WORKDIR}'; $env:ANTHROPIC_API_KEY=$null; claude"],
        creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return "Claude Code aberto na pasta do escritório. Bom trabalho, chefe."


def _pesquisar(assunto: str) -> str:
    if not assunto:
        return "PERGUNTAR_PESQUISA"
    webbrowser.open("https://www.google.com.br/search?q=" + urllib.parse.quote_plus(assunto))
    return f"Pesquisando {assunto}. Os resultados estão no navegador."


def _abrir_projeto(_: str) -> str:
    if not os.path.isdir(PROJETO_IA):
        return f"Não encontrei a pasta do projeto, chefe. Configure a variável JARVIS_PROJETO_IA."
    code = shutil.which("code") or shutil.which("code.cmd")
    if code:
        subprocess.Popen([code, PROJETO_IA], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "Abrindo o projeto de inteligência artificial no VS Code."
    os.startfile(PROJETO_IA)  # noqa: S606
    return "Abrindo a pasta do projeto de inteligência artificial."


def _processamento(_: str) -> str:
    import psutil

    cpu = psutil.cpu_percent(interval=1.0)
    mem = psutil.virtual_memory()
    disco = psutil.disk_usage("C:\\")
    usado = mem.used / 2**30
    total = mem.total / 2**30
    livre_c = disco.free / 2**30
    pesados = sorted(psutil.process_iter(["name", "memory_info"]),
                     key=lambda p: (p.info["memory_info"].rss if p.info["memory_info"] else 0),
                     reverse=True)[:1]
    top = pesados[0].info["name"].replace(".exe", "") if pesados else "nenhum"
    alerta = " Estamos no limite, chefe; fechar algumas janelas vai me deixar mais rápido." \
        if cpu > 85 or mem.percent > 88 else " Tudo sob controle."
    return (f"Processador em {cpu:.0f} por cento. Memória com {usado:.0f} de {total:.0f} gigas em uso. "
            f"Disco C com {livre_c:.0f} gigas livres. O processo mais pesado agora é o {top}.{alerta}")


def _treinamento(_: str) -> str:
    if not CMD_TREINO:
        return ("Ainda não há um treinamento configurado, chefe. Diga ao Claude Code qual script "
                "rodar e ele deixa a variável JARVIS_CMD_TREINAMENTO pronta.")
    subprocess.Popen(["powershell.exe", "-NoExit", "-Command",
                      f"Set-Location '{PROJETO_IA}'; {CMD_TREINO}"],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    return "Treinamento iniciado numa janela nova. Eu aviso quando quiser conferir o processamento."


# A música e o modo de espera são tratados pelo laço principal (precisam do estado).
def _marcador(nome: str) -> Callable[[str], str]:
    return lambda _: nome.upper()


REGRAS: list[tuple[str, str, Callable[[str], str]]] = [
    # voz do dono (impressão numérica, só neste PC)
    ("voz_apagar", r"\b(apag\w*|esquec\w*|remov\w*|delet\w*|exclu\w*)\b.*\b(minha voz|a voz do chefe)\b", _marcador("APAGAR_VOZ")),
    ("voz_cadastrar", r"\b(cadastr\w*|aprend\w*|grav\w*|registr\w*|trein\w*|memoriz\w*|salv\w*)\b.*\b(minha voz|a voz do chefe)\b"
                      r"|\b(faz\w*|fazer|inicia\w*|ativa\w*|liga\w*)\b.*\breconhecimento (da|de|por) (minha )?voz\b"
                      r"|^reconhecimento (da|de) (minha )?voz$", _marcador("CADASTRAR_VOZ")),
    ("voz_quem", r"\bquem (esta|ta|e que esta) falando\b|\b(reconhece|conhece|sabe)\w* (a )?minha voz\b", _marcador("QUEM_FALA")),
    ("mic_off", r"\b(desliga\w*|muta\w*|silencia\w*|fecha\w*|para\w*( de)?)\b.*\b(microfone|mic|ouvir|escutar)\b|^(para de me ouvir|para de escutar|modo silencioso|fica mudo)\b", _marcador("MIC_MUDO")),
    ("musica_on",r"^(toca\w*|toque|liga\w*|coloca\w*|bota\w*|solta\w*|play)\b.*\b(musica|som|vinheta|abertura)\b", _marcador("TOCAR_MUSICA")),
    ("musica_off", r"\b(desliga|desligar|para|parar|pausa|pausar|tira|corta)\b.*\bmusica\b|\bmusica\b.*\b(desliga|para|off)\b", _marcador("DESLIGAR_MUSICA")),
    ("espera", r"\b(modo|entra|entrar|ficar|fica)\b.*\b(espera|standby|repouso)\b|\b(modo de espera|pode descansar|vai descansar|dormir jarvis)\b", _marcador("MODO_ESPERA")),
    ("navegador", r"\b(abr\w*|abra|inicia\w*)\b.*\b(navegador|browser|chrome|edge|google)\b", _abrir_navegador),
    ("claude_code", r"^(abr\w*|abra|inicia\w*|chama\w*)\b.*\bclaude\b", _abrir_claude_code),
    ("pesquisa", r"^(pesquis\w*|procura\w*|busca\w*|googla\w*)\b(?:\s+(?:na|no)\s+(?:internet|google|web))?(?:\s+(?:sobre|por|pelo|pela|o|a))?\s*(?P<arg>.*)", _pesquisar),
    ("projeto_ia", r"\b(abr\w*|abra)\b.*\bprojeto\b.*\b(inteligencia artificial|ia|i a|jarvis)\b", _abrir_projeto),
    ("processamento", r"\b(verific\w*|como esta|status|checa\w*|mostra\w*)\b.*\b(processamento|processador|cpu|memoria|sistema|computador|maquina)\b", _processamento),
    ("treinamento", r"\b(inici\w*|comec\w*|rod\w*|dispar\w*)\b.*\btreinamento\b", _treinamento),
]


# ---------------- comandos rápidos (ideias dos projetos Jarvis do GitHub) ----------------
# Respondem na hora, sem esperar o Claude: volume e mídia, timer e lembrete, notas,
# área de transferência, hora, abrir programas, print, bloquear o PC e o navegador do Jarvis.

HUD_URL = os.environ.get("JARVIS_HUD_URL", "http://127.0.0.1:8765").rstrip("/")
NOTAS = str(_config.ESCRITORIO / "tecnologia" / "notas-do-jarvis.md")

_NUM = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
        "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14,
        "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19, "vinte": 20,
        "trinta": 30, "quarenta": 40, "quarenta e cinco": 45, "cinquenta": 50, "sessenta": 60, "meia": 30}


def _numero(t: str) -> int | None:
    m = re.search(r"\d+", t)
    if m:
        return int(m.group())
    total = 0
    for parte in re.split(r"\s+e\s+", t.strip()):
        if parte in _NUM:
            total += _NUM[parte]
    return total or None


def _post_hud(caminho: str, dados: dict) -> bool:
    import json
    import urllib.request
    try:
        req = urllib.request.Request(HUD_URL + caminho, json.dumps(dados).encode(),
                                     {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).close()
        return True
    except Exception:  # noqa: BLE001
        return False


def _tecla(vk: int, vezes: int = 1) -> None:
    import ctypes
    for _ in range(vezes):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


def _volume(arg: str) -> str:
    t = arg
    if re.search(r"\b(muda|mudo|silencia|tira o som|sem som)\b", t):
        _tecla(0xAD)
        return "Som alternado, chefe."
    n = _numero(t)
    if re.search(r"\b(coloca|deixa|poe|ajusta|volume (em|no|para|pra))\b", t) and n is not None:
        _tecla(0xAE, 50)               # zera (cada toque = 2%)
        _tecla(0xAF, max(0, min(100, n)) // 2)
        return f"Volume em {min(100, n)} por cento."
    if re.search(r"\b(abaixa|diminui|baixa|reduz|menos)\b", t):
        _tecla(0xAE, (n or 10) // 2)
        return "Volume abaixado."
    _tecla(0xAF, (n or 10) // 2)
    return "Volume aumentado."


def _midia(arg: str) -> str:
    if re.search(r"\b(proxima|pula|avanca)\b", arg):
        _tecla(0xB0); return "Próxima faixa."
    if re.search(r"\b(anterior|volta)\b", arg):
        _tecla(0xB1); return "Faixa anterior."
    _tecla(0xB3)
    return "Feito."


def _timer(arg: str) -> str:
    import threading
    m = re.search(r"(?P<n>\d+|[a-z]+(?: e [a-z]+)?)\s+(?P<u>segundos?|minutos?|horas?)\b(?:\s+(?:de|para|pra|que)\s+(?P<o>.+))?", arg)
    if not m or not _numero(m.group("n")):
        return "Quanto tempo, chefe? Diga por exemplo: timer de cinco minutos."
    n = _numero(m.group("n"))
    seg = n * {"s": 1, "m": 60, "h": 3600}[m.group("u")[0]]
    oque = (m.group("o") or "").strip()
    unidade = m.group("u")
    aviso = f"Lembrete, chefe: {oque}." if oque else f"Chefe, o timer de {n} {unidade} terminou."
    threading.Timer(seg, lambda: _post_hud("/comando", {"texto": "__falar__:" + aviso})).start()
    return f"Combinado. Te aviso em {n} {unidade}" + (f" sobre {oque}." if oque else ".")


def _anotar(arg: str) -> str:
    import datetime
    if not arg:
        return "O que devo anotar, chefe?"
    os.makedirs(os.path.dirname(NOTAS), exist_ok=True)
    novo = not os.path.exists(NOTAS)
    with open(NOTAS, "a", encoding="utf-8") as f:
        if novo:
            f.write("# Notas do Jarvis\n\nAnotações ditadas ao Jarvis, da mais antiga para a mais nova.\n\n")
        f.write(f"- {datetime.datetime.now():%d/%m/%Y %H:%M} — {arg}\n")
    return "Anotado, chefe."


def _ler_notas(_: str) -> str:
    if not os.path.exists(NOTAS):
        return "Ainda não há notas, chefe."
    itens = [ln[2:].split(" — ", 1)[-1] for ln in open(NOTAS, encoding="utf-8") if ln.startswith("- ")]
    if not itens:
        return "Ainda não há notas, chefe."
    qtd = "uma nota" if len(itens) == 1 else f"{len(itens)} notas"
    return f"Você tem {qtd}. " + ("A última: " if len(itens) == 1 else "As últimas: ") +         "; ".join(i.strip().rstrip(".") for i in itens[-3:]) + "."


def _area_transferencia(_: str) -> str:
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    t = " ".join((r.stdout or "").split())
    if not t:
        return "A área de transferência está vazia, chefe."
    return "Você copiou: " + (t[:280] + "…" if len(t) > 280 else t)


def _hora(arg: str) -> str:
    import datetime
    d = datetime.datetime.now()
    dias = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
    meses = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
             "setembro", "outubro", "novembro", "dezembro"]
    if re.search(r"\b(dia|data)\b", arg):
        return f"Hoje é {dias[d.weekday()]}-feira, {d.day} de {meses[d.month-1]}.".replace("sábado-feira", "sábado").replace("domingo-feira", "domingo")
    return f"São {d.hour} horas e {d.minute} minutos." if d.minute else f"São {d.hour} horas em ponto."


APPS = {
    "calculadora": "calc.exe", "bloco de notas": "notepad.exe", "notepad": "notepad.exe",
    "explorador": "explorer.exe", "arquivos": "explorer.exe", "gerenciador de tarefas": "taskmgr.exe",
    "configuracoes": "ms-settings:", "paint": "mspaint.exe", "excel": "excel", "word": "winword",
    "powerpoint": "powerpnt", "outlook": "outlook", "whatsapp": "whatsapp:", "spotify": "spotify:",
    "vs code": "code", "terminal": "wt.exe", "pasta do escritorio": WORKDIR,
}


def _abrir_app(arg: str) -> str:
    for nome, alvo in APPS.items():
        if nome in arg:
            try:
                if alvo == "code":
                    subprocess.Popen([shutil.which("code") or "code.cmd"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                elif alvo.endswith(":") or os.path.isdir(alvo):
                    os.startfile(alvo)  # noqa: S606
                else:
                    subprocess.Popen(["cmd", "/c", "start", "", alvo], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                return f"Abrindo {nome}."
            except Exception:  # noqa: BLE001
                return f"Não consegui abrir {nome}, chefe."
    return "SEM_APP"


def _print(_: str) -> str:
    import time
    import mss
    import mss.tools
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "capturas")
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, time.strftime("print-%Y%m%d-%H%M%S.png"))
    with getattr(mss, "MSS", mss.mss)() as m:
        img = m.grab(m.monitors[0])
        mss.tools.to_png(img.rgb, img.size, output=caminho)
    return "Print da tela salvo na pasta capturas do Jarvis."


def _bloquear(_: str) -> str:
    import ctypes
    ctypes.windll.user32.LockWorkStation()
    return "Computador bloqueado. Até já, chefe."


def _nav_jarvis(arg: str) -> str:
    arg = re.sub(r"^(o |a |site |pagina |da |do |de )+", "", arg).strip()
    if not arg:
        _post_hud("/nav", {"acao": "ver"})
        return "Navegador do Jarvis ligado. Ele aparece na aba Navegador da tela."
    if " ponto " in f" {arg} ":
        arg = arg.replace(" ponto ", ".").replace(" ", "")
    ok = _post_hud("/nav", {"acao": "abrir", "url": arg})
    return f"Abrindo {arg} no navegador do Jarvis. Veja na aba Navegador da tela." if ok else \
        "A tela do Jarvis não respondeu, chefe."


def _resumo(_: str) -> str:
    """Briefing rápido: clima da cidade, pedidos nas caixas de entrada e a manchete do mercado."""
    import json
    import urllib.request
    import _hud
    partes = []
    try:
        u = (f"https://api.open-meteo.com/v1/forecast?latitude={_config.LAT}&longitude={_config.LON}&current=temperature_2m"
             "&daily=temperature_2m_max,precipitation_probability_max&timezone=America%2FSao_Paulo&forecast_days=1")
        j = json.load(urllib.request.urlopen(u, timeout=6))
        partes.append(f"Em {_config.CIDADE} faz {round(j['current']['temperature_2m'])} graus, máxima de "
                      f"{round(j['daily']['temperature_2m_max'][0])}, com {j['daily']['precipitation_probability_max'][0]} "
                      "por cento de chance de chuva.")
    except Exception:  # noqa: BLE001
        pass
    cx = _hud.contar_caixas()
    if cx:
        tot = sum(c["n"] for c in cx)
        partes.append(f"Há {tot} pedido{'s' if tot > 1 else ''} nas caixas de entrada, mais em {cx[0]['sala']}.")
    else:
        partes.append("Nenhum pedido pendente nas caixas de entrada.")
    try:
        n = _hud.buscar_noticias("mercado imobiliário", 1)
        if n:
            partes.append("No mercado imobiliário: " + n[0]["titulo"].rsplit(" - ", 1)[0] + ".")
    except Exception:  # noqa: BLE001
        pass
    return " ".join(partes)


def _quem_esta_ai(_: str) -> str:
    import _visao

    try:
        return _visao.frase_reconhecimento(_visao.reconhecer())
    except Exception as exc:  # noqa: BLE001
        return f"Não consegui usar a webcam agora, chefe: {exc}."


RAPIDOS: list[tuple[str, str, Callable[[str], str]]] = [
    ("quem", r"^(quem (esta|ta|e que esta) (ai|aqui|na frente|na camera)|me reconhece\w*|(voce )?(sabe )?quem sou eu|olha quem (esta|ta) aqui|reconhec\w* (o )?(meu )?rosto)\b", _quem_esta_ai),
    ("nav_jarvis", r"^(abr\w*|abra|mostra\w*|entra\w*|acessa\w*)\b.*\bnavegador do jarvis\b\s*(?:e\s+)?(?:abr\w*|entra\w*|acessa\w*)?\s*(?:o |a |em |no |na )?(?P<arg>.*)", _nav_jarvis),
    ("volume", r"^(?P<arg>(aumenta\w*|abaixa\w*|diminui\w*|baixa\w*|sobe|coloca\w*|deixa\w*|ajusta\w*|muta\w*|tira o som|silencia\w*)\b.*\b(volume|som)\b.*)", _volume),
    ("midia", r"^(?P<arg>(proxima (musica|faixa)|musica (anterior|seguinte)|pula (a )?(musica|faixa)|volta (a )?(musica|faixa)|pausa\w* (o |a )?(video|musica|midia)|despausa\w*|continua\w* (o |a )?(video|musica)))", _midia),
    ("timer", r"^(?:(?:coloca|cria|faz|liga|inicia|programa)\w* )?(?:um )?(?:timer|cronometro|alarme|temporizador)\b(?: de| para| pra)?\s*(?P<arg>.*)|^(?:me )?(?:lembr\w*|avis\w*)(?: me)? (?:em|daqui a|daqui)\s+(?P<arg2>.+)", _timer),
    ("anotar", r"^(?:anot\w*|toma nota|tome nota|registr\w* uma nota|cria\w* uma nota)(?: que| ai| isso| uma nota)?[: ]*(?P<arg>.*)", _anotar),
    ("ler_notas", r"^(le|ler|leia|quais sao|mostra\w*|repete) (as )?(minhas )?notas\b|^o que (eu )?anotei", _ler_notas),
    ("clipboard", r"\b(area de transferencia|o que eu copiei|le o que (eu )?copiei)\b", _area_transferencia),
    ("hora", r"^(?P<arg>(que|quais?) (horas? (sao|e)|dia (e hoje|e)|e a data)|me (diz|fala) (a hora|as horas|a data|que dia)|que horas)", _hora),
    ("app", r"^(abr\w*|abra|inicia\w*|executa\w*) (o |a |os |as )?(?P<arg>.+)", _abrir_app),
    ("print", r"^(tira\w*|faz\w*|captura\w*|salva\w*) (um |uma )?(print|captura|screenshot)\b", _print),
    ("resumo", r"^(me (da|de|faz|faca) (um |o )?)?(resumo|briefing|panorama) (do dia|de hoje|da manha)\b|^como (esta|ta) o dia\b|^o que tem pra hoje\b", _resumo),
    ("bloquear", r"^(bloquei\w*|tranca\w*) (o )?(computador|pc|tela|maquina)\b", _bloquear),
]


def detectar(texto: str) -> Comando | None:
    t = normalizar(texto)
    t = re.sub(r"^(ok |ei |e ai )?jarvis\s*", "", t)  # tira o "Jarvis," do começo
    for nome, padrao, acao in RAPIDOS[:1] + REGRAS + RAPIDOS[1:]:
        m = re.search(padrao, t)
        if m:
            g = m.groupdict()
            arg = (g.get("arg") or g.get("arg2") or "").strip()
            if nome == "app":  # só programas conhecidos; o resto segue para o Claude
                if not any(a in arg for a in APPS) or len(arg.split()) > 5:
                    continue
            if nome == "anotar":  # guarda a nota como foi dita (acentos e maiúsculas)
                orig = re.sub(r"^\W*(ok |ei )?jarvis\W*", "", texto.strip(), flags=re.I)
                arg = re.sub(r"^(anot\w*|tom[ae] nota|registr\w* uma nota|cri\w* uma nota)(\s+(que|a[ií]|isso|uma nota))?[\s:,-]*",
                             "", orig, flags=re.I).strip() or arg
            if nome == "nav_jarvis":  # endereço como foi digitado (pontos e hífens)
                m2 = re.search(r"navegador do jarvis\W*(?:e\s+)?(?:(?:abr|entr|acess)\w*\s+)?(?:(?:o|a|em|no|na)\s+)?(?:site\s+)?(?:(?:da|do|de)\s+)?(?P<u>.*)", texto, re.I)
                if m2 and m2.group("u").strip():
                    arg = m2.group("u").strip().rstrip(".!?")
                else:  # "abre o site g1.globo.com no navegador do Jarvis": endereço antes
                    m3 = re.search(r"^\W*(?:ok |ei )?(?:jarvis\W*)?(?:abr|mostr|entr|acess)\w*\s+(?:(?:o|a|em|no|na)\s+)?"
                                   r"(?:(?:site|p[aá]gina)\s+)?(?:(?:da|do|de)\s+)?(?P<u>.+?)\s+(?:no|em|pelo)\s+navegador do jarvis",
                                   texto, re.I)
                    if m3:
                        arg = m3.group("u").strip()
            if nome == "pesquisa":
                arg = re.sub(r"^(na |no )?(internet|google|web)\b", "", arg).strip()
            return Comando(nome, acao, arg)
    return None
