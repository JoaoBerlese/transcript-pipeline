import sys
from pathlib import Path
from types import SimpleNamespace

import openai
import pytest

from transcribe import audio, cli
from transcribe.audio import Silence, parse_silences, plan_chunks
from transcribe.render import timestamp, to_markdown

SILENCEDETECT_STDERR = """\
[silencedetect @ 0x1] silence_start: -0.01
[silencedetect @ 0x1] silence_end: 1.2 | silence_duration: 1.21
size=N/A time=00:00:10.00 bitrate=N/A speed= 500x
[silencedetect @ 0x1] silence_start: 5.5
[silencedetect @ 0x1] silence_end: 6.25 | silence_duration: 0.75
[silencedetect @ 0x1] silence_start: 9.8
"""


def test_parse_silences_pairs_starts_and_ends_and_drops_unterminated():
    assert parse_silences(SILENCEDETECT_STDERR) == [Silence(0.0, 1.2), Silence(5.5, 6.25)]


def test_run_decodes_tool_output_as_utf8():
    # ffprobe echoes the file path; on Windows the default (cp1252) cannot decode UTF-8 such as "Á".
    script = "import sys; sys.stdout.buffer.write('Ágata/Reunião'.encode('utf-8'))"
    assert audio._run([sys.executable, "-c", script]).stdout == "Ágata/Reunião"


@pytest.mark.parametrize("platform, hint", [("linux", "apt"), ("darwin", "brew"), ("win32", "winget"), ("sunos5", "README")])
def test_missing_ffmpeg_hint_matches_the_platform(monkeypatch, platform, hint):
    monkeypatch.setattr(audio.shutil, "which", lambda tool: None)
    monkeypatch.setattr(audio.sys, "platform", platform)
    with pytest.raises(audio.MediaError, match=hint):
        audio.require_ffmpeg()


def test_silence_threshold_is_relative_to_mean_volume():
    assert audio.silence_threshold("[Parsed_volumedetect_0 @ 0x1] mean_volume: -20.8 dB\n") == pytest.approx(-25.8)
    assert audio.silence_threshold("no volume line") == audio.FALLBACK_NOISE_DB


def test_plan_chunks_short_audio_is_single_chunk():
    assert plan_chunks(300, [], max_len=600) == [(0.0, 300)]


def test_plan_chunks_cuts_at_longest_pause_before_limit():
    silences = [Silence(500, 500.5), Silence(550, 552), Silence(590, 590.4), Silence(700, 705)]
    chunks = plan_chunks(1000, silences, max_len=600, search_window=120)
    assert chunks == [(0.0, 551.0), (551.0, 1000)]


def test_plan_chunks_hard_cuts_without_pauses_and_covers_everything():
    chunks = plan_chunks(1500, [], max_len=600)
    assert chunks == [(0.0, 600.0), (600.0, 1200.0), (1200.0, 1500)]
    assert all(end - start <= 600 for start, end in chunks)


def test_load_keywords_skips_comments_blanks_and_duplicates(tmp_path):
    f = tmp_path / "k.txt"
    f.write_text("# header\nLTE-M\n\n  NB-IoT  \nLTE-M\n")
    assert cli.load_keywords([f]) == ["LTE-M", "NB-IoT"]


def test_load_keywords_rejects_angle_brackets(tmp_path):
    f = tmp_path / "k.txt"
    f.write_text("ok\n<bad>\n")
    with pytest.raises(cli.UsageError, match="k.txt:2"):
        cli.load_keywords([f])


def test_load_keywords_merges_files_in_order(tmp_path):
    (tmp_path / "a.txt").write_text("LTE-M\nAcme\n")
    (tmp_path / "b.txt").write_text("Acme\nKeycloak\n")
    assert cli.load_keywords([tmp_path / "a.txt", tmp_path / "b.txt"]) == ["LTE-M", "Acme", "Keycloak"]


