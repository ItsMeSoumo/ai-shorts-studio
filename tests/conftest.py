from pathlib import Path

import pytest

from app.config import Settings
from app.drive import DriveCancelled, DriveError, DriveFile

STYLE = """---
id: {id}
name: {name}
status: draft
best_for: testing
reference: none
effects: [generic]
---
# Style
"""


@pytest.fixture
def studio(tmp_path: Path) -> Settings:
    """A minimal studio root with two styles and a SQLite file, isolated from the real repo."""
    styles = tmp_path / "training" / "styles"
    styles.mkdir(parents=True)
    (styles / "explainer.md").write_text(STYLE.format(id="explainer", name="Explainer"), encoding="utf-8")
    (styles / "kinetic-story.md").write_text(STYLE.format(id="kinetic-story", name="Kinetic story"), encoding="utf-8")
    (styles / "README.md").write_text("# not a style", encoding="utf-8")
    (styles / "_TEMPLATE.md").write_text(STYLE.format(id="x", name="x"), encoding="utf-8")
    return Settings(_env_file=None, studio_root=tmp_path, database_url=f"sqlite:///{(tmp_path / 't.db').as_posix()}",
                    max_video_mb=1)


class FakeDrive:
    """Stands in for GoogleDrive: files the service account can see, by id."""
    email = "robot@test.iam.gserviceaccount.com"

    def __init__(self):
        self.files: dict[str, tuple[DriveFile, bytes]] = {}
        self.downloads = 0

    def add(self, file_id: str, name: str = "long.mp4", data: bytes = b"\x00" * 4096, mime: str = "video/mp4",
            duration: float | None = 180.0, can_download: bool = True) -> str:
        f = DriveFile(id=file_id, name=name, mime=mime, size=len(data), can_download=can_download,
                      duration_s=duration, width=1920, height=1080)
        self.files[file_id] = (f, data)
        return f"https://drive.google.com/file/d/{file_id}/view?usp=sharing"

    def file(self, file_id: str) -> DriveFile:
        if file_id not in self.files:
            raise DriveError(f"Drive can't open this file. Share it (Viewer) with {self.email}")
        return self.files[file_id][0]

    def list_videos(self, folder_id: str, limit: int = 50) -> list[DriveFile]:
        return [f for f, _ in self.files.values() if f.mime.startswith("video/")]

    def download(self, f, dest, progress=lambda n: None, keep_going=lambda: True):
        self.downloads += 1
        if not keep_going():
            raise DriveCancelled()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(self.files[f.id][1])
        progress(f.size)
        return dest


@pytest.fixture
def drive() -> FakeDrive:
    return FakeDrive()


@pytest.fixture
def clip(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    src.mkdir()
    p = src / "clip.mp4"
    p.write_bytes(b"\x00" * 1024)
    return p
