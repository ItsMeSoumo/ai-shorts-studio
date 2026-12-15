"""Measure a reference video for style training (ADR-0017). Numbers only; the analyst agent interprets them.

    python -I tools/reference_study.py run REF.mp4 OUT_DIR
        -> OUT_DIR/measurements.json, OUT_DIR/contact_sheet.jpg (1 frame per second, row-major from 0 s),
           OUT_DIR/shots/shot_NN.jpg (the middle frame of each shot)
    python -I tools/reference_study.py text REF.mp4 --at 12.4 [--box x,y,w,h] [--mode light|dark|accent] [--thr 60]
        -> ink box, line heights and colours of the text in a region, in 1080-wide pixels
    python -I tools/reference_study.py camera REF.mp4 --from 3.0 --to 6.0 [--fps 10]
        -> scale and pan of the picture over the range (push-in, pull-out, drift)
    python -I tools/reference_study.py shares OUT_DIR/measurements.json OUT_DIR/layout.json
        -> share of the runtime per layout and with the speaker visible, from the agent's per-shot labels
           (layout.json: [{"shot": 0, "layout": "broll", "speaker_visible": false}, ...]; layouts in LAYOUTS)

What `run` measures:
  probe        size, fps, duration, orientation
  shots        hard cuts from ffmpeg scene detection; shot lengths, average, longest, cuts per second
  per_second   mean luminance, saturation and the 3 dominant colours of each second
  audio        integrated loudness, range and true peak (EBU R128); the quiet bed under the voice (music estimate);
               high-frequency bursts at cuts (whoosh candidates)
Layout (speaker, B-roll, graphic, split) and fonts are judged by the agent from the contact sheet and shot stills.
Needs ffmpeg and ffprobe on PATH, numpy and Pillow; the camera command also needs opencv-python-headless.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

SCENE_THRESHOLD = 0.22      # the editor's measured threshold on the marketing reference (2026-11-30)
SOFT_THRESHOLD = 0.10       # second pass inside long shots (the editor found a cut at 27.53 s only at 0.1)
LONG_SHOT = 4.0
STILL_TOLERANCE = 0.01      # camera: a total zoom within 1 % counts as none
SAMPLE_RATE = 16000
SHEET_COLS = 8
SHEET_W = 180


def _hex(rgb) -> str:
    r, g, b = (int(c) for c in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, check=True, **kw)


def probe(video: Path) -> dict:
    out = _run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate",
                "-show_entries", "format=duration", "-of", "json", str(video)], text=True).stdout
    data = json.loads(out)
    v = next(s for s in data["streams"] if s.get("codec_type") == "video")
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    w, h = int(v["width"]), int(v["height"])
    duration = round(float(data["format"]["duration"]), 3)
    return {"width": w, "height": h, "fps": round(num / den, 3), "duration": duration,
            "orientation": "portrait" if h > w else "landscape" if w > h else "square",
            "has_audio": any(s.get("codec_type") == "audio" for s in data["streams"])}


# ---------- shots ----------
def detect_cuts(video: Path, threshold: float = SCENE_THRESHOLD) -> list[float]:
    """Times of hard cuts (ffmpeg scene score above the threshold)."""
    err = _run(["ffmpeg", "-hide_banner", "-i", str(video), "-an", "-vf",
                f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"], text=True).stderr
    return [round(float(t), 3) for t in re.findall(r"pts_time:([0-9.]+)", err)]


def shots_from_cuts(cuts: list[float], duration: float, *, min_gap: float = 0.2) -> dict:
    """Shot list and stats. Cuts closer than min_gap to the previous one (flashes) are merged."""
    edges = [0.0]
    for c in sorted(cuts):
        if 0 < c < duration and c - edges[-1] >= min_gap:
            edges.append(c)
    edges.append(duration)
    shots = [{"start": round(a, 3), "end": round(b, 3), "length": round(b - a, 3)}
             for a, b in zip(edges, edges[1:], strict=False)]
    lengths = [s["length"] for s in shots]
    return {"count": len(shots), "cuts": len(shots) - 1, "average": round(float(np.mean(lengths)), 3),
            "median": round(float(np.median(lengths)), 3), "longest": round(max(lengths), 3),
            "shortest": round(min(lengths), 3), "cuts_per_second": round((len(shots) - 1) / duration, 3),
            "shots": shots}


# ---------- frames ----------
def frames_at(video: Path, times: list[float], width: int) -> list[np.ndarray]:
    """RGB frames (uint8, width x proportional height) at the given times."""
    out = []
    for t in times:
        raw = _run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                    "-vf", f"scale={width}:-2", "-f", "image2pipe", "-vcodec", "png", "-"]).stdout
        out.append(np.asarray(Image.open(BytesIO(raw)).convert("RGB")))
    return out


def per_second_frames(video: Path, width: int, duration: float) -> list[np.ndarray]:
    """One small RGB frame per second (at 0.5 s, 1.5 s, ...) in one ffmpeg pass."""
    info = probe(video)
    height = int(round(info["height"] * width / info["width"] / 2) * 2)
    raw = _run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(video), "-vf", f"fps=1,scale={width}:{height}",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]).stdout
    n = len(raw) // (width * height * 3)
    arr = np.frombuffer(raw[: n * width * height * 3], np.uint8).reshape(n, height, width, 3)
    return [arr[i] for i in range(min(n, int(np.ceil(duration))))]


def frame_signals(rgb: np.ndarray, colours: int = 3) -> dict:
    """Mean luminance and saturation (0-255) and the dominant colours (hex, share) of one frame."""
    f = rgb.astype(np.float32)
    lum = 0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2]
    sat = f.max(axis=2) - f.min(axis=2)
    q = (rgb // 32).reshape(-1, 3)                       # 8 levels per channel
    keys, counts = np.unique(q, axis=0, return_counts=True)
    order = np.argsort(counts)[::-1][:colours]
    dom = [{"hex": _hex(int(c) * 32 + 16 for c in keys[i]),
            "share": round(float(counts[i] / q.shape[0]), 3)} for i in order]
    return {"luma": round(float(lum.mean()), 1), "saturation": round(float(sat.mean()), 1), "colours": dom}


def contact_sheet(frames: list[np.ndarray], out: Path, cols: int = SHEET_COLS, cell_w: int = SHEET_W) -> dict:
    if not frames:
        return {"file": None, "cells": 0}
    h0, w0 = frames[0].shape[:2]
    cell_h = int(round(h0 * cell_w / w0))
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(Image.fromarray(f).resize((cell_w, cell_h)), ((i % cols) * cell_w, (i // cols) * cell_h))
    sheet.save(out, quality=85)
    return {"file": out.name, "cells": len(frames), "cols": cols,
            "cell_seconds": "cell i = second i (frame at i+0.5 s)"}


# ---------- text (ported from the editor's tink.py) ----------
def text_probe(rgb: np.ndarray, box: tuple[int, int, int, int] | None = None, mode: str = "light",
               thr: float = 60.0) -> dict:
    """Ink inside a region: bounding box, line heights and colours, scaled to a 1080-wide frame.

    mode: light = ink brighter than the region's border, dark = darker, accent = saturated pixels."""
    H, W = rgb.shape[:2]
    x, y, w, h = box or (0, 0, W, H)
    r = rgb[y:y + h, x:x + w].astype(np.int16)
    border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
    bg = np.median(border, axis=0)
    lum, bgl = r.mean(axis=2), bg.mean()
    if mode == "light":
        m = lum > bgl + thr
    elif mode == "dark":
        m = lum < bgl - thr
    else:
        m = (r.max(axis=2) - r.min(axis=2)) > thr
    s = 1080 / W
    if not m.any():
        return {"found": False, "scale_to_1080": round(s, 3), "bg_hex": _hex(bg)}
    ys, xs = np.nonzero(m)
    lines, start = [], None
    for i, on in enumerate(list(m.any(axis=1)) + [False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            if i - start >= 2:
                lines.append(round((i - start) * s))
            start = None
    ink = np.median(r[m], axis=0)
    return {"found": True, "scale_to_1080": round(s, 3), "bg_hex": _hex(bg),
            "ink_hex": _hex(ink),
            "box_1080": [round((x + xs.min()) * s), round((y + ys.min()) * s),
                         round((xs.max() - xs.min() + 1) * s), round((ys.max() - ys.min() + 1) * s)],
            "line_heights_1080": lines, "ink_share": round(float(m.mean()), 4)}


# ---------- camera (the editor's camscale.py method: ORB features + RANSAC similarity, frame to frame) ----------
def step_motion(a: np.ndarray, b: np.ndarray, min_matches: int = 20) -> tuple[float, float, float] | None:
    """Zoom and shift (dx, dy in pixels) that map grey uint8 frame a onto b, or None when it cannot be measured
    (too few features or matches: a flat frame, a cut, heavy motion blur)."""
    import cv2  # opencv-python-headless (Apache-2.0); only the camera measurement needs it

    orb = cv2.ORB_create(1500)
    k1, d1 = orb.detectAndCompute(a, None)
    k2, d2 = orb.detectAndCompute(b, None)
    if d1 is None or d2 is None or len(k1) < min_matches or len(k2) < min_matches:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
    if len(m) < min_matches:
        return None
    p1 = np.float32([k1[x.queryIdx].pt for x in m])
    p2 = np.float32([k2[x.trainIdx].pt for x in m])
    M, inliers = cv2.estimateAffinePartial2D(p1, p2, ransacReprojThreshold=2.0)
    if M is None or inliers is None or int(inliers.sum()) < min_matches // 2:
        return None
    return float(np.hypot(M[0, 0], M[1, 0])), float(M[0, 2]), float(M[1, 2])


def camera_move(frames: list[np.ndarray], fps: float) -> dict:
    """Zoom and pan over a range of grey uint8 frames, chained frame to frame.

    kind is "unclear" when more than a quarter of the steps could not be measured."""
    if len(frames) < 2:
        return {"frames": len(frames)}
    scale, dx, dy, unsure = 1.0, 0.0, 0.0, 0
    for a, b in zip(frames, frames[1:], strict=False):
        r = step_motion(a, b)
        if r is None:
            unsure += 1
            continue
        s, sx, sy = r
        scale, dx, dy = scale * s, dx + sx, dy + sy
    steps, W = len(frames) - 1, frames[0].shape[1]
    secs = steps / fps
    if unsure > steps / 4:
        kind = "unclear"
    elif scale > 1 + STILL_TOLERANCE:
        kind = "push in"
    elif scale < 1 - STILL_TOLERANCE:
        kind = "pull out"
    else:
        kind = "drift" if abs(dx) + abs(dy) > W * 0.02 else "static"
    return {"frames": len(frames), "seconds": round(secs, 3), "scale": round(scale, 4),
            "zoom_percent_per_second": round((scale - 1) * 100 / secs, 2) if secs else 0.0,
            "pan_px_1080": [round(dx * 1080 / W), round(dy * 1080 / W)], "unsure_steps": unsure, "kind": kind,
            "note": "motion of the matched features: on a plain background they sit on the speaker, so a lean "
                    "towards the camera reads like a push in; check the stills"}


def frames_range(video: Path, a: float, b: float, fps: float, width: int = 360) -> list[np.ndarray]:
    info = probe(video)
    height = int(round(info["height"] * width / info["width"] / 2) * 2)
    raw = _run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", str(video), "-t", f"{b - a:.3f}",
                "-vf", f"fps={fps},scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "gray", "-"]).stdout
    n = len(raw) // (width * height)
    arr = np.frombuffer(raw[: n * width * height], np.uint8).reshape(n, height, width)
    return [arr[i].copy() for i in range(n)]


# ---------- audio ----------
def loudness(video: Path) -> dict:
    err = _run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "loudnorm=print_format=json",
                "-f", "null", "-"], text=True).stderr
    data = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    return {"integrated_lufs": float(data["input_i"]), "range_lu": float(data["input_lra"]),
            "true_peak_dbtp": float(data["input_tp"])}


