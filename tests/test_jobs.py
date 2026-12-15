import json
from datetime import UTC, datetime, timedelta

import pytest

from app import jobs
from app.db import JobStatus, init_db, make_engine


@pytest.fixture
def sessions(studio):
    return init_db(make_engine(studio.db_url))


def test_list_styles_reads_headers(studio):
    ids = [s["id"] for s in jobs.list_styles(studio.root)]
    assert ids == ["explainer", "kinetic-story"]


def test_create_rejects_unknown_style(studio, sessions, clip):
    with sessions() as s, pytest.raises(jobs.JobError):
        jobs.create(s, studio, clip, "nope")


def test_create_and_claim_one_at_a_time(studio, sessions, clip):
    with sessions() as s:
        a = jobs.create(s, studio, clip, "explainer")
        b = jobs.create(s, studio, clip, "kinetic-story")
        assert (studio.root / "jobs" / a.id / "brief.md").is_file()
        first = jobs.claim_next(s)
        assert first.id == a.id and first.status == JobStatus.RUNNING and first.attempts == 1
        second = jobs.claim_next(s)
        assert second.id == b.id
        assert jobs.claim_next(s) is None


def _finish_with(studio, s, job, result=None, summary=None):
    folder = jobs.job_dir(studio, job)
    if result is not None:
        (folder / "RESULT.json").write_text(json.dumps(result), encoding="utf-8")
    return jobs.finish(s, studio, job, summary or {"ok": result is not None, "error": None})


def test_finish_uses_result_status_and_score(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        job = jobs.claim_next(s)
        job = _finish_with(studio, s, job, {"status": "done", "qa_score": 9.5, "problems": []})
        assert job.status == JobStatus.DONE and job.qa_score == 9.5 and job.error is None


def test_finish_without_result_is_failed(studio, sessions, clip):
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer")
        job = _finish_with(studio, s, jobs.claim_next(s), summary={"ok": False, "error": "boom"})
        assert job.status == JobStatus.FAILED and job.error == "boom"


def test_cost_cap_stop_is_explained(studio, sessions, clip):
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer")
        job = _finish_with(studio, s, jobs.claim_next(s),
                           summary={"ok": False, "error": None, "result_subtype": "error_max_budget_usd"})
        assert job.status == JobStatus.FAILED and "cost cap" in job.error


def test_usage_limit_waits_until_reset_then_retries(studio, sessions, clip):
    resets = int((datetime.now(UTC) + timedelta(hours=2)).timestamp())
    limit = {"status": "rejected", "type": "five_hour", "resets_at": resets}
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer")
        job = _finish_with(studio, s, jobs.claim_next(s), summary={"ok": False, "rate_limits_last": limit})
        assert job.status == JobStatus.WAITING_LIMIT
        assert jobs.claim_next(s) is None  # not before the reset
        later = datetime.now(UTC) + timedelta(hours=3)
        again = jobs.claim_next(s, now=later)
        assert again.id == job.id and again.attempts == 2


def test_usage_limit_gives_up_after_max_attempts(studio, sessions, clip):
    limit = {"status": "rejected", "type": "five_hour", "resets_at": None}
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer")
        job = jobs.claim_next(s)
        job.attempts = studio.max_job_attempts
        job = _finish_with(studio, s, job, summary={"ok": False, "rate_limits_last": limit})
        assert job.status == JobStatus.FAILED


def test_recover_interrupted(studio, sessions, clip):
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer")
        jobs.claim_next(s)
        assert jobs.recover_interrupted(s) == 1
        assert jobs.to_dict(s.scalars(jobs.select(jobs.Job)).one())["status"] == JobStatus.FAILED


def test_review_rules(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        with pytest.raises(jobs.JobError):
            jobs.review(s, job.id, "approve")  # still queued
        job = _finish_with(studio, s, jobs.claim_next(s), {"status": "done", "qa_score": 9.6})
        with pytest.raises(jobs.JobError):
            jobs.review(s, job.id, "reject", "")  # reject needs a note
        job = jobs.review(s, job.id, "reject", "captions too small at 0:12")
        assert job.status == JobStatus.REJECTED and job.review_note.startswith("captions")
        with pytest.raises(KeyError):
            jobs.review(s, "missing", "approve")


def _hf_summary(gate):
    return {"ok": True, "error": None, "renderer": "hyperframes", "hyperframes_gate": gate}


def test_new_jobs_default_to_hyperframes(studio, sessions, clip):
    with sessions() as s:
        job = jobs.create(s, studio, clip, "explainer")
        assert "renderer: hyperframes" in (jobs.job_dir(studio, job) / "brief.md").read_text(encoding="utf-8")
        job2 = jobs.create(s, studio, clip, "explainer", renderer="python")
        assert "renderer: python" in (jobs.job_dir(studio, job2) / "brief.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("gate, expected", [
    ({"rendered_via_gate": True, "locked": False}, JobStatus.DONE),
    (None, JobStatus.NEEDS_HUMAN),                                    # rendered without the gate
    ({"rendered_via_gate": False, "locked": True}, JobStatus.NEEDS_HUMAN),
])
def test_hyperframes_done_needs_the_gate(studio, sessions, clip, gate, expected):
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer")
        job = _finish_with(studio, s, jobs.claim_next(s), {"status": "done", "qa_score": 9.6}, _hf_summary(gate))
        assert job.status == expected
        assert (job.error is None) == (expected == JobStatus.DONE)


def test_python_renderer_has_no_gate(studio, sessions, clip):
    with sessions() as s:
        jobs.create(s, studio, clip, "explainer", renderer="python")
        summary = {"ok": True, "error": None, "renderer": "python", "hyperframes_gate": None}
        job = _finish_with(studio, s, jobs.claim_next(s), {"status": "done", "qa_score": 9.6}, summary)
        assert job.status == JobStatus.DONE
