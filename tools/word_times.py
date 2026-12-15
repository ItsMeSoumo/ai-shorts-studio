"""Word times for a clip: two Groq transcripts merged, word ends clamped to measured silences (ADR-0012).

One tested tool instead of a new transcription script per job. Rules it applies come from training/05_mistakes_log.md:
  - Groq whisper-large-v3 can DROP words (or invent them) at its internal ~30 s chunk boundary, so a second model
    (whisper-large-v3-turbo) is transcribed too, and every disagreement goes on a "listen" list;
  - Groq word times can be off by up to ~0.5 s and turbo stretches word ends into pauses, so word ends are clamped to
    the pauses measured in the audio (noise floor + 6 dB, never a fixed -35 dB);
  - both engines invent words in silence ("Thank you." in the tail) and drop restarts, so every word is checked
    against the audio's own energy: words with no speech under them are dropped (and listed), and speech with no word
    on it is flagged. Found on the first live run (jobs/test-local-01, 2026-11-28).

  python -I tools/word_times.py run AUDIO OUT.json [--models a,b] [--offset S] [--prompt TEXT] [--also REF.json ...]
      needs GROQ_API_KEY in the environment; AUDIO is any file ffmpeg reads (it is sent as 16 kHz mono FLAC)
  python -I tools/word_times.py merge FIRST.json SECOND.json OUT.json [--audio AUDIO] [--offset S] [--also REF.json]
  python -I tools/word_times.py silences AUDIO                                           (offline)
  --also: another transcript on the same timeline (for example input/words.json); every difference goes on the
  listen list. --offset: the AUDIO starts this many seconds into the times of the transcripts (a window re-run).

OUT.json: {"words": [{"w", "s", "e", "src", "listen"?, "why"?, "alt"?}], "listen": [...], "dropped": [...],
           "silences": [[a, b]], "stats": {...}}. A listen entry has i (word index, or null for speech without a word).
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
DEFAULT_MODELS = ("whisper-large-v3", "whisper-large-v3-turbo")
DEFAULT_PROMPT = "presenter, Shorts Studio, rent, mortgage, equity, stamp duty."
SAMPLE_RATE = 16000
MAX_WORD_SECONDS = 1.2        # a longer word is a stretched time, not speech
MIN_WORD_SECONDS = 0.08
MIN_CONTRAST_DB = 20.0        # speech must be this far above the noise floor, else the floor is not trustworthy
FRAME = 0.01                  # energy frames are 10 ms
BLIP_FRAMES = 5               # a burst under 50 ms is a click, not speech
SPEECH_GAP_FRAMES = 15        # a dip under 0.15 s inside speech (a consonant, a breath) does not split it
DROP_DENSITY = 0.10           # a word with less speech than this under it was not said
LOW_DENSITY = 0.40            # ... and below this its time probably does not match the speech
UNCOVERED_SECONDS = 0.5       # speech this long with no word on it is flagged
START_DISAGREE_SECONDS = 0.5  # the engines put a word's start this far apart


def norm(word: str) -> str:
    return re.sub(r"[^a-z0-9%$']", "", word.lower())


# ---- Groq ----------------------------------------------------------------------------------------------------------
def parse_groq(data: dict, offset: float = 0.0) -> dict:
    words = [{"w": w["word"].strip(), "s": round(w["start"] + offset, 3), "e": round(w["end"] + offset, 3)}
             for w in data.get("words", [])]
    segments = [{"s": round(s["start"] + offset, 3), "e": round(s["end"] + offset, 3), "lp": s.get("avg_logprob"),
                 "t": s["text"]} for s in data.get("segments", [])]
    return {"words": words, "segments": segments, "text": data.get("text")}


def to_flac(audio: Path, out: Path) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(audio), "-ac", "1", "-ar", str(SAMPLE_RATE),
                    "-c:a", "flac", str(out)], check=True)
    return out


def transcribe(audio: Path, model: str, key: str, prompt: str = DEFAULT_PROMPT, offset: float = 0.0,
               post=None) -> dict:
    """One Groq transcription with word and segment timestamps. `post` is injectable for tests."""
    if post is None:
        import requests
        post = requests.post
    with open(audio, "rb") as fh:
        res = post(GROQ_URL, headers={"Authorization": f"Bearer {key}"},
                   files={"file": (audio.name, fh, "audio/flac")},
                   data=[("model", model), ("response_format", "verbose_json"), ("language", "en"),
                         ("temperature", "0"), ("prompt", prompt),
                         ("timestamp_granularities[]", "word"), ("timestamp_granularities[]", "segment")],
                   timeout=180)
    if res.status_code != 200:
        raise RuntimeError(f"Groq {model} failed: HTTP {res.status_code} {res.text[:200]}")
    return parse_groq(res.json(), offset)


# ---- audio ---------------------------------------------------------------------------------------------------------
def load_audio(path: Path, sr: int = SAMPLE_RATE) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def frame_db(x: np.ndarray, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Energy of every 10 ms frame, in dB."""
    hop = int(sr * FRAME)
    n = len(x) // hop
    if n < 10:
        raise ValueError("audio is too short to measure")
    return 20 * np.log10(np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))


