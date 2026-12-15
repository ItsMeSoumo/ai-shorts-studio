"""Pure clip-finder rules: chunk plan, transcript merge, sentence units, snapping, shortlist count edge cases."""
import json

import pytest

from app.clips import audio, finder, select
from app.clips.transcribe import TranscribeError, groq_transcribe, merge_chunks, words_from_response
from app.clips.transcript import sentence_units


def words_from_text(text: str, start: float = 0.0, step: float = 0.5) -> list[dict]:
    """One word every `step` seconds, 0.4 s long."""
    return [{"w": w, "s": round(start + i * step, 3), "e": round(start + i * step + 0.4, 3)}
            for i, w in enumerate(text.split())]


def test_parse_silences():
    err = ("[silencedetect @ 0x1] silence_start: 12.5\n"
           "[silencedetect @ 0x1] silence_end: 13.4 | silence_duration: 0.9\n"
           "silence_start: -0.01\nsilence_end: 0.6 | silence_duration: 0.6\nsilence_start: 99\n")
    assert audio.parse_silences(err) == [(12.5, 13.4), (0.0, 0.6)]  # an unfinished pause at the end is ignored


def test_plan_chunks_splits_at_the_last_pause_before_the_target():
    # 20 MB target at 10 kB/s = 2000 s per chunk; 2400 s audio with pauses at 1500 and 1900 s
    chunks = audio.plan_chunks(0, 2400, 10_000, [(1499, 1501), (1899, 1901)])
    assert [(c.start, c.end) for c in chunks] == [(0, 1900), (1900, 2400)]
    assert chunks[0].keep_end == chunks[1].keep_start == 1900  # no overlap needed at a pause


def test_plan_chunks_hard_split_overlaps_and_keeps_each_word_once():
    chunks = audio.plan_chunks(0, 2400, 10_000, silences=[])
    a, b = chunks
    assert a.end - b.start == pytest.approx(audio.HARD_SPLIT_OVERLAP)
    assert a.keep_end == b.keep_start == 2000
    # the same word heard by both chunks (at source time 1999.6-1999.9) is kept once
    merged = merge_chunks([(a, [{"w": "edge", "s": 1999.6, "e": 1999.9}]),
                           (b, [{"w": "edge", "s": 1999.6 - b.start, "e": 1999.9 - b.start}])])
    assert [w["w"] for w in merged] == ["edge"]


def test_short_audio_is_one_chunk():
    assert len(audio.plan_chunks(0, 600, 10_000, [])) == 1


def test_words_from_response_top_level_and_segments():
    top = {"words": [{"word": " Hi", "start": 0.1, "end": 0.3}]}
    assert words_from_response(top) == [{"w": "Hi", "s": 0.1, "e": 0.3}]
    seg = {"segments": [{"words": [{"word": "yo", "start": 1, "end": 2}, {"word": " ", "start": 2, "end": 2}]}]}
    assert words_from_response(seg) == [{"w": "yo", "s": 1.0, "e": 2.0}]


class FakeRes:
    def __init__(self, code, body=None, headers=None):
        self.status_code, self._body, self.headers, self.text = code, body or {}, headers or {}, json.dumps(body or {})

    def json(self):
        return self._body


class FakeHttp:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def post(self, url, **kw):
        self.calls.append(kw)
        return self.replies.pop(0)


def test_groq_retries_429_after_retry_after(tmp_path):
    f = tmp_path / "a.flac"
    f.write_bytes(b"fLaC")
    http = FakeHttp([FakeRes(429, headers={"retry-after": "7"}), FakeRes(200, {"words": []})])
    waits = []
    assert groq_transcribe(f, "k", session=http, sleep=waits.append) == {"words": []}
    assert waits == [7.0]
    fields = dict(http.calls[0]["data"])
    assert fields["model"] == "whisper-large-v3" and fields["response_format"] == "verbose_json"
    assert ("timestamp_granularities[]", "word") in http.calls[0]["data"]


def test_groq_client_error_is_not_retried(tmp_path):
    f = tmp_path / "a.flac"
    f.write_bytes(b"fLaC")
    http = FakeHttp([FakeRes(413, {"error": "too big"})])
    with pytest.raises(TranscribeError, match="413"):
        groq_transcribe(f, "k", session=http, sleep=lambda s: None)


def test_sentence_units_split_on_punctuation_and_pauses():
    words = words_from_text("Can I ask you something? Suppose you find a property.")
    words[-1]["e"] += 0  # no change
    units = sentence_units(words)
    assert [u["text"] for u in units] == ["Can I ask you something?", "Suppose you find a property."]
    assert units[1]["w0"] == 5 and units[1]["s"] == words[5]["s"]


def test_snap_never_cuts_mid_word():
    words = words_from_text("one two three four five")  # word i at i*0.5 .. i*0.5+0.4
    s, e = select.snap_range(words, 0.4, 1.8)  # typed just before "two" and just after "four"
    assert words[0]["e"] <= s <= words[1]["s"]  # between "one" and "two"
    assert words[3]["e"] <= e <= words[4]["s"]  # between "four" and "five"
    assert select.clip_text(words, s, e) == "two three four"


