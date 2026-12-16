"""ADR-0016: the job folder's trip through S3 and the one-job Fargate entry point (no AWS needed)."""
from __future__ import annotations

import json
import os
import stat
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.config import Settings
from app.worker import s3sync, task


class FakePaginator:
    def __init__(self, s3: FakeS3):
        self.s3 = s3

    def paginate(self, Bucket: str, Prefix: str):
        keys = sorted(k for (b, k) in self.s3.objects if b == Bucket and k.startswith(Prefix))
        yield {"Contents": [{"Key": k, "Size": len(self.s3.objects[(Bucket, k)]),
                             "LastModified": datetime.fromtimestamp(self.s3.modified[(Bucket, k)], UTC)}
                            for k in keys]} if keys else {}


class FakeS3:
    """Stands in for a boto3 S3 client: the calls s3sync uses."""

    def __init__(self):
        self.objects: dict[tuple[str, str], bytes] = {}
        self.modified: dict[tuple[str, str], float] = {}
        self.uploads: list[str] = []
        self.downloads: list[str] = []

    def get_paginator(self, name: str) -> FakePaginator:
        assert name == "list_objects_v2"
        return FakePaginator(self)

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        self.put(key, Path(filename).read_bytes(), bucket)
        self.uploads.append(key)

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        Path(filename).write_bytes(self.objects[(bucket, key)])
        self.downloads.append(key)

    def head_object(self, Bucket: str, Key: str) -> dict:
        if (Bucket, Key) not in self.objects:
            raise KeyError(Key)   # boto3 raises ClientError 404
        return {"ContentLength": len(self.objects[(Bucket, Key)]),
                "LastModified": datetime.fromtimestamp(self.modified[(Bucket, Key)], UTC)}

    def delete_object(self, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)
        self.modified.pop((Bucket, Key), None)

    def put(self, key: str, data: bytes, bucket: str = "jobs-bucket", at: float | None = None) -> None:
        self.objects[(bucket, key)] = data
        self.modified[(bucket, key)] = time.time() if at is None else at


def test_upload_then_download_round_trip_copies_only_changes(tmp_path: Path):
    s3, src, dst = FakeS3(), tmp_path / "src", tmp_path / "dst"
    (src / "out").mkdir(parents=True)
    (src / "brief.md").write_text("brief", encoding="utf-8")
    (src / "out" / "short_v1.mp4").write_bytes(b"\x00" * 10)

    assert s3sync.upload_dir(s3, "b", src, "jobs/j1") == ["jobs/j1/brief.md", "jobs/j1/out/short_v1.mp4"]
    assert s3sync.upload_dir(s3, "b", src, "jobs/j1") == []                  # unchanged: nothing sent again
    (src / "brief.md").write_text("brief v2", encoding="utf-8")
    assert s3sync.upload_dir(s3, "b", src, "jobs/j1") == ["jobs/j1/brief.md"]

    assert len(s3sync.download_prefix(s3, "b", "jobs/j1", dst)) == 2
    assert (dst / "out" / "short_v1.mp4").read_bytes() == b"\x00" * 10
    assert s3sync.download_prefix(s3, "b", "jobs/j1", dst) == []             # already here
    assert s3sync.upload_dir(s3, "b", tmp_path / "missing", "jobs/j2") == []


def test_a_same_size_change_still_travels_both_ways(tmp_path: Path):
    """RESULT.json 'done' -> 'fail' keeps its size; the newer side must still win."""
    s3, job = FakeS3(), tmp_path / "job"
    s3.put("jobs/j1/RESULT.json", b'{"s":"done"}', bucket="b", at=1000.0)
    assert s3sync.download_prefix(s3, "b", "jobs/j1", job) == ["jobs/j1/RESULT.json"]
    assert s3sync.upload_dir(s3, "b", job, "jobs/j1") == []                  # just came down: not sent back

    s3.put("jobs/j1/RESULT.json", b'{"s":"fail"}', bucket="b", at=2000.0)    # the task rewrote it
    assert s3sync.download_prefix(s3, "b", "jobs/j1", job) == ["jobs/j1/RESULT.json"]
    assert (job / "RESULT.json").read_bytes() == b'{"s":"fail"}'

    (job / "RESULT.json").write_bytes(b'{"s":"redo"}')                       # edited here, newer than S3
    os.utime(job / "RESULT.json", (3000.0, 3000.0))
    assert s3sync.upload_dir(s3, "b", job, "jobs/j1") == ["jobs/j1/RESULT.json"]


