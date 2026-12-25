"""Homework: assignments, submissions, lecturer approval and class feedback. The AI part is in review.py.

The AI only advises. A student sees neither the review nor the grade before the lecturer approves,
and grading by hand always works without AI.
"""
import json
import zlib
from contextlib import asynccontextmanager
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth, sandbox
from backend.core import invites, models
from backend.core.example_texts import EN
from backend.homework import review, uploads
from backend.services import ai
from backend.core.common import (begin_write, course_members, find_course, iso, lecturer_course, member_course,
                                 no_paid_service, notify, one_at_a_time, require)

router = APIRouter(prefix="/api", tags=["homework"])

MAX_FILES = 10
MAX_HISTORY = 10  # approved versions remembered per submission
DIFF_INPUT, DIFF_OUTPUT, DIFF_CONTEXT, DIFF_WIDTH = 1500, 400, 2, 300  # lines read, lines shown, around, characters


# ---- Access ----
def assignment_for_member(db: Session, assignment_id: int, user: models.User) -> models.Assignment:
    assignment = db.get(models.Assignment, assignment_id)
    require(assignment, 404, "Assignment not found")
    member_course(db, assignment.course_id, user)
    return assignment


def assignment_for_lecturer(db: Session, assignment_id: int, user: models.User) -> models.Assignment:
    assignment = db.get(models.Assignment, assignment_id)
    require(assignment, 404, "Assignment not found")
    lecturer_course(db, assignment.course_id, user)
    return assignment


def assignment_for_student(db: Session, assignment_id: int, user: models.User) -> models.Assignment:
    assignment = assignment_for_member(db, assignment_id, user)
    require(find_course(db, assignment.course_id).lecturer_email != user.email, 403,
            "Lecturers cannot submit as students")
    return assignment


def submission_for_lecturer(db: Session, submission_id: int, user: models.User) -> models.Submission:
    submission = db.get(models.Submission, submission_id)
    require(submission, 404, "Submission not found")
    assignment_for_lecturer(db, submission.assignment_id, user)
    return submission


# ---- JSON views ----
def version_of(submission: models.Submission) -> str:
    """Changes with a new upload, AI result, grade, feedback or revision request: nobody overwrites the unseen."""
    seen = repr((submission.llm_review, submission.llm_grade, submission.final_grade_approved, submission.revision,
                 submission.feedback))
    return f"{iso(submission.submitted_at)}|{submission.ai_status}|{zlib.crc32(seen.encode())}"


def without_score(review: str | None) -> str | None:
    """A student's copy of the review: the final grade is the lecturer's, which may differ from the AI's."""
    if not review:
        return None
    data = json.loads(review)
    data.pop("score", None)
    return json.dumps(data, ensure_ascii=False)


def previous_view(submission: models.Submission, student: bool) -> dict | None:
    """The last approved version before this one, with the revision request and the student's answer to it."""
    if not submission.history:
        return None
    last = submission.history[-1]
    return {"grade": last["grade"], "review": without_score(last["review"]) if student else last["review"],
            "feedback": last.get("feedback"),
            "file_url": last["filename"], "submitted_at": last["submitted_at"], "revision": last["revision"]}


def open_revision(submission: models.Submission) -> dict | None:
    """The request the student should act on now: only while the approved version is still the latest one."""
    return submission.revision if submission.final_grade_approved else None


def due_date(submission: models.Submission) -> str:
    """The date this version was due: that of the revision it answers, or of the assignment."""
    asked = submission.history[-1]["revision"] if submission.history else None
    return (asked or {}).get("due_date") or submission.assignment.due_date


def lecturer_view(submission: models.Submission, name: str | None) -> dict:
    return {"id": submission.id, "student_email": submission.student_email,
            "student_name": name or submission.student_email, "file_url": submission.filename,
            "llm_grade": submission.llm_grade, "llm_review": submission.llm_review, "feedback": submission.feedback,
            "final_grade_approved": submission.final_grade_approved, "ai_status": submission.ai_status,
            "ai_error": submission.ai_error, "extraction_note": submission.extraction_note,
            "submitted_at": iso(submission.submitted_at), "due_date": due_date(submission),
            "version": version_of(submission),
            "revision": open_revision(submission), "previous": previous_view(submission, student=False)}


