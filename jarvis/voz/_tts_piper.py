"""Voz Piper (pt_BR faber, neural, local) para o Jarvis. Mesma interface da VozWindows.

Voz: voz\\vozes\\pt_BR-faber-medium.onnx (rhasspy/piper-voices, dataset CC0). Motor: piper-tts (GPL-3.0).
"""

from __future__ import annotations

import io
import re
import threading
import wave
from pathlib import Path

VOZ = Path(__file__).resolve().parent / "vozes" / "pt_BR-faber-medium.onnx"


class VozPiper:
    def __init__(self, modelo: Path = VOZ) -> None:
        from piper_tts import PiperVoice

        self._v = PiperVoice.load(str(modelo))
        self._lock = threading.Lock()
        self.nome = f"Piper {modelo.stem}"

    def sintetizar(self, texto: str) -> bytes:
        with self._lock:
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                self._v.synthesize_wav(texto, w)
            return buf.getvalue()

    def falar(self, texto: str) -> None:
        from openjarvis.speech import voice_io

        frases = [f for f in re.split(r"(?<=[.!?;:])\s+", texto.strip()) if f]
        prox: dict = {}

        def prepara(i):
            try:
                prox[i] = self.sintetizar(frases[i])
            except Exception as exc:  # noqa: BLE001
                prox[i] = exc

        if not frases:
            return
        prepara(0)
        for i in range(len(frases)):
            th = None
            if i + 1 < len(frases):
                th = threading.Thread(target=prepara, args=(i + 1,), daemon=True)
                th.start()
            audio = prox.pop(i, None)
            if isinstance(audio, bytes):
                voice_io.play_wav(audio)
            else:
                print(f"[voz] falhou: {audio}")
            if th:
                th.join()

    def fechar(self) -> None:
        pass


def disponivel() -> bool:
    try:
        import piper_tts  # noqa: F401
    except ImportError:
        return False
    return VOZ.exists()
