"""Operations helpers for the server (deploy/auto-update.sh).

    python -m app.ops busy      # exit 0 when idle, 3 when work is in progress (a restart would interrupt it)

"Work in progress" is anything the worker would mark as failed or restart after a restart: an edit or study job that
is queued, running or waiting for the Claude limit; a long video being downloaded, analysed or cut; a reference
being downloaded. The auto-update skips its turn while the studio is busy and tries again on the next tick.
"""
from __future__ import annotations

import sys

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import ACTIVE, SOURCE_ACTIVE, Job, ReferenceLib, Source, init_db, make_engine

BUSY_EXIT = 3


def work_in_progress(session: Session) -> dict[str, int]:
    def count(model, column, values) -> int:
        return session.scalar(select(func.count()).select_from(model).where(column.in_([str(v) for v in values])))
    return {"jobs": count(Job, Job.status, ACTIVE),
            "long_videos": count(Source, Source.status, SOURCE_ACTIVE),
            "references": count(ReferenceLib, ReferenceLib.status, ("queued", "downloading"))}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["busy"]:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    sessions = init_db(make_engine(Settings().db_url))
    with sessions() as s:
        work = work_in_progress(s)
    busy = {k: v for k, v in work.items() if v}
    print("busy: " + ", ".join(f"{v} {k}" for k, v in busy.items()) if busy else "idle")
    return BUSY_EXIT if busy else 0


if __name__ == "__main__":
    sys.exit(main())