def test_topic_keyword_files_collects_folders_between_repo_and_audio(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "REPO", tmp_path)
    topic = tmp_path / "conversations" / "work"
    topic.mkdir(parents=True)
    (tmp_path / "keywords.txt").write_text("root\n")  # the repo root itself is not a glossary folder
    (tmp_path / "conversations" / "keywords.txt").write_text("base\n")
    (topic / "keywords.txt").write_text("work\n")
    assert cli.topic_keyword_files(topic / "a.m4a") == [tmp_path / "conversations" / "keywords.txt", topic / "keywords.txt"]
    assert cli.topic_keyword_files(tmp_path.parent / "elsewhere.m4a") == []


def test_extra_keywords_file_only_from_env(monkeypatch, tmp_path):
    monkeypatch.delenv("TRANSCRIBE_KEYWORDS", raising=False)
    assert cli.parse_args(["a.m4a"]).keywords is None
    monkeypatch.setenv("TRANSCRIBE_KEYWORDS", str(tmp_path / "k.txt"))
    assert cli.parse_args(["a.m4a"]).keywords == tmp_path / "k.txt"


def test_build_prompt():
    assert cli.build_prompt(None, "") is None
    assert cli.build_prompt("Reunião sobre LTE-M", "") == "Reunião sobre LTE-M"
    long_text = "palavra " * 100
    prompt = cli.build_prompt(None, long_text)
    assert len(prompt) <= cli.PROMPT_TAIL_CHARS and prompt.startswith("palavra")


def test_timestamp():
    assert timestamp(3725.9) == "01:02:05"


class FakeTranscriptions:
    def __init__(self, fail_on: int | None = None):
        self.calls = []
        self.fail_on = fail_on

    def create(self, file, **params):
        self.calls.append(params)
        if len(self.calls) == self.fail_on:
            raise openai.OpenAIError("connection reset")
        return SimpleNamespace(
            text=f"texto {len(self.calls)}",
            languages=[SimpleNamespace(code="pt")],
            usage=None,
        )


@pytest.fixture
def fake_media(monkeypatch, tmp_path):
    """Stub ffmpeg so the pipeline runs on a dummy file with three planned chunks."""
    source = tmp_path / "reuniao.m4a"
    source.write_bytes(b"not really audio")
    monkeypatch.setattr(audio, "probe", lambda p: {"duration_seconds": 1500.0, "format": "mov", "audio_streams": [{}]})
    monkeypatch.setattr(audio, "detect_silences", lambda p: [])
    monkeypatch.setattr(audio, "extract_chunk", lambda src, s, e, dest, track=0: dest.write_bytes(b"chunk"))
    return source


def run(source, transcriptions):
    client = SimpleNamespace(audio=SimpleNamespace(transcriptions=transcriptions))
    return cli.transcribe(source, client=client, keywords=["LTE-M"], languages=["pt"], context=None, chunk_minutes=10)


def test_transcribe_sends_hints_and_chains_prompt(fake_media):
    fake = FakeTranscriptions()
    record = run(fake_media, fake)

    assert record["complete"] is True
    assert [c["start"] for c in record["chunks"]] == [0.0, 600.0, 1200.0]
    assert record["source"]["sha256"] == audio.sha256(fake_media)
    assert all(c["model"] == "gpt-transcribe" and c["keywords"] == ["LTE-M"] and c["languages"] == ["pt"] for c in fake.calls)
    assert "prompt" not in fake.calls[0]
    assert fake.calls[1]["prompt"] == "texto 1"

    md = to_markdown(record)
    assert "[00:10:00]\n\ntexto 2" in md and "INCOMPLETE" not in md


def test_transcribe_keeps_partial_result_on_api_failure(fake_media):
    record = run(fake_media, FakeTranscriptions(fail_on=2))

    assert record["complete"] is False
    assert len(record["chunks"]) == 1
    assert record["error"] == "OpenAIError: connection reset"
    assert "INCOMPLETE" in to_markdown(record)


# --- Multi-track (record-call) files ---

AMETADATA_STDOUT = """\
frame:0    pts:0       pts_time:0
lavfi.astats.Overall.RMS_level=-inf
frame:1    pts:1600    pts_time:0.1
lavfi.astats.Overall.RMS_level=-23.5
"""


def test_parse_levels():
    assert audio.parse_levels(AMETADATA_STDOUT) == [(0.0, float("-inf")), (0.1, -23.5)]