def silence_map(x: np.ndarray, sr: int = SAMPLE_RATE, *, min_pause: float = 0.25, margin_db: float = 6.0,
                percentile: float = 8.0, threshold_db: float | None = None) -> dict:
    """Pauses from frame energy (10 ms frames). The threshold sits `margin_db` above the measured noise floor;
    loud blips under 50 ms inside a pause do not break it."""
    db = frame_db(x, sr)
    n = len(db)
    floor = float(np.percentile(db, percentile))
    thr = floor + margin_db if threshold_db is None else threshold_db
    contrast = float(np.percentile(db, 90)) - floor
    if threshold_db is None and contrast < MIN_CONTRAST_DB:
        # Almost no pauses (the percentile landed on speech): the whole clip would count as silence and clamping
        # would cut every word. Report no pauses instead.
        return {"floor_db": round(floor, 1), "thr_db": round(thr, 1), "silences": [], "reliable": False,
                "warning": f"no clear noise floor (speech is only {contrast:.0f} dB above it); pauses not measured"}
    quiet = db < thr

    runs: list[list] = []                      # [is_quiet, first_frame, end_frame]
    i = 0
    while i < n:
        j = i
        while j < n and quiet[j] == quiet[i]:
            j += 1
        runs.append([bool(quiet[i]), i, j])
        i = j
    for run in runs:
        if not run[0] and run[2] - run[1] < 5:
            run[0] = True
    merged: list[list[int]] = []
    for is_quiet, a, b in runs:
        if is_quiet:
            if merged and merged[-1][1] == a:
                merged[-1][1] = b
            else:
                merged.append([a, b])
    need = round(min_pause * 100)
    silences = [[round(a / 100, 2), round(b / 100, 2)] for a, b in merged if b - a >= need]
    return {"floor_db": round(floor, 1), "thr_db": round(thr, 1), "silences": silences, "reliable": True}


def drop_blips(mask: np.ndarray, frames: int) -> np.ndarray:
    """Remove the speech runs shorter than `frames`: a click or a breath inside a pause is not speech (the same
    rule silence_map uses, so the pauses and the speech mask agree)."""
    out = mask.copy()
    n, i = len(mask), 0
    while i < n:
        if not mask[i]:
            i += 1
            continue
        j = i
        while j < n and mask[j]:
            j += 1
        if j - i < frames:
            out[i:j] = False
        i = j
    return out


def close_gaps(mask: np.ndarray, frames: int) -> np.ndarray:
    """Fill the quiet runs shorter than `frames` that sit between two speech runs."""
    out = mask.copy()
    n, i = len(mask), 0
    while i < n:
        if mask[i]:
            i += 1
            continue
        j = i
        while j < n and not mask[j]:
            j += 1
        if i > 0 and j < n and j - i < frames:
            out[i:j] = True
        i = j
    return out


