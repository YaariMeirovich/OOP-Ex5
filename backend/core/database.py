"""SQLite connection. All runtime data (database, uploads, slides) lives in one folder."""
import sys

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.core.config import ROOT_DIR, demo

DATA_DIR = ROOT_DIR / ("demo" if demo() else "real")  # demo accounts never open the real database
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "smartclass.db"

# The pool is larger than Starlette's 40 worker threads, so requests never wait for a connection.
engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}", pool_size=50, max_overflow=20,
                       connect_args={"check_same_thread": False, "timeout": 15})


@event.listens_for(engine, "connect")
def _pragmas(connection, _record):
    cursor = connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(autoflush=False, bind=engine)
Base = declarative_base()


def refuse_older_version():
    """A database of an older version is never changed: the server stops and says why."""
    found = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if found.has_table(table.name):
            missing = {column.name for column in table.columns} - {c["name"] for c in found.get_columns(table.name)}
            if missing:
                sys.exit(f"\nThis database is from an older version of SmartClass Live. Nothing in it was changed:\n  {DB_PATH}\n"
                         "To start with an empty one, set SMARTCLASS_DATA_DIR to a new folder (see docs/guides/running.md).\n")
    old = ROOT_DIR / "smartclass.db"
    if old.exists() and not DB_PATH.exists():
        print(f"Note: {old} is from an older version and is not used. The new data is in {DATA_DIR}", file=sys.stderr)


def forgotten_tables():
    """Tables of features that an earlier version had. Nothing reads them, and their rows stay as they are.

    A course or a lecture can still be deleted: a trigger first removes the rows there that belong to it."""
    found = inspect(engine)
    old = set(found.get_table_names()) - set(Base.metadata.tables)
    with engine.begin() as connection:
        for table in sorted(old):
            for key in found.get_foreign_keys(table):
                if key["options"].get("ondelete") or len(key["constrained_columns"]) != 1:
                    continue  # SQLite takes care of it
                parent, column, target = key["referred_table"], key["constrained_columns"][0], key["referred_columns"][0]
                connection.exec_driver_sql(
                    f'CREATE TRIGGER IF NOT EXISTS "forget_{table}_{column}" BEFORE DELETE ON "{parent}" '
                    f'BEGIN DELETE FROM "{table}" WHERE "{column}" = OLD."{target}"; END')


def create_tables():
    refuse_older_version()
    forgotten_tables()
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
