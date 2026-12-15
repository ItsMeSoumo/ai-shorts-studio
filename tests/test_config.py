from pathlib import Path

import pytest

from app.config import Settings, agent_env, conflicting_auth_vars


def make(tmp_path: Path, **kw) -> Settings:
    return Settings(_env_file=None, studio_root=tmp_path, **kw)


def secret(tmp_path: Path, name: str, value: str) -> Path:
    p = tmp_path / name
    p.write_text(value + "\n", encoding="utf-8")
    return p


def test_subscription_with_token_file(tmp_path):
    s = make(tmp_path, auth_mode="subscription", claude_code_oauth_token_file=secret(tmp_path, "t", "tok123"))
    env = agent_env(s)
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == "tok123"
    assert "ANTHROPIC_API_KEY" not in env


def test_subscription_uses_local_login_without_file(tmp_path):
    env = agent_env(make(tmp_path, auth_mode="subscription"))
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in env and "ANTHROPIC_API_KEY" not in env


def test_api_mode_requires_key(tmp_path):
    with pytest.raises(ValueError):
        agent_env(make(tmp_path, auth_mode="api"))
    env = agent_env(make(tmp_path, auth_mode="api", anthropic_api_key_file=secret(tmp_path, "k", "sk-x")))
    assert env["ANTHROPIC_API_KEY"] == "sk-x"


def test_bedrock_mode(tmp_path):
    env = agent_env(make(tmp_path, auth_mode="bedrock", aws_region="ap-southeast-2"))
    assert env["CLAUDE_CODE_USE_BEDROCK"] == "1" and env["AWS_REGION"] == "ap-southeast-2"


def test_tool_keys_and_workers(tmp_path):
    s = make(tmp_path, groq_api_key_file=secret(tmp_path, "g", "gk"), pixabay_api_key_file=secret(tmp_path, "p", "pk"),
             hyperframes_workers=2)
    env = agent_env(s)
    assert env["GROQ_API_KEY"] == "gk" and env["PIXABAY_API_KEY"] == "pk" and env["HYPERFRAMES_WORKERS"] == "2"


def test_hyperframes_pin_and_gate_settings(tmp_path):
    env = agent_env(make(tmp_path))
    assert env["HYPERFRAMES_VERSION"] == "0.9.97" and env["HYPERFRAMES_MAX_FAILED_CHECKS"] == "3"
    assert make(tmp_path).default_renderer == "hyperframes"
    env = agent_env(make(tmp_path, hyperframes_version="0.9.98", hyperframes_max_failed_checks=5))
    assert env["HYPERFRAMES_VERSION"] == "0.9.98" and env["HYPERFRAMES_MAX_FAILED_CHECKS"] == "5"
    with pytest.raises(ValueError):
        make(tmp_path, hyperframes_version="latest")   # only an exact, tested version


def test_missing_secret_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        agent_env(make(tmp_path, groq_api_key_file=tmp_path / "nope"))


def test_conflicting_parent_vars(tmp_path):
    s = make(tmp_path, auth_mode="subscription")
    parent = {"ANTHROPIC_API_KEY": "x", "CLAUDE_CODE_OAUTH_TOKEN": "y", "PATH": "p"}
    assert conflicting_auth_vars(s, parent) == ["ANTHROPIC_API_KEY"]


def test_blank_env_values_mean_not_set(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("STUDIO_ROOT=\nCLAUDE_CODE_OAUTH_TOKEN_FILE=\nGROQ_API_KEY_FILE=  \n", encoding="utf-8")
    s = Settings(_env_file=str(env_file))
    assert s.studio_root is None and s.claude_code_oauth_token_file is None and s.groq_api_key_file is None
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in agent_env(s)


def test_settings_never_hold_secret_values(tmp_path):
    s = make(tmp_path, groq_api_key_file=secret(tmp_path, "g", "SUPERSECRET"))
    assert "SUPERSECRET" not in repr(s)


def test_render_target_local_and_lambda(tmp_path):
    local_env = agent_env(make(tmp_path))
    assert local_env["RENDER_TARGET"] == "local"
    assert "HYPERFRAMES_LAMBDA_STACK" not in local_env

    stack_rel = Path(".hyperframes/lambda-stack-shorts-studio-render.json")
    s = make(tmp_path, render_target="lambda", aws_region="ap-south-1",
             hyperframes_lambda_stack="shorts-studio-render", hyperframes_lambda_stack_file=stack_rel,
             hyperframes_lambda_target_chunk_frames=90, hyperframes_lambda_max_parallel_chunks=6)
    env = agent_env(s)
    assert env["RENDER_TARGET"] == "lambda"
    assert env["AWS_REGION"] == "ap-south-1"
    assert env["HYPERFRAMES_LAMBDA_STACK"] == "shorts-studio-render"
    assert env["HYPERFRAMES_LAMBDA_TARGET_CHUNK_FRAMES"] == "90"
    assert env["HYPERFRAMES_LAMBDA_MAX_PARALLEL_CHUNKS"] == "6"
    assert Path(env["HYPERFRAMES_LAMBDA_STACK_FILE"]) == tmp_path / stack_rel

    with pytest.raises(ValueError):
        make(tmp_path, render_target="ecs")


def test_agent_bash_calls_may_run_long_enough_for_a_render(tmp_path):
    from app.config import agent_env
    env = agent_env(Settings(_env_file=None, studio_root=tmp_path, auth_mode="subscription"))
    assert env["BASH_DEFAULT_TIMEOUT_MS"] == env["BASH_MAX_TIMEOUT_MS"] == str(30 * 60 * 1000)
