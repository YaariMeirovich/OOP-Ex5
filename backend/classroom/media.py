"""Slide decks (PDF/PPTX to private images) and the optional Zoom meeting and transcript."""
import errno
import hmac
import json
import logging
import os
import re
import shutil
import subprocess
import time
import zipfile
from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import quote, urljoin, urlsplit

import httpx
import pypdfium2 as pdf
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import FileResponse
from pypdf import PdfReader
from sqlalchemy import update
from starlette.concurrency import run_in_threadpool

from backend.core import hub, models
from backend.core.config import services_allowed
from backend.core.database import DATA_DIR, SessionLocal
from backend.services.pdf_lines import HEBREW, page_text

router = APIRouter(tags=["zoom"])
log = logging.getLogger("smartclass.media")
MAX_DECK, MAX_SLIDES = 20 * 1024 * 1024, 100
MAX_SLIDE_TEXT = 4000
MAX_UNZIPPED = 150_000_000
MAX_TRANSCRIPT, MAX_WEBHOOK = 5_000_000, 1_000_000
_render_lock = Lock()  # PDFium is not thread safe


class DraftSlides(int):
    """The number of a lecture in preparation, where the functions of this file take the number of a lecture."""


def folder(session_id: int) -> Path:
    return DATA_DIR / "media" / f"{'draft-' if isinstance(session_id, DraftSlides) else ''}{int(session_id)}"


def remove(session_id: int):
    shutil.rmtree(folder(session_id), ignore_errors=True)


def copy_to_lecture(draft_id: int, session_id: int):
    """The slides that were prepared become the slides of the lecture. A copy: if the server stops before the database is
    saved, the prepared lecture is still whole."""
    remove(session_id)
    shutil.copytree(folder(DraftSlides(draft_id)), folder(session_id))


def key_sentences(text: str, count=3, limit=350) -> str:
    """Extractive summary, not AI: the sentences that share the most repeated words, in original order."""
    sentences = list(dict.fromkeys(s.strip() for s in re.split(r"(?<=[.!?])\s+|[\r\n]+", text) if s.strip()))
    words = [set(re.findall(r"\w{4,}", s.lower())) for s in sentences]
    frequency = Counter(w for group in words for w in group)
    scores = [sum(frequency[w] for w in group) / max(1, len(group)) ** .5 for group in words]
    chosen = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:count]
    # Slide bullets often have no full stop; without one, two of them would read as a single sentence.
    result = " ".join(s if s[-1] in ".!?:;…" else s + "." for s in (sentences[i] for i in sorted(chosen)))
    return result if len(result) <= limit else result[:limit - 1] + "…"


def letter_size(page_text, box) -> float:
    """The size of the font at this box. The height of a box says less: it depends on the letters in it."""
    at = pdf.raw.FPDFText_GetCharIndexAtPos(
        page_text, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, box[2] - box[0], box[3] - box[1]
    )
    matrix = pdf.raw.FS_MATRIX()
    if at < 0 or not pdf.raw.FPDFText_GetMatrix(page_text, at, matrix):
        return 0
    return pdf.raw.FPDFText_GetFontSize(page_text, at) * (matrix.c ** 2 + matrix.d ** 2) ** .5


def title_line(boxes: list[tuple], start: tuple) -> tuple:
    """The whole line around one box. A Hebrew line often arrives as one box for each letter."""
    left, bottom, right, top = start
    room = top - bottom  # a wider gap is another column
    line = sorted(box for box in boxes if bottom <= (box[1] + box[3]) / 2 <= top)
    for box in [*line, *reversed(line)]:
        if box[0] - right <= room and left - box[2] <= room:
            left, bottom, right, top = min(left, box[0]), min(bottom, box[1]), max(right, box[2]), max(top, box[3])
    return left, bottom, right, top


