"""Media helpers built on ffmpeg/ffprobe. The source file is only ever read."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

# 16 kHz mono FLAC: lossless, speech-grade, ~1 MB/min — well under the 25 MB API limit per chunk.
CHUNK_SAMPLE_RATE = 16000


class MediaError(RuntimeError):
    pass


@dataclass(frozen=True)
class Silence:
    start: float
    end: float

    @property
    def mid(self) -> float:
        return (self.start + self.end) / 2

    @property
    def length(self) -> float:
        return self.end - self.start


FFMPEG_INSTALL = {"linux": "sudo apt install ffmpeg", "darwin": "brew install ffmpeg", "win32": "winget install Gyan.FFmpeg"}


def require_ffmpeg() -> None:
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if missing:
        hint = FFMPEG_INSTALL.get(sys.platform)
        how = f"install with: {hint}" if hint else "see the README"
        raise MediaError(f"{', '.join(missing)} not found on PATH ({how}; then open a new terminal)")


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    # ffmpeg writes UTF-8; without an explicit encoding, Windows decodes it as cp1252 and fails on paths such as "Á".
    result = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        tail = "\n".join(result.stderr.strip().splitlines()[-5:])
        raise MediaError(f"{cmd[0]} failed:\n{tail}")
    return result


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def probe(path: Path) -> dict:
    """Return duration and audio stream info for `path`."""
    result = _run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)])
    info = json.loads(result.stdout)
    audio = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not audio:
        raise MediaError(f"no audio stream found in {path.name}")
    duration = float(info.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise MediaError(f"could not determine duration of {path.name} (corrupted file?)")
    return {
        "duration_seconds": duration,
        "format": info["format"].get("format_name"),
        "audio_streams": [
            {
                "index": s.get("index"),
                "codec": s.get("codec_name"),
                "sample_rate": int(s["sample_rate"]) if s.get("sample_rate") else None,
                "channels": s.get("channels"),
                "title": s.get("tags", {}).get("title"),
            }
            for s in audio
        ],
    }


_SILENCE_START = re.compile(r"silence_start: (-?[\d.]+)")
_SILENCE_END = re.compile(r"silence_end: (-?[\d.]+)")


def parse_silences(ffmpeg_stderr: str) -> list[Silence]:
    silences = []
    start = None
    for line in ffmpeg_stderr.splitlines():
        if m := _SILENCE_START.search(line):
            start = max(0.0, float(m.group(1)))
        elif (m := _SILENCE_END.search(line)) and start is not None:
            silences.append(Silence(start, float(m.group(1))))
            start = None
    return silences


_MEAN_VOLUME = re.compile(r"mean_volume: (-?[\d.]+) dB")

# A pause is anything this far below the recording's mean volume. A fixed threshold fails in noisy
# places: a recording at a building entrance (mean -21 dB) had no pause at all below -35 dB.
PAUSE_BELOW_MEAN_DB = 5
FALLBACK_NOISE_DB = -35.0


def silence_threshold(volumedetect_stderr: str) -> float:
    m = _MEAN_VOLUME.search(volumedetect_stderr)
    return float(m.group(1)) - PAUSE_BELOW_MEAN_DB if m else FALLBACK_NOISE_DB


def detect_silences(path: Path, min_seconds: float = 0.4) -> list[Silence]:
    volume = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"])
    noise_db = silence_threshold(volume.stderr)
    result = _run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", f"silencedetect=noise={noise_db:.1f}dB:d={min_seconds}", "-f", "null", "-",
    ])
    return parse_silences(result.stderr)


def plan_chunks(duration: float, silences: list[Silence], max_len: float, search_window: float = 120.0) -> list[tuple[float, float]]:
    """Split [0, duration] into chunks of at most `max_len` seconds.

    Each cut lands in the middle of the longest pause found in the last `search_window`
    seconds before the limit, so words are not split; with no pause there, it cuts hard.
    """
    chunks = []
    start = 0.0
    while duration - start > max_len:
        limit = start + max_len
        candidates = [s for s in silences if limit - search_window <= s.mid <= limit and s.mid > start]
        cut = max(candidates, key=lambda s: s.length).mid if candidates else limit
        chunks.append((start, cut))
        start = cut
    chunks.append((start, duration))
    return chunks


def extract_chunk(source: Path, start: float, end: float, dest: Path, track: int = 0) -> None:
    _run([
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(source),
        "-map", f"0:a:{track}", "-ac", "1", "-ar", str(CHUNK_SAMPLE_RATE), "-c:a", "flac", str(dest),
    ])


# --- Multi-track recordings (record-call): one speaker per track, cut into turns ---

LEVEL_WINDOW = 0.1  # seconds per level reading
# Speech is anything this far above the track's noise floor, and never below SPEECH_MIN_DB: the remote
# track is digital silence (-inf) between turns, but carries faint comfort noise and echo tails.
SPEECH_ABOVE_FLOOR_DB = 10
SPEECH_MIN_DB = -50.0
# The mic picked up a desk/fan rumble below 150 Hz at -37 dB, louder than soft speech; speech is above it.
LEVEL_HIGHPASS_HZ = 100

_LEVEL_TIME = re.compile(r"pts_time:([\d.]+)")
_LEVEL_RMS = re.compile(r"RMS_level=(\S+)")


def parse_levels(ametadata_output: str) -> list[tuple[float, float]]:
    levels, time = [], None
    for line in ametadata_output.splitlines():
        if m := _LEVEL_TIME.search(line):
            time = float(m.group(1))
        elif (m := _LEVEL_RMS.search(line)) and time is not None:
            levels.append((time, float(m.group(1))))  # "-inf" parses as float("-inf")
            time = None
    return levels


def track_levels(path: Path, track: int) -> list[tuple[float, float]]:
    """(start time, RMS dB) of each LEVEL_WINDOW of one track, after a high-pass that removes rumble."""
    window = int(CHUNK_SAMPLE_RATE * LEVEL_WINDOW)
    result = _run([
        "ffmpeg", "-hide_banner", "-v", "error", "-i", str(path), "-map", f"0:a:{track}",
        "-af", f"highpass=f={LEVEL_HIGHPASS_HZ},aresample={CHUNK_SAMPLE_RATE},asetnsamples=n={window}:p=0,"
               "astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=RMS_level,"
               "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-",
        "-f", "null", "-",
    ])
    return parse_levels(result.stdout)


def speech_intervals(levels: list[tuple[float, float]], window: float = LEVEL_WINDOW, min_gap: float = 0.5,
                     min_len: float = 0.2, pad: float = 0.2) -> list[tuple[float, float]]:
    """Stretches of speech in one track: windows above the threshold, joined across pauses up to `min_gap`.

    Blips shorter than `min_len` are dropped; each stretch is padded so word edges are not clipped.
    """
    if not levels:
        return []
    values = sorted(db for _, db in levels)
    floor = values[len(values) * 5 // 100]
    threshold = max(floor + SPEECH_ABOVE_FLOOR_DB, SPEECH_MIN_DB)
    stretches: list[list[float]] = []
    for time, db in levels:
        if db <= threshold:
            continue
        if stretches and time - stretches[-1][1] <= min_gap:
            stretches[-1][1] = time + window
        else:
            stretches.append([time, time + window])
    end = levels[-1][0] + window
    return [(max(0.0, s - pad), min(end, e + pad)) for s, e in stretches if e - s >= min_len]


def plan_turns(speech: list[list[tuple[float, float]]], max_len: float = 120.0, max_pause: float = 3.0,
               min_interruption: float = 1.0) -> list[tuple[int, float, float]]:
    """Group each track's speech into turns, as (track, start, end), in chronological order.

    A turn goes on across the speaker's pauses until someone else starts talking (for at least
    `min_interruption` seconds, so an "uhum" does not split it), the pause reaches `max_pause`
    seconds, or the turn would exceed `max_len` seconds.
    """
    turns = []
    for track, stretches in enumerate(speech):
        others = [s for other, st in enumerate(speech) if other != track for s, e in st if e - s >= min_interruption]
        pieces = []  # very long stretches (e.g. background music) are cut hard, to stay under the API limit
        for start, end in sorted(stretches):
            while end - start > max_len:
                pieces.append((start, start + max_len))
                start += max_len
            pieces.append((start, end))
        current = None
        for start, end in pieces:
            if (current and start - current[1] < max_pause and end - current[0] <= max_len
                    and not any(current[0] < o < start for o in others)):
                current = (current[0], end)
            else:
                if current:
                    turns.append((track, *current))
                current = (start, end)
        if current:
            turns.append((track, *current))
    return sorted(turns, key=lambda t: (t[1], t[0]))
