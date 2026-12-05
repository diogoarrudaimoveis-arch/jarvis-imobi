"""jarvis-show · Jarvis Imobi

Espera duas palmas no microfone, toca a vinheta, cumprimenta em voz (pt-BR),
abre a web do Jarvis e inicia o chat por voz.

Uso (de C:\\jarvis):
    uv run python voz\\jarvis_show.py                 # espera as palmas
    uv run python voz\\jarvis_show.py --first-of-day  # só roda 1x por dia (tarefa de login)
    uv run python voz\\jarvis_show.py --calibrar      # mostra o volume, para ajustar
    uv run python voz\\jarvis_show.py --listar-mics   # lista os microfones
    uv run python voz\\jarvis_show.py --sem-palmas    # pula as palmas (teste)

Variáveis:
    JARVIS_CLAP_THRESH  pico mínimo de uma palma, de 0 a 1 (padrão 0.35)
    JARVIS_MIC          número ou parte do nome do microfone (padrão: o padrão do Windows)
    JARVIS_WAIT_MIN     minutos esperando as palmas antes de desistir (padrão 10)
    JARVIS_WEB_URL      página aberta (padrão http://127.0.0.1:8000)
    JARVIS_GREETING     frase dita depois da vinheta
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import numpy as np
import sounddevice as sd

ROOT = Path(__file__).resolve().parents[1]  # C:\jarvis
ASSETS = Path(__file__).resolve().parent / "assets"
STATE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "jarvis-imobi"

RATE = 16000
BLOCK = 320  # 20 ms
# Sem JARVIS_CLAP_THRESH: modo adaptativo (palma = estalo 8x acima do ruído de fundo, pico ≥ 0,06).
THRESH = float(os.environ.get("JARVIS_CLAP_THRESH", "0.06"))
ADAPTIVO = "JARVIS_CLAP_THRESH" not in os.environ
GAP_MIN, GAP_MAX = 0.15, 0.8  # intervalo entre as duas palmas (s)
REFRACTORY = 0.10  # ignora o "eco" logo depois de uma palma
WAIT_MIN = float(os.environ.get("JARVIS_WAIT_MIN", "10"))
WEB_URL = os.environ.get("JARVIS_WEB_URL", "http://127.0.0.1:8000")
GREETING = os.environ.get(
    "JARVIS_GREETING", "Bom dia, chefe. Todos os sistemas estão online. Em que posso ajudar?"
)


_MIC: list[int | None] = []


def pick_mic() -> int | None:
    # Escolhe 1 vez o microfone que realmente capta som (ver voz/_mic.py).
    if not _MIC:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from _mic import choose_mic

        _MIC.append(choose_mic())
    return _MIC[0]


def list_mics() -> None:
    default_in = sd.default.device[0]
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            mark = "*" if i == default_in else " "
            print(f"{mark} {i:3d}  {d['name']}  ({d['hostapi']})")


def calibrate(seconds: float = 15) -> None:
    print(f"Calibrando {seconds:.0f}s: fale, bata palmas, faça barulho normal. Limite atual: {THRESH}")
    with sd.InputStream(samplerate=RATE, channels=1, blocksize=BLOCK, device=pick_mic()) as s:
        end = time.time() + seconds
        while time.time() < end:
            data, _ = s.read(BLOCK)
            peak = float(np.abs(data).max())
            bar = "#" * int(peak * 50)
            flag = "  <-- palma?" if peak >= THRESH else ""
            print(f"{peak:5.2f} {bar}{flag}")
    print("Ajuste JARVIS_CLAP_THRESH um pouco abaixo do pico das palmas e acima da fala.")


def wait_for_double_clap(parar=None) -> bool:
    """True com 2 palmas, ou quando parar() ficar verdadeiro (ex.: comando digitado na tela)."""
    modo = "adaptativo" if ADAPTIVO else f"limite {THRESH}"
    print(f"Aguardando duas palmas ({modo}, até {WAIT_MIN:.0f} min)…")
    claps: list[float] = []
    noise = 0.005  # ruído de fundo (média móvel)
    deadline = time.time() + WAIT_MIN * 60
    with sd.InputStream(samplerate=RATE, channels=1, blocksize=BLOCK, device=pick_mic()) as s:
        while time.time() < deadline:
            if parar is not None and parar():
                return True
            data, _ = s.read(BLOCK)
            x = data[:, 0]
            peak = float(np.abs(x).max())
            rms = float(np.sqrt(np.mean(x * x)))
            now = time.time()
            # palma = estalo: pico bem acima do ruído de fundo e "pontudo" (pico ≫ média do bloco)
            is_clap = peak >= THRESH and peak > 8 * noise and peak > 3 * rms
            if peak > 5 * noise and peak >= THRESH * 0.6:
                print(f"  som: pico {peak:.3f} (ruído {noise:.3f}){'  → palma' if is_clap else ''}")
            if is_clap and (not claps or now - claps[-1] > REFRACTORY):
                claps = [c for c in claps if now - c <= GAP_MAX] + [now]
                if len(claps) >= 2 and GAP_MIN <= claps[-1] - claps[-2] <= GAP_MAX:
                    print("Duas palmas detectadas.")
                    return True
            elif not is_clap:
                noise = 0.98 * noise + 0.02 * rms
    print("Tempo esgotado sem palmas.")
    return False


def play_jingle() -> None:
    from openjarvis.speech.voice_io import play_audio_file

    for name in ("jingle.mp3", "jingle.wav", "jingle-original.wav"):
        p = ASSETS / name
        if p.exists():
            try:
                play_audio_file(p)
                return
            except Exception as exc:  # mp3 corrompido etc.
                print(f"[aviso] não consegui tocar {name}: {exc}")
    print("[aviso] nenhuma vinheta em voz\\assets")


def greet() -> None:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from _tts_windows import VozWindows

        v = VozWindows()
        v.falar(GREETING)
        v.fechar()
    except Exception as exc:
        print(f"[aviso] saudação por voz falhou: {exc}")


def start_voice_chat() -> None:
    # Abre uma janela nova do PowerShell com o chat por voz ligado ao Claude Code (sem chave de API).
    py = ROOT / ".venv" / "Scripts" / "python.exe"
    cmd = f"Set-Location '{ROOT}'; & '{py}' voz\\jarvis_claude.py"
    subprocess.Popen(
        ["powershell.exe", "-NoExit", "-Command", cmd],
        creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
    )


MARK = STATE / "ultimo-show.txt"


def already_ran_today() -> bool:
    today = dt.date.today().isoformat()
    return MARK.exists() and MARK.read_text(encoding="utf-8").strip() == today


def mark_ran_today() -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    MARK.write_text(dt.date.today().isoformat(), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description="Jarvis: acorda com duas palmas")
    ap.add_argument("--first-of-day", action="store_true", help="só roda na 1ª vez do dia")
    ap.add_argument("--calibrar", action="store_true")
    ap.add_argument("--listar-mics", action="store_true")
    ap.add_argument("--sem-palmas", action="store_true")
    ap.add_argument("--sem-chat", action="store_true", help="não abre o chat por voz")
    a = ap.parse_args()

    if a.listar_mics:
        list_mics()
        return 0
    if a.calibrar:
        calibrate()
        return 0
    if a.first_of_day and already_ran_today():
        print("Já rodou hoje.")
        return 0
    if not a.sem_palmas and not wait_for_double_clap():
        return 1
    mark_ran_today()
    play_jingle()
    if a.sem_chat:
        greet()
    else:
        # A conversa abre a tela (HUD) e diz a saudação.
        os.environ["JARVIS_SAUDACAO"] = GREETING
        start_voice_chat()
    return 0


if __name__ == "__main__":
    sys.exit(main())
