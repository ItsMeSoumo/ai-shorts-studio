"""Run the editor agent on one clip.

    python -m app.worker.run_job --clip samples/clip_01/clip.mp4 --style explainer
    python -m app.worker.run_job --smoke        # one tiny request: checks Claude auth, no tools
    python -m app.worker.run_job --clip ... --style ... --dry-run   # create the job folder only
    python -m app.worker.run_job --study REF.mp4 [--notes ...]      # study a reference (ADR-0017)

Writes jobs/<job-id>/: brief.md, input/, events.jsonl (every message), agent_stderr.log and run_summary.json
(time, turns, usage, rate-limit utilisation). The agent writes out/, qa/, EDIT_LOG.md and RESULT.json.
"""
from __future__ import annotations

import argparse
import asyncio
import dataclasses
import json
import os
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, get_args

try:
    from claude_agent_sdk import (
        AssistantMessage,
        ClaudeAgentOptions,
        ClaudeSDKClient,
        HookMatcher,
        PermissionResultAllow,
        PermissionResultDeny,
        RateLimitEvent,
        ResultMessage,
    )
except ImportError:  # pragma: no cover - the API Lambda ships without the SDK (ADR-0033); only workers run the agent
    AssistantMessage = ClaudeAgentOptions = ClaudeSDKClient = HookMatcher = None  # type: ignore[assignment,misc]
    PermissionResultAllow = PermissionResultDeny = RateLimitEvent = ResultMessage = None  # type: ignore[assignment,misc]

from app import fixes
from app import speed as presenter_speed
from app.clips.audio import finish_trim
from app.config import Renderer, Settings, agent_env, conflicting_auth_vars
from app.worker import limits
from app.worker.guard import make_pre_tool_hook
from app.worker.timing import RunTimer

ALLOWED_TOOLS = ["Read", "Write", "Edit", "MultiEdit", "Glob", "Grep", "Bash", "PowerShell", "TodoWrite"]
DISALLOWED_TOOLS = ["WebFetch", "WebSearch"]
GUARDED = "Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell"
SIDE_FILES = ("words.json", "meta.json", "trim.json", "speed.json")   # trim: ADR-0020; speed: ADR-0031
# Images the agent reads (contact sheets, frames) arrive as base64 inside one JSON message; 1 MB default is too small.
MAX_BUFFER_BYTES = 50 * 1024 * 1024
STYLES_DIR = Path("training") / "styles"
SLOW_STEP_SECONDS = 20
NUDGES = 1
NUDGE = ("You ended your turn, but RESULT.json is not written, and this run ends when you stop: anything still "
         "running in the background is killed and nobody will notify you. If a command is still running, wait "
         "for it now (check its output file), then finish the remaining runbook steps and write RESULT.json.")


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def available_styles(root: Path) -> list[str]:
    from app.styles import style_files  # one rule for what a style is (app/styles.py)
    return sorted(p.stem for p in style_files(root))


def new_job_id(style: str) -> str:
    return f"{datetime.now():%Y%m%d-%H%M%S}-{style}"


RENDERERS: tuple[str, ...] = get_args(Renderer)


PREVIOUS_FILES = ("EDIT_LOG.md", "RESULT.json", "qa/VERIFY.md")


@dataclasses.dataclass(frozen=True)
class StyleSnapshot:
    """The style version a job uses (ADR-0018): copied into input/style.md so the job never changes under it."""
    text: str
    version: int = 0          # 0 = the git file
    brand: str = ""           # the workspace's brand file body (ADR-0030); "" = none


FIXED_RULES = STYLES_DIR / "_FIXED.md"


def with_fixed_rules(root: Path, text: str, brand: str = "") -> str:
    """The style text, then the workspace's brand (ADR-0030), then the fixed rules (ADR-0023), so an edited style can
    never drop the brand or compliance."""
    parts = [text.rstrip()]
    if brand.strip():
        parts.append(brand.strip())
    fixed = root / FIXED_RULES
    if fixed.is_file():
        parts.append(fixed.read_text(encoding="utf-8").strip())
    return "\n\n".join(parts) + "\n"


