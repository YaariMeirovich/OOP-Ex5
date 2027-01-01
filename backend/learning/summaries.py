"""Lecture summaries: from a recording (summary_job.py, in the background) or written by the lecturer."""
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth
from backend.core import hub
from backend.core.common import is_lecturer, lecture_for_lecturer, lecture_for_member, refuse, require, write_lock
from backend.learning.summary_job import MAX_SUMMARY, Recording, SummaryJob
from backend.services import ai
from backend.services.uploads import MAX_BODY, form_files, form_text, read_form

router = APIRouter(tags=["summaries"])

MAX_VIDEO = 500 * 1024 * 1024
TOO_LARGE = "The video is larger than 500 MB. Compress it or upload a shorter part"
VIDEO_MIME = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".mpeg": "video/mpeg",
              ".mpg": "video/mpeg", ".avi": "video/avi", ".wmv": "video/wmv", ".3gp": "video/3gpp"}
YOUTUBE = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


def youtube_link(url: str) -> str | None:
    """Rebuild a clean link from the video id, so no other address can reach Gemini."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
    except ValueError:
        return None
    if parsed.scheme != "https" or host not in YOUTUBE:
        return None
    parts = parsed.path.strip("/").split("/")
    if host == "youtu.be":
        video = parts[0]
    elif parts[0] in ("live", "shorts", "embed") and len(parts) > 1:
        video = parts[1]
    else:
        video = parse_qs(parsed.query).get("v", [""])[0] if parts[0] == "watch" else ""
    return f"https://www.youtube.com/watch?v={video}" if re.fullmatch(r"[\w-]{11}", video, re.ASCII) else None


def _check(db, session_id: int, user) -> str | None:
    lecture = lecture_for_lecturer(db, session_id, user)
    require(ai.ready(), 503, "Gemini API key is not configured. Add GEMINI_API_KEY to the server's environment "
                             "variables, or write the summary yourself")
    SummaryJob.require_free(session_id)
    before = lecture.ai_summary
    db.close()  # do not hold a connection during a long upload
    return before


def _transcript_text(db, session_id: int, user) -> str:
    transcript = lecture_for_lecturer(db, session_id, user).transcript
    require(transcript and transcript.text, 400, "This lecture has no transcript yet")
    return transcript.text


@router.post("/api/sessions/{session_id}/summarize-transcript")
async def summarize_transcript(session_id: int, user: auth.CurrentUser, db: auth.Db):
    """Write the summary again, or after it failed, without sending the recording a second time."""
    text = await run_in_threadpool(_transcript_text, db, session_id, user)
    before = await run_in_threadpool(_check, db, session_id, user)
    SummaryJob(session_id, before, transcript=text).start(user.email)
    return {"message": "Summary started", "state": "running"}


@router.post("/api/sessions/{session_id}/summarize-video", max_body_size=MAX_BODY)
async def summarize_video(session_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: file, or video_url with a public YouTube link."""
    await run_in_threadpool(_check, db, session_id, user)
    form = await read_form(request, MAX_VIDEO, 1, TOO_LARGE)
    handed_over = False
    try:
        videos, url = form_files(form, "file"), form_text(form, "video_url", 500, "The link")
        video, link, mime = None, None, "video/mp4"
        if videos:
            video = videos[0]
            mime = VIDEO_MIME.get(Path(video.filename).suffix.lower())
            require(mime, 415, "Please upload MP4, WebM, MOV, MPEG, AVI, WMV or 3GP video")
            require(video.size, 400, "The video file is empty")
            require(video.size <= MAX_VIDEO, 413, TOO_LARGE)
        else:
            require(url, 400, "Upload a video or provide a public YouTube link")
            link = youtube_link(url)
            require(link, 422, "Only public YouTube links are supported directly. "
                               "Download other recordings and upload the video file")
        before = await run_in_threadpool(_check, db, session_id, user)  # things may change during the upload
        SummaryJob(session_id, before, Recording(mime, video, link)).start(user.email)
        handed_over = True
    finally:
        if not handed_over:
            await form.close()
    return {"message": "Summary started", "state": "running"}


@router.get("/api/sessions/{session_id}/summary-job")
def summary_job(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    job = SummaryJob.newest.get(session_id)
    if not job:
        return {"state": "idle", "stage": None, "error": None, "stage_elapsed": 0, "elapsed": 0}
    return job.view(for_lecturer=is_lecturer(db, lecture, user))


@router.get("/api/sessions/{session_id}/transcript")
def get_transcript(session_id: int, user: auth.CurrentUser, db: auth.Db):
    """For the lecturer only: students are heard in it."""
    transcript = lecture_for_lecturer(db, session_id, user).transcript
    return {"text": transcript and transcript.text, "complete": bool(transcript and transcript.complete)}


@router.get("/api/sessions/{session_id}/summary")
def get_summary(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    return {"summary": lecture.ai_summary, "transcript_summary": lecture.transcript_summary,
            "has_transcript": lecture.transcript is not None and is_lecturer(db, lecture, user)}


class SummaryText(BaseModel):
    text: str = Field(max_length=MAX_SUMMARY)
    seen: str | None = None  # the summary on the page when the writing started


@router.post("/api/sessions/{session_id}/summary")
def save_summary(session_id: int, body: SummaryText, user: auth.CurrentUser, db: auth.Db):
    lecture_for_lecturer(db, session_id, user)
    with write_lock(db):
        lecture = lecture_for_lecturer(db, session_id, user)
        if body.seen is not None and body.seen != (lecture.ai_summary or ""):
            refuse(409, "CHANGED", "The summary changed meanwhile and is shown above. Save again to replace it with your text")
        lecture.ai_summary = body.text.strip() or None
    hub.publish(session_id)
    return {"message": "Summary saved"}
