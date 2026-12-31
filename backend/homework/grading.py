"""The lecturer's side of homework: comparing two versions, approving a grade, asking for a revision, and the class feedback.

Nothing here publishes an AI grade by itself. The lecturer sends the version that was on the screen, and a version
that changed meanwhile is refused (409)."""
import json
import threading
from difflib import SequenceMatcher
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints, field_validator

from backend.accounts import auth, sandbox
from backend.core import models
from backend.core.common import begin_write, find_course, iso, require
from backend.homework import review
from backend.homework.assignments import assignment_for_member, submission_for_lecturer
from backend.homework.due import due_moment, due_utc
from backend.homework.publishing import tell_grade
from backend.homework.views import previous_view, version_of
from backend.services import ai, uploads

router = APIRouter(prefix="/api", tags=["homework"])

RERUN_WAIT = 90  # seconds that the page of the lecturer waits for a new review
DIFF_INPUT, DIFF_OUTPUT, DIFF_CONTEXT, DIFF_WIDTH = 1500, 400, 2, 300  # lines read, lines shown, around, characters


def text_diff(old: str, new: str) -> dict | None:
    """Changed lines with a little context: [sign, line], where sign is "+", "-", " " or "gap"."""
    if not old.strip() or not new.strip():
        return None
    a, b = ([line.rstrip() for line in text.splitlines()] for text in (old, new))
    truncated = max(len(a), len(b)) > DIFF_INPUT or max(len(old), len(new)) >= uploads.MAX_TEXT
    a, b, lines = a[:DIFF_INPUT], b[:DIFF_INPUT], []
    for group in SequenceMatcher(None, a, b).get_grouped_opcodes(DIFF_CONTEXT):
        if lines:
            lines.append(["gap", ""])
        for kind, a1, a2, b1, b2 in group:
            if kind == "equal":
                lines += [[" ", line] for line in a[a1:a2]]
            else:
                lines += [["-", line] for line in a[a1:a2]] + [["+", line] for line in b[b1:b2]]
    truncated |= len(lines) > DIFF_OUTPUT or any(len(line) > DIFF_WIDTH for _, line in lines)
    return {"lines": [[sign, line[:DIFF_WIDTH]] for sign, line in lines[:DIFF_OUTPUT]], "truncated": truncated}


@router.get("/submissions/{submission_id}/compare")
def compare_versions(submission_id: int, user: auth.CurrentUser, db: auth.Db):
    """Lecturer only: the last approved version next to the current one. diff is null without text on both sides."""
    submission = submission_for_lecturer(db, submission_id, user)
    require(submission.history, 404, "There is no earlier version")
    return {"old": previous_view(submission, student=False),
            "new": {"grade": submission.llm_grade, "review": submission.llm_review, "file_url": submission.filename,
                    "submitted_at": iso(submission.submitted_at), "approved": submission.final_grade_approved},
            "diff": text_diff(submission.history[-1]["text"], submission.extracted_text)}


ItemText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Revision(BaseModel):
    items: list[ItemText] = Field(min_length=1, max_length=5)
    due_date: str | None = None

    @field_validator("due_date")
    @classmethod
    def real_date(cls, value):
        if value is not None:
            due_moment(value)
        return value


class Grade(BaseModel):
    grade: int = Field(ge=0, le=100)
    approved: bool
    version: str = Field(max_length=100)  # from the submission the lecturer is looking at
    revision: Revision | None = None      # left out: an open request stays; null: it is withdrawn
    # The lecturer's own words to this student. Left out: they stay as they are; empty: removed.
    feedback: Annotated[str, StringConstraints(strip_whitespace=True, max_length=3000)] | None = None


@router.post("/submissions/{submission_id}/grade")
def set_grade(submission_id: int, body: Grade, user: auth.CurrentUser, db: auth.Db):
    require(body.approved or not body.revision, 400, "Approve the grade to ask for a revision")
    begin_write(db)
    submission = submission_for_lecturer(db, submission_id, user)
    if body.version != version_of(submission):
        raise HTTPException(409, {"code": "CHANGED", "message": "This submission changed: a new version, AI "
                                  "review or grade. Check it before you save"})
    assignment, was_published = submission.assignment, submission.published
    new_date = body.revision and body.revision.due_date
    if new_date and new_date != (submission.revision or {}).get("due_date"):
        seen_from = models.utcnow() if was_published else max(models.utcnow(), due_utc(assignment.due_date))
        require(due_utc(new_date) > seen_from, 400, "The revision must be due after the student can see it")
    if "feedback" in body.model_fields_set:
        submission.feedback = body.feedback or None
    if body.approved:
        submission.approve(body.grade, due_utc(assignment.due_date))
        if body.revision:
            submission.ask_for_revision(body.revision.items, body.revision.due_date)
        elif "revision" in body.model_fields_set:
            submission.revision = None
        if submission.published:
            tell_grade(db, submission)
    else:
        submission.save_draft(body.grade)
    held = submission.held is not None
    db.commit()
    return {"message": "Grade updated", "approved": body.approved, "held": held}


@router.post("/submissions/{submission_id}/rerun-review")
def rerun_review(submission_id: int, user: auth.CurrentUser, db: auth.Db):
    """For example after the Gemini key was added on the server, or after the requirements changed."""
    begin_write(db)  # an approval in another tab must not leave this work waiting for a review
    submission = submission_for_lecturer(db, submission_id, user)
    require(not submission.final_grade_approved, 409, "This grade is already approved, so its review stays as it is")
    require(sandbox.may_ask_ai(submission.student_email), 429, sandbox.NO_AI_LEFT)
    version = submission.stored_path
    if review.is_working(submission_id, version):
        return {"ai_status": submission.ai_status, "ai_error": submission.ai_error, "llm_grade": submission.llm_grade}
    submission.ai_status, submission.ai_error = "pending", None  # also when the server stops meanwhile, the review starts again
    db.commit()
    db.close()  # Gemini may take a few minutes, and a request that is open for 5 minutes is cut. So the work goes on without it

    def work():
        result = None
        with review.only_one(submission_id, version) as free:
            try:
                result = review.review_once(submission_id, version, more_tries=True) if free else None
            except Exception:
                review.give_up(submission_id, version)
        if result == "retry":
            ai.background(review.review_in_background, submission_id, version, review.RETRY_DELAYS)

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(RERUN_WAIT)
    submission = db.get(models.Submission, submission_id)
    require(submission, 404, "Submission not found")
    return {"ai_status": submission.ai_status, "ai_error": submission.ai_error, "llm_grade": submission.llm_grade}


@router.get("/assignments/{assignment_id}/feedback")
def class_feedback(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    """Approved AI feedback without names or grades. The lecturer also sees what is not shared yet.

    What the lecturer wrote to one student (feedback) is private and never appears here."""
    assignment = assignment_for_member(db, assignment_id, user)
    lecturer = find_course(db, assignment.course_id).lecturer_email == user.email
    submissions = sorted(assignment.submissions, key=lambda s: s.id)
    names = review.names_by_email(db, submissions).values()
    return [{"label": f"Submission {number}", "review": review.redact(json.loads(s.llm_review)["review"], names),
             "approved": s.published}
            for number, s in enumerate(submissions, 1)
            if s.llm_review and (lecturer or s.published and s.student_email != user.email)]  # their own is above it on the page
