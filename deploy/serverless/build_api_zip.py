"""Build the API Lambda zip (ADR-0033, Phase 1 PoC): Linux x86_64 Python 3.12 wheels + tracked app files + web/dist.

    python -I deploy/serverless/build_api_zip.py [--out build/shorts-next-api.zip]

Run `npm ci && npm run build` in web/ first. Only files tracked by git are copied (never local secrets).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The API's own imports only: no Claude SDK, OpenCV, yt-dlp or boto3 (boto3 is in the Lambda runtime).
DEPS = ["fastapi>=0.115", "pydantic-settings>=2", "sqlalchemy>=2.0", "pyyaml>=6", "requests>=2.31",
        "google-auth>=2.30", "numpy>=2", "pillow>=10", "mangum>=0.17"]
TRACKED_DIRS = ["app", "training", "library", "assets"]
LIMIT_UNZIPPED = 250 * 1024 * 1024  # Lambda's limit for a zip package


def tracked_files(dirs: list[str]) -> list[str]:
    out = subprocess.run(["git", "ls-files", "--", *dirs], cwd=ROOT, check=True, capture_output=True, text=True)
    return [f for f in out.stdout.splitlines() if f and "__pycache__" not in f]


def build(out: Path) -> Path:
    dist = ROOT / "web" / "dist"
    if not (dist / "index.html").is_file():
        sys.exit("web/dist is missing: run `npm ci && npm run build` in web/ first")
    with tempfile.TemporaryDirectory() as tmp:
        pkg = Path(tmp) / "pkg"
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--target", str(pkg),
                        "--platform", "manylinux2014_x86_64", "--implementation", "cp", "--python-version", "3.12",
                        "--only-binary=:all:", *DEPS], check=True)
        for rel in tracked_files(TRACKED_DIRS):
            dest = pkg / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dest)
        shutil.copytree(dist, pkg / "web" / "dist")
        shutil.copy2(Path(__file__).with_name("lambda_api.py"), pkg / "lambda_api.py")
        size = sum(p.stat().st_size for p in pkg.rglob("*") if p.is_file())
        if size > LIMIT_UNZIPPED:
            sys.exit(f"package is {size / 2**20:.0f} MB unzipped, over Lambda's 250 MB")
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(pkg.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p, p.relative_to(pkg).as_posix())
        print(f"{out}: {out.stat().st_size / 2**20:.1f} MB zipped, {size / 2**20:.0f} MB unzipped")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "shorts-next-api.zip")
    build(ap.parse_args().out)
