"""transcribe: audio file in, Markdown + JSON transcript out, via OpenAI gpt-transcribe."""

import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import openai

from . import audio
from .render import timestamp, to_markdown

MODEL = "gpt-transcribe"
USD_PER_MINUTE = 0.0045  # list price for gpt-transcribe in Oct 2026; only used for the estimate shown
PROMPT_TAIL_CHARS = 300
TURN_MAX_SECONDS = 120  # multi-track: longest turn sent in one request
# The repo; found when the CLI is installed with `uv tool install --editable .`.
# Glossaries live in conversations/ (conversations/keywords.txt is the base), next to the audio.
REPO = Path(__file__).resolve().parents[2]


class UsageError(RuntimeError):
    pass


def topic_keyword_files(source: Path) -> list[Path]:
    """keywords.txt files in the folders between the repo root and the audio, outermost first."""
    if not source.is_relative_to(REPO):
        return []
    folders = [d for d in reversed(source.parents) if d.is_relative_to(REPO) and d != REPO]
    return [d / "keywords.txt" for d in folders if (d / "keywords.txt").is_file()]


def load_keywords(paths: list[Path]) -> list[str]:
    """One term per line; blank lines and lines starting with '#' are ignored."""
    terms = []
    for path in paths:
        if not path.is_file():
            raise UsageError(f"keywords file not found: {path}")
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            term = line.strip()
            if not term or term.startswith("#"):
                continue
            if "<" in term or ">" in term:
                raise UsageError(f"{path}:{n}: keywords cannot contain '<' or '>'")
            if term not in terms:
                terms.append(term)
    return terms


