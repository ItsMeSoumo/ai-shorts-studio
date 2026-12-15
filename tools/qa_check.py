"""Every measured QA check of training/04_qa_checklist.md in one command, with numbers (ADR-0014).

Replaces the qa_sync.py / fill.py / sizes scripts each job wrote and the slow `hyperframes inspect` pass.
The looked-at checks (key quality, claims, B-roll, text over the face) stay with the editor.

  python -I tools/qa_check.py run jobs/<job-id> [--video out/short_v1.mp4] [--no-words]

Reads: the video, work/plan.json, gfx/compose.json + gfx/compositions/, qa/hf_gate.json, work/plan_cut.json and
work/src_mono.wav (tools/cut_silence.py), edit/words_final.json, and work/layouts.json with the style's
`layout_shares` (QA 17, tools/layout_shares.py).
--no-words skips QA 4 (re-transcribing the final file with two Groq engines; needs GROQ_API_KEY).
Writes qa/qa_check.json and qa/qa_check.md (the rows for VERIFY.md). Prints one line per check.
Exit 0 every measured check passed, 3 at least one failed or could not be measured, 2 bad input.
"""
from __future__ import annotations

import argparse
import collections
import difflib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobtools import FPS, load_json, pcm, probe, use_repo_paths, write_json  # noqa: E402

use_repo_paths()
import audio_master  # noqa: E402
import layout_shares  # noqa: E402
import music  # noqa: E402
import numpy as np  # noqa: E402
import sfx  # noqa: E402

LUFS, LUFS_TOL, PEAK_MAX, PAUSE_MAX = -14.0, 1.0, -1.5, -50.0
SYNC_MAX_MS = 10.0
EMPTY_STD, EMPTY_BAND, EMPTY_SECONDS, STRIP_FPS = 3.0, 0.15, 1.0, 3


def row(n: str, name: str, ok: bool | None, result: str, **data) -> dict:
    return {"n": n, "check": name, "ok": ok, "result": result, **data}


def check_format(video: Path) -> dict:
    info = probe(video)
    v, a = info.get("video") or {}, info.get("audio") or {}
    fps = v.get("fps_real")
    problems = []
    if (v.get("width"), v.get("height")) != (1080, 1920):
        problems.append(f"{v.get('width')}x{v.get('height')}")
    if v.get("codec") != "h264" or v.get("pix_fmt") != "yuv420p":
        problems.append(f"{v.get('codec')} {v.get('pix_fmt')}")
    if fps is None or abs(fps - FPS) > 0.05:
        problems.append(f"{fps} fps")
    if a.get("codec") != "aac" or a.get("sample_rate") != 48000:
        problems.append(f"audio {a.get('codec')} {a.get('sample_rate')}")
    if not 30 <= info["duration"] <= 60.5:
        problems.append(f"{info['duration']} s (30-60)")
    text = (f"{v.get('width')}x{v.get('height')} {v.get('codec')} {v.get('pix_fmt')}, {fps} fps, "
            f"{v.get('frames')} frames, {a.get('codec')} {a.get('sample_rate')} Hz, {info['duration']} s")
    return row("1", "Format", not problems, text + (f" (bad: {', '.join(problems)})" if problems else ""),
               duration=info["duration"], frames=v.get("frames"))


def check_loudness(video: Path, voice_only: Path | None = None) -> tuple[dict, dict]:
    """Loudness on the final file. The room in the pauses is measured on the voice alone when a music bed fills the
    pauses by design (ADR-0025, `voice_only`), else on the final file."""
    m = audio_master.measure(video)
    loud = row("2", "Loudness", abs(m["lufs"] - LUFS) <= LUFS_TOL and m["true_peak"] <= PEAK_MAX,
               f"{m['lufs']} LUFS, {m['true_peak']} dBTP (pass: {LUFS} +/- {LUFS_TOL}, <= {PEAK_MAX})")
    p = audio_master.measure(voice_only)["pause_db"] if voice_only is not None else m["pause_db"]
    where = f" on {voice_only.name} (music fills the pauses)" if voice_only is not None else ""
    pause = row("13a", "Room in the pauses", p <= PAUSE_MAX, f"pauses {p} dBFS{where} (pass: <= {PAUSE_MAX})")
    return loud, pause


