"""Offline unit tests for broll_fetch (no network, no key). Run: python -m pytest -q"""
import json

import broll_fetch as bf
import pytest

PIXABAY_HIT = {
    "id": 125, "pageURL": "https://pixabay.com/videos/id-125/", "tags": "city, aerial, sydney",
    "duration": 12, "user_id": 7, "user": "someone",
    "videos": {
        "large": {"url": "", "width": 0, "height": 0, "size": 0, "thumbnail": ""},
        "medium": {"url": "https://cdn.example/m.mp4", "width": 1920, "height": 1080,
                   "size": 1000, "thumbnail": "https://cdn.example/m.jpg"},
        "small": {"url": "https://cdn.example/s.mp4", "width": 1280, "height": 720, "size": 500,
                  "thumbnail": "https://cdn.example/s.jpg"},
    },
}

PEXELS_VIDEO = {
    "id": 2499611, "width": 1080, "height": 1920, "duration": 8,
    "url": "https://www.pexels.com/video/woman-holding-house-keys-2499611/",
    "image": "https://images.example/p.jpg",
    "user": {"id": 1, "name": "Someone", "url": "https://www.pexels.com/@someone"},
    "video_files": [
        {"id": 1, "quality": "sd", "file_type": "video/mp4", "width": 540, "height": 960, "link": "sd.mp4"},
        {"id": 2, "quality": "hd", "file_type": "video/mp4", "width": 1080, "height": 1920, "link": "hd.mp4"},
        {"id": 3, "quality": "uhd", "file_type": "video/mp4", "width": 4096, "height": 7282, "link": "8k.mp4"},
        {"id": 4, "quality": "hls", "file_type": "video/hls", "width": None, "height": None, "link": "x.m3u8"},
    ],
}


def test_pixabay_skips_empty_large_and_uses_medium():
    c = bf.normalize_pixabay(PIXABAY_HIT)
    assert c["rendition"]["name"] == "medium"
    assert (c["width"], c["height"], c["orientation"]) == (1920, 1080, "landscape")
    assert c["thumb_url"] == "https://cdn.example/m.jpg"
    assert c["risk_flags"] == []


def test_pexels_picks_highest_up_to_4k_and_reads_slug_tags():
    c = bf.normalize_pexels(PEXELS_VIDEO)
    assert c["rendition"]["url"] == "hd.mp4"          # 8K file skipped, hls skipped
    assert c["orientation"] == "portrait"
    assert "people" in c["risk_flags"] and "property" in c["risk_flags"]


def test_upscale_for_short():
    assert bf.upscale_for_short(1920, 1080) == 1.78   # full-HD landscape: too soft for full frame
    assert bf.upscale_for_short(3840, 2160) == 0.89   # 4K landscape: fine
    assert bf.upscale_for_short(1080, 1920) == 1.0    # native portrait
    assert bf.upscale_for_short(0, 0) == float("inf")


def test_risk_flags_matches_words_and_compounds():
    assert bf.risk_flags(["business man", "office"]) == ["people"]
    assert bf.risk_flags(["real estate", "Real-Estate"]) == ["property"]
    assert bf.risk_flags(["iPhone screen"]) == ["brand"]
    assert bf.risk_flags(["sunset", "ocean"]) == []


def test_keep_candidate_filters():
    c = bf.normalize_pixabay(PIXABAY_HIT)
    assert bf.keep_candidate(c, "any", 4)
    assert not bf.keep_candidate(c, "portrait", 4)
    assert not bf.keep_candidate(c, "any", 20)


def test_slugify():
    assert bf.slugify("Sydney suburb, aerial!") == "sydney-suburb-aerial"
    assert bf.slugify("???") == "query"


# ---- get when library.json has the record but the file is gone (found by the editor agent, 2026-11-28) ----------
class Args:
    def __init__(self, lib, clip_id="125", provider="pixabay"):
        self.library, self.provider, self.id = str(lib), provider, clip_id


def seed_library(lib, with_file):
    """A library with one recorded clip, and optionally its file."""
    entry = {"provider": "pixabay", "id": "125", "kind": "broll", "path": "broll/pixabay_125/video.mp4",
             "sha256": "0" * 64, "bytes": 5, "duration": 12, "licence": "Pixabay Content License", "risk_flags": []}
    bf.save_library(lib, [entry])
    if with_file:
        (lib / "broll" / "pixabay_125").mkdir(parents=True)
        (lib / "broll" / "pixabay_125" / "video.mp4").write_bytes(b"video")
    return entry


def cache_candidate(lib):
    (lib / "sheets").mkdir(parents=True, exist_ok=True)
    cand = bf.normalize_pixabay(PIXABAY_HIT)
    (lib / "sheets" / "q.json").write_text(json.dumps([cand]), encoding="utf-8")


def fake_download(monkeypatch, payload=b"video"):
    calls = []

    def download(url, dest):
        calls.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(payload)
        return dest

    monkeypatch.setattr(bf, "download", download)
    return calls


def test_get_returns_the_record_when_the_file_is_there(tmp_path, monkeypatch):
    seed_library(tmp_path, with_file=True)
    calls = fake_download(monkeypatch)
    out = bf.cmd_get(Args(tmp_path))
    assert out["status"] == "already_in_library" and out["file_present"] is True and calls == []


def test_get_downloads_again_when_the_file_is_missing_and_a_search_cached_the_link(tmp_path, monkeypatch):
    seed_library(tmp_path, with_file=False)
    cache_candidate(tmp_path)
    calls = fake_download(monkeypatch)
    out = bf.cmd_get(Args(tmp_path))
    assert out["status"] == "re-downloaded" and out["sha256_changed"] is True      # the seeded sha was a dummy
    assert calls[0] == "https://cdn.example/m.mp4"
    assert (tmp_path / "broll" / "pixabay_125" / "video.mp4").read_bytes() == b"video"
    saved = bf.load_library(tmp_path)
    assert len(saved) == 1 and saved[0]["sha256"] == out["sha256"] and "refetched_at" in saved[0]
    assert saved[0]["licence"] == "Pixabay Content License", "the licence record is kept"


def test_get_says_so_when_the_file_is_missing_and_there_is_no_cached_link(tmp_path, monkeypatch):
    seed_library(tmp_path, with_file=False)
    calls = fake_download(monkeypatch)
    with pytest.raises(bf.FetchError) as err:
        bf.cmd_get(Args(tmp_path))
    assert "is missing" in str(err.value) and "run a search" in str(err.value).lower() and err.value.code == 2
    assert calls == []


def test_get_of_an_unknown_clip_still_asks_for_a_search_first(tmp_path):
    bf.save_library(tmp_path, [])
    with pytest.raises(bf.FetchError, match="run search first"):
        bf.cmd_get(Args(tmp_path))


def test_list_shows_which_files_are_missing(tmp_path):
    seed_library(tmp_path, with_file=False)
    out = bf.cmd_list(Args(tmp_path))
    assert out["missing_files"] == 1 and out["items"][0]["file_present"] is False