def build_prompt(context: str | None, previous_text: str) -> str | None:
    """Optional user context plus the end of the previous chunk, so the model continues naturally across cuts."""
    tail = previous_text[-PROMPT_TAIL_CHARS:]
    if len(previous_text) > PROMPT_TAIL_CHARS and " " in tail:
        tail = tail.split(" ", 1)[1]  # don't start mid-word
    prompt = "\n\n".join(p for p in (context, tail.strip()) if p)
    return prompt or None


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def transcribe(
    source: Path,
    *,
    client: openai.OpenAI,
    keywords: list[str],
    languages: list[str],
    context: str | None,
    chunk_minutes: float,
    names: list[str] | None = None,
) -> dict:
    """Transcribe `source` chunk by chunk. Returns the transcript record; `complete` is False if it stopped early.

    A file with several tracks (from record-call: one speaker per track) is cut into turns instead,
    and each chunk is labelled with its speaker.
    """
    info = audio.probe(source)
    duration = info["duration_seconds"]
    track_count = len(info["audio_streams"])
    if track_count == 1:
        chunks = [(0, start, end) for start, end in
                  audio.plan_chunks(duration, audio.detect_silences(source), max_len=chunk_minutes * 60)]
        speakers = None
        log(f"{source.name}: {timestamp(duration)}, {len(chunks)} chunk(s)")
    else:
        speech = [audio.speech_intervals(audio.track_levels(source, t)) for t in range(track_count)]
        chunks = audio.plan_turns(speech, max_len=TURN_MAX_SECONDS)
        names = names or []
        speakers = [names[t] if t < len(names) else f"Track {t + 1}" for t in range(track_count)]
        log(f"{source.name}: {timestamp(duration)}, {track_count} tracks ({', '.join(speakers)}), {len(chunks)} turn(s)")
    sent = sum(end - start for _, start, end in chunks)
    log(f"Uploading {timestamp(sent)} of audio to OpenAI ({MODEL}), estimated cost ~US$ {sent / 60 * USD_PER_MINUTE:.2f}")

    record = {
        "source": {"file": source.name, "path": str(source), "sha256": audio.sha256(source), **info},
        "transcription": {
            "provider": "openai",
            "model": MODEL,
            "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "pipeline_version": version("transcribe"),
            "languages_hint": languages,
            "keywords": keywords,
            "context": context,
            "speakers": speakers,
            "chunk_count": len(chunks),
        },
        "complete": False,
        "error": None,
        "chunks": [],
    }

    previous_text = ""
    with tempfile.TemporaryDirectory(prefix="transcribe-") as tmp:
        for i, (track, start, end) in enumerate(chunks, 1):
            chunk_path = Path(tmp) / f"chunk-{i:03d}.flac"
            audio.extract_chunk(source, start, end, chunk_path, track=track)

            params = {"model": MODEL, "response_format": "json"}
            if keywords:
                params["keywords"] = keywords
            if languages:
                params["languages"] = languages
            if prompt := build_prompt(context, previous_text):
                params["prompt"] = prompt

            began = time.monotonic()
            try:
                with chunk_path.open("rb") as f:
                    result = client.audio.transcriptions.create(file=f, **params)
            except openai.OpenAIError as e:
                record["error"] = f"{type(e).__name__}: {e}"
                return record

            chunk = {"index": i, "start": round(start, 3), "end": round(end, 3)}
            if speakers:
                chunk |= {"track": track, "speaker": speakers[track]}
            record["chunks"].append(chunk | {
                "text": result.text,
                "languages": [lang.code for lang in (result.languages or [])],
                "usage": result.usage.model_dump() if result.usage else None,
            })
            previous_text = result.text or previous_text
            who = f" {speakers[track]}" if speakers else ""
            log(f"  [{i}/{len(chunks)}] {timestamp(start)}–{timestamp(end)}{who} done in {time.monotonic() - began:.0f}s")

    record["complete"] = True
    return record


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="transcribe", description=__doc__)
    p.add_argument("audio", type=Path, help="audio file (m4a, mp3, wav, ...) or a two-track .mka from record-call; never modified")
    p.add_argument("-k", "--keywords", type=Path, default=os.environ.get("TRANSCRIBE_KEYWORDS") or None,
                   help="extra file with one term per line to guide spelling (default: $TRANSCRIBE_KEYWORDS, else none); "
                        "keywords.txt files in the audio's folders inside the repo (e.g. conversations/keywords.txt) are always added")
    p.add_argument("-l", "--lang", default=os.environ.get("TRANSCRIBE_LANGUAGES", ""),
                   help="expected languages, comma-separated ISO codes, e.g. pt or pt,en (default: $TRANSCRIBE_LANGUAGES, else auto)")
    p.add_argument("-c", "--context", help="short description of the conversation, sent as a prompt (topic, names, jargon)")
    p.add_argument("-n", "--names", default=os.environ.get("TRANSCRIBE_NAMES", "Mic,Remote"),
                   help="speaker names for the tracks of a record-call file, comma-separated, mic first "
                        "(default: $TRANSCRIBE_NAMES, else Mic,Remote)")
    p.add_argument("-o", "--output-dir", type=Path, help="where to write <name>.md/.json (default: next to the audio)")
    p.add_argument("--chunk-minutes", type=float, default=10.0, help="max audio length per API request (default: 10)")
    p.add_argument("-f", "--force", action="store_true", help="overwrite existing transcript files")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    source: Path = args.audio.expanduser().resolve()
    out_dir = (args.output_dir or source.parent).expanduser()
    md_path, json_path = out_dir / f"{source.stem}.md", out_dir / f"{source.stem}.json"

    try:
        if not source.is_file():
            raise UsageError(f"file not found: {source}")
        if not args.force and (existing := [p for p in (md_path, json_path) if p.exists()]):
            raise UsageError(f"{existing[0]} already exists (use --force to overwrite)")
        audio.require_ffmpeg()
        keyword_files = ([args.keywords.expanduser()] if args.keywords else []) + topic_keyword_files(source)
        keywords = load_keywords(keyword_files)
        log(f"Keywords: {len(keywords)} terms from {', '.join(str(p) for p in keyword_files) or 'no file'}")
        languages = [code.strip() for code in args.lang.split(",") if code.strip()]
        client = openai.OpenAI(max_retries=3)
    except (UsageError, audio.MediaError, openai.OpenAIError) as e:
        log(f"error: {e}")
        return 2

    began = time.monotonic()
    try:
        record = transcribe(source, client=client, keywords=keywords, languages=languages,
                            context=args.context, chunk_minutes=args.chunk_minutes,
                            names=[n.strip() for n in args.names.split(",") if n.strip()])
    except audio.MediaError as e:
        log(f"error: {e}")
        return 1

    if not record["chunks"]:
        log(f"error: nothing transcribed — {record['error'] or 'no speech found'}")
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(to_markdown(record), encoding="utf-8")

    if not record["complete"]:
        log(f"error: {record['error']}")
        log(f"Partial transcript ({len(record['chunks'])}/{record['transcription']['chunk_count']} chunks) saved to {md_path}")
        return 1
    log(f"Done in {time.monotonic() - began:.0f}s → {md_path}")
    return 0