def load_mono(video: Path, highpass: float | None = None) -> np.ndarray:
    af = ["-af", f"highpass=f={highpass}"] if highpass else []
    raw = _run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", *af, "-ac", "1", "-ar", str(SAMPLE_RATE),
                "-f", "f32le", "-"]).stdout
    return np.frombuffer(raw, np.float32)


def window_db(x: np.ndarray, win: float = 0.1) -> np.ndarray:
    n = int(SAMPLE_RATE * win)
    k = len(x) // n
    if k == 0:
        return np.array([-120.0])
    rms = np.sqrt(np.mean(x[: k * n].reshape(k, n) ** 2, axis=1))
    return 20 * np.log10(np.maximum(rms, 1e-6))


def bed_under_voice(db: np.ndarray) -> dict:
    """Speech level (median of loud windows) vs the quiet bed (quietest quarter, above digital silence)."""
    live = db[db > -70]
    if live.size < 8:
        return {"voice_dbfs": None, "bed_dbfs": None, "bed_under_voice_db": None}
    voice = float(np.median(live[live >= np.percentile(live, 50)]))
    bed = float(np.median(live[live <= np.percentile(live, 25)]))
    return {"voice_dbfs": round(voice, 1), "bed_dbfs": round(bed, 1), "bed_under_voice_db": round(voice - bed, 1)}


