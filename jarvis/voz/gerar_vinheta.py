"""Gera a vinheta ORIGINAL de inicialização do Jarvis (Jarvis Imobi).

Composição própria, feita do zero com síntese (numpy): riff de guitarra distorcida em power chords
(Mi–Sol–Lá–Ré, progressão genérica de rock), bateria (bumbo, caixa, chimbal), sweep de sintetizador
futurista e um acorde final com reverb. Não copia nenhuma gravação ou melodia existente.

Uso: python voz\\gerar_vinheta.py   → voz\\assets\\vinheta-heroi.wav (~16 s, 44,1 kHz, estéreo)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100
BPM = 132
BEAT = 60 / BPM
OUT = Path(__file__).resolve().parent / "assets" / "vinheta-heroi.wav"
rng = np.random.default_rng(7)


def t_axis(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def env_adsr(n: int, a=0.005, d=0.08, s=0.7, r=0.08) -> np.ndarray:
    e = np.ones(n) * s
    ai, di, ri = int(a * SR), int(d * SR), int(r * SR)
    ai = min(ai, n)
    e[:ai] = np.linspace(0, 1, ai)
    e[ai:ai + di] = np.linspace(1, s, len(e[ai:ai + di]))
    if ri and n > ri:
        e[-ri:] *= np.linspace(1, 0, ri)
    return e


def saw(f: float, t: np.ndarray) -> np.ndarray:
    return 2 * (t * f - np.floor(0.5 + t * f))


def lowpass(x: np.ndarray, alpha: float) -> np.ndarray:
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):  # 1 polo, simples
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def guitar_chord(root_hz: float, sec: float, palm=False) -> np.ndarray:
    t = t_axis(sec)
    detune = [0.997, 1.0, 1.004]
    x = sum(saw(root_hz * d, t) + 0.8 * saw(root_hz * 1.5 * d, t) + 0.5 * saw(root_hz * 2 * d, t)
            for d in detune)
    x = np.tanh(x * (6 if palm else 9))  # distorção
    x = lowpass(x, 0.18 if palm else 0.32)
    e = env_adsr(len(t), a=0.004, d=0.05 if palm else 0.2, s=0.25 if palm else 0.75, r=0.05)
    return x * e * 0.32


def kick(sec=0.35) -> np.ndarray:
    t = t_axis(sec)
    f = 120 * np.exp(-t * 18) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 0.9


def snare(sec=0.25) -> np.ndarray:
    t = t_axis(sec)
    noise = rng.uniform(-1, 1, len(t))
    tone = np.sin(2 * np.pi * 190 * t)
    return (0.75 * noise + 0.35 * tone) * np.exp(-t * 18) * 0.55


def hat(sec=0.06) -> np.ndarray:
    t = t_axis(sec)
    n = rng.uniform(-1, 1, len(t))
    n = n - lowpass(n, 0.5)  # agudos
    return n * np.exp(-t * 60) * 0.18


def place(buf: np.ndarray, x: np.ndarray, at: float, gain=1.0) -> None:
    i = int(at * SR)
    j = min(len(buf), i + len(x))
    if i < len(buf):
        buf[i:j] += x[: j - i] * gain


def main() -> None:
    total = 16.5
    mix = np.zeros(int(total * SR))

    # 0–2,9 s: sweep futurista + pulsos (introdução "power-up")
    t = t_axis(2.9)
    sweep = np.sin(2 * np.pi * np.cumsum(80 + 900 * (t / 2.9) ** 2) / SR)
    sweep *= (t / 2.9) ** 1.5 * 0.25
    place(mix, sweep, 0.0)
    for k in range(8):
        place(mix, np.sin(2 * np.pi * 880 * t_axis(0.05)) * np.exp(-t_axis(0.05) * 50) * 0.12,
              0.4 + k * 0.3)

    # 2,9 s em diante: riff (composição própria) — 4 compassos
    E, G, A, D = 82.41, 98.0, 110.0, 146.83
    riff = [(E, 1, True), (E, .5, True), (G, .5, False), (E, 1, True), (A, 1, False),
            (E, 1, True), (E, .5, True), (D, .5, False), (A, 1, False), (G, 1, False)]
    start = 2.9
    pos = start
    for _ in range(2):
        for note, beats, palm in riff:
            place(mix, guitar_chord(note, beats * BEAT * 0.95, palm), pos)
            pos += beats * BEAT
    riff_end = pos

    # bateria sobre o riff
    b = start
    while b < riff_end - 0.01:
        idx = round((b - start) / BEAT)
        place(mix, kick(), b) if idx % 2 == 0 else place(mix, snare(), b)
        place(mix, hat(), b)
        place(mix, hat(), b + BEAT / 2, 0.7)
        b += BEAT
    # virada de caixa
    for k in range(4):
        place(mix, snare(), riff_end - BEAT + k * BEAT / 4, 0.6 + k * 0.1)

    # final: acorde aberto em Mi + bumbo + prato, com reverb
    final = guitar_chord(E, 3.2) * 1.2
    place(mix, final, riff_end)
    place(mix, kick(0.6), riff_end, 1.1)
    crash = rng.uniform(-1, 1, int(2.5 * SR)) * np.exp(-t_axis(2.5) * 2.2) * 0.25
    place(mix, crash - lowpass(crash, 0.4), riff_end)
    # pad futurista por baixo do final
    tp = t_axis(3.2)
    pad = (np.sin(2 * np.pi * 329.63 * tp) + np.sin(2 * np.pi * 493.88 * tp)) * 0.06 * np.exp(-tp * 0.6)
    place(mix, pad, riff_end)

    # reverb simples (ecos)
    wet = np.zeros_like(mix)
    for delay, g in ((0.043, 0.35), (0.071, 0.28), (0.113, 0.22), (0.167, 0.15)):
        d = int(delay * SR)
        wet[d:] += mix[:-d] * g
    mix = mix + wet

    # fade e normalização
    fade = int(0.8 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.89
    stereo = np.stack([mix, np.roll(mix, int(0.012 * SR)) * 0.96], axis=1)  # leve abertura
    OUT.parent.mkdir(parents=True, exist_ok=True)
    sf.write(OUT, stereo, SR)
    print(f"Vinheta original gerada: {OUT} ({len(mix) / SR:.1f} s)")


if __name__ == "__main__":
    main()
