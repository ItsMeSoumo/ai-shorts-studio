"""AWS Lambda entry point for the Shorts Studio API and UI (ADR-0033, Phase 1 PoC).

The same FastAPI app as the Lightsail server, wrapped with Mangum (MIT). The code and the built UI are read-only
under /var/task; anything written (the PoC's SQLite file, references) goes to /tmp, which Lambda empties when the
instance is recycled. The PoC therefore shows an empty studio: it measures start-up and request times only.
"""
from __future__ import annotations

import os
import time

_t0 = time.perf_counter()
os.environ.setdefault("STUDIO_ROOT", os.environ.get("LAMBDA_TASK_ROOT", "/var/task"))
os.makedirs("/tmp/studio/references", exist_ok=True)
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/studio/studio.db")
os.environ.setdefault("REFERENCES_DIR", "/tmp/studio/references")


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


os.environ["BASIC_AUTH_HASH"] = _login_hash()

from mangum import Mangum  # noqa: E402

from app.api.main import create_app  # noqa: E402

app = create_app()
handler = Mangum(app, lifespan="off")
print(f"cold start: app ready in {time.perf_counter() - _t0:.2f}s", flush=True)