def bursts_at_cuts(hf_db: np.ndarray, cuts: list[float], win: float = 0.1, around: float = 0.15,
                   rise_db: float = 6.0) -> dict:
    """Cuts with a high-frequency burst (a whoosh candidate) at least rise_db above the median."""
    med = float(np.median(hf_db))
    hits = []
    for c in cuts:
        i0, i1 = max(0, int((c - around) / win)), min(len(hf_db), int((c + around) / win) + 1)
        if i1 > i0 and float(hf_db[i0:i1].max()) - med >= rise_db:
            hits.append(c)
    return {"cuts": len(cuts), "cuts_with_burst": len(hits), "times": hits,
            "note": "candidates only: sibilant speech also makes high-frequency bursts; a person must listen"}


# ---------- layout shares (from the agent's labels: the tool does the arithmetic, not the agent) ----------
LAYOUTS = ("speaker", "speaker_text", "split", "broll", "graphic", "end_card")


def layout_shares(shots: list[dict], labels: list[dict]) -> dict:
    """Seconds and share of the runtime per layout and with the speaker visible. Every shot needs one label."""
    by_shot = {int(lab["shot"]): lab for lab in labels}
    missing = [i for i in range(len(shots)) if i not in by_shot]
    if missing:
        raise ValueError(f"no label for shots {missing}")
    bad = sorted({lab["layout"] for lab in labels} - set(LAYOUTS))
    if bad:
        raise ValueError(f"unknown layouts {bad}; use {list(LAYOUTS)}")
    total = sum(s["length"] for s in shots)
    seconds = {k: 0.0 for k in LAYOUTS}
    speaker = 0.0
    for i, s in enumerate(shots):
        seconds[by_shot[i]["layout"]] += s["length"]
        speaker += s["length"] if by_shot[i].get("speaker_visible") else 0.0
    changes = [shots[i]["start"] for i in range(1, len(shots))]
    return {"total_seconds": round(total, 3),
            "seconds": {k: round(v, 3) for k, v in seconds.items()},
            "share_percent": {k: round(100 * v / total, 1) for k, v in seconds.items()},
            "speaker_visible_percent": round(100 * speaker / total, 1),
            "visual_changes": len(changes),
            "longest_without_change": max(s["length"] for s in shots)}


