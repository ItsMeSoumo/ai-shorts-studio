"""Offline tests for keying on Lambda: chunk planning, exact frame ranges, and the whole flow with fake S3/Lambda."""
import io
import json
import shutil
import subprocess
from pathlib import Path

import keyer as ky
import keyer_lambda as kl
import numpy as np
import pytest

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")


def test_plan_chunks_cover_every_frame_once():
    assert kl.plan_chunks(250, 120) == [(0, 120), (120, 120), (240, 10)]
    assert kl.plan_chunks(120, 120) == [(0, 120)]
    for total, size in [(1, 120), (1712, 120), (1561, 100)]:
        frames = [f for start, count in kl.plan_chunks(total, size) for f in range(start, start + count)]
        assert frames == list(range(total))
    with pytest.raises(ValueError):
        kl.plan_chunks(0, 120)


def counter_clip(path: Path, frames: int = 45) -> None:
    """A 30 fps clip whose frame n is a flat grey of value 4 * n, so every frame can be identified."""
    raw = b"".join(bytes([4 * n]) * (32 * 32 * 3) for n in range(frames))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "32x32", "-r", "30",
                    "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", "-g", "15", str(path)],
                   input=raw, check=True)


def first_frame_grey(path: Path) -> int:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt",
                          "rgb24", "-"], capture_output=True, check=True).stdout
    return int(np.frombuffer(raw, np.uint8).reshape(32, 32, 3)[16, 16].mean())


@needs_ffmpeg
def test_frame_range_starts_on_the_exact_frame(tmp_path):
    src = tmp_path / "src.mp4"
    counter_clip(src)
    s = ky.KeySettings(crop=None, gr_opaque=None)   # grey is opaque and keeps its value
    for start in (0, 7, 15, 31):
        out = tmp_path / f"part{start}.webm"
        assert ky.run_video(src, out, s, workers=1, log=lambda *_: None, start=start, count=5) == 5
        assert abs(first_frame_grey(out) - 4 * start) <= 3, f"range at {start} began on the wrong frame"


class FakeS3:
    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def upload_file(self, path, bucket, key):
        self.objects[key] = Path(path).read_bytes()

    def download_file(self, bucket, key, path):
        Path(path).write_bytes(self.objects[key])

    def list_objects_v2(self, Bucket, Prefix):
        return {"Contents": [{"Key": k} for k in self.objects if k.startswith(Prefix)]}

    def delete_objects(self, Bucket, Delete):
        for o in Delete["Objects"]:
            self.objects.pop(o["Key"], None)


class FakeLambda:
    """Runs what deploy/keyer-lambda/handler.py runs, against the fake S3."""

    def __init__(self, s3: FakeS3, tmp: Path):
        self.s3, self.tmp, self.events = s3, tmp, []

    def invoke(self, FunctionName, InvocationType, Payload):
        event = json.loads(Payload)
        self.events.append(event)
        name = Path(event["out_key"]).stem          # unique per chunk: invokes run on parallel threads
        src = self.tmp / f"src-{name}.mp4"
        self.s3.download_file(event["bucket"], event["src_key"], src)
        out = self.tmp / f"{name}.webm"
        crop = event["settings"]["crop"]
        settings = {**event["settings"], "crop": tuple(crop) if crop else None}
        n = ky.run_video(src, out, ky.KeySettings(**settings), workers=1, log=lambda *_: None,
                         start=event["start"], count=event["count"])
        self.s3.upload_file(out, event["bucket"], event["out_key"])
        return {"Payload": io.BytesIO(json.dumps({"frames": self.frames_reported(event, n)}).encode())}

    def frames_reported(self, event: dict, n: int) -> int:
        return n


@needs_ffmpeg
def test_run_on_lambda_joins_every_frame_and_cleans_up(tmp_path):
    src = tmp_path / "src.mp4"
    counter_clip(src, frames=45)
    s3, out = FakeS3(), tmp_path / "key.webm"
    lam = FakeLambda(s3, tmp_path)
    n = kl.run_on_lambda(src, out, ky.KeySettings(crop=None), bucket="b", chunk_frames=20, max_parallel=3,
                         log=lambda *_: None, s3=s3, lam=lam)
    assert n == 45 and kl.count_frames(out) == 45
    assert [(e["start"], e["count"]) for e in sorted(lam.events, key=lambda e: e["start"])] == [(0, 20), (20, 20),
                                                                                                (40, 5)]
    assert all(e["width"] == 32 and e["rate"] == "30/1" for e in lam.events)
    assert s3.objects == {}, "the run's S3 objects must be deleted"


@needs_ffmpeg
def test_run_on_lambda_fails_loudly_when_a_chunk_comes_back_short(tmp_path):
    src = tmp_path / "src.mp4"
    counter_clip(src, frames=30)
    s3 = FakeS3()

    class ShortLambda(FakeLambda):
        def frames_reported(self, event, n):
            return 1 if event["start"] == 20 else n

    with pytest.raises(RuntimeError, match="chunk 1"):
        kl.run_on_lambda(src, tmp_path / "key.webm", ky.KeySettings(crop=None), bucket="b", chunk_frames=20,
                         log=lambda *_: None, s3=s3, lam=ShortLambda(s3, tmp_path))
    assert s3.objects == {}


def test_missing_bucket_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("KEYER_BUCKET", raising=False)
    with pytest.raises(RuntimeError, match="KEYER_BUCKET"):
        kl.run_on_lambda(tmp_path / "x.mp4", tmp_path / "y.webm", ky.KeySettings(), s3=object(), lam=object())


def test_lambda_target_imports_its_sibling_under_python_isolated_mode(tmp_path):
    """The agent runs `python -I tools/keyer.py run --target lambda`; -I drops the script folder from sys.path.
    It must reach run_on_lambda (here: the missing-bucket error), not fail with ModuleNotFoundError."""
    import os
    import sys
    env = {k: v for k, v in os.environ.items() if k != "KEYER_BUCKET"}
    res = subprocess.run([sys.executable, "-I", str(Path(ky.__file__).resolve()), "run", str(tmp_path / "x.mp4"),
                          str(tmp_path / "y.webm"), "--target", "lambda"], capture_output=True, text=True, env=env)
    assert "ModuleNotFoundError" not in res.stderr, res.stderr
    assert "KEYER_BUCKET" in res.stderr, res.stderr
