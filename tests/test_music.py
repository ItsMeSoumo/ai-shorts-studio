"""ADR-0025: a music bed only from the licensed library, mixed about 20 dB under the voice, checked by QA 18."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import music  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def tone(path: Path, freq: int, seconds: float, volume: float) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                    "-af", f"volume={volume}", "-ar", "48000", str(path)], check=True)
    return path


@needs_ffmpeg
def test_add_records_the_licence_and_refuses_bad_input(tmp_path):
    lib = tmp_path / "library"
    src = tone(tmp_path / "bed.mp3", 330, 4, 0.3)
    e = music.add(src, "https://pixabay.com/music/x-123/", "Bed", "Someone", "calm", lib=lib)
    assert e["id"].startswith("pixabay-") and e["licence"].startswith("Pixabay Content License")
    assert (lib / e["path"]).is_file() and json.loads((lib / "music.json").read_text(encoding="utf-8"))[0] == e
    with pytest.raises(music.MusicError, match="already"):
        music.add(src, "https://pixabay.com/music/x-123/", "Bed", "Someone", "calm", lib=lib)
    with pytest.raises(music.MusicError, match="mood"):
        music.add(src, "https://x/", "B", "S", "loud", lib=lib)
    with pytest.raises(music.MusicError, match="https"):
        music.add(tone(tmp_path / "b2.mp3", 440, 2, 0.3), "file:///c/x.mp3", "B", "S", "calm", lib=lib)


def test_an_unlisted_track_is_refused(tmp_path):
    with pytest.raises(music.MusicError, match="only listed, licensed tracks"):
        music.find("pixabay-nope", lib=tmp_path)


@needs_ffmpeg
def test_mix_puts_the_bed_about_20_db_under_the_voice(tmp_path):
    lib = tmp_path / "library"
    bed = tone(tmp_path / "bed.mp3", 330, 3, 0.5)
    e = music.add(bed, "https://pixabay.com/music/x-1/", "Bed", "S", "calm", lib=lib)
    voice = tone(tmp_path / "voice.wav", 200, 8, 0.2)                 # longer than the track: the bed loops
    r = music.mix(voice, e["id"], tmp_path / "mix.wav", lib=lib)
    assert abs(r["measured_under_db"] - 20) <= music.UNDER_TOLERANCE
    assert abs(r["after"]["lufs"] - (-14)) <= 1 and r["failed"] == []
    assert r["track"]["licence"].startswith("Pixabay") and not list(tmp_path.glob("mix.*.wav"))


def test_qa_row(tmp_path):
    job = tmp_path / "job"
    assert music.qa_row(job, lib=tmp_path)[0] is True                  # no music is fine
    (job / "qa").mkdir(parents=True)
    report = {"track": {"id": "pixabay-abc", "title": "Bed", "licence": "Pixabay"}, "requested_under_db": 20,
              "measured_under_db": 19.4}
    (job / "qa" / "music.json").write_text(json.dumps(report), encoding="utf-8")
    ok, text = music.qa_row(job, lib=tmp_path)
    assert ok is False and "not in" in text                            # not in the library index
    (tmp_path / "music.json").write_text(json.dumps([{"id": "pixabay-abc"}]), encoding="utf-8")
    assert music.qa_row(job, lib=tmp_path)[0] is True
    report["measured_under_db"] = 12.0                                 # too loud under the voice
    (job / "qa" / "music.json").write_text(json.dumps(report), encoding="utf-8")
    assert music.qa_row(job, lib=tmp_path)[0] is False


def test_the_repo_library_index_exists_and_is_a_list():
    assert isinstance(json.loads((ROOT / "library" / "music.json").read_text(encoding="utf-8")), list)


@needs_ffmpeg
def test_add_youtube_audio_library_track(tmp_path):
    lib = tmp_path / "library"
    src = tone(tmp_path / "bed.mp3", 330, 3, 0.3)
    e = music.add(src, "https://www.youtube.com/audiolibrary#track=XA_hIqUDRrs", "Snowfall", "Asher Fulero", "calm",
                  provider="youtube", lib=lib)
    assert e["id"].startswith("youtube-") and "attribution not required" in e["licence"]
