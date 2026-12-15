"""Report which tool keys and settings are present, without ever printing a value.

    python tools/env_check.py
"""
import json
import os
import shutil

KEYS = ("GROQ_API_KEY", "PIXABAY_API_KEY", "PEXELS_API_KEY")
SETTINGS = ("HYPERFRAMES_WORKERS", "HYPERFRAMES_VERSION", "HYPERFRAMES_MAX_FAILED_CHECKS")
BINARIES = ("ffmpeg", "ffprobe", "node", "npx")


def main() -> None:
    report = {
        "keys_set": {k: bool(os.environ.get(k)) for k in KEYS},
        "settings": {k: os.environ.get(k) for k in SETTINGS},
        "binaries": {b: bool(shutil.which(b)) for b in BINARIES},
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
