"""Offline tests for the HyperFrames gate (the CLI is faked; nothing is checked or rendered for real)."""
import json
from pathlib import Path

import hf_gate as hg
import pytest

PASS = {"ok": True, "lint": {"findings": [{"code": "composition_file_too_large", "severity": "warning"}]},
        "layout": {"findings": [{"code": "container_overflow", "severity": "info"}]}}
FAIL = {"ok": False, "layout": {"findings": [{"code": "text_occluded", "severity": "error", "message": "hidden",
                                               "fixHint": "move it", "selector": "#t"}]}}


class FakeCLI:
    def __init__(self, check_reports):
        self.reports = list(check_reports)
        self.calls: list[list[str]] = []

    def __call__(self, args, cwd, capture):
        self.calls.append(args)
        if args[0] == "check":
            return 0, json.dumps(self.reports.pop(0)), ""
        if args[0] == "render":
            out = Path(args[args.index("--output") + 1])
            out.write_bytes(b"mp4")
        return 0, "", ""


@pytest.fixture
def project(tmp_path, monkeypatch):
    job = tmp_path / "jobs" / "j1"
    gfx = job / "gfx"
    gfx.mkdir(parents=True)
    (job / "brief.md").write_text("# Brief", encoding="utf-8")
    (gfx / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.delenv("HYPERFRAMES_VERSION", raising=False)
    monkeypatch.delenv("HYPERFRAMES_MAX_FAILED_CHECKS", raising=False)
    monkeypatch.delenv("RENDER_TARGET", raising=False)
    monkeypatch.delenv("HYPERFRAMES_LAMBDA_STACK", raising=False)
    monkeypatch.delenv("HYPERFRAMES_LAMBDA_STACK_FILE", raising=False)
    monkeypatch.delenv("AWS_REGION", raising=False)
    return gfx


def use(monkeypatch, reports):
    fake = FakeCLI(reports)
    monkeypatch.setattr(hg, "run_cli", fake)
    return fake


def qa_summary(gfx: Path) -> dict:
    return json.loads((gfx.parent / "qa" / "hf_gate.json").read_text(encoding="utf-8"))


def test_cli_is_pinned(monkeypatch, tmp_path):
    monkeypatch.setenv("HYPERFRAMES_VENDOR_DIR", str(tmp_path / "no-vendor"))
    assert "hyperframes@0.9.97" in hg.cli_cmd(["check"])
    monkeypatch.setenv("HYPERFRAMES_VERSION", "1.0.0")
    assert "hyperframes@1.0.0" in hg.cli_cmd(["check"])


def vendor_dir(tmp_path, version: str) -> Path:
    vendor = tmp_path / "node_modules"
    (vendor / "hyperframes").mkdir(parents=True)
    (vendor / "hyperframes" / "package.json").write_text(json.dumps({"version": version}), encoding="utf-8")
    (vendor / ".bin").mkdir()
    (vendor / ".bin" / "hyperframes").write_text("", encoding="utf-8")
    return vendor


def test_cli_uses_the_vendored_install_when_it_matches_the_pin(monkeypatch, tmp_path):
    # npx's cache cannot see @hyperframes/aws-lambda; the vendored CLI can (found on the Lightsail pilot).
    monkeypatch.setenv("HYPERFRAMES_VENDOR_DIR", str(vendor_dir(tmp_path, "0.9.97")))
    cmd = hg.cli_cmd(["lambda", "render", "."])
    assert cmd[0].endswith("hyperframes") and "--yes" not in cmd and cmd[1:] == ["lambda", "render", "."]


def test_cli_falls_back_to_npx_when_the_vendored_version_differs(monkeypatch, tmp_path):
    monkeypatch.setenv("HYPERFRAMES_VENDOR_DIR", str(vendor_dir(tmp_path, "0.9.90")))
    assert "hyperframes@0.9.97" in hg.cli_cmd(["check"])


def test_summarize_counts_errors_and_warnings():
    s = hg.summarize_check({**FAIL, "lint": PASS["lint"]})
    assert (s["ok"], s["errors"], s["warnings"]) == (False, 1, 1)
    assert s["error_list"][0]["code"] == "text_occluded"
    # the CLI's ok flag alone is not trusted when an error finding exists
    assert hg.summarize_check({"ok": True, **{k: v for k, v in FAIL.items() if k != "ok"}})["ok"] is False


def test_render_refused_without_check(project, monkeypatch):
    fake = use(monkeypatch, [])
    assert hg.main(["render", str(project), "--output", str(project / "x.mp4")]) == hg.EXIT_REFUSED
    assert fake.calls == []


def test_happy_path_check_snapshot_render(project, monkeypatch):
    fake = use(monkeypatch, [PASS])
    out = project.parent / "work" / "picture.mp4"
    assert hg.main(["check", str(project)]) == hg.EXIT_OK
    assert hg.main(["render", str(project), "--output", str(out)]) == hg.EXIT_REFUSED   # no snapshot yet
    assert hg.main(["snapshot", str(project)]) == 0
    assert hg.main(["render", str(project), "--output", str(out)]) == 0
    assert [c[0] for c in fake.calls] == ["check", "snapshot", "render"]
    assert "--workers" in fake.calls[-1]
    s = qa_summary(project)
    assert s["rendered_via_gate"] is True and s["last_check"]["warnings"] == 1 and s["failed_checks"] == 0
    assert s["version"] == "0.9.97"


def test_edit_after_check_needs_new_check(project, monkeypatch):
    use(monkeypatch, [PASS])
    assert hg.main(["check", str(project)]) == hg.EXIT_OK
    (project / "index.html").write_text("<html>changed</html>", encoding="utf-8")
    assert hg.main(["snapshot", str(project)]) == hg.EXIT_REFUSED


def test_edit_after_snapshot_blocks_render(project, monkeypatch):
    use(monkeypatch, [PASS, PASS])
    out = project / "o.mp4"
    hg.main(["check", str(project)])
    hg.main(["snapshot", str(project)])
    (project / "scene.html").write_text("<template></template>", encoding="utf-8")
    hg.main(["check", str(project)])                       # passes, but this version has no snapshot
    assert hg.main(["render", str(project), "--output", str(out)]) == hg.EXIT_REFUSED


def test_gate_records_and_outputs_do_not_change_the_fingerprint(project):
    before = hg.fingerprint(project)
    for d in (".studio", ".hyperframes", "renders", "snapshots"):
        (project / d).mkdir()
        (project / d / "x.bin").write_bytes(b"1")
    assert hg.fingerprint(project) == before


def test_failed_checks_lock_the_gate(project, monkeypatch):
    fake = use(monkeypatch, [FAIL, FAIL, FAIL])
    assert hg.main(["check", str(project)]) == hg.EXIT_ERRORS
    assert hg.main(["check", str(project)]) == hg.EXIT_ERRORS
    assert hg.main(["check", str(project)]) == hg.EXIT_LOCKED    # third failure locks
    assert hg.main(["check", str(project)]) == hg.EXIT_LOCKED    # no fourth CLI run
    assert hg.main(["snapshot", str(project)]) == hg.EXIT_LOCKED
    assert len(fake.calls) == 3
    s = qa_summary(project)
    assert s["locked"] is True and s["rendered_via_gate"] is False


def test_fix_after_a_failed_check(project, monkeypatch):
    use(monkeypatch, [FAIL, PASS])
    assert hg.main(["check", str(project)]) == hg.EXIT_ERRORS
    (project / "index.html").write_text("<html>fixed</html>", encoding="utf-8")
    assert hg.main(["check", str(project)]) == hg.EXIT_OK
    assert hg.main(["snapshot", str(project)]) == 0


def test_unreadable_check_output_counts_as_failure(project, monkeypatch):
    monkeypatch.setattr(hg, "run_cli", lambda args, cwd, capture: (1, "not json", "boom"))
    assert hg.main(["check", str(project)]) == hg.EXIT_ERRORS
    assert qa_summary(project)["last_check"]["error_list"][0]["code"] == "check_output_unreadable"


def test_max_failed_checks_from_env(project, monkeypatch):
    monkeypatch.setenv("HYPERFRAMES_MAX_FAILED_CHECKS", "1")
    use(monkeypatch, [FAIL])
    assert hg.main(["check", str(project)]) == hg.EXIT_LOCKED


def test_not_a_project(tmp_path):
    assert hg.main(["check", str(tmp_path)]) == hg.EXIT_REFUSED


def _pass_check_and_snapshot(project: Path) -> None:
    assert hg.main(["check", str(project)]) == hg.EXIT_OK
    assert hg.main(["snapshot", str(project)]) == 0


def test_lambda_render_happy_path(project, monkeypatch):
    repo_root = project.parent.parent.parent
    stack_dir = repo_root / ".hyperframes"
    stack_dir.mkdir(parents=True)
    (stack_dir / "lambda-stack-shorts-studio-render.json").write_text(
        '{"stackName":"shorts-studio-render"}', encoding="utf-8")
    (project / "index.html").write_text(
        '<div id="main" data-width="1080" data-height="1920" data-fps="30"></div>', encoding="utf-8")

    monkeypatch.setenv("RENDER_TARGET", "lambda")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    monkeypatch.setenv("HYPERFRAMES_LAMBDA_STACK", "shorts-studio-render")

    calls: list[list[str]] = []
    downloaded: list[tuple[str, Path, str]] = []

    def fake_cli(args, cwd, capture):
        calls.append(args)
        if args[0] == "check":
            return 0, json.dumps(PASS), ""
        if args[0] == "lambda":
            assert (cwd / ".hyperframes" / "lambda-stack-shorts-studio-render.json").is_file()
            return 0, json.dumps({
                "status": "SUCCEEDED",
                "outputFile": {"s3Uri": "s3://bkt/renders/r1/output.mp4", "bytes": 1234},
                "costs": {"accruedSoFarUsd": 0.0158},
            }), ""
        return 0, "", ""

    def fake_dl(uri, dest, region):
        downloaded.append((uri, dest, region))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"lambda-mp4")

    monkeypatch.setattr(hg, "run_cli", fake_cli)
    monkeypatch.setattr(hg, "download_s3_uri", fake_dl)

    _pass_check_and_snapshot(project)
    out = project.parent / "work" / "picture.mp4"
    assert hg.main(["render", str(project), "--output", str(out)]) == 0
    assert out.read_bytes() == b"lambda-mp4"
    assert downloaded == [("s3://bkt/renders/r1/output.mp4", out.resolve(), "ap-southeast-2")]

    lambda_args = calls[-1]
    assert lambda_args[:3] == ["lambda", "render", "."]
    assert "--width" in lambda_args and lambda_args[lambda_args.index("--width") + 1] == "1080"
    assert "--height" in lambda_args and lambda_args[lambda_args.index("--height") + 1] == "1920"
    assert "--fps" in lambda_args and lambda_args[lambda_args.index("--fps") + 1] == "30"
    assert "--target-chunk-frames" in lambda_args
    assert "--max-parallel-chunks" in lambda_args
    assert "--include-outside-files" in lambda_args

    s = qa_summary(project)
    assert s["rendered_via_gate"] is True
    assert s["renders"][-1]["target"] == "lambda"
    assert s["renders"][-1]["cost_usd"] == 0.0158
    assert s["renders"][-1]["s3_uri"] == "s3://bkt/renders/r1/output.mp4"


