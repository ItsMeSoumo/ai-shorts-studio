"""Speech to text with Groq whisper-large-v3 (word timestamps), one request per FLAC chunk.

Docs (checked 2026-11-27): https://console.groq.com/docs/speech-to-text and /docs/api-reference.
Word timestamps need response_format=verbose_json and timestamp_granularities[]=word. A 429 carries retry-after.
Only the audio is sent; the video file never leaves the machine.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import requests

from app.clips.audio import Chunk

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MODEL = "whisper-large-v3"
# Names and terms help Whisper spell them right. Groq caps the prompt at 224 tokens.
DEFAULT_PROMPT = "Short-form video, explainer, creator, tutorial."
MAX_TRIES = 4


class TranscribeError(Exception):
    pass


def groq_transcribe(audio: Path, api_key: str, prompt: str = DEFAULT_PROMPT, *, session: Any = None,
                    sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """Raw verbose_json for one chunk. Retries 429 (after retry-after) and 5xx; other errors raise."""
    http = session or requests
    last = ""
    for attempt in range(1, MAX_TRIES + 1):
        with audio.open("rb") as fh:
            res = http.post(GROQ_URL, headers={"Authorization": f"Bearer {api_key}"},
                            files={"file": (audio.name, fh, "audio/flac")},
                            data=[("model", GROQ_MODEL), ("response_format", "verbose_json"), ("language", "en"),
                                  ("temperature", "0"), ("prompt", prompt),
                                  ("timestamp_granularities[]", "word"), ("timestamp_granularities[]", "segment")],
                            timeout=300)
        if res.status_code == 200:
            return res.json()
        last = f"HTTP {res.status_code}: {res.text[:300]}"
        if res.status_code == 429 or res.status_code >= 500:
            wait = float(res.headers.get("retry-after") or 0) or 5.0 * attempt
            if attempt < MAX_TRIES:
                sleep(min(wait, 120.0))
                continue
        break
    raise TranscribeError(f"Groq transcription failed for {audio.name}: {last}")


def words_from_response(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Words as {w, s, e}. OpenAI-compatible verbose_json puts them top-level; accept per-segment too."""
    raw = data.get("words")
    if raw is None:
        raw = [w for seg in data.get("segments") or [] for w in seg.get("words") or []]
    out = []
    for w in raw:
        text = str(w.get("word", w.get("w", ""))).strip()
        if text:
            start, end = w.get("start", w.get("s", 0.0)), w.get("end", w.get("e", 0.0))
            out.append({"w": text, "s": float(start), "e": float(end)})
    return out


def merge_chunks(parts: list[tuple[Chunk, list[dict[str, Any]]]]) -> list[dict[str, Any]]:
    """Shift each chunk's words to source time; keep a word only from the chunk whose keep window holds it."""
    merged = []
    for chunk, words in parts:
        for w in words:
            s, e = w["s"] + chunk.start, w["e"] + chunk.start
            if chunk.keep_start <= (s + e) / 2 < chunk.keep_end:
                merged.append({"w": w["w"], "s": round(s, 3), "e": round(e, 3)})
    merged.sort(key=lambda w: w["s"])
    return merged