def slide_title(page_text) -> str:
    """The biggest line on the slide, because many decks start with a small running header. A long title goes on in the next
    line."""
    boxes = [page_text.get_rect(number) for number in range(min(page_text.count_rects(), 400))]
    if not boxes:
        return ""
    sizes = {box: letter_size(page_text, box) for box in boxes}
    # A big bullet or a quotation mark is a small box in a big font, and not a title.
    best = max(boxes, key=lambda box: (round(sizes[box]) if box[3] - box[1] > sizes[box] / 3 else 0, box[3] - box[1]))
    size, lines = sizes[best], [title_line(boxes, best)]
    for step in (1, -1):  # the lines above it, and then the lines below it
        edge = lines[0] if step == 1 else lines[-1]
        while size and len(lines) < 5:
            near = [box for box in boxes if 0 < step * ((box[1] + box[3]) - (edge[1] + edge[3])) / 2 <= 1.7 * size
                    and (box[1] >= edge[3] - size / 3 if step == 1 else box[3] <= edge[1] + size / 3)
                    and box[0] < edge[2] and box[2] > edge[0] and abs(sizes[box] - size) <= size / 30]
            if not near:
                break
            edge = title_line(boxes, max(near, key=lambda box: box[3] - box[1]))
            lines = [edge, *lines] if step == 1 else [*lines, edge]
    if len(lines) > 3:  # all the text of this slide has one size
        lines = [title_line(boxes, best)]
    return " ".join(" ".join(page_text.get_text_bounded(*line) for line in lines).split())[:200]


def in_reading_order(data: bytes, texts: list[str], titles: list[str]):
    """Hebrew slides once more, with the brackets, the numbers and the code in their places: "מחסנית (Stack)" came as ")Stack(
    מחסנית". Changes the two lists. A title stays as it is when no line of the slide has the same letters."""

    def letters(text):
        return sorted(re.findall(r"\w", text))
    numbers = [number for number, text in enumerate(texts) if HEBREW.search(text)]
    if not numbers:
        return
    try:
        pages, until = PdfReader(BytesIO(data)).pages, time.monotonic() + 15
        for number in numbers:
            if time.monotonic() > until:  # the lecturer waits for the upload
                break
            page = pages[number]
            better = page_text(page.extract_text() or "", lambda page=page: page.extract_text(extraction_mode="layout"))
            if letters(better) != letters(texts[number]) and len(texts[number]) < MAX_SLIDE_TEXT // 2:
                continue  # something is missing in one of them
            texts[number] = " ".join(better.split())[:MAX_SLIDE_TEXT]
            lines = better.split("\n")
            parts = (" ".join(" ".join(lines[at:at + count]).split()) for count in (1, 2, 3) for at in range(len(lines)))
            titles[number] = next((part for part in parts if letters(part) == letters(titles[number])), titles[number])
    except Exception as error:  # the slides themselves are fine, and the texts of before stay
        log.info("The Hebrew lines of a deck could not be read: %s", type(error).__name__)


# ---- Slides ----
def convert_pptx(staging: Path, data: bytes) -> bytes:
    binary = os.getenv("SOFFICE") or shutil.which("soffice")
    if not binary:
        raise HTTPException(503, {"code": "NO_LIBREOFFICE", "message":
                                  "PowerPoint files need LibreOffice on the server. Export the deck to PDF and retry."})
    source = staging / "slides.pptx"
    source.write_bytes(data)
    with zipfile.ZipFile(source) as archive:
        if ("ppt/presentation.xml" not in archive.namelist()
                or sum(entry.file_size for entry in archive.infolist()) > MAX_UNZIPPED):
            raise HTTPException(422, "Invalid or oversized PowerPoint file")
    subprocess.run([binary, "-env:UserInstallation=" + (staging / "profile").as_uri(), "--headless",
                    "--convert-to", "pdf", "--outdir", str(staging), str(source)],
                   timeout=60, check=True, capture_output=True)
    return (staging / "slides.pdf").read_bytes()


