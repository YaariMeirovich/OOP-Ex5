"""One copy of the database a day, beside it, for the last week. A mistake or a damaged file then costs a day and not a semester.

The copies are on the same disk and hold no uploaded files, so they do not replace a backup of the whole disk."""
import asyncio
import logging
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from starlette.concurrency import run_in_threadpool

from backend.core.config import demo
from backend.core.database import DATA_DIR, DB_PATH

FOLDER = DATA_DIR / "backups"
KEEP = 7
EVERY_SECONDS = 3600

log = logging.getLogger("smartclass.backup")


async def run():
    while not demo():  # a demo is thrown away
        try:
            await run_in_threadpool(copy_of_today)
        except Exception:
            log.exception("Could not copy the database, trying again in an hour")
        await asyncio.sleep(EVERY_SECONDS)


def copy_of_today():
    """Copies while people work: SQLite gives one consistent moment, also when somebody writes meanwhile."""
    file = FOLDER / f"smartclass-{datetime.now(timezone.utc):%Y-%m-%d}.db"
    if file.exists():
        return
    FOLDER.mkdir(mode=0o700, exist_ok=True)
    unfinished = file.with_suffix(".part")
    unfinished.unlink(missing_ok=True)
    with closing(sqlite3.connect(DB_PATH, timeout=15)) as source, closing(sqlite3.connect(unfinished)) as target:
        source.backup(target)
    unfinished.replace(file)
    for old in sorted(FOLDER.glob("smartclass-*.db"))[:-KEEP]:
        old.unlink()
