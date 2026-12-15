"""Turn raw events.jsonl lines into short progress items for the UI (no secrets, no tool output)."""
from __future__ import annotations

import json
from typing import Any


def progress_item(raw: str) -> dict[str, Any] | None:
    try:
        ev = json.loads(raw)
    except json.JSONDecodeError:
        return None
    kind, ts = ev.get("type"), ev.get("ts")
    msg = ev.get("message") or {}
    if kind == "AssistantMessage":
        for block in msg.get("content") or []:
            if block.get("_type") == "TextBlock" and (block.get("text") or "").strip():
                return {"ts": ts, "kind": "say", "text": block["text"].strip()[:600]}
            if block.get("_type") == "ToolUseBlock":
                inp = block.get("input") or {}
                target = inp.get("file_path") or inp.get("pattern") or inp.get("description") or ""
                if not target and inp.get("command"):
                    target = str(inp["command"]).split("\n")[0][:120]
                return {"ts": ts, "kind": "tool", "text": f"{block.get('name')} {target}".strip()}
        return None
    if kind == "RateLimitEvent":
        info = msg.get("rate_limit_info") or {}
        if info.get("status") != "allowed":
            text = f"usage limit {info.get('rate_limit_type')}: {info.get('status')}"
            return {"ts": ts, "kind": "limit", "text": text}
        return None
    if kind == "guard_deny":
        return {"ts": ts, "kind": "guard", "text": f"blocked: {ev.get('reason')}"}
    if kind == "run_error":
        return {"ts": ts, "kind": "error", "text": str(ev.get("error"))[:600]}
    if kind == "run_start":
        return {"ts": ts, "kind": "start", "text": "editor started"}
    if kind == "task_step":
        return {"ts": ts, "kind": "start", "text": str(ev.get("text"))[:600]}
    if kind == "clip_trim":
        return {"ts": ts, "kind": "start",
                "text": f"clip cut exactly ({ev.get('duration')} s) in {ev.get('seconds')} s"}
    if kind == "presenter_speed":
        return {"ts": ts, "kind": "start", "text": f"presenter sped up to {ev.get('speed')}x in {ev.get('seconds')} s"}
    if kind == "run_end":
        s = ev.get("summary") or {}
        return {"ts": ts, "kind": "end", "text": f"editor finished in {s.get('wall_seconds')} s"}
    return None
