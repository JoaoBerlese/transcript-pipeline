# transcribe

**English** · [Português](README.pt-BR.md)

Transcribes recordings with OpenAI's `gpt-transcribe` model. It takes in-person conversations recorded on a phone or a voice recorder (`.m4a`, `.mp3`, `.wav`…) and calls recorded on the PC (a two-track `.mka`). It writes a readable `.md` and a `.json` with the raw result and metadata.

It was built for technical conversations in Brazilian Portuguese full of English terms, but it works with any language the model supports. The original audio is never modified.

- **The audio is sent to the OpenAI API.** Everyone uses their own key and pays for their own credits (~US$ 0.27 per hour of audio). See [Privacy and consent](#privacy-and-consent).
- **Platforms:** transcription is tested on Linux, Windows and macOS. Call recording (`record-call`) works on Linux and, through the BlackHole virtual audio driver, on macOS. See [Installation](#installation-on-each-computer).
- **How it was made:** with Claude Code, as an example of generative AI for useful personal tools. See [How this was built](#how-this-was-built).

## Layout

Recordings, transcripts and glossaries live in `conversations/`, inside the clone, by topic, with one folder per conversation:

```
conversations/
  keywords.txt                      base glossary, used for every conversation
  work/                             a topic: work conversations
    keywords.txt                    the topic's glossary
    2026-10-28_architecture-review/ one folder per conversation: audio, transcript and anything else that belongs to it
      2026-10-28_architecture-review.m4a
      2026-10-28_architecture-review.md
      2026-10-28_architecture-review.json
    2026-11-05_customer-call/       a call recorded on the PC: .mka (two tracks), .md and .json
  personal/                         another topic
    keywords.txt
```

- **`conversations/` is yours and never goes into this repository** (see `.gitignore`). To take your glossaries to another computer, it can be a **private** Git repository of your own, cloned into `conversations/`. If you do that, version only the `keywords.txt` files (and notes, if you like): audio and transcripts should not go into any Git repository.
- **New topic:** create `conversations/<topic>/`, with a `keywords.txt` if it has its own vocabulary. Subfolders are fine (e.g. `conversations/work/customer-x/`).
- **Layered glossary:** the CLI merges the `keywords.txt` of every folder between the repository root and the audio: the one in `conversations/`, then the topic's, and so on. General terms go in `conversations/`; names of people, customers and products go in the topic's.
- **Notes for Claude Code:** if it exists, `conversations/NOTES.md` is loaded by the repository's `CLAUDE.md`. It is the place for what only applies to you (your machines, past conversations, next steps).
- **One folder per conversation:** `conversations/<topic>/YYYY-MM-DD_short-topic/`, with the audio under the same name: the file copied from the phone or recorder, or the `.mka` that `record-call` writes there. The `.json` keeps the file's hash to identify the source.

## Quick start

First, on each computer: [Installation](#installation-on-each-computer). To check that everything is in place:

```bash
cd ~/dev/transcript-pipeline && git pull
which ffmpeg uv transcribe record-call && echo ${OPENAI_API_KEY:+key ok}
```

On Windows (PowerShell):

```powershell
cd ~\dev\transcript-pipeline; git pull
Get-Command ffmpeg, uv, transcribe | Select-Object Name, Source; if ($env:OPENAI_API_KEY) { 'key ok' }
```

The commands below are written for bash (Linux) and zsh (macOS). Most also run as they are in PowerShell; for the few that differ, see [Windows: PowerShell](#powershell). They run from the repository root. Each conversation gets its own folder, `conversations/<topic>/YYYY-MM-DD_short-topic/` (see [Layout](#layout)).

### In-person conversation (phone or recorder)

1. Record on a phone or a recorder following the [checklist](#in-person-recording-phone-or-recorder).
2. Create the folder and copy the audio into it, named after the folder (by cable or cloud, never through a messaging app):

   ```bash
   mkdir -p conversations/work/2026-11-04_architecture-review
   # copy the file to conversations/work/2026-11-04_architecture-review/2026-11-04_architecture-review.m4a
   ```

3. Transcribe. In `-c`, say who took part and name the people, customers and products that will come up:

   ```bash
   transcribe conversations/work/2026-11-04_architecture-review/2026-11-04_architecture-review.m4a -l en \
     -c "Architecture review of a telemetry platform with the tech lead and the product manager; they mention LTE-M, MQTT and Grafana"
   ```

4. Review the `.md` written to the same folder.

### Call on the PC (Teams, Meet; Linux and macOS)

On macOS, set up BlackHole once first (see [macOS](#macos)).

1. Put on your headset and check in **Settings → Sound** that the input is a USB or built-in mic, **never the Bluetooth headset's mic**, and that the output is the headset (on macOS, the Multi-Output Device with the headset and BlackHole).
2. **Before** joining the call, start recording and check the two devices the command shows:

   ```bash
   record-call conversations/work/2026-11-05_customer-call
   ```

   If you see `warning: the default mic is a Bluetooth headset`, stop (Ctrl+C), switch the mic and start again.
3. In Teams or Meet, use the same mic and the same output.
4. **After** leaving the call, stop recording with **Ctrl+C**.
5. Transcribe. In `-n`, give the track names, yours first and then whoever was on the other side:

   ```bash
   transcribe conversations/work/2026-11-05_customer-call/2026-11-05_customer-call.mka -l en -n "Me,Customer" \
     -c "Call with the customer about choosing between NB-IoT and LTE-M for a tracker"
   ```

6. Review the `.md`: each turn shows up as `[hh:mm:ss] **Name:** …`.

More in [Recording calls on the PC](#recording-calls-on-the-pc-teams-meet).

### Common problems

| Symptom | Fix |
|---|---|
| Playing the call recording, you only hear yourself | The player only plays the first track. Use `ffplay -nodisp -autoexit -ast a:1 file.mka` or, in VLC, Audio → Audio Track. |
| `already exists` | Nothing is overwritten. Pick another folder name or, to transcribe again, pass `--force` to `transcribe`. |
| A name or term came out wrong | Mention it in `-c` and add it to the topic's `keywords.txt`. Fix whatever is still wrong by hand in the `.md`. |
| `transcribe: command not found` or `record-call: command not found` | Run `uv tool install --editable . --force` at the repository root. |
| `ffmpeg, ffprobe not found on PATH` | Install ffmpeg (step 1 of [Installation](#installation-on-each-computer)) and open a new terminal. |
| A command or variable installed a moment ago is not found (Windows) | `winget` and `setx` only reach terminals opened afterwards. Open a new terminal. |
| `os error 4551` or `An Application Control policy has blocked this file` (Windows) | Smart App Control blocked uv's Python. See [Windows](#windows). |
| `record-call only works on Linux and macOS for now` | `record-call` has no Windows version yet. Recordings from a phone or recorder transcribe on any system. On Windows, the PC's mic can be recorded with ffmpeg (see [Windows](#recording-with-the-pcs-mic)). |
| `At least one output file must be specified` (ffmpeg), and the next line runs as a command of its own | A long command broke in two when pasted. Put the path in a variable (`$f = "..."`), as in [Recording with the PC's mic](#recording-with-the-pcs-mic). |

## Installation (on each computer)

The code lives on GitHub; the local setup (git, ffmpeg, uv, API key) is done once on each machine.

| Platform | `transcribe` (any recording) | `record-call` (calls) |
|---|---|---|
| **Linux** (Ubuntu 24.04, PipeWire) | tested | tested |
| **macOS** (macOS 27, Apple Silicon M2) | tested | tested, with BlackHole ([see below](#macos)) |
| **Windows** (Windows 11, PowerShell 5.1) | tested | to do; the PC's mic alone can be recorded with ffmpeg ([see below](#windows)) |

**1. Install git, ffmpeg and uv** for your platform:

- **Linux:**

  ```bash
  sudo apt install git ffmpeg
  curl -LsSf https://astral.sh/uv/install.sh | sh    # installs uv into ~/.local/bin
  ```

- **macOS**, with [Homebrew](https://brew.sh): `brew install git ffmpeg uv`
- **Windows:**

  ```powershell
  winget install Git.Git Gyan.FFmpeg astral-sh.uv Python.Python.3.12
  setx UV_PYTHON_PREFERENCE only-system    # makes uv use the python.org Python (see Windows, below)
  ```

  Then open a new terminal, so it sees the new commands.

**2. Clone and install:**

```bash
git clone https://github.com/JoaoBerlese/transcript-pipeline.git ~/dev/transcript-pipeline
cd ~/dev/transcript-pipeline
uv run pytest                     # checks the environment; spends no credits
uv tool install --editable .      # puts the `transcribe` and `record-call` commands on the PATH
```

On Windows (PowerShell does not expand `~` in arguments to other programs, such as git):

```powershell
git clone https://github.com/JoaoBerlese/transcript-pipeline.git "$HOME\dev\transcript-pipeline"
cd "$HOME\dev\transcript-pipeline"
uv run pytest
uv tool install --editable .
```

With `--editable`, the commands run straight from the repository's code: after a `git pull`, changes apply without reinstalling. Run `uv tool install --editable . --force` again only when `pyproject.toml` changes (dependencies, new commands or version).

**3. Create your `conversations/` folder**, with a base glossary from the example:

```bash
mkdir -p conversations && cp keywords.example.txt conversations/keywords.txt
```

On Windows (PowerShell):

```powershell
mkdir conversations; cp keywords.example.txt conversations\keywords.txt
```

Git ignores this folder in this repository (see [Layout](#layout)).

**4. Create an API key and export it.** The step-by-step guide (sign-up, credits, key and a free check) is in [`docs/openai-setup.md`](docs/openai-setup.md). On Linux and macOS, add the lines to your shell's startup file (`~/.bashrc` on Linux, `~/.zshrc` on macOS):

```bash
export OPENAI_API_KEY=sk-...
export TRANSCRIBE_LANGUAGES=en    # optional
export TRANSCRIBE_NAMES="Me,Remote"   # optional: track names for a call (mic first)
```

On Windows, `setx` saves each variable for your user. Run it once and open a new terminal:

```powershell
setx OPENAI_API_KEY sk-...
setx TRANSCRIBE_LANGUAGES en          # optional
setx TRANSCRIBE_NAMES "Me,Remote"     # optional
```

### Linux: call recording

To record calls on the PC, the system must run **PipeWire** with its PulseAudio server (`pipewire-pulse`). That is the default on Ubuntu 24.04, but check:

```bash
systemctl --user is-active pipewire pipewire-pulse wireplumber   # "active" three times
wpctl status                     # lists the devices; * marks the default
ffmpeg -hide_banner -sources pulse   # ffmpeg must see the sources (mics and "Monitor of ...")
```

If one of these services is missing, install it with `sudo apt install pipewire-pulse wireplumber` and log in again.

### macOS

Run on a MacBook Air M2 (Apple Silicon) with macOS 27, Homebrew's ffmpeg 7.1 and Python 3.12: `uv run pytest` passes, and real transcriptions through the API came out as expected: a 20 s `.m4a` matched the spoken text word for word (technical terms included), and a two-track `.mka` was cut into the right turns, each with the right speaker.

- **Installation:** Homebrew installs git, ffmpeg and uv (step 1); on Apple Silicon they go to `/opt/homebrew/bin`. The default shell is zsh, so the startup file is `~/.zshrc`. The bash commands in this README work in zsh unchanged.
- **Python:** uv uses Homebrew's Python 3.12 if there is one, or downloads it, as on Linux.

**Call recording.** macOS has no monitor of the audio output, so `record-call` captures the other side through [BlackHole](https://github.com/ExistentialAudio/BlackHole), a virtual audio driver. Set it up once:

1. Install it (it asks for your password, and may ask you to log out and in again):

   ```bash
   brew install --cask blackhole-2ch
   ```

2. Open **Audio MIDI Setup**, click **+** → **Create Multi-Output Device**, and tick your headset first and then **BlackHole 2ch**. With the headset as the primary device, also tick *Drift Correction* on BlackHole. This sends the sound to the headset and to BlackHole at the same time.
3. Before each call, select that Multi-Output Device as the output in **System Settings → Sound** and as the speaker in Teams/Meet. The mic stays your microphone (built-in or USB), never BlackHole.

Then `record-call` works as on Linux:

- track 1 (`mic`) is the default input (avfoundation's `default`), and track 2 (`remote`) is the first input whose name starts with `BlackHole`;
- `record-call --list` lists the audio inputs, by index and name, for `--mic`/`--remote`;
- the command stops if BlackHole is missing, warns if the default output does not look like a Multi-Output Device (the remote track would be silent) and warns about a Bluetooth mic;
- the first recording makes macOS ask whether the terminal may use the microphone (System Settings → Privacy & Security → Microphone).

The two tracks come from two CoreAudio devices in one `ffmpeg` process; they do not share a clock, so they may drift apart. The estimate is a fraction of a second per hour, which does not matter for cutting turns, but long calls have not been tested yet. Tested on the M2: a real 2-minute call with a wired headset (its mic as the input, the headset plus BlackHole as a Multi-Output Device for the output). Both tracks were recorded, the `mic` one from the headset and the `remote` one from BlackHole, and the transcript gave each line to the right speaker. The refusal without BlackHole was tested too.

**Mic level:** in that test the headset's mic peaked at 0 dB, the limit before clipping. If the voice is too loud, lower the input volume in **System Settings → Sound → Input**, aiming at peaks between -10 and -6 dB.

### Windows

`transcribe` was tested on Windows 11, in Windows PowerShell 5.1: the tests pass, and real recordings (from a phone and from `record-call`) came out with the same cuts as on Linux. Recording the PC's mic with ffmpeg also works (see [below](#recording-with-the-pcs-mic)); recording calls does not yet.

**Smart App Control.** With Smart App Control on (Windows 11), the Python that uv downloads does not run inside a virtual environment. uv gives the `.venv` an unsigned `python.exe` launcher, so Windows blocks it, and `uv run` fails with `os error 4551` ("An Application Control policy has blocked this file"). The python.org Python avoids this, because its launcher is signed, so Smart App Control can stay on. That is why step 1 installs `Python.Python.3.12` and sets `UV_PYTHON_PREFERENCE=only-system`. If a `.venv` was already created with uv's own Python, delete it, run `uv run pytest` again, and reinstall the commands with `uv tool install --editable . --force`.

#### PowerShell

Most commands in this README run as they are in PowerShell, `/` in paths included. Where they differ:

| bash / zsh | PowerShell 5.1 |
|---|---|
| `a && b` | `a; b` (or `a; if ($?) { b }`, to stop when `a` fails) |
| `\` at the end of a line, to continue the command | `` ` `` (backtick) |
| `export VAR=value` | `$env:VAR = "value"` (this terminal only) or `setx VAR value` (new terminals) |
| `mkdir -p a/b` | `mkdir a/b` (creates the parent folders too) |
| `which cmd` | `Get-Command cmd` |
| `~/dev/...` as an argument to another program (git…) | `"$HOME\dev\..."` |

#### Recording with the PC's mic

Until `record-call` exists on Windows, ffmpeg alone records the PC's mic: an in-person conversation around the computer, or a test of your own voice. This was tested on Windows 11 with a USB mic, and the transcript came out exact.

1. Find the mic's name. The list ends with `Error opening input file dummy`, which is expected:

   ```powershell
   ffmpeg -hide_banner -list_devices true -f dshow -i dummy
   ```

   Look for the lines that end in `(audio)`, such as `"Microphone (USB PnP Sound Device)" (audio)`.
2. Create the conversation folder and record into it. Keeping the path in a variable keeps the lines short, so they do not break when pasted:

   ```powershell
   mkdir conversations\work\2026-11-04_architecture-review
   $f = "conversations\work\2026-11-04_architecture-review\2026-11-04_architecture-review.flac"
   ffmpeg -f dshow -i "audio=Microphone (USB PnP Sound Device)" -ac 1 -ar 48000 -c:a flac $f
   ```

   Press **q** to stop. `-ac 1 -ar 48000` saves mono at 48 kHz, as `record-call` does on Linux.
3. Transcribe, in the same terminal:

   ```powershell
   transcribe $f -l en -c "Architecture review with the tech lead"
   ```

**Mic level:** if the voice comes out quiet, raise the mic's input volume in **Settings → System → Sound → Input**. Aim for peaks around -10 to -6 dB. In the test, a USB mic at the default volume peaked at only -23 dB over -75 dB of noise, and the transcript was still exact.

#### Call recording

`record-call` does not exist for Windows yet, and the command says so. ffmpeg cannot record the WASAPI loopback directly. Likely paths:

- a virtual cable (VB-CABLE) or "Stereo Mix", when the sound card offers it, through `ffmpeg -f dshow`;
- or a small helper that uses the WASAPI loopback.

Contributions are welcome (see [Contributing](#contributing)).

## In-person recording (phone or recorder)

Any app or device that records to an audio file will do: the recorder that comes with the phone (Android or iPhone), another recording app, or a portable recorder. `transcribe` accepts any format ffmpeg reads (`.m4a`, `.mp3`, `.wav`…).

The room matters more than the settings. In a noisy place, such as a reception area, the voice may end up only ~7 dB above the background noise.

**App settings (names vary):**

- **The highest quality available:** lossless, or AAC at 128 kbps or more. The API charges per minute, not by size, and the pipeline converts to 16 kHz mono FLAC anyway.
- **Recording mode, if there is one:**
  - the regular mode, for several people around a table;
  - an "interview" or stereo mode, for two people facing each other with the phone between them. Each mic takes one side, which may help separate speakers later.
  - The app's own transcription is not needed.
- **Bluetooth mic off.** Headset mics are narrowband and only pick up whoever wears the headset.
- **Noise suppression or "voice focus" off.** The model copes better with noise than with these filters' artifacts.

**When recording:**

- [ ] A closed room, away from corridors, entrances or a noisy air conditioner.
- [ ] The phone lying on the table, between the speakers, less than 1 m from each, away from the laptop fan.
- [ ] Something soft underneath (a notebook or a cloth) to muffle knocks on the table.
- [ ] **Do not disturb** on, because calls and notification vibrations get into the audio.

**To move it to the PC:** use a USB cable, AirDrop, Quick Share or a cloud drive with the original file. Do not send it through a messaging app (WhatsApp, Telegram…), which recompresses the audio.

## Recording calls on the PC (Teams, Meet)

Linux and macOS (see [Installation](#installation-on-each-computer); on macOS, set up BlackHole first, see [macOS](#macos)).

`record-call` records the call into a single `.mka` with **two** FLAC **tracks** (48 kHz, mono):

- **track 1 (`mic`):** the system's default mic, that is, you;
- **track 2 (`remote`):** the *monitor* of the default output (on macOS, BlackHole), that is, everything playing in the headset (the other people).

Since it captures the system audio, it works with any app or browser. Separate tracks tell reliably who spoke. With three or more people on the other side, though, the remote track is still mixed.

```bash
record-call conversations/work/2026-11-03_meeting    # records to .../2026-11-03_meeting/2026-11-03_meeting.mka; Ctrl+C to stop
record-call --list                               # lists the sources, for --mic/--remote
```

**Before each call:**

- [ ] **Use a headset.** With speakers, the mic picks up the other people, and their speech ends up on both tracks.
- [ ] **Be alone in the room**, or know what to expect. Someone next to you who is also on the call reaches both tracks: through their own mic into `remote`, and through yours into `mic`. Their speech then shows up twice, once under your name.
- [ ] In the app, use the **same mic and output** as the system defaults. Both are shown when `record-call` starts.
- [ ] **Do not use a Bluetooth headset's mic.** It switches the headset to call mode (HFP), which sounds worse and changes the audio output. Prefer a USB or built-in mic. `record-call` warns if the default mic is Bluetooth.
- [ ] Start recording before joining the call and stop it (Ctrl+C) after leaving. System notifications also get into the remote track.

**To listen:** most players only play the first track (the mic). To hear the remote one, use `ffplay -nodisp -autoexit -ast a:1 file.mka` or, in VLC, Audio → Audio Track.

To transcribe, pass the `.mka` to `transcribe`, with the name of each track (mic first):

```bash
transcribe conversations/work/2026-11-03_meeting/2026-11-03_meeting.mka -l en -n "Me,Customer" -c "Call with the customer about the tracker"
```

The result interleaves the turns by time, with the speaker's name:

```
[00:00:05] **Me:** For the tracker, the plan is to start with LTE-M.
[00:00:09] **Customer:** Right, and NB-IoT comes in the second phase.
```

## `transcribe` options

```bash
transcribe conversations/work/2026-10-28_architecture-review/2026-10-28_architecture-review.m4a -l en -c "The CTO and the tech lead agree on the platform architecture"
transcribe conversations/personal/2026-11-03_english-lesson/2026-11-03_english-lesson.m4a -l pt,en
```

The same command handles an in-person recording and a call's `.mka`. It writes the `.md` and the `.json` next to the audio (or to the folder given in `-o`). It never overwrites existing transcripts without `--force`.

| Option | What for |
|---|---|
| `-k, --keywords FILE` | Extra glossary (one term per line; format in [`keywords.example.txt`](keywords.example.txt)), added to the `keywords.txt` files in the folders between the root and the audio, which are always used. Default: `TRANSCRIBE_KEYWORDS`, or none. |
| `-l, --lang pt,en` | Expected languages. If omitted, detection is automatic. For mixed conversations, list both (e.g. `pt,en`). |
| `-c, --context TEXT` | Short description of the conversation: topic, participants and the names of people, customers and products mentioned. Sent to the model as a prompt; it gets names right that the glossary alone does not. |
| `-n, --names A,B` | Calls only (two-track `.mka`): who speaks on each track, mic first. Default: `TRANSCRIBE_NAMES`, or `Mic,Remote`. |
| `--chunk-minutes N` | Longest piece of audio sent to the API per request (default: 10). Does not apply to calls. |

## How it works

1. `ffprobe` reads the duration, and the script computes the SHA-256 of the original file.
2. `ffmpeg silencedetect` finds pauses, and the audio is split into pieces of up to 10 min, always cut at the longest pause near the limit so no word is split. The pause threshold is 5 dB below the recording's mean volume, so it also works in noisy places. Each piece is converted to lossless 16 kHz mono FLAC in a temporary folder.
3. Each piece goes to `gpt-transcribe` with the `keywords`, the languages and a prompt made of the context plus the end of the previous piece's text, for continuity.
4. The output:
   - **`.md`**: text with a `[hh:mm:ss]` mark at the start of each piece.
   - **`.json`**: hash and metadata of the source, the parameters used, and each piece's text, detected languages and usage.

**Calls (two-track `.mka`):** each track belongs to one person, so the audio is cut by speaking turn instead of 10-minute pieces.

1. Each track goes through a 100 Hz high-pass filter, which removes the mic's low hum. Then the level of each 100 ms window marks where there is speech: anything 10 dB above the track's noise floor, and never below -50 dB.
2. One person's speech joins into a turn until the other one starts talking. Interjections shorter than 1 s ("uh-huh") do not break the turn. A pause of 3 s or more, or a turn longer than 2 min, also closes the turn.
3. Only the turns go to the API, in chronological order, each with the end of the previous turn in the prompt. Silence is not sent.
4. In the `.md`, each turn becomes one line with time and name. In the `.json`, each piece records the track and the speaker.

If the API fails midway, what was already transcribed is saved and marked **INCOMPLETE**.

## Limitations

- `gpt-transcribe` returns text only. Timestamps exist per piece, not per sentence, and there is no speaker identification. In calls recorded with `record-call`, the speaker comes from the track. In in-person recordings, and with several people on the other side of a call (the remote track is mixed), speakers can be assigned later by an LLM.
- In calls, each turn is one request. The API bills per second rounded up, with a 2 s minimum, so the total ends up ~10% above the audio sent. It pays off, because silence is not sent.
- The estimated cost shown (US$ 0.0045/min) is the list price in Oct 2026 and is only a reference.

## Privacy and consent

- The audio and the context (`-c`) go to the OpenAI API, under the account of whoever transcribes. For work conversations, check whether your company allows it.
- Tell people the conversation is being recorded and ask for their consent.
- Nothing in `conversations/` goes into this repository. If you version your folder, use a private repository and keep audio and transcripts out of it.

## How this was built

This is a small personal tool, built in conversation with [Claude Code](https://claude.com/claude-code) from October 2026 on. It is also an example of generative AI used to build something useful for yourself:

- **The author decides; Claude Code does the legwork.** The author, an embedded/IoT engineer, described the goal and made the calls. Claude Code wrote the code, tests and docs, ran the CLI on real recordings, and measured the audio with ffmpeg (noise floor, leakage between tracks, sync) to back each decision with numbers.
- **It started big and was cut down.** The first vision, an `AGENTS.md` drafted with ChatGPT, had too much process. It was replaced by a single principle, simplicity first. What was still useful went to [`docs/future-ideas.md`](docs/future-ideas.md).
- **`CLAUDE.md` is the project's memory.** Every session starts from it: goal, principles, technical decisions with their reasons, and lessons. Personal notes (machines, past conversations, next steps) live in `conversations/NOTES.md`, outside this repository, and `CLAUDE.md` imports them. The same setup works for anyone who clones the repository.
- **Real data drove the design.** A fixed silence threshold (-35 dB) found no pauses in a noisy recording, so the threshold became relative to the mean volume. A laptop mic's hum below 150 Hz led to the 100 Hz high-pass in speech detection. A Bluetooth headset's mic cut the call track at ~8 kHz, so `record-call` now warns about it.
- **Tests never spend credits.** ffmpeg, `wpctl` and OpenAI are faked, and the suite runs in under a second.
- **Lessons about transcription quality:**
  - the glossary fixes the spelling of what the model heard well, but does not fix what it misheard;
  - naming people, customers and products in the context helps more;
  - the context must describe what the conversation actually covered, because a topic mentioned but not discussed turns into invented words;
  - run, read, rewrite the context and run again works.
- **The transcripts are the input for the next step.** They go as context to LLMs (Claude, ChatGPT) for summaries, decisions and follow-ups.

## Contributing

Improvements are welcome, especially `record-call` on Windows.

1. Fork the repository and create a branch.
2. Run `uv run pytest`. The tests fake ffmpeg and OpenAI and spend no credits.
3. Open a pull request.

Use generic examples in code, tests and docs: no names of real people, customers or projects. Docs are in English. `README.md` is the reference, and every change to it also goes into [`README.pt-BR.md`](README.pt-BR.md) in the same pull request. The project's decisions are in [`CLAUDE.md`](CLAUDE.md).

## Tests

```bash
uv run pytest
```

## License

[MIT](LICENSE).