@dataclasses.dataclass(frozen=True)
class Revision:
    """A revise request (ADR-0018 §5): the earlier job folder and what marketing wants changed."""
    previous: Path
    note: str


def create_job(root: Path, job_id: str, clip: Path, style: str, mode: str, notes: str = "",
               renderer: str = "auto", target: str = "30-60 s", reference_library: Path | None = None,
               snapshot: StyleSnapshot | None = None, revision: Revision | None = None) -> Path:
    if renderer not in RENDERERS:
        raise ValueError(f"unknown renderer {renderer!r}")
    job = root / "jobs" / job_id
    if job.exists():
        raise FileExistsError(f"job already exists: {job}")
    for sub in ("input", "work", "qa", "out"):
        (job / sub).mkdir(parents=True)
    shutil.copy2(clip, job / "input" / clip.name)
    sides = []
    for name in SIDE_FILES:
        src = clip.parent / name
        if src.is_file():
            shutil.copy2(src, job / "input" / name)
            if name != "trim.json":  # used up before the editor starts
                sides.append(f"input/{name}")
    side_line = f" (with {', '.join(sides)})" if sides else ""
    ref_line = (f"- reference library: {reference_library} (media for the style's `reference:` folder; read-only)\n"
                if reference_library else "")
    style_line = f"- style: {style}\n"
    if snapshot is not None:
        (job / "input" / "style.md").write_text(with_fixed_rules(root, snapshot.text, snapshot.brand),
                                                     encoding="utf-8")
        label = f"version {snapshot.version}" if snapshot.version else "the git file"
        style_line = (f"- style: {style}\n"
                      f"- style file: input/style.md ({label}; read this file, not training/styles/)\n")
    sections = [f"## Notes\n{notes.strip() or '-'}\n"]
    if revision is not None:
        kept = []
        for name in PREVIOUS_FILES:
            src = revision.previous / name
            if src.is_file():
                dest = job / "input" / "previous" / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                kept.append(f"input/previous/{name}")
        files = ", ".join(kept) if kept else "none were kept"
        sections.append(
            f"## Revision of {revision.previous.name} (marketing)\n"
            f"This is a new attempt at the same clip. What to change:\n{revision.note.strip()}\n\n"
            f"The earlier attempt's notes: {files}. Read them to see what was done; keep what worked, change what "
            "the note asks. Design the scenes again in this folder; do not copy files from the earlier job.\n")
    (job / "brief.md").write_text(
        f"# Brief: {job_id}\n\n"
        f"- clip: input/{clip.name}{side_line}\n"
        f"{style_line}"
        f"- mode: {mode}\n"
        f"- renderer: {renderer}\n"
        f"- output: 1080x1920 short, {target}\n"
        f"{ref_line}"
        f"- created: {now_iso()}\n\n"
        + "\n".join(sections) + "\n"
        "## Pending human decisions\n"
        "- No listen word has a human decision yet. Show each in its most likely reading (never drop it)\n"
        "  and report it as pending; the reviewer confirms or corrects it in the app.\n",
        encoding="utf-8")
    return job


STUDY_PROMPT = ("Start study `{rel}/`. Read `{rel}/brief.md`, then follow `training/STUDY.md` step by step "
                "(not the editing runbook). Write only inside `{rel}/`. Finish by writing `{rel}/RESULT.json`.")
EDIT_PROMPT = ("Start job `{rel}/`. Read `{rel}/brief.md`, then follow CLAUDE.md and the short-editor skill. "
               "Write only inside `{rel}/` (plus the B-roll library; lessons go to `{rel}/lessons.md`). "
               "Finish by writing `{rel}/RESULT.json`.")


FIX_PROMPT = ("Start fix `{rel}/`. Read `{rel}/brief.md`, then follow `training/FIX.md` step by step (not the full "
              "editing runbook). Change only what the notes ask, at their moments. Write only inside `{rel}/`. "
              "Finish by writing `{rel}/RESULT.json`.")
