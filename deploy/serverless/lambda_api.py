"""AWS Lambda entry point for the Shorts Studio API and UI (ADR-0033, Phase 1 PoC).

The same FastAPI app as the Lightsail server, wrapped with Mangum (MIT). The code and the built UI are read-only
under /var/task; anything written (the PoC's SQLite file, references) goes to /tmp, which Lambda empties when the
instance is recycled. The PoC therefore shows an empty studio: it measures start-up and request times only.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

_t0 = time.perf_counter()
os.environ.setdefault("STUDIO_ROOT", os.environ.get("LAMBDA_TASK_ROOT", "/var/task"))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/studio/studio.db")
os.environ.setdefault("REFERENCES_DIR", "/tmp/studio/references")
os.makedirs(os.environ["REFERENCES_DIR"], exist_ok=True)


def _login_hash() -> str:
    """The shared-password hash from SSM. Fails closed: no hash, no app (ADR-0033)."""
    name = os.environ.get("BASIC_AUTH_HASH_PARAM", "").strip()
    if not name:
        raise RuntimeError("BASIC_AUTH_HASH_PARAM is not set; refusing to start without a login")
    import boto3  # in the Lambda runtime

    value = boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"].strip()
    if not value.startswith("pbkdf2_sha256$"):
        raise RuntimeError(f"{name} does not hold a pbkdf2_sha256 hash")
    return value


def _load_drive_service_account(ssm=None, target: Path | None = None) -> str | None:
    """Write the Drive service account JSON from SSM to a 0600 file; optional so fresh stacks still start."""
    existing = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE", "").strip()
    if existing:
        return existing
    name = os.environ.get("GOOGLE_SERVICE_ACCOUNT_PARAM", "").strip()
    if not name:
        return None
    if ssm is None:
        import boto3  # in the Lambda runtime

        ssm = boto3.client("ssm")
    try:
        value = ssm.get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"].strip()
    except Exception as exc:
        if getattr(exc, "response", {}).get("Error", {}).get("Code") == "ParameterNotFound":
            print(f"drive sa: {name} not set in SSM; Drive import stays disabled", flush=True)
            return None
        raise
    if not value:
        return None
    path = target or Path("/tmp/studio/drive_sa.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(value)
    os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"] = str(path)
    return str(path)


os.environ["BASIC_AUTH_HASH"] = _login_hash()
_load_drive_service_account()

from mangum import Mangum  # noqa: E402

from app.api.main import create_app  # noqa: E402

app = create_app()
handler = Mangum(app, lifespan="off")
print(f"cold start: app ready in {time.perf_counter() - _t0:.2f}s", flush=True)
