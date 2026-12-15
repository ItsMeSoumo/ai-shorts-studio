"""Sound effects for a short: our own self-made SFX (assets/sfx/, made by make_sfx.py), placed on cues and mixed
under the voice in one tested step. Checked by QA 19.

The editor writes `work/sfx.json`, one cue per moment a graphic lands (the time it is first fully visible, on the
final timeline):
    [{"t": 2.60, "kind": "whoosh"}, {"t": 6.10, "kind": "pop"}, {"t": 6.35, "kind": "tick"}]
Kinds: pop (an icon, chip or word pops in), tick (a small label or list item), whoosh (a full-screen visual or
B-roll comes in). The tool picks the file (rotating the pops so one never repeats twice in a row), lines a whoosh's
peak up with its cue, sets each sound well under the voice, and keeps the result at -14 LUFS.

    python -I tools/sfx.py list
    python -I tools/sfx.py mix IN.wav work/sfx.json OUT.wav [--report qa/sfx.json]

IN.wav is the mastered voice, or the voice + music mix when the style has music (music first, then SFX).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_master  # noqa: E402

SFX_DIR = Path(__file__).resolve().parents[1] / "assets" / "sfx"
# kind -> files (rotated), how far under the voice's loudness the sound's peak sits, and where its peak is in the file
KINDS = {
    "pop": {"files": ("pop_a", "pop_b", "pop_c"), "under_db": 4.0,
            "peak_s": {"pop_a": 0.0, "pop_b": 0.0, "pop_c": 0.0}},
    "tick": {"files": ("tick_a",), "under_db": 8.0, "peak_s": {"tick_a": 0.0}},
    "whoosh": {"files": ("whoosh_a", "whoosh_b"), "under_db": 6.0, "peak_s": {"whoosh_a": 0.36, "whoosh_b": 0.32}},
}
FILE_PEAK_DB = -6.0        # make_sfx.py writes every file at -6 dBFS peak
MIN_GAP_S = 0.3            # two sounds closer than this blur into one
MAX_PER_SECOND = 0.4       # at most one sound per 2.5 s on average: subtle, never busy (brand guidelines)


class SfxError(Exception):
    """A cue list that cannot be mixed."""


def available(sfx_dir: Path = SFX_DIR) -> dict[str, list[str]]:
    """Kind -> the files that exist (the image builds them; a laptop runs make_sfx.py once)."""
    return {k: [f for f in v["files"] if (sfx_dir / f"{f}.wav").is_file()] for k, v in KINDS.items()}


def plan(cues: list[dict], length: float, sfx_dir: Path = SFX_DIR) -> list[dict]:
    """Check the cues and choose a file, start time and gain for each. Raises SfxError on a bad list."""
    if not isinstance(cues, list):
        raise SfxError("work/sfx.json must be a list of cues")
    have = available(sfx_dir)
    problems, out, last_of_kind = [], [], {}
    ordered = sorted(cues, key=lambda c: float(c.get("t", -1)) if isinstance(c, dict) else -1)
    for i, c in enumerate(ordered):
        kind, t = (c.get("kind"), c.get("t")) if isinstance(c, dict) else (None, None)
        if kind not in KINDS:
            problems.append(f"cue {i}: kind must be one of {sorted(KINDS)}, not {kind!r}")
            continue
        if not isinstance(t, (int, float)) or not 0 <= t <= length:
            problems.append(f"cue {i}: t={t!r} is outside the short (0-{length:.2f} s)")
            continue
        if not have[kind]:
            problems.append(f"no {kind} file in {sfx_dir} (run assets/sfx/make_sfx.py)")
            continue
        files = have[kind]
        prev = last_of_kind.get(kind)
        name = files[(files.index(prev) + 1) % len(files)] if prev in files else files[0]
        last_of_kind[kind] = name
        start = max(0.0, float(t) - KINDS[kind]["peak_s"][name])
        out.append({"t": round(float(t), 3), "kind": kind, "file": name, "start": round(start, 3),
                    "under_db": KINDS[kind]["under_db"]})
    for a, b in zip(out, out[1:], strict=False):
        if b["t"] - a["t"] < MIN_GAP_S:
            problems.append(f"cues at {a['t']} s and {b['t']} s are closer than {MIN_GAP_S} s")
    if length > 0 and len(out) > max(1, int(length * MAX_PER_SECOND)):
        problems.append(f"{len(out)} sounds in {length:.1f} s is too busy (at most {int(length * MAX_PER_SECOND)})")
    if problems:
        raise SfxError("; ".join(problems))
    return out


def mix(voice: Path, cues_file: Path, out: Path, sfx_dir: Path = SFX_DIR) -> dict:
    length = duration(voice)
    placed = plan(json.loads(cues_file.read_text(encoding="utf-8")), length, sfx_dir)
    if not placed:
        raise SfxError("no cues: leave SFX out instead of mixing an empty list")
    voice_lufs = audio_master.measure(voice)["lufs"]
    args, chains = ["-i", str(voice)], []
    for n, p in enumerate(placed, start=1):
        args += ["-i", str(sfx_dir / f"{p['file']}.wav")]
        gain = (voice_lufs - p["under_db"]) - FILE_PEAK_DB
        p["gain_db"] = round(gain, 2)
        delay = int(round(p["start"] * 1000))
        chains.append(f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={gain:.2f}dB,"
                      f"adelay={delay}|{delay}[s{n}]")
    mixed = "".join(f"[s{n}]" for n in range(1, len(placed) + 1))
    graph = ("[0:a]aformat=sample_rates=48000:channel_layouts=stereo[v];" + ";".join(chains) + ";"
             f"[v]{mixed}amix=inputs={len(placed) + 1}:normalize=0:duration=first,"
             f"loudnorm=I={audio_master.TARGET_LUFS}:TP=-3:LRA=11,alimiter=limit=0.66:level=disabled[o]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", graph, "-map", "[o]", "-ar", "48000",
                    "-c:a", "pcm_s24le", str(out)], check=True)
    after = audio_master.measure(out)
    return {"input": str(voice), "output": str(out), "cues": placed, "licence": "self-made (assets/sfx/LICENCES.md)",
            "after": after, "failed": [f for f in audio_master.checks(after) if "pauses" not in f]}


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return round(float(out), 3)


def qa_row(job: Path, wanted: bool | None) -> tuple[bool | None, str]:
    """QA 19: SFX only from our own files, on checked cues. `wanted` is the style's `sfx` setting (None = not set)."""
    report = job / "qa" / "sfx.json"
    if not report.is_file():
        if wanted:
            return False, "the style asks for SFX (sfx: on) but there is no qa/sfx.json: run tools/sfx.py mix"
        return True, "no SFX" + (" (the style has sfx: off)" if wanted is False else "")
    if wanted is False:
        return False, "the style has sfx: off but the short has SFX"
    r = json.loads(report.read_text(encoding="utf-8"))
    cues = r.get("cues") or []
    bad = [c for c in cues if c.get("kind") not in KINDS]
    if bad or r.get("failed"):
        return False, f"{len(cues)} SFX; problems: {r.get('failed') or bad}"
    kinds = {k: sum(1 for c in cues if c["kind"] == k) for k in KINDS}
    return True, f"{len(cues)} self-made SFX ({', '.join(f'{n} {k}' for k, n in kinds.items() if n)})"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Self-made SFX on cues, under the voice (QA 19).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    m = sub.add_parser("mix")
    m.add_argument("voice", type=Path)
    m.add_argument("cues", type=Path)
    m.add_argument("out", type=Path)
    m.add_argument("--report", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "list":
        for kind, files in available().items():
            print(f"{kind:7} {', '.join(files) or 'missing: run assets/sfx/make_sfx.py'}")
        return 0
    try:
        result = mix(a.voice, a.cues, a.out)
    except SfxError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    if a.report:
        a.report.parent.mkdir(parents=True, exist_ok=True)
        a.report.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(result['cues'])} SFX mixed; {result['after']['lufs']} LUFS")
    for f in result["failed"]:
        print(f"CHECK FAILED: {f}")
    return 3 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
