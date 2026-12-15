"""tools/live_preview.py: change detection and recompose-on-change, with compose faked (no browser, no CLI)."""
import os
from pathlib import Path

import live_preview as lp


def make_job(tmp_path: Path) -> Path:
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "plan.json").write_text("{}", encoding="utf-8")
    return tmp_path


def run(job: Path, edits: dict[int, object], compose) -> list[str]:
    """Drive watch() for len(edits) polls; edits[i] is called before poll i."""
    logs, ticks = [], iter(range(10_000))
    state = {"i": -1}

    def sleep(_):
        state["i"] = next(ticks)
        if state["i"] in edits:
            edits[state["i"]]()

    lp.watch(job, compose=compose, sleep=sleep, stop=lambda: state["i"] >= max(edits), log=logs.append)
    return logs


def touch(path: Path, ns: int):
    return lambda: os.utime(path, ns=(ns, ns))


def test_changed_sees_edits_new_and_deleted_files():
    assert lp.changed({"a": 1, "b": 2}, {"a": 1, "b": 3, "c": 1}) == ["b", "c"]
    assert lp.changed({"a": 1}, {}) == ["a"] and lp.changed({"a": 1}, {"a": 1}) == []


def test_watches_the_plan_and_every_gfx_module(tmp_path):
    (tmp_path / "work" / "open" / "compositions").mkdir(parents=True)
    (tmp_path / "work" / "open" / "compositions" / "s1.html").write_text("<template></template>", encoding="utf-8")
    names = [p.name for p in lp.watched(tmp_path)]
    assert names[0] == "plan.json" and "s1.html" in names and "open_project.py" in names and "compose.py" in names


def test_recomposes_once_per_change_and_never_on_idle(tmp_path):
    job = make_job(tmp_path)
    calls = []
    logs = run(job, {1: touch(job / "work" / "plan.json", 10**18), 3: lambda: None},
               lambda j: calls.append(j) or (True, "recomposed in 5 ms"))
    assert calls == [job] and logs == ["[plan.json] recomposed in 5 ms"]


def test_bad_plan_and_crash_do_not_stop_the_loop(tmp_path):
    job = make_job(tmp_path)
    plan = job / "work" / "plan.json"
    results = iter([(False, "PLAN ERROR: b1: part too long"), RuntimeError("boom"), (True, "recomposed in 7 ms")])

    def compose(_):
        r = next(results)
        if isinstance(r, Exception):
            raise r
        return r
    logs = run(job, {1: touch(plan, 10**18), 2: touch(plan, 2 * 10**18), 3: touch(plan, 3 * 10**18)}, compose)
    assert logs == ["[plan.json] PLAN ERROR: b1: part too long", "[plan.json] compose failed: boom",
                    "[plan.json] recomposed in 7 ms"]


def test_never_renders_or_touches_gate_records():
    src = Path(lp.__file__).read_text(encoding="utf-8")
    assert '"render"' not in src and "hf_gate.py" not in src and "GATE_DIR" not in src
