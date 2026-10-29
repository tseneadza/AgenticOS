"""Speaker verification — "is this Tony?" (voice-IN gate, 2026-08-14).

A lightweight, on-device, torch-free speaker-verification core. It turns a
raw utterance into a fixed-length voice embedding and scores it against an
enrolled voiceprint by cosine similarity, so the pipeline can reject audio
that isn't the enrolled speaker (TV, background chatter, other voices)
BEFORE it ever reaches STT (``osa_voice.pipeline._transcribe``).

Design goals (matching the rest of ``osa_voice``):
    * ZERO new dependencies — pure ``numpy``, which the pipeline already
      imports. No ``librosa``, no ``scipy``, no ``torch``.
    * Pure + mic-free — every function here is deterministic over in-memory
      PCM, so the unit tests (osa-voice-test-safety) never open a mic.
    * Fail-open at the edges — extraction returns ``None`` rather than
      raising on degenerate input; the caller treats ``None`` as "let it
      through" so verification can never brick voice input.

Embedding (52-ish dims, see ``EMBED_DIM``):
    per-frame MFCCs (drop c0) + first-difference deltas, then the mean AND
    std of each coefficient across the voiced frames, L2-normalized. Mean
    captures voice timbre; std captures dynamics. A single averaged MFCC
    vector (the naive approach) throws the dynamics away — this keeps them
    for the price of doubling the dimension.

Audio contract: 16 kHz mono int16 PCM bytes — exactly what
``_capture_utterance`` produces and ``_transcribe`` consumes.
"""
from __future__ import annotations

import time

import numpy as np

# ---- Feature-extraction constants (fixed; part of the on-disk contract) ---
VERSION = 1
SAMPLE_RATE = 16000
FRAME_MS = 25
HOP_MS = 10
FRAME_LEN = SAMPLE_RATE * FRAME_MS // 1000  # 400 samples
HOP_LEN = SAMPLE_RATE * HOP_MS // 1000      # 160 samples
N_FFT = 512
N_MELS = 26
N_MFCC = 13         # DCT coefficients computed; c0 is dropped below
FMIN = 20.0
FMAX = 8000.0       # Nyquist for 16 kHz
PREEMPH = 0.97
MIN_FRAMES = 30     # ~0.3 s of voiced audio; below this, embedding is unreliable

# Kept MFCCs after dropping c0 (energy) for mic-gain robustness.
_KEPT = N_MFCC - 1                 # 12
EMBED_DIM = 2 * 2 * _KEPT          # (mfcc+delta) x (mean+std) = 48


# --------------------------------------------------------------------------- #
# MFCC front-end (pure numpy)
# --------------------------------------------------------------------------- #
def _hz_to_mel(f: np.ndarray | float) -> np.ndarray | float:
    return 2595.0 * np.log10(1.0 + np.asarray(f) / 700.0)


def _mel_to_hz(m: np.ndarray | float) -> np.ndarray | float:
    return 700.0 * (10.0 ** (np.asarray(m) / 2595.0) - 1.0)


