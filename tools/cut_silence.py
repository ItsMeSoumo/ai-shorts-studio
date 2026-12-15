"""Lock the cut: trim long pauses on the 30 fps grid and carry the word times onto the final timeline (ADR-0014).

Replaces the cut.py every job wrote. Two steps, so the editor can look at (and change) the plan before cutting:

  python -I tools/cut_silence.py plan  jobs/<job-id> [--min-pause 0.35] [--drop 12.4-14.1 ...]
  python -I tools/cut_silence.py apply jobs/<job-id>

plan  reads edit/words_src.json (tools/intake.py) and writes edit/cut_plan.json: kept ranges in source frames.
      A measured pause of at least --min-pause (0.7 s) is cut down to ~0.35 s (PAD_OUT + PAD_IN, a natural breath);
      shorter pauses stay, because every cut is a visible jump on the uncut camera. --drop removes extra source
      ranges (a restart, a fluff), cut from the word before to the word after.
      Edit cut_plan.json by hand if you must; `apply` validates it.
apply cuts src/cut.mp4 (picture, near-lossless), work/voice_cut.wav (5 ms fades at each join) and writes
      edit/words_final.json (word times on the final timeline; text from the clip's first transcript when it has
      one, see CLAUDE.md "Keep caption text exactly as the first transcript"), work/plan_cut.json, and checks:
      every edge on the frame grid and in a measured pause, no word cut in half.
Exit 0 ok, 3 written but a check failed (read the lines), 2 bad input.
"""
from __future__ import annotations

import argparse
import difflib
import math
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobtools import FPS, find_clip, load_json, pcm, probe, rms_db, write_json  # noqa: E402

MIN_PAUSE = 0.70      # only pauses this long are cut: every cut is a visible jump on the uncut camera
MIN_CUT = 0.30        # ... and only when at least this much goes
PAD_OUT = 0.20        # kept after a word before a cut   } so ~0.35 s of the pause stays: a natural breath
PAD_IN = 0.15         # kept before a word after a cut   }
HEAD = 0.12           # kept before the first word
TAIL = 0.45           # kept after the last word (QA: the short ends 0.3-1.0 s after the last word)
MERGE_GAP = 0.08      # two measured pauses this close are one pause
EDGE_WINDOW = 0.02    # +-20 ms around each edge must be quiet
EDGE_MARGIN_DB = 6.0  # quiet = at most the measured pause threshold + this


def norm(w: str) -> str:
    return "".join(ch for ch in w.lower() if ch.isalnum() or ch in "%$'")


def _floor(t: float) -> int:
    return max(0, math.floor(t * FPS + 1e-6))


def _ceil(t: float) -> int:
    return math.ceil(t * FPS - 1e-6)


def pauses(words: list[dict], silences: list | None, min_pause: float) -> list[tuple[float, float]]:
    """Pauses between words, at least `min_pause` long: the measured silences (word_times) when there are any,
    else the gaps between word times. Silences before the first or after the last word are the head and tail."""
    first, last = words[0]["s"], words[-1]["e"]
    if silences:
        merged: list[list[float]] = []
        for lo, hi in sorted(silences):
            if merged and lo - merged[-1][1] <= MERGE_GAP:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        found = [(lo, hi) for lo, hi in merged if lo > first and hi < last]
    else:
        found = [(x["e"], y["s"]) for x, y in zip(words, words[1:], strict=False)]
    return [(lo, hi) for lo, hi in found if hi - lo >= min_pause]


def plan_ranges(words: list[dict], duration: float, min_pause: float = MIN_PAUSE,
                drops: list[tuple[float, float]] = (), silences: list | None = None) -> list[list[int]]:
    """Kept source ranges [a, b) in frames."""
    ws = sorted((w for w in words if not any(a <= w["s"] < b for a, b in drops)), key=lambda w: w["s"])
    if not ws:
        raise SystemExit("no words to keep")
    cuts = [(lo + PAD_OUT, hi - PAD_IN) for lo, hi in pauses(ws, silences, min_pause)
            if (hi - PAD_IN) - (lo + PAD_OUT) >= MIN_CUT]
    for lo, hi in drops:              # a dropped range is cut from the end of the word before to the next word
        before = [w["e"] for w in ws if w["e"] <= lo + 1e-6]
        after = [w["s"] for w in ws if w["s"] >= hi - 1e-6]
        if before and after:
            cuts.append((before[-1] + PAD_OUT, after[0] - PAD_IN))
    total = _floor(duration)
    keep: list[list[int]] = []
    start = _floor(max(ws[0]["s"] - HEAD, 0.0))
    for lo, hi in sorted(cuts):
        end, resume = _ceil(lo), _floor(hi)
        if resume > end and end > start:
            keep.append([start, end])
            start = max(resume, end)
    keep.append([start, min(_ceil(ws[-1]["e"] + TAIL), total)])
    return [r for r in keep if r[1] > r[0]]


