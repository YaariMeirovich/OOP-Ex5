"""Homework: assignments, submissions, lecturer approval and class feedback. The AI part is in review.py, and the
lists and the lecturer's overview are in overview.py.

The AI only advises. A student sees neither the review nor the grade before the lecturer approves,
and grading by hand always works without AI. A grade that is approved before the due date waits (HeldGrade) and comes
out by itself when the date passes, for the whole class together (publishing.py). What may happen to a submission
is in its class, core/models/homework.py.
"""
import json
from contextlib import asynccontextmanager
from hashlib import sha256
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth, sandbox
from backend.core import models
from backend.homework import email_updates, review, same_work
from backend.homework.due import due_moment, due_utc
from backend.homework.publishing import publish_grades
from backend.homework.views import lecturer_view, student_view
from backend.homework.work import names_by_email
from backend.services import uploads
from backend.core.common import (begin_write, course_members, find_course, lecturer_course, member_course,
                                 notify, one_at_a_time, refuse, require)
from backend.core.rules import one_line

router = APIRouter(prefix="/api", tags=["homework"])

MAX_FILES = 10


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


# ---- Assignments ----
def assignment_fields(form) -> dict:
    title = one_line(uploads.form_text(form, "title", 200, "The title"))
    require(title, 400, "Enter a title")
    due_date = uploads.form_text(form, "due_date", 20, "The due date")
    try:
        due_moment(due_date)
    except ValueError:
        raise HTTPException(400, "Enter a real due date and hour") from None
    return {"title": title, "due_date": due_date,
            "description": uploads.form_text(form, "description", 20000, "The instructions"),
            "rubric": uploads.form_text(form, "rubric", 5000, "The rubric")}


def require_later_revisions(assignment: models.Assignment):
    """A grade that waits for the due date brings a request for a revision with it, so the revision is due later."""
    for submission in assignment.submissions:
        asked = submission.held and submission.revision and submission.revision["due_date"]
        require(not asked or due_utc(asked) > due_utc(assignment.due_date), 400,
                "A revision that waits with a grade is due before this date. Change its date first")


def tell_course(db: Session, assignment: models.Assignment, created: bool):
    kind, title, message = ("new_assignment", "New assignment published", assignment.title) if created else (
        # The server does not know the reader's time zone: the browser turns this moment into a local hour.
        "assignment_updated", "Assignment updated", f"{assignment.title} · due {assignment.due_date}")
    notify(db, course_members(db, assignment.course_id), assignment.course_id, kind, title, message, "assignment", assignment.id)
    if created:
        email_updates.announce(db, assignment, due_utc(assignment.due_date))


def version_of(assignment: models.Assignment) -> str:
    """Changes with every edit, so an older window cannot undo a newer one without knowing."""
    words = (assignment.title, assignment.due_date, assignment.description, assignment.rubric, assignment.reference_path)
    return sha256(repr(words).encode()).hexdigest()[:16]


def save_assignment(form, db: Session, user: models.User, course_id: str | None = None,
                    assignment_id: int | None = None) -> dict:
    """Create (course_id) or edit (assignment_id). Existing submissions and grades are kept on edit."""
    fields = assignment_fields(form)
    files = uploads.form_files(form, "file")
    drop_file = form.get("remove_file") == "true"
    new = uploads.store(files, "brief") if files else None
    created, old_path = assignment_id is None, None
    try:
        begin_write(db)
        if created:
            lecturer_course(db, course_id, user)
            sandbox.check_room(db, user, models.Assignment, course_id=course_id)
            assignment = models.Assignment(course_id=course_id, reference_text="")
            db.add(assignment)
        else:
            assignment = assignment_for_lecturer(db, assignment_id, user)
            saved = not new and not drop_file and all(getattr(assignment, name) == value for name, value in fields.items())
            if not saved and form.get("seen") not in (None, version_of(assignment)):  # saved: its answer was lost on the way
                refuse(409, "CHANGED", "This assignment was changed in another window. Press Save again to replace that change,"
                       " or close and open Edit again to see it")
        for name, value in fields.items():
            setattr(assignment, name, value)
        if new or drop_file:
            old_path = assignment.put_file(new)
        require(assignment.description or assignment.reference_text, 400,
                "Provide readable assignment instructions or enter them as text")
        require_later_revisions(assignment)
        db.flush()
        tell_course(db, assignment, created)
        publish_grades(db, assignment)  # the lecturer may have moved the due date to a moment that has passed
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
async def upload_form(request: Request, max_files: int):
    form = await uploads.read_form(request, uploads.MAX_UPLOAD, max_files, "All files together must be under 50 MB")
    try:
        yield form
    finally:
        await form.close()  # deletes the temporary copies


