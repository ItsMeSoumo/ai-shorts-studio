"""Live preview (design only): edit plan.json or a block, see the result in the HyperFrames studio within seconds.

    python tools/live_preview.py jobs/block-previews/number-build            # studio on http://localhost:3002
    python tools/live_preview.py <job> --port 3010 --no-open

Composes <job>/work/plan.json into <job>/gfx once, starts the pinned studio (`hyperframes preview`, which reloads
the page when a project file changes), then polls plan.json and app/gfx/**/*.py every 0.5 s and recomposes in a
fresh subprocess (so edited block modules are always re-imported). Ctrl+C stops the watcher and the studio.
Never renders and never writes the gate records (gfx/.studio): check -> snapshot -> render stays the only way to
a final video. Needs PYTHONPATH = this checkout and GSAP_JS_FILE, like tools/compose.py.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from hf_gate import cli_cmd

REPO = Path(__file__).resolve().parent.parent
POLL = 0.5


def watched(job: Path) -> list[Path]:
    open_dir = job / "work" / "open"                     # the hand-written project (frame open, ADR-0015)
    pages = sorted(p for p in open_dir.rglob("*") if p.is_file()) if open_dir.is_dir() else []
    return [job / "work" / "plan.json", *pages, *sorted((REPO / "app" / "gfx").rglob("*.py"))]


def stamps(paths: list[Path]) -> dict[str, int]:
    out = {}
    for p in paths:
        try:
            out[str(p)] = p.stat().st_mtime_ns
        except OSError:                       # deleted or mid-save: counts as a change once it is back
            pass
    return out


def changed(old: dict[str, int], new: dict[str, int]) -> list[str]:
    return sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))


def recompose(job: Path) -> tuple[bool, str]:
    """Compose in a fresh interpreter; returns (ok, one-line message)."""
    t0 = time.perf_counter()
    env = {**os.environ, "PYTHONPATH": str(REPO)}
    proc = subprocess.run([sys.executable, str(REPO / "tools" / "compose.py"), str(job / "work" / "plan.json"),
                           "--out", str(job / "gfx")], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, cwd=REPO)
    ms = (time.perf_counter() - t0) * 1000
    if proc.returncode == 0:
        return True, f"recomposed in {ms:.0f} ms"
    lines = [ln for ln in (proc.stdout + proc.stderr).splitlines() if ln.strip()]
    return False, next((ln for ln in lines if ln.startswith("PLAN ERROR")), lines[-1] if lines else
                       f"compose exited {proc.returncode}")


def watch(job: Path, *, compose: Callable[[Path], tuple[bool, str]] = recompose,
          sleep: Callable[[float], None] = time.sleep, stop: Callable[[], bool] = lambda: False,
          log: Callable[[str], None] = print) -> None:
    """Recompose whenever a watched file changes. A bad plan or a crashing compose never ends the loop."""
    seen = stamps(watched(job))
    while not stop():
        sleep(POLL)
        now = stamps(watched(job))
        diff = changed(seen, now)
        if not diff:
            continue
        seen = now
        try:
            _, msg = compose(job)
        except Exception as exc:              # noqa: BLE001 - the loop must survive anything
            msg = f"compose failed: {exc}"
        log(f"[{', '.join(Path(d).name for d in diff[:3])}] {msg}")


def start_studio(gfx: Path, port: int, open_browser: bool) -> subprocess.Popen:
    args = ["preview", str(gfx), f"--port={port}", "--foreground"] + ([] if open_browser else ["--no-open"])
    proc = subprocess.Popen(cli_cmd(args), cwd=gfx, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace")

    def pump() -> None:
        for line in proc.stdout or []:
            print(f"[studio] {line.rstrip()}", flush=True)
    threading.Thread(target=pump, daemon=True).start()
    return proc


def stop_studio(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":                       # npx.cmd -> node: kill the whole tree, not just cmd.exe
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()
    proc.wait(timeout=10)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Live design preview of a plan (no render, no gate records).")
    p.add_argument("job", help="job folder holding work/plan.json")
    p.add_argument("--port", type=int, default=3002)
    p.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = p.parse_args(argv)
    job = Path(args.job).resolve()
    if not (job / "work" / "plan.json").is_file():
        print(f"need {job / 'work' / 'plan.json'}")
        return 2
    ok, msg = recompose(job)
    print(msg)
    if not ok and not (job / "gfx" / "index.html").is_file():
        return 2
    studio = start_studio(job / "gfx", args.port, not args.no_open)
    print(f"Studio: http://localhost:{args.port}  (edit plan.json or app/gfx/*.py; Ctrl+C stops)")
    try:
        watch(job, stop=lambda: studio.poll() is not None)
    except KeyboardInterrupt:
        pass
    finally:
        stop_studio(studio)
        print("stopped")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.exit(main())
