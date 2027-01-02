"""Homework files: limited streaming uploads, safe names, storage and text extraction."""
import codecs
import io
import itertools
import json
import logging
import re
import shutil
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Request
from starlette.datastructures import UploadFile

from backend.core.common import require
from backend.core.rules import visible
from backend.core.database import DATA_DIR
from backend.services import pdf_lines, pdf_pictures, pictures, word_text

ROOT = DATA_DIR / "uploads"
TEXT_FILES = {
    ".txt",
    ".md",
    ".py",
    ".java",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".html",
    ".css",
    ".json",
    ".csv",
    ".cpp",
    ".c",
    ".h",
    ".hpp",
    ".cs",
    ".sql",
    ".xml",
    ".ipynb",
    ".toml",
    ".ini",
    ".cfg",
    ".yml",
    ".yaml",
    ".properties",
    ".gradle",
    ".kts",
    ".kt",
    ".go",
    ".rs",
    ".rb",
    ".php",
    ".swift",
    ".scala",
    ".sh",
    ".bat",
    ".ps1",
    ".cc",
    ".cxx",
    ".hh",
    ".fxml",
    ".rst",
    ".vue",
    ".scss",
}
NOT_CODE = {".txt", ".md", ".rst", ".json", ".csv", ".xml", ".toml", ".ini", ".cfg", ".yml", ".yaml", ".properties"}
PICTURES = pictures.FILE_ENDINGS  # a photo of the notebook, or a screenshot
VIEW_TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
              # what a browser shows by itself. Code is shown, never run
              **dict.fromkeys(TEXT_FILES, "text/plain; charset=utf-8")}
ALLOWED_FILES = TEXT_FILES | PICTURES | {".pdf", ".docx", ".zip"}
MAX_UPLOAD = 50 * 1024 * 1024  # ZIPs often include data files; only text and code inside is sent to the AI
FORM_OVERHEAD = 2 * 1024 * 1024  # form fields and multipart headers
MAX_BODY = 510 * 1024 * 1024  # for upload routes, whose own limit is smaller and applied by read_form
MAX_TEXT = 45_000
# ZIP limits: a small archive must not be able to fill the memory.
ZIP_ENTRIES, ZIP_TEXT, ZIP_TOTAL = 300, 600_000, 60_000_000
ZIP_TEXT_ENTRY, ZIP_DOCUMENT_ENTRY, ZIP_RATIO = 220_000, 15_000_000, 80
OUTPUT_TEXT = 3000       # characters of what one cell of a notebook printed
MOST_PICTURES = 12       # of one work that the AI sees: a student hands in up to 10 files
ZIP_DOCUMENTS = 10       # PDF and DOCX files opened inside one ZIP; reading them is the slow part
ZIPS_INSIDE, ZIP_INSIDE = 3, 20_000_000  # ZIP files opened inside one ZIP, and the size of each
DOCX_XML = 5_000_000     # the part of a DOCX that is read
# Files that a tool wrote. They would push the student's own code out of what the reviewer reads.
GENERATED = re.compile(r"(^|/)(package-lock\.json|npm-shrinkwrap\.json)$|\.min\.(js|css)$", re.IGNORECASE)
DATA_FILES = {".json", ".csv", ".xml", ".css"}  # read last, after code and documents
DOS_HEBREW = str.maketrans(bytes(range(0x80, 0x9B)).decode("cp437"), bytes(range(0x80, 0x9B)).decode("cp862"))
SKIPPED_FOLDERS = {"__MACOSX", "node_modules", ".git", ".venv", "venv", "__pycache__", ".idea", ".vscode", ".gradle"}

log = logging.getLogger("smartclass.uploads")


@asynccontextmanager
async def form_of(request: Request, max_bytes: int, max_files: int, too_large: str):
    """The form of an upload. Its temporary copies are deleted at the end, also after a refusal."""
    form = await read_form(request, max_bytes, max_files, too_large)
    try:
        yield form
    finally:
        await form.close()


async def read_form(request: Request, max_bytes: int, max_files: int, too_large: str):
    """Parse a multipart form, refusing a body over the limit while it arrives.

    Routes call this themselves instead of declaring File(...), because FastAPI would otherwise
    receive the whole upload before it checks who is sending it."""
    limit = max_bytes + FORM_OVERHEAD
    length = request.headers.get("content-length", "")
    require(not length.isdecimal() or int(length) <= limit, 413, too_large)
    received = 0

    async def receive():
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        require(received <= limit, 413, too_large)
        return message

    return await Request(request.scope, receive).form(max_files=max_files, max_fields=20)