def check_music(job: Path) -> dict:
    """QA 18: a music bed only from the licensed library, at the brand sheet's level under the voice (music.py)."""
    ok, text = music.qa_row(job)
    return row("18", "Music bed", ok, text)


def check_sfx(job: Path) -> dict:
    """QA 19: SFX follow the style's `sfx:` setting, only our own files on checked cues (sfx.py)."""
    style = job / "input" / "style.md"
    _, wanted = music.style_sound(style.read_text(encoding="utf-8")) if style.is_file() else (None, None)
    ok, text = sfx.qa_row(job, wanted)
    return row("19", "Sound effects", ok, text)


def check_sync(video: Path, voice: Path | None) -> dict:
    if voice is None or not voice.is_file():
        return row("3", "A/V sync", None, "voice track not found (plan.media.voice)")
    a, b = pcm(video), pcm(voice)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    lags = range(-160, 161)          # +-10 ms at 16 kHz
    best = max(lags, key=lambda k: float(np.dot(a[max(k, 0):n + min(k, 0)], b[max(-k, 0):n - max(k, 0)])))
    ms = best / 16.0
    return row("3", "A/V sync", abs(ms) <= SYNC_MAX_MS, f"audio vs voice track: {ms:+.1f} ms (pass: <= {SYNC_MAX_MS})",
               lag_ms=ms)


def check_cuts(job: Path) -> dict:
    path = job / "work" / "plan_cut.json"
    if not path.is_file():
        return row("7", "Cuts", None, "work/plan_cut.json missing (use tools/cut_silence.py)")
    cut = load_json(path)
    if "edges" not in cut:
        return row("7", "Cuts", None, "work/plan_cut.json was not written by tools/cut_silence.py: joins not measured")
    edges = cut["edges"]
    off_grid = [a for r in cut["keep_frames"] for a in r if a != int(a)]
    loud = [e for e in edges if not e.get("quiet")]
    worst = max((e["rms_db"] for e in edges), default=None)
    return row("7", "Cuts", not off_grid and not loud and not cut.get("words_cut"),
               f"{len(edges)} joins on the {FPS} fps grid, loudest {worst} dBFS (limit {cut.get('edge_threshold_db')})"
               + (f"; {len(cut['words_cut'])} word(s) cut" if cut.get("words_cut") else ""))


def font_sizes(gfx: Path) -> dict[str, list[int]]:
    sizes = {}
    for f in sorted((gfx / "compositions").glob("*.html")):
        s = f.read_text(encoding="utf-8")
        found = {int(x) for x in re.findall(r"font-size:\s*(\d+)px", s)} | \
                {int(x) for x in re.findall(r'font-size="(\d+)"', s)}
        if found:
            sizes[f.stem] = sorted(found)
    return sizes


def check_sizes(gfx: Path) -> dict:
    """Reported, not judged: in frame `open` the editor sets type from the design guidance
    (training/design/typography.md); the HyperFrames check judges what a phone can read."""
    sizes = font_sizes(gfx)
    if not sizes:
        return row("12", "Text sizes", None, "no composition found in gfx/compositions/")
    text = ", ".join(f"{k} {v[0]}-{v[-1]}" if len(v) > 1 else f"{k} {v[0]}" for k, v in sizes.items())
    return row("12", "Text sizes", True, f"{text} px (readability: see the gate's craft findings)", sizes=sizes)


def check_motion(gfx: Path) -> dict:
    """Reported, not judged: a linear ease is a valid choice (a slow push), so it is listed, not failed."""
    eases = collections.Counter()
    for f in [*(gfx / "compositions").glob("*.html"), gfx / "index.html"]:
        if f.is_file():
            eases.update(re.findall(r"""["']?ease["']?\s*:\s*["']([^"']+)["']""", f.read_text(encoding="utf-8")))
    return row("15", "Motion (easing)", True,
               f"{sum(eases.values())} tweens, eases: {', '.join(sorted(eases)) or 'none'}")


