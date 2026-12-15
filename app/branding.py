"""Brand stamp on every finished short of a workspace (ADR-0031): its logo in the bottom-right corner for the whole
short, then its outro at the end. Done by the worker with ffmpeg after the editor, never by the editor itself, so it
is the same on every short and costs no Claude.

A workspace has a stamp when `assets/brand/<workspace>/logo.png` and/or `outro.mp4` exist. The editor's own file
(`out/short_vN.mp4`) is never changed: fixes and revisions keep working from it. The stamped copy is
`out/short_vN_branded.mp4`, which the player, the preview and the download pick (it sorts last and is newest).

    python -m app.branding <workspace> /srv/studio/jobs/<job-id> [...]   # stamp shorts made before this existed
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "brand"
SUFFIX = "_branded"
PREVIEW = "preview.mp4"
W, H, FPS = 1080, 1920, 30
LOGO_W = 260                # px on the 1080-wide frame
MARGIN_X, MARGIN_Y = 40, 48  # from the right and bottom edges


def assets(workspace: str | None, base: Path = ASSETS) -> tuple[Path | None, Path | None]:
    d = base / (workspace or "personal")
    logo, outro = d / "logo.png", d / "outro.mp4"
    return (logo if logo.is_file() else None), (outro if outro.is_file() else None)


def editor_video(job: Path) -> Path | None:
    """The newest short the editor delivered (out/short_vN.mp4), never a stamped copy or the preview."""
    vids = [p for p in (job / "out").glob("*.mp4") if p.name != PREVIEW and not p.stem.endswith(SUFFIX)
            and not p.name.endswith(".tmp.mp4")]
    return max(vids, key=lambda p: p.stat().st_mtime) if vids else None


def has_audio(video: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True, timeout=60).stdout
    return bool(json.loads(out or "{}").get("streams"))


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True, timeout=60).stdout
    return float(out.strip())


def ffmpeg_args(src: Path, logo: Path | None, outro: Path | None, dest: Path, src_audio: bool) -> list[str]:
    args = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
    inputs = 1
    if logo:
        args += ["-loop", "1", "-i", str(logo)]
        logo_in, inputs = inputs, inputs + 1
    if outro:
        args += ["-i", str(outro)]
        outro_in = inputs
    norm_v = f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,fps={FPS},setsar=1"
    norm_a = "aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo"
    f = [f"[0:v]{norm_v}[base]"]
    if logo:
        f.append(f"[{logo_in}:v]scale={LOGO_W}:-1:flags=lanczos,format=rgba[lg]")
        f.append(f"[base][lg]overlay=W-w-{MARGIN_X}:H-h-{MARGIN_Y}:shortest=1,format=yuv420p[main]")
    else:
        f.append("[base]format=yuv420p[main]")
    if src_audio:
        f.append(f"[0:a]{norm_a}[ma]")
    else:   # a silent track as long as the short, so the outro's sound lines up after it
        f.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={duration(src):.3f},{norm_a}[ma]")
    if outro:
        f.append(f"[{outro_in}:v]{norm_v},format=yuv420p[ov]")
        f.append(f"[{outro_in}:a]{norm_a}[oa]")
        f.append("[main][ma][ov][oa]concat=n=2:v=1:a=1[v][a]")
        vmap, amap = "[v]", "[a]"
    else:
        vmap, amap = "[main]", "[ma]"
    args += ["-filter_complex", ";".join(f), "-map", vmap, "-map", amap]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dest)]
    return args


def apply(job: Path, workspace: str | None, base: Path = ASSETS, force: bool = False) -> Path | None:
    """Write out/<short>_branded.mp4; None without a stamp or a short. Raises on ffmpeg errors."""
    logo, outro = assets(workspace, base)
    src = editor_video(job)
    if src is None or (logo is None and outro is None):
        return None
    dest = src.with_name(src.stem + SUFFIX + ".mp4")
    if dest.is_file() and not force and dest.stat().st_mtime >= src.stat().st_mtime:
        return dest
    tmp = dest.with_suffix(".tmp.mp4")
    subprocess.run(ffmpeg_args(src, logo, outro, tmp, has_audio(src)), check=True, timeout=900)
    tmp.replace(dest)
    return dest


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: python -m app.branding <workspace> <job folder> [...]", file=sys.stderr)
        return 2
    for arg in argv[1:]:
        try:
            print(f"{arg}: {apply(Path(arg), argv[0]) or 'nothing to stamp'}")
        except (subprocess.SubprocessError, OSError) as exc:
            print(f"{arg}: failed: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
