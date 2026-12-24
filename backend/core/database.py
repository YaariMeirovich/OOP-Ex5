"""SQLite connection. All runtime data (database, uploads, slides, reports) lives in one folder."""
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
                         "To start with an empty one, set SMARTCLASS_DATA_DIR to a new folder (see docs/running.md).\n")
    old = ROOT_DIR / "smartclass.db"
    if old.exists() and not DB_PATH.exists():
        print(f"Note: {old} is from an older version and is not used. The new data is in {DATA_DIR}", file=sys.stderr)


def create_tables():
    refuse_older_version()
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
