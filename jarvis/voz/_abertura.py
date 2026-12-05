"""Abertura do Jarvis: saudação pelo horário + clima da cidade + conexões + agenda + o que mudou enquanto o
usuário estava fora. Tudo local ou de fontes públicas (Open-Meteo); nada de dados pessoais sai do PC."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import _config

AQUI = Path(__file__).resolve().parent
MARCA = AQUI / "capturas" / "ultimo-uso.txt"  # última vez que o Jarvis estava aberto (atualizado a cada minuto)


def periodo(hora: int | None = None) -> str:
    h = time.localtime().tm_hour if hora is None else hora
    if 5 <= h < 12:
        return "Bom dia"
    if 12 <= h < 18:
        return "Boa tarde"
    if 18 <= h < 24:
        return "Boa noite"
    return "Boa madrugada"


def saudacao(base: str) -> str:
    """Troca o "Bom dia" fixo da frase de ativação pelo cumprimento da hora."""
    p = periodo()
    for fixo in ("Bom dia", "Boa tarde", "Boa noite", "Boa madrugada"):
        if base.startswith(fixo):
            return p + base[len(fixo):]
    return f"{p}, chefe! " + base


def ultima_vez() -> float:
    try:
        return float(MARCA.read_text().strip())
    except (OSError, ValueError):
        return 0.0


def marcar_presenca() -> None:
    """Thread: grava a hora a cada minuto (se o PC desligar de repente, sabemos até quando ele estava aberto)."""
    def loop():
        while True:
            try:
                MARCA.write_text(str(time.time()))
            except OSError:
                pass
            time.sleep(60)
    threading.Thread(target=loop, daemon=True, name="presenca").start()


def _clima() -> str:
    try:
        u = (f"https://api.open-meteo.com/v1/forecast?latitude={_config.LAT}&longitude={_config.LON}&current=temperature_2m,"
             "weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
             "&timezone=America%2FSao_Paulo&forecast_days=1")
        j = json.load(urllib.request.urlopen(u, timeout=6))
        desc = {0: "céu limpo", 1: "quase limpo", 2: "parcialmente nublado", 3: "nublado", 45: "neblina",
                61: "chuva fraca", 63: "chuva", 65: "chuva forte", 80: "pancadas de chuva", 81: "pancadas de chuva",
                95: "trovoadas"}.get(j["current"]["weather_code"], "")
        return (f"Em {_config.CIDADE} agora faz {round(j['current']['temperature_2m'])} graus{', ' + desc if desc else ''}; "
                f"hoje vai de {round(j['daily']['temperature_2m_min'][0])} a {round(j['daily']['temperature_2m_max'][0])}, "
                f"com {j['daily']['precipitation_probability_max'][0]} por cento de chance de chuva.")
    except Exception:  # noqa: BLE001
        return f"Não consegui ver o clima de {_config.CIDADE} agora."


def _conexoes() -> str:
    try:
        r = subprocess.run(["docker", "ps", "--format", "{{.Names}}|{{.Status}}"], capture_output=True, text=True,
                           timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        linhas = [ln.split("|", 1) for ln in r.stdout.strip().splitlines() if "|" in ln]
        nomes = {"jarvis-hud": "a tela", "codegraph": "o mapa do código", "habblaud": "o Habblaud"}
        ok = [nomes.get(n, n) for n, st in linhas if st.startswith("Up")]
        txt = "Conexões: " + (", ".join(ok) + " no ar" if ok else "nenhum container no ar")
    except Exception:  # noqa: BLE001
        txt = "Conexões: o Docker não respondeu"
    return txt + "; os conectores do Claude (Gmail, Drive e outros) carregam no primeiro pedido."


def _agenda() -> str:
    # Sem conector de agenda ainda (liga quando houver um conector de agenda).
    return "Agenda de hoje: ainda não tenho acesso à sua agenda; quando você ligar o Google Agenda, eu leio aqui."


def _enquanto_fora(desde: float) -> str:
    import _hud

    if not desde:
        return ""
    novas = []
    try:
        for sala in _hud.ESCRITORIO.iterdir():
            pasta = sala / "entregas"
            if pasta.is_dir():
                for f in pasta.iterdir():
                    if f.is_file() and f.stat().st_mtime > desde:
                        novas.append((_hud.NOMES.get(sala.name, sala.name), f.stem))
    except OSError:
        pass
    horas = (time.time() - desde) / 3600
    quando = f"{round(horas)} hora{'s' if round(horas) != 1 else ''}" if horas >= 1 else f"{max(1, round(horas * 60))} minutos"
    partes = [f"Enquanto você esteve fora, por {quando},"]
    if novas:
        salas = sorted({s for s, _ in novas})
        partes.append(f"saíram {len(novas)} entrega{'s' if len(novas) > 1 else ''} novas, em " + ", ".join(salas[:4]))
    else:
        partes.append("nenhuma entrega nova nas salas")
    cx = _hud.contar_caixas()
    if cx:
        tot = sum(c["n"] for c in cx)
        partes.append(f"e há {tot} pedido{'s' if tot > 1 else ''} esperando nas caixas de entrada, mais em {cx[0]['sala']}")
    return partes[0] + " " + " ".join(partes[1:]) + "."


def briefing(desde: float) -> str:
    if os.environ.get("JARVIS_ABERTURA", "1") == "0":
        return ""
    partes = [_clima(), _conexoes(), _agenda()]
    fora = _enquanto_fora(desde) if desde and time.time() - desde > 10 * 60 else ""
    if fora:
        partes.append(fora)
    return " ".join(p for p in partes if p)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(AQUI))
    print(saudacao("Bom dia, chefe! JARVIS online."))
    print(briefing(time.time() - 5 * 3600))