class Audio:
    """A measured audio file: the pause map and, per 10 ms frame, whether there is speech. `offset` is the time of the
    first sample in the transcripts' own timeline (a window re-run uses --offset)."""

    def __init__(self, x: np.ndarray, sr: int = SAMPLE_RATE, offset: float = 0.0):
        self.offset = offset
        self.duration = round(offset + len(x) / sr, 3)
        info = silence_map(x, sr)
        self.reliable = bool(info.get("reliable"))
        self.info = {**info, "silences": [[round(a + offset, 2), round(b + offset, 2)] for a, b in info["silences"]]}
        self.silences = self.info["silences"]
        db = frame_db(x, sr)
        self.speech = (close_gaps(drop_blips(db >= info["thr_db"], BLIP_FRAMES), SPEECH_GAP_FRAMES)
                       if self.reliable else None)

    def density(self, start: float, end: float) -> float:
        """Share of the frames in [start, end] that carry speech (1.0 when the floor cannot be trusted)."""
        if self.speech is None:
            return 1.0
        a = max(0, int(round((start - self.offset) / FRAME)))
        b = min(len(self.speech), int(round((end - self.offset) / FRAME)))
        return float(self.speech[a:b].mean()) if b > a else 0.0

    def uncovered(self, words: list[dict], min_seconds: float = UNCOVERED_SECONDS, tol: float = 0.12) -> list[list]:
        """Speech runs (start, end) that no word covers: words the engines dropped, or a restart."""
        if self.speech is None:
            return []
        covered = np.zeros(len(self.speech), dtype=bool)
        for w in words:
            a = max(0, int(round((w["s"] - tol - self.offset) / FRAME)))
            b = min(len(covered), int(round((w["e"] + tol - self.offset) / FRAME)) + 1)
            covered[a:b] = True
        gap, runs, i = self.speech & ~covered, [], 0
        while i < len(gap):
            if not gap[i]:
                i += 1
                continue
            j = i
            while j < len(gap) and gap[j]:
                j += 1
            if (j - i) * FRAME >= min_seconds:
                runs.append([round(i * FRAME + self.offset, 2), round(j * FRAME + self.offset, 2)])
            i = j
        return runs


def clamp_to_silences(words: list[dict], silences: list, min_pause: float = 0.2) -> int:
    """A word end that runs into a pause is cut back to the pause start; a word start stamped inside a pause moves to
    the speech onset. Edits `words` in place and returns how many times a time was changed."""
    changed = 0
    for w in words:
        for a, b in silences:
            if b - a < min_pause - 1e-9:      # 2.0 - 1.8 is 0.19999999999999996
                continue
            if w["s"] + 0.08 < a < w["e"]:
                w["e"] = round(a + 0.03, 3)
                changed += 1
            if a - 0.10 <= w["s"] < b - 0.05 and b < w["e"]:
                w["s"] = round(b - 0.03, 3)
                changed += 1
    return changed


# ---- merge ---------------------------------------------------------------------------------------------------------
def fix_order(words: list[dict]) -> None:
    """Words never overlap and never last less than MIN_WORD_SECONDS."""
    prev_end = 0.0
    for w in words:
        if w["s"] < prev_end:
            w["s"] = round(prev_end, 3)
        if w["e"] < w["s"] + MIN_WORD_SECONDS:
            w["e"] = round(w["s"] + MIN_WORD_SECONDS, 3)
        prev_end = w["e"]


def resolve_overlaps(words: list[dict]) -> None:
    """A word that starts before the previous one ends: the previous end was stretched (the usual Whisper habit), so
    shorten it. Pushing the next start later made "Insurance" 0.4 s late on the first live run."""
    for prev, w in zip(words, words[1:], strict=False):
        if w["s"] < prev["e"] and w["s"] - prev["s"] >= MIN_WORD_SECONDS:
            prev["e"] = round(w["s"], 3)


def settle(words: list[dict]) -> None:
    resolve_overlaps(words)
    fix_order(words)


def flag(word: dict, why: str, alt: str | None = None) -> None:
    word["why"] = f"{word['why']}; {why}" if word.get("listen") else why
    word["listen"] = True
    if alt and "alt" not in word:
        word["alt"] = alt


def time_score(c: dict, prev_end: float, audio: Audio | None) -> float:
    """How believable a candidate time is: speech under it, no overlap with the word before, not stretched."""
    score = audio.density(c["s"], c["e"]) if audio else 1.0
    if c["s"] < prev_end - 0.05:
        score -= 0.3 + min(0.5, prev_end - c["s"])
    if c["e"] - c["s"] > MAX_WORD_SECONDS:
        score -= 0.5
    if c["e"] - c["s"] < MIN_WORD_SECONDS:
        score -= 0.2
    return score


