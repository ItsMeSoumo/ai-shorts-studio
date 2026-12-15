"""The API must load without the Claude Agent SDK: the serverless API Lambda ships without it (ADR-0033)."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_api_imports_and_builds_without_claude_sdk(tmp_path):
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); sys.modules['claude_agent_sdk'] = None\n"
        "from app.api.main import create_app\n"
        "create_app()\n"
        "print('ok')\n"
    )
    env = {**os.environ, "STUDIO_ROOT": tmp_path.as_posix(),
           "DATABASE_URL": f"sqlite:///{(tmp_path / 't.db').as_posix()}"}
    out = subprocess.run([sys.executable, "-I", "-c", code, str(ROOT)], capture_output=True, text=True, env=env,
                         timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().endswith("ok")
