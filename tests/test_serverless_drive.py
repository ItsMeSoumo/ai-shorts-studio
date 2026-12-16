"""Tests for serverless Lambda Drive service account SSM loading (ADR-0033)."""
from __future__ import annotations

import importlib.util
import os
import stat
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAMBDA_API = ROOT / "deploy" / "serverless" / "lambda_api.py"


class _FakeParamNotFound(Exception):
    def __init__(self, code: str = "ParameterNotFound"):
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


def _load_lambda_api(monkeypatch, tmp_path: Path, ssm_client):
    monkeypatch.setenv("BASIC_AUTH_HASH", "")
    monkeypatch.setenv("STUDIO_ROOT", str(ROOT))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'studio.db').as_posix()}")
    monkeypatch.setenv("REFERENCES_DIR", str(tmp_path / "references"))
    monkeypatch.setenv("BASIC_AUTH_HASH_PARAM", "/shorts-studio-next/basic_auth_hash")
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "")
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_FILE", raising=False)
    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(client=lambda _svc: ssm_client))
    monkeypatch.setitem(sys.modules, "mangum", types.SimpleNamespace(Mangum=lambda app, lifespan="off": app))
    spec = importlib.util.spec_from_file_location("test_lambda_api_mod", LAMBDA_API)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_drive_sa_missing_ssm_parameter_does_not_fail_startup(monkeypatch, tmp_path: Path):
    class Ssm:
        def get_parameter(self, Name: str, WithDecryption: bool = False):
            if Name == "/shorts-studio-next/basic_auth_hash":
                return {"Parameter": {"Value": "pbkdf2_sha256$1$salt$hash"}}
            raise _FakeParamNotFound()

    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_PARAM", "/shorts-studio/drive_sa_json")
    mod = _load_lambda_api(monkeypatch, tmp_path, Ssm())
    assert mod._load_drive_service_account(ssm=Ssm(), target=tmp_path / "drive_sa.json") is None
    assert "GOOGLE_SERVICE_ACCOUNT_FILE" not in os.environ


def test_drive_sa_loads_from_ssm_to_private_file(monkeypatch, tmp_path: Path):
    sa_json = '{"type":"service_account","project_id":"p1","client_email":"bot@p1.iam.gserviceaccount.com"}'

    class Ssm:
        def get_parameter(self, Name: str, WithDecryption: bool = False):
            if Name == "/shorts-studio-next/basic_auth_hash":
                return {"Parameter": {"Value": "pbkdf2_sha256$1$salt$hash"}}
            if Name == "/shorts-studio/drive_sa_json":
                assert WithDecryption is True
                return {"Parameter": {"Value": sa_json}}
            raise _FakeParamNotFound()

    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_PARAM", raising=False)
    mod = _load_lambda_api(monkeypatch, tmp_path, Ssm())
    monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_PARAM", "/shorts-studio/drive_sa_json")
    target = tmp_path / "drive_sa.json"
    written = mod._load_drive_service_account(ssm=Ssm(), target=target)
    assert written == str(target)
    assert os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"] == str(target)
    assert target.read_text(encoding="utf-8") == sa_json
    if os.name != "nt":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
