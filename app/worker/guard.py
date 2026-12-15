"""Guardrails for the editor agent: where it may write, and which shell commands are refused.

These hooks stop honest mistakes. They are not a security boundary: a shell command can still write anywhere the
OS user can. In production the job also runs in its own container as a non-root user (M5).
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}

_GIT = r"\bgit\s+(push|commit|reset|checkout|switch|rebase|clean|stash)\b"
_INSTALL = (r"\b(pip|pip3|uv)\s+(install|uninstall)\b|\bnpm\s+(i|install)\s+(-g|--global)\b"
            r"|\b(winget|choco|apt|apt-get|brew)\s+install\b")
_POWER = r"\b(shutdown|restart-computer|stop-computer|format-volume|diskpart)\b"
_RM = r"\brm\s+-[a-z]*r[a-z]*f?\s+(/|~|\.\.|[a-z]:[\\/])"
_UPLOAD = r"\b(scp|rsync|sftp)\b|\baws\s+s3\s+(cp|sync|mv)\b|curl\b[^|]*\s(-T|--upload-file|-F|--form)\b"
_SECRETS = r"\b(printenv|env)\b\s*$|\$env:(\w*(KEY|TOKEN|SECRET)\w*)|echo\s+\$\w*(KEY|TOKEN|SECRET)"
# HyperFrames renders go through tools/hf_gate.py (check -> snapshot -> render, pinned CLI; ADR-0002).
_HF_RENDER = (r"\bhyperframes(@[\w.\-]+)?(\s+--?[\w-]+(\s+[\w.\-]+)?)*\s+render\b"
              r"|\bplugin-cli\.mjs\b(\s+--?[\w-]+(\s+[\w.\-]+)?)*\s+render\b")
GATE_DIR = ".studio"

DENY_SHELL = [
    (re.compile(_HF_RENDER, re.I), "rendering HyperFrames outside the gate (use `python -I tools/hf_gate.py render`)"),
    (re.compile(_GIT, re.I), "git history and branch changes"),
    (re.compile(_INSTALL, re.I), "new installs"),
    (re.compile(_POWER, re.I), "system power or disk commands"),
    (re.compile(_RM, re.I), "recursive delete outside the job"),
    (re.compile(_UPLOAD, re.I), "uploads"),
    (re.compile(_SECRETS, re.I), "printing secrets"),
]


def _norm(p: Path) -> str:
    return os.path.normcase(str(p.resolve()))


def _inside(path: Path, folder: Path) -> bool:
    p, f = _norm(path), _norm(folder)
    return p == f or p.startswith(f.rstrip("\\/") + os.sep)


def write_allowed(file_path: str, root: Path, job_dir: Path) -> tuple[bool, str]:
    """May the agent write this path? Relative paths are taken from the repo root (the agent's cwd)."""
    if not file_path:
        return False, "empty path"
    p = Path(file_path)
    if not p.is_absolute():
        p = root / p
    if _inside(p, job_dir / "input"):
        return False, "job input is read-only"
    if GATE_DIR in p.parts or _norm(p).endswith(os.path.normcase(os.path.join("qa", "hf_gate.json"))):
        return False, "HyperFrames gate records are written only by tools/hf_gate.py"
    if _inside(p, job_dir):
        return True, "inside job folder"
    if _inside(p, root / "library"):
        return True, "B-roll library"
    return False, f"outside the job folder ({job_dir.relative_to(root).as_posix()}/)"


def shell_denied(command: str) -> str | None:
    for pattern, why in DENY_SHELL:
        if pattern.search(command or ""):
            return why
    return None


def _deny(reason: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def make_pre_tool_hook(root: Path, job_dir: Path, on_event=None):
    """Build the PreToolUse hook callback for one job."""

    async def hook(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
        tool = input_data.get("tool_name", "")
        args = input_data.get("tool_input", {}) or {}
        if tool in WRITE_TOOLS:
            target = args.get("file_path") or args.get("notebook_path") or ""
            ok, why = write_allowed(target, root, job_dir)
            if not ok:
                if on_event:
                    on_event({"type": "guard_deny", "tool": tool, "target": target, "reason": why})
                job_rel = job_dir.relative_to(root).as_posix()
                return _deny(f"Blocked by Shorts Studio guard: {why}. Write only inside {job_rel}/.")
        elif tool in SHELL_TOOLS:
            why = shell_denied(args.get("command", ""))
            if why:
                if on_event:
                    on_event({"type": "guard_deny", "tool": tool, "reason": why})
                return _deny(f"Blocked by Shorts Studio guard: {why} is not allowed in a job.")
        return {}

    return hook
