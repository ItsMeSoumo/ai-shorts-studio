"""Google Drive import (ADR-0007): videos come in only as Drive links; a service account downloads them.

The team shares a file (or a "Shorts Inbox" folder) with the service account's email as Viewer. Nothing is
made public. Docs (checked 2026-11-27): files.get with alt=media downloads content and accepts a Range header,
https://developers.google.com/workspace/drive/api/guides/manage-downloads
"""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

FILES_URL = "https://www.googleapis.com/drive/v3/files"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
FIELDS = "id,name,mimeType,size,capabilities(canDownload),videoMediaMetadata(durationMillis,width,height)"
CHUNK = 8 * 1024 * 1024
MAX_TRIES = 5
_ID = r"([A-Za-z0-9_-]{10,})"


class DriveError(Exception):
    """A problem the person can fix (wrong link, not shared, not a video). The message is shown in the UI."""


class DriveCancelled(Exception):
    """The video was deleted while it was downloading."""


@dataclass(frozen=True)
class DriveFile:
    id: str
    name: str
    mime: str
    size: int
    can_download: bool
    duration_s: float | None = None
    width: int | None = None
    height: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_api(cls, d: dict[str, Any]) -> DriveFile:
        v = d.get("videoMediaMetadata") or {}
        ms = v.get("durationMillis")
        return cls(id=d["id"], name=d.get("name") or d["id"], mime=d.get("mimeType", ""), size=int(d.get("size") or 0),
                   can_download=bool((d.get("capabilities") or {}).get("canDownload", True)),
                   duration_s=int(ms) / 1000 if ms else None, width=v.get("width"), height=v.get("height"))


def parse_link(url: str) -> tuple[str, str]:
    """("file" | "folder", id) from a Drive share link (or a bare file id)."""
    text = (url or "").strip()
    if not text:
        raise DriveError("Paste a Google Drive link")
    m = re.search(r"/folders/" + _ID, text)
    if m:
        return "folder", m.group(1)
    for pattern in (r"/file/d/" + _ID, r"[?&]id=" + _ID):
        m = re.search(pattern, text)
        if m:
            return "file", m.group(1)
    if re.fullmatch(_ID, text):
        return "file", text
    if "docs.google.com" in text:
        raise DriveError("That is a Google Docs link. Paste the Drive link of the video file")
    raise DriveError("That is not a Google Drive file link (it should look like drive.google.com/file/d/...)")


def check_video(f: DriveFile, max_bytes: int) -> None:
    if f.mime == "application/vnd.google-apps.shortcut":
        raise DriveError("This is a Drive shortcut. Share the original video file instead")
    if f.mime == "application/vnd.google-apps.folder":
        raise DriveError("This is a folder. Open it and paste the link of one video")
    if not f.mime.startswith("video/"):
        raise DriveError(f"'{f.name}' is not a video ({f.mime or 'unknown type'})")
    if not f.can_download:
        raise DriveError(f"The owner of '{f.name}' has turned off downloads. Ask them to allow it")
    if f.size > max_bytes:
        raise DriveError(f"'{f.name}' is {f.size / 1e9:.1f} GB; the limit is {max_bytes / 1e9:.1f} GB")


class GoogleDrive:
    """Drive v3 over HTTPS with a service account (google-auth refreshes the token)."""

    def __init__(self, key_file: Path, session: Any = None, sleep: Callable[[float], None] = time.sleep):
        if session is None:
            from google.auth.transport.requests import AuthorizedSession
            from google.oauth2 import service_account
            creds = service_account.Credentials.from_service_account_file(str(key_file), scopes=SCOPES)
            session, self.email = AuthorizedSession(creds), creds.service_account_email
        else:
            self.email = "service-account@example.iam.gserviceaccount.com"
        self.http, self.sleep = session, sleep

    def _not_shared(self) -> DriveError:
        return DriveError(f"Drive can't open this file. Share it (Viewer) with {self.email}, "
                          "or put it in the shared Shorts Inbox folder")

    def file(self, file_id: str) -> DriveFile:
        res = self.http.get(f"{FILES_URL}/{file_id}", params={"fields": FIELDS, "supportsAllDrives": "true"},
                            timeout=30)
        if res.status_code in (403, 404):
            raise self._not_shared()
        if res.status_code != 200:
            raise DriveError(f"Google Drive answered HTTP {res.status_code}; try again in a minute")
        return DriveFile.from_api(res.json())

    def list_videos(self, folder_id: str, limit: int = 50) -> list[DriveFile]:
        res = self.http.get(FILES_URL, params={
            "q": f"'{folder_id}' in parents and mimeType contains 'video/' and trashed = false",
            "fields": f"files({FIELDS})", "orderBy": "createdTime desc", "pageSize": str(limit),
            "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}, timeout=30)
        if res.status_code in (403, 404):
            raise self._not_shared()
        if res.status_code != 200:
            raise DriveError(f"Google Drive answered HTTP {res.status_code}; try again in a minute")
        return [DriveFile.from_api(d) for d in res.json().get("files", [])]

    def download(self, f: DriveFile, dest: Path, progress: Callable[[int], None] = lambda n: None,
                 keep_going: Callable[[], bool] = lambda: True) -> Path:
        """Stream to dest.part, resuming with a Range header after a dropped connection, then rename."""
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        last_error = ""
        for attempt in range(1, MAX_TRIES + 1):
            have = part.stat().st_size if part.exists() else 0
            if f.size and have >= f.size:
                break
            headers = {"Range": f"bytes={have}-"} if have else {}
            try:
                with self.http.get(f"{FILES_URL}/{f.id}", params={"alt": "media", "supportsAllDrives": "true"},
                                   headers=headers, stream=True, timeout=(15, 120)) as res:
                    if res.status_code in (403, 404):
                        raise self._not_shared()
                    if res.status_code not in (200, 206):
                        raise OSError(f"HTTP {res.status_code}")
                    mode = "ab" if res.status_code == 206 else "wb"  # 200 = server ignored Range: start over
                    done = have if mode == "ab" else 0
                    with part.open(mode) as fh:
                        for chunk in res.iter_content(CHUNK):
                            if not keep_going():
                                raise DriveCancelled()
                            fh.write(chunk)
                            done += len(chunk)
                            progress(done)
                if not f.size or part.stat().st_size >= f.size:
                    break
                last_error = "connection closed early"
            except (DriveError, DriveCancelled):
                raise
            except Exception as exc:  # network trouble: resume from what we have
                last_error = f"{type(exc).__name__}: {exc}"
            if attempt < MAX_TRIES:
                self.sleep(min(5 * attempt, 30))
        else:
            raise DriveError(f"Download of '{f.name}' kept failing ({last_error}); try again")
        if f.size and part.stat().st_size != f.size:
            raise DriveError(f"Download of '{f.name}' is incomplete ({part.stat().st_size} of {f.size} bytes)")
        part.replace(dest)
        return dest


def make_drive(settings) -> GoogleDrive | None:
    """The configured Drive client, or None when GOOGLE_SERVICE_ACCOUNT_FILE is not set."""
    key = settings.google_service_account_file
    if not key:
        return None
    path = Path(key) if Path(key).is_absolute() else settings.root / key
    if not path.is_file():
        raise DriveError(f"GOOGLE_SERVICE_ACCOUNT_FILE not found: {path}")
    return GoogleDrive(path)


def safe_name(name: str) -> str:
    """A Drive file name made safe for a local path (keeps the extension)."""
    clean = re.sub(r"[^\w.\- ]+", "_", name).strip(" .") or "video.mp4"
    return clean[:150]
