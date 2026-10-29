"""Speaker verification — "is this Tony?" (voice-IN gate, 2026-08-14).

Covers the pure feature/scoring core (``osa_voice.speaker_id``) and the
pipeline gate (``VoiceService._passes_speaker_gate``). Every test synthesizes
in-memory PCM — no mic, no whisper, no Piper (osa-voice-test-safety).

The synthetic "speakers" are harmonic tones with distinct spectral envelopes;
MFCCs key on the spectral envelope, so same-envelope utterances embed close
together and different-envelope ones embed apart — the exact property the
gate relies on.
"""
from __future__ import annotations

import time

import numpy as np
import pytest

from core.constitution import DEFAULT_VOICE
from osa_voice import speaker_id
from osa_voice.pipeline import VoiceService


# --------------------------------------------------------------------------- #
# Synthetic speakers
# --------------------------------------------------------------------------- #
def _utterance(seed: int, f0: float, weights: list[float], dur: float = 1.0) -> bytes:
    """One synthetic utterance: harmonic stack at f0 with the given envelope."""
    sr = speaker_id.SAMPLE_RATE
    rng = np.random.default_rng(seed)
    n = int(sr * dur)
    t = np.arange(n) / sr
    sig = np.zeros(n, dtype=np.float64)
    for h, w in enumerate(weights, start=1):
        sig += w * np.sin(2 * np.pi * f0 * h * t + rng.uniform(0, 2 * np.pi))
    sig += 0.01 * rng.standard_normal(n)
    sig = sig / np.max(np.abs(sig)) * 0.7
    return (sig * 32767).astype(np.int16).tobytes()


# Speaker A ("me") vs Speaker B ("someone else / TV") — distinct envelopes.
_A_F0, _A_W = 120.0, [1.0, 0.6, 0.4, 0.2, 0.1]
_B_F0, _B_W = 205.0, [0.15, 0.35, 1.0, 0.6, 0.3]


def _speaker_a(seed: int) -> bytes:
    # small f0 jitter for realistic intra-speaker variation
    return _utterance(seed, _A_F0 + (seed % 5), _A_W, dur=0.9 + 0.05 * (seed % 3))


def _speaker_b(seed: int) -> bytes:
    return _utterance(seed, _B_F0 + (seed % 5), _B_W, dur=0.9 + 0.05 * (seed % 3))


def _svc(**over):
    cfg = {**DEFAULT_VOICE, "enabled": True, **over}
    return VoiceService(config=cfg, availability=lambda: (True, []))


# ═══════════════════════════════════════════════════════════════════════════
# Pure core: embeddings
# ═══════════════════════════════════════════════════════════════════════════
class TestEmbedding:
    def test_shape_and_norm(self):
        emb = speaker_id.extract_embedding(_speaker_a(1))
        assert emb is not None
        assert emb.shape == (speaker_id.EMBED_DIM,)
        assert emb.dtype == np.float32
        assert np.isclose(np.linalg.norm(emb), 1.0, atol=1e-5)

    def test_deterministic(self):
        pcm = _speaker_a(7)
        assert np.array_equal(
            speaker_id.extract_embedding(pcm), speaker_id.extract_embedding(pcm)
        )

    def test_empty_and_short_return_none(self):
        assert speaker_id.extract_embedding(b"") is None
        # a few ms of audio — below MIN_FRAMES
        tiny = (np.zeros(200, dtype=np.int16)).tobytes()
        assert speaker_id.extract_embedding(tiny) is None


