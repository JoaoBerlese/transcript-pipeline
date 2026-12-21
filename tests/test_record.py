import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from transcribe import audio, cli, record

WPCTL_SOURCE = """\
id 42, type PipeWire:Interface:Node
    audio.channels = "1"
  * node.description = "USB Audio Analog Mono"
  * node.name = "alsa_input.usb-Generic_USB_Audio-00.analog-mono"
"""


def test_recording_path_is_named_after_the_folder():
    assert record.recording_path(Path("conversations/pessoal/2026-11-01_teste")) == Path(
        "conversations/pessoal/2026-11-01_teste/2026-11-01_teste.mka")


def test_ffmpeg_command_records_mic_and_monitor_as_two_labelled_tracks():
    cmd = record.ffmpeg_command("default", "@DEFAULT_MONITOR@", Path("out.mka"),
                                {"mic": "USB Audio", "remote": "monitor of BT Headset"})
    assert [cmd[i + 1] for i, a in enumerate(cmd) if a == "-i"] == ["default", "@DEFAULT_MONITOR@"]
    assert cmd.count("pulse") == 2
    assert ["-map", "0:a", "-map", "1:a", "-c:a", "flac"] == cmd[cmd.index("-map"):cmd.index("-map") + 6]
    assert "title=mic" in cmd and "title=remote" in cmd and "device=monitor of BT Headset" in cmd
    assert cmd[-1] == "out.mka"


def test_default_device_reads_wpctl(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=WPCTL_SOURCE))
    name, description = record.default_device("source")
    assert name.startswith("alsa_input.usb") and description == "USB Audio Analog Mono"


def test_default_device_is_none_without_wpctl(monkeypatch):
    def missing(*a, **k):
        raise FileNotFoundError("wpctl")
    monkeypatch.setattr(subprocess, "run", missing)
    assert record.default_device("sink") is None


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_record_refuses_other_platforms_before_touching_anything(monkeypatch, tmp_path, capsys, platform):
    monkeypatch.setattr(record.sys, "platform", platform)
    folder = tmp_path / "2026-11-01_teste"
    assert record.main([str(folder)]) == 2
    assert "only works on Linux" in capsys.readouterr().err
    assert not folder.exists()


def test_record_never_overwrites(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(record.sys, "platform", "linux")
    monkeypatch.setattr(audio, "require_ffmpeg", lambda: None)
    folder = tmp_path / "2026-11-01_teste"
    folder.mkdir()
    record.recording_path(folder).write_bytes(b"existing")
    assert record.main([str(folder)]) == 2
    assert "never overwritten" in capsys.readouterr().err
    assert record.recording_path(folder).read_bytes() == b"existing"


def test_record_warns_about_bluetooth_mic_and_checks_both_tracks(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(record.sys, "platform", "linux")
    monkeypatch.setattr(audio, "require_ffmpeg", lambda: None)
    monkeypatch.setattr(record, "default_device", lambda kind: {
        "source": ("bluez_input.0C_AE", "BT Headset"), "sink": ("bluez_output.0C_AE", "BT Headset")}[kind])
    started = []

    class FakePopen:
        def __init__(self, cmd):
            started.append(cmd)
            Path(cmd[-1]).write_bytes(b"recorded")
            self.returncode = 255  # what ffmpeg returns after Ctrl+C

        def wait(self):
            return self.returncode

    monkeypatch.setattr(subprocess, "Popen", FakePopen)
    monkeypatch.setattr(audio, "probe", lambda p: {"duration_seconds": 65.0, "audio_streams": [{}, {}]})

    assert record.main([str(tmp_path / "2026-11-01_teste")]) == 0
    err = capsys.readouterr().err
    assert "Bluetooth" in err and "monitor of BT Headset" in err and "00:01:05" in err
    assert "device=BT Headset" in started[0]