# The earlier job's project travels into the fix; tool caches and the gate's counters do not (a fix gets its own).
FIX_COPY_DIRS = ("work", "gfx", "edit", "src")
FIX_SKIP = (".hyperframes", ".studio", "node_modules")
FIX_PREVIOUS_FILES = ("EDIT_LOG.md", "RESULT.json", "qa/VERIFY.md", "qa/REVIEW.md")


def create_fix(root: Path, job_id: str, previous: Path, notes: list[dict[str, Any]], style: str, mode: str,
               renderer: str = "auto") -> Path:
    """A targeted fix (ADR-0022): a copy of the earlier job's project, the earlier video, and marketing's notes
    pinned to moments of it. The editor changes only those moments; `app.fixes.run_guard` checks the rest."""
    job = root / "jobs" / job_id
    if job.exists():
        raise FileExistsError(f"job already exists: {job}")
    old_video = previous / "out" / "short_v1.mp4"
    if not old_video.is_file():
        raise FileNotFoundError(f"the earlier video is missing: {old_video}")
    shutil.copytree(previous / "input", job / "input", ignore=shutil.ignore_patterns("previous", "trim.json"))
    for name in FIX_COPY_DIRS:
        if (previous / name).is_dir():
            shutil.copytree(previous / name, job / name, ignore=shutil.ignore_patterns(*FIX_SKIP))
    for sub in ("qa", "out"):
        (job / sub).mkdir(parents=True, exist_ok=True)
    prev_dir = job / "input" / "previous"
    prev_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(old_video, prev_dir / "short_v1.mp4")
    kept = []
    for name in FIX_PREVIOUS_FILES:
        if (previous / name).is_file():
            dest = prev_dir / Path(name).name
            shutil.copy2(previous / name, dest)
            kept.append(f"input/previous/{dest.name}")
    (job / "input" / "fix_notes.json").write_text(json.dumps(notes, indent=1, ensure_ascii=False), encoding="utf-8")
    clip = next((p.name for p in sorted((job / "input").glob("*.mp4"))), "clip.mp4")
    style_line = f"- style: {style}\n"
    if (job / "input" / "style.md").is_file():
        style_line += "- style file: input/style.md (read this file, not training/styles/)\n"
    rows = "\n".join(f"| {n['at']:.1f} s | {n['text'].replace('|', '/')} |" for n in notes)
    (job / "brief.md").write_text(
        f"# Brief: {job_id}\n\n"
        f"- kind: fix\n"
        f"- fix of: {previous.name}\n"
        f"- clip: input/{clip}\n"
        f"{style_line}"
        f"- mode: {mode}\n"
        f"- renderer: {renderer}\n"
        f"- earlier video: input/previous/short_v1.mp4 (what marketing watched)\n"
        f"- earlier notes: {', '.join(kept) or 'none'}\n\n"
        f"## Notes from marketing, pinned to the earlier video\n"
        f"| at | note |\n|---|---|\n{rows}\n\n"
        f"Change only what these notes ask, at these moments. Everything else must render exactly as before: "
        f"the app compares the new video with the earlier one outside {fixes.NOTE_PAD:g} s around each note.\n",
        encoding="utf-8")
    return job


def create_study(root: Path, study_id: str, reference: Path, notes: str = "") -> Path:
    """A study job (ADR-0017): the analyst agent measures a reference and drafts a style from it."""
    job = root / "jobs" / study_id
    if job.exists():
        raise FileExistsError(f"job already exists: {job}")
    for sub in ("input", "study", "out"):
        (job / sub).mkdir(parents=True)
    shutil.copy2(reference, job / "input" / reference.name)
    (job / "brief.md").write_text(
        f"# Brief: {study_id}\n\n"
        f"- kind: study\n"
        f"- reference: input/{reference.name}\n"
        f"- target: 1080x1920 explainer short\n"
        f"- created: {now_iso()}\n\n"
        f"## What the person likes or wants from this reference\n{notes.strip() or '-'}\n",
        encoding="utf-8")
    return job