def test_prefix_does_not_match_a_longer_job_id(tmp_path: Path):
    s3 = FakeS3()
    s3.put("jobs/j1/a.txt", b"a", bucket="b")
    s3.put("jobs/j10/b.txt", b"b", bucket="b")
    s3sync.download_prefix(s3, "b", "jobs/j1", tmp_path)
    assert [p.name for p in tmp_path.rglob("*") if p.is_file()] == ["a.txt"]


@pytest.mark.parametrize("key", ["jobs/j1/../../etc/passwd", "jobs/j1/a/../../../x", "jobs/j1/"])
def test_a_key_never_lands_outside_the_folder(tmp_path: Path, key: str):
    with pytest.raises(s3sync.SyncError):
        s3sync.local_path(tmp_path, "jobs/j1", key)


def test_a_bad_remote_key_stops_the_download(tmp_path: Path):
    s3 = FakeS3()
    s3.put("jobs/j1/../escape.txt", b"x", bucket="b")
    with pytest.raises(s3sync.SyncError):
        s3sync.download_prefix(s3, "b", "jobs/j1", tmp_path / "job")
    assert not (tmp_path / "escape.txt").exists()


def test_secrets_move_from_the_environment_into_private_files(tmp_path: Path):
    env = {"SECRET_CLAUDE_OAUTH_TOKEN": "tok-123", "SECRET_PIXABAY_API_KEY": "pix",
           "SECRET_DRIVE_SA_JSON": '{"type":"service_account"}', "OTHER": "x"}
    names = task.materialize_secrets(env, tmp_path)
    assert names == ["CLAUDE_CODE_OAUTH_TOKEN_FILE", "PIXABAY_API_KEY_FILE", "GOOGLE_SERVICE_ACCOUNT_FILE"]
    assert ("SECRET_CLAUDE_OAUTH_TOKEN" not in env and "SECRET_PIXABAY_API_KEY" not in env
            and "SECRET_DRIVE_SA_JSON" not in env)
    token = Path(env["CLAUDE_CODE_OAUTH_TOKEN_FILE"])
    assert token.read_text(encoding="utf-8") == "tok-123"
    drive_sa = Path(env["GOOGLE_SERVICE_ACCOUNT_FILE"])
    assert drive_sa.read_text(encoding="utf-8") == '{"type":"service_account"}'
    if os.name != "nt":                                                   # Windows has no POSIX modes
        assert stat.S_IMODE(token.stat().st_mode) == 0o600
        assert stat.S_IMODE(drive_sa.stat().st_mode) == 0o600
    assert env["OTHER"] == "x"


def test_secrets_default_to_a_new_private_temp_folder(monkeypatch, tmp_path: Path):
    """The task runs as a non-root user that cannot write under /run (first Fargate run, PermissionError)."""
    monkeypatch.setattr(task.tempfile, "tempdir", str(tmp_path))
    env = {"SECRET_CLAUDE_OAUTH_TOKEN": "tok"}
    task.materialize_secrets(env)
    folder = Path(env["CLAUDE_CODE_OAUTH_TOKEN_FILE"]).parent
    assert folder.parent == tmp_path and folder.name.startswith("studio-secrets-")
    if os.name != "nt":
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert task.materialize_secrets({}) == []                            # nothing to write: no folder made


def _settings(tmp_path: Path, bucket: str | None = "jobs-bucket") -> Settings:
    return Settings(_env_file=None, studio_root=tmp_path, jobs_bucket=bucket,
                    references_dir=tmp_path / "refs")


def _seed_job(s3: FakeS3, job_id: str = "20261130-explainer-abc123") -> str:
    s3.put(f"jobs/{job_id}/brief.md", b"# brief")
    s3.put(f"jobs/{job_id}/input/clip.mp4", b"\x01" * 8)
    s3.put("library/library.json", b"{}")
    s3.put("references/ref1/ref.mp4", b"\x02" * 4)
    return job_id


def test_task_runs_the_agent_and_sends_the_folder_back(tmp_path: Path):
    s3 = FakeS3()
    job_id = _seed_job(s3)
    seen = {}

    async def agent(settings, job: Path, *, echo=print):
        seen["brief"] = (job / "brief.md").read_text(encoding="utf-8")
        seen["refs"] = (settings.reference_library / "ref1" / "ref.mp4").is_file()
        (job / "RESULT.json").write_text(json.dumps({"status": "done"}), encoding="utf-8")
        (job / "run_summary.json").write_text(json.dumps({"ok": True}), encoding="utf-8")
        (settings.root / "library" / "pixabay_1.mp4").write_bytes(b"\x03" * 5)   # agent fetched new B-roll
        return {"ok": True}

    code = task.run(job_id, settings=_settings(tmp_path), s3=s3, agent=agent, echo=lambda m: None)
    assert code == 0
    assert seen == {"brief": "# brief", "refs": True}
    assert ("jobs-bucket", f"jobs/{job_id}/RESULT.json") in s3.objects
    assert "library/pixabay_1.mp4" in s3.uploads
    assert f"jobs/{job_id}/brief.md" not in s3.uploads                      # unchanged input is not sent back


