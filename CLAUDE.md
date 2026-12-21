# CLAUDE.md — project context

Read this file before starting. It sums up the decisions already made.

Personal notes of whoever uses this clone (machines, conversations already transcribed, next steps), if they exist: @conversations/NOTES.md

## Goal

Produce **high-quality transcripts** of recorded conversations, to use later as context for LLMs (Claude, ChatGPT). The conversations are often technical, in Brazilian Portuguese with English terms (acronyms, products, vendor names), but any language the model supports works.

## Principles

- **Simplicity above all.** What matters is a good transcript. No elaborate processes, speculative abstractions or ADRs.
- **OpenAI in the cloud only.** No local ASR (Whisper/faster-whisper). The audio goes to the OpenAI API, and everyone uses their own key and credits.
- **Scope:** in-person conversations recorded on any phone or recorder (any format ffmpeg reads) and calls recorded on the PC (Teams/Meet) as two tracks.
- The original audio is never modified.

Ideas for later (speakers, LLM cleanup, a glossary with aliases) are in [`docs/future-ideas.md`](docs/future-ideas.md). They are reference only.

## Technical decisions

- **Model `gpt-transcribe`** (OpenAI, Oct 2026). It is OpenAI's recommendation for recorded audio and accepts `keywords` (glossary) and `languages`. It costs ~US$ 0.0045/min.
  - `gpt-4o-transcribe`, `gpt-4o-transcribe-diarize` and `whisper-1` are **deprecated**, shutting down on 2027-02-26.
  - **Accepted trade-off:** `gpt-transcribe` returns text only, with no per-sentence timestamps and no speakers. Timestamps exist only per piece or turn. In calls, the speaker comes from the track. In in-person recordings, an LLM can infer it later.
- **Splitting the audio:** pieces of up to 10 min, because the API limits each file to 25 MB. The cut falls in the middle of the longest pause within the 2 min before the limit, found by `ffmpeg silencedetect`. The pause threshold is relative: 5 dB below the mean volume (`volumedetect`). A fixed -35 dB threshold found no pause at all in a recording made in a noisy place (mean of -21 dB). Each piece becomes 16 kHz mono FLAC (lossless).
- **Continuity:** each piece's `prompt` carries the user's `--context` plus the last ~300 characters of the previous piece's text.
- **Two-track calls (`.mka` from `record-call`):** the speaker comes from the track (`-n/--names`, mic first). Instead of 10-minute pieces, each track is cut into **turns**:
  - Speech = 100 ms windows (after a 100 Hz high-pass) more than 10 dB above the noise floor (5th percentile), and never below -50 dB.
  - A turn lasts until the other track has ≥ 1 s of speech, until a pause of ≥ 3 s, or until it reaches 2 min.
  - Turns go in chronological order, and the prompt carries the end of the previous turn (from either speaker).
  - The code is in `audio.speech_intervals` and `audio.plan_turns`, and the same loop in `cli.transcribe` serves both cases.
- **Stack:** Python 3.12, `uv`, `argparse`; the only runtime dependency is `openai`. `ffmpeg`/`ffprobe` is a system dependency.
- **Platforms:** `transcribe` is tested on Linux (Ubuntu 24.04), Windows 11 (PowerShell 5.1) and macOS 27 (Apple Silicon M2), including a two-track `.mka` on macOS. On Windows, the README records the PC's mic with plain `ffmpeg -f dshow` (tested) until `record-call` exists there.
- **Call recording (`record-call`), Linux and macOS:** on Linux, a single `ffmpeg` process records two `pulse` inputs (through `pipewire-pulse`), the default mic (`default`) and the monitor of the default output (`@DEFAULT_MONITOR@`), into an `.mka` with two 48 kHz mono FLAC tracks, labelled `mic` and `remote` (with the device name). The single process keeps both tracks on the same clock. It assumes a headset (no echo). A Bluetooth headset's mic should not be used (HFP), and the command warns when it is the default.
  - **Other platforms:** the contract is the file. The rest of the CLI only reads the `.mka`, so it is enough to produce two tracks, `mic` and `remote`, on the same clock, or with a drift small enough not to matter for cutting turns (the accepted exception on macOS, below). `record.py` checks `sys.platform` and refuses anything but Linux and macOS with a clear message. A new platform adds its own path there, without touching the others. The likely direction for Windows is in the README.
  - **macOS:** there is no monitor of the output, so the remote side comes from BlackHole (a virtual audio driver), with the call's audio sent to a Multi-Output Device (headset + BlackHole). One `ffmpeg` process records two `avfoundation` inputs, `:default` (the default mic) and the first input named `BlackHole…` (found in `ffmpeg -f avfoundation -list_devices true`), downmixed to 48 kHz mono s16 FLAC. Default devices, transport (Bluetooth) and the default output come from `system_profiler SPAudioDataType -json`. It refuses to start without BlackHole and warns when the default output is not an aggregate/virtual device (the remote track would be silent). The two devices have separate clocks. The drift is estimated at a fraction of a second per hour, which does not matter for turns, but it has not been measured in a long call. Tested on an M2 in a real 2-minute call with a wired headset (its mic as input, headset + BlackHole as a Multi-Output Device): both tracks recorded, and the transcript gave each line to the right speaker. The headset's mic peaked at 0 dB, so the README tells macOS users how to lower the input level.

