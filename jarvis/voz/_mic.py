"""Escolhe o microfone que realmente capta som (Jarvis Imobi).

Em alguns notebooks, a entrada "padrão" do PortAudio (MME nº 1) chega praticamente muda,
enquanto o Sound Mapper / DirectSound do mesmo microfone funcionam. Se JARVIS_MIC não estiver
definido, testa as entradas MME e DirectSound por 0,4 s e fica com a de maior volume.
"""

from __future__ import annotations

import os

import numpy as np
import sounddevice as sd

RATE = 16000


def _candidates() -> list[int]:
    out = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] < 1:
            continue
        api = sd.query_hostapis(d["hostapi"])["name"]
        if api in ("MME", "Windows DirectSound"):
            out.append(i)
    return out


def _level(idx: int) -> float:
    try:
        x = sd.rec(int(0.4 * RATE), samplerate=RATE, channels=1, device=idx, dtype="float32")
        sd.wait()
        return float(np.sqrt(np.mean(x * x)))
    except Exception:
        return -1.0


def choose_mic(verbose: bool = True) -> int | None:
    """Define sd.default.device de entrada e devolve o índice escolhido."""
    want = os.environ.get("JARVIS_MIC", "").strip()
    idx: int | None = None
    if want.isdigit():
        idx = int(want)
    elif want:
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0 and want.lower() in d["name"].lower():
                idx = i
                break
    if idx is None:
        levels = {i: _level(i) for i in _candidates()}
        good = {i: v for i, v in levels.items() if v > 0}
        if good:
            idx = max(good, key=good.get)
    if idx is not None:
        sd.default.device = (idx, sd.default.device[1])
        if verbose:
            print(f"[microfone] usando nº {idx}: {sd.query_devices(idx)['name']}")
    return idx
