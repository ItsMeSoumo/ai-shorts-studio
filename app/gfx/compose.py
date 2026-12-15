"""Compose the HyperFrames project for a short from its plan (frame `open`, ADR-0015).

The agent writes the project by hand (index.html + compositions) in the plan's `open.dir`; compose copies it into the
project folder (normally jobs/<id>/gfx/), ships the media, fonts and GSAP, checks it is self-contained and writes
compose.json. See app/gfx/open_project.py. The result then goes through tools/hf_gate.py.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.gfx.open_project import compose_open
from app.gfx.plan import Plan, PlanError


def compose(plan: Plan, job_dir: Path, out_dir: Path, *, studio_root: Path, gsap_js: Path | None) -> dict[str, Any]:
    if gsap_js is None or not Path(gsap_js).is_file():
        raise PlanError("GSAP_JS_FILE is not set or missing: point it to gsap.min.js (see .env.example)")
    return compose_open(plan, job_dir, out_dir, studio_root=studio_root, gsap_js=Path(gsap_js))
