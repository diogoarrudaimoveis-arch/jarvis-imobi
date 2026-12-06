"""Configuração do Jarvis Imobi.

Os valores de cada instalação (nome da empresa, cidade, pastas, frase de ativação, sistemas) ficam em
voz/config.local.env, que fica SÓ no PC (está no .gitignore). O modelo com todas as chaves é
voz/config.exemplo.env. Variáveis de ambiente do Windows têm prioridade sobre o arquivo.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARQUIVO = AQUI / "config.local.env"


AJUSTES_ARQ = AQUI / "config.ajustes.env"  # o que o próprio Jarvis muda a pedido (vence os outros)

# Ajustes que o Jarvis pode mudar sozinho quando o dono pede (cada mudança passa pelo Permitir/Negar).
# Fora desta lista (modo de aprovação, chaves, pastas) só pelo Claude Code com o dono.
AJUSTES = {
    "JARVIS_WHISPER": "modelo rápido de transcrição: tiny, base (padrão) ou small",
    "JARVIS_WHISPER_REFORCO": "modelo que confere quando o rápido fica em dúvida: small (padrão), medium ou vazio",
    "JARVIS_STT_CONFIANCA": "confiança abaixo da qual o reforço confere (padrão -0.55; mais perto de 0 = confere mais)",
    "JARVIS_VOCABULARIO": "palavras e nomes que a transcrição deve acertar, separados por vírgula",
    "JARVIS_MIC": "número ou nome do microfone",
    "JARVIS_MIC_LIMIAR": "volume mínimo que conta como fala (padrão 350; menor = ouve mais longe e mais ruído)",
    "JARVIS_MIC_SILENCIO": "segundos de silêncio que encerram a fala (padrão 2.0)",
    "JARVIS_FALA_MAX": "duração máxima de uma fala em segundos",
    "JARVIS_ECO_SEG": "pausa depois da própria fala para não ouvir a si mesmo (s)",
    "JARVIS_TTS": "voz de saída: windows, piper ou kokoro",
    "JARVIS_SENHA": "frase de ativação depois das 2 palmas",
    "JARVIS_SAUDACAO": "saudação da abertura",
    "JARVIS_SAUDACAO_NOME": "como o Jarvis chama o dono na saudação",
    "JARVIS_MUSICA_SEG": "segundos de música na abertura (0 = inteira)",
    "JARVIS_MUSICA_FATOR": "quantas vezes a voz precisa estar acima da música para pará-la (padrão 2.5)",
    "JARVIS_VISAO_PREAQUECER": "1 = carrega a visão ao abrir, 0 = só quando pedirem",
    "JARVIS_SO_MINHA_VOZ": "1 = só obedece à voz cadastrada do dono, 0 = obedece a qualquer voz",
    "JARVIS_VOZ_LIMIAR": "semelhança mínima para reconhecer a voz do dono (padrão 0.5)",
    "JARVIS_CLAUDE_MODEL": "modelo do Claude do Jarvis: sonnet, opus ou haiku",
}


def _carregar(caminho: Path, vencer: bool = False) -> None:
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        k, v = linha.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if vencer:
            if k in AJUSTES:  # só os ajustes permitidos
                os.environ[k] = v
        else:
            os.environ.setdefault(k, v)


_carregar(ARQUIVO)
_carregar(AJUSTES_ARQ, vencer=True)


def ler_ajustes() -> dict[str, str]:
    return {k: os.environ.get(k, "") for k in AJUSTES}


def gravar_ajuste(chave: str, valor: str) -> str:
    """Grava um ajuste permitido em config.ajustes.env (vale ao reiniciar o Jarvis)."""
    chave = chave.strip().upper()
    if chave not in AJUSTES:
        raise ValueError(f"{chave} não está entre os ajustes que o Jarvis pode mudar")
    valor = " ".join(str(valor).split())[:300]  # uma linha só
    atuais: dict[str, str] = {}
    if AJUSTES_ARQ.exists():
        for linha in AJUSTES_ARQ.read_text(encoding="utf-8-sig").splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                atuais[k.strip()] = v.strip()
    atuais[chave] = valor
    AJUSTES_ARQ.write_text("# Ajustes feitos pelo próprio Jarvis a pedido do dono\n" +
                           "".join(f"{k}={v}\n" for k, v in atuais.items()), encoding="utf-8")
    return valor

EMPRESA = os.environ.get("JARVIS_EMPRESA", "Imobi")            # nome que o Jarvis usa para a empresa
DONO = os.environ.get("JARVIS_DONO", "chefe")                   # como o Jarvis chama o usuário
CIDADE = os.environ.get("JARVIS_CIDADE", "São Paulo")           # clima e notícias da região
LAT = os.environ.get("JARVIS_LAT", "-23.55")
LON = os.environ.get("JARVIS_LON", "-46.63")
PROJETO = os.environ.get("JARVIS_CLAUDE_DIR", str(Path.home() / "imobi"))   # pasta onde o Claude Code trabalha
if not Path(PROJETO).is_dir():
    # pasta ainda não sincronizada (OneDrive etc.): não derrubar o Jarvis, usar a reserva
    _reserva = os.environ.get("JARVIS_CLAUDE_DIR_RESERVA", "")
    _usar = _reserva if _reserva and Path(_reserva).is_dir() else str(Path.home())
    print(f"[config] pasta do projeto não encontrada ({PROJETO}); usando {_usar}", flush=True)
    PROJETO = _usar
ESCRITORIO = Path(os.environ.get("JARVIS_ESCRITORIO", str(Path(PROJETO) / "escritorio")))  # salas do escritório
_ESC_RESERVA = os.environ.get("JARVIS_ESCRITORIO_RESERVA", "").strip()
if not ESCRITORIO.is_dir() and _ESC_RESERVA and Path(_ESC_RESERVA).is_dir():
    ESCRITORIO = Path(_ESC_RESERVA)  # pasta do env não existe: usa a reserva (ex.: cópia lida pelo Habblaud)
SENHA = os.environ.get("JARVIS_SENHA", "jarvis bora trabalhar")  # frase de ativação depois das 2 palmas
SAUDACAO_NOME = os.environ.get("JARVIS_SAUDACAO_NOME", DONO)
# sistemas que a tela oferece para abrir no navegador do Jarvis: JSON [["Nome","https://..."], ...]
try:
    SISTEMAS = json.loads(os.environ.get("JARVIS_SISTEMAS", "") or "[]")
except ValueError:
    SISTEMAS = []
if not SISTEMAS:
    SISTEMAS = [["Google Agenda", "https://calendar.google.com/"], ["Gmail", "https://mail.google.com/"],
                ["Meta Ads", "https://adsmanager.facebook.com/"], ["Supabase", "https://supabase.com/dashboard"]]
NOTICIAS = os.environ.get("JARVIS_NOTICIAS", "")  # "Título=busca;Título=busca" (vazio = padrão com a cidade)


def para_tela() -> dict:
    """O que a tela (HUD) precisa saber desta instalação. Nada sensível."""
    return {"empresa": EMPRESA, "dono": DONO, "cidade": CIDADE, "lat": LAT, "lon": LON,
            "sistemas": SISTEMAS[:20]}
