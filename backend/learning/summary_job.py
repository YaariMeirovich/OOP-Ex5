"""Writing the summary of one recording in the background: send the video, transcribe, summarize, check, save.

The page asks for the current stage, so a long recording is not cut off by HTTP timeouts."""
import logging
import time
from typing import ClassVar

from backend.accounts import sandbox
from backend.classroom import media
from backend.core import hub, models
from backend.core.common import course_members, notify, require, write_lock
from backend.core.database import SessionLocal
from backend.learning import recording
from backend.services import ai

log = logging.getLogger("smartclass.summaries")

MAX_SUMMARY = 35_000
TRANSCRIPT_KEPT = ". The transcript was saved, so you can write the summary from it later"


class Recording:
    """A video that the lecturer uploaded, or a link to YouTube."""

    def __init__(self, mime: str, video=None, link: str | None = None):
        # video: an open temporary file, gone from the disk when it is closed
        self.mime, self.video, self.link = mime, video, link
        self._uploaded: dict | None = None

    def send(self, name: str):
        """Hand the video to Gemini. wait_until_ready() comes after it."""
        self.video.file.seek(0)
        self._uploaded = ai.upload_file(self.video.file, self.video.size, self.mime, name)

    def wait_until_ready(self):
        self.link = ai.wait_until_active(self._uploaded)["uri"]

    @property
    def part(self) -> dict:
        """As it goes into a question to Gemini."""
        return {"file_data": {"mime_type": self.mime, "file_uri": self.link}}

    def forget(self):
        """Nothing stays on the disk, and nothing at Google."""
        if self.video:
            self.video.file.close()
        if self._uploaded and self._uploaded.get("name"):
            ai.delete_file(self._uploaded["name"])


class SummaryJob:
    """With a saved transcript and no recording, only the summary is written."""
    newest: ClassVar[dict[int, "SummaryJob"]] = {}  # lecture id -> job, in memory because the app runs as one process

    def __init__(self, lecture_id: int, before: str | None, source: Recording | None = None, transcript: str = ""):
        self.lecture_id, self.before, self.source = lecture_id, before, source  # before: the summary that it may replace
        self.transcript, self.saved, self.complete = transcript, bool(transcript), True
        self.state, self.error, self.started = "running", None, time.monotonic()
        self._enter("queued")

    @classmethod
    def require_free(cls, lecture_id: int):
        job = cls.newest.get(lecture_id)
        require(not job or job.state != "running", 409, "A summary for this lecture is already being generated")

    def start(self, email: str):
        """Called on the event loop with no await inside, so two jobs of one lecture cannot both start."""
        self.require_free(self.lecture_id)
        sandbox.take_ai_call(email, video=self.source is not None)
        self.newest[self.lecture_id] = self
        ai.background(self.run)

    def run(self):
        try:
            if self.source:
                self._listen()
            self._save(self._write())
            self.state, self.stage = "done", "done"
        except ai.GeminiError as error:
            self._fail(f"Video summary failed: {error}" + (TRANSCRIPT_KEPT if self.saved and error.status else ""))
        except Exception as error:
            log.exception("Video summary failed")
            self._fail(f"Video summary failed ({type(error).__name__}). Please try again")
        finally:
            if self.source:
                self.source.forget()

    def view(self, for_lecturer: bool) -> dict:
        """Technical details of an error are the lecturer's business."""
        now = time.monotonic()
        return {"state": self.state, "stage": self.stage,
                "error": self.error if for_lecturer or not self.error else "The summary is not available yet",
                "stage_elapsed": round(now - self.stage_started, 1), "elapsed": round(now - self.started, 1)}

    # ---- The steps ----
    def _enter(self, stage: str):
        self.stage, self.stage_started = stage, time.monotonic()

    def _wait(self, delay: int):
        """Google is busy. The page says so, and then the stage goes on."""
        stage = self.stage
        self._enter("waiting")
        time.sleep(delay)
        self._enter(stage)

    def _fail(self, error: str):
        self.state, self.error = "error", error

    def _listen(self):
        """The transcript. Without one the summary is still written, from the recording alone."""
        if self.source.video:
            self._enter("sending")
            self.source.send(f"lecture-{self.lecture_id}")
            self._enter("processing")
            self.source.wait_until_ready()
        self._enter("transcribing")
        try:
            self.transcript, self.complete = recording.transcribe(self.source.part, self._wait)
        except ai.GeminiError as error:
            log.warning("No transcript of lecture %s: status %s", self.lecture_id, error.status)
        else:
            self._save_transcript()

    def _write(self) -> str:
        part, slides = self.source.part if self.source else None, media.slide_texts(self.lecture_id)
        self._enter("summarizing")
        facts = recording.facts(self.transcript, self._wait)
        summary, seen = recording.write(part, self.transcript, slides, self._wait, self.complete, facts)
        if self.transcript:
            self._enter("checking")
            summary = recording.check(summary, self.transcript, slides, self._wait, facts)
        if not seen:  # code that was only shown is in the recording and not in the transcript
            summary = recording.without_unsaid_code(summary, self.transcript, slides)
        return recording.with_headings(summary)[:MAX_SUMMARY]

    def _save_transcript(self):
        """Saved at once: it is useful also when the summary fails later."""
        with SessionLocal() as db, write_lock(db):
            lecture = self._lecture(db)
            lecture.transcript = lecture.transcript or models.Transcript()
            lecture.transcript.text, lecture.transcript.complete = self.transcript, self.complete
            lecture.transcript.written_at = models.utcnow()
        self.saved = True

    def _save(self, summary: str):
        with SessionLocal() as db:
            lecture = self._lecture(db)
            # Only replaces the text that was there when the job started, never the lecturer's newer edit.
            saved = db.query(models.Session).filter_by(id=self.lecture_id, ai_summary=self.before).update(
                {"ai_summary": summary}, synchronize_session=False)
            if not saved:
                raise ai.GeminiError("the summary was edited meanwhile, so your text was kept")
            notify(db, course_members(db, lecture.course_id), lecture.course_id, "new_summary",
                   "New lecture summary available", "A recording summary is ready to read", "session", self.lecture_id)
            db.commit()
        hub.publish(self.lecture_id)

    def _lecture(self, db) -> models.Session:
        lecture = db.get(models.Session, self.lecture_id)
        if not lecture:
            raise ai.GeminiError("the lecture was deleted")
        return lecture
