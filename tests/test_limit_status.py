"""The app shows why a queued job waits: the worker holds new jobs while Claude's usage window is nearly full."""
import time

from fastapi.testclient import TestClient

from app.api.main import create_app
from app.config import Settings
from app.worker import limits


def test_free_when_no_reading(studio):
    s = limits.status(studio)
    assert s["paused"] is False and s["until"] is None and s["threshold"] == studio.limit_pause_utilization


def test_paused_until_the_reset_above_the_threshold(studio):
    now = time.time()
    limits.record(studio, {"type": "seven_day", "status": "allowed_warning", "utilization": 0.82,
                           "resets_at": now + 3600}, now=now)
    s = limits.status(studio, now=now)
    assert s["paused"] is True and s["until"] == now + 3600 and s["window"] == "seven_day" and s["utilization"] == 0.82


def test_a_higher_threshold_lets_jobs_start(studio):
    now = time.time()
    limits.record(studio, {"type": "seven_day", "utilization": 0.82, "resets_at": now + 3600}, now=now)
    higher = Settings(**{**studio.model_dump(), "limit_pause_utilization": 0.95})
    assert limits.status(higher, now=now)["paused"] is False


def test_endpoint(studio):
    limits.record(studio, {"type": "five_hour", "status": "rejected", "resets_at": time.time() + 60})
    d = TestClient(create_app(studio)).get("/api/limits").json()
    assert d["paused"] is True and d["window"] == "five_hour"
