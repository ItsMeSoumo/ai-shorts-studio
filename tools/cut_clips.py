"""Cut the bake-off input clips from the long video on exact word boundaries.

LEGACY (bake-off only): still writes to <project_root>/bakeoff/inputs/. Not used by the M1 job runner;
the production clip-extraction step replaces it in M2.

Usage: python cut_clips.py <project_root> <spec.json>

For each clip in the spec it finds the start and end phrases in the word-level
transcript, cuts the source with ffmpeg (frame-accurate re-encode), and writes:
  bakeoff/inputs/<id>/clip.mp4     the source cut, unchanged framing (1280x720)
  bakeoff/inputs/<id>/words.json   word timings shifted to clip time
  bakeoff/inputs/<id>/meta.json    source range, duration, low-confidence words
and a bakeoff/inputs/SHORTLIST.md summary for human approval (Gate A).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

PAD_BEFORE = 0.15   # seconds of air before the first word
PAD_AFTER = 0.30    # seconds of air after the last word
LOW_CONF = 0.5      # word probability below this is flagged for a human listen
SEARCH_WINDOW = 25  # seconds around the *_near hint to look for a phrase


def norm(token: str) -> str:
    return re.sub(r"[^a-z0-9']", "", token.lower().replace("’", "'"))


def load_words(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    words = []
    for seg in data["segments"]:
        for w in seg.get("words", []):
            t = norm(w["w"])
            if t:
                words.append({"t": t, "w": w["w"].strip(), "s": w["s"], "e": w["e"], "p": w.get("p", 1.0)})
    return words


def find_phrase(words, phrase, near, occurrence="first"):
    target = [norm(x) for x in phrase.split()]
    hits = []
    for i in range(len(words) - len(target) + 1):
        if abs(words[i]["s"] - near) > SEARCH_WINDOW:
            continue
        if [words[i + k]["t"] for k in range(len(target))] == target:
            hits.append(i)
    if not hits:
        raise SystemExit(f"Phrase not found near {near}s: {phrase!r}")
    i = hits[-1] if occurrence == "last" else hits[0]
    return i, i + len(target) - 1


def main():
    root = Path(sys.argv[1]).resolve()
    spec = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    words = load_words(root / spec["transcript"])
    src = root / spec["source"]
    out_root = root / "bakeoff" / "inputs"
    ex_lo, ex_hi = spec["excluded_range_s"]
    rows = []

    for c in spec["clips"]:
        i0, _ = find_phrase(words, c["start_phrase"], c["start_near"])
        _, i1 = find_phrase(words, c["end_phrase"], c["end_near"], c.get("end_occurrence", "first"))
        if i1 <= i0:
            raise SystemExit(f"{c['id']}: end before start")
        prev_end = words[i0 - 1]["e"] if i0 > 0 else 0.0
        next_start = words[i1 + 1]["s"] if i1 + 1 < len(words) else words[i1]["e"] + 1
        start = max(words[i0]["s"] - PAD_BEFORE, (prev_end + words[i0]["s"]) / 2)
        end = min(words[i1]["e"] + c.get("pad_after", PAD_AFTER), (words[i1]["e"] + next_start) / 2)
        if start < ex_hi and end > ex_lo:
            raise SystemExit(f"{c['id']} overlaps the excluded range")
        dur = end - start

        d = out_root / c["id"]
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            "ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart",
            str(d / "clip.mp4"),
        ], check=True)

        clip_words = [
            {"w": w["w"], "s": round(w["s"] - start, 3), "e": round(w["e"] - start, 3), "p": w["p"]}
            for w in words[i0:i1 + 1]
        ]
        low = [w for w in clip_words if w["p"] < LOW_CONF]
        text = " ".join(w["w"] for w in clip_words)
        (d / "words.json").write_text(json.dumps({"words": clip_words}, indent=1), encoding="utf-8")
        meta = {
            "id": c["id"], "slug": c["slug"], "type": c["type"],
            "source": spec["source"], "src_start": round(start, 3), "src_end": round(end, 3),
            "duration": round(dur, 3), "word_count": len(clip_words),
            "low_confidence_words": low,
            "transcript_model": "faster-whisper small (exp-01); re-transcribe before captions",
        }
        (d / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        rows.append((c, start, end, dur, text, low))
        print(f"{c['id']}: {start:.2f}-{end:.2f} ({dur:.1f}s), {len(low)} low-confidence words")

    lines = [
        "# Bake-off input clips: shortlist for Gate A",
        "",
        "Source: `long_form_video_1.mp4`. Clip 0:50-1:47 is excluded (used in exp-01..04).",
        "Transcript is from faster-whisper *small*: numbers and some words may be misheard. "
        "Both variants get the same re-transcribed words before captions.",
        "",
        "| # | Clip | Type | Source time | Length | Low-confidence words |",
        "|---|---|---|---|---|---|",
    ]
    for c, s, e, dur, _, low in rows:
        mm = lambda x: f"{int(x // 60)}:{x % 60:05.2f}"
        lines.append(f"| {c['id']} | {c['slug']} | {c['type']} | {mm(s)}-{mm(e)} | {dur:.1f}s | {len(low)} |")
    lines.append("")
    for c, s, e, dur, text, low in rows:
        lines += [f"## {c['id']} - {c['slug']} ({dur:.1f}s)", "", f"> {text}", ""]
        if low:
            lines.append("Listen-check: " + ", ".join(f"'{w['w']}' @ {w['s']:.2f}s" for w in low))
            lines.append("")
    (out_root / "SHORTLIST.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