## Layout

```
src/transcribe/
  cli.py      # argparse, orchestration, API calls, writing the files
  record.py   # record-call: records a PC call (mic + monitor) into a two-track .mka
  audio.py    # ffprobe, sha256, silencedetect, cut plan, FLAC extraction; speech per track and turns
  render.py   # JSON (record) -> Markdown
tests/                     # ffmpeg, wpctl and OpenAI faked; spends no credits
keywords.example.txt       # example glossary, to copy to conversations/keywords.txt
conversations/             # each person's own, ignored by this repository's Git
  keywords.txt             # base glossary
  NOTES.md                 # personal notes, loaded by Claude Code (optional)
  <topic>/
    keywords.txt           # the topic's glossary, added to the base one
    YYYY-MM-DD_topic/      # one folder per conversation: audio (.m4a, .mp3… or .mka from a call), .md, .json
```

- **`conversations/` is not part of this repository.** Each person keeps recordings, transcripts, glossaries and notes there. It can be a private Git repository of their own, but audio and transcripts should not go into any Git repository.
- **Layered glossary:** the CLI merges the `keywords.txt` of each folder between the repository root and the audio (`conversations/keywords.txt`, then the topic's…), plus the file from `-k`/`TRANSCRIBE_KEYWORDS`, if any. General terms go in the base one; people, customers and products go in the topic's.
- **One folder per conversation:** `conversations/<topic>/YYYY-MM-DD_short-topic/YYYY-MM-DD_short-topic.m4a`. The original is not touched, and the `.json` keeps its hash.

Output, next to the audio or in `-o`:

- `<name>.md`: text with `[hh:mm:ss]` at the start of each piece; in calls, one line per turn, as `[hh:mm:ss] **Name:** …`.
- `<name>.json`: hash and metadata of the source, parameters, and, for each piece, text, languages and usage (in calls, also the track and the speaker).

## Lessons

- **Glossary and context:** `keywords` fixes the spelling of what the model hears well, but does not swap a misheard word for the right term. Naming people, customers and products in `-c` helps more. Even so, the model may **pull a name from the list** for a similar-sounding word, and results vary between runs. Some errors are left for manual review or LLM cleanup.
- **Context true to what was said:** `-c` must describe what the conversation actually covered. A topic mentioned but not discussed turns into invented words. Running once, reading, and rewriting the context for a second run gave better results.
- **Stuck request:** an upload may stall midway, and the `openai` client only gives up at its default timeout (600 s), succeeding on retry. A run that takes ~1 min may take ~12 min, without an error.
- **Bluetooth:** if the default mic is the Bluetooth headset's, the headset switches to HFP, and the mic track only reaches ~8 kHz. `record-call` warns about it.
- **Someone in the room:** a person next to the user who is also on the call reaches both tracks (their own mic into `remote`, the user's into `mic`), so their speech comes out twice, once under the user's name.
- **Listening to a recording:** common players only play the first track of the `.mka`. To hear the remote one, use `ffplay -ast a:1` or, in VLC, Audio → Audio Track.
- **Billing:** the API bills each request in seconds rounded up, with a 2 s minimum. In calls, the billed time ends up ~10–12% above the audio sent.
- **Windows, Smart App Control:** it blocks the unsigned `python.exe` launcher that uv puts in a `.venv` built on uv's own Python (`os error 4551`). The python.org Python has a signed launcher, so the README has Windows users install it and set `UV_PYTHON_PREFERENCE=only-system`, instead of turning Smart App Control off.
- **Windows, text from subprocesses:** without an explicit `encoding`, Python decodes a program's output with the locale's code page (cp1252), while ffmpeg writes UTF-8. A path with "Á" made `probe` fail. Always pass `encoding="utf-8"` to `subprocess.run` (and `encoding="utf-8"` to `read_text`/`write_text`).

## Conventions

- **Reply to the user in their language.** Code, comments, CLI messages and docs are in English. `README.md` is the reference, and `README.pt-BR.md` is its Portuguese version: every change to one goes into the other in the same change.
- **No real data in this repository.** README, `docs/`, code and tests use generic examples: roles such as "Me", "Customer", "tech lead" or person A/B, folders such as `work/`, and made-up projects. Names of real people, customers and projects stay in `conversations/`.
- No machine-specific absolute paths in code or docs.
- **Every platform gets its commands.** Docs show commands for bash (Linux) and zsh (macOS); where PowerShell (Windows 5.1, no `&&`, no `~` in arguments to other programs) differs, they also show the PowerShell form or point to the README's PowerShell table. Messages that tell the user what to install or run depend on `sys.platform`. Mark anything not run on a platform as untested.
- Tests must never spend API credits; use fake clients.
- Contributions by pull request, with `uv run pytest` passing.