def check_style(gfx: Path) -> dict:
    """Frame `open` (ADR-0015) has no effects whitelist: every scene is designed for the clip."""
    path = gfx / "compose.json"
    if not path.is_file():
        return row("16", "Style", None, "gfx/compose.json missing (compose with tools/compose.py)")
    comp = load_json(path)
    ok = comp.get("frame") == "open"
    return row("16", "Style", ok, f"style {comp.get('style')!r}, frame {comp.get('frame')!r}"
               + ("" if ok else " (only frame 'open' is supported)"))


def check_gate(job: Path) -> tuple[dict, dict]:
    path = job / "qa" / "hf_gate.json"
    if not path.is_file():
        none = row("gate", "Render gate", None, "qa/hf_gate.json missing: render through tools/hf_gate.py")
        return none, row("6", "Safe zone", None, "no gate check")
    g = load_json(path)
    last = g.get("last_check") or {}
    codes = last.get("warning_codes") or {}
    via = bool(g.get("rendered_via_gate"))
    gate = row("gate", "Render gate", via and last.get("ok") is True,
               f"rendered via gate: {via}; last check {last.get('errors')} errors, {last.get('warnings')} warnings")
    safe = {k: v for k, v in codes.items() if "safe" in k}
    return gate, row("6", "Safe zone", not safe, "gate layout check: " + (
        ", ".join(f"{k} x{v}" for k, v in safe.items()) if safe else "0 elements outside the safe zone"))


def check_hook(job: Path, gfx: Path) -> dict:
    words_path, comp_path = job / "edit" / "words_final.json", gfx / "compose.json"
    first_word = min((w["s"] for w in load_json(words_path)["words"]), default=None) if words_path.is_file() else None
    beats = load_json(comp_path).get("beats", []) if comp_path.is_file() else []
    first_beat = min((b["start"] for b in beats), default=None)
    seen = [t for t in (first_word, first_beat) if t is not None]
    if not seen:
        return row("8", "Hook", None, "no words or beats found")
    t = min(seen)
    return row("8", "Hook", t <= 1.0, f"first text on screen at {t:.2f} s (pass: <= 1.0 s)")