def _build_filterbank() -> np.ndarray:
    """Triangular mel filterbank, shape (N_MELS, N_FFT//2 + 1)."""
    mel_pts = np.linspace(_hz_to_mel(FMIN), _hz_to_mel(FMAX), N_MELS + 2)
    hz_pts = _mel_to_hz(mel_pts)
    bins = np.floor((N_FFT + 1) * hz_pts / SAMPLE_RATE).astype(int)
    bins = np.clip(bins, 0, N_FFT // 2)
    fb = np.zeros((N_MELS, N_FFT // 2 + 1), dtype=np.float32)
    for m in range(1, N_MELS + 1):
        left, center, right = bins[m - 1], bins[m], bins[m + 1]
        center = max(center, left + 1)
        right = max(right, center + 1)
        right = min(right, N_FFT // 2)
        for k in range(left, center):
            fb[m - 1, k] = (k - left) / max(center - left, 1)
        for k in range(center, right):
            fb[m - 1, k] = (right - k) / max(right - center, 1)
    return fb


def _build_dct() -> np.ndarray:
    """Orthonormal DCT-II matrix, shape (N_MFCC, N_MELS)."""
    m = np.arange(N_MELS)
    k = np.arange(N_MFCC).reshape(-1, 1)
    d = np.cos(np.pi * (2 * m + 1) * k / (2 * N_MELS)) * np.sqrt(2.0 / N_MELS)
    d[0] *= 1.0 / np.sqrt(2.0)
    return d.astype(np.float32)


_FILTERBANK = _build_filterbank()
_DCT = _build_dct()
_WINDOW = np.hamming(FRAME_LEN).astype(np.float32)


def _mfcc(pcm: np.ndarray) -> np.ndarray | None:
    """Compute MFCCs for int16 samples. Returns (n_frames, N_MFCC) or None."""
    if pcm.size < FRAME_LEN:
        return None
    x = pcm.astype(np.float32) / 32768.0
    # pre-emphasis
    x = np.append(x[0], x[1:] - PREEMPH * x[:-1])
    n_frames = 1 + (len(x) - FRAME_LEN) // HOP_LEN
    if n_frames < 1:
        return None
    idx = np.arange(FRAME_LEN)[None, :] + HOP_LEN * np.arange(n_frames)[:, None]
    frames = x[idx] * _WINDOW
    mag = np.abs(np.fft.rfft(frames, n=N_FFT))
    power = (mag ** 2) / N_FFT
    mel = np.maximum(power @ _FILTERBANK.T, 1e-10)
    return np.log(mel) @ _DCT.T  # (n_frames, N_MFCC)


# --------------------------------------------------------------------------- #
# Embedding + scoring
# --------------------------------------------------------------------------- #
def extract_embedding(pcm_bytes: bytes, sample_rate: int = SAMPLE_RATE) -> np.ndarray | None:
    """Turn raw utterance PCM into an L2-normalized voice embedding.

    Args:
        pcm_bytes: 16 kHz mono int16 PCM (as from ``_capture_utterance``).
        sample_rate: informational; the front-end is fixed at 16 kHz.

    Returns:
        A float32 vector of length ``EMBED_DIM``, or ``None`` when the audio
        is empty / too short to characterize (caller treats None as pass).
    """
    if not pcm_bytes:
        return None
    pcm = np.frombuffer(pcm_bytes, dtype=np.int16)
    mfcc = _mfcc(pcm)
    if mfcc is None or mfcc.shape[0] < MIN_FRAMES:
        return None
    mfcc = mfcc[:, 1:N_MFCC]  # drop c0 (energy) -> 12 coeffs
    delta = np.diff(mfcc, axis=0, prepend=mfcc[:1])
    feats = np.concatenate([mfcc, delta], axis=1)          # (n_frames, 24)
    emb = np.concatenate([feats.mean(axis=0), feats.std(axis=0)])  # (48,)
    norm = float(np.linalg.norm(emb))
    if norm < 1e-8:
        return None
    return (emb / norm).astype(np.float32)


def score_embedding(emb: np.ndarray, ref_embeddings: np.ndarray) -> float:
    """Max cosine similarity of ``emb`` against the enrolled embeddings.

    Both sides are L2-normalized, so cosine is a plain dot product. Using
    the MAX over several enrolled phrases (rather than a single centroid)
    tolerates phonetic variation between what was enrolled and what's said.
    """
    if ref_embeddings.ndim != 2 or ref_embeddings.shape[0] == 0:
        return 0.0
    return float(np.max(ref_embeddings @ emb))


def derive_threshold(
    embeddings: np.ndarray,
    k: float = 1.5,
    floor: float = 0.5,
    ceil: float = 0.92,
) -> float:
    """Pick an accept threshold from the SPREAD of the enrollment phrases.

    For each enrolled phrase we take its best cosine match to the OTHER
    phrases (leave-one-out self-similarity) — an estimate of "how alike are
    my own different utterances". The threshold sits ``k`` std-devs below
    the mean of those, clamped to [floor, ceil]. This makes "block from day
    one" data-derived per voice instead of a blind constant.
    """
    n = len(embeddings)
    if n < 2:
        return floor
    sim = embeddings @ embeddings.T
    np.fill_diagonal(sim, -1.0)
    loo = sim.max(axis=1)
    thr = float(loo.mean() - k * float(loo.std()))
    return float(np.clip(thr, floor, ceil))


# --------------------------------------------------------------------------- #
# Voiceprint persistence (.npz)
# --------------------------------------------------------------------------- #
def save_voiceprint(path: str, embeddings: list[np.ndarray], threshold: float) -> None:
    """Persist enrolled embeddings + derived threshold to ``path`` (.npz)."""
    from pathlib import Path

    p = Path(path).expanduser()
    p.parent.mkdir(parents=True, exist_ok=True)
    mat = np.stack(embeddings).astype(np.float32)
    np.savez(
        p,
        embeddings=mat,
        threshold=np.float32(threshold),
        version=np.int64(VERSION),
        embed_dim=np.int64(EMBED_DIM),
        created=np.float64(time.time()),
    )


def load_voiceprint(path: str) -> dict | None:
    """Load a voiceprint. Returns ``{"embeddings", "threshold"}`` or None.

    None on any problem (missing, corrupt, wrong shape, version mismatch) —
    the caller treats None as "no voiceprint => let audio through", so a bad
    file degrades to no-filter rather than a crash.
    """
    from pathlib import Path

    p = Path(path).expanduser()
    try:
        with np.load(p, allow_pickle=False) as d:
            emb = np.asarray(d["embeddings"], dtype=np.float32)
            thr = float(d["threshold"])
            ver = int(d["version"]) if "version" in d else VERSION
        if ver != VERSION or emb.ndim != 2 or emb.shape[1] != EMBED_DIM or emb.shape[0] < 1:
            return None
        return {"embeddings": emb, "threshold": thr}
    except Exception:  # noqa: BLE001 — any read/parse failure => no voiceprint
        return None