def form_files(form, *names) -> list[UploadFile]:
    return [f for name in names for f in form.getlist(name) if isinstance(f, UploadFile) and f.filename]


def form_text(form, name: str, limit: int, label: str) -> str:
    value = form.get(name, "")
    value = visible(value.replace("\r\n", "\n")) if isinstance(value, str) else ""  # browsers send CRLF
    require(len(value) <= limit, 400, f"{label} is limited to {limit} characters")
    return value


def safe_name(filename: str | None) -> str:
    """File name without folders, control or text-direction characters, short enough to store."""
    name = re.split(r"[\\/]", filename or "")[-1]
    name = re.sub(r'[\x00-\x1f\x7f<>:"|?*\u200e\u200f\u202a-\u202e\u2066-\u2069]', "_", name).strip(" .") or "file"
    path = Path(name)
    return path.stem[:150] + path.suffix[:10]


def check(files: list[UploadFile]) -> list[str]:
    """Validate type and size; returns safe, unique names."""
    names, total = [], 0
    for upload in files:
        name = safe_name(upload.filename)
        path = Path(name)
        require(path.suffix.lower() in ALLOWED_FILES, 415,
                f"Unsupported file type: {name}. Use PDF, DOCX, ZIP, a picture, text or source code")
        require(upload.size, 400, f"{name} is empty")
        if path.suffix.lower() in PICTURES:
            require(upload.size <= pictures.MAX_BYTES, 413, f"{name} is too large. A picture can be up to 12 MB")
            require(pictures.can_open(upload.file), 422, f"{name} could not be opened as a picture. Use JPG, PNG or WebP")
        total += upload.size
        number = 1
        while name.lower() in {n.lower() for n in names}:  # two files with the same name
            number += 1
            name = f"{path.stem} ({number}){path.suffix}"
        names.append(name)
    require(total <= MAX_UPLOAD, 413, "All files together must be under 50 MB")
    return names


