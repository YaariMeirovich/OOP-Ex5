"""SQLite connection. All runtime data (database, uploads, slides, reports) lives in one folder."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from config import ROOT_DIR, demo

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


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