COMBINE_FILE = "input/references.json"


def create_combo_study(root: Path, study_id: str, items: list[dict], notes: str = "") -> Path:
    """A combination study (ADR-0018 §7): several references, each with what to take from it, into one draft style.
    `items`: [{"id", "title", "video": Path, "notes"}]. Each video is copied to input/refs/<id>.mp4."""
    job = root / "jobs" / study_id
    if job.exists():
        raise FileExistsError(f"job already exists: {job}")
    for sub in ("input/refs", "study", "out"):
        (job / sub).mkdir(parents=True)
    lines, meta = [], []
    for it in items:
        dest = job / "input" / "refs" / f"{it['id']}.mp4"
        shutil.copy2(it["video"], dest)
        take = it.get("notes", "").strip() or "(no note: take its main style, the look that defines it)"
        lines.append(f"### `{it['id']}`: {it.get('title') or it['id']}\n- video: input/refs/{dest.name}\n"
                     f"- take from it:\n{take}\n")
        meta.append({"id": it["id"], "title": it.get("title") or it["id"], "video": f"input/refs/{dest.name}",
                     "notes": it.get("notes", "")})
    (job / COMBINE_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (job / "brief.md").write_text(
        f"# Brief: {study_id}\n\n"
        f"- kind: study\n"
        f"- mode: combine ({len(items)} references; follow training/STUDY.md → Combination study)\n"
        f"- target: 1080x1920 explainer short\n"
        f"- created: {now_iso()}\n\n"
        f"## What the person wants from the combined style\n{notes.strip() or '-'}\n\n"
        f"## References and what to take from each\n" + "\n".join(lines),
        encoding="utf-8")
    return job


def job_kind(job: Path) -> str:
    """`study` or `edit` (the default), from the brief's `- kind:` line."""
    brief = job / "brief.md"
    if brief.is_file():
        for line in brief.read_text(encoding="utf-8").splitlines():
            if line.startswith("- kind:"):
                return line.split(":", 1)[1].strip() or "edit"
    return "edit"


REBUILD_PROMPT = ("Start rebuild `{rel}/`. Read `{rel}/brief.md`, then follow `training/REBUILD.md` step by step "
                  "(not the editing runbook). Write only inside `{rel}/`. Finish by writing `{rel}/RESULT.json`.")


def agent_prompt(rel: str, kind: str) -> str:
    return {"study": STUDY_PROMPT, "fix": FIX_PROMPT, "rebuild": REBUILD_PROMPT}.get(kind, EDIT_PROMPT).format(rel=rel)


def run_caps(settings: Settings, kind: str) -> tuple[int, float | None]:
    """(max turns, cost cap) for a job kind: a summary rebuild only reads text, so it gets tighter caps."""
    if kind == "rebuild":
        return settings.rebuild_max_turns, settings.rebuild_budget_usd
    return settings.max_turns, settings.max_job_budget_usd


def brief_renderer(job: Path) -> str | None:
    """The renderer named in the job's brief.md, if any."""
    brief = job / "brief.md"
    if not brief.is_file():
        return None
    for line in brief.read_text(encoding="utf-8").splitlines():
        if line.startswith("- renderer:"):
            return line.split(":", 1)[1].strip() or None
    return None


def gate_report(job: Path) -> dict[str, Any] | None:
    """Reviewer view of the HyperFrames gate record (written by tools/hf_gate.py); None when the gate never ran."""
    path = job / "qa" / "hf_gate.json"
    if not path.is_file():
        return None
    try:
        g = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"unreadable": True, "rendered_via_gate": False}
    last = g.get("last_check") or {}
    return {
        "version": g.get("version"), "checks": g.get("checks"), "failed_checks": g.get("failed_checks"),
        "locked": bool(g.get("locked")), "last_check_ok": last.get("ok"), "errors": last.get("errors"),
        "warnings": last.get("warnings"), "warning_codes": last.get("warning_codes") or {},
        "snapshots": g.get("snapshots"), "snapshot_dir": (g.get("last_snapshot") or {}).get("out_dir"),
        "rendered_via_gate": bool(g.get("rendered_via_gate")), "render_seconds": g.get("render_seconds"),
    }


