"""Lecture summaries: from a recording (Gemini, in the background) or written by the lecturer.

Videos go through the Gemini Files API, and the page polls /summary-job for the current stage,
so a long recording is not cut off by HTTP timeouts.
"""
import logging
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth, sandbox
from backend.classroom import media
from backend.core import hub, models
from backend.learning import recording
from backend.services import ai
from backend.core.common import (course_members, is_lecturer, lecture_for_lecturer, lecture_for_member,
                                 notify, refuse, require, write_lock)
from backend.core.database import SessionLocal
from backend.services.uploads import MAX_BODY, form_files, form_text, read_form

router = APIRouter(tags=["summaries"])
log = logging.getLogger("smartclass.summaries")

MAX_VIDEO = 500 * 1024 * 1024
TOO_LARGE = "The video is larger than 500 MB. Compress it or upload a shorter part"
VIDEO_MIME = {".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".mpeg": "video/mpeg",
              ".mpg": "video/mpeg", ".avi": "video/avi", ".wmv": "video/wmv", ".3gp": "video/3gpp"}
YOUTUBE = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
MAX_SUMMARY = 35_000
TRANSCRIPT_KEPT = ". The transcript was saved, so you can write the summary from it later"
JOBS: dict[int, dict] = {}  # lecture id -> job state, in memory because the app runs as one process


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


def _stage(job: dict, stage: str):
    job.update(stage=stage, stage_started=time.monotonic())


def _save_transcript(session_id: int, text: str, complete: bool):
    """Saved at once: it is useful also when the summary fails later."""
    with SessionLocal() as db, write_lock(db):
        lecture = db.get(models.Session, session_id)
        if not lecture:
            raise ai.GeminiError("the lecture was deleted")
        lecture.transcript = lecture.transcript or models.Transcript()
        lecture.transcript.text, lecture.transcript.complete, lecture.transcript.written_at = text, complete, models.utcnow()


def _save(session_id: int, summary: str, before: str | None):
    with SessionLocal() as db:
        lecture = db.get(models.Session, session_id)
        if not lecture:
            raise ai.GeminiError("the lecture was deleted")
        # Only replaces the text that was there when the job started, never the lecturer's newer edit.
        saved = db.query(models.Session).filter_by(id=session_id, ai_summary=before).update(
            {"ai_summary": summary}, synchronize_session=False)
        if not saved:
            raise ai.GeminiError("the summary was edited meanwhile, so your text was kept")
        notify(db, course_members(db, lecture.course_id), lecture.course_id, "new_summary",
               "New lecture summary available", "A recording summary is ready to read", "session", session_id)
        db.commit()
    hub.publish(session_id)


def run_job(session_id: int, job: dict, before: str | None, video, mime: str, link: str | None, transcript: str = ""):
    """video is an open temporary file; it disappears from the disk when it is closed.
    With a saved transcript and no video, only the summary is written."""
    uploaded, saved, complete = None, bool(transcript), True

    def wait(delay: int):
        stage = job["stage"]
        _stage(job, "waiting")
        time.sleep(delay)
        _stage(job, stage)

    try:
        if video:
            _stage(job, "sending")
            video.file.seek(0)
            uploaded = ai.upload_file(video.file, video.size, mime, f"lecture-{session_id}")
            _stage(job, "processing")
            link = ai.wait_until_active(uploaded)["uri"]
        recorded = {"file_data": {"mime_type": mime, "file_uri": link}} if link else None
        slides = media.slide_texts(session_id)
        if recorded:
            _stage(job, "transcribing")
            try:
                transcript, complete = recording.transcribe(recorded, wait)
            except ai.GeminiError as error:
                log.warning("No transcript of lecture %s: status %s", session_id, error.status)
            else:
                _save_transcript(session_id, transcript, complete)
                saved = True
        _stage(job, "summarizing")
        found = recording.facts(transcript, wait)
        summary, seen = recording.write(recorded, transcript, slides, wait, complete, found)
        if transcript:
            _stage(job, "checking")
            summary = recording.check(summary, transcript, slides, wait, found)
        if not seen:  # code that was only shown is in the recording and not in the transcript
            summary = recording.without_unsaid_code(summary, transcript, slides)
        summary = recording.with_headings(summary)[:MAX_SUMMARY]
        _save(session_id, summary, before)
        job.update(state="done", stage="done")
    except ai.GeminiError as exc:
        job.update(state="error", error=f"Video summary failed: {exc}" + (TRANSCRIPT_KEPT if saved and exc.status else ""))
    except Exception as exc:
        log.exception("Video summary failed")
        job.update(state="error", error=f"Video summary failed ({type(exc).__name__}). Please try again")
    finally:
        if video:
            video.file.close()
        if uploaded and uploaded.get("name"):
            ai.delete_file(uploaded["name"])


def _check(db, session_id: int, user) -> str | None:
    lecture = lecture_for_lecturer(db, session_id, user)
    require(ai.ready(), 503, "Gemini API key is not configured. Add GEMINI_API_KEY to the server's environment "
                             "variables, or write the summary yourself")
    require(JOBS.get(session_id, {}).get("state") != "running", 409,
            "A summary for this lecture is already being generated")
    before = lecture.ai_summary
    db.close()  # do not hold a connection during a long upload
    return before


def _new_job(session_id: int, user, video: bool) -> dict:
    """Called on the event loop with no await inside, so two jobs of one lecture cannot both start."""
    if JOBS.get(session_id, {}).get("state") == "running":
        raise HTTPException(409, "A summary for this lecture is already being generated")
    sandbox.take_ai_call(user.email, video=video)
    now = time.monotonic()
    job = JOBS[session_id] = {"state": "running", "stage": "queued", "stage_started": now, "started": now, "error": None}
    return job


def _transcript_text(db, session_id: int, user) -> str:
    transcript = lecture_for_lecturer(db, session_id, user).transcript
    require(transcript and transcript.text, 400, "This lecture has no transcript yet")
    return transcript.text


@router.post("/api/sessions/{session_id}/summarize-transcript")
async def summarize_transcript(session_id: int, user: auth.CurrentUser, db: auth.Db):
    """Write the summary again, or after it failed, without sending the recording a second time."""
    text = await run_in_threadpool(_transcript_text, db, session_id, user)
    before = await run_in_threadpool(_check, db, session_id, user)
    ai.background(run_job, session_id, _new_job(session_id, user, video=False), before, None, "", None, text)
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
        job = _new_job(session_id, user, video=True)
        ai.background(run_job, session_id, job, before, video, mime, link)
        handed_over = True
    finally:
        if not handed_over:
            await form.close()
    return {"message": "Summary started", "state": "running"}


@router.get("/api/sessions/{session_id}/summary-job")
def summary_job(session_id: int, user: auth.CurrentUser, db: auth.Db):
    lecture = lecture_for_member(db, session_id, user)
    job = JOBS.get(session_id)
    if not job:
        return {"state": "idle", "stage": None, "error": None, "stage_elapsed": 0, "elapsed": 0}
    now = time.monotonic()
    error = job["error"]
    if error and not is_lecturer(db, lecture, user):
        error = "The summary is not available yet"  # technical details are the lecturer's business
    return {"state": job["state"], "stage": job["stage"], "error": error,
            "stage_elapsed": round(now - job["stage_started"], 1), "elapsed": round(now - job["started"], 1)}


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