def levels(pattern: str, speech_db=-20.0, quiet_db=-60.0):
    """One 100 ms window per character: '#' is speech, '.' is quiet."""
    return [(i / 10, speech_db if c == "#" else quiet_db) for i, c in enumerate(pattern)]


def test_speech_intervals_joins_short_pauses_drops_blips_and_pads():
    # speech 1.0-2.0, a 0.3 s pause, speech 2.3-3.0; a 0.1 s blip at 5.0; 2 s of quiet at the end
    pattern = "." * 10 + "#" * 10 + "..." + "#" * 7 + "." * 20 + "#" + "." * 20
    assert audio.speech_intervals(levels(pattern)) == [(pytest.approx(0.8), pytest.approx(3.2))]


def test_speech_intervals_threshold_is_relative_to_noise_floor_but_never_below_minus_50():
    noisy = levels("....####....", speech_db=-35.0, quiet_db=-40.0)  # only 5 dB above the floor: not speech
    assert audio.speech_intervals(noisy) == []
    digital_silence = levels("....####....", speech_db=-45.0, quiet_db=float("-inf"))  # below -50 counts as quiet
    assert len(audio.speech_intervals(digital_silence)) == 1
    faint = levels("....####....", speech_db=-55.0, quiet_db=float("-inf"))
    assert audio.speech_intervals(faint) == []


def test_plan_turns_keeps_a_speaker_together_until_the_other_one_talks():
    mic = [(0.0, 3.0), (3.8, 6.0), (6.3, 7.0), (12.0, 14.0)]
    remote = [(7.5, 10.0), (4.0, 4.5)]  # 4.0-4.5 is an "uhum": too short to split the mic's turn
    assert audio.plan_turns([mic, remote]) == [(0, 0.0, 7.0), (1, 4.0, 4.5), (1, 7.5, 10.0), (0, 12.0, 14.0)]


def test_plan_turns_splits_on_long_pause_and_max_length():
    assert audio.plan_turns([[(0.0, 2.0), (5.5, 7.0)]]) == [(0, 0.0, 2.0), (0, 5.5, 7.0)]  # 3.5 s pause
    assert audio.plan_turns([[(0.0, 50.0), (51.0, 100.0)]], max_len=60) == [(0, 0.0, 50.0), (0, 51.0, 100.0)]
    assert audio.plan_turns([[(0.0, 150.0)]], max_len=60) == [(0, 0.0, 60.0), (0, 60.0, 120.0), (0, 120.0, 150.0)]


def test_transcribe_multitrack_labels_turns_in_chronological_order(monkeypatch, tmp_path):
    source = tmp_path / "call.mka"
    source.write_bytes(b"two tracks")
    monkeypatch.setattr(audio, "probe", lambda p: {"duration_seconds": 10.0, "audio_streams": [{}, {}]})
    tracks = {0: levels("##########" + "." * 50 + "#" * 20 + "." * 20),  # mic: 0-1 s and 6-8 s
              1: levels("." * 20 + "#" * 30 + "." * 50)}                # remote: 2-5 s
    monkeypatch.setattr(audio, "track_levels", lambda p, t: tracks[t])
    extracted = []
    monkeypatch.setattr(audio, "extract_chunk",
                        lambda src, s, e, dest, track=0: (extracted.append(track), dest.write_bytes(b"x")))
    fake = FakeTranscriptions()
    client = SimpleNamespace(audio=SimpleNamespace(transcriptions=fake))

    record = cli.transcribe(source, client=client, keywords=[], languages=["pt"], context="Teste",
                            chunk_minutes=10, names=["Eu"])

    assert extracted == [0, 1, 0]
    assert [c["speaker"] for c in record["chunks"]] == ["Eu", "Track 2", "Eu"]
    assert record["transcription"]["speakers"] == ["Eu", "Track 2"]
    assert fake.calls[1]["prompt"] == "Teste\n\ntexto 1"  # context, then the previous turn (any speaker)
    md = to_markdown(record)
    assert "[00:00:01] **Track 2:** texto 2" in md and "Speakers (one per track): Eu, Track 2" in md


def test_names_default_to_env(monkeypatch):
    monkeypatch.setenv("TRANSCRIBE_NAMES", "Eu,Remoto")
    assert cli.parse_args(["a.mka"]).names == "Eu,Remoto"