def empty_bands(video: Path, w: int = 270, h: int = 480) -> list[tuple[float, float, int]]:
    """Per strip frame: (time, longest empty band share, band start y at 1920)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={STRIP_FPS},scale={w}:{h}", "-f",
                          "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)
    out = []
    for i, f in enumerate(frames):
        empty = f.std(axis=1) < EMPTY_STD
        best = cur = start = best_start = 0
        for y, e in enumerate(empty):
            if e:
                if cur == 0:
                    start = y
                cur += 1
                if cur > best:
                    best, best_start = cur, start
            else:
                cur = 0
        out.append((round(i / STRIP_FPS, 2), best / h, int(best_start / h * 1920)))
    return out


def check_fill(video: Path) -> dict:
    bands = empty_bands(video)
    runs, cur = [], []
    for t, share, y in bands:
        if share > EMPTY_BAND:
            cur.append((t, share, y))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    long_runs = [r for r in runs if len(r) / STRIP_FPS >= EMPTY_SECONDS]
    worst = max((s for _, s, _ in bands), default=0.0)
    text = f"longest empty band {worst:.1%} of the height"
    if long_runs:
        where = "; ".join(f"{r[0][0]:.1f}-{r[-1][0]:.1f} s at y~{r[0][2]}" for r in long_runs[:5])
        text += f"; empty > {EMPTY_BAND:.0%} for >= {EMPTY_SECONDS} s: {where}"
    return row("13b", "Frame fill", not long_runs, text)


def check_words(job: Path, video: Path) -> dict:
    final_path = job / "edit" / "words_final.json"
    if not final_path.is_file():
        return row("4", "Words (re-transcribed)", None, "edit/words_final.json missing")
    if not os.environ.get("GROQ_API_KEY"):
        return row("4", "Words (re-transcribed)", None, "GROQ_API_KEY not set: not measured")
    with tempfile.TemporaryDirectory(prefix="qa-words-") as tmp:
        out = Path(tmp) / "final.json"
        proc = subprocess.run([sys.executable, "-I", str(Path(__file__).resolve().parent / "word_times.py"), "run",
                               str(video), str(out)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace")
        if proc.returncode != 0:
            return row("4", "Words (re-transcribed)", None, f"word_times failed: {proc.stderr.strip()[:200]}")
        heard = load_json(out)
    write_json(job / "qa" / "final_words.json", heard)
    norm = lambda w: re.sub(r"[^a-z0-9%$']", "", w.lower())  # noqa: E731
    want = [norm(w["w"]) for w in load_json(final_path)["words"]]
    got = [norm(w["w"]) for w in heard["words"]]
    diffs = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=want, b=got, autojunk=False).get_opcodes():
        if tag != "equal":
            diffs.append({"tag": tag, "expected": " ".join(want[i1:i2]), "heard": " ".join(got[j1:j2])})
    text = f"{len(got)} words heard vs {len(want)} on the timeline, {len(diffs)} difference(s)"
    if diffs:
        text += ": " + "; ".join(f"{d['expected'] or '-'} -> {d['heard'] or '-'}" for d in diffs[:6])
    # A difference is a finding for a human ear, not proof of a bad cut: listen words differ by design.
    return row("4", "Words (re-transcribed)", not diffs, text, differences=diffs)


def check_layouts(job: Path, video: Path) -> dict:
    """QA 17: each layout's share of the runtime vs the style's `layout_shares` (tools/layout_shares.py)."""
    ok, text, data = layout_shares.check(job, probe(video, count_frames=False)["duration"])
    return row("17", "Layout shares", ok, text, **data)


def run(job: Path, video: Path, words: bool = True) -> list[dict]:
    plan_path = job / "work" / "plan.json"
    plan = load_json(plan_path) if plan_path.is_file() else {}
    voice = job / plan["media"]["voice"] if plan.get("media", {}).get("voice") else None
    gfx = job / "gfx"
    voice_only = None
    # the first mix report names the voice-only file (music goes first, then SFX): pauses are measured on it
    for report, key in ((job / "qa" / "music.json", "voice"), (job / "qa" / "sfx.json", "input")):
        if report.is_file():
            voice_only = Path(load_json(report).get(key) or "")
            voice_only = voice_only if voice_only.is_absolute() else Path.cwd() / voice_only
            voice_only = voice_only if voice_only.is_file() else None
            break
    loud, pause = check_loudness(video, voice_only)
    gate, safe = check_gate(job)
    rows = [check_format(video), loud, check_sync(video, voice), check_cuts(job), check_hook(job, gfx), safe,
            check_sizes(gfx), pause, check_fill(video), check_motion(gfx), check_style(gfx), gate,
            check_layouts(job, video), check_music(job), check_sfx(job)]
    if words:
        rows.insert(3, check_words(job, video))
    return rows


def markdown(rows: list[dict], video: str) -> str:
    mark = {True: "✓", False: "✗", None: "not measured"}
    lines = [f"Measured by `tools/qa_check.py` on `{video}`.", "", "| # | Check | Result | Pass |", "|---|---|---|---|"]
    lines += [f"| {r['n']} | {r['check']} | {r['result'].replace('|', '/')} | {mark[r['ok']]} |" for r in rows]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="All measured QA checks in one command.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("job", type=Path)
    r.add_argument("--video", default="out/short_v1.mp4", help="relative to the job folder")
    r.add_argument("--no-words", action="store_true", help="skip QA 4 (Groq re-transcription)")
    a = p.parse_args(argv)
    video = a.job / a.video
    if not video.is_file():
        print(f"video not found: {video}", file=sys.stderr)
        return 2
    rows = run(a.job, video, words=not a.no_words)
    write_json(a.job / "qa" / "qa_check.json", {"video": a.video, "rows": rows})
    (a.job / "qa" / "qa_check.md").write_text(markdown(rows, a.video), encoding="utf-8")
    for x in rows:
        flag = {True: "PASS", False: "FAIL", None: "N/A "}[x["ok"]]
        print(f"{flag} {x['n']:>5} {x['check']}: {x['result']}")
    bad = [x for x in rows if x["ok"] is not True]
    print(f"{len(rows) - len(bad)}/{len(rows)} measured checks pass; rows in qa/qa_check.md (copy into VERIFY.md)")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
