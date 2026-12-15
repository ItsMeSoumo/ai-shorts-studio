"""References from a YouTube link (ADR-0018 §9): probe the video, then download it as a private study copy.

Soumodeep chose this on 2026-11-30 knowing that downloading breaks YouTube's Terms of Service. So the copy stays
private study material (ADR-0008): never published, never reused in an edit. YouTube often blocks server IP ranges;
then the error is shown on the reference and a Drive link still works.

yt-dlp (Unlicense) solves YouTube's player challenges with Node and the pinned `yt-dlp-ejs` scripts, so nothing is
fetched from GitHub at run time. Both are pinned in deploy/constraints.txt and need updating when YouTube changes.
"""
from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

YOUTUBE = re.compile(r"^https?://(www\.|m\.)?(youtube\.com/(shorts/|watch\?|live/)|youtu\.be/)[\w\-?=&%./]+$", re.I)
# H.264 first: every tool here (ffmpeg, OpenCV, browsers) plays it; AV1 is the fallback
FORMAT = "bv*[vcodec^=avc1][height<=1920]+ba[ext=m4a]/b[vcodec^=avc1]/bv*[height<=1920]+ba/b"


class YouTubeError(Exception):
    """The link cannot be used (not found, private, blocked, too long)."""


@dataclass(frozen=True)
class YouTubeInfo:
    url: str
    video_id: str
    title: str
    duration_s: float | None


def is_youtube(link: str) -> bool:
    return bool(YOUTUBE.match((link or "").strip()))


def _options(**extra: Any) -> dict[str, Any]:
    opts: dict[str, Any] = {"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True}
    if shutil.which("node"):
        opts["js_runtimes"] = {"node": {}}
    opts.update(extra)
    return opts


def _clean_error(exc: Exception) -> str:
    text = re.sub(r"\x1b\[[0-9;]*m", "", str(exc)).replace("ERROR: ", "").strip()
    if "Sign in to confirm" in text or "not a bot" in text:
        return "YouTube blocked the download from this server. Upload the video to Google Drive and use that link."
    return text[:300] or type(exc).__name__


class YouTube:
    """The real client. Tests pass a fake with the same two methods."""

    def probe(self, link: str) -> YouTubeInfo:
        import yt_dlp
        try:
            with yt_dlp.YoutubeDL(_options(skip_download=True)) as ydl:
                info = ydl.extract_info(link.strip(), download=False)
        except Exception as exc:  # yt-dlp raises many types; the person needs one clear line
            raise YouTubeError(_clean_error(exc)) from exc
        if not info or info.get("_type") == "playlist":
            raise YouTubeError("paste the link of one video, not a playlist")
        dur = info.get("duration")
        return YouTubeInfo(url=link.strip(), video_id=str(info.get("id") or ""), title=str(info.get("title") or ""),
                           duration_s=float(dur) if dur else None)

    def download(self, link: str, dest: Path) -> None:
        """Into `dest` (an .mp4 path). A partial file is never left at `dest`."""
        import yt_dlp
        dest.parent.mkdir(parents=True, exist_ok=True)
        stem = dest.with_name(dest.stem + ".yt")
        try:
            with yt_dlp.YoutubeDL(_options(format=FORMAT, merge_output_format="mp4",
                                           outtmpl=str(stem) + ".%(ext)s")) as ydl:
                ydl.download([link.strip()])
        except Exception as exc:
            for p in dest.parent.glob(stem.name + "*"):
                p.unlink(missing_ok=True)
            raise YouTubeError(_clean_error(exc)) from exc
        out = dest.with_name(stem.name + ".mp4")       # ref.yt.mp4, then renamed to ref.mp4
        if not out.is_file():
            raise YouTubeError("YouTube gave no MP4 file for this video")
        out.replace(dest)