def range_of(t: float, keep: list[list[int]]) -> int | None:
    for i, (a, b) in enumerate(keep):
        if a / FPS - 1e-6 <= t <= b / FPS + 1e-6:
            return i
    return None


def out_time(t: float, keep: list[list[int]]) -> float | None:
    """A source time on the final timeline (None when it falls in a removed range)."""
    i = range_of(t, keep)
    if i is None:
        return None
    acc = sum(b - a for a, b in keep[:i]) / FPS
    a, b = keep[i]
    return round(acc + min(max(t - a / FPS, 0.0), (b - a) / FPS), 3)


def first_transcript_text(words: list[dict], ref: list[dict]) -> list[str]:
    """Text per word from the clip's first transcript where the two line up one to one (else the merged word)."""
    text = [w["w"] for w in words]
    sm = difflib.SequenceMatcher(a=[norm(w["w"]) for w in words], b=[norm(w["w"]) for w in ref], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace") and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                text[i1 + k] = ref[j1 + k]["w"]
    return text


def remap(words: list[dict], keep: list[list[int]], text: list[str]) -> tuple[list[dict], list[dict]]:
    final, cut = [], []
    for w, t in zip(words, text, strict=True):
        s, e = out_time(w["s"], keep), out_time(w["e"], keep)
        whole = range_of(w["s"], keep) is not None and range_of(w["s"], keep) == range_of(w["e"], keep)
        if s is None or e is None or not whole:
            cut.append({"w": t, "s": w["s"], "e": w["e"]})
            continue
        item = {"w": t, "s": s, "e": e, "src_s": w["s"], "src_e": w["e"]}
        for k in ("listen", "why", "alt"):
            if k in w:
                item[k] = w[k]
        final.append(item)
    return final, cut


def parse_drop(text: str) -> tuple[float, float]:
    a, _, b = text.partition("-")
    lo, hi = float(a), float(b)
    if hi <= lo:
        raise argparse.ArgumentTypeError(f"--drop {text}: end must be after start")
    return lo, hi


def cmd_plan(job: Path, min_pause: float, drops: list[tuple[float, float]]) -> int:
    src = load_json(job / "edit" / "words_src.json")
    duration = probe(find_clip(job), count_frames=False)["duration"]
    keep = plan_ranges(src["words"], duration, min_pause, drops, src.get("silences"))
    frames = sum(b - a for a, b in keep)
    removed = [[round(b1 / FPS, 3), round(a2 / FPS, 3)] for (_, b1), (a2, _) in zip(keep, keep[1:], strict=False)]
    write_json(job / "edit" / "cut_plan.json", {"fps": FPS, "keep_frames": keep, "min_pause": min_pause,
                                                 "drops": [list(d) for d in drops], "frames": frames,
                                                 "duration": round(frames / FPS, 4), "removed_seconds": removed})
    print(f"plan: {len(keep)} ranges, {len(removed)} cuts, {frames} frames = {frames / FPS:.3f} s "
          f"(source {duration:.2f} s)")
    for a, b in removed:
        print(f"  cut {a:6.2f}-{b:6.2f} s ({b - a:.2f} s)")
    print("next: python -I tools/cut_silence.py apply " + job.as_posix())
    return 0


def cut_media(clip: Path, keep: list[list[int]], picture: Path, voice: Path) -> None:
    picture.parent.mkdir(parents=True, exist_ok=True)
    voice.parent.mkdir(parents=True, exist_ok=True)
    vsel = "+".join(f"between(n,{a},{b - 1})" for a, b in keep)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-an", "-vf",
                    f"select='{vsel}',setpts=N/{FPS}/TB", "-r", str(FPS), "-c:v", "libx264", "-crf", "12",
                    "-preset", "medium", "-pix_fmt", "yuv420p", str(picture)], check=True)
    parts = []
    for i, (a, b) in enumerate(keep):
        d = (b - a) / FPS
        parts.append(f"[0:a]atrim=start={a / FPS:.6f}:end={b / FPS:.6f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d=0.005,afade=t=out:st={max(d - 0.005, 0):.6f}:d=0.005[a{i}]")
    graph = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(keep))) + \
        f"concat=n={len(keep)}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-filter_complex", graph, "-map", "[out]",
                    "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(voice)], check=True)


