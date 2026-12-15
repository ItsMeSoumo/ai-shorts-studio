"""Tests for audio_master. Pure logic always runs; the ffmpeg round trip runs only when ffmpeg is installed."""
import shutil
import wave

import audio_master as am
import numpy as np
import pytest

SR = am.SR


def test_window_db_ignores_digital_silence_and_rejects_short_audio():
    x = np.concatenate([np.zeros(SR), 0.01 * np.ones(SR)])       # 1 s of padding, then a -40 dBFS level
    db = am.window_db(x)
    assert len(db) == 20 and np.allclose(db, -40.0, atol=0.1)
    with pytest.raises(ValueError):
        am.window_db(np.ones(SR // 2))


def test_pause_level_is_the_quiet_ten_percent():
    db = np.array([-60.0] * 20 + [-20.0] * 80)
    assert am.pause_level(db) == pytest.approx(-60.0, abs=0.5)


def test_pre_chain_follows_the_measured_input():
    graph = am.pre_chain(input_lufs=-36.0, floor_db=-60.0)
    assert "volume=12.00dB" in graph                                 # -36 -> PRE_LUFS -24
    assert "afftdn=nr=12:nf=-60.0" in graph                          # denoise at the measured floor
    gate = float(graph.split("agate=threshold=")[1].split(":")[0])
    assert 20 * np.log10(gate) == pytest.approx(-60 + 12 + 12, abs=0.01)   # floor + gain + 12 dB
    assert "acompressor=threshold=-22.0dB" in graph                  # only the peaks above the speech level
    assert graph.index("afftdn") < graph.index("volume") < graph.index("agate") < graph.index("acompressor")


def test_pre_chain_clamps_an_implausible_floor():
    assert "nf=-80.0" in am.pre_chain(-30.0, -120.0)
    assert "nf=-20.0" in am.pre_chain(-30.0, -5.0)


def test_checks_catch_the_2026_11_28_room_noise():
    good = {"lufs": -14.2, "true_peak": -3.5, "pause_db": -56.6}
    assert am.checks(good) == []
    agent_chain = {"lufs": -13.7, "true_peak": -4.0, "pause_db": -30.3}   # measured on the job's voice_final.wav
    assert any("room is audible" in f for f in am.checks(agent_chain))
    assert any("loudness" in f for f in am.checks({**good, "lufs": -16.5}))
    assert any("true peak" in f for f in am.checks({**good, "true_peak": -2.0}))


def write_wav(path, x, sr=48000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def speech_like(seconds=8.0, sr=48000, seed=1):
    """Quiet voice-like bursts (0.6 s on, 0.4 s off) over a faint room hum and hiss."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * sr)) / sr
    on = (t % 1.0) < 0.6
    voice = 0.03 * np.sin(2 * np.pi * 180 * t) * (1 + 0.5 * np.sin(2 * np.pi * 4 * t)) * on
    voice += 0.01 * rng.standard_normal(len(t)) * on
    room = 0.001 * rng.standard_normal(len(t)) + 0.0005 * np.sin(2 * np.pi * 120 * t)
    return voice + room


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_master_hits_loudness_and_keeps_the_pauses_quiet(tmp_path):
    src, out = tmp_path / "voice.wav", tmp_path / "out.wav"
    write_wav(src, speech_like())
    result = am.master(src, out)
    after = result["after"]
    assert out.is_file()
    assert abs(after["lufs"] - am.TARGET_LUFS) <= am.LUFS_TOLERANCE
    assert after["true_peak"] <= am.WAV_PEAK_MAX
    # The pauses end below what a plain gain would give. This steady synthetic voice has no loud peaks, so only the
    # expander works (~7 dB); on the real 2026-11-28 voice the chain gave 19.8 dB.
    assert result["pauses_lowered_db"] >= 5
    assert result["failed"] == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_cli_reports_and_rejects_a_missing_file(tmp_path, capsys):
    assert am.main(["run", str(tmp_path / "missing.wav"), str(tmp_path / "o.wav")]) == 2
    src = tmp_path / "voice.wav"
    write_wav(src, speech_like(seconds=4))
    code = am.main(["run", str(src), str(tmp_path / "o.wav"), "--report", str(tmp_path / "r.json")])
    assert code in (0, 3) and (tmp_path / "r.json").is_file()
    assert "after:" in capsys.readouterr().out