def store(files: list[UploadFile], prefix: str) -> tuple[str, str, str, str | None]:
    """Save one file, or several packed into one ZIP. Returns (stored name, shown name, text, note)."""
    names = check(files)
    ROOT.mkdir(parents=True, exist_ok=True)
    several = len(files) > 1
    stored = f"{prefix}-{uuid.uuid4().hex}{'.zip' if several else Path(names[0]).suffix.lower()}"
    try:
        if several:
            with zipfile.ZipFile(ROOT / stored, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, upload in zip(names, files):
                    with archive.open(name, "w") as target:
                        shutil.copyfileobj(upload.file, target)
        else:
            with (ROOT / stored).open("wb") as target:
                shutil.copyfileobj(files[0].file, target)
        text, note = extract_text(ROOT / stored)
    except Exception:
        remove(stored)
        raise
    shown = f"{len(files)} files: " + ", ".join(names) if several else names[0]
    return stored, shown if len(shown) <= 240 else shown[:239] + "…", text, note


def store_archive(stream, prefix: str) -> tuple[str, str, str | None]:
    """Save a ZIP that the server downloaded. Returns (stored name, text, note)."""
    ROOT.mkdir(parents=True, exist_ok=True)
    stored = f"{prefix}-{uuid.uuid4().hex}.zip"
    try:
        with (ROOT / stored).open("wb") as target:
            shutil.copyfileobj(stream, target)
        return stored, *extract_text(ROOT / stored)
    except Exception:
        remove(stored)
        raise


def rename(stored: str, prefix: str) -> str:
    """Another first word in the name of a stored file."""
    name = f"{prefix}-{uuid.uuid4().hex}{Path(stored).suffix}"
    (ROOT / stored).rename(ROOT / name)
    return name


def store_text(text: str, prefix: str, suffix: str) -> str:
    """A file of our own, for the examples."""
    ROOT.mkdir(parents=True, exist_ok=True)
    name = f"{prefix}-{uuid.uuid4().hex}{suffix}"
    (ROOT / name).write_text(text, encoding="utf-8")
    return name


def path_of(stored: str | None) -> Path | None:
    """Only the file name is kept in the database, so the data folder can be moved."""
    path = ROOT / Path(stored).name if stored else None
    return path if path and path.is_file() else None


def remove(stored: str | None):
    path = path_of(stored)
    try:
        if path:
            path.unlink()
    except OSError as exc:  # Windows refuses while somebody downloads the file
        log.warning("Could not delete %s: %s", path.name, type(exc).__name__)


def pictures_in(stored: str | None, limit: int = MOST_PICTURES) -> list[bytes]:
    """The pictures of a submission: the file itself, and those inside a ZIP, a Word file or a PDF. Many students paste photos of
    their notebook into a document, and its text alone would look like an empty work."""
    path = path_of(stored)
    if not path:
        return []
    with path.open("rb") as stream:
        return list(itertools.islice(_pictures(path.suffix.lower(), stream), limit))


def _pictures(extension: str, stream, inside_zip: bool = False):
    try:
        if extension in PICTURES:
            yield stream.read()
        elif extension == ".pdf":
            yield from pdf_pictures.of(stream.read())
        elif extension in (".docx", ".zip"):
            with zipfile.ZipFile(stream) as archive:
                yield from _pictures_of_archive(archive, extension == ".docx", inside_zip)
    except Exception:
        return  # damaged, or locked with a password: every kind of packing in a ZIP has an error of its own


def _pictures_of_archive(archive: zipfile.ZipFile, word: bool, inside_zip: bool):
    members = [(entry, place) for _, entry, place in _members(archive, 0 if word or inside_zip else ZIPS_INSIDE)
               if not word or entry.filename.startswith("word/media/")]
    if word:  # image2 comes before image10
        members.sort(key=lambda member: (len(member[0].filename), member[0].filename))
    yield from (
        place.read(entry)
        for entry, place in members
        if Path(entry.filename).suffix.lower() in PICTURES and entry.file_size <= pictures.MAX_BYTES
    )
    if word or inside_zip:
        return
    documents = [
        (entry, place)
        for entry, place in members
        if Path(entry.filename).suffix.lower() in (".docx", ".pdf") and entry.file_size <= ZIP_DOCUMENT_ENTRY
    ]
    for entry, place in documents[:ZIP_DOCUMENTS]:
        yield from _pictures(Path(entry.filename).suffix.lower(), io.BytesIO(place.read(entry)), inside_zip=True)


def shown_name(entry: zipfile.ZipInfo) -> str:
    """Older Windows programs write Hebrew names in the letters of DOS and do not say so, and Python reads Ç in place of א."""
    if entry.flag_bits & 0x800:  # the name says that it is UTF-8
        return entry.filename
    hebrew = entry.filename.translate(DOS_HEBREW)
    return hebrew if re.search("[א-ת]{2}", hebrew) else entry.filename


def _members(archive: zipfile.ZipFile, zips: int):
    """(shown name, entry, the archive that holds it) for every file, without the folders that tools fill. Students hand in
    code.zip beside a report, so up to this many ZIP files inside are opened too. Deeper ones are only named."""
    for entry in archive.infolist():
        if entry.is_dir() or SKIPPED_FOLDERS & set(Path(entry.filename).parts):
            continue
        name = shown_name(entry)
        if zips > 0 and name.lower().endswith(".zip") and entry.file_size <= ZIP_INSIDE:
            zips -= 1
            try:
                inside = zipfile.ZipFile(io.BytesIO(archive.read(entry)))
                yield from ((f"{name}/{inner}", *found) for inner, *found in _members(inside, 0))
                continue
            except Exception:
                pass  # damaged, or locked with a password: it is named like a file that cannot be read
        yield name, entry, archive


def files_in(stored: str | None) -> list[str]:
    """The names of all the files of a submission that is a ZIP, without the folders that tools fill."""
    path = path_of(stored)
    if not path or path.suffix.lower() != ".zip":
        return []
    try:
        with zipfile.ZipFile(path) as archive:
            return [name for name, *_ in _members(archive, ZIPS_INSIDE)]
    except Exception:  # damaged
        return []


def has_code(stored: str | None) -> bool:
    return any(Path(name).suffix.lower() in TEXT_FILES - NOT_CODE for name in [stored or "", *files_in(stored)])


# ---- Text extraction ----
def decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    try:  # incremental: a character cut in half by the size limit is not an error
        return codecs.getincrementaldecoder("utf-8-sig")().decode(raw)
    except UnicodeDecodeError:
        return raw.decode("cp1255", errors="replace")  # older Windows files in Hebrew


def _pdf(stream) -> str:
    from pypdf import PdfReader
    parts, used = [], 0
    for page in PdfReader(stream).pages[:60]:
        parts.append(
            pdf_lines.page_text(page.extract_text() or "", lambda page=page: page.extract_text(extraction_mode="layout"))
        )
        used += len(parts[-1])
        if used > ZIP_TEXT:
            break
    return "\n".join(parts)


def _docx(stream) -> str:
    def part(name):
        with archive.open(name) as file:
            return file.read(DOCX_XML).decode("utf-8", errors="replace")
    with zipfile.ZipFile(stream) as archive:
        numbering = part("word/numbering.xml") if "word/numbering.xml" in archive.namelist() else ""
        return word_text.read(part("word/document.xml"), ZIP_TEXT, numbering)


def _notebook(raw: bytes) -> str:
    """The cells of a Jupyter notebook and the words they printed. In the file itself the code is hidden between long encoded
    plots."""

    def words(value) -> str:
        return (
            value
            if isinstance(value, str)
            else "".join(line for line in value if isinstance(line, str))
            if isinstance(value, list)
            else ""
        )

    try:
        parts = []
        for cell in json.loads(decode(raw))["cells"]:
            parts.append(("# --- code ---\n" if cell.get("cell_type") == "code" else "") + words(cell.get("source")))
            for output in cell.get("outputs") or []:
                shown = words(output.get("text")) or words((output.get("data") or {}).get("text/plain")) or " ".join(
                    words(output.get(name)) for name in ("ename", "evalue")).strip()
                if shown:
                    parts.append("# --- output ---\n" + shown[:OUTPUT_TEXT])
        return "\n\n".join(parts)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return decode(raw)  # not a notebook of today: whatever is written in it


def _readable(entry: zipfile.ZipInfo) -> bool:
    extension = Path(entry.filename).suffix.lower()
    limit = ZIP_DOCUMENT_ENTRY if extension in (".pdf", ".docx", ".ipynb") else ZIP_TEXT_ENTRY
    return (not entry.is_dir() and extension in ALLOWED_FILES - PICTURES - {".zip"} and not GENERATED.search(entry.filename)
            and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            and entry.file_size <= limit and entry.file_size <= ZIP_RATIO * max(1, entry.compress_size))


def _reading_order(entry: zipfile.ZipInfo) -> tuple[bool, bool]:
    """The README first and data last, so a limit on the length cuts what matters least."""
    path = Path(entry.filename)
    return path.suffix.lower() in DATA_FILES, not path.stem.lower().startswith("readme")


def _zip(stream) -> str:
    parts, characters, unpacked, documents = [], 0, 0, 0
    with zipfile.ZipFile(stream) as archive:
        readable = [member for member in _members(archive, ZIPS_INSIDE) if _readable(member[1])]
        for name, entry, place in sorted(readable, key=lambda member: _reading_order(member[1]))[:ZIP_ENTRIES]:
            unpacked += entry.file_size  # zipfile never returns more than this declared size
            if characters > ZIP_TEXT or unpacked > ZIP_TOTAL:
                break
            extension = Path(entry.filename).suffix.lower()
            documents += extension in (".pdf", ".docx")
            if extension in (".pdf", ".docx") and documents > ZIP_DOCUMENTS:
                continue
            try:
                raw = place.read(entry)
                content = (_pdf(io.BytesIO(raw)) if extension == ".pdf" else _docx(io.BytesIO(raw)) if extension == ".docx"
                           else _notebook(raw) if extension == ".ipynb" else decode(raw))
            except Exception:  # one damaged or encrypted file does not hide the others
                continue
            content = content[:ZIP_TEXT_ENTRY]
            characters += len(content)
            parts.append(f"\n### {name}\n{content}")
    return "\n".join(parts)


def extract_text(path: Path, limit: int = MAX_TEXT) -> tuple[str, str | None]:
    """Returns (text, note). The note explains why there is no text."""
    extension = path.suffix.lower()
    if extension in PICTURES:
        return "", None  # a picture has no text, and Gemini looks at the picture itself
    try:
        with path.open("rb") as stream:
            if extension in (".pdf", ".docx", ".zip"):
                text = {".pdf": _pdf, ".docx": _docx, ".zip": _zip}[extension](stream)
            elif extension == ".ipynb":
                text = _notebook(stream.read(ZIP_DOCUMENT_ENTRY))
            else:
                text = decode(stream.read(limit * 4))
    except Exception as exc:
        return "", f"Could not extract document text: {type(exc).__name__}"
    text = text.replace("\x00", "").strip()[:limit]
    return text, None if text or pictures_in(
        path.name
    ) else "No machine-readable text found; scanned PDFs or binary files need conversion"


def can_view(stored: str | None) -> bool:
    """A browser shows such a file by itself, so nobody has to download it first."""
    return Path(stored or "").suffix.lower() in VIEW_TYPES
