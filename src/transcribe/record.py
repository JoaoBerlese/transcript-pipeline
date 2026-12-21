"""record-call: record a call on the PC as one .mka with two tracks.

Track 1 ("mic") is your microphone; track 2 ("remote") is what plays on the default output (the
other people in Teams/Meet). Works with any app, since it captures the system audio: on Linux
through PipeWire's PulseAudio server, on macOS through the BlackHole virtual audio driver.
Use headphones, or the remote voices leak into the mic track. Stop with Ctrl+C.
"""

import argparse
import json
import re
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

# macOS: there is no monitor of the output, so the remote side comes from a BlackHole device that the
# call's audio is also sent to (a Multi-Output Device: headphones + BlackHole).
MAC_DEFAULT_MIC = "default"  # avfoundation's name for the default input
MAC_REMOTE_PREFIX = "BlackHole"
MAC_SETUP = ("install BlackHole with `brew install --cask blackhole-2ch`, then, in Audio MIDI Setup, create a "
             "Multi-Output Device with your headphones and BlackHole 2ch and select it as the output "
             "(in System Settings > Sound and in Teams/Meet); see the README")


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


def mac_devices() -> list[dict]:
    """CoreAudio devices from system_profiler: name, input, output, default_input, default_output, transport."""
    try:
        out = subprocess.run(["system_profiler", "SPAudioDataType", "-json"], capture_output=True,
                             encoding="utf-8", errors="replace", check=True).stdout
        items = json.loads(out)["SPAudioDataType"][0]["_items"]
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, IndexError):
        return []
    return [{
        "name": d.get("_name", ""),
        "input": bool(d.get("coreaudio_device_input")),
        "output": bool(d.get("coreaudio_device_output")),
        "default_input": d.get("coreaudio_default_audio_input_device") == "spaudio_yes",
        "default_output": d.get("coreaudio_default_audio_output_device") == "spaudio_yes",
        "transport": d.get("coreaudio_device_transport", "").removeprefix("coreaudio_device_type_"),
    } for d in items]


def mac_audio_inputs() -> list[str]:
    """Audio input names as avfoundation (ffmpeg) sees them, in index order."""
    out = subprocess.run(["ffmpeg", "-hide_banner", "-f", "avfoundation", "-list_devices", "true", "-i", ""],
                         capture_output=True, encoding="utf-8", errors="replace").stderr
    names, in_audio = [], False
    for line in out.splitlines():
        if "AVFoundation audio devices" in line:
            in_audio = True
        elif "AVFoundation video devices" in line:
            in_audio = False
        elif in_audio and (m := re.search(r"\] \[(\d+)\] (.+)$", line)):
            names.append(m.group(2))
    return names


def avfoundation_input(device: str) -> str:
    """avfoundation takes "<video>:<audio>"; audio only is ":<name or index>"."""
    return device if device.startswith(":") else f":{device}"