def save_deck(session_id: int, filename: str, data: bytes) -> int:
    """Render every slide to PNG and keep its text. A failed upload leaves nothing behind."""
    if len(data) > MAX_DECK:
        raise HTTPException(413, "Maximum deck size is 20 MB")
    suffix = Path(filename or "").suffix.lower()
    if suffix not in (".pdf", ".pptx"):
        raise HTTPException(415, "Use a PDF or PPTX file")
    target = folder(session_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    texts, titles = [], []
    with TemporaryDirectory(dir=target.parent, ignore_cleanup_errors=True) as temp:
        staging = Path(temp)
        images = staging / "images"
        images.mkdir()
        try:
            if suffix == ".pptx":
                data = convert_pptx(staging, data)
            with _render_lock, pdf.PdfDocument(data) as document:
                if not 1 <= len(document) <= MAX_SLIDES:
                    raise HTTPException(422, f"Use a deck with 1-{MAX_SLIDES} slides")
                for number, page in enumerate(document, 1):
                    scale = 1440 / max(1, *page.get_size())
                    page.render(scale=scale).to_pil().save(images / f"{number}.png")
                    page_text = page.get_textpage()
                    texts.append(" ".join(page_text.get_text_bounded()[:MAX_SLIDE_TEXT].split()))
                    titles.append(slide_title(page_text))
                    page.close()
            in_reading_order(data, texts, titles)
            (images / "slides.json").write_text(json.dumps(texts), encoding="utf-8")
            (images / "titles.json").write_text(json.dumps(titles), encoding="utf-8")
        except (pdf.PdfiumError, OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
            if getattr(error, "errno", None) == errno.ENOSPC:
                raise  # the deck is fine, and app.py says that there is no space
            log.warning("Deck rejected: %s", type(error).__name__)
            raise HTTPException(422, "Cannot read this deck. Try an unlocked PDF.") from error
        remove(session_id)
        images.rename(target)
    return len(texts)


def deck_revision(session_id: int) -> str:
    """Another one for every upload. It is part of the address of a slide, so new slides never come from the browser's memory."""
    path = folder(session_id) / "slides.json"
    return format(path.stat().st_mtime_ns // 1000, "x") if path.is_file() else ""


def slide_image(session_id: int, number: int) -> FileResponse:
    path = folder(session_id) / f"{int(number)}.png"
    if not path.is_file():
        raise HTTPException(404, "Slide not found")
    # Moving back to a slide does not download it again. Replaced slides have another address (deck_revision).
    return FileResponse(path, media_type="image/png", headers={
        "Cache-Control": "private, max-age=600", "Vary": "Cookie"})  # another login on this computer asks again


def slide_texts(session_id: int) -> list[str]:
    path = folder(session_id) / "slides.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []


def slide_names(session_id: int) -> list[str]:
    """The titles of the slides; a deck of an earlier version has only its texts."""
    path = folder(session_id) / "titles.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else slide_texts(session_id)


# ---- Zoom (optional) ----
def zoom_settings() -> list[str | None]:
    return [os.getenv("ZOOM_" + name) for name in ("ACCOUNT_ID", "CLIENT_ID", "CLIENT_SECRET", "HOST")]


def zoom_ready() -> bool:
    return services_allowed() and all(zoom_settings())


def is_zoom_url(url) -> bool:
    try:
        parts = urlsplit(url)
        return parts.scheme == "https" and bool(re.fullmatch(r"([a-z0-9-]+\.)*zoom\.us", parts.hostname or ""))
    except (TypeError, ValueError, AttributeError):
        return False


def create_meeting(title: str) -> tuple[str, str]:
    """Returns (meeting id, join link)."""
    account, client, secret, host = zoom_settings()
    if not zoom_ready():
        raise HTTPException(503, "Zoom is not configured on the server")
    try:
        token = httpx.post("https://zoom.us/oauth/token", auth=(client, secret), timeout=15,
                           data={"grant_type": "account_credentials", "account_id": account}
                           ).raise_for_status().json()["access_token"]
        meeting = httpx.post(f"https://api.zoom.us/v2/users/{quote(host, safe='')}/meetings", timeout=15,
                             headers={"Authorization": f"Bearer {token}"},
                             json={"topic": title[:200], "type": 2, "settings": {"auto_recording": "cloud"}}
                             ).raise_for_status().json()
        if not is_zoom_url(meeting["join_url"]):
            raise ValueError("unexpected join link")
        return str(meeting["id"]), meeting["join_url"]
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        log.warning("Zoom meeting failed: %s", type(error).__name__)
        raise HTTPException(502, "Zoom did not create the meeting. Try again.") from error


def download_transcript(url: str, token: str) -> str:
    """Every hop must be a Zoom address: a redirect must not carry the token to another host."""
    for _ in range(5):
        if not is_zoom_url(url):
            raise ValueError("not a Zoom address")
        with httpx.stream("GET", url, headers={"Authorization": f"Bearer {token}"}, follow_redirects=False,
                          timeout=20) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            response.raise_for_status()
            content = bytearray()
            for chunk in response.iter_bytes():
                content.extend(chunk)
                if len(content) > MAX_TRANSCRIPT:
                    raise ValueError("transcript too large")
            return content.decode("utf-8-sig")
    raise ValueError("too many redirects")


def transcript_text(vtt: str) -> str:
    lines = vtt.splitlines()
    if not lines or not lines[0].startswith("WEBVTT"):
        raise ValueError("not a WebVTT file")
    spoken = [line.strip() for line in lines[1:] if "-->" not in line and not line.strip().isdigit()]
    # Zoom writes "Speaker Name: words". Names of students do not belong in a class summary.
    return " ".join(re.sub(r"^[^:]{1,60}:\s+", "", line) for line in spoken if line)


def save_transcript(session_id: int, url: str, token: str):
    try:
        summary = key_sentences(transcript_text(download_transcript(url, token)), 8, 1500)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError) as error:
        log.warning("Zoom transcript of lecture %s unavailable: %s", session_id, type(error).__name__)
        return
    with SessionLocal.begin() as db:  # the first transcript wins, also when Zoom repeats the event
        db.execute(update(models.Session).where(models.Session.id == session_id,
                                                models.Session.transcript_summary.is_(None)
                                                ).values(transcript_summary=summary))
    hub.publish(session_id)


def lecture_waiting_for_transcript(meeting_id: str) -> int | None:
    with SessionLocal() as db:
        return db.query(models.Session.id).filter_by(zoom_meeting_id=meeting_id, transcript_summary=None).scalar()


@router.post("/api/zoom/webhook")
async def webhook(request: Request, tasks: BackgroundTasks):
    """Called by Zoom, not by a signed-in user. The HMAC signature is the only proof of origin."""
    secret = os.getenv("ZOOM_WEBHOOK_SECRET", "").encode() if services_allowed() else b""
    stamp = request.headers.get("x-zm-request-timestamp", "")
    if not secret or not re.fullmatch("[0-9]{10}", stamp) or abs(time.time() - int(stamp)) > 300:
        raise HTTPException(401, "Invalid timestamp or missing configuration")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_WEBHOOK:
            raise HTTPException(413, "Event too large")
    expected = "v0=" + hmac.new(secret, f"v0:{stamp}:".encode() + body, "sha256").hexdigest()
    if not hmac.compare_digest(expected.encode(), request.headers.get("x-zm-signature", "").encode()):
        raise HTTPException(401, "Invalid signature")
    try:
        event = json.loads(body)
        payload = event["payload"]
        if event["event"] == "endpoint.url_validation":
            plain = payload["plainToken"]
            return {"plainToken": plain, "encryptedToken": hmac.new(secret, plain.encode(), "sha256").hexdigest()}
        if (event["event"] == "recording.transcript_completed"
                and payload["account_id"] == os.getenv("ZOOM_ACCOUNT_ID")):
            recording = payload["object"]
            session_id = await run_in_threadpool(lecture_waiting_for_transcript, str(recording["id"]))
            url = next((file["download_url"] for file in recording["recording_files"]
                        if file.get("file_type") == "TRANSCRIPT" and is_zoom_url(file.get("download_url"))), None)
            if session_id and url:
                tasks.add_task(save_transcript, session_id, url, event["download_token"])
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(400, "Unexpected event format") from None
    return {"ok": True}