@router.post("/courses/{course_id}/assignments", max_body_size=uploads.MAX_BODY)
async def create_assignment(course_id: str, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: title, due_date (a moment in UTC, 2027-01-03T21:59Z), description, rubric, file (optional)."""
    await run_in_threadpool(allow, db, lecturer_course, course_id, user)
    async with upload_form(request, 1) as form:
        return await run_in_threadpool(save_assignment, form, db, user, course_id=course_id)


@router.get("/assignments/{assignment_id}")
def get_assignment(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    a = assignment_for_member(db, assignment_id, user)
    lecturer = find_course(db, a.course_id).lecturer_email == user.email
    return {"id": a.id, "course_id": a.course_id, "trial": bool(a.course.trial), "version": version_of(a) if lecturer else None,
            "title": a.title, "description": a.description,
            "due_date": a.due_date, "rubric": a.rubric, "reference_name": a.reference_name,
            "reference_text_available": bool(a.reference_text),
            "reference_can_view": uploads.can_view(a.reference_path),
            # Technical extraction problems are only the lecturer's business.
            "extraction_note": a.reference_note if lecturer else None}


@router.patch("/assignments/{assignment_id}", max_body_size=uploads.MAX_BODY)
async def update_assignment(assignment_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart with all fields of the edit form: as in create, plus remove_file=true."""
    await run_in_threadpool(allow, db, assignment_for_lecturer, assignment_id, user)
    async with upload_form(request, 1) as form:
        return await run_in_threadpool(save_assignment, form, db, user, assignment_id=assignment_id)


def stored_files(assignment: models.Assignment) -> list[str]:
    names = [assignment.reference_path]
    for submission in assignment.submissions:
        names += [submission.stored_path, submission.aside and submission.aside.stored_path,
                  *(version["stored_path"] for version in submission.history)]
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


def download(stored: str | None, name: str, view: bool = False) -> FileResponse:
    path = uploads.path_of(stored)
    require(path, 404, "The file is not available")
    shown_as = uploads.VIEW_TYPES.get(path.suffix.lower())
    if view and shown_as:
        return FileResponse(path, filename=uploads.safe_name(name), media_type=shown_as, content_disposition_type="inline")
    # An attachment with a neutral type, so an uploaded HTML page never runs on our address.
    return FileResponse(path, filename=uploads.safe_name(name), media_type="application/octet-stream")


@router.get("/assignments/{assignment_id}/reference")
def download_reference(assignment_id: int, user: auth.CurrentUser, db: auth.Db, view: bool = False):
    assignment = assignment_for_member(db, assignment_id, user)
    return download(assignment.reference_path, assignment.reference_name or "assignment", view)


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


def tell_when_everyone_submitted(db: Session, assignment: models.Assignment):
    """The only news about submissions that the lecturer gets. Who submitted so far is always on the page of the assignment."""
    submitted = {email for email, in db.query(models.Submission.student_email).filter_by(assignment_id=assignment.id)}
    if submitted >= set(course_members(db, assignment.course_id)):
        notify(db, [find_course(db, assignment.course_id).lecturer_email], assignment.course_id, "all_submitted",
               "Everyone submitted", assignment.title, "assignment", assignment.id)


def save_submission(form, db: Session, assignment_id: int, user: models.User) -> dict:
    files = uploads.form_files(form, "files", "file")
    require(files, 400, "Attach at least one file")
    stored, name, text, note = uploads.store(files, "submission")
    old_path, counts = None, True
    try:
        same_work.prepare(db, assignment_id, user.email, stored)
        begin_write(db)
        assignment = assignment_for_student(db, assignment_id, user)
        publish_grades(db, assignment)  # the date may have passed a moment ago: a grade that waited is kept in the history
        submission = db.query(models.Submission).filter_by(
            assignment_id=assignment_id, student_email=user.email).first()
        first = submission is None
        asked = submission and submission.answered_revision
        check_seen_request(form, asked)
        if first:
            submission = models.Submission(assignment_id=assignment_id, student_email=user.email)
            db.add(submission)
        if submission.lecturer_decides:  # the other direction of the same rule is in imports.py
            counts = False
            old_path = (
                stored if same_work.same(submission.stored_path, stored) else submission.set_aside(name, stored, models.utcnow())
            )
        else:
            old_path = submission.put_version(name, stored, text, note, revision_answer(form, asked))
            submission.ai_status, submission.ai_error = review.first_status(submission)
        db.flush()
        if first:
            tell_when_everyone_submitted(db, assignment)
        answer = {
            "message": "Submission uploaded and saved",
            "submission_id": submission.id,
            **{
                key: student_view(submission)[key]
                for key in ("ai_status", "ai_error", "final_grade_approved", "lecturer_was_first")
            },
        }
        db.commit()
    except BaseException:
        db.rollback()
        uploads.remove(stored)
        raise
    uploads.remove(old_path)
    if counts and answer["ai_status"] == "pending":
        review.Review(answer["submission_id"], stored).start()
    return answer


@router.post("/assignments/{assignment_id}/submissions", max_body_size=uploads.MAX_BODY)
async def submit(assignment_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: files (1 to 10, 50 MB together). Several files are packed into one ZIP.

    Resubmitting replaces a version that is not approved. An approved one moves to the history, and its grade
    counts until the new one is approved. After a revision request: checklist (JSON list of the items the student saw),
    done (item numbers in it, from 0) and note. 409 REVISION_CHANGED when the request is not the same any more.
    While work that the lecturer imported waits for a grade, other work of the student is kept aside and does not count."""
    await run_in_threadpool(allow, db, assignment_for_student, assignment_id, user)
    async with upload_form(request, MAX_FILES) as form:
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
    names = names_by_email(db, submissions)
    return [lecturer_view(s, names.get(s.student_email)) for s in submissions]


@router.get("/submissions/{submission_id}/file")
def download_submission(submission_id: int, user: auth.CurrentUser, db: auth.Db, view: bool = False):
    submission = db.get(models.Submission, submission_id)
    require(submission, 404, "Submission not found")
    assignment = assignment_for_member(db, submission.assignment_id, user)
    require(user.email in (submission.student_email, find_course(db, assignment.course_id).lecturer_email), 403,
            "Not permitted to download this submission")
    name = submission.filename
    if submission.stored_path.endswith(".zip") and not name.lower().endswith(".zip"):
        name = f"submission-{submission.student_email.split('@')[0]}.zip"  # several files packed together
    return download(submission.stored_path, name, view)


@router.get("/submissions/{submission_id}/previous-file")
def download_previous(submission_id: int, user: auth.CurrentUser, db: auth.Db):
    submission = submission_for_lecturer(db, submission_id, user)
    require(submission.history, 404, "There is no earlier version")
    last = submission.history[-1]
    ending = Path(last["stored_path"] or "").suffix
    name = last["filename"] if last["filename"].lower().endswith(ending) else f"previous-version{ending}"
    return download(last["stored_path"], name)