def test_snap_with_overlapping_whisper_timings():
    """Seen live: "case." ends at 823.593 but "Now" (next sentence) starts at 823.013."""
    words = [{"w": "after.", "s": 818.913, "e": 819.933}, {"w": "Renting", "s": 819.533, "e": 820.533},
             {"w": "case.", "s": 822.973, "e": 823.593}, {"w": "Now", "s": 823.013, "e": 823.773}]
    s, e = select.snap_indices(words, 1, 2)
    assert s <= 819.533 and e >= 823.593  # never inside the first or last word
    assert select.clip_text(words, s, e) == "Renting case."  # neither neighbour leaks in


def make_units(n: int, seconds: float = 6.0):
    """n sentences of `seconds` each, 12 words per sentence."""
    words = []
    for k in range(n):
        words += words_from_text(" ".join(["word"] * 11 + ["end."]), start=k * seconds, step=seconds / 12)
    return words, sentence_units(words)


def test_build_candidates_drops_out_of_range_lengths():
    words, units = make_units(30)
    moments = [{"start_unit": 0, "end_unit": 9, "score": 8, "title": "ten units = 60 s"},
               {"start_unit": 10, "end_unit": 11, "score": 9, "title": "too short"},
               {"start_unit": 40, "end_unit": 41, "score": 9},
               {"bad": True}]
    ok, dropped = select.build_candidates(moments, units, words, 60)
    assert [c["title"] for c in ok] == ["ten units = 60 s"] and len(dropped) == 3


def test_45_s_target_keeps_40_to_50_s_moments_and_tells_the_finder():
    words, units = make_units(30)  # 6 s per sentence
    moments = [{"start_unit": 0, "end_unit": 6, "score": 8, "title": "seven units = 42 s"},
               {"start_unit": 10, "end_unit": 19, "score": 9, "title": "ten units = 60 s"},
               {"start_unit": 20, "end_unit": 24, "score": 9, "title": "five units = 30 s"}]
    ok, dropped = select.build_candidates(moments, units, words, 45)
    assert [c["title"] for c in ok] == ["seven units = 42 s"] and len(dropped) == 2
    assert "40" in finder.build_prompt(units, 45, 180.0) and "50" in finder.build_prompt(units, 45, 180.0)
    _, warning = select.manual_clip(words, 0, 44, 45)
    assert warning is None


def cand(start, score, dur=30):
    return {"start": start, "end": start + dur, "score": score, "duration": dur}


def test_asked_for_10_but_only_6_strong():
    cands = [cand(i * 40, 8) for i in range(6)] + [cand(300 + i * 40, 5) for i in range(4)]
    kept, msg = select.choose(cands, 10, 30)
    assert sum(c["shortlisted"] for c in kept) == 6
    assert not any(c["shortlisted"] for c in kept if c["score"] < 7)  # weak ones never pad the list
    assert msg.startswith("Found 6 strong 30 s moments (you asked for 10).") and "4 more are hidden" in msg


def test_max_takes_all_strong_up_to_the_cap():
    kept, msg = select.choose([cand(i * 40, 9) for i in range(20)], 0, 30)
    assert sum(c["shortlisted"] for c in kept) == select.MAX_CAP and "capped at 15" in msg


def test_overlap_keeps_the_better_moment_and_none_found_message():
    kept, _ = select.choose([cand(0, 6), cand(10, 9)], 3, 30)
    assert [c["score"] for c in kept] == [9]
    _, msg = select.choose([cand(0, 4)], 3, 30)
    assert msg.startswith("No strong 30 s moments found.")


def test_manual_clip_warns_off_target_and_refuses_silly_lengths():
    words = words_from_text(" ".join(["w"] * 200))
    clip, warning = select.manual_clip(words, 10, 55, 30)
    assert warning and "outside the 30 s target" in warning
    with pytest.raises(ValueError):
        select.manual_clip(words, 10, 12, 30)


def test_parse_moments_tolerates_fences_and_rejects_garbage():
    text = 'Here you go:\n```json\n{"moments": [{"start_unit": 1, "end_unit": 3, "score": 8}]}\n```'
    assert finder.parse_moments(text)[0]["end_unit"] == 3
    with pytest.raises(finder.FinderError):
        finder.parse_moments("no json here")


def test_structured_output_wins_over_text():
    structured = {"moments": [{"start_unit": 2, "end_unit": 4, "score": 9}]}
    assert finder.moments_from(structured, "garbage")[0]["start_unit"] == 2
    assert finder.moments_from(None, '{"moments": []}') == []
    assert finder.MOMENTS_SCHEMA["properties"]["moments"]["maxItems"] == finder.MAX_MOMENTS


def test_prompt_lists_units_with_times():
    _, units = make_units(3)
    prompt = finder.build_prompt(units, 30, 18.0)
    assert "26-36 seconds" in prompt and "[2] 00:12.0-" in prompt
