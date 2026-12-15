"""AWS Lambda handler: key one frame range of a clip with tools/keyer.py (ADR-0011).

Event (from tools/keyer_lambda.py):
  {"bucket", "src_key", "out_key", "start", "count", "settings": {KeySettings fields}}
Returns {"frames": <frames written>, "seconds": <wall time>}.

The package (deploy/keyer-lambda/build.sh) holds keyer.py, numpy, Pillow and static ffmpeg/ffprobe in bin/.
Lambda has no /dev/shm, so multiprocessing pools do not work here: each invocation keys with one process and the
server runs many invocations in parallel instead.
"""
import os
import time
from pathlib import Path

os.environ["PATH"] = f"{Path(__file__).parent / 'bin'}:{os.environ.get('PATH', '')}"

import boto3  # noqa: E402  (PATH must point at the bundled ffmpeg first)
import keyer  # noqa: E402

s3 = boto3.client("s3")
TMP = Path("/tmp")
_cached_src: dict[str, Path] = {}   # warm containers reuse the clip they already downloaded


def _source(bucket: str, key: str) -> Path:
    cache_key = f"{bucket}/{key}"
    if cache_key not in _cached_src or not _cached_src[cache_key].is_file():
        for old in _cached_src.values():
            old.unlink(missing_ok=True)
        _cached_src.clear()
        path = TMP / "src.mp4"
        s3.download_file(bucket, key, str(path))
        _cached_src[cache_key] = path
    return _cached_src[cache_key]


def handler(event, context):
    t0 = time.monotonic()
    settings = dict(event.get("settings") or {})
    if settings.get("crop") is not None:
        settings["crop"] = tuple(int(v) for v in settings["crop"])
    s = keyer.KeySettings(**settings)
    src = _source(event["bucket"], event["src_key"])
    # The server probed the clip; the package carries ffmpeg only (no ffprobe) to stay under the 250 MB limit.
    dims = (int(event["width"]), int(event["height"]), str(event["rate"]))
    keyer.probe = lambda _src: dims
    out = TMP / "chunk.webm"
    n = keyer.run_video(src, out, s, workers=1, log=lambda *_: None, start=int(event["start"]),
                        count=int(event["count"]))
    s3.upload_file(str(out), event["bucket"], event["out_key"])
    out.unlink(missing_ok=True)
    return {"frames": n, "seconds": round(time.monotonic() - t0, 2)}
