"""Ratio keyer for the presenter's green/teal backdrop (ADR-0010, training/05_mistakes_log.md #3).

One tested keyer instead of a new script per job. The agent tunes the settings, not the code.

  python -I tools/keyer.py test SRC OUT_DIR --at 9.5,46 [--settings key.json]
      -> OUT_DIR/key_<t>.png (cutout over navy) and alpha_<t>.png, full size, for the still checks
  python -I tools/keyer.py run SRC OUT.webm [--settings key.json] [--workers N]
      -> VP9 + alpha WebM at the source frame rate (what the HyperFrames composition plays)

Method, per frame:
  k = (g - max(r, b)) / (g + 8); alpha = 1 - clamp((k - lo) / (hi - lo))      (ratio key)
  alpha = max(alpha, green-minus-red test)        (keeps shadowed skin that the ratio alone would thin)
  box blur 2 px -> keep well-covered pixels -> feather   (drops specks under ~3 px, pulls the edge in ~1 px)
  despill: g' = min(g, max(r, b))
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, fields
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

NAVY = (11, 27, 58)
BATCH_PER_WORKER = 4   # frames in flight per worker; bounds memory to a few dozen MB


@dataclass(frozen=True)
class KeySettings:
    """Defaults are the values tuned on the first Lightsail job (backdrop k 0.09-0.24, shadow side blue-green)."""
    crop: tuple[int, int, int, int] | None = (190, 0, 1150, 720)   # x0, y0, x1, y1; None = full frame
    lo: float = 0.035          # k at or below this stays opaque (subject is <= 0)
    hi: float = 0.085          # k at or above this is fully clear (backdrop)
    gr_opaque: int | None = 24  # g - r at or below this is opaque (shadowed skin); None turns the test off
    gr_clear: int = 38         # g - r at or above this adds nothing (backdrop is >= 41 on the first clip)
    erode_blur: float = 2.0    # box blur radius before the erode threshold; 0 turns erode off
    erode_lo: int = 170        # blurred alpha below this -> 0
    erode_hi: int = 235        # blurred alpha above this -> 255
    feather: float = 1.2       # gaussian blur on the final edge; 0 turns it off

    def __post_init__(self) -> None:
        if not 0 <= self.lo < self.hi:
            raise ValueError(f"need 0 <= lo < hi, got lo={self.lo} hi={self.hi}")
        if self.gr_opaque is not None and not self.gr_opaque < self.gr_clear:
            raise ValueError(f"need gr_opaque < gr_clear, got {self.gr_opaque} and {self.gr_clear}")
        if not 0 <= self.erode_lo < self.erode_hi <= 255:
            raise ValueError("need 0 <= erode_lo < erode_hi <= 255")
        if self.crop is not None:
            x0, y0, x1, y1 = self.crop
            if not (0 <= x0 < x1 and 0 <= y0 < y1):
                raise ValueError(f"bad crop {self.crop}")

    @classmethod
    def load(cls, path: Path | None) -> KeySettings:
        if path is None:
            return cls()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"unknown key settings: {sorted(unknown)}")
        if data.get("crop") is not None:
            data["crop"] = tuple(int(v) for v in data["crop"])
        return cls(**data)


def _erode_lut(s: KeySettings) -> list[int]:
    span = s.erode_hi - s.erode_lo
    return [0 if v < s.erode_lo else 255 if v > s.erode_hi else int((v - s.erode_lo) * 255 / span)
            for v in range(256)]


def key_frame(rgb: np.ndarray, s: KeySettings) -> np.ndarray:
    """RGB uint8 (h, w, 3) -> RGBA uint8 (h', w', 4), cropped by s.crop."""
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("expected an RGB uint8 array of shape (h, w, 3)")
    if s.crop is not None:
        x0, y0, x1, y1 = s.crop
        if x1 > rgb.shape[1] or y1 > rgb.shape[0]:
            raise ValueError(f"crop {s.crop} is outside the {rgb.shape[1]}x{rgb.shape[0]} frame")
        rgb = rgb[y0:y1, x0:x1]
    r = rgb[..., 0].astype(np.float32)
    g = rgb[..., 1].astype(np.float32)
    b = rgb[..., 2].astype(np.float32)
    m = np.maximum(r, b)

    k = (g - m) / (g + 8.0)
    alpha = np.clip(1.0 - (k - s.lo) / (s.hi - s.lo), 0.0, 1.0)
    if s.gr_opaque is not None:
        gr = g - r
        alpha_gr = np.clip(1.0 - (gr - s.gr_opaque) / (s.gr_clear - s.gr_opaque), 0.0, 1.0)
        alpha = np.maximum(alpha, alpha_gr)

    a = Image.fromarray((alpha * 255.0).astype(np.uint8), "L")
    if s.erode_blur > 0:
        a = a.filter(ImageFilter.BoxBlur(s.erode_blur)).point(_erode_lut(s))
    if s.feather > 0:
        a = a.filter(ImageFilter.GaussianBlur(s.feather))

    out = np.empty(rgb.shape[:2] + (4,), dtype=np.uint8)
    out[..., 0] = rgb[..., 0]
    out[..., 1] = np.minimum(rgb[..., 1], m.astype(np.uint8))
    out[..., 2] = rgb[..., 2]
    out[..., 3] = np.asarray(a)
    return out


def probe(src: Path) -> tuple[int, int, str]:
    """Width, height and frame rate (as ffmpeg's r_frame_rate string) of the first video stream."""
    res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate", "-of", "json", str(src)],
                         capture_output=True, text=True, check=True)
    st = json.loads(res.stdout)["streams"][0]
    return int(st["width"]), int(st["height"]), st["r_frame_rate"]


