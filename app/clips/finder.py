"""Ask Claude for standalone moments. Claude reads only the numbered sentence list (text and times), never the video.

One request, no tools. Claude answers with unit ranges; app/clips/select.py checks length, snapping and overlap,
so a wrong answer can drop a moment but can never produce a mid-word cut.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from app.clips.select import RANGES
from app.clips.transcript import mmss
from app.config import Settings, agent_env, conflicting_auth_vars

MAX_MOMENTS = 25

SYSTEM = """You pick moments from a long talking-head video for an Australian property company's YouTube Shorts.
You only see the transcript, split into numbered sentence units with times. Reply with JSON only."""

RULES = """Find every moment that works as a stand-alone vertical short of {lo:.0f}-{hi:.0f} seconds
(target about {target} s). A moment is a range of whole units: start_unit .. end_unit (inclusive).

A good moment:
- opens with a hook a stranger understands with no earlier context (a question, a surprising claim, a mistake,
  a number). It must not start with "so", "and", "but", "that's why", or a pronoun that points back ("this", "it").
- covers ONE complete idea and ends on a clean, finished sentence (a payoff, a tip, a conclusion).
- does not overlap another moment you list.

Score each moment 1-10 honestly: 9-10 = would stop scrolling; 7-8 = postable after a normal edit;
5-6 = usable but weak hook or ending; 1-4 = needs context or rambles. Do not inflate scores to reach a count:
the team prefers 3 strong moments to 10 average ones.

List up to {max_moments} moments, best first. For each, list "claims": every number, price, rate, law, grant or
guarantee said in it, so a person can check it before posting (empty list if none).

Reply with exactly this JSON and nothing else:
{{"moments": [{{"start_unit": 0, "end_unit": 0, "score": 0, "title": "4-8 word working title",
  "hook": "the opening line as said", "why": "one sentence: why it stands alone", "claims": []}}]}}"""


class FinderError(Exception):
    pass


# Structured output (SDK output_format): the reply is checked against this schema, no text parsing needed.
MOMENTS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"moments": {"type": "array", "maxItems": MAX_MOMENTS, "items": {
        "type": "object",
        "properties": {
            "start_unit": {"type": "integer", "minimum": 0}, "end_unit": {"type": "integer", "minimum": 0},
            "score": {"type": "integer", "minimum": 1, "maximum": 10}, "title": {"type": "string"},
            "hook": {"type": "string"}, "why": {"type": "string"},
            "claims": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["start_unit", "end_unit", "score", "title", "hook", "why", "claims"],
    }}},
    "required": ["moments"],
}


def moments_from(structured: Any, text: str) -> list[dict[str, Any]]:
    """Prefer the schema-checked structured output; fall back to the JSON in the text."""
    if isinstance(structured, dict) and isinstance(structured.get("moments"), list):
        return [x for x in structured["moments"] if isinstance(x, dict)]
    return parse_moments(text)


def build_prompt(units: list[dict[str, Any]], target: int, duration: float) -> str:
    lo, hi = RANGES[target]
    lines = [f"[{u['i']}] {mmss(u['s'])}-{mmss(u['e'])} ({u['e'] - u['s']:.1f}s) {u['text']}" for u in units]
    return (RULES.format(lo=lo, hi=hi, target=target, max_moments=MAX_MOMENTS)
            + f"\n\nVideo length: {mmss(duration)}. {len(units)} units.\n\nTRANSCRIPT\n" + "\n".join(lines))


def parse_moments(text: str) -> list[dict[str, Any]]:
    """The JSON object in Claude's reply (tolerates a code fence or a sentence around it)."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise FinderError("the finder reply had no JSON")
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        raise FinderError(f"the finder reply was not valid JSON: {exc}") from exc
    moments = data.get("moments")
    if not isinstance(moments, list):
        raise FinderError("the finder reply has no 'moments' list")
    return [x for x in moments if isinstance(x, dict)]


async def ask_claude(settings: Settings, prompt: str) -> dict[str, Any]:
    """One tool-less Claude request with the studio's auth mode. Returns {text, cost_usd, limit}."""
    from claude_agent_sdk import ClaudeAgentOptions, RateLimitEvent, ResultMessage, query

    env = agent_env(settings)  # contains secrets: never log
    for name in conflicting_auth_vars(settings, dict(os.environ)):
        os.environ.pop(name, None)
    options = ClaudeAgentOptions(system_prompt=SYSTEM, tools=[], setting_sources=[], max_turns=3,
                                 output_format={"type": "json_schema", "schema": MOMENTS_SCHEMA},
                                 max_budget_usd=settings.clip_finder_budget_usd,
                                 model=settings.clip_finder_model or settings.claude_model, env=env,
                                 cwd=str(settings.root))
    text, structured, cost, limit = "", None, None, None
    async for msg in query(prompt=prompt, options=options):
        if isinstance(msg, RateLimitEvent):
            info = msg.rate_limit_info
            limit = {"status": info.status, "type": info.rate_limit_type, "resets_at": info.resets_at}
        elif isinstance(msg, ResultMessage):
            if msg.is_error:
                raise FinderError(f"Claude returned an error: {(msg.result or msg.subtype or '')[:300]}")
            text, structured, cost = msg.result or "", msg.structured_output, msg.total_cost_usd
    if limit and limit.get("status") == "rejected":
        raise FinderError(f"Claude usage limit reached ({limit.get('type')}); use Find again after the reset")
    return {"text": text, "structured": structured, "cost_usd": cost, "limit": limit}
