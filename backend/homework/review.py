"""The AI review of one homework, from the upload to the saved result, with automatic retries.

The review is advice for the lecturer. It never approves a grade.
What Gemini gets is in work.py and review_prompt.py, who is asked is in second_opinion.py, and what is kept is in assessment.py.
"""
import json
import logging
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import ClassVar

from sqlalchemy.orm import Session

from backend.accounts import sandbox
from backend.core import models
from backend.core.common import begin_write, find_course, notify
from backend.core.database import SessionLocal
from backend.homework.second_opinion import Reviewer
from backend.homework.work import Work, names_by_email, names_to_hide
from backend.services import ai, uploads
from backend.services.attachments import sendable_pdf

log = logging.getLogger("smartclass.review")

RETRY_DELAYS = (20, 60, 180)  # seconds between automatic retries of a failed AI review
RETRYING = ". Trying again automatically"


def first_status(submission: models.Submission) -> tuple[str, str | None]:
    """The honest state right after an upload, before any AI call."""
    if not submission.extracted_text.strip() and not sendable_pdf(submission.stored_path)\
            and not uploads.pictures_in(submission.stored_path, limit=1):
        return "pending_content", "The submitted file has no readable text (try PDF, DOCX, ZIP, a picture or source files)"
    if not ai.ready():
        return "pending_configuration", "Gemini API key is not configured on the server"
    if not sandbox.may_ask_ai(submission.student_email):
        return "pending_configuration", sandbox.NO_AI_LEFT
    return "pending", None


@dataclass
class Outcome:
    """How one try ended."""
    status: str
    error: str | None = None
    assessment: dict | None = None
    retry: bool = False


class Review:
    """The review of one uploaded version. version is the stored file name, which is new for every upload."""
    _slots: ClassVar[threading.Semaphore] = threading.Semaphore(4)  # a whole class submitting at once must not flood Gemini
    _working: ClassVar[set[tuple[int, str]]] = set()  # the ones that are reviewed now or wait for another try
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, submission_id: int, version: str):
        self.submission_id, self.version = submission_id, version

    @property
    def is_working(self) -> bool:
        return (self.submission_id, self.version) in self._working

    @contextmanager
    def only_one(self):
        """Is this the only review of this version? A second one would only use up the few requests of the main model."""
        key = (self.submission_id, self.version)
        with self._lock:
            free = key not in self._working
            self._working.add(key)
        try:
            yield free
        finally:
            if free:
                self._working.discard(key)

    def start(self, delays: tuple = (0, *RETRY_DELAYS)):
        ai.background(self.run, delays)

    def run(self, delays: tuple):
        """Gemini is sometimes busy for a moment, so a failed review is tried again a few times."""
        with self.only_one() as free:
            for number, delay in enumerate(delays if free else (), 1):
                time.sleep(delay)
                try:
                    with self._slots:
                        again = self.once(more_tries=number < len(delays), notify_ready=delay > 0, waits=ai.WAITS)
                except Exception:
                    return self.give_up()
                if not again:
                    return

    def run_now(self):
        """The lecturer looks at the page and waits. Only a try that failed goes on in the background."""
        again = False
        with self.only_one() as free:
            try:
                again = free and self.once(more_tries=True)
            except Exception:
                self.give_up()
        if again:
            self.start(RETRY_DELAYS)

    def once(self, more_tries: bool, notify_ready: bool = False, waits: tuple = ()) -> bool:
        """One try. Is another one worth it? The database is closed while Gemini works."""
        with SessionLocal() as db:
            submission = self._wanted(db)
            if not submission:
                return False
            outcome = Outcome(*first_status(submission))
            student = submission.student_email
            # Names and emails stay here: Gemini receives the redacted work only.
            work = Work.of(submission, names_to_hide(db, submission)) if outcome.status == "pending" else None
        if work:
            outcome = self._ask(Reviewer(work, lambda: sandbox.may_ask_ai(student, count=True), waits), more_tries)
        return self._save(outcome, notify_ready) and outcome.retry

    def _wanted(self, db: Session) -> models.Submission | None:
        """None when the student handed in again or the lecturer approved a grade meanwhile."""
        submission = db.get(models.Submission, self.submission_id)
        wanted = submission and submission.stored_path == self.version and not submission.final_grade_approved
        return submission if wanted else None

    def _ask(self, reviewer: Reviewer, more_tries: bool) -> Outcome:
        try:
            return Outcome("reviewed", assessment={**reviewer.assess(), "not_run": uploads.has_code(self.version)})
        except ai.GeminiError as error:
            reason, retry = str(error), error.status is None or error.status in ai.RETRYABLE_STATUS
        except (ValueError, TypeError) as error:
            reason, retry = f"Gemini answered in an unexpected format ({error})", True
        return Outcome("review_failed", reason + (RETRYING if retry and more_tries else ". Re-run the review"), retry=retry)

    def _save(self, outcome: Outcome, notify_ready: bool) -> bool:
        """False when the result is no longer wanted."""
        with SessionLocal() as db:
            begin_write(db)
            submission = self._wanted(db)
            if not submission:
                return False
            submission.ai_status, submission.ai_error = outcome.status, outcome.error
            if outcome.assessment:
                earlier = str(json.loads(submission.llm_review).get("score")) if submission.llm_review else None
                submission.llm_review = json.dumps(outcome.assessment, ensure_ascii=False)
                if submission.llm_grade in (None, earlier):  # another number is a draft grade of the lecturer
                    submission.llm_grade = str(outcome.assessment["score"])
                if notify_ready:
                    self._tell_lecturer(db, submission)
            db.commit()
        return True

    @staticmethod
    def _tell_lecturer(db: Session, submission: models.Submission):
        assignment = submission.assignment
        name = names_by_email(db, [submission]).get(submission.student_email, submission.student_email)
        notify(
            db,
            [find_course(db, assignment.course_id).lecturer_email],
            assignment.course_id,
            "review_ready",
            "AI review ready",
            f"The AI review of {name} for {assignment.title} is ready",
            "assignment",
            assignment.id,
        )

    def give_up(self):
        """A mistake of ours stopped the review. Without this the page would say "pending" until the server starts again."""
        log.exception("AI review of submission %s stopped", self.submission_id)
        with SessionLocal() as db:
            begin_write(db)
            db.query(models.Submission).filter_by(id=self.submission_id, stored_path=self.version).filter(
                (models.Submission.ai_status == "pending") | models.Submission.ai_error.endswith(RETRYING)
            ).update({"ai_status": "review_failed", "ai_error": "The review stopped. Re-run the review"},
                     synchronize_session=False)
            db.commit()


def requeue_reviews():
    """Reviews run in memory, so the ones a restart interrupted start again."""
    if not ai.ready():
        return
    with SessionLocal() as db:
        waiting = db.query(models.Submission.id, models.Submission.stored_path).filter(
            models.Submission.final_grade_approved.is_(False),
            (models.Submission.ai_status == "pending") | models.Submission.ai_error.endswith(RETRYING)).all()
    for submission_id, stored in waiting:
        Review(submission_id, stored).start()
