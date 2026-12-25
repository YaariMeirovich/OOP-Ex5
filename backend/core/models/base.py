"""What every table uses."""
from datetime import datetime, timezone

from sqlalchemy.orm import relationship

from backend.core.database import Base

__all__ = ["Base", "children", "utcnow"]


def utcnow() -> datetime:
    """Naive UTC, the format SQLite stores."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def children(name, parent):
    """Rows that are deleted with their parent."""
    return relationship(name, back_populates=parent, cascade="all, delete-orphan")
