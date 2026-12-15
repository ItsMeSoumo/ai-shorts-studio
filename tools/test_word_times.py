"""Offline tests for word_times: no network, no real audio (synthetic signals, fake Groq answers)."""
import json

import numpy as np
import pytest
import word_times as wt

SR = wt.SAMPLE_RATE


def words(*items):
    return [{"w": w, "s": s, "e": e} for w, s, e in items]


# ---- Groq ----------------------------------------------------------------------------------------------------------
def test_parse_groq_applies_the_offset_and_strips_words():
    data = {"words": [{"word": " rent ", "start": 1.0, "end": 1.4}], "text": "rent",
            "segments": [{"start": 0.5, "end": 2.0, "avg_logprob": -0.2, "text": "rent"}]}
    out = wt.parse_groq(data, offset=10.0)
    assert out["words"] == [{"w": "rent", "s": 11.0, "e": 11.4}]
    assert out["segments"][0]["s"] == 10.5 and out["segments"][0]["lp"] == -0.2


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body, self.text = status, body, json.dumps(body)

    def json(self):
        return self._body


def test_transcribe_sends_word_timestamps_and_hides_nothing_secret_on_failure(tmp_path):
    audio = tmp_path / "a.flac"
    audio.write_bytes(b"x")
    seen = {}

    def ok(url, headers, files, data, timeout):
        seen.update(url=url, auth=headers["Authorization"], data=dict(data), pairs=data)
        return FakeResponse(200, {"words": [{"word": "hi", "start": 0.0, "end": 0.3}], "segments": []})

    out = wt.transcribe(audio, "whisper-large-v3", "KEY123", post=ok)
    assert out["words"][0]["w"] == "hi" and seen["url"] == wt.GROQ_URL
    assert ("timestamp_granularities[]", "word") in seen["pairs"] and seen["data"]["model"] == "whisper-large-v3"

    def limited(url, headers, files, data, timeout):
        return FakeResponse(429, {"error": "rate limit"})

    with pytest.raises(RuntimeError) as err:
        wt.transcribe(audio, "whisper-large-v3-turbo", "KEY123", post=limited)
    assert "429" in str(err.value) and "KEY123" not in str(err.value)


# ---- silence map ---------------------------------------------------------------------------------------------------
def signal(*parts):
    """parts: ('tone'|'quiet', seconds). A tone is loud speech-like energy, quiet is a very low noise floor."""
    rng = np.random.default_rng(3)
    chunks = []
    for kind, seconds in parts:
        t = np.arange(int(SR * seconds)) / SR
        chunks.append(0.3 * np.sin(2 * np.pi * 220 * t) if kind == "tone" else 1e-4 * rng.standard_normal(len(t)))
    return np.concatenate(chunks).astype(np.float32)


def test_silence_map_finds_a_pause_from_the_measured_noise_floor():
    res = wt.silence_map(signal(("tone", 1.0), ("quiet", 0.6), ("tone", 1.0)))
    assert len(res["silences"]) == 1
    lo, hi = res["silences"][0]
    assert abs(lo - 1.0) < 0.03 and abs(hi - 1.6) < 0.03
    assert res["thr_db"] == pytest.approx(res["floor_db"] + 6, abs=0.11)


def test_silence_map_ignores_short_pauses_and_short_blips():
    short = wt.silence_map(signal(("tone", 1.0), ("quiet", 0.15), ("tone", 1.0), ("quiet", 0.5)))
    assert len(short["silences"]) == 1 and short["silences"][0][0] > 2.0, "only the 0.5 s pause at the end counts"
    blip = signal(("tone", 1.0), ("quiet", 0.3), ("tone", 0.03), ("quiet", 0.3), ("tone", 1.0))
    res = wt.silence_map(blip)
    assert len(res["silences"]) == 1 and res["silences"][0][1] - res["silences"][0][0] > 0.6
    with pytest.raises(ValueError):
        wt.silence_map(np.zeros(100, dtype=np.float32))


def test_silence_map_reports_no_pauses_when_there_is_no_clear_noise_floor():
    res = wt.silence_map(signal(("tone", 2.0)))
    assert res["silences"] == [] and res["reliable"] is False and "no clear noise floor" in res["warning"]
    words_ = words(("never", 0.1, 0.5), ("cut", 0.6, 1.0))
    assert wt.clamp_to_silences(words_, res["silences"]) == 0 and words_[1]["e"] == 1.0


def test_clamp_cuts_a_stretched_word_end_and_moves_a_start_out_of_a_pause():
    w = words(("dollars", 1.0, 2.5), ("then", 1.85, 2.6))
    changed = wt.clamp_to_silences(w, [[1.8, 2.4]])
    assert w[0]["e"] == 1.83 and changed >= 1
    w2 = words(("then", 1.85, 2.6))
    wt.clamp_to_silences(w2, [[1.8, 2.0]])
    assert w2[0]["s"] == 1.97
    w3 = words(("quick", 1.0, 1.5))
    assert wt.clamp_to_silences(w3, [[1.2, 1.3]]) == 0, "pauses under 0.2 s are not clamped to"


