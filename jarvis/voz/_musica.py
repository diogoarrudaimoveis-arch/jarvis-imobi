"""Música de inicialização do Jarvis, tocando em paralelo com a voz.

- Usa um fluxo de áudio próprio (não interrompe a fala, que usa o sd.play).
- abaixar(True) diminui o volume enquanto o Jarvis fala; parar() faz fade-out.
- Prioridade da faixa: voz\\assets\\jingle.mp3 (sua faixa licenciada) → jingle.wav →
  vinheta-heroi.wav (original, gerada por gerar_vinheta.py) → jingle-original.wav.
- Envia o volume da música para a tela (a esfera pulsa no ritmo durante a inicialização).
"""

from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

ASSETS = Path(__file__).resolve().parent / "assets"
ORDEM = ("jingle.mp3", "jingle.wav", "vinheta-heroi.wav", "jingle-original.wav")


def escolher_faixa() -> Path | None:
    for nome in ORDEM:
        p = ASSETS / nome
        if p.exists():
            return p
    return None


class Musica:
    def __init__(self, estado=None) -> None:
        self._stream = None
        self._lock = threading.Lock()
        self._vol = 1.0
        self._alvo = 1.0
        self._estado = estado
        self.faixa: Path | None = None

    @property
    def tocando(self) -> bool:
        return self._stream is not None and self._stream.active

    def tocar(self, faixa: Path | None = None, volume: float = 0.9) -> bool:
        import sounddevice as sd
        import soundfile as sf

        import os

        faixa = faixa or escolher_faixa()
        if not faixa:
            return False
        self.parar(fade=0)
        # Lê a faixa aos poucos (uma música inteira na memória ocuparia ~90 MB).
        arq = sf.SoundFile(str(faixa))
        sr, canais = arq.samplerate, min(2, arq.channels)
        limite = float(os.environ.get("JARVIS_MUSICA_SEG", "0") or 0)  # 0 = música inteira
        total = int(limite * sr) if limite > 0 else arq.frames
        fade_fim = int(2.5 * sr) if limite > 0 else int(0.3 * sr)
        fade_ini = int(0.4 * sr)
        self.faixa = faixa
        self._vol = self._alvo = volume
        pos = [0]
        base = volume

        def cb(out, frames, _time, _status):
            i = pos[0]
            n = max(0, min(frames, total - i))
            chunk = arq.read(n, dtype="float32", always_2d=True) if n else np.zeros((0, canais), "float32")
            n = len(chunk)
            if chunk.shape[1] < canais:
                chunk = np.repeat(chunk, canais, axis=1)
            chunk = chunk[:, :canais]
            # entrada e saída suaves; volume se aproxima do alvo sem estalos
            idx = np.arange(i, i + n)
            env = np.minimum(1.0, np.minimum((idx + 1) / fade_ini, (total - idx) / fade_fim))
            self._vol += (self._alvo - self._vol) * 0.25
            out[:n] = chunk * (env[:, None] * self._vol)
            if n < frames:
                out[n:] = 0
                raise sd.CallbackStop
            pos[0] = i + n
            if self._estado is not None:
                self._estado.set(musica=round(float(np.sqrt(np.mean(chunk ** 2))) * self._vol / max(base, 0.01), 4))

        def fim():
            arq.close()
            if self._estado is not None:
                self._estado.set(musica=0.0)

        with self._lock:
            self._stream = sd.OutputStream(samplerate=sr, channels=canais, blocksize=2048,
                                           callback=cb, finished_callback=fim)
            self._stream.start()
        return True

    def abaixar(self, sim: bool, nivel: float = 0.25) -> None:
        self._alvo = nivel if sim else 0.9

    def parar(self, fade: float = 0.6) -> None:
        import time

        with self._lock:
            s = self._stream
            self._stream = None
        if s is None:
            return
        if fade and s.active:
            self._alvo = 0.0
            time.sleep(fade)
        try:
            s.stop()
            s.close()
        except Exception:
            pass
        if self._estado is not None:
            self._estado.set(musica=0.0)
