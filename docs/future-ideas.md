# Future ideas

What is still relevant from the initial vision (an `AGENTS.md` drafted with ChatGPT, long and with too much process). **None of this is required.** The current decisions are in [`CLAUDE.md`](../CLAUDE.md).

## Capture on the PC (Teams / Meet)

- Record **two separate tracks**: track 1 = local mic (you), track 2 = remote audio. This identifies speakers reliably, better than inferring them from mixed audio.
- **Done (2026-11-01):** `record-call` records a two-track `.mka` with PipeWire and FFmpeg (see the README).
- **Done (2026-11-01):** each track is cut into speaking turns, and `transcribe` interleaves the turns by time (see the README). This works around `gpt-transcribe`'s lack of per-sentence timestamps.
- Still open: separating voices when there are several people on the other side, because the remote track is mixed (see below).
- **Done (2026-12-21):** `record-call` on macOS, through BlackHole and `ffmpeg -f avfoundation` (see the README); a real call is still to confirm.
- Still open: `record-call` on Windows (see the README).

## Speaker separation in in-person recordings

- `gpt-4o-transcribe-diarize` labels speakers, but it is deprecated (2027-02-26) and accepts neither a prompt nor keywords.
- Simple alternative: ask an LLM to assign speakers to the already transcribed text.

## LLM cleanup ("clean" transcript)

- Keep the raw ASR text separate from the LLM-corrected version. The correction must never overwrite the raw text.
- The cleanup may fix punctuation, technical terms, proper names and speaker labels.
- It must **not** summarize, drop uncertain passages or make up content.

## Glossary

- Today it is a plain list (`keywords.txt`). If the need comes up, it can evolve into a canonical term plus aliases (e.g. "NB IoT" → "NB-IoT") and also feed the LLM cleanup.

## Later analysis

- Summaries, decisions, action items and a searchable corpus. All of these consume the transcript and must not change it.

## Open questions

- How does `gpt-transcribe` handle conversations mixing Portuguese and English (`-l pt` or `-l pt,en`)? Partial answer: with `-l pt,en`, a whole English sentence and the technical terms came out right in the call tests. A comparison with `-l pt` on a real conversation is still missing.
- Ideal piece size for in-person recordings: larger pieces give the model more context, and smaller ones carry less risk of errors or timeouts. In calls, the cut is by turn, up to 2 min.
