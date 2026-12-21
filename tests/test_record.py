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


def test_record_refuses_windows_before_touching_anything(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(record.sys, "platform", "win32")
    folder = tmp_path / "2026-11-01_teste"
    assert record.main([str(folder)]) == 2
    assert "only works on Linux and macOS" in capsys.readouterr().err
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


SYSTEM_PROFILER = """{"SPAudioDataType": [{"_items": [
  {"_name": "MacBook Air Microphone", "coreaudio_default_audio_input_device": "spaudio_yes",
   "coreaudio_device_input": 1, "coreaudio_device_transport": "coreaudio_device_type_builtin"},
  {"_name": "Headphones + BlackHole", "coreaudio_default_audio_output_device": "spaudio_yes",
   "coreaudio_device_output": 2, "coreaudio_device_transport": "coreaudio_device_type_aggregate"},
  {"_name": "BlackHole 2ch", "coreaudio_device_input": 2, "coreaudio_device_output": 2,
   "coreaudio_device_transport": "coreaudio_device_type_virtual"}
]}]}"""

AVFOUNDATION_LIST = """\
[AVFoundation indev @ 0x1] AVFoundation video devices:
[AVFoundation indev @ 0x1] [0] FaceTime HD Camera
[AVFoundation indev @ 0x1] AVFoundation audio devices:
[AVFoundation indev @ 0x1] [0] MacBook Air Microphone
[AVFoundation indev @ 0x1] [1] BlackHole 2ch
"""


def fake_mac_tools(monkeypatch, profiler=SYSTEM_PROFILER, avf=AVFOUNDATION_LIST):
    def run(cmd, **kwargs):
        if cmd[0] == "system_profiler":
            return SimpleNamespace(stdout=profiler)
        return SimpleNamespace(stdout="", stderr=avf)
    monkeypatch.setattr(subprocess, "run", run)


def test_ffmpeg_command_on_macos_uses_avfoundation_and_mono_16_bit():
    cmd = record.ffmpeg_command("default", "BlackHole 2ch", Path("out.mka"),
                                {"mic": "MacBook Air Microphone", "remote": "BlackHole 2ch"}, "avfoundation")
    assert [cmd[i + 1] for i, a in enumerate(cmd) if a == "-i"] == [":default", ":BlackHole 2ch"]
    assert cmd.count("avfoundation") == 2 and "pulse" not in cmd
    assert ["-ac", "1", "-ar", "48000", "-sample_fmt", "s16", "-c:a", "flac"] == \
        cmd[cmd.index("-ac"):cmd.index("-ac") + 8]
    assert "title=mic" in cmd and "device=BlackHole 2ch" in cmd and cmd[-1] == "out.mka"


def test_mac_devices_read_system_profiler(monkeypatch):
    fake_mac_tools(monkeypatch)
    devices = record.mac_devices()
    assert devices[0] == {"name": "MacBook Air Microphone", "input": True, "output": False,
                          "default_input": True, "default_output": False, "transport": "builtin"}
    assert devices[1]["default_output"] and devices[1]["transport"] == "aggregate"


def test_mac_audio_inputs_skip_video_devices(monkeypatch):
    fake_mac_tools(monkeypatch)
    assert record.mac_audio_inputs() == ["MacBook Air Microphone", "BlackHole 2ch"]


def test_record_on_macos_finds_blackhole_and_records_two_tracks(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(record.sys, "platform", "darwin")
    monkeypatch.setattr(audio, "require_ffmpeg", lambda: None)
    fake_mac_tools(monkeypatch)
    started = []

    class FakePopen:
        def __init__(self, cmd):
            started.append(cmd)
            Path(cmd[-1]).write_bytes(b"recorded")
            self.returncode = 255

        def wait(self):
            return self.returncode

    monkeypatch.setattr(subprocess, "Popen", FakePopen)
    monkeypatch.setattr(audio, "probe", lambda p: {"duration_seconds": 5.0, "audio_streams": [{}, {}]})

    assert record.main([str(tmp_path / "2026-11-01_teste")]) == 0
    err = capsys.readouterr().err
    assert "MacBook Air Microphone" in err and "BlackHole 2ch" in err and "warning" not in err
    assert ":BlackHole 2ch" in started[0] and "avfoundation" in started[0]


def test_record_on_macos_without_blackhole_explains_setup(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(record.sys, "platform", "darwin")
    monkeypatch.setattr(audio, "require_ffmpeg", lambda: None)
    fake_mac_tools(monkeypatch, avf=AVFOUNDATION_LIST.replace("[1] BlackHole 2ch", "[1] Other Device"))
    folder = tmp_path / "2026-11-01_teste"
    assert record.main([str(folder)]) == 2
    err = capsys.readouterr().err
    assert "no BlackHole device" in err and "brew install --cask blackhole-2ch" in err
    assert not folder.exists()


def test_record_on_macos_warns_when_output_does_not_reach_blackhole(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(record.sys, "platform", "darwin")
    profiler = SYSTEM_PROFILER.replace("coreaudio_device_type_aggregate", "coreaudio_device_type_builtin")
    profiler = profiler.replace('"MacBook Air Microphone", "coreaudio_default_audio_input_device": "spaudio_yes",\n'
                                '   "coreaudio_device_input": 1, "coreaudio_device_transport": "coreaudio_device_type_builtin"',
                                '"AirPods", "coreaudio_default_audio_input_device": "spaudio_yes",\n'
                                '   "coreaudio_device_input": 1, "coreaudio_device_transport": "coreaudio_device_type_bluetooth"')
    fake_mac_tools(monkeypatch, profiler=profiler)
    chosen = record.mac_devices_for_call(record.parse_args([str(tmp_path / "x")]))
    assert chosen == ("default", "BlackHole 2ch", {"mic": "AirPods", "remote": "BlackHole 2ch"})
    err = capsys.readouterr().err
    assert "Bluetooth headset" in err and "remote track will be silent" in err
