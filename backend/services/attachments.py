"""The files that Gemini has to look at by itself: pictures, and a PDF whose pages were scanned."""
import base64
import io
import logging
from pathlib import Path

from fastapi import HTTPException

from backend.services import pictures, uploads

log = logging.getLogger("smartclass.attachments")

MAX_PDF = 15 * 1024 * 1024


def sendable_pdf(stored: str | None) -> Path | None:
    path = uploads.path_of(stored)
    return path if path and path.suffix.lower() == ".pdf" and path.stat().st_size <= MAX_PDF else None


def pdf_part(stored: str | None) -> dict | None:
    """Attach a PDF directly, so Gemini can read scanned pages that text extraction misses."""
    path = sendable_pdf(stored)
    return path and {"inline_data": {"mime_type": "application/pdf",
                                     "data": base64.b64encode(path.read_bytes()).decode("ascii")}}


def picture_parts(stored: str | None) -> list[dict]:
    """Photos of the notebook and screenshots, small and without their metadata."""
    parts = []
    for picture in uploads.pictures_in(stored):
        try:
            parts += pictures.pages_for_gemini(io.BytesIO(picture))
        except HTTPException:
            log.info("A picture of a submission could not be opened")
    return parts


def answer_files(stored: str | None, has_text: bool) -> list[dict]:
    """What Gemini has to look at by itself: pictures always, and a PDF when no text was found in it."""
    pdf = None if has_text else pdf_part(stored)
    return [pdf] if pdf else picture_parts(stored)


def brief_files(stored: str | None) -> list[dict]:
    """The assignment as the lecturer made it: the PDF, or the drawings in a Word file, or a photo of the page."""
    pdf = pdf_part(stored)
    return [pdf] if pdf else picture_parts(stored)