def test_task_uploads_the_folder_even_when_the_agent_crashes(tmp_path: Path):
    s3 = FakeS3()
    job_id = _seed_job(s3)

    async def agent(settings, job: Path, *, echo=print):
        (job / "EDIT_LOG.md").write_text("half way", encoding="utf-8")
        raise RuntimeError("boom")

    assert task.run(job_id, settings=_settings(tmp_path), s3=s3, agent=agent, echo=lambda m: None) == 3
    assert ("jobs-bucket", f"jobs/{job_id}/EDIT_LOG.md") in s3.objects


def test_task_reports_a_failed_agent_run(tmp_path: Path):
    s3 = FakeS3()
    job_id = _seed_job(s3)

    async def agent(settings, job: Path, *, echo=print):
        return {"ok": False, "error": "limit"}

    assert task.run(job_id, settings=_settings(tmp_path), s3=s3, agent=agent, echo=lambda m: None) == 1


def _events(s3: FakeS3, job_id: str) -> list[dict]:
    raw = s3.objects[("jobs-bucket", f"jobs/{job_id}/events.jsonl")].decode("utf-8")
    return [json.loads(line) for line in raw.splitlines()]


def test_task_logs_its_steps_for_the_job_page(tmp_path: Path):
    s3 = FakeS3()
    job_id = _seed_job(s3)

    async def agent(settings, job: Path, *, echo=print):
        return {"ok": True}

    task.run(job_id, settings=_settings(tmp_path), s3=s3, agent=agent, echo=lambda m: None)
    texts = [e["text"] for e in _events(s3, job_id) if e["type"] == "task_step"]
    assert texts == ["task started, 2 job files downloaded",
                     "B-roll library and 1 reference files downloaded, starting the editor"]


def test_a_failed_reference_download_still_sends_the_folder_and_the_reason(tmp_path: Path, monkeypatch):
    s3 = FakeS3()
    job_id = _seed_job(s3)
    real = s3sync.download_prefix

    def refs_fail(s3_, bucket, prefix, folder):
        if prefix == "references":
            raise PermissionError("[Errno 13] Permission denied: '/srv/references'")
        return real(s3_, bucket, prefix, folder)
    monkeypatch.setattr(s3sync, "download_prefix", refs_fail)

    assert task.run(job_id, settings=_settings(tmp_path), s3=s3, agent=None, echo=lambda m: None) == 3
    errors = [e for e in _events(s3, job_id) if e["type"] == "run_error"]
    assert errors and "Permission denied: '/srv/references'" in errors[0]["error"]


def test_log_uploader_sends_only_when_the_file_grew(tmp_path: Path):
    s3, log = FakeS3(), tmp_path / "events.jsonl"
    up = task.LogUploader(s3, "jobs-bucket", log, "jobs/j1/events.jsonl", every=60)
    assert up.push() is False                                   # nothing written yet
    log.write_bytes(b"one\n")
    assert up.push() is True and up.push() is False             # unchanged: no second upload
    log.write_bytes(b"one\ntwo\n")
    assert up.push() is True
    assert s3.objects[("jobs-bucket", "jobs/j1/events.jsonl")] == b"one\ntwo\n"


def test_log_uploader_errors_never_stop_the_job(tmp_path: Path):
    class Broken(FakeS3):
        def upload_file(self, filename, bucket, key):
            raise ConnectionError("network down")
    log = tmp_path / "events.jsonl"
    log.write_text("one\n", encoding="utf-8")
    said: list[str] = []
    up = task.LogUploader(Broken(), "jobs-bucket", log, "k", every=60, echo=said.append)
    assert up.push() is False and up.push() is False
    assert len(said) == 1 and "network down" in said[0]          # reported once
    up.start()
    up.stop()
    assert not up.is_alive()


@pytest.mark.parametrize("job_id", ["../etc", "a/b", "", ".hidden", "x" * 200])
def test_task_refuses_a_bad_job_id(tmp_path: Path, job_id: str):
    assert task.run(job_id, settings=_settings(tmp_path), s3=FakeS3(), agent=None, echo=lambda m: None) == 2


def test_task_needs_a_bucket_and_a_brief(tmp_path: Path):
    quiet = {"agent": None, "echo": lambda m: None}
    assert task.run("j1", settings=_settings(tmp_path, bucket=None), s3=FakeS3(), **quiet) == 2
    assert task.run("j1", settings=_settings(tmp_path), s3=FakeS3(), **quiet) == 2      # nothing in S3
