"""Guard for the web UI: a useEffect arrow must not return a value by accident.

React runs whatever an effect returns as its cleanup on the next run. `useEffect(() => el.scrollIntoView(), [...])`
returned undefined until Chrome 152 made scrollIntoView return a Promise; then every new progress line crashed the
job page with "j is not a function" and blanked the whole app (2026-11-28). Effects must use a block body.
"""
import re
from pathlib import Path

WEB_SRC = Path(__file__).resolve().parents[1] / "web" / "src"
# `useEffect(() => something` where something is not `{` (a block body) is an implicit return.
IMPLICIT_RETURN = re.compile(r"use(?:Layout)?Effect\(\s*(?:async\s*)?\(\s*\)\s*=>\s*[^\s{]")


def test_effects_use_a_block_body():
    offenders = []
    for path in sorted(WEB_SRC.rglob("*.ts*")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if IMPLICIT_RETURN.search(line):
                offenders.append(f"{path.relative_to(WEB_SRC)}:{n}: {line.strip()}")
    assert not offenders, "useEffect must not return a value; wrap the body in { }:\n" + "\n".join(offenders)


def test_guard_catches_the_original_bug():
    bad = 'useEffect(() => end.current?.scrollIntoView({ block: "nearest" }), [items.length]);'
    good = 'useEffect(() => {\n    end.current?.scrollIntoView({ block: "nearest" });\n  }, [items.length]);'
    assert IMPLICIT_RETURN.search(bad)
    assert not IMPLICIT_RETURN.search(good)