# ---- merge ---------------------------------------------------------------------------------------------------------
def test_merge_keeps_agreed_words_and_inserts_what_the_first_engine_dropped():
    first = words(("what", 0.0, 0.2), ("can", 0.2, 0.4), ("we", 0.4, 0.6))
    second = words(("what", 0.0, 0.2), ("can", 0.2, 0.4), ("we", 0.4, 0.6), ("do", 0.6, 0.8), ("for", 0.8, 1.0),
                   ("you", 1.0, 1.2))
    out = wt.merge(first, second)
    assert [w["w"] for w in out] == ["what", "can", "we", "do", "for", "you"]
    assert [w["src"] for w in out] == ["both"] * 3 + ["second"] * 3
    assert all(w.get("listen") for w in out[3:]) and not any(w.get("listen") for w in out[:3])


def test_merge_flags_invented_and_differing_words():
    first = words(("buy", 0.0, 0.2), ("and", 0.2, 0.4), ("other", 0.4, 0.6), ("now", 0.6, 0.8))
    second = words(("buy", 0.0, 0.2), ("now", 0.6, 0.8))
    out = wt.merge(first, second)
    invented = [w for w in out if w.get("listen")]
    assert [w["w"] for w in invented] == ["and", "other"] and "invented" in invented[0]["why"]
    differ = wt.merge(words(("said", 0.0, 0.3), ("it", 0.3, 0.5)), words(("said", 0.0, 0.3), ("at", 0.3, 0.5)))
    assert differ[1]["listen"] and differ[1]["alt"] == "at"


def test_merge_takes_the_second_engines_time_when_the_first_is_implausible():
    first = words(("a", 0.0, 0.2), ("long", 0.2, 3.0), ("word", 3.0, 3.2))      # "long" lasts 2.8 s
    second = words(("a", 0.0, 0.2), ("long", 0.3, 0.7), ("word", 0.7, 0.9))
    out = wt.merge(first, second)
    assert (out[1]["s"], out[1]["e"], out[1]["timing"]) == (0.3, 0.7, "second")


def test_merge_output_is_ordered_and_never_overlaps():
    first = words(("a", 0.5, 0.9), ("b", 0.4, 0.45), ("c", 1.0, 1.0))
    out = wt.merge(first, first)
    for prev, nxt in zip(out, out[1:], strict=False):
        assert nxt["s"] >= prev["e"]
    assert all(w["e"] - w["s"] >= wt.MIN_WORD_SECONDS - 1e-9 for w in out)


def test_build_clamps_and_lists_what_to_listen_to():
    audio = wt.Audio(signal(("tone", 1.0), ("quiet", 3.0), ("tone", 1.0)))
    first = words(("for", 0.0, 0.3), ("eight", 0.3, 4.0))
    second = words(("for", 0.0, 0.3))
    res = wt.build(first, second, audio)
    eight = next(w for w in res["words"] if w["w"] == "eight")
    assert eight["e"] == 1.03 and res["stats"]["clamped"] == 1
    assert res["listen"][0]["w"] == "eight" and res["silences"] == [[1.0, 4.0]]


# ---- checks against the audio's own energy (found on the first live run, jobs/test-local-01) ---------------------
def test_words_after_the_audio_ends_or_in_silence_are_dropped():
    audio = wt.Audio(signal(("tone", 3.0), ("quiet", 2.0)))
    first = words(("hello", 0.0, 0.5), ("Thank", 3.5, 3.9), ("you.", 59.46, 59.98))
    res = wt.build(first, first, audio)
    assert [w["w"] for w in res["words"]] == ["hello"]
    reasons = {d["w"]: d["why"] for d in res["dropped"]}
    assert "no speech under it" in reasons["Thank"] and "after the audio ends" in reasons["you."]
    assert res["stats"]["dropped"] == 2


def test_speech_with_no_word_on_it_is_flagged():
    audio = wt.Audio(signal(("tone", 4.0), ("quiet", 1.0)))
    first = words(("but", 0.0, 0.5), ("carefully", 3.2, 3.9))        # a restart between 0.5 s and 3.2 s was dropped
    res = wt.build(first, first, audio)
    gap = [item for item in res["listen"] if item["i"] is None]
    assert len(gap) == 1
    assert gap[0]["s"] == pytest.approx(0.62, abs=0.03) and gap[0]["e"] == pytest.approx(3.08, abs=0.03)
    assert "no word on it" in gap[0]["why"]


def test_the_time_that_fits_the_audio_wins_and_a_stretched_end_is_shortened():
    # "rates." lasts into the pause and "Insurance" overlaps it (large-v3); turbo's times fit. Real values from a
    # live run, shifted by 15 s: the pause is 1.17-1.43 s and "Insurance" really starts at 1.44 s.
    audio = wt.Audio(signal(("tone", 1.17), ("quiet", 0.26), ("tone", 1.0), ("quiet", 0.8)))
    first = words(("the", 0.76, 0.90), ("rates.", 0.90, 1.82), ("Insurance", 0.84, 1.90), ("maintenance", 1.90, 2.56))
    second = words(("the", 0.74, 0.86), ("rates,", 0.86, 1.24), ("insurance,", 1.24, 2.00), ("maintenance", 2.00, 2.46))
    res = wt.build(first, second, audio)
    got = {w["w"]: (w["s"], w["e"]) for w in res["words"]}
    assert got["rates."][1] <= 1.2, "the end must stop at the pause"
    assert got["Insurance"][0] == pytest.approx(1.40, abs=0.02), "the start must be the speech onset after the pause"
    for prev, nxt in zip(res["words"], res["words"][1:], strict=False):
        assert nxt["s"] >= prev["e"]


