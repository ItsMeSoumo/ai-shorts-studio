"""Build a HyperFrames project from an edit plan, then run it through the gate.

    python -I tools/compose.py jobs/<job-id>/work/plan.json            # writes jobs/<job-id>/gfx/
    python -I tools/compose.py jobs/<job-id>/work/plan.json --out jobs/<job-id>/gfx

Next: python -I tools/hf_gate.py check jobs/<job-id>/gfx  (then snapshot, then render).
Exit codes: 0 composed, 2 the plan cannot be composed (the message says what to fix).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.config import Settings
from app.gfx.compose import compose
from app.gfx.plan import PlanError, load


def find_job(path: Path) -> Path:
    for parent in path.resolve().parents:
        if (parent / "brief.md").is_file():
            return parent
    return path.resolve().parent


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Compose a HyperFrames project from plan.json.")
    p.add_argument("plan", help="path to plan.json (paths inside it are relative to the job folder)")
    p.add_argument("--out", help="project folder (default: <job>/gfx)")
    args = p.parse_args(argv)
    settings = Settings()
    plan_path = Path(args.plan)
    job = find_job(plan_path)
    out = Path(args.out) if args.out else job / "gfx"
    try:
        manifest = compose(load(plan_path), job, out, studio_root=settings.root, gsap_js=settings.gsap_js_file)
    except PlanError as exc:
        print(f"PLAN ERROR: {exc}")
        return 2
    print(json.dumps({"out": out.as_posix(), "effects": manifest["effects"], "files": manifest["files"]}, indent=2))
    print(f"Next: python -I tools/hf_gate.py check {out.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