def test_lambda_render_refused_without_stack_file(project, monkeypatch):
    monkeypatch.setenv("RENDER_TARGET", "lambda")
    use(monkeypatch, [PASS])
    _pass_check_and_snapshot(project)
    out = project.parent / "work" / "picture.mp4"
    assert hg.main(["render", str(project), "--output", str(out)]) == hg.EXIT_REFUSED
    assert qa_summary(project)["rendered_via_gate"] is False


def test_lambda_render_failed_status_does_not_download(project, monkeypatch):
    stack_file = project.parent / "stack.json"
    stack_file.write_text('{"stackName":"shorts-studio-render"}', encoding="utf-8")
    monkeypatch.setenv("RENDER_TARGET", "lambda")
    monkeypatch.setenv("HYPERFRAMES_LAMBDA_STACK_FILE", str(stack_file))

    downloaded = []

    def fake_cli(args, cwd, capture):
        if args[0] == "check":
            return 0, json.dumps(PASS), ""
        if args[0] == "lambda":
            return 1, json.dumps({"status": "FAILED", "errors": [{"error": "OOM"}]}), ""
        return 0, "", ""

    monkeypatch.setattr(hg, "run_cli", fake_cli)
    monkeypatch.setattr(hg, "download_s3_uri", lambda *a: downloaded.append(a))

    _pass_check_and_snapshot(project)
    out = project.parent / "work" / "picture.mp4"
    assert hg.main(["render", str(project), "--output", str(out)]) == 1
    assert downloaded == []
    assert qa_summary(project)["rendered_via_gate"] is False


def test_invalid_render_target_refused(project, monkeypatch):
    monkeypatch.setenv("RENDER_TARGET", "gpu-farm")
    use(monkeypatch, [PASS])
    _pass_check_and_snapshot(project)
    assert hg.main(["render", str(project), "--output", str(project / "o.mp4")]) == hg.EXIT_REFUSED