def ffmpeg_command(mic: str, remote: str, dest: Path, labels: dict[str, str], fmt: str = "pulse") -> list[str]:
    """Both inputs in one ffmpeg process, so the tracks share a clock and stay in sync."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats"]
    for device in (mic, remote):
        if fmt == "avfoundation":
            cmd += ["-f", "avfoundation", "-thread_queue_size", "1024", "-i", avfoundation_input(device)]
        else:
            cmd += ["-f", "pulse", "-thread_queue_size", "1024", "-channels", "1",
                    "-sample_rate", str(SAMPLE_RATE), "-i", device]
    cmd += ["-map", "0:a", "-map", "1:a"]
    if fmt == "avfoundation":  # CoreAudio delivers float, often stereo: make it mono 16-bit like on Linux
        cmd += ["-ac", "1", "-ar", str(SAMPLE_RATE), "-sample_fmt", "s16"]
    cmd += ["-c:a", "flac"]
    for i, track in enumerate(TRACKS):
        cmd += [f"-metadata:s:a:{i}", f"title={track}", f"-metadata:s:a:{i}", f"device={labels[track]}"]
    return cmd + [str(dest)]


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="record-call", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path, nargs="?",
                   help="conversation folder, e.g. conversations/work/2026-11-03_meeting; "
                        "the recording is saved as <folder>/<folder name>.mka")
    p.add_argument("--mic", help="source for your voice (default: the system's default input); "
                                 "a PulseAudio source on Linux, an audio device name or index on macOS")
    p.add_argument("--remote", help="source for the other side (default: on Linux, the monitor of the default "
                                    "output; on macOS, the BlackHole device)")
    p.add_argument("--list", action="store_true", help="list the available sources and exit")
    args = p.parse_args(argv)
    if not args.list and args.folder is None:
        p.error("the folder argument is required")
    return args


BLUETOOTH_WARNING = ("warning: the default mic is a Bluetooth headset; it switches the headset to low-quality "
                     "call mode (HFP). Prefer a USB/built-in mic, both here and in Teams/Meet.")


def linux_devices(args: argparse.Namespace) -> tuple[str, str, dict[str, str]]:
    mic, remote = args.mic or DEFAULT_MIC, args.remote or DEFAULT_REMOTE
    labels = {"mic": mic, "remote": remote}
    if mic == DEFAULT_MIC and (source := default_device("source")):
        labels["mic"] = source[1]
        if source[0].startswith("bluez_input"):
            log(BLUETOOTH_WARNING)
    if remote == DEFAULT_REMOTE and (sink := default_device("sink")):
        labels["remote"] = f"monitor of {sink[1]}"
    return mic, remote, labels


def mac_devices_for_call(args: argparse.Namespace) -> tuple[str, str, dict[str, str]] | None:
    devices = mac_devices()
    mic = args.mic or MAC_DEFAULT_MIC
    labels = {"mic": mic}
    if mic == MAC_DEFAULT_MIC:
        default_in = next((d for d in devices if d["default_input"]), None)
        if default_in:
            labels["mic"] = default_in["name"]
            if default_in["transport"] == "bluetooth":
                log(BLUETOOTH_WARNING)
            if default_in["name"].startswith(MAC_REMOTE_PREFIX):
                log(f"error: the default input is {default_in['name']}, so both tracks would be the remote side; "
                    "pick your microphone as the input in System Settings > Sound, or pass --mic")
                return None

    remote = args.remote
    if remote is None:
        remote = next((name for name in mac_audio_inputs() if name.startswith(MAC_REMOTE_PREFIX)), None)
        if remote is None:
            log(f"error: no BlackHole device found to capture the other side of the call; {MAC_SETUP}")
            return None
        default_out = next((d for d in devices if d["default_output"]), None)
        if default_out and default_out["transport"] not in ("aggregate", "virtual"):
            log(f"warning: the default output is {default_out['name']}, so nothing reaches {remote} unless "
                "Teams/Meet sends its audio there. Select the Multi-Output Device (headphones + BlackHole) "
                "as the output, or the remote track will be silent.")
    labels["remote"] = remote.lstrip(":")
    return mic, remote, labels


def list_sources() -> int:
    if sys.platform == "darwin":
        for i, name in enumerate(mac_audio_inputs()):
            print(f"[{i}] {name}")
        return 0
    return subprocess.run(["ffmpeg", "-hide_banner", "-sources", "pulse"]).returncode


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not (sys.platform.startswith("linux") or sys.platform == "darwin"):
        log("error: record-call only works on Linux and macOS for now; "
            "see the README for the likely path on Windows")
        return 2
    try:
        audio.require_ffmpeg()
    except audio.MediaError as e:
        log(f"error: {e}")
        return 2
    if args.list:
        return list_sources()

    folder = args.folder.expanduser().resolve()
    dest = recording_path(folder)
    if dest.exists():
        log(f"error: {dest} already exists; recordings are never overwritten")
        return 2

    if sys.platform == "darwin":
        fmt, chosen = "avfoundation", mac_devices_for_call(args)
        if chosen is None:
            return 2
    else:
        fmt, chosen = "pulse", linux_devices(args)
    mic, remote, labels = chosen

    folder.mkdir(parents=True, exist_ok=True)
    log(f"Recording to {dest}")
    log(f"  track 1 (mic):    {labels['mic']}")
    log(f"  track 2 (remote): {labels['remote']}")
    log("In Teams/Meet, use this same mic and output. Press Ctrl+C to stop.")

    proc = subprocess.Popen(ffmpeg_command(mic, remote, dest, labels, fmt))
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
