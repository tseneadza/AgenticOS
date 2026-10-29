"""Voice enrollment — capture your voiceprint once (2026-08-14).

Run once on the Mac with the repo venv::

    cd ~/Codehome/AgenticOS
    ./.venv/bin/python -m osa_voice.enroll

It walks you through reading a few short phrases, extracts a voice embedding
from each (via the SAME ``_capture_utterance`` the live pipeline uses, so the
enrolled distribution matches runtime), derives an accept threshold from the
spread of your own phrases, and writes the voiceprint to
``voiceprint_path`` (default ``~/.agentic-os/voiceprint.npz``).

This is a standalone tool, not part of the sidecar — it opens the mic, so it
lives OUTSIDE the unit-tested pure core (``osa_voice.speaker_id``), which the
osa-voice-test-safety rule keeps mic-free.
"""
from __future__ import annotations

import argparse
import sys

from osa_voice import speaker_id

# A varied phrase set — different phonetic content per line so the derived
# threshold reflects genuine intra-speaker variation, not one repeated sound.
PHRASES = [
    "Osa, what's on my calendar today?",
    "The quick brown fox jumps over the lazy dog.",
    "Remind me to call the team at four o'clock.",
    "How's the weather looking this weekend?",
    "Play some music and turn the volume down a little.",
]


def _capture_one(service, prompt: str) -> bytes:
    """Prompt, then block in the pipeline's own VAD capture. b'' if nothing."""
    print(f"\n  > {prompt}")
    input("    Press Enter, then speak…")
    print("    Listening…")
    return service._capture_utterance()  # same path the runtime gate will see


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enroll your voice for OSA speaker verification.")
    parser.add_argument("--phrases", type=int, default=len(PHRASES),
                        help=f"how many phrases to record (default {len(PHRASES)})")
    parser.add_argument("--path", default=None,
                        help="output voiceprint path (default: voice config voiceprint_path)")
    parser.add_argument("--k", type=float, default=1.5,
                        help="threshold strictness: std-devs below intra-speaker mean (default 1.5)")
    parser.add_argument("--force", action="store_true",
                        help="overwrite an existing voiceprint without asking")
    args = parser.parse_args(argv)

    from osa_voice import get_service
    from osa_voice.config import voice_config

    cfg = voice_config()
    out_path = args.path or str(cfg.get("voiceprint_path", "~/.agentic-os/voiceprint.npz"))

    from pathlib import Path
    if Path(out_path).expanduser().exists() and not args.force:
        ans = input(f"\nVoiceprint already exists at {out_path}. Overwrite? [y/N] ").strip().lower()
        if ans not in ("y", "yes"):
            print("Aborted — existing voiceprint kept.")
            return 1

    ok, missing = _voice_deps_ok()
    if not ok:
        print(f"Missing voice deps: {', '.join(missing)}\n"
              f"Install them: ./.venv/bin/pip install -r requirements-voice.txt")
        return 2

    service = get_service()
    n = max(2, min(args.phrases, len(PHRASES)))
    print("=" * 64)
    print(f"  OSA voice enrollment — reading {n} short phrases.")
    print("  Speak naturally, at your normal distance from the mic.")
    print("=" * 64)

    embeddings: list = []
    idx = 0
    attempts = 0
    while len(embeddings) < n and attempts < n * 3:
        attempts += 1
        audio = _capture_one(service, PHRASES[idx % len(PHRASES)])
        emb = speaker_id.extract_embedding(audio)
        if emb is None:
            print("    ✗ Too short / no clear speech — let's try that one again.")
            continue
        embeddings.append(emb)
        idx += 1
        print(f"    ✓ Captured {len(embeddings)}/{n}.")

    if len(embeddings) < 2:
        print("\nNot enough usable audio captured — enrollment aborted.")
        return 3

    mat = _np_stack(embeddings)
    threshold = speaker_id.derive_threshold(mat, k=args.k)
    speaker_id.save_voiceprint(out_path, embeddings, threshold)

    # Self-check: how do the enrolled phrases score against each other?
    loo = _leave_one_out_scores(mat)
    print("\n" + "=" * 64)
    print(f"  Voiceprint saved: {out_path}")
    print(f"  Enrolled phrases: {len(embeddings)}")
    print(f"  Your phrases score {loo.min():.3f}–{loo.max():.3f} against each other.")
    print(f"  Derived accept threshold: {threshold:.3f}")
    print("=" * 64)
    print("\nTo turn the gate on, set in config/constitution.yaml under voice::\n")
    print("  voice:")
    print("    speaker_verify_enabled: true")
    print("    speaker_verify_mode: block   # or 'log' to calibrate without rejecting")
    print("\nThen restart the sidecar. Scores are logged to speaker_verify_log")
    print("(default ~/.agentic-os/voiceprint_scores.jsonl) so you can retune.")
    return 0


def _voice_deps_ok() -> tuple[bool, list[str]]:
    from osa_voice import voice_available
    return voice_available()


def _np_stack(embeddings: list):
    import numpy as np
    return np.stack(embeddings)


def _leave_one_out_scores(mat):
    import numpy as np
    sim = mat @ mat.T
    np.fill_diagonal(sim, -1.0)
    return sim.max(axis=1)


if __name__ == "__main__":
    sys.exit(main())