def student_view(submission: models.Submission) -> dict:
    """Before approval the student learns only that the work arrived, or that the file is unreadable."""
    approved = submission.final_grade_approved
    unreadable = submission.ai_status == "pending_content"
    review = without_score(submission.llm_review) if approved else None
    return {"submitted": True, "id": submission.id, "file_url": submission.filename,
            "llm_grade": submission.llm_grade if approved else None,
            "llm_review": review, "feedback": submission.feedback if approved else None,
            "final_grade_approved": approved,
            "ai_status": "pending_content" if unreadable else "reviewed" if review else "pending",
            "ai_error": submission.ai_error if unreadable else None,
            "submitted_at": iso(submission.submitted_at), "due_date": due_date(submission),
            "revision": open_revision(submission),
            "previous": previous_view(submission, student=True)}  # its grade counts until the new one is approved


# ---- Assignments ----
def assignment_fields(form) -> dict:
    title = uploads.form_text(form, "title", 200, "The title")
    require(title, 400, "Enter a title")
    due_date = uploads.form_text(form, "due_date", 10, "The due date")
    try:
        valid = date.fromisoformat(due_date).isoformat() == due_date
    except ValueError:
        valid = False
    require(valid, 400, "Due date must be YYYY-MM-DD")
    return {"title": title, "due_date": due_date,
            "description": uploads.form_text(form, "description", 20000, "The instructions"),
            "rubric": uploads.form_text(form, "rubric", 5000, "The rubric")}


def save_assignment(form, db: Session, user: models.User, course_id: str | None = None,
                    assignment_id: int | None = None) -> dict:
    """Create (course_id) or edit (assignment_id). Existing submissions and grades are kept on edit."""
    fields = assignment_fields(form)
    files = uploads.form_files(form, "file")
    sandbox.no_files(user, files)
    drop_file = form.get("remove_file") == "true"
    new = uploads.store(files, "brief") if files else None
    created, old_path = assignment_id is None, None
    try:
        begin_write(db)
        if created:
            lecturer_course(db, course_id, user)
            sandbox.keep_sample(user, course_id)
            sandbox.check_room(db, user, models.Assignment, course_id=course_id)
            assignment = models.Assignment(course_id=course_id, reference_text="")
            db.add(assignment)
        else:
            assignment = assignment_for_lecturer(db, assignment_id, user)
        for name, value in fields.items():
            setattr(assignment, name, value)
        if new or drop_file:
            old_path = assignment.reference_path
            (assignment.reference_path, assignment.reference_name, assignment.reference_text,
             assignment.reference_note) = new or (None, None, "", None)
        require(assignment.description or assignment.reference_text, 400,
                "Provide readable assignment instructions or enter them as text")
        db.flush()
        notify(db, course_members(db, assignment.course_id), assignment.course_id,
               "new_assignment" if created else "assignment_updated",
               "New assignment published" if created else "Assignment updated",
               assignment.title if created else f"{assignment.title} · due {assignment.due_date}",
               "assignment", assignment.id)
        answer = {"message": "Assignment published" if created else "Assignment updated",
                  "assignment_id": assignment.id, "reference_name": assignment.reference_name,
                  "extraction_note": assignment.reference_note}
        db.commit()
    except BaseException:
        db.rollback()
        if new:
            uploads.remove(new[0])
        raise
    uploads.remove(old_path)
    return answer


def allow(db: Session, check, target, user):
    """Permission check before the upload is read. Frees the connection for the time of the upload."""
    check(db, target, user)
    db.close()


@asynccontextmanager
async def upload_form(request: Request, max_files: int, user: models.User):
    small = invites.is_open(user.email)  # a visitor sends text only, so a file is refused before it is read
    form = await uploads.read_form(request, 0 if small else uploads.MAX_UPLOAD, max_files,
                                   sandbox.REFUSED if small else "All files together must be under 50 MB")
    try:
        yield form
    finally:
        await form.close()  # deletes the temporary copies


