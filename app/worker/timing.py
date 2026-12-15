"""Where a run's wall time goes: tool time vs model time, per tool and per step, and how big the context grew.

The worker feeds every SDK message to `RunTimer.on_message`. A step starts when the model asks for a tool
(ToolUseBlock in an AssistantMessage) and ends when its result comes back (ToolResultBlock in a UserMessage).
Wall time with at least one tool running counts as tool time; the rest is model time (thinking and writing).
Background shell tasks return at once, so their real run time is not counted as tool time.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

SLOWEST = 10
DETAIL_CHARS = 100


def _detail(inp: dict[str, Any]) -> str:
    raw = inp.get("command") or inp.get("file_path") or inp.get("pattern") or inp.get("skill") or ""
    return " ".join(str(raw).split())[:DETAIL_CHARS]


def _result_size(block: Any) -> tuple[int, int]:
    """(text characters, images) in one tool result."""
    content = getattr(block, "content", None)
    if isinstance(content, str):
        return len(content), 0
    chars = images = 0
    for part in content if isinstance(content, list) else []:
        if isinstance(part, dict) and part.get("type") == "image":
            images += 1
        elif isinstance(part, dict):
            chars += len(str(part.get("text") or ""))
        else:
            chars += len(str(part))
    return chars, images


def context_tokens(usage: Any) -> int | None:
    """Tokens the model read for one request: fresh input + cache read + cache write."""
    if not isinstance(usage, dict):
        return None
    keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    if not any(k in usage for k in keys):
        return None
    return int(sum(int(usage.get(k) or 0) for k in keys))


class RunTimer:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.t0 = clock()
        self.open: dict[str, dict[str, Any]] = {}
        self.steps: list[dict[str, Any]] = []
        self.tool_seconds = 0.0
        self._busy_since: float | None = None
        self.contexts: list[int] = []

    def on_message(self, msg: Any) -> None:
        now = self.clock()
        kind = type(msg).__name__
        if kind == "AssistantMessage":
            tokens = context_tokens(getattr(msg, "usage", None))
            if tokens and (not self.contexts or tokens != self.contexts[-1]):
                self.contexts.append(tokens)
            for block in getattr(msg, "content", None) or []:
                if type(block).__name__ == "ToolUseBlock":
                    self._start(getattr(block, "id", ""), getattr(block, "name", "?"),
                                getattr(block, "input", None) or {}, now)
        elif kind == "UserMessage":
            content = getattr(msg, "content", None)
            for block in content if isinstance(content, list) else []:
                if type(block).__name__ == "ToolResultBlock":
                    self._end(getattr(block, "tool_use_id", ""), block, now)

    def _start(self, uid: str, name: str, inp: dict[str, Any], now: float) -> None:
        if not self.open:
            self._busy_since = now
        self.open[uid] = {"tool": name, "detail": _detail(inp), "start": now}

    def _end(self, uid: str, block: Any, now: float) -> None:
        step = self.open.pop(uid, None)
        if step is None:
            return
        chars, images = _result_size(block)
        self.steps.append({"tool": step["tool"], "detail": step["detail"],
                           "at_s": round(step["start"] - self.t0, 1), "seconds": round(now - step["start"], 1),
                           "result_chars": chars, "images": images, "error": bool(getattr(block, "is_error", False))})
        if not self.open and self._busy_since is not None:
            self.tool_seconds += now - self._busy_since
            self._busy_since = None

    def summary(self) -> dict[str, Any]:
        wall = self.clock() - self.t0
        tool = self.tool_seconds + (self.clock() - self._busy_since if self._busy_since is not None else 0.0)
        by_tool: dict[str, dict[str, float]] = {}
        for s in self.steps:
            agg = by_tool.setdefault(s["tool"], {"count": 0, "seconds": 0.0})
            agg["count"] += 1
            agg["seconds"] = round(agg["seconds"] + s["seconds"], 1)
        ctx = self.contexts
        return {
            "wall_seconds": round(wall, 1),
            "tool_seconds": round(tool, 1),
            "model_seconds": round(max(wall - tool, 0.0), 1),
            "steps": len(self.steps),
            "unfinished_steps": len(self.open),
            "result_chars": sum(s["result_chars"] for s in self.steps),
            "images_read": sum(s["images"] for s in self.steps),
            "by_tool": dict(sorted(by_tool.items(), key=lambda kv: -kv[1]["seconds"])),
            "slowest": sorted(self.steps, key=lambda s: -s["seconds"])[:SLOWEST],
            "context_tokens": {"first": ctx[0], "peak": max(ctx), "last": ctx[-1]} if ctx else None,
        }
