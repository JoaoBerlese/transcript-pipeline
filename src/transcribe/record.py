"""record-call: record a call on the PC as one .mka with two tracks.

Track 1 ("mic") is your microphone; track 2 ("remote") is what plays on the default output (the
other people in Teams/Meet). Works with any app, since it captures the system audio through
PipeWire's PulseAudio server. Use headphones, or the remote voices leak into the mic track.
Stop with Ctrl+C.
"""

import argparse
import signal
import subprocess
import sys
from pathlib import Path

from . import audio
from .render import timestamp

DEFAULT_MIC = "default"  # the default input in Settings > Sound
DEFAULT_REMOTE = "@DEFAULT_MONITOR@"  # the monitor of the default output: everything you hear
SAMPLE_RATE = 48000
TRACKS = ("mic", "remote")


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def recording_path(folder: Path) -> Path:
    """One folder per conversation: <folder>/<folder name>.mka."""
    return folder / f"{folder.name}.mka"


def default_device(kind: str) -> tuple[str, str] | None:
    """(node.name, node.description) of the default PipeWire source or sink, or None if wpctl is unavailable."""
    target = {"source": "@DEFAULT_AUDIO_SOURCE@", "sink": "@DEFAULT_AUDIO_SINK@"}[kind]
    try:
        out = subprocess.run(["wpctl", "inspect", target], capture_output=True, encoding="utf-8", errors="replace",
                             check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    props = {}
    for line in out.splitlines():
        key, sep, value = line.strip().lstrip("* ").partition(" = ")
        if sep:
            props[key] = value.strip('"')
    if "node.name" not in props:
        return None
    return props["node.name"], props.get("node.description", props["node.name"])


def ffmpeg_command(mic: str, remote: str, dest: Path, labels: dict[str, str]) -> list[str]:
    """Both inputs in one ffmpeg process, so the tracks share a clock and stay in sync."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats"]
    for device in (mic, remote):
        cmd += ["-f", "pulse", "-thread_queue_size", "1024", "-channels", "1",
                "-sample_rate", str(SAMPLE_RATE), "-i", device]
    cmd += ["-map", "0:a", "-map", "1:a", "-c:a", "flac"]
    for i, track in enumerate(TRACKS):
        cmd += [f"-metadata:s:a:{i}", f"title={track}", f"-metadata:s:a:{i}", f"device={labels[track]}"]
    return cmd + [str(dest)]


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="record-call", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path, nargs="?",
                   help="conversation folder, e.g. conversations/work/2026-11-03_meeting; "
                        "the recording is saved as <folder>/<folder name>.mka")
    p.add_argument("--mic", default=DEFAULT_MIC, help="PulseAudio source for your voice (default: the system's default input)")
    p.add_argument("--remote", default=DEFAULT_REMOTE,
                   help="PulseAudio source for the other side (default: monitor of the system's default output)")
    p.add_argument("--list", action="store_true", help="list the available sources and exit")
    args = p.parse_args(argv)
    if not args.list and args.folder is None:
        p.error("the folder argument is required")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not sys.platform.startswith("linux"):
        log("error: record-call only works on Linux for now (it records through PipeWire); "
            "see the README for the likely path on macOS and Windows")
        return 2
    try:
        audio.require_ffmpeg()
    except audio.MediaError as e:
        log(f"error: {e}")
        return 2
    if args.list:
        return subprocess.run(["ffmpeg", "-hide_banner", "-sources", "pulse"]).returncode

    folder = args.folder.expanduser().resolve()
    dest = recording_path(folder)
    if dest.exists():
        log(f"error: {dest} already exists; recordings are never overwritten")
        return 2

    labels = {"mic": args.mic, "remote": args.remote}
    if args.mic == DEFAULT_MIC and (source := default_device("source")):
        labels["mic"] = source[1]
        if source[0].startswith("bluez_input"):
            log("warning: the default mic is a Bluetooth headset; it switches the headset to low-quality "
                "call mode (HFP). Prefer a USB/built-in mic, both here and in Teams/Meet.")
    if args.remote == DEFAULT_REMOTE and (sink := default_device("sink")):
        labels["remote"] = f"monitor of {sink[1]}"

    folder.mkdir(parents=True, exist_ok=True)
    log(f"Recording to {dest}")
    log(f"  track 1 (mic):    {labels['mic']}")
    log(f"  track 2 (remote): {labels['remote']}")
    log("In Teams/Meet, use this same mic and output. Press Ctrl+C to stop.")

    proc = subprocess.Popen(ffmpeg_command(args.mic, args.remote, dest, labels))
    while proc.returncode is None:
        try:
            proc.wait()
        except KeyboardInterrupt:
            proc.send_signal(signal.SIGINT)  # make sure ffmpeg stops and closes the file cleanly
    print(file=sys.stderr)

    try:
        info = audio.probe(dest)
    except audio.MediaError as e:
        log(f"error: recording failed (ffmpeg exit code {proc.returncode}): {e}")
        return 1
    if len(info["audio_streams"]) != len(TRACKS):
        log(f"error: expected {len(TRACKS)} tracks, found {len(info['audio_streams'])} in {dest}")
        return 1
    log(f"Saved {timestamp(info['duration_seconds'])} → {dest}")
    return 0
