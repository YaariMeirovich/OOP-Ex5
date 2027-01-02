"""Submissions from a file of the lecturer: an Excel or CSV table with a line for each student and a link to a GitHub repository.

The repositories are downloaded in the background, and each one becomes an ordinary submission: the same file, AI review and
grade. An `ImportJob` is one file. It has an `ImportRow` for each line, and an `ImportedWork` puts one repository in the place of
one student.
"""

import logging
import re
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import ClassVar

from fastapi import APIRouter, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth
from backend.core import invites, models
from backend.core.common import begin_write, course_members, course_people, notify, refuse, require
from backend.core.database import SessionLocal
from backend.homework import review, same_work
from backend.homework.assignments import allow, assignment_for_lecturer
from backend.homework.import_table import emails_in, misspelled, name_only, read_table, students_in
from backend.homework.publishing import publish_grades
from backend.services import ai, uploads
from backend.services.github import Repository, Unavailable

router = APIRouter(prefix="/api", tags=["homework"])
log = logging.getLogger("smartclass.imports")

MAX_TABLE = 5 * 1024 * 1024
MAX_TEST_LINES = 5  # for the public test lecturer, whom anybody can open
DOWNLOADS = 3  # at the same time
OTHER_LINK = re.compile(r"https?://|www\.", re.IGNORECASE)


class NotReplaced(Exception):
    """The student keeps the submission that is already here, with the reason for the lecturer."""


class ImportedWork:
    """The repository of one student, on its way to become the submission.

    The student may have handed in too, a moment ago or at this very moment. The same work: nothing changes. Other work: the one
    of the lecturer counts, and the one of the student is kept aside. save_submission() has the same rule for a student who
    comes second, and the database lets only one of them in at a time, so the result does not depend on who was first."""

    def __init__(self, assignment_id: int, email: str, repository: Repository, archive):
        archive.seek(0)
        self.assignment_id, self.email = assignment_id, email
        self.filename = f"github.com/{repository.link}"[:255]
        self.stored, self.text, self.note = uploads.store_archive(archive, models.Submission.IMPORTED)

    def save(self):
        """Raises NotReplaced when the work that is already here stays."""
        unused, waiting = self.stored, None  # until the commit it is the new file that would be left over
        try:
            with SessionLocal() as db:
                same_work.prepare(db, self.assignment_id, self.email, self.stored)
                begin_write(db)
                assignment = self._assignment(db)
                publish_grades(db, assignment)
                submission = (
                    db.query(models.Submission).filter_by(assignment_id=self.assignment_id, student_email=self.email).first()
                )
                if self._already_here(db, submission):
                    db.commit()
                    return
                # also when an earlier import had already replaced the student's work
                if submission and not submission.lecturer_was_first:
                    self.stored = unused = uploads.rename(self.stored, models.Submission.IMPORTED_SECOND)
                submission, old = self._replace(submission) if submission else (self._add(db, assignment), None)
                submission.ai_status, submission.ai_error = review.first_status(submission)
                db.flush()
                waiting = submission.id if submission.ai_status == "pending" else None
                db.commit()
                unused = old
        finally:
            uploads.remove(unused)
        if waiting:
            review.Review(waiting, self.stored).start()

    def _assignment(self, db: Session) -> models.Assignment:
        assignment = db.get(models.Assignment, self.assignment_id)
        if not assignment or self.email not in course_members(db, assignment.course_id):
            raise NotReplaced("The assignment or the student is no longer in the course")
        return assignment

    def _already_here(self, db: Session, submission: models.Submission | None) -> bool:
        if not submission:
            return False
        if submission.final_grade_approved or submission.history:
            db.commit()  # the due date may have published this very grade
            raise NotReplaced("This submission already has a grade, so it was not replaced")
        return same_work.same(submission.stored_path, self.stored)

    def _add(self, db: Session, assignment: models.Assignment) -> models.Submission:
        submission = models.Submission(assignment_id=self.assignment_id, student_email=self.email)
        db.add(submission)
        self._put(submission)
        notify(
            db,
            [self.email],
            assignment.course_id,
            "submission_added",
            "Your lecturer added your submission",
            assignment.title,
            "assignment",
            self.assignment_id,
        )
        return submission

    def _replace(self, submission: models.Submission) -> tuple[models.Submission, str | None]:
        """The submission, and a file that nobody needs any more."""
        if submission.imported:
            return submission, self._put(submission)
        old = submission.set_aside(submission.filename, submission.stored_path, submission.submitted_at)
        self._put(submission)  # the file it returns is the one that was kept aside
        log.info("Submission %s: the work of the lecturer counts, and the other one was kept aside", submission.id)
        return submission, old

    def _put(self, submission: models.Submission) -> str | None:
        return submission.put_version(self.filename, self.stored, self.text, self.note)


