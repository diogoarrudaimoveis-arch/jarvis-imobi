"""Voz do Windows (Daniel/Maria, pt-BR) para o Jarvis: leve, offline e instantânea.

Mantém um PowerShell aberto (tts_windows.ps1) e pede um .wav por frase; toca com o play_wav do
OpenJarvis (que o _hud substitui para a esfera mexer com o som).
"""

from __future__ import annotations

import base64
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent


class VozWindows:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._p = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(HERE / "tts_windows.ps1")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        first = (self._p.stdout.readline() or "").strip()
        if not first.startswith("pronto"):
            raise RuntimeError(f"voz do Windows não iniciou: {first}")
        self.nome = first[len("pronto "):]
        self._dir = Path(tempfile.mkdtemp(prefix="jarvis-voz-"))
        self._n = 0

    def sintetizar(self, texto: str) -> bytes:
        with self._lock:
            self._n += 1
            out = self._dir / f"fala-{self._n % 8}.wav"
            b64 = base64.b64encode(texto.encode("utf-8")).decode("ascii")
            self._p.stdin.write(f"{b64}\t{out}\n")
            self._p.stdin.flush()
            resp = (self._p.stdout.readline() or "").strip()
            if not resp.startswith("ok"):
                raise RuntimeError(resp or "voz do Windows parou")
            return out.read_bytes()

    def falar(self, texto: str) -> None:
        """Fala frase por frase: sintetiza a próxima enquanto toca a atual."""
        from openjarvis.speech import voice_io

        frases = [f for f in re.split(r"(?<=[.!?;:])\s+", texto.strip()) if f]
        if not frases:
            return
        prox: dict = {}

        def prepara(i):
            try:
                prox[i] = self.sintetizar(frases[i])
            except Exception as exc:  # noqa: BLE001
                prox[i] = exc

        prepara(0)
        for i in range(len(frases)):
            th = None
            if i + 1 < len(frases):
                th = threading.Thread(target=prepara, args=(i + 1,), daemon=True)
                th.start()
            audio = prox.pop(i, None)
            if isinstance(audio, Exception) or audio is None:
                print(f"[voz] falhou: {audio}")
            else:
                voice_io.play_wav(audio)  # chama o play_wav atual (com a esfera)
            if th:
                th.join()

    def fechar(self) -> None:
        try:
            self._p.stdin.close()
            self._p.terminate()
        except Exception:
            pass


def disponivel() -> bool:
    return os.name == "nt" and (HERE / "tts_windows.ps1").exists()
