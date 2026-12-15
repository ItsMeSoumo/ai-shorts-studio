"""Package a finished short for review in one command (ADR-0014).

Replaces the deliver.py every job wrote.

  python -I tools/deliver.py run jobs/<job-id> [--video out/short_v1.mp4] [--cover-at 1.0]

Writes:
  qa/listen_NN_<word>_<t>s.wav + qa/listen_list.json   3 s of source audio around every word on the listen list of
                                                         edit/words_src.json (decision: "pending human")
  out/captions.srt     caption groups for upload (app/gfx/caption_groups.py), on the final timeline
  out/cover.png        one frame of the video (--cover-at seconds; default 1.0, after the hook has landed)
  out/post_copy_draft.md   only when the editor has not written one: a draft with the title, the spoken text and the
                       disclaimer line from assets/post_disclaimer.txt (06_compliance.md rule 3; optional
                       disclaimer text; the tool never invents it)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobtools import ROOT, find_clip, load_json, use_repo_paths, write_json  # noqa: E402

use_repo_paths()
from app.gfx import caption_groups  # noqa: E402
from app.gfx.plan import Word  # noqa: E402

SNIPPET = 3.0
GROUP_GAP = 0.6            # listen words closer than this go into one snippet
DISCLAIMER_FILE = ROOT / "assets" / "post_disclaimer.txt"
DISCLAIMER_TODO = ("TODO (06_compliance.md rule 3): the \"general information only, not financial advice\" line, "
                   "wording to be approved by Shorts Studio; put it in assets/post_disclaimer.txt")


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "no_word").lower()).strip("_")[:24] or "word"


def listen_groups(items: list[dict]) -> list[list[dict]]:
    """Listen words close together ("short term bet", "a place to live") share one snippet."""
    out: list[list[dict]] = []
    for item in sorted(items, key=lambda x: float(x.get("s", 0.0))):
        if out and float(item.get("s", 0.0)) - float(out[-1][-1].get("e", out[-1][-1].get("s", 0.0))) <= GROUP_GAP:
            out[-1].append(item)
        else:
            out.append([item])
    return out


def listen_snippets(job: Path) -> list[dict]:
    path = job / "edit" / "words_src.json"
    if not path.is_file():
        return []
    clip = find_clip(job)
    out = []
    for n, group in enumerate(listen_groups(load_json(path).get("listen", [])), 1):
        s = float(group[0].get("s", 0.0))
        e = max(float(x.get("e", x.get("s", 0.0))) for x in group)
        centre = (s + e) / 2
        words = " ".join(str(x.get("w") or "(no word)") for x in group)
        others = [str(x["alt"]) for x in group if x.get("alt") and x.get("alt") != x.get("w")]
        name = f"listen_{n:02d}_{slug(words)}_{centre:.1f}s.wav"
        length = max(SNIPPET, e - s + 1.5)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(centre - length / 2, 0):.3f}", "-t",
                        f"{length:.2f}", "-i", str(clip), "-vn", "-ac", "1", "-ar", "48000", str(job / "qa" / name)],
                       check=True)
        out.append({"snippet": f"qa/{name}", "source_time_s": round(centre, 2), "words": words,
                    "other": " / ".join(dict.fromkeys(others)) or None,
                    "why": "; ".join(dict.fromkeys(str(x.get("why")) for x in group)), "decision": "pending human"})
    write_json(job / "qa" / "listen_list.json", out)
    return out


def write_srt(job: Path) -> int:
    words = [Word(w=w["w"], s=w["s"], e=w["e"]) for w in load_json(job / "edit" / "words_final.json")["words"]]
    plan = load_json(job / "work" / "plan.json")
    groups = caption_groups.groups(words, float(plan["duration"]))
    lines = []
    for i, (g, op, close) in enumerate(groups, 1):
        lines += [str(i), f"{srt_time(op)} --> {srt_time(close)}", " ".join(w.w for w in g), ""]
    (job / "out" / "captions.srt").write_text("\n".join(lines), encoding="utf-8")
    return len(groups)


def title_of(job: Path) -> str:
    plan = load_json(job / "work" / "plan.json")
    return plan.get("title") or "TODO title"


def post_copy(job: Path) -> bool:
    path = job / "out" / "post_copy_draft.md"
    if path.is_file():
        return False
    spoken = " ".join(w["w"] for w in load_json(job / "edit" / "words_final.json")["words"])
    disclaimer = DISCLAIMER_FILE.read_text(encoding="utf-8").strip() if DISCLAIMER_FILE.is_file() else DISCLAIMER_TODO
    path.write_text(f"# Post copy draft (not posted; a human edits and posts)\n\n"
                    f"**Title:** {title_of(job)}\n\n**Description:**\n{spoken}\n\n{disclaimer}\n\n"
                    f"**Pending:** listen words in `qa/listen_list.json` must be confirmed before posting.\n",
                    encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Listen snippets, captions.srt, cover and post copy draft.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("job", type=Path)
    r.add_argument("--video", default="out/short_v1.mp4")
    r.add_argument("--cover-at", type=float, default=1.0)
    a = p.parse_args(argv)
    video = a.job / a.video
    missing = [x for x in (video, a.job / "edit" / "words_final.json", a.job / "work" / "plan.json")
               if not x.is_file()]
    if missing:
        print("missing: " + ", ".join(str(x) for x in missing), file=sys.stderr)
        return 2
    (a.job / "qa").mkdir(exist_ok=True)
    listen = listen_snippets(a.job)
    cues = write_srt(a.job)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a.cover_at:.3f}", "-i", str(video), "-frames:v", "1",
                    str(a.job / "out" / "cover.png")], check=True)
    wrote_copy = post_copy(a.job)
    print(f"listen: {len(listen)} snippet(s) in qa/ (qa/listen_list.json, all pending human)")
    for x in listen:
        print(f"  {x['source_time_s']:6.2f}s {x['words']!r} (other: {x['other']}): {x['why']}")
    print(f"captions: out/captions.srt ({cues} cues); cover: out/cover.png at {a.cover_at} s")
    print("post copy: " + ("out/post_copy_draft.md written (draft)" if wrote_copy else "kept the editor's draft"))
    if not DISCLAIMER_FILE.is_file():
        print("NOTE: no approved disclaimer yet (assets/post_disclaimer.txt): report it as pending in RESULT.json")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
