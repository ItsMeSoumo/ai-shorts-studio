"""Job intake in one command: probe, audio, loudness, green screen, contact sheet, word times (ADR-0014).

Replaces the 5-6 commands every job ran by hand (ffprobe, frame count, ebur128, silences, contact sheet, word_times).

  python -I tools/intake.py run jobs/<job-id> [--no-words]

Writes:
  work/src_mono.wav        the clip's audio, 48 kHz mono (input of cut_silence and the QA cut checks)
  qa/contact_sheet.png     1 fps, 6 per row (look at it once)
  edit/words_src.json      tools/word_times.py run ... --also input/words.json (two Groq engines + the clip's own
                           transcript; needs GROQ_API_KEY; skipped with --no-words)
  qa/intake.json           everything measured, read by the other job tools
Prints a short summary (the listen list included). Exit 0, or 2 when the clip is missing or unreadable.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobtools import find_clip, load_json, probe, use_repo_paths, write_json  # noqa: E402

use_repo_paths()
import audio_master  # noqa: E402

GREEN_SHARE = 0.25          # share of backdrop pixels for "green screen"
GREEN_K = 0.085             # tools/keyer.py's own backdrop measure k = (g - max(r, b)) / (g + 8), its `hi` default


def green_share(clip: Path, duration: float, samples: int = 5) -> float:
    """Share of backdrop pixels, measured the way the keyer sees them (the presenter's backdrop is a dim teal-green:
    k 0.09-0.24, g only ~15-30 above r, so a plain "g > r + 40" finds nothing; job 02abca), over a few frames."""
    import numpy as np
    shares = []
    for i in range(samples):
        t = duration * (i + 0.5) / samples
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(clip), "-frames:v", "1",
                              "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        if not raw:
            continue
        px = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int16)
        r, g, b = px[:, 0], px[:, 1], px[:, 2]
        k = (g - np.maximum(r, b)) / (g + 8.0)
        shares.append(float(np.mean(k >= GREEN_K)))
    return round(sum(shares) / len(shares), 3) if shares else 0.0


def contact_sheet(clip: Path, duration: float, out: Path) -> None:
    rows = max(1, -(-int(duration) // 6))
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vf",
                    f"fps=1,scale=320:-1,drawtext=text='%{{pts\\:hms}}':x=6:y=6:fontcolor=white:fontsize=18:"
                    f"box=1:boxcolor=black@0.5,tile=6x{rows}", "-frames:v", "1", str(out)], check=True)


def run_words(job: Path, audio: Path) -> tuple[int, str]:
    out = job / "edit" / "words_src.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-I", str(Path(__file__).resolve().parent / "word_times.py"), "run", str(audio), str(out)]
    if (job / "input" / "words.json").is_file():
        cmd += ["--also", str(job / "input" / "words.json")]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def intake(job: Path, words: bool = True) -> dict:
    clip = find_clip(job)
    info = probe(clip)
    if "video" not in info or "audio" not in info:
        raise SystemExit(f"{clip.name}: needs one video and one audio stream")
    audio = job / "work" / "src_mono.wav"
    audio.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vn", "-ac", "1", "-ar", "48000",
                    "-c:a", "pcm_s24le", str(audio)], check=True)
    level = audio_master.measure(audio)
    share = green_share(clip, info["duration"])
    contact_sheet(clip, info["duration"], job / "qa" / "contact_sheet.png")
    result = {"clip": f"input/{clip.name}", **info, "loudness": level, "green_share": share,
              "green_screen": share >= GREEN_SHARE, "audio_file": "work/src_mono.wav",
              "contact_sheet": "qa/contact_sheet.png", "words": None}
    if words:
        if not os.environ.get("GROQ_API_KEY"):
            result["words_error"] = "GROQ_API_KEY is not set: run tools/word_times.py later"
        else:
            code, text = run_words(job, audio)
            result["words_report"] = text.splitlines()[:40]
            if code == 0:
                data = load_json(job / "edit" / "words_src.json")
                result["words"] = "edit/words_src.json"
                result["listen"] = data.get("listen", [])
                result["words_count"] = len(data.get("words", []))
            else:
                result["words_error"] = f"word_times exit {code}"
    write_json(job / "qa" / "intake.json", result)
    return result


def summary_lines(r: dict) -> list[str]:
    v, a, lv = r["video"], r["audio"], r["loudness"]
    lines = [f"clip {r['clip']}: {v['width']}x{v['height']} {v['codec']}, {r['duration']} s, "
             f"fps {v.get('fps_real')} real / {v['fps_header']} header, {v['frames']} frames",
             f"audio {a['codec']} {a['sample_rate']} Hz: {lv['lufs']} LUFS, peak {lv['true_peak']} dBTP, "
             f"pauses {lv['pause_db']} dBFS",
             f"green screen: {'yes' if r['green_screen'] else 'no'} ({r['green_share']:.0%} green pixels)",
             f"contact sheet: {r['contact_sheet']} (look at it once)"]
    if r.get("words"):
        lines.append(f"words: {r['words']} ({r['words_count']} words, {len(r['listen'])} to listen to)")
        lines += [f"  {line}" for line in r.get("words_report", [])[1:]]
    elif r.get("words_error"):
        lines.append(f"words: NOT DONE: {r['words_error']}")
    return lines


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Job intake: probe, audio, loudness, contact sheet, word times.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("job", type=Path)
    r.add_argument("--no-words", action="store_true", help="skip the Groq transcription")
    a = p.parse_args(argv)
    if not (a.job / "input").is_dir():
        print(f"not a job folder (no input/): {a.job}", file=sys.stderr)
        return 2
    result = intake(a.job, words=not a.no_words)
    print("\n".join(summary_lines(result)))
    print("intake: qa/intake.json")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