def test_a_stretched_word_and_an_engine_start_gap_are_flagged():
    audio = wt.Audio(signal(("tone", 4.0), ("quiet", 1.0)))
    first = words(("look", 1.0, 2.6), ("at", 3.0, 3.3))
    second = words(("look", 1.0, 2.6), ("at", 2.2, 2.5))
    res = wt.build(first, second, audio)
    why = {item["w"]: item["why"] for item in res["listen"] if item["w"]}
    assert "lasts 1.6 s" in why["look"]
    assert "start" in why["at"] and "apart" in why["at"]


def test_a_word_in_a_pause_is_not_speech_even_with_a_click_inside():
    # a 30 ms click in a 0.27 s pause: silence_map already ignores it, the speech mask must too
    audio = wt.Audio(signal(("tone", 1.0), ("quiet", 0.12), ("tone", 0.03), ("quiet", 0.12), ("tone", 1.0),
                            ("quiet", 0.8)))
    assert audio.density(1.0, 1.27) < 0.2
    assert audio.density(0.2, 0.8) > 0.95


def test_offset_moves_the_audio_onto_the_transcripts_timeline():
    audio = wt.Audio(signal(("tone", 1.0), ("quiet", 0.6), ("tone", 0.5), ("quiet", 0.5)), offset=10.0)
    assert audio.duration == pytest.approx(12.6)
    assert audio.silences[0][0] == pytest.approx(11.0, abs=0.02)
    assert audio.density(10.2, 10.6) > 0.95 and audio.density(11.1, 11.5) < 0.1
    assert audio.density(0.2, 0.6) == 0.0, "before the window there is no audio"


def test_unreliable_floor_keeps_every_word_and_checks_nothing_by_energy():
    audio = wt.Audio(signal(("tone", 3.0)))
    first = words(("only", 0.2, 0.6), ("tone", 1.0, 1.4))
    res = wt.build(first, first, audio)
    assert len(res["words"]) == 2 and res["dropped"] == [] and res["reliable"] is False
    assert not any(item["i"] is None for item in res["listen"])


def test_another_transcript_is_compared_and_every_difference_is_listed():
    base = words(("rent", 0.0, 0.3), ("is", 0.3, 0.5), ("dead", 0.5, 0.8), ("money", 0.8, 1.2))
    ref = words(("rent", 0.0, 0.3), ("was", 0.3, 0.5), ("dead", 0.5, 0.8), ("money", 0.8, 1.2),
                ("really", 1.3, 1.6), ("truly", 1.6, 1.9))
    res = wt.build(base, base, None, [("fw-small", ref)])
    by_word = {item["w"]: item for item in res["listen"]}
    assert by_word["is"]["alt"] == "was" and "fw-small" in by_word["is"]["why"]
    extra = by_word["really truly"]
    assert extra["i"] is None and (extra["s"], extra["e"]) == (1.3, 1.9) and "dropped" in extra["why"]
    only_here = wt.build(words(("rent", 0.0, 0.3), ("ghost", 0.3, 0.6)), words(("rent", 0.0, 0.3), ("ghost", 0.3, 0.6)),
                         None, [("fw-small", words(("rent", 0.0, 0.3)))])
    assert "does not have this word" in only_here["listen"][0]["why"]


# ---- CLI -----------------------------------------------------------------------------------------------------------
def test_merge_command_round_trips_and_run_needs_a_key(tmp_path, monkeypatch, capsys):
    a, b, out = tmp_path / "a.json", tmp_path / "b.json", tmp_path / "out.json"
    a.write_text(json.dumps({"words": words(("hi", 0.0, 0.3))}), encoding="utf-8")
    b.write_text(json.dumps({"words": words(("hi", 0.0, 0.3), ("there", 0.3, 0.6))}), encoding="utf-8")
    assert wt.main(["merge", str(a), str(b), str(out)]) == 0
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert [w["w"] for w in saved["words"]] == ["hi", "there"] and saved["listen"][0]["w"] == "there"
    assert "1 to listen to" in capsys.readouterr().out
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert wt.main(["run", str(tmp_path / "x.wav"), str(out)]) == 2


def test_output_loads_in_the_graphics_planner(tmp_path):
    from app.gfx.plan import load_words

    res = wt.build(words(("rent", 0.0, 0.3), ("is", 0.3, 0.4)), words(("rent", 0.0, 0.3)))
    path = tmp_path / "words.json"
    path.write_text(json.dumps(res), encoding="utf-8")
    assert [(w.w, w.s, w.e) for w in load_words(path)] == [("rent", 0.0, 0.3), ("is", 0.3, 0.4)]