# ---------- run ----------
def run(video: Path, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    info = probe(video)
    cuts = detect_cuts(video)
    first = shots_from_cuts(cuts, info["duration"])
    if any(s["length"] > LONG_SHOT for s in first["shots"]):    # a soft cut hides inside: look again, gentler
        soft = detect_cuts(video, SOFT_THRESHOLD)
        long_spans = [(s["start"], s["end"]) for s in first["shots"] if s["length"] > LONG_SHOT]
        cuts += [c for c in soft if any(a + 0.5 < c < b - 0.5 for a, b in long_spans)]
    shots = shots_from_cuts(cuts, info["duration"])
    small = per_second_frames(video, 96, info["duration"])
    sheet_frames = per_second_frames(video, SHEET_W, info["duration"])
    sheet = contact_sheet(sheet_frames, out / "contact_sheet.jpg")
    (out / "shots").mkdir(exist_ok=True)
    mids = [round((s["start"] + s["end"]) / 2, 3) for s in shots["shots"]]
    for i, f in enumerate(frames_at(video, mids, 540)):
        Image.fromarray(f).save(out / "shots" / f"shot_{i:02d}.jpg", quality=88)
        shots["shots"][i]["still"] = f"shots/shot_{i:02d}.jpg"
    audio: dict = {"present": info["has_audio"]}
    if info["has_audio"]:
        audio.update(loudness(video))
        audio.update(bed_under_voice(window_db(load_mono(video))))
        audio["whoosh_candidates"] = bursts_at_cuts(window_db(load_mono(video, highpass=4000)),
                                                    [s["start"] for s in shots["shots"][1:]])
    result = {"tool": "reference_study", "video": video.name, "probe": info, "shots": shots,
              "per_second": [{"t": i, **frame_signals(f)} for i, f in enumerate(small)],
              "contact_sheet": sheet, "audio": audio}
    (out / "measurements.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("video", type=Path)
    r.add_argument("out", type=Path)
    t = sub.add_parser("text")
    t.add_argument("video", type=Path)
    t.add_argument("--at", type=float, required=True)
    t.add_argument("--box", help="x,y,w,h in source pixels (default: whole frame)")
    t.add_argument("--mode", default="light", choices=["light", "dark", "accent"])
    t.add_argument("--thr", type=float, default=60.0)
    c = sub.add_parser("camera")
    c.add_argument("video", type=Path)
    c.add_argument("--from", dest="a", type=float, required=True)
    c.add_argument("--to", dest="b", type=float, required=True)
    c.add_argument("--fps", type=float, default=10.0)
    sh = sub.add_parser("shares")
    sh.add_argument("measurements", type=Path)
    sh.add_argument("layout", type=Path)
    args = p.parse_args(argv)
    if args.cmd == "run":
        res = run(args.video, args.out)
        s = res["shots"]
        print(f"{res['probe']['width']}x{res['probe']['height']} {res['probe']['duration']} s: {s['count']} shots, "
              f"average {s['average']} s, longest {s['longest']} s -> {args.out / 'measurements.json'}")
    elif args.cmd == "text":
        info = probe(args.video)
        rgb = frames_at(args.video, [args.at], info["width"])[0]
        box = tuple(int(v) for v in args.box.split(",")) if args.box else None
        print(json.dumps({"t": args.at, **text_probe(rgb, box, args.mode, args.thr)}))
    elif args.cmd == "shares":
        shots = json.loads(args.measurements.read_text(encoding="utf-8"))["shots"]["shots"]
        res = layout_shares(shots, json.loads(args.layout.read_text(encoding="utf-8")))
        (args.layout.parent / "shares.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(json.dumps(res))
    else:
        print(json.dumps({"from": args.a, "to": args.b, **camera_move(frames_range(args.video, args.a, args.b,
                                                                                    args.fps), args.fps)}))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