def _read_frame_at(src: Path, t: str, w: int, h: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", t, "-i", str(src), "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    if len(raw) != w * h * 3:
        raise ValueError(f"no frame at {t} s")
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3)


def run_test(src: Path, out_dir: Path, times: list[str], s: KeySettings) -> list[Path]:
    w, h, _ = probe(src)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for t in times:
        rgba = key_frame(_read_frame_at(src, t, w, h), s)
        cut = Image.fromarray(rgba, "RGBA")
        bg = Image.new("RGBA", cut.size, NAVY + (255,))
        bg.alpha_composite(cut)
        p = out_dir / f"key_{t}.png"
        bg.convert("RGB").save(p)
        cut.getchannel("A").save(out_dir / f"alpha_{t}.png")
        written.append(p)
    return written


# Worker state for the process pool (set once per worker, not pickled per frame).
_W: dict = {}


def _init_worker(s: KeySettings, w: int, h: int) -> None:
    _W.update(s=s, w=w, h=h)


def _key_bytes(buf: bytes) -> bytes:
    rgb = np.frombuffer(buf, np.uint8).reshape(_W["h"], _W["w"], 3)
    return key_frame(rgb, _W["s"]).tobytes()


def fps_of(rate: str) -> float:
    """ffmpeg's r_frame_rate ("30/1", "30000/1001") as a number."""
    num, _, den = rate.partition("/")
    return float(num) / float(den or 1)


def run_video(src: Path, out: Path, s: KeySettings, workers: int, log=print, start: int = 0,
              count: int | None = None) -> int:
    """Key frames [start, start + count) of src (all frames by default) into a VP9 + alpha WebM.
    Returns the number of frames written. Ranges assume a constant frame rate (the presenter clips are 30 fps CFR)."""
    w, h, rate = probe(src)
    if s.crop is not None and (s.crop[2] > w or s.crop[3] > h):
        raise ValueError(f"crop {s.crop} is outside the {w}x{h} source")
    ow, oh = (s.crop[2] - s.crop[0], s.crop[3] - s.crop[1]) if s.crop else (w, h)
    frame_bytes = w * h * 3

    seek = ["-ss", f"{(start - 0.5) / fps_of(rate):.6f}"] if start > 0 else []   # half a frame early: exact frame
    limit = ["-frames:v", str(count)] if count is not None else []
    dec = subprocess.Popen(["ffmpeg", "-v", "error", *seek, "-i", str(src), *limit, "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{ow}x{oh}",
                            "-r", rate, "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0",
                            "-crf", "24", "-deadline", "realtime", "-cpu-used", "7", "-row-mt", "1", "-g", "30",
                            "-auto-alt-ref", "0", str(out)], stdin=subprocess.PIPE)

    def frames():
        while True:
            buf = dec.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                return
            yield buf

    n, t0 = 0, time.monotonic()

    def write(rgba: bytes) -> None:
        nonlocal n
        enc.stdin.write(rgba)
        n += 1
        if n % 200 == 0:
            log(f"{n} frames, {n / (time.monotonic() - t0):.1f} fps")

    try:
        if workers <= 1:
            _init_worker(s, w, h)
            for buf in frames():
                write(_key_bytes(buf))
        else:
            # Bounded batches, not Pool.imap: imap reads the whole input ahead of slow workers, which filled the
            # 2 GB pilot's RAM and swap (~4 MB of raw RGB + RGBA per 720p frame).
            batch_size = workers * BATCH_PER_WORKER
            with Pool(workers, initializer=_init_worker, initargs=(s, w, h)) as pool:
                it = frames()
                while batch := list(itertools.islice(it, batch_size)):
                    for rgba in pool.map(_key_bytes, batch):
                        write(rgba)
    finally:
        enc.stdin.close()
        enc.wait()
        dec.wait()
    if enc.returncode != 0 or dec.returncode != 0:
        raise RuntimeError(f"ffmpeg failed (decode {dec.returncode}, encode {enc.returncode})")
    secs = time.monotonic() - t0
    log(f"keyed {n} frames in {secs:.1f} s ({n / secs if secs else 0:.1f} fps) -> {out}")
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Ratio keyer for the presenter's green backdrop (ADR-0010).")
    sub = p.add_subparsers(dest="mode", required=True)
    t = sub.add_parser("test", help="key single frames to PNG for the still checks")
    t.add_argument("src", type=Path)
    t.add_argument("out_dir", type=Path)
    t.add_argument("--at", required=True, help="comma-separated times in seconds, e.g. 9.5,46")
    r = sub.add_parser("run", help="key the whole clip to VP9 + alpha WebM")
    r.add_argument("src", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    r.add_argument("--target", choices=["local", "lambda"], default=os.environ.get("KEYER_TARGET") or "local",
                   help="lambda: key frame ranges in parallel on AWS Lambda (ADR-0011); default from KEYER_TARGET")
    for sp in (t, r):
        sp.add_argument("--settings", type=Path, help="JSON with any KeySettings fields; the rest use defaults")
    sub.add_parser("defaults", help="print the default settings as JSON")
    a = p.parse_args(argv)

    if a.mode == "defaults":
        print(json.dumps(asdict(KeySettings()), indent=2))
        return 0
    s = KeySettings.load(a.settings)
    if a.mode == "test":
        for path in run_test(a.src, a.out_dir, a.at.split(","), s):
            print("wrote", path)
        return 0
    if a.target == "lambda":
        # The agent runs tools with `python -I`, which leaves this folder off sys.path, so add it for the sibling.
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        import keyer_lambda  # boto3 is needed only for this path
        keyer_lambda.run_on_lambda(a.src, a.out, s)
        return 0
    run_video(a.src, a.out, s, max(1, a.workers))
    return 0


if __name__ == "__main__":
    sys.exit(main())