@router.get("/courses/{course_id}/assignments")
def list_assignments(course_id: str, user: auth.CurrentUser, db: auth.Db):
    """For a student each assignment also says whether they already submitted."""
    course = member_course(db, course_id, user)
    items = db.query(models.Assignment).filter_by(course_id=course_id).order_by(models.Assignment.id.desc()).all()
    result = [{"id": a.id, "title": a.title, "description": a.description, "due_date": a.due_date,
               "has_reference": bool(a.reference_path)} for a in items]
    if course.lecturer_email != user.email:
        mine = {s.assignment_id: s for s in db.query(models.Submission).join(models.Assignment).filter(
            models.Assignment.course_id == course_id, models.Submission.student_email == user.email)}
        for item in result:
            sub = mine.get(item["id"])
            # While a new version waits, the last approved grade still counts.
            grade = sub and (sub.llm_grade if sub.final_grade_approved else
                             sub.history[-1]["grade"] if sub.history else None)
            item["my_submission"] = sub and {"graded": sub.final_grade_approved, "grade": grade,
                                             "revision": bool(open_revision(sub))}
    return result


@router.post("/courses/{course_id}/assignments", max_body_size=uploads.MAX_BODY)
async def create_assignment(course_id: str, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: title, due_date, description, rubric, file (optional)."""
    await run_in_threadpool(allow, db, lecturer_course, course_id, user)
    async with upload_form(request, 1, user) as form:
        return await run_in_threadpool(save_assignment, form, db, user, course_id=course_id)


@router.get("/assignments/{assignment_id}")
def get_assignment(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    a = assignment_for_member(db, assignment_id, user)
    lecturer = find_course(db, a.course_id).lecturer_email == user.email
    return {"id": a.id, "course_id": a.course_id, "title": a.title, "description": a.description,
            "due_date": a.due_date, "rubric": a.rubric, "reference_name": a.reference_name,
            "reference_text_available": bool(a.reference_text),
            # Technical extraction problems are only the lecturer's business.
            "extraction_note": a.reference_note if lecturer else None}


@router.patch("/assignments/{assignment_id}", max_body_size=uploads.MAX_BODY)
async def update_assignment(assignment_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart with all fields of the edit form: as in create, plus remove_file=true."""
    await run_in_threadpool(allow, db, assignment_for_lecturer, assignment_id, user)
    async with upload_form(request, 1, user) as form:
        return await run_in_threadpool(save_assignment, form, db, user, assignment_id=assignment_id)


def stored_files(assignment: models.Assignment) -> list[str]:
    names = [assignment.reference_path]
    for submission in assignment.submissions:
        names += [submission.stored_path, *(version["stored_path"] for version in submission.history)]
    return [name for name in names if name]


def remove_files(assignment: models.Assignment):
    """Delete the brief and all submitted files from the disk. The caller deletes the database rows."""
    for name in stored_files(assignment):
        uploads.remove(name)


@router.delete("/assignments/{assignment_id}")
def delete_assignment(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    """Deletes the assignment with all its submissions, files, reviews and grades."""
    begin_write(db)
    assignment = assignment_for_lecturer(db, assignment_id, user)
    course_id, title, count = assignment.course_id, assignment.title, len(assignment.submissions)
    names = stored_files(assignment)
    db.query(models.Notification).filter_by(target_type="assignment", target_id=assignment_id).delete(
        synchronize_session=False)
    db.delete(assignment)  # the ORM cascade removes the submissions
    notify(db, course_members(db, course_id), course_id, "assignment_deleted", "Assignment removed",
           f"{title} was removed by the lecturer")
    db.commit()
    for name in names:
        uploads.remove(name)
    return {"message": "Assignment deleted", "deleted_submissions": count}


def download(stored: str | None, name: str) -> FileResponse:
    path = uploads.path_of(stored)
    require(path, 404, "The file is not available")
    # Always an attachment with a neutral type, so an uploaded HTML page never runs on our address.
    return FileResponse(path, filename=uploads.safe_name(name), media_type="application/octet-stream")


@router.get("/assignments/{assignment_id}/reference")
def download_reference(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    assignment = assignment_for_member(db, assignment_id, user)
    return download(assignment.reference_path, assignment.reference_name or "assignment")


# ---- Submissions ----
def check_seen_request(form, revision: dict | None):
    """Ticks are numbers in the list the student saw (checklist, JSON), so another list or a withdrawn one is refused.

    A plain upload without checklist, ticks and note has nothing to misread, so it is accepted."""
    seen, asked = form.get("checklist"), [item["text"] for item in revision["items"]] if revision else []
    if seen is None and not form.getlist("done") and not form.get("note"):
        return
    try:
        same = json.loads(seen) == asked
    except (TypeError, ValueError, RecursionError):
        same = False
    if not same:
        raise HTTPException(409, {"code": "REVISION_CHANGED",
                                  "message": "The revision request changed. Check it, then submit again"})


def revision_answer(form, revision: dict | None) -> dict | None:
    """The request together with what the student ticked (done) and wrote (note)."""
    if not revision:
        return None
    ticked = {value for value in form.getlist("done") if isinstance(value, str)}
    require(ticked <= {str(index) for index in range(len(revision["items"]))}, 400, "Unknown checklist item")
    return {**revision, "note": uploads.form_text(form, "note", 1000, "The note"),
            "items": [{"text": item["text"], "done": str(index) in ticked}
                      for index, item in enumerate(revision["items"])]}


def archive(submission: models.Submission, answer: dict | None) -> str | None:
    """Move the approved version to the history. Returns a file that is no longer needed.

    Only the newest entry keeps its text and file, because only that one is compared with the new version."""
    older, unused = [dict(version) for version in submission.history], None
    if older:
        unused = older[-1]["stored_path"]
        older[-1].update(stored_path=None, text="")
    submission.history = (older + [{
        "grade": submission.llm_grade, "review": submission.llm_review, "feedback": submission.feedback,
        "text": submission.extracted_text,
        "filename": submission.filename, "stored_path": submission.stored_path,
        "submitted_at": iso(submission.submitted_at), "revision": answer}])[-MAX_HISTORY:]
    return unused


def sample_answer(db, assignment_id: int, user: models.User) -> tuple[str, str, str, None]:
    """Visitors hand in our own file: first with a mistake, and after an approval the better version of it."""
    before = db.query(models.Submission).filter_by(assignment_id=assignment_id, student_email=user.email).first()
    text = EN.homework_files[1 if before and (before.final_grade_approved or before.history) else 0]
    return uploads.store_text(text, "submission", ".py"), "stack.py", text, None


def save_submission(form, db: Session, assignment_id: int, user: models.User) -> dict:
    files = uploads.form_files(form, "files", "file")
    sandbox.no_files(user, files)
    if invites.is_open(user.email) and form.get("sample") == "true":
        stored, name, text, note = sample_answer(db, assignment_id, user)
    else:
        require(files, 400, "Attach at least one file")
        stored, name, text, note = uploads.store(files, "submission")
    old_path = None
    try:
        begin_write(db)
        assignment = assignment_for_student(db, assignment_id, user)
        submission = db.query(models.Submission).filter_by(
            assignment_id=assignment_id, student_email=user.email).first()
        revised = False
        check_seen_request(form, submission and (
            submission.revision if submission.final_grade_approved else
            submission.history[-1]["revision"] if submission.history else None))
        if submission and submission.final_grade_approved:
            old_path = archive(submission, revision_answer(form, submission.revision))
            revised = True
        elif submission:
            old_path = submission.stored_path  # never approved, so nobody needs it any more
            if submission.history:  # still answering the same request
                last = submission.history[-1]
                submission.history = submission.history[:-1] + [
                    {**last, "revision": revision_answer(form, last["revision"])}]
                revised = True
        else:
            submission = models.Submission(assignment_id=assignment_id, student_email=user.email)
            db.add(submission)
        # A new version always starts clean: no review, no grade, no approval.
        submission.filename, submission.stored_path = name, stored
        submission.extracted_text, submission.extraction_note = text, note
        submission.submitted_at = models.utcnow()
        submission.llm_review = submission.llm_grade = submission.feedback = submission.revision = None
        submission.final_grade_approved = False
        submission.ai_status, submission.ai_error = review.first_status(submission)
        db.flush()
        notify(db, [find_course(db, assignment.course_id).lecturer_email], assignment.course_id, "new_submission",
               "New version submitted" if revised else "New assignment submission",
               f"{user.name} submitted {assignment.title}", "assignment", assignment_id)
        answer = {"message": "Submission uploaded and saved", "submission_id": submission.id,
                  **{key: student_view(submission)[key] for key in ("ai_status", "ai_error", "final_grade_approved")}}
        db.commit()
    except BaseException:
        db.rollback()
        uploads.remove(stored)
        raise
    uploads.remove(old_path)
    if answer["ai_status"] == "pending":
        ai.background(review.review_in_background, answer["submission_id"], stored)
    return answer


@router.post("/assignments/{assignment_id}/submissions", max_body_size=uploads.MAX_BODY)
async def submit(assignment_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: files (1 to 10, 50 MB together). Several files are packed into one ZIP.

    Resubmitting replaces a version that is not approved. An approved one moves to the history, and its grade
    counts until the new one is approved. After a revision request: checklist (JSON list of the items the student saw),
    done (item numbers in it, from 0) and note. 409 REVISION_CHANGED when the request is not the same any more."""
    await run_in_threadpool(allow, db, assignment_for_student, assignment_id, user)
    async with upload_form(request, MAX_FILES, user) as form:
        with one_at_a_time("homework", user.email):  # reading files is slow: one student cannot fill the server
            return await run_in_threadpool(save_submission, form, db, assignment_id, user)


@router.get("/assignments/{assignment_id}/my-submission")
def my_submission(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    assignment_for_member(db, assignment_id, user)
    submission = db.query(models.Submission).filter_by(
        assignment_id=assignment_id, student_email=user.email).first()
    return student_view(submission) if submission else {"submitted": False}


@router.get("/assignments/{assignment_id}/submissions")
def list_submissions(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    submissions = sorted(assignment_for_lecturer(db, assignment_id, user).submissions, key=lambda s: s.id)
    names = review.names_by_email(db, submissions)
    return [lecturer_view(s, names.get(s.student_email)) for s in submissions]


@router.get("/submissions/{submission_id}/file")
def download_submission(submission_id: int, user: auth.CurrentUser, db: auth.Db):
    submission = db.get(models.Submission, submission_id)
    require(submission, 404, "Submission not found")
    assignment = assignment_for_member(db, submission.assignment_id, user)
    require(user.email in (submission.student_email, find_course(db, assignment.course_id).lecturer_email), 403,
            "Not permitted to download this submission")
    name = submission.filename
    if submission.stored_path.endswith(".zip") and not name.lower().endswith(".zip"):
        name = f"submission-{submission.student_email.split('@')[0]}.zip"  # several files packed together
    return download(submission.stored_path, name)


@router.get("/submissions/{submission_id}/previous-file")
def download_previous(submission_id: int, user: auth.CurrentUser, db: auth.Db):
    submission = submission_for_lecturer(db, submission_id, user)
    require(submission.history, 404, "There is no earlier version")
    last = submission.history[-1]
    ending = Path(last["stored_path"] or "").suffix
    name = last["filename"] if last["filename"].lower().endswith(ending) else f"previous-version{ending}"
    return download(last["stored_path"], name)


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
        if value is not None and date.fromisoformat(value).isoformat() != value:
            raise ValueError("Use YYYY-MM-DD")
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
    assignment = submission.assignment
    submission.llm_grade, submission.final_grade_approved = str(body.grade), body.approved
    if "feedback" in body.model_fields_set:
        submission.feedback = body.feedback or None
    if "revision" in body.model_fields_set or not body.approved:
        submission.revision = body.revision and {
            "items": [{"text": text, "done": False} for text in body.revision.items],
            "due_date": body.revision.due_date, "note": ""}
    if body.approved:
        asked = bool(body.revision)
        notify(db, {submission.student_email} & {*course_members(db, assignment.course_id)}, assignment.course_id,
               "revision_requested" if asked else "grade_approved",
               "Grade approved, revision requested" if asked else "Assignment grade approved",
               f"Your grade for {assignment.title} is available", "assignment", assignment.id)
    db.commit()
    return {"message": "Grade updated", "approved": body.approved}


@router.post("/submissions/{submission_id}/rerun-review")
def rerun_review(submission_id: int, user: auth.CurrentUser, db: auth.Db):
    """For example after the Gemini key was added on the server, or after the requirements changed."""
    submission = submission_for_lecturer(db, submission_id, user)
    no_paid_service(user)
    require(not submission.final_grade_approved, 409, "This grade is already approved, so its review stays as it is")
    version = submission.stored_path
    db.close()  # Gemini may take a minute
    if review.review_once(submission_id, version, more_tries=True) == "retry":
        ai.background(review.review_in_background, submission_id, version, review.RETRY_DELAYS)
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
             "approved": s.final_grade_approved}
            for number, s in enumerate(submissions, 1)
            if s.llm_review and (lecturer or s.final_grade_approved)]