def merge(first: list[dict], second: list[dict], audio: Audio | None = None) -> list[dict]:
    """Text from `first`; `second` fills what `first` dropped and marks every disagreement `listen`. For a word both
    engines heard, the time that fits the audio better wins (ties keep `first`). Output words are ordered and never
    overlap."""
    a = [norm(w["w"]) for w in first]
    b = [norm(w["w"]) for w in second]
    out: list[dict] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                p, s = dict(first[i1 + k], src="both"), second[j1 + k]
                prev_end = out[-1]["e"] if out else 0.0
                if time_score(s, prev_end, audio) > time_score(p, prev_end, audio) + 1e-9:
                    p["s"], p["e"], p["timing"] = s["s"], s["e"], "second"
                gap = abs(first[i1 + k]["s"] - s["s"])
                if gap >= START_DISAGREE_SECONDS:
                    flag(p, f"the engines put its start {gap:.1f} s apart")
                out.append(p)
        elif op == "replace":
            alt = " ".join(w["w"] for w in second[j1:j2])
            out += [dict(p, src="first", listen=True, why="the engines hear different words", alt=alt)
                    for p in first[i1:i2]]
        elif op == "delete":
            out += [dict(p, src="first", listen=True, why="only the first engine has this word (invented?)")
                    for p in first[i1:i2]]
        else:
            out += [dict(s, src="second", listen=True, why="the first engine dropped this word") for s in second[j1:j2]]
    settle(out)
    return out


def audit(words: list[dict], audio: Audio) -> tuple[list[dict], list[dict]]:
    """Drop what cannot have been said (after the audio ends, or no speech under it) and flag what looks wrong
    (stretched, little speech under it). Returns (kept, dropped)."""
    kept, dropped = [], []
    for w in words:
        if w["s"] >= audio.duration - 0.01:
            dropped.append({"w": w["w"], "s": w["s"], "why": "starts after the audio ends (invented)"})
            continue
        w["e"] = min(w["e"], audio.duration)
        density = audio.density(w["s"], w["e"])
        if density < DROP_DENSITY:
            dropped.append({"w": w["w"], "s": w["s"],
                            "why": f"no speech under it ({density:.0%} of its frames above the noise floor): invented"})
            continue
        if w["e"] - w["s"] > MAX_WORD_SECONDS:
            flag(w, f"lasts {w['e'] - w['s']:.1f} s (a stretched time or words missing inside it)")
        if density < LOW_DENSITY:
            flag(w, f"little speech under it ({density:.0%}): its time may be off")
        kept.append(w)
    return kept, dropped


def compare_reference(words: list[dict], ref: list[dict], name: str) -> list[dict]:
    """Flag every difference from another transcript on the same timeline. Words only the reference has cannot be
    placed, so they come back as entries with a time span; words the engines have are flagged in place."""
    extra = []
    a, b = [norm(w["w"]) for w in words], [norm(w["w"]) for w in ref]
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        heard = " ".join(w["w"] for w in ref[j1:j2])
        if op == "replace":
            for w in words[i1:i2]:
                flag(w, f"reference '{name}' hears: {heard}", alt=heard)
        elif op == "delete":
            for w in words[i1:i2]:
                flag(w, f"reference '{name}' does not have this word")
        elif op == "insert":
            extra.append({"i": None, "w": heard, "s": ref[j1]["s"], "e": ref[j2 - 1]["e"], "alt": heard,
                          "why": f"reference '{name}' has words the engines dropped"})
    return extra


def build(first: list[dict], second: list[dict], audio: Audio | None = None,
          references: list[tuple[str, list[dict]]] | None = None) -> dict:
    words = merge(first, second, audio)
    clamped, dropped = 0, []
    if audio:
        clamped = clamp_to_silences(words, audio.silences)
        settle(words)
        words, dropped = audit(words, audio)
    extra = []
    for name, ref in references or []:
        extra += compare_reference(words, ref, name)
    uncovered = audio.uncovered(words) if audio else []
    listen = [{"i": i, "w": w["w"], "s": w["s"], "why": w["why"], **({"alt": w["alt"]} if "alt" in w else {})}
              for i, w in enumerate(words) if w.get("listen")]
    listen += extra + [{"i": None, "w": None, "s": lo, "e": hi,
                        "why": f"speech for {hi - lo:.1f} s with no word on it (dropped words, a restart or noise)"}
                       for lo, hi in uncovered]
    listen.sort(key=lambda item: item["s"])
    info = audio.info if audio else {"silences": []}
    return {"words": words, "listen": listen, "dropped": dropped, **info,
            "stats": {"words": len(words), "listen": len(listen), "clamped": clamped, "dropped": len(dropped),
                      "first": len(first), "second": len(second)}}


