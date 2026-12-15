"""Key a clip on AWS Lambda: frame ranges in parallel, joined back on the server (ADR-0011).

Used by `keyer.py run --target lambda` (or KEYER_TARGET=lambda), so the agent's command does not change.

  1. upload the clip to s3://$KEYER_BUCKET/jobs/<run>/src.mp4
  2. invoke $KEYER_LAMBDA_FUNCTION once per frame range (deploy/keyer-lambda/handler.py), in parallel
  3. download the VP9 + alpha chunks, join them with ffmpeg's concat demuxer (no re-encode), check the frame count
  4. delete the run's S3 objects (the bucket also expires jobs/ after 1 day, as a backstop)
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

DEFAULT_FUNCTION = "shorts-keyer"
DEFAULT_CHUNK_FRAMES = 120
DEFAULT_MAX_PARALLEL = 10


def plan_chunks(total: int, chunk_frames: int) -> list[tuple[int, int]]:
    """(start, count) ranges that cover frames [0, total) exactly once, in order."""
    if total <= 0 or chunk_frames <= 0:
        raise ValueError(f"need total > 0 and chunk_frames > 0, got {total} and {chunk_frames}")
    return [(start, min(chunk_frames, total - start)) for start in range(0, total, chunk_frames)]


def count_frames(path: Path) -> int:
    res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                          "stream=nb_read_packets", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True)
    return int(res.stdout.strip().split(",")[0])


def concat(chunks: list[Path], out: Path) -> None:
    """Join same-format WebM chunks without re-encoding (each chunk starts on a keyframe)."""
    listing = out.with_suffix(".concat.txt")
    listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in chunks), encoding="utf-8")
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                        "-c", "copy", str(out)], check=True)
    finally:
        listing.unlink(missing_ok=True)


def run_on_lambda(src: Path, out: Path, settings, *, function: str | None = None, bucket: str | None = None,
                  chunk_frames: int | None = None, max_parallel: int | None = None, log=print,
                  s3=None, lam=None) -> int:
    """Key src on Lambda into out. Returns the number of frames written. `s3`/`lam` are injectable for tests."""
    function = function or os.environ.get("KEYER_LAMBDA_FUNCTION") or DEFAULT_FUNCTION
    bucket = bucket or os.environ.get("KEYER_BUCKET")
    if not bucket:
        raise RuntimeError("KEYER_BUCKET is not set (the keyer Lambda's S3 bucket)")
    chunk_frames = chunk_frames or int(os.environ.get("KEYER_CHUNK_FRAMES") or DEFAULT_CHUNK_FRAMES)
    max_parallel = max_parallel or int(os.environ.get("KEYER_MAX_PARALLEL") or DEFAULT_MAX_PARALLEL)
    if s3 is None or lam is None:
        import boto3
        from botocore.config import Config
        s3 = s3 or boto3.client("s3")
        # One chunk can take minutes; never let the SDK retry a slow invoke into a second parallel run.
        lam = lam or boto3.client("lambda", config=Config(read_timeout=900, retries={"max_attempts": 1}))

    import keyer  # same folder; probed here so the Lambda package needs no ffprobe (size limit)
    w, h, rate = keyer.probe(src)
    total = count_frames(src)
    chunks = plan_chunks(total, chunk_frames)
    prefix = f"jobs/{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:8]}"
    t0 = time.monotonic()
    s3.upload_file(str(src), bucket, f"{prefix}/src.mp4")
    log(f"uploaded {src.name} ({total} frames) in {time.monotonic() - t0:.1f} s; {len(chunks)} chunks")

    def key_chunk(i: int, start: int, count: int) -> str:
        event = {"bucket": bucket, "src_key": f"{prefix}/src.mp4", "out_key": f"{prefix}/chunk_{i:04d}.webm",
                 "start": start, "count": count, "settings": asdict(settings), "width": w, "height": h,
                 "rate": rate}
        res = lam.invoke(FunctionName=function, InvocationType="RequestResponse",
                         Payload=json.dumps(event).encode("utf-8"))
        body = json.loads(res["Payload"].read() or b"{}")
        if res.get("FunctionError") or body.get("frames") != count:
            raise RuntimeError(f"chunk {i} (frames {start}+{count}) failed: {body}")
        return event["out_key"]

    try:
        with ThreadPoolExecutor(max_workers=max_parallel) as pool:
            keys = list(pool.map(lambda c: key_chunk(c[0], *c[1]), enumerate(chunks)))
        log(f"keyed {len(keys)} chunks on Lambda in {time.monotonic() - t0:.1f} s")
        with tempfile.TemporaryDirectory(prefix="keyer-") as tmp:
            parts = []
            for key in keys:
                part = Path(tmp) / Path(key).name
                s3.download_file(bucket, key, str(part))
                parts.append(part)
            concat(parts, out)
    finally:
        listed = s3.list_objects_v2(Bucket=bucket, Prefix=f"{prefix}/").get("Contents", [])
        if listed:
            s3.delete_objects(Bucket=bucket, Delete={"Objects": [{"Key": o["Key"]} for o in listed]})

    written = count_frames(out)
    if written != total:
        raise RuntimeError(f"joined key has {written} frames, the clip has {total}")
    log(f"keyed {written} frames in {time.monotonic() - t0:.1f} s on Lambda -> {out}")
    return written
