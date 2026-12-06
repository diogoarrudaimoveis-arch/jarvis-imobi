"""Reconhecimento de quem está falando (Jarvis Imobi).

- Modelo: WeSpeaker ResNet34 (VoxCeleb, CC-BY-4.0), ONNX, ~26 MB, roda na CPU em ~0,1-0,3 s.
- Guarda SÓ a "impressão" numérica da voz (embedding de 256 números) em voz/locutores/<nome>.npy.
  Nenhum áudio é salvo. É dado biométrico (LGPD): fica só neste PC e sai com "apague minha voz".
- Sem torchaudio: o fbank (80 bandas, 25 ms / 10 ms, estilo Kaldi) é calculado aqui com numpy.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

import numpy as np

PASTA = Path(__file__).resolve().parent / "locutores"
REPO = "Wespeaker/wespeaker-voxceleb-resnet34-LM"
ARQ = "voxceleb_resnet34_LM.onnx"
LIMIAR = float(os.environ.get("JARVIS_VOZ_LIMIAR", "0.5"))  # semelhança mínima para dizer "é fulano"

_sessao = None
_trava = threading.Lock()


def _modelo():
    global _sessao
    with _trava:
        if _sessao is None:
            import onnxruntime as ort
            from huggingface_hub import hf_hub_download

            try:
                caminho = hf_hub_download(REPO, ARQ, local_files_only=True)
            except Exception:  # noqa: BLE001
                caminho = hf_hub_download(REPO, ARQ)  # 26 MB, uma vez só
            op = ort.SessionOptions()
            op.intra_op_num_threads = 2  # leve: não disputa a CPU com o Whisper
            _sessao = ort.InferenceSession(caminho, op, providers=["CPUExecutionProvider"])
        return _sessao


# ------------------------------------------------------------------ fbank estilo Kaldi
_MEL = None


def _banco_mel(n_fft: int = 512, sr: int = 16000, n_mel: int = 80, f_min: float = 20.0) -> np.ndarray:
    global _MEL
    if _MEL is None:
        mel = lambda f: 1127.0 * np.log(1.0 + f / 700.0)  # noqa: E731
        lo, hi = mel(f_min), mel(sr / 2)
        centros = np.linspace(lo, hi, n_mel + 2)
        freqs = mel(np.arange(n_fft // 2 + 1) * sr / n_fft)
        banco = np.zeros((n_mel, n_fft // 2 + 1), dtype=np.float32)
        for m in range(n_mel):
            esq, meio, dir_ = centros[m], centros[m + 1], centros[m + 2]
            sobe = (freqs - esq) / (meio - esq)
            desce = (dir_ - freqs) / (dir_ - meio)
            banco[m] = np.maximum(0.0, np.minimum(sobe, desce))
        _MEL = banco
    return _MEL


def fbank(audio: np.ndarray, sr: int = 16000) -> np.ndarray:
    """audio float32 em [-1, 1] → (frames, 80) log-mel com média removida (CMN)."""
    x = audio.astype(np.float64) * 32768.0
    n, passo = int(0.025 * sr), int(0.010 * sr)
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    qtd = 1 + (len(x) - n) // passo
    idx = np.arange(n)[None, :] + passo * np.arange(qtd)[:, None]
    q = x[idx]
    q = q - q.mean(axis=1, keepdims=True)                       # remove DC
    q = np.concatenate([q[:, :1] * (1 - 0.97), q[:, 1:] - 0.97 * q[:, :-1]], axis=1)  # pré-ênfase
    q = q * np.hamming(n)[None, :]
    espec = np.abs(np.fft.rfft(q, n=512, axis=1)) ** 2
    f = np.log(np.maximum(espec @ _banco_mel().T, np.finfo(np.float32).eps))
    return (f - f.mean(axis=0, keepdims=True)).astype(np.float32)


def impressao(audio: np.ndarray) -> np.ndarray | None:
    """Embedding normalizado da voz (None se o áudio for curto demais: < 1 s)."""
    if audio is None or audio.size < 16000:
        return None
    feats = fbank(audio)[None, :, :]
    e = _modelo().run(None, {"feats": feats})[0][0]
    return e / (np.linalg.norm(e) + 1e-9)


# ------------------------------------------------------------------ cadastro e identificação
def cadastrados() -> dict[str, np.ndarray]:
    out = {}
    if PASTA.is_dir():
        for p in PASTA.glob("*.npy"):
            try:
                v = np.load(p)
                out[p.stem] = v / (np.linalg.norm(v) + 1e-9)
            except Exception:  # noqa: BLE001
                pass
    return out


def cadastrar(nome: str, audios: list[np.ndarray]) -> int:
    """Junta as impressões das falas e salva. Devolve quantas falas foram usadas."""
    embs = [e for e in (impressao(a) for a in audios) if e is not None]
    if not embs:
        return 0
    PASTA.mkdir(exist_ok=True)
    nome = "".join(c for c in nome if c.isalnum() or c in " -_").strip() or "dono"
    media = np.mean(embs, axis=0)
    np.save(PASTA / f"{nome}.npy", media / (np.linalg.norm(media) + 1e-9))
    return len(embs)


def apagar(nome: str | None = None) -> int:
    n = 0
    for p in (PASTA.glob("*.npy") if PASTA.is_dir() else []):
        if nome is None or p.stem.lower() == nome.lower():
            p.unlink()
            n += 1
    return n


def identificar(audio: np.ndarray) -> tuple[str | None, float]:
    """(nome, semelhança) do cadastrado mais parecido; nome=None se abaixo do limiar."""
    base = cadastrados()
    if not base:
        return None, 0.0
    e = impressao(audio)
    if e is None:
        return None, 0.0
    nome, sim = max(((n, float(np.dot(e, v))) for n, v in base.items()), key=lambda t: t[1])
    return (nome if sim >= LIMIAR else None), round(sim, 3)
