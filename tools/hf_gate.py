"""HyperFrames gate: check -> snapshot -> render, with the CLI version pinned (ADR-0002).

    python -I tools/hf_gate.py check    jobs/<job-id>/gfx
    python -I tools/hf_gate.py snapshot jobs/<job-id>/gfx [extra snapshot flags, e.g. --at 1,5,9]
    python -I tools/hf_gate.py render   jobs/<job-id>/gfx --output jobs/<job-id>/work/picture.mp4 [extra flags]
    python -I tools/hf_gate.py status   jobs/<job-id>/gfx
    python -I tools/hf_gate.py lint     jobs/<job-id>/gfx   (free: the pinned CLI's lint, not recorded, never locks)

Rules:
- `render` runs only when the last `check` passed with 0 errors, the project files have not changed since that
  check, and a `snapshot` was taken of that same version. Change a file and you must check and snapshot again.
- After HYPERFRAMES_MAX_FAILED_CHECKS failed checks (default 3: the first try plus two fixes) the gate locks:
  stop and write RESULT.json with status `needs_human`.
- Every step is recorded in <project>/.studio/gate.json and mirrored to <job>/qa/hf_gate.json for the reviewer.
  Do not edit those files; they are the evidence that the gate ran.
Exit codes: 0 ok, 1 check found errors, 2 refused (gate order), 3 gate locked, other = the CLI's own exit code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

DEFAULT_VERSION = "0.9.97"
DEFAULT_VENDOR_DIR = "/opt/vendor/node_modules"   # Dockerfile installs the CLI + Lambda adapter here
DEFAULT_MAX_FAILED = 3
DEFAULT_LAMBDA_STACK = "shorts-studio-render"
DEFAULT_AWS_REGION = "ap-southeast-2"
DEFAULT_TARGET_CHUNK_FRAMES = "60"
DEFAULT_MAX_PARALLEL_CHUNKS = "8"
DEFAULT_WIDTH, DEFAULT_HEIGHT, DEFAULT_FPS = 1080, 1920, 30
GATE_DIR = ".studio"
# Not part of the composition: gate records, CLI artifacts, outputs and caches.
SKIP_DIRS = {GATE_DIR, ".hyperframes", "node_modules", "renders", "snapshots", "__pycache__"}
SECTIONS = ("lint", "runtime", "layout", "motion", "contrast", "craft", "audio")
EXIT_OK, EXIT_ERRORS, EXIT_REFUSED, EXIT_LOCKED = 0, 1, 2, 3


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def version() -> str:
    return os.environ.get("HYPERFRAMES_VERSION") or DEFAULT_VERSION


def max_failed_checks() -> int:
    try:
        return max(1, int(os.environ.get("HYPERFRAMES_MAX_FAILED_CHECKS", DEFAULT_MAX_FAILED)))
    except ValueError:
        return DEFAULT_MAX_FAILED


def workers() -> str:
    return os.environ.get("HYPERFRAMES_WORKERS") or "1"


def render_target() -> str:
    """Where `render` executes: `local` (default) or `lambda`."""
    target = (os.environ.get("RENDER_TARGET") or "local").strip().lower()
    if target not in ("local", "lambda"):
        raise ValueError(f"unknown RENDER_TARGET {target!r}; expected 'local' or 'lambda'")
    return target


def composition_dims(project: Path) -> tuple[int, int, int]:
    """Read root data-width, data-height, data-fps from index.html, falling back to 1080x1920 @ 30 fps."""
    html = (project / "index.html").read_text(encoding="utf-8", errors="replace")

    def _attr(name: str, default: int) -> int:
        m = re.search(rf'\bdata-{name}\s*=\s*["\'](\d+)["\']', html)
        return int(m.group(1)) if m else default

    return _attr("width", DEFAULT_WIDTH), _attr("height", DEFAULT_HEIGHT), _attr("fps", DEFAULT_FPS)


def stage_lambda_stack(project: Path, stack_name: str) -> Path | None:
    """Ensure `<project>/.hyperframes/lambda-stack-<stack>.json` exists for `hyperframes lambda render`."""
    filename = f"lambda-stack-{stack_name}.json"
    dest = project / ".hyperframes" / filename
    if dest.is_file():
        return dest

    candidates: list[Path] = []
    env_file = (os.environ.get("HYPERFRAMES_LAMBDA_STACK_FILE") or "").strip()
    if env_file:
        candidates.append(Path(env_file))
    for parent in [project, *project.parents][:6]:
        candidates.append(parent / ".hyperframes" / filename)

    for src in candidates:
        if src.is_file():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
            return dest
    return None


def download_s3_uri(s3_uri: str, dest: Path, region: str) -> None:
    """Download an `s3://bucket/key` object to `dest` atomically."""
    parsed = urlparse(s3_uri)
    if parsed.scheme != "s3" or not parsed.netloc or not parsed.path.lstrip("/"):
        raise ValueError(f"invalid S3 URI: {s3_uri!r}")
    import boto3

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        boto3.client("s3", region_name=region).download_file(parsed.netloc, parsed.path.lstrip("/"), str(tmp))
        tmp.replace(dest)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _has_flag(extra: list[str], *names: str) -> bool:
    return any(arg == n or arg.startswith(f"{n}=") for arg in extra for n in names)


def _parse_json_tail(text: str) -> dict[str, Any] | None:
    stripped = (text or "").strip()
    if not stripped:
        return None
    try:
        val = json.loads(stripped)
        return val if isinstance(val, dict) else None
    except json.JSONDecodeError:
        start = stripped.rfind("{")
        while start != -1:
            try:
                val = json.loads(stripped[start:])
                return val if isinstance(val, dict) else None
            except json.JSONDecodeError:
                start = stripped.rfind("{", 0, start)
    return None


def vendored_cli() -> Path | None:
    """The CLI the server image installs next to `@hyperframes/aws-lambda` (Dockerfile, /opt/vendor), if it is the
    pinned version. `npx` runs the CLI from its own cache, where the Lambda adapter cannot be found, so
    `lambda render` fails there with "@hyperframes/aws-lambda is not installed"."""
    vendor = Path(os.environ.get("HYPERFRAMES_VENDOR_DIR") or DEFAULT_VENDOR_DIR)
    binary = vendor / ".bin" / "hyperframes"
    try:
        pkg = json.loads((vendor / "hyperframes" / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if pkg.get("version") != version() or not binary.exists():
        return None
    return binary


def cli_cmd(args: list[str]) -> list[str]:
    """The pinned HyperFrames CLI command: the vendored install when it matches the pin, else
    `npx --yes hyperframes@<version>`, which never picks up a newer release."""
    vendored = vendored_cli()
    if vendored is not None:
        return [str(vendored), *args]
    npx = shutil.which("npx") or "npx"
    return [npx, "--yes", f"hyperframes@{version()}", *args]


def run_cli(args: list[str], cwd: Path, capture: bool) -> tuple[int, str, str]:
    """Run the CLI. Replaced in tests."""
    proc = subprocess.run(cli_cmd(args), cwd=cwd, capture_output=capture, text=True, encoding="utf-8",
                          errors="replace")
    return proc.returncode, proc.stdout or "", proc.stderr or ""


def fingerprint(project: Path) -> str:
    """Hash of every composition file (paths and contents), so any edit after a check is detected."""
    h = hashlib.sha256()
    for path in sorted(p for p in project.rglob("*") if p.is_file()):
        rel = path.relative_to(project)
        if rel.parts and rel.parts[0] in SKIP_DIRS:
            continue
        h.update(rel.as_posix().encode("utf-8") + b"\0")
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        h.update(b"\0")
    return h.hexdigest()


def find_job(project: Path) -> Path | None:
    """The job folder: the nearest parent that holds brief.md."""
    for parent in [project, *project.parents][:5]:
        if (parent / "brief.md").is_file():
            return parent
    return None


def summarize_check(report: dict[str, Any]) -> dict[str, Any]:
    errors, warnings = [], []
    for section in SECTIONS:
        for f in (report.get(section) or {}).get("findings") or []:
            item = {"section": section, "code": f.get("code"), "message": (f.get("message") or "")[:240],
                    "fix": (f.get("fixHint") or "")[:240], "selector": f.get("selector"),
                    "file": f.get("sourceFile")}
            if f.get("severity") == "error":
                errors.append(item)
            elif f.get("severity") == "warning":
                warnings.append(item)
    return {"ok": bool(report.get("ok")) and not errors, "errors": len(errors), "warnings": len(warnings),
            "error_list": errors[:20], "warning_codes": dict(Counter(w["code"] for w in warnings))}


class Gate:
    def __init__(self, project: Path):
        self.project = project
        self.dir = project / GATE_DIR
        self.file = self.dir / "gate.json"
        self.job = find_job(project)
        self.state: dict[str, Any] = {"version": version(), "checks": [], "snapshots": [], "renders": []}
        if self.file.is_file():
            self.state = json.loads(self.file.read_text(encoding="utf-8"))

    # --- derived state
    @property
    def failed_checks(self) -> int:
        return sum(1 for c in self.state["checks"] if not c["ok"])

    @property
    def locked(self) -> bool:
        return self.failed_checks >= max_failed_checks()

    def last_check(self) -> dict[str, Any] | None:
        return self.state["checks"][-1] if self.state["checks"] else None

    def ready_for(self, step: str, fp: str) -> str | None:
        """Why `step` may not run now, or None when it may."""
        if self.locked:
            return (f"the gate is locked after {self.failed_checks} failed checks: stop and write RESULT.json "
                    "with status needs_human")
        last = self.last_check()
        if last is None:
            return "run `check` first"
        if not last["ok"]:
            return "the last check found errors: fix them and run `check` again"
        if last["fingerprint"] != fp:
            return "the project changed after the last passing check: run `check` again"
        if step == "render":
            snaps = [s for s in self.state["snapshots"] if s["fingerprint"] == fp and s["exit_code"] == 0]
            if not snaps:
                return "take a `snapshot` of this version and look at it before rendering"
        return None

    # --- records
    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(self.state, indent=2, ensure_ascii=False), encoding="utf-8")
        if self.job:
            qa = self.job / "qa"
            qa.mkdir(parents=True, exist_ok=True)
            (qa / "hf_gate.json").write_text(json.dumps(self.summary(), indent=2, ensure_ascii=False),
                                             encoding="utf-8")

    def summary(self) -> dict[str, Any]:
        renders = self.state["renders"]
        good = [r for r in renders if r["exit_code"] == 0]
        return {
            "version": self.state.get("version"), "project": self._rel(self.project),
            "max_failed_checks": max_failed_checks(), "failed_checks": self.failed_checks, "locked": self.locked,
            "checks": len(self.state["checks"]), "last_check": self.last_check(),
            "snapshots": len(self.state["snapshots"]),
            "last_snapshot": self.state["snapshots"][-1] if self.state["snapshots"] else None,
            "renders": renders, "rendered_via_gate": bool(good),
            "render_seconds": good[-1]["wall_seconds"] if good else None,
        }

    def _rel(self, p: Path) -> str:
        base = self.job.parent.parent if self.job else self.project
        try:
            return p.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            return p.as_posix()


def cmd_check(gate: Gate, extra: list[str]) -> int:
    if gate.locked:
        print(f"GATE LOCKED: {gate.failed_checks} failed checks. Stop and write RESULT.json with status needs_human.")
        return EXIT_LOCKED
    fp = fingerprint(gate.project)
    code, out, err = run_cli(["check", "--json", *extra], gate.project, capture=True)
    try:
        report = json.loads(out)
        summary = summarize_check(report)
    except json.JSONDecodeError:
        report = {"raw_stdout": out[-4000:], "raw_stderr": err[-4000:]}
        summary = {"ok": False, "errors": 1, "warnings": 0, "warning_codes": {},
                   "error_list": [{"section": "gate", "code": "check_output_unreadable",
                                   "message": f"hyperframes check exited {code} without JSON", "fix": err[-240:]}]}
    gate.dir.mkdir(parents=True, exist_ok=True)
    (gate.dir / "check-latest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    rec = {"at": now_iso(), "fingerprint": fp, "exit_code": code, **summary}
    gate.state["checks"].append(rec)
    gate.save()
    if summary["ok"]:
        print(f"CHECK PASSED: 0 errors, {summary['warnings']} warnings. Weigh each warning: "
              f"{summary['warning_codes'] or 'none'}. Next: snapshot.")
        return EXIT_OK
    print(f"CHECK FAILED: {summary['errors']} errors (failed checks {gate.failed_checks}/{max_failed_checks()}).")
    for e in summary["error_list"]:
        print(f"- [{e['section']}] {e['code']}: {e['message']}" + (f" | fix: {e['fix']}" if e.get("fix") else ""))
    if gate.locked:
        print("GATE LOCKED: stop and write RESULT.json with status needs_human, listing these errors.")
        return EXIT_LOCKED
    return EXIT_ERRORS


def cmd_snapshot(gate: Gate, extra: list[str]) -> int:
    fp = fingerprint(gate.project)
    why = gate.ready_for("snapshot", fp)
    if why:
        print(f"REFUSED: {why}.")
        return EXIT_LOCKED if gate.locked else EXIT_REFUSED
    out_dir = (gate.job / "qa" / "snapshots") if gate.job else (gate.dir / "snapshots")
    args = ["snapshot", "-o", str(out_dir.resolve()), *(extra or ["--review"])]
    code, _, _ = run_cli(args, gate.project, capture=False)
    gate.state["snapshots"].append({"at": now_iso(), "fingerprint": fp, "exit_code": code,
                                    "out_dir": gate._rel(out_dir), "args": extra or ["--review"]})
    gate.save()
    if code == 0:
        print(f"SNAPSHOT OK: look at the stills in {gate._rel(out_dir)} before rendering.")
    return code


def _render_lambda(gate: Gate, out: Path, extra: list[str]) -> tuple[int, dict[str, Any]]:
    stack = os.environ.get("HYPERFRAMES_LAMBDA_STACK") or DEFAULT_LAMBDA_STACK
    region = os.environ.get("AWS_REGION") or DEFAULT_AWS_REGION
    if stage_lambda_stack(gate.project, stack) is None:
        msg = f"missing .hyperframes/lambda-stack-{stack}.json (set HYPERFRAMES_LAMBDA_STACK_FILE or deploy stack)"
        print(f"RENDER FAILED: {msg}", file=sys.stderr)
        return EXIT_REFUSED, {"target": "lambda", "stack": stack, "region": region, "error": msg}

    w, h, fps = composition_dims(gate.project)
    target_chunks = os.environ.get("HYPERFRAMES_LAMBDA_TARGET_CHUNK_FRAMES") or DEFAULT_TARGET_CHUNK_FRAMES
    max_chunks = os.environ.get("HYPERFRAMES_LAMBDA_MAX_PARALLEL_CHUNKS") or DEFAULT_MAX_PARALLEL_CHUNKS
    args = ["lambda", "render", ".", "--stack-name", stack, "--region", region,
            "--include-outside-files", "--wait", "--json"]
    if not _has_flag(extra, "--width"):
        args.extend(["--width", str(w)])
    if not _has_flag(extra, "--height"):
        args.extend(["--height", str(h)])
    if not _has_flag(extra, "--fps", "-f"):
        args.extend(["--fps", str(fps)])
    if not _has_flag(extra, "--target-chunk-frames", "--chunk-size"):
        args.extend(["--target-chunk-frames", target_chunks])
    if not _has_flag(extra, "--max-parallel-chunks"):
        args.extend(["--max-parallel-chunks", max_chunks])
    args.extend(extra)

    code, stdout, stderr = run_cli(args, gate.project, capture=True)
    report = _parse_json_tail(stdout)
    meta: dict[str, Any] = {"target": "lambda", "stack": stack, "region": region}
    if report is None:
        err = (stderr or stdout or f"exit {code}")[-400:]
        print(f"RENDER FAILED: unreadable lambda JSON output: {err}", file=sys.stderr)
        return code or 1, {**meta, "error": err}

    status = report.get("status")
    s3_uri = (report.get("outputFile") or {}).get("s3Uri")
    cost = (report.get("costs") or {}).get("accruedSoFarUsd")
    if cost is not None:
        meta["cost_usd"] = cost
    if code != 0 or status != "SUCCEEDED" or not s3_uri:
        err = "; ".join(str(e.get("error") or e) for e in (report.get("errors") or [])) or f"status={status}"
        print(f"RENDER FAILED: lambda render {status} ({err})", file=sys.stderr)
        return code or 1, {**meta, "status": status, "error": err}

    meta["s3_uri"] = s3_uri
    try:
        download_s3_uri(s3_uri, out, region)
    except Exception as exc:
        print(f"RENDER FAILED: S3 download error: {exc}", file=sys.stderr)
        return 1, {**meta, "error": f"S3 download failed: {exc}"}
    return 0, meta


def cmd_render(gate: Gate, output: str, extra: list[str]) -> int:
    fp = fingerprint(gate.project)
    why = gate.ready_for("render", fp)
    if why:
        print(f"REFUSED: {why}.")
        return EXIT_LOCKED if gate.locked else EXIT_REFUSED
    try:
        target = render_target()
    except ValueError as exc:
        print(f"REFUSED: {exc}.", file=sys.stderr)
        return EXIT_REFUSED
    out = Path(output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    if target == "lambda":
        code, meta = _render_lambda(gate, out, extra)
    else:
        code, _, _ = run_cli(["render", "--workers", workers(), "--output", str(out), *extra], gate.project,
                             capture=False)
        meta = {"target": "local"}
    wall = round(time.time() - started, 1)
    gate.state["renders"].append({"at": now_iso(), "fingerprint": fp, "exit_code": code, "wall_seconds": wall,
                                  "output": gate._rel(out), "exists": out.is_file(), **meta})
    gate.save()
    print(f"RENDER {'OK' if code == 0 else 'FAILED'}: exit {code}, {wall} s, {gate._rel(out)}. "
          f"Log 'Render time: {wall / 60:.1f} min' in EDIT_LOG.md.")
    return code


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="HyperFrames gate: check -> snapshot -> render (pinned CLI).")
    p.add_argument("command", choices=["check", "snapshot", "render", "status", "lint"])
    p.add_argument("project", help="the HyperFrames project folder, e.g. jobs/<job-id>/gfx")
    p.add_argument("--output", help="render output file (render only)")
    args, extra = p.parse_known_args(argv)
    project = Path(args.project)
    if not (project / "index.html").is_file():
        print(f"not a HyperFrames project (no index.html): {project}", file=sys.stderr)
        return EXIT_REFUSED
    if args.command == "lint":   # free and unrecorded: the pinned CLI, so the editor never hunts for a binary
        code, _, _ = run_cli(["lint", ".", *extra], cwd=project, capture=False)
        return code
    gate = Gate(project)
    if args.command == "check":
        return cmd_check(gate, extra)
    if args.command == "snapshot":
        return cmd_snapshot(gate, extra)
    if args.command == "render":
        if not args.output:
            p.error("render needs --output")
        return cmd_render(gate, args.output, extra)
    print(json.dumps(gate.summary(), indent=2, ensure_ascii=False))
    return EXIT_OK


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.exit(main())