def edge_report(audio: Path, keep: list[list[int]], duration: float, threshold: float) -> list[dict]:
    edges = []
    for i, (a, b) in enumerate(keep):
        for f, side in ((a, "in"), (b, "out")):
            t = f / FPS
            if (side == "in" and i == 0) or (side == "out" and i == len(keep) - 1) or t <= 0 or t >= duration:
                continue      # the head and the tail are fades to/from nothing, not joins
            level = rms_db(pcm(audio, 48000, max(t - EDGE_WINDOW, 0.0), 2 * EDGE_WINDOW))
            edges.append({"t_src": round(t, 4), "side": side, "rms_db": level, "quiet": level <= threshold})
    return edges


def cmd_apply(job: Path) -> int:
    plan = load_json(job / "edit" / "cut_plan.json")
    keep = [[int(a), int(b)] for a, b in plan["keep_frames"]]
    if any(b <= a for a, b in keep) or any(b1 > a2 for (_, b1), (a2, _) in zip(keep, keep[1:], strict=False)):
        print("cut_plan.json: ranges must be increasing and must not overlap", file=sys.stderr)
        return 2
    clip = find_clip(job)
    src = load_json(job / "edit" / "words_src.json")
    ref_path = job / "input" / "words.json"
    words = src["words"]
    text = first_transcript_text(words, load_json(ref_path)["words"]) if ref_path.is_file() else \
        [w["w"] for w in words]
    final, cut = remap(words, keep, text)
    picture, voice = job / "src" / "cut.mp4", job / "work" / "voice_cut.wav"
    cut_media(clip, keep, picture, voice)

    frames = sum(b - a for a, b in keep)
    got = probe(picture)["video"]["frames"]
    audio = job / "work" / "src_mono.wav"
    if not audio.is_file():
        audio = clip
    import word_times
    sil = word_times.silence_map(word_times.load_audio(audio))
    threshold = round(sil["thr_db"] + EDGE_MARGIN_DB, 1)
    duration = probe(clip, count_frames=False)["duration"]
    edges = edge_report(audio, keep, duration, threshold)
    write_json(job / "edit" / "words_final.json", {"words": final})
    write_json(job / "work" / "plan_cut.json", {
        "fps": FPS, "keep_frames": keep, "keep_seconds": [[round(a / FPS, 4), round(b / FPS, 4)] for a, b in keep],
        "frames": frames, "duration": round(frames / FPS, 4), "picture_frames": got, "words_cut": cut,
        "edge_threshold_db": threshold, "edges": edges})
    problems = []
    if got != frames:
        problems.append(f"src/cut.mp4 has {got} frames, the plan {frames}")
    problems += [f"edge at {e['t_src']} s ({e['side']}) is not in a pause: {e['rms_db']} dBFS > {threshold}"
                 for e in edges if not e["quiet"]]
    problems += [f"word {w['w']!r} at {w['s']:.2f}-{w['e']:.2f} s falls in a cut" for w in cut]
    print(f"cut: {len(keep)} ranges, {frames} frames = {frames / FPS:.4f} s; {len(final)} words on the final "
          f"timeline; {len(edges)} joins, loudest {max((e['rms_db'] for e in edges), default=-120)} dBFS "
          f"(limit {threshold})")
    print("wrote src/cut.mp4, work/voice_cut.wav, edit/words_final.json, work/plan_cut.json")
    for msg in problems:
        print(f"CHECK FAILED: {msg}")
    print("next: python -I tools/audio_master.py run work/voice_cut.wav work/voice_final.wav" if not problems
          else "NOT OK: change edit/cut_plan.json (or --drop) and apply again")
    return 3 if problems else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Trim pauses on the frame grid and remap word times.")
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("job", type=Path)
    pl.add_argument("--min-pause", type=float, default=MIN_PAUSE)
    pl.add_argument("--drop", type=parse_drop, action="append", default=[], help="source range to remove, S-E")
    ap = sub.add_parser("apply")
    ap.add_argument("job", type=Path)
    a = p.parse_args(argv)
    if not (a.job / "edit" / "words_src.json").is_file():
        print("edit/words_src.json is missing: run tools/intake.py first", file=sys.stderr)
        return 2
    if a.cmd == "plan":
        return cmd_plan(a.job, a.min_pause, a.drop)
    if not (a.job / "edit" / "cut_plan.json").is_file():
        print("edit/cut_plan.json is missing: run `plan` first", file=sys.stderr)
        return 2
    return cmd_apply(a.job)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