# ═══════════════════════════════════════════════════════════════════════════
# Pure core: scoring separates speakers
# ═══════════════════════════════════════════════════════════════════════════
class TestScoring:
    def test_same_speaker_scores_higher_than_impostor(self):
        enrolled = np.stack([speaker_id.extract_embedding(_speaker_a(s)) for s in range(5)])
        a_self = speaker_id.score_embedding(speaker_id.extract_embedding(_speaker_a(99)), enrolled)
        b_cross = speaker_id.score_embedding(speaker_id.extract_embedding(_speaker_b(99)), enrolled)
        assert a_self > b_cross
        # and the derived threshold falls strictly between them (separable)
        thr = speaker_id.derive_threshold(enrolled)
        assert b_cross < thr <= a_self

    def test_derive_threshold_clamped(self):
        one = speaker_id.extract_embedding(_speaker_a(1))[None, :]
        assert speaker_id.derive_threshold(one) == 0.5  # <2 phrases -> floor


# ═══════════════════════════════════════════════════════════════════════════
# Pure core: persistence
# ═══════════════════════════════════════════════════════════════════════════
class TestVoiceprintIO:
    def test_roundtrip(self, tmp_path):
        embs = [speaker_id.extract_embedding(_speaker_a(s)) for s in range(4)]
        path = str(tmp_path / "vp.npz")
        speaker_id.save_voiceprint(path, embs, threshold=0.77)
        vp = speaker_id.load_voiceprint(path)
        assert vp is not None
        assert vp["embeddings"].shape == (4, speaker_id.EMBED_DIM)
        assert vp["threshold"] == pytest.approx(0.77, abs=1e-4)

    def test_missing_returns_none(self, tmp_path):
        assert speaker_id.load_voiceprint(str(tmp_path / "nope.npz")) is None

    def test_corrupt_returns_none(self, tmp_path):
        p = tmp_path / "bad.npz"
        p.write_bytes(b"not an npz file")
        assert speaker_id.load_voiceprint(str(p)) is None


# ═══════════════════════════════════════════════════════════════════════════
# Pipeline gate — fail-open contract + block/log modes
# ═══════════════════════════════════════════════════════════════════════════
class TestGate:
    def _enrolled_path(self, tmp_path) -> str:
        embs = [speaker_id.extract_embedding(_speaker_a(s)) for s in range(6)]
        thr = speaker_id.derive_threshold(np.stack(embs))
        path = str(tmp_path / "vp.npz")
        speaker_id.save_voiceprint(path, embs, thr)
        return path

    def test_disabled_passes_everything(self):
        svc = _svc(speaker_verify_enabled=False)
        # even obvious impostor audio passes when the gate is off
        assert svc._passes_speaker_gate(_speaker_b(1)) == (True, None)

    def test_enabled_but_not_enrolled_fails_open(self, tmp_path):
        svc = _svc(speaker_verify_enabled=True,
                   voiceprint_path=str(tmp_path / "absent.npz"),
                   speaker_verify_log="")
        passed, score = svc._passes_speaker_gate(_speaker_b(1))
        assert passed is True and score is None  # fail open, no voiceprint

    def test_empty_audio_passes(self, tmp_path):
        svc = _svc(speaker_verify_enabled=True,
                   voiceprint_path=self._enrolled_path(tmp_path),
                   speaker_verify_log="")
        assert svc._passes_speaker_gate(b"") == (True, None)

    def test_block_accepts_me_rejects_impostor(self, tmp_path):
        svc = _svc(speaker_verify_enabled=True, speaker_verify_mode="block",
                   voiceprint_path=self._enrolled_path(tmp_path),
                   speaker_verify_log="")
        passed_a, score_a = svc._passes_speaker_gate(_speaker_a(99))
        passed_b, score_b = svc._passes_speaker_gate(_speaker_b(99))
        assert passed_a is True
        assert passed_b is False
        assert score_a > score_b

    def test_log_mode_never_rejects_but_scores(self, tmp_path):
        log = tmp_path / "scores.jsonl"
        svc = _svc(speaker_verify_enabled=True, speaker_verify_mode="log",
                   voiceprint_path=self._enrolled_path(tmp_path),
                   speaker_verify_log=str(log))
        passed, score = svc._passes_speaker_gate(_speaker_b(99))
        assert passed is True          # log mode never rejects
        assert score is not None       # but it did score
        assert log.exists()            # and recorded the decision

    def test_threshold_override(self, tmp_path):
        # an impossible override (1.01) rejects even the enrolled voice
        svc = _svc(speaker_verify_enabled=True, speaker_verify_mode="block",
                   speaker_verify_threshold=1.01,
                   voiceprint_path=self._enrolled_path(tmp_path),
                   speaker_verify_log="")
        passed, _ = svc._passes_speaker_gate(_speaker_a(99))
        assert passed is False


