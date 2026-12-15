"""The edit plan the agent writes (`work/plan.json`) for a short designed freely (frame `open`, ADR-0015).

The agent writes the whole HyperFrames project by hand in `open.dir`; this plan only says where it is, which media
compose ships next to it, and how long the short is. Times are seconds on the short's own timeline (the final cut).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.gfx import tokens


class PlanError(ValueError):
    """The plan cannot be composed; the message says what to fix."""


class Word(BaseModel):
    w: str
    s: float
    e: float


class Media(BaseModel):
    model_config = ConfigDict(extra="forbid")
    presenter: str                 # keyed presenter (VP9 + alpha WebM) or the camera clip, relative to the job folder
    voice: str                     # final voice track, relative to the job folder


class Open(BaseModel):
    """The hand-written project: compose ships the media, fonts and GSAP next to it and checks it is self-contained."""
    model_config = ConfigDict(extra="forbid")
    dir: str = "work/open"                                   # job-relative folder with index.html and compositions/
    # extra media the scenes use: project path (assets/...) -> job-relative source, e.g. a licensed B-roll clip
    assets: dict[str, str] = Field(default_factory=dict)


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1] = 1
    style: str
    frame: Literal["open"] = "open"
    open: Open = Field(default_factory=Open)
    duration: float = Field(gt=0, le=90)
    words: str                     # words.json of the final cut ({"words": [{w, s, e}]}), relative to the job folder
    media: Media
    title: str | None = Field(default=None, max_length=100)   # working title for the post copy (tools/deliver.py)

    @model_validator(mode="after")
    def _frame_grid(self):
        frames = self.duration * tokens.FPS
        if abs(frames - round(frames)) > 1e-6:
            raise ValueError(f"duration must be a whole number of frames at {tokens.FPS} fps")
        return self


def load_words(path: Path) -> list[Word]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Word(**w) for w in (data["words"] if isinstance(data, dict) else data)]


def load(path: Path) -> Plan:
    if not path.is_file():
        raise PlanError(f"plan file not found: {path}")
    try:
        return Plan.model_validate_json(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise PlanError(f"{path.name} is not a valid plan: {exc}") from exc
