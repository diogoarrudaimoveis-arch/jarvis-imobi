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


def _carregar(caminho: Path) -> None:
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        k, v = linha.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_carregar(ARQUIVO)

EMPRESA = os.environ.get("JARVIS_EMPRESA", "Imobi")            # nome que o Jarvis usa para a empresa
DONO = os.environ.get("JARVIS_DONO", "chefe")                   # como o Jarvis chama o usuário
CIDADE = os.environ.get("JARVIS_CIDADE", "São Paulo")           # clima e notícias da região
LAT = os.environ.get("JARVIS_LAT", "-23.55")
LON = os.environ.get("JARVIS_LON", "-46.63")
PROJETO = os.environ.get("JARVIS_CLAUDE_DIR", str(Path.home() / "imobi"))   # pasta onde o Claude Code trabalha
ESCRITORIO = Path(os.environ.get("JARVIS_ESCRITORIO", str(Path(PROJETO) / "escritorio")))  # salas do escritório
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