# ═══════════════════════════════════════════════════════════════════════════
# Wake-burst gate — the wake TRIGGER itself, wired into _wake_loop
# ═══════════════════════════════════════════════════════════════════════════
class TestWakeBurstGate:
    """Drives the real _wake_loop for one burst; the gate itself is mocked so
    these assert only the loop WIRING (the pure gate is covered above)."""

    def _one_pass(self, svc, monkeypatch, heard: str):
        calls: dict = {"chat": [], "spoke": []}

        def _capture():
            if calls.get("captured"):
                svc._wake_stop.set()
                return b""
            calls["captured"] = True
            svc._last_capture_start = time.monotonic()
            return b"\x01"

        monkeypatch.setattr(svc, "_capture_utterance", _capture)
        monkeypatch.setattr(svc, "_transcribe", lambda audio, size=None: heard if audio else "")
        monkeypatch.setattr(svc, "_chat_turn", lambda text: calls["chat"].append(text) or "done")
        monkeypatch.setattr(
            svc, "speak",
            lambda text, blocking=False: calls["spoke"].append(text) or {"ok": True},
        )
        svc._wake_stop.clear()
        svc._wake_loop()
        t = svc._turn_thread
        if t is not None:
            t.join(timeout=2)
        return calls

    def test_rejected_bare_wake_earns_no_ack(self, monkeypatch):
        svc = _svc(speaker_verify_enabled=True, speaker_verify_wake=True)
        svc.start()
        monkeypatch.setattr(svc, "_passes_speaker_gate", lambda audio: (False, 0.1))
        calls = self._one_pass(svc, monkeypatch, "Osa")  # a TV saying "Osa"
        assert calls["spoke"] == []   # no "Yes?" ack
        assert calls["chat"] == []

    def test_passing_wake_runs_inline_command(self, monkeypatch):
        svc = _svc(speaker_verify_enabled=True, speaker_verify_wake=True)
        svc.start()
        monkeypatch.setattr(svc, "_passes_speaker_gate", lambda audio: (True, 0.9))
        calls = self._one_pass(svc, monkeypatch, "Osa, what time is it?")
        assert calls["chat"] == ["what time is it?"]

    def test_no_double_check_on_inline_command(self, monkeypatch):
        # wake burst verified once => command gate must NOT re-run on same audio
        svc = _svc(speaker_verify_enabled=True, speaker_verify_wake=True)
        svc.start()
        gate_calls: list = []
        monkeypatch.setattr(
            svc, "_passes_speaker_gate",
            lambda audio: gate_calls.append(audio) or (True, 0.9),
        )
        calls = self._one_pass(svc, monkeypatch, "Osa, what time is it?")
        assert calls["chat"] == ["what time is it?"]
        assert len(gate_calls) == 1

    def test_wake_gate_off_still_acks_bare_wake(self, monkeypatch):
        # default (speaker_verify_wake False): wake burst is NOT gated, so the
        # bare-wake ack fires as before even with an impostor score.
        svc = _svc(speaker_verify_enabled=True, speaker_verify_wake=False)
        svc.start()
        monkeypatch.setattr(svc, "_passes_speaker_gate", lambda audio: (False, 0.1))
        calls = self._one_pass(svc, monkeypatch, "Osa")
        assert calls["spoke"] == ["Yes?"]   # wake still acks; only the command gate applies
