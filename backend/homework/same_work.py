"""Do two submissions hold the same work? Asked when the lecturer imported a repository and the student handed in too.

The way of packing does not matter: a ZIP from GitHub, a ZIP made by hand and separate files can hold the same work.
So only the contents of the files are compared, without folders and names, and without what tools leave behind."""
import hashlib
import logging
import zipfile
import zlib
from functools import lru_cache
from pathlib import Path

from sqlalchemy.orm import Session

from backend.core import models
from backend.services import uploads

log = logging.getLogger("smartclass.same_work")
MAX_FILES, MAX_UNPACKED = 20_000, 300 * 1024 * 1024
LEFTOVERS = {".ds_store", "thumbs.db", "desktop.ini"}


def content_of(name: str, raw: bytes) -> bytes:
    """Git on Windows changes the ends of the lines, and some editors add a mark at the start. The text is still the same."""
    if Path(name).suffix.lower() not in uploads.TEXT_FILES:
        return raw
    return raw.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n").rstrip()


def matters(entry: zipfile.ZipInfo) -> bool:
    path = Path(entry.filename)
    return not entry.is_dir() and not uploads.SKIPPED_FOLDERS & set(path.parts) and path.name.lower() not in LEFTOVERS


@lru_cache(maxsize=1024)  # a stored file never changes: every upload gets a new name
def fingerprint(stored: str) -> tuple[str, ...] | None:
    """One sign for each file that is not empty. None when the files cannot be read, and then nothing is the same as it."""
    path = uploads.path_of(stored)
    if not path:
        return None
    try:
        if path.suffix.lower() != ".zip":
            contents = [content_of(path.name, path.read_bytes())]
            return tuple(hashlib.sha256(content).hexdigest() for content in contents if content) or None
        with zipfile.ZipFile(path) as archive:
            entries = [entry for entry in archive.infolist() if matters(entry)]
            if len(entries) > MAX_FILES or sum(entry.file_size for entry in entries) > MAX_UNPACKED:
                return None
            contents = (content_of(entry.filename, archive.read(entry)) for entry in entries)
            return tuple(sorted(hashlib.sha256(content).hexdigest() for content in contents if content)) or None
    except (OSError, ValueError, RuntimeError, NotImplementedError, EOFError, zipfile.BadZipFile, zlib.error) as error:
        log.info("A submission could not be compared: %s", type(error).__name__)  # damaged, or locked with a password
        return None


def same(one: str, other: str) -> bool:
    found = fingerprint(one)
    return found is not None and found == fingerprint(other)


def prepare(db: Session, assignment_id: int, email: str, stored: str):
    """Read the files before the database is locked, so that a large repository does not hold up the others."""
    before = db.query(models.Submission.stored_path).filter_by(assignment_id=assignment_id, student_email=email).scalar()
    if before:
        fingerprint(before)
        fingerprint(stored)