# ---- CLI -----------------------------------------------------------------------------------------------------------
def report(result: dict) -> None:
    st = result["stats"]
    print(f"{st['words']} words ({st['first']} / {st['second']} from the two engines), {st['clamped']} times clamped, "
          f"{st['dropped']} dropped, {len(result['silences'])} pauses, {st['listen']} to listen to")
    if result.get("warning"):
        print(f"  WARNING: {result['warning']}")
    for item in result["dropped"]:
        print(f"  dropped {item['s']:6.2f}s  {item['w']!r}: {item['why']}")
    for item in result["listen"]:
        alt = f" (other: {item['alt']})" if "alt" in item and item.get("w") != item["alt"] else ""
        span = f"-{item['e']:.2f}s" if "e" in item else "s"
        what = repr(item["w"]) if item["w"] else "(no word)"
        print(f"  listen {item['s']:6.2f}{span}  {what}: {item['why']}{alt}")


def load_references(paths: list[Path] | None) -> list[tuple[str, list[dict]]]:
    return [(p.stem, json.loads(p.read_text(encoding="utf-8"))["words"]) for p in paths or []]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Word times from two Groq engines, clamped to measured pauses (ADR-0012).")
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("run", help="transcribe with two models, merge, clamp")
    r.add_argument("audio", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--models", default=",".join(DEFAULT_MODELS), help="two Groq model ids, comma separated")
    r.add_argument("--offset", type=float, default=0.0, help="seconds added to every time")
    r.add_argument("--prompt", default=DEFAULT_PROMPT)
    r.add_argument("--also", type=Path, action="append", help="another transcript on the same timeline to compare")
    m = sub.add_parser("merge", help="merge two saved transcripts (offline)")
    m.add_argument("first", type=Path)
    m.add_argument("second", type=Path)
    m.add_argument("out", type=Path)
    m.add_argument("--audio", type=Path, help="check the words against this audio (pauses, energy)")
    m.add_argument("--offset", type=float, default=0.0, help="where --audio starts in the transcripts' timeline")
    m.add_argument("--also", type=Path, action="append", help="another transcript on the same timeline to compare")
    s = sub.add_parser("silences", help="print the pauses of an audio file")
    s.add_argument("audio", type=Path)
    a = p.parse_args(argv)

    if a.mode == "silences":
        res = silence_map(load_audio(a.audio))
        print(f"noise floor {res['floor_db']} dB, threshold {res['thr_db']} dB")
        if res.get("warning"):
            print(f"WARNING: {res['warning']}")
        for lo, hi in res["silences"]:
            print(f"{lo:6.2f}-{hi:6.2f} ({hi - lo:.2f})")
        return 0
    if a.mode == "merge":
        first = json.loads(a.first.read_text(encoding="utf-8"))["words"]
        second = json.loads(a.second.read_text(encoding="utf-8"))["words"]
        audio = Audio(load_audio(a.audio), offset=a.offset) if a.audio else None
        result = build(first, second, audio, load_references(a.also))
    else:
        models = [m.strip() for m in a.models.split(",") if m.strip()]
        if len(models) != 2:
            p.error("--models needs exactly two model ids")
        key = os.environ.get("GROQ_API_KEY")
        if not key:
            print("GROQ_API_KEY is not set", file=sys.stderr)
            return 2
        with tempfile.TemporaryDirectory(prefix="word-times-") as tmp:
            flac = to_flac(a.audio, Path(tmp) / "audio.flac")
            first, second = (transcribe(flac, mdl, key, a.prompt, a.offset)["words"] for mdl in models)
        result = build(first, second, Audio(load_audio(a.audio), offset=a.offset), load_references(a.also))
        result["models"] = models
    a.out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    report(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