def to_jsonable(obj: Any, limit: int = 4000) -> Any:
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {"_type": type(obj).__name__, **{f.name: to_jsonable(getattr(obj, f.name), limit)
                                                for f in dataclasses.fields(obj)}}
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v, limit) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v, limit) for v in obj]
    if isinstance(obj, str):
        return obj if len(obj) <= limit else obj[:limit] + f"...[+{len(obj) - limit} chars]"
    if isinstance(obj, (int, float, bool)) or obj is None:
        return obj
    return str(obj)


class EventLog:
    def __init__(self, path: Path):
        self.path = path
        self._fh = path.open("a", encoding="utf-8")

    def write(self, event: dict[str, Any]) -> None:
        self._fh.write(json.dumps({"ts": now_iso(), **to_jsonable(event)}, ensure_ascii=False) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()


def console_line(msg: Any) -> str | None:
    if not isinstance(msg, AssistantMessage):
        return None
    parts = []
    for block in msg.content or []:
        name = type(block).__name__
        if name == "TextBlock" and getattr(block, "text", "").strip():
            parts.append("say: " + block.text.strip().replace("\n", " ")[:160])
        elif name == "ToolUseBlock":
            inp = getattr(block, "input", {}) or {}
            detail = inp.get("command") or inp.get("file_path") or inp.get("pattern") or ""
            parts.append(f"tool: {block.name} {str(detail).replace(chr(10), ' ')[:120]}")
    return " | ".join(parts) or None


def rate_limit_record(ev: RateLimitEvent) -> dict[str, Any]:
    info = ev.rate_limit_info
    return {"status": info.status, "type": info.rate_limit_type, "utilization": info.utilization,
            "resets_at": info.resets_at}


async def run(args: argparse.Namespace) -> int:
    settings = Settings()
    root = settings.root

    if args.smoke:
        job = root / "jobs" / f"smoke-{datetime.now():%Y%m%d-%H%M%S}"
        job.mkdir(parents=True)
    elif args.study:
        ref = Path(args.study).resolve()
        if not ref.is_file():
            print(f"reference not found: {ref}", file=sys.stderr)
            return 2
        job = create_study(root, args.job_id or f"study-{datetime.now():%Y%m%d-%H%M%S}", ref, args.notes or "")
    else:
        clip = Path(args.clip).resolve()
        if not clip.is_file():
            print(f"clip not found: {clip}", file=sys.stderr)
            return 2
        styles = available_styles(root)
        if args.style not in styles and args.style not in ("auto", "open"):
            print(f"unknown style {args.style!r}; available: {', '.join(styles)}", file=sys.stderr)
            return 2
        job = create_job(root, args.job_id or new_job_id(args.style), clip, args.style, args.mode, args.notes or "",
                         args.renderer or settings.default_renderer)
    rel = job.relative_to(root).as_posix()
    print(f"job folder: {rel}")
    if args.dry_run:
        print("dry run: job folder created, agent not started")
        return 0

    summary = await run_agent(settings, job, smoke=args.smoke, max_turns=args.max_turns)
    print(json.dumps({k: summary[k] for k in ("job", "wall_seconds", "result_subtype", "num_turns",
                                               "api_equivalent_cost_usd", "rate_limits_last",
                                               "agent_result_json", "error")}, indent=2))
    return 0 if summary["ok"] else 1


async def run_agent(settings: Settings, job: Path, *, smoke: bool = False, max_turns: int | None = None,
                    echo=print) -> dict[str, Any]:
    """Run the editor agent on an existing job folder. Returns run_summary (also written to the folder).

    Used by the CLI and by the queue worker. `echo` receives one human-readable progress line at a time.
    """
    root = settings.root
    rel = job.relative_to(root).as_posix()
    env = agent_env(settings)  # contains secrets: never print
    dropped = conflicting_auth_vars(settings, dict(os.environ))
    for name in dropped:
        os.environ.pop(name, None)

    log = EventLog(job / "events.jsonl")
    log.write({"type": "run_start", "auth_mode": settings.auth_mode, "model": settings.claude_model,
               "dropped_parent_auth_vars": dropped, "smoke": bool(smoke)})
    stderr_fh = (job / "agent_stderr.log").open("a", encoding="utf-8")

    # Tools in ALLOWED_TOOLS are auto-approved by the SDK before this callback (hence its CanUseToolShadowedWarning);
    # the callback still refuses every other tool (Skill packs, NotebookEdit, agents...). Path and command rules
    # live in the PreToolUse hook (guard.py), which runs for every guarded call.
    async def can_use_tool(tool_name, tool_input, context):
        if tool_name in ALLOWED_TOOLS:
            return PermissionResultAllow()
        log.write({"type": "tool_refused", "tool": tool_name})
        return PermissionResultDeny(message=f"{tool_name} is not available in Shorts Studio jobs.")

    if smoke:
        options = ClaudeAgentOptions(cwd=str(root), setting_sources=[], tools=[], max_turns=1,
                                     model=settings.claude_model, env=env, max_buffer_size=MAX_BUFFER_BYTES,
                                     stderr=lambda line: stderr_fh.write(line + "\n"))
        prompt = "Reply with exactly: OK"
    else:
        cap_turns, cap_usd = run_caps(settings, job_kind(job))
        options = ClaudeAgentOptions(
            cwd=str(root),
            setting_sources=["project"],
            allowed_tools=ALLOWED_TOOLS,
            disallowed_tools=DISALLOWED_TOOLS,
            permission_mode="acceptEdits",
            can_use_tool=can_use_tool,
            hooks={"PreToolUse": [HookMatcher(matcher=GUARDED, hooks=[make_pre_tool_hook(root, job, log.write)])]},
            model=settings.claude_model,
            max_turns=max_turns or cap_turns,
            max_budget_usd=cap_usd,
            max_buffer_size=MAX_BUFFER_BYTES,
            env=env,
            stderr=lambda line: stderr_fh.write(line + "\n"),
        )
        prompt = agent_prompt(rel, job_kind(job))

    started = time.time()
    timer = RunTimer()
    result: ResultMessage | None = None
    seen_limits: list[dict[str, Any]] = []
    error: str | None = None
    try:
        if not smoke:
            # A clip from a long video arrives copy-cut with padding; make the exact cut first (ADR-0020).
            t0 = time.time()
            trim = await asyncio.to_thread(finish_trim, job / "input")
            if trim:
                secs = round(time.time() - t0, 1)
                log.write({"type": "clip_trim", **trim, "seconds": secs})
                echo(f"clip trimmed to the exact cut ({trim['duration']:.1f} s) in {secs:.0f} s")
            # The presenter speed marketing chose (ADR-0031), once, before the editor reads the clip.
            t0 = time.time()
            sped = await asyncio.to_thread(presenter_speed.apply, job / "input")
            if sped:
                secs = round(time.time() - t0, 1)
                log.write({"type": "presenter_speed", **sped, "seconds": secs})
                echo(f"presenter speed {sped['speed']:g}x applied in {secs:.0f} s")
        async with ClaudeSDKClient(options=options) as client:
            turn_prompt = prompt
            for turn in range(1 + NUDGES):
                await client.query(turn_prompt)
                async for msg in client.receive_response():
                    log.write({"type": type(msg).__name__, "message": msg})
                    done_before = len(timer.steps)
                    timer.on_message(msg)
                    for step in timer.steps[done_before:]:
                        if step["seconds"] >= SLOW_STEP_SECONDS:     # the worker log then shows where time went
                            echo(f"[{time.time() - started:6.0f}s] done: {step['tool']} took {step['seconds']:.0f}s "
                                 f"{step['detail'][:60]}")
                    if isinstance(msg, RateLimitEvent):
                        rec = rate_limit_record(msg)
                        if not seen_limits or rec != seen_limits[-1]:
                            echo(f"[limit] {rec['type']} {rec['status']} utilization={rec['utilization']}")
                        seen_limits.append(rec)
                        try:
                            limits.record(settings, rec)
                        except OSError as exc:   # the reading is a hint for the next job; never stop this one
                            echo(f"[limit] could not save the reading: {exc}")
                    elif isinstance(msg, ResultMessage):
                        result = msg
                    else:
                        line = console_line(msg)
                        if line:
                            echo(f"[{time.time() - started:6.0f}s] {line}")
                # The run ends when the agent ends its turn; anything still running in the background then
                # dies (job 02abca: the render was killed while the agent "waited for a notification").
                stopped = result is not None and (result.is_error or result.subtype != "success")   # cap, error
                if smoke or stopped or (job / "RESULT.json").is_file() or turn == NUDGES:
                    break
                log.write({"type": "nudge", "turn": turn + 1})
                echo(f"[{time.time() - started:6.0f}s] nudge: ended without RESULT.json, asking to finish")
                turn_prompt = NUDGE
    except Exception as exc:  # report, do not hide
        error = f"{type(exc).__name__}: {exc}"
        log.write({"type": "run_error", "error": error})
        echo(f"run failed: {error}")
    finally:
        stderr_fh.close()

    result_json = job / "RESULT.json"
    summary = {
        "job": rel,
        "auth_mode": settings.auth_mode,
        "model": settings.claude_model,
        "started_utc": datetime.fromtimestamp(started, UTC).isoformat(timespec="seconds"),
        "wall_seconds": round(time.time() - started, 1),
        "error": error,
        "result_subtype": getattr(result, "subtype", None),
        "is_error": getattr(result, "is_error", None),
        "num_turns": getattr(result, "num_turns", None),
        "usage": to_jsonable(getattr(result, "usage", None)),
        "api_equivalent_cost_usd": getattr(result, "total_cost_usd", None),
        "rate_limits_first": seen_limits[0] if seen_limits else None,
        "rate_limits_last": seen_limits[-1] if seen_limits else None,
        "timing": timer.summary(),
        "agent_result_json": result_json.is_file(),
        "final_text": (getattr(result, "result", None) or "")[:2000],
        "renderer": brief_renderer(job),
        "hyperframes_gate": gate_report(job),
    }
    if not smoke and job_kind(job) == "fix":       # ADR-0022: prove the rest of the video did not change
        summary["fix_guard"] = fixes.run_guard(job, fixes.notes_from_brief(job))
    summary["ok"] = error is None and result is not None and not result.is_error and (smoke or result_json.is_file())
    (job / "run_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (job / "timing.json").write_text(json.dumps({"summary": summary["timing"], "steps": timer.steps}, indent=1,
                                                ensure_ascii=False), encoding="utf-8")
    log.write({"type": "run_end", "summary": summary})
    log.close()
    return summary


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run the Shorts Studio editor agent on one clip.")
    p.add_argument("--clip", help="path to the source clip (sibling words.json/meta.json are copied too)")
    p.add_argument("--style", default="auto", help="style id from training/styles/, or auto/open")
    p.add_argument("--mode", default="test", choices=["test", "production"])
    p.add_argument("--renderer", default=None, choices=RENDERERS,
                   help="how the editor draws and renders graphics (default: DEFAULT_RENDERER, see CLAUDE.md)")
    p.add_argument("--notes", default="", help="extra instructions for brief.md")
    p.add_argument("--job-id")
    p.add_argument("--max-turns", type=int)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--smoke", action="store_true", help="one tiny request to check Claude auth; no tools")
    p.add_argument("--study", metavar="REF", help="study a reference video instead of editing a clip (ADR-0017)")
    args = p.parse_args(argv)
    if not args.smoke and not args.clip and not args.study:
        p.error("--clip is required (or use --smoke or --study)")
    # Show progress live even when stdout is a pipe, and never crash on characters the console cannot encode
    # (the Windows default cp1252 cannot print e.g. "≈", which killed a run).
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
