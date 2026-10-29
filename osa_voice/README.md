# osa_voice — OSA voice pipeline (Phase 14d)

Local, offline voice shell for OSA: **openWakeWord** ("osa") → **faster-whisper**
(STT) → the existing `/api/osa/chat` agent turn → **Piper** (TTS). Runs
**in-sidecar** (design doc §2, option A) as a background service behind a hard
feature flag, with extraction to a separate process as the 14f escape hatch.

## Status: SCAFFOLD

| Real today | Stubbed (`NotImplementedError`, caught — never crashes the sidecar) |
| --- | --- |
| `voice:` config block in `config/constitution.yaml` + `DEFAULT_VOICE` merge (`core/constitution.py`) | `_wake_loop` — openWakeWord rolling-buffer detection |
| `voice_available()` dep probe (never raises, lists missing pip names) | `_capture_utterance` — sounddevice + webrtcvad end-of-speech |
| `VoiceService` state machine: `disabled / idle / listening / transcribing / speaking / error`, `start/stop/push_to_talk/set_mute/state`, `mark()` latency stamps | `_transcribe` — faster-whisper worker thread |
| Sidecar startup hook (`_start_osa_voice`) + routes `GET /api/osa/voice/state`, `POST /api/osa/voice/ptt`, `POST /api/osa/voice/mute` | `_synthesize` — Piper playback, barge-in, captions-first |

The utterance→agent contract is fixed (see `pipeline.py` module docstring):
transcribed text POSTs through the **same `/api/osa/chat`** turn as typed
input (shared graph, persona, model routing, 14b confirm flow), then the
`reply` is synthesized.

`voice.enabled` defaults **false** and `push_to_talk_only` defaults **true**
(design §9 Q3 unresolved — no always-listening until Tony opts in).

## On-device setup (Tony)

1. Install the optional extras (declared, not installed, by 14d):
   `.venv/bin/pip install -r requirements-voice.txt`
2. Flip the flag in `config/constitution.yaml`: `voice.enabled: true`.
3. Restart the sidecar. The `_start_osa_voice` hook logs the service state;
   `GET /api/osa/voice/state` should show `deps_ok: true`.
4. Grant the macOS microphone permission when prompted (first live run).
5. Test a turn: `curl -X POST http://127.0.0.1:5130/api/osa/voice/ptt`
   (until the implementation pass lands, this returns the
   `not_implemented` 409 — that's the expected skeleton behaviour).
6. Mute any time: `curl -X POST http://127.0.0.1:5130/api/osa/voice/mute -H 'Content-Type: application/json' -d '{"mute": true}'`.

## Speaker verification — "is this Tony?" (2026-08-14)

An optional, on-device gate that rejects audio that isn't the enrolled voice
**before** it reaches STT — filtering TV, background chatter, and other
voices so they never become commands. Torch-free, **zero new dependencies**
(pure `numpy`); the core lives in `osa_voice/speaker_id.py`.

**How it works.** Each utterance → MFCCs (+deltas) → mean & std across voiced
frames → L2-normalized 48-d embedding. It's compared by cosine similarity
against an enrolled voiceprint (max over several enrolled phrases); below the
accept threshold, the audio is dropped before `_transcribe`. The gate slots
into `_passes_speaker_gate`, called on the **PTT command** path and the
**wake-loop command** path (including the wake-free follow-up window — the
riskiest injection point for a TV).

Optionally (`speaker_verify_wake: true`) the **wake-detection burst** itself
is gated too, so a TV/other voice saying "Osa" doesn't even earn the "Yes?"
ack. It's a separate flag because a bare wake is short audio and a rejected
wake is a *silent miss* — calibrate in `log` mode before turning it on. When
the wake burst is verified, the same buffer isn't re-checked at the command
stage (no double-log).

**Fail-open by contract.** Disabled, not-enrolled, too-short audio, or any
error → the audio passes through. Verification can never brick voice input.

**Enroll once** (standalone, opens the mic — not part of the sidecar):

```
cd ~/Codehome/AgenticOS
./.venv/bin/python -m osa_voice.enroll
```

Read the handful of phrases it prompts; it derives the accept threshold from
the spread of *your own* phrases (so "block from day one" is data-driven, not
a blind constant) and writes `~/.agentic-os/voiceprint.npz`.

**Turn it on** in `config/constitution.yaml` under `voice:`

```yaml
voice:
  speaker_verify_enabled: true
  speaker_verify_mode: block   # or 'log' to record scores without rejecting
  speaker_verify_wake: false   # true also gates the wake burst (a TV's "Osa"
                               # earns no "Yes?"); calibrate in log mode first
```

Every decision is appended to `speaker_verify_log`
(default `~/.agentic-os/voiceprint_scores.jsonl`: `score`, `threshold`,
`passed`, `mode`) so you can retune. `speaker_verify_threshold` (default 0 =
use the voiceprint's derived value) is an optional manual override.
Re-running `enroll` rewrites the voiceprint and is picked up **without** a
sidecar restart (mtime-invalidated cache).

## Latency budget (design §3.4, instrumented via `mark()`)

| Hop | Target |
| --- | --- |
| wake → listening | < 300 ms |
| end-of-speech → text | < ~1.5 s (small model) |
| text → first audio | < ~1 s (local reply; longer with Claude + tools) |

Captions render immediately so perceived latency stays low even when TTS lags.
