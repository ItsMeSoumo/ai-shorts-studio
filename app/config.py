"""Settings from environment / .env. Secrets are read from *_FILE paths and never stored on the object."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent

AuthMode = Literal["subscription", "api", "bedrock"]
Renderer = Literal["auto", "python", "hyperframes"]
RenderTarget = Literal["local", "lambda"]
WorkerTarget = Literal["local", "ecs"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(REPO_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore")

    studio_root: Path | None = None
    auth_mode: AuthMode = "subscription"
    claude_code_oauth_token_file: Path | None = None
    anthropic_api_key_file: Path | None = None
    aws_region: str = "ap-south-1"
    claude_model: str = "claude-opus-5-5"
    # Models marketing may pick per short (comma separated). The default for a job without a pick is CLAUDE_MODEL.
    # A fixed list, not free text, so nobody can queue an unknown or far more expensive model by mistake.
    editor_models: str = "claude-sonnet-5-5,claude-opus-5-5"
    max_turns: int = Field(default=400, ge=1)
    groq_api_key_file: Path | None = None
    pixabay_api_key_file: Path | None = None
    hyperframes_workers: int = Field(default=1, ge=1, le=8)
    render_target: RenderTarget = "local"
    hyperframes_lambda_stack: str = "shorts-studio-render"
    hyperframes_lambda_stack_file: Path | None = None
    hyperframes_lambda_target_chunk_frames: int = Field(default=60, ge=1)
    hyperframes_lambda_max_parallel_chunks: int = Field(default=8, ge=1, le=100)
    # ADR-0002: HyperFrames is the default renderer, pinned to a tested CLI version, behind a check gate.
    default_renderer: Renderer = "hyperframes"
    hyperframes_version: str = Field(default="0.9.97", pattern=r"^\d+\.\d+\.\d+$")
    hyperframes_max_failed_checks: int = Field(default=3, ge=1, le=10)
    # gsap.min.js copied into each composed project (P2). Not committed: GSAP's licence is still open (ADR-0002).
    gsap_js_file: Path | None = None
    database_url: str | None = None          # default: SQLite file in the repo root
    # Reference library (ADR-0008): reference media outside git, shared by every checkout. Default: references/.
    references_dir: Path | None = None
    # Videos come in only as Google Drive links (ADR-0007), downloaded by a service account.
    google_service_account_file: Path | None = None   # JSON key of the service account; never in git
    drive_inbox_folder_id: str | None = None          # optional shared "Shorts Inbox" folder listed in the UI
    max_video_mb: int = Field(default=8192, ge=1)     # largest Drive video accepted
    max_single_clip_seconds: float = Field(default=120.0, gt=0)  # "One clip" longer than this -> use Long video
    # ADR-0009: raw Drive videos are deleted from disk this many hours after a video goes idle (0 = keep).
    # Drive keeps the original; cutting a clip later downloads it again.
    raw_video_keep_hours: float = Field(default=24.0, ge=0)
    clip_finder_model: str | None = None     # default: CLAUDE_MODEL
    # Cost caps (SDK max_budget_usd, client-side estimate in USD at API prices; on a subscription this is the
    # API-equivalent). A full edit measured $8.58 (M1, 150 turns) and $6.47 (2026-11-28, 114 turns); one
    # clip-finder request $0.29. The cap is a tripwire for a runaway job, about 1.5x the worst measured run.
    max_job_budget_usd: float | None = Field(default=12.0, gt=0)
    # Do not start a new edit while the subscription's rate-limit window is at least this full (app/worker/limits.py).
    limit_pause_utilization: float = Field(default=0.8, gt=0, le=1)
    clip_finder_budget_usd: float = Field(default=2.0, gt=0)
    # ADR-0023 §6: "Rebuild summary" reads saved study texts only (no video), so it gets a much smaller cap and turn
    # limit than an edit. First run (2026-12-01, 14 references, short notes): $0.93 in 10 turns. A whole-video scope
    # (ADR-0024) writes much more, so the cap is about 3x that until a whole-video run is measured.
    rebuild_budget_usd: float = Field(default=3.0, gt=0)
    rebuild_max_turns: int = Field(default=40, ge=1)
    max_job_attempts: int = Field(default=3, ge=1)
    queue_poll_seconds: float = Field(default=5.0, gt=0)
    # ADR-0016: where an edit runs. `local` = in this worker process; `ecs` = one Fargate task per job, with the job
    # folder passed through JOBS_BUCKET (private, Sydney).
    worker_target: WorkerTarget = "local"
    jobs_bucket: str | None = None
    ecs_cluster: str = "shorts-studio"
    ecs_task_definition: str = "shorts-studio-worker"   # family name (latest revision) or family:revision
    ecs_container: str = "worker"
    ecs_subnets: str = ""                 # comma-separated public subnet ids (ADR-0016: public IP, no NAT)
    ecs_security_groups: str = ""         # comma-separated; no inbound rules
    ecs_max_minutes: float = Field(default=90.0, gt=0)   # StopTask after this; the job is recorded as failed
    ecs_poll_seconds: float = Field(default=15.0, gt=0)
    ecs_log_group: str = "/ecs/shorts-studio-worker"   # deploy/ecs/stack.yaml LogGroup
    ecs_log_stream_prefix: str = "worker"              # awslogs-stream-prefix there
    # Shared-password login inside the app (ADR-0033, serverless only; the server uses Caddy). Off when the hash
    # is unset. The value is a PBKDF2 hash from `python -I -m app.auth`, never the password.
    basic_auth_user: str = "admin"
    basic_auth_hash: str | None = None

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.root / 'studio.db').as_posix()}"

    @field_validator("studio_root", "claude_code_oauth_token_file", "anthropic_api_key_file",
                     "groq_api_key_file", "pixabay_api_key_file", "gsap_js_file",
                     "hyperframes_lambda_stack_file", "google_service_account_file",
                     "drive_inbox_folder_id", "clip_finder_model", "references_dir", "jobs_bucket", mode="before")
    @classmethod
    def _blank_path_is_none(cls, v):
        # `KEY=` in .env must mean "not set", not Path(".")
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v

    @property
    def root(self) -> Path:
        return (self.studio_root or REPO_ROOT).resolve()

    @property
    def reference_library(self) -> Path:
        return Path(self.references_dir).resolve() if self.references_dir else self.root / "references"


def _read_secret(path: Path | None) -> str | None:
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"secret file not found: {p}")
    value = p.read_text(encoding="utf-8").strip()
    return value or None


BASH_TIMEOUT_MS = 30 * 60 * 1000   # one editor tool call may run up to 30 min (a render, a local key)

# Variables that would silently switch Claude Code to another auth method.
AUTH_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK",
             "CLAUDE_CODE_USE_VERTEX")


def agent_env(settings: Settings) -> dict[str, str]:
    """Environment for the editor agent process. Returned values may contain secrets: never log this dict."""
    env: dict[str, str] = {"HYPERFRAMES_WORKERS": str(settings.hyperframes_workers),
                           "HYPERFRAMES_VERSION": settings.hyperframes_version,
                           "HYPERFRAMES_MAX_FAILED_CHECKS": str(settings.hyperframes_max_failed_checks),
                           # Claude Code's Bash tool stops waiting after 10 min and moves the command to the
                           # background; if the agent then ends its turn, the SDK run ends and the render dies
                           # (job 02abca). Renders and keying may take longer, so let them run in the foreground.
                           "BASH_DEFAULT_TIMEOUT_MS": str(BASH_TIMEOUT_MS),
                           "BASH_MAX_TIMEOUT_MS": str(BASH_TIMEOUT_MS),
                           "RENDER_TARGET": settings.render_target}

    if settings.render_target == "lambda":
        env["AWS_REGION"] = settings.aws_region
        env["HYPERFRAMES_LAMBDA_STACK"] = settings.hyperframes_lambda_stack
        env["HYPERFRAMES_LAMBDA_TARGET_CHUNK_FRAMES"] = str(settings.hyperframes_lambda_target_chunk_frames)
        env["HYPERFRAMES_LAMBDA_MAX_PARALLEL_CHUNKS"] = str(settings.hyperframes_lambda_max_parallel_chunks)
        if settings.hyperframes_lambda_stack_file:
            p = Path(settings.hyperframes_lambda_stack_file)
            if not p.is_absolute():
                p = settings.root / p
            env["HYPERFRAMES_LAMBDA_STACK_FILE"] = str(p)

    if settings.auth_mode == "subscription":
        token = _read_secret(settings.claude_code_oauth_token_file)
        if token:
            env["CLAUDE_CODE_OAUTH_TOKEN"] = token
        # else: the local Claude Code login is used
    elif settings.auth_mode == "api":
        key = _read_secret(settings.anthropic_api_key_file)
        if not key:
            raise ValueError("AUTH_MODE=api needs ANTHROPIC_API_KEY_FILE")
        env["ANTHROPIC_API_KEY"] = key
    elif settings.auth_mode == "bedrock":
        env["CLAUDE_CODE_USE_BEDROCK"] = "1"
        env["AWS_REGION"] = settings.aws_region

    tool_keys = (("GROQ_API_KEY", settings.groq_api_key_file), ("PIXABAY_API_KEY", settings.pixabay_api_key_file))
    for name, path in tool_keys:
        value = _read_secret(path)
        if value:
            env[name] = value
    return env


def conflicting_auth_vars(settings: Settings, environ: dict[str, str]) -> list[str]:
    """Auth variables present in the parent environment that do not belong to the chosen mode."""
    keep = {"subscription": {"CLAUDE_CODE_OAUTH_TOKEN"}, "api": {"ANTHROPIC_API_KEY"},
            "bedrock": {"CLAUDE_CODE_USE_BEDROCK"}}[settings.auth_mode]
    return [v for v in AUTH_VARS if v in environ and v not in keep]
