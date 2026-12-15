"""A light copy of a finished short for watching in the app (ADR-0029).

The delivered short is 1080x1920 at about 5-7 Mbit/s (Lambda render). From the Sydney server that is close to what a
reviewer's connection carries (7.8 Mbit/s measured 2026-12-02), so the player stalls. The app plays
`out/preview.mp4` (720x1280, about 1.5 Mbit/s, moov first) instead; the download button keeps the full file.

    python -m app.preview /srv/studio/jobs/<job-id> [...]     # make the missing previews of old shorts
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PREVIEW = "preview.mp4"


def source_video(job: Path) -> Path | None:
    """The newest delivered short in out/ (short_v1.mp4, short_v2.mp4, ...), never the preview itself."""
    vids = [p for p in (job / "out").glob("*.mp4") if p.name != PREVIEW]
    return max(vids, key=lambda p: p.stat().st_mtime) if vids else None


def make(job: Path, force: bool = False) -> Path | None:
    """Write out/preview.mp4 from the delivered short. None when there is no short. Raises on an ffmpeg error."""
    src = source_video(job)
    if src is None:
        return None
    out = job / "out" / PREVIEW
    if out.is_file() and not force and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    tmp = out.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", "scale=720:1280:flags=bicubic",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-maxrate", "2M", "-bufsize", "4M",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)],
                   check=True, timeout=600)
    tmp.replace(out)
    return out


def main(argv: list[str]) -> int:
    for arg in argv:
        try:
            made = make(Path(arg))
            print(f"{arg}: {made or 'no short'}")
        except (subprocess.SubprocessError, OSError) as exc:
            print(f"{arg}: failed: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
