"""Run timing (app/worker/timing.py) and the rate-limit pause (app/worker/limits.py)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.config import Settings
from app.worker import limits
from app.worker.queue import limit_pause
from app.worker.timing import RunTimer, context_tokens


# Stand-ins with the SDK's class names (the timer dispatches on the type name).
@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolResultBlock:
    tool_use_id: str
    content: Any = ""
    is_error: bool = False


@dataclass
class TextBlock:
    text: str


@dataclass
class AssistantMessage:
    content: list[Any]
    usage: dict[str, Any] | None = None


@dataclass
class UserMessage:
    content: list[Any] = field(default_factory=list)


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_tool_and_model_time_split():
    c = Clock()
    timer = RunTimer(clock=c)
    c.t = 104   # 4 s of thinking, then a tool call
    timer.on_message(AssistantMessage([TextBlock("probe"), ToolUseBlock("a", "Bash", {"command": "ffprobe  x.mp4"})],
                                      usage={"input_tokens": 2, "cache_read_input_tokens": 20000}))
    c.t = 114   # the tool ran 10 s
    timer.on_message(UserMessage([ToolResultBlock("a", "x" * 500)]))
    c.t = 120   # 6 s thinking, two parallel reads
    timer.on_message(AssistantMessage([ToolUseBlock("b", "Read", {"file_path": "a.md"}),
                                       ToolUseBlock("c", "Read", {"file_path": "b.png"})],
                                      usage={"input_tokens": 1, "cache_read_input_tokens": 26000,
                                             "cache_creation_input_tokens": 999}))
    c.t = 121
    timer.on_message(UserMessage([ToolResultBlock("b", "y" * 100)]))
    c.t = 123
    timer.on_message(UserMessage([ToolResultBlock("c", [{"type": "image", "source": {}}])]))
    c.t = 125   # 2 s writing the answer
    s = timer.summary()
    assert s["wall_seconds"] == 25
    assert s["tool_seconds"] == 13          # 10 + 3 (the parallel reads overlap, counted once)
    assert s["model_seconds"] == 12
    assert s["steps"] == 3 and s["unfinished_steps"] == 0
    assert s["by_tool"]["Bash"] == {"count": 1, "seconds": 10.0}
    assert s["by_tool"]["Read"] == {"count": 2, "seconds": 4.0}
    assert s["slowest"][0]["detail"] == "ffprobe x.mp4" and s["slowest"][0]["at_s"] == 4
    assert s["result_chars"] == 600 and s["images_read"] == 1
    assert s["context_tokens"] == {"first": 20002, "peak": 27000, "last": 27000}


def test_unknown_results_and_no_usage_are_ignored():
    timer = RunTimer(clock=Clock())
    timer.on_message(UserMessage([ToolResultBlock("nope")]))
    timer.on_message(AssistantMessage([TextBlock("hi")]))
    s = timer.summary()
    assert s["steps"] == 0 and s["context_tokens"] is None
    assert context_tokens(None) is None and context_tokens({"x": 1}) is None


def _settings(tmp_path) -> Settings:
    return Settings(studio_root=tmp_path, limit_pause_utilization=0.8, _env_file=None)


def test_pause_only_when_the_window_is_full_and_not_reset(tmp_path):
    st = _settings(tmp_path)
    assert limits.pause_until(st, now=1000) is None                       # nothing recorded yet
    limits.record(st, {"status": "allowed", "type": "five_hour", "utilization": None, "resets_at": 5000})
    assert limits.last(st) is None                                        # a reading with no number is skipped
    limits.record(st, {"status": "allowed", "type": "five_hour", "utilization": 0.5, "resets_at": 5000})
    assert limits.pause_until(st, now=1000) is None
    limits.record(st, {"status": "allowed_warning", "type": "five_hour", "utilization": 0.92, "resets_at": 5000})
    assert limits.pause_until(st, now=1000) == 5000
    assert limits.pause_until(st, now=5001) is None                       # the window has reset
    limits.record(st, {"status": "rejected", "type": "five_hour", "utilization": None, "resets_at": 9000})
    assert limits.pause_until(st, now=6000) == 9000


def test_worker_does_not_claim_while_paused(tmp_path):
    st = _settings(tmp_path)
    limits.record(st, {"status": "allowed_warning", "type": "five_hour", "utilization": 0.99, "resets_at": 5000})
    assert limit_pause(st, now=1000) == 5000
    assert limit_pause(st, now=6000) is None


def test_unreadable_reading_means_go(tmp_path):
    st = _settings(tmp_path)
    (tmp_path / "jobs").mkdir()
    (tmp_path / "jobs" / limits.FILE).write_text("{not json", encoding="utf-8")
    assert limits.pause_until(st, now=1) is None
