"""deploy/auto-update.sh asks `python -m app.ops busy` before it restarts the studio."""
import pytest

from app import ops
from app.db import Job, ReferenceLib, Source, init_db, make_engine


@pytest.fixture
def sessions(studio, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", studio.db_url)
    return init_db(make_engine(studio.db_url))


def test_idle_when_nothing_is_in_progress(sessions, capsys):
    with sessions() as s:
        s.add(Job(id="old", style="explainer", clip_name="a.mp4", status="done"))
        s.add(Source(id="src", file_name="long.mp4", status="ready"))
        s.add(ReferenceLib(id="ref", title="r", drive_json="{}", status="ready"))
        s.commit()
    assert ops.main(["busy"]) == 0
    assert capsys.readouterr().out.strip() == "idle"


@pytest.mark.parametrize("row", [
    Job(id="j", style="explainer", clip_name="a.mp4", status="running"),
    Job(id="j", style="explainer", clip_name="a.mp4", status="queued"),
    Job(id="j", style="explainer", clip_name="a.mp4", status="waiting_limit"),
    Source(id="s", file_name="long.mp4", status="cutting"),
    Source(id="s", file_name="long.mp4", status="analyzing"),
    ReferenceLib(id="r", title="r", drive_json="{}", status="downloading"),
])
def test_busy_while_work_is_in_progress(sessions, capsys, row):
    with sessions() as s:
        s.add(row)
        s.commit()
    assert ops.main(["busy"]) == ops.BUSY_EXIT
    assert capsys.readouterr().out.startswith("busy: 1 ")


def test_unknown_command(sessions):
    assert ops.main([]) == 2