class ImportRow:
    """One line of the table: waiting, downloading, and then saved, kept (the work that was here stays) or failed."""

    def __init__(self, line: int, who: str, repository: Repository | None, emails: list[str], problem: str = "",
                 note: str = ""):
        self.line, self.who, self.repository, self.emails = line, who, repository, emails
        self.state, self.message = ("failed", problem) if problem else ("waiting", "")
        self.note = note  # said after the work is saved

    @classmethod
    def read(cls, line: int, cells: list[str], members: dict[str, str], taken: dict[str, Repository],
             own: set[str] = frozenset()) -> "ImportRow | None":
        """None for a title or a note: a line without a link and without a student. taken: the students of earlier lines.
        own: the students whose email is in any line with a link."""
        repository, (emails, unsure) = Repository.in_cells(cells), students_in(cells, members)
        ask = f"{unsure} may be somebody else in this line. Write the email too" if unsure else ""
        if not (repository or emails or unsure or any(OTHER_LINK.search(cell) for cell in cells)):
            return None
        problem = ""
        if not repository:
            problem = "No link to a GitHub repository"
        elif not emails:
            problem = ask or "No student of this course was found in this line"
        elif left := [email for email in emails if email not in taken]:
            if any(taken[email] != repository for email in emails if email in taken):
                problem = "This student already has an earlier line in the file"
            emails = left if not problem else emails  # a partner who sent the same work: whoever has it already is done
        else:
            problem = "This student already has an earlier line in the file"
        who = ", ".join(members[email] or email for email in emails)
        return cls(
            line,
            who or next((cell for cell in cells if cell and not OTHER_LINK.search(cell)), "")[:120],
            repository,
            emails,
            problem,
            ask or cls.doubt(cells, members, own),
        )

    @staticmethod
    def doubt(cells: list[str], members: dict[str, str], own: set[str]) -> str:
        """What the lecturer should look at after the work was saved."""
        if address := misspelled(cells, members):
            return f"No student of this course has the address {address}"
        name = name_only(cells, members, own)
        return f"{name} is written without an email, so only the student with the email got this work" if name else ""

    @property
    def waiting(self) -> bool:
        return self.state == "waiting"

    def run(self, assignment_id: int):
        self.state = "downloading"
        try:
            self.state, self.message = self._bring(assignment_id)
        except Unavailable as error:
            self.state, self.message = "failed", str(error)
        except Exception:
            log.exception("Line %s of a table of submissions was not saved", self.line)
            self.state, self.message = "failed", "This line could not be saved. Import the file again"

    def _bring(self, assignment_id: int) -> tuple[str, str]:
        """The new state and its message. Students who worked together get the same repository."""
        kept = []
        with tempfile.TemporaryFile() as archive:
            self.repository.download(archive)
            for email in self.emails:
                try:
                    ImportedWork(assignment_id, email, self.repository, archive).save()
                except NotReplaced as reason:
                    kept.append(str(reason))
        return "kept" if len(kept) == len(self.emails) else "saved", kept[0] if kept else self.note

    def view(self) -> dict:
        return {"line": self.line, "who": self.who, "link": self.repository.link if self.repository else "",
                "state": self.state, "message": self.message}


class ImportJob:
    """One file of the lecturer. An assignment has one at a time, and the newest one is remembered until the server restarts."""
    newest: ClassVar[dict[int, "ImportJob"]] = {}  # assignment id -> job, in memory because the app runs as one process
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, assignment_id: int, rows: list[ImportRow]):
        self.assignment_id, self.rows, self.running = assignment_id, rows, True

    @classmethod
    def plan(cls, assignment_id: int, lines: list[tuple[int, list[str]]], members: dict[str, str]) -> "ImportJob":
        """What will happen with each line. members: email -> name."""
        rows, taken = [], {}
        own = {email for _, cells in lines if Repository.in_cells(cells) for email in emails_in(cells)}
        for number, cells in lines:
            if row := ImportRow.read(number, cells, members, taken, own):
                rows.append(row)
                taken.update(dict.fromkeys(row.emails, row.repository) if row.waiting else {})
        require(rows, 422, "No links to GitHub repositories were found in the file")
        return cls(assignment_id, rows)

    def start(self) -> dict:
        """What the page shows first. The work goes on in the background."""
        with self._lock:  # two files that arrive together do not both start
            earlier = self.newest.get(self.assignment_id)
            if earlier and earlier.running:
                refuse(409, "RUNNING", "Another file is being imported now. Wait until it ends")
            self.newest[self.assignment_id] = self
        answer = self.view()
        ai.background(self.run)
        return answer

    def run(self):
        try:
            with ThreadPoolExecutor(DOWNLOADS) as pool:
                list(pool.map(lambda row: row.run(self.assignment_id), [row for row in self.rows if row.waiting]))
        finally:
            self.running = False

    def view(self) -> dict:
        return {"state": "running" if self.running else "done", "rows": [row.view() for row in self.rows]}


# ---- Routes ----
def start(db: Session, assignment_id: int, user: models.User, name: str, content: bytes) -> dict:
    lines = read_table(name, content)
    assignment = assignment_for_lecturer(db, assignment_id, user)  # things may have changed during the upload
    members = course_people(db, assignment.course_id)
    require(members, 409, "Add students to the course first")
    job = ImportJob.plan(assignment_id, lines, members)
    if invites.is_test(user.email):
        require(len(job.rows) <= MAX_TEST_LINES, 413, f"The test account can import up to {MAX_TEST_LINES} lines")
    return job.start()


@router.post("/assignments/{assignment_id}/import", max_body_size=MAX_TABLE + uploads.FORM_OVERHEAD)
async def import_submissions(assignment_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: file, a table (.xlsx or .csv) with a student and a GitHub link in each line. The work goes on in the
    background."""
    await run_in_threadpool(allow, db, assignment_for_lecturer, assignment_id, user)
    form = await uploads.read_form(request, MAX_TABLE, 1, "The file is too large. It can be up to 5 MB")
    try:
        files = uploads.form_files(form, "file")
        require(files, 400, "Choose an Excel or CSV file")
        content = await files[0].read()
        return await run_in_threadpool(start, db, assignment_id, user, files[0].filename, content)
    finally:
        await form.close()


@router.get("/assignments/{assignment_id}/import")
def import_state(assignment_id: int, user: auth.CurrentUser, db: auth.Db):
    assignment_for_lecturer(db, assignment_id, user)
    job = ImportJob.newest.get(assignment_id)
    return job.view() if job else {"state": "idle", "rows": []}
