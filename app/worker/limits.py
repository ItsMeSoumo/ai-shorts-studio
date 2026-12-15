"""Do not start an edit when the Claude subscription window is nearly used up.

A job that hits the usage limit half way loses all its work: today's retry (jobs.finish -> WAITING_LIMIT) starts the
edit again from zero. So the worker remembers the last rate-limit reading it saw and waits for the window's reset
before it claims a new job when the window is above LIMIT_PAUSE_UTILIZATION.

The reading is kept in jobs/.rate_limit.json (the jobs folder is a persistent volume in Docker).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from app.config import Settings

FILE = ".rate_limit.json"


def _path(settings: Settings) -> Path:
    return settings.root / "jobs" / FILE


def record(settings: Settings, rec: dict[str, Any], now: float | None = None) -> None:
    """Keep the latest reading that says something (a utilization number or a rejection)."""
    if rec.get("utilization") is None and rec.get("status") != "rejected":
        return
    path = _path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {**rec, "seen_at": now if now is not None else time.time()}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)


def last(settings: Settings) -> dict[str, Any] | None:
    path = _path(settings)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def pause_until(settings: Settings, now: float | None = None) -> float | None:
    """Epoch seconds to wait until before starting a job, or None to start now."""
    now = time.time() if now is None else now
    rec = last(settings)
    if not rec:
        return None
    resets = rec.get("resets_at")
    if not isinstance(resets, (int, float)) or resets <= now:
        return None              # the window has reset (or we cannot tell): go
    util = rec.get("utilization")
    full = rec.get("status") == "rejected" or (
        isinstance(util, (int, float)) and util >= settings.limit_pause_utilization)
    return float(resets) if full else None


def status(settings: Settings, now: float | None = None) -> dict[str, Any]:
    """For the app: is the worker holding new jobs back, and until when (so a queued job can say why it waits)."""
    until = pause_until(settings, now)
    rec = last(settings) or {}
    util = rec.get("utilization")
    return {"paused": until is not None, "until": until, "window": rec.get("type") if until is not None else None,
            "utilization": util if isinstance(util, (int, float)) else None,
            "threshold": settings.limit_pause_utilization}
