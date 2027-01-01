"""Submissions from a file of the lecturer: an Excel or CSV table with a line for each student and a link to a GitHub repository.

There is no fixed form. In every line we look for a link, and for a student of the course by email or by name, in any column.
The repositories are downloaded in the background, and each one becomes an ordinary submission: the same file, AI review and grade.
"""
import csv
import io
import logging
import re
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import httpx
import openpyxl
from fastapi import APIRouter, Request
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.accounts import auth
from backend.core import invites, models
from backend.core.common import begin_write, course_members, course_people, notify, refuse, require
from backend.core.database import SessionLocal
from backend.homework import review, same_work
from backend.homework.assignments import allow, assignment_for_lecturer
from backend.homework.publishing import publish_grades
from backend.services import ai, uploads

router = APIRouter(prefix="/api", tags=["homework"])
log = logging.getLogger("smartclass.imports")

MAX_TABLE, MAX_UNPACKED = 5 * 1024 * 1024, 40 * 1024 * 1024
MAX_LINES, MAX_CELLS, MAX_CELL = 500, 40, 2000
MAX_TEST_LINES = 5  # for the public test lecturer, whom anybody can open
MAX_REPOSITORY = uploads.MAX_UPLOAD
DOWNLOADS = 3  # at the same time
GITHUB = re.compile(r"(?<![\w.-])(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)([a-z0-9][a-z0-9-]{0,38})/([\w.-]{1,100})(?:/tree/([\w./-]{1,200}))?",
                    re.ASCII | re.IGNORECASE)
OTHER_LINK = re.compile(r"https?://|www\.", re.IGNORECASE)
EMAIL = re.compile(r"[a-z0-9][a-z0-9._%+-]*@[a-z0-9.-]+\.[a-z]{2,}", re.IGNORECASE)
JOBS: dict[int, dict] = {}  # assignment id -> {"state", "rows"}, in memory because the app runs as one process


# ---- Reading the table ----
def read_table(name: str, content: bytes) -> list[tuple[int, list[str]]]:
    """(number of the line, its cells) for every line that is not empty."""
    kind = Path(name).suffix.lower()
    try:
        lines = {".xlsx": excel_lines, ".xlsm": excel_lines, ".csv": csv_lines}[kind](content)
    except KeyError:
        refuse(415, "TABLE_TYPE", "Use an Excel file (.xlsx) or a CSV file")
    except Exception as error:  # openpyxl raises many kinds of errors for a damaged file
        log.info("A table of submissions could not be read: %s", type(error).__name__)
        refuse(422, "TABLE_INVALID", "The file could not be read. Save it again as Excel (.xlsx) or CSV")
    lines = [(number, cells) for number, cells in lines if any(cells)]
    require(lines, 422, "The file is empty")
    require(len(lines) <= MAX_LINES, 413, f"The file can have up to {MAX_LINES} lines")
    return lines


def excel_lines(content: bytes) -> list[tuple[int, list[str]]]:
    """The first sheet that has a link to GitHub, because a cover page may come before it. Otherwise the first sheet."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED:
            raise ValueError("too large")
    written, results = (openpyxl.load_workbook(io.BytesIO(content), data_only=kind).worksheets for kind in (False, True))
    first = None
    for sheet, shown in zip(written, results, strict=True):
        rows = zip(*(page.iter_rows(max_row=MAX_LINES + 2, max_col=MAX_CELLS) for page in (sheet, shown)), strict=True)
        lines = [(row[0].row, [cell_text(*pair) for pair in zip(row, same_row, strict=True)]) for row, same_row in rows]
        if any(repository_in(cells) for _, cells in lines):
            return lines
        first = first or lines
    return first or []


def cell_text(cell, shown) -> str:
    """The address may be behind the words of the cell ("My project"), and a formula has a result, or a link inside it."""
    parts = [shown.value, cell.hyperlink and cell.hyperlink.target]
    if str(cell.value).startswith("=") and (shown.value is None or "://" in str(cell.value)):
        parts.append(cell.value)
    return " ".join(str(part) for part in parts if part is not None).strip()[:MAX_CELL]


def csv_lines(content: bytes) -> list[tuple[int, list[str]]]:
    text = uploads.decode(content)
    try:
        dialect = csv.Sniffer().sniff(text[:4000], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    return [(reader.line_num, [cell.strip()[:MAX_CELL] for cell in row[:MAX_CELLS]]) for row in reader]


def plain(name: str) -> str:
    return " ".join((name or "").split()).casefold()


def students_in(cells: list[str], members: dict[str, str]) -> list[str]:
    """The students of the course in this line, by email, and otherwise by name. members: email -> name.

    A first name and a last name may be in two cells, in any order. A name that two students share finds nobody."""
    found = [email.lower() for cell in cells for email in EMAIL.findall(cell)]
    if any(email in members for email in found):
        return list(dict.fromkeys(email for email in found if email in members))
    by_name = {}
    for email, name in members.items():
        if plain(name):  # an empty cell is not the name of a student who has none yet
            by_name.setdefault(plain(name), []).append(email)
    pairs = zip(cells, cells[1:])
    words = [*cells, *(f"{one} {other}" for one, other in pairs), *(f"{other} {one}" for one, other in zip(cells, cells[1:]))]
    owners = [by_name[plain(word)] for word in words if plain(word) in by_name]
    return list(dict.fromkeys(owner[0] for owner in owners if len(owner) == 1))


def repository_in(cells: list[str]) -> tuple[str, str, str] | None:
    """(owner, repository, branch or "") of the first GitHub link."""
    for cell in cells:
        if match := GITHUB.search(cell):
            owner, name, branch = match[1], re.sub(r"\.git$", "", match[2].rstrip(".")), (match[3] or "").strip("/.")
            if name.strip(".") and ".." not in branch:
                return owner, name, branch
    return None


def plan(lines, members: dict[str, str]) -> list[dict]:
    """What will happen with each line. A line without a link and without a student is a title or a note, and is left out."""
    rows, taken = [], set()
    for number, cells in lines:
        link, emails = repository_in(cells), students_in(cells, members)
        if not link and not emails:
            if not any(OTHER_LINK.search(cell) for cell in cells):
                continue
        row = {"line": number, "who": ", ".join(members[email] or email for email in emails) or next((cell for cell in cells if cell and not OTHER_LINK.search(cell)), "")[:120],
               "link": f"{link[0]}/{link[1]}" if link else "", "state": "waiting", "message": "", "emails": emails, "repository": link}
        if not link:
            row.update(state="failed", message="No link to a GitHub repository")
        elif not emails:
            row.update(state="failed", message="No student of this course was found in this line")
        elif taken & set(emails):
            row.update(state="failed", message="This student already has an earlier line in the file")
        else:
            taken |= set(emails)
        rows.append(row)
    require(rows, 422, "No links to GitHub repositories were found in the file")
    return rows


# ---- Downloading ----
class Unavailable(Exception):
    """A repository that cannot be used, with words for the lecturer."""


def download(repository: tuple[str, str, str], target):
    """Writes the files of the newest commit as a ZIP. The address is always built here, so no other site is ever asked."""
    owner, name, branch = repository
    # A link to a folder looks like a branch with a slash, so the first part alone is tried too.
    tries = [f"refs/heads/{branch}", f"refs/heads/{branch.split('/')[0]}", f"refs/tags/{branch}"] if branch else ["HEAD"]
    with httpx.Client(timeout=httpx.Timeout(60, connect=15), follow_redirects=False) as client:
        for reference in dict.fromkeys(tries):
            address = f"https://codeload.github.com/{quote(owner)}/{quote(name)}/zip/{quote(reference)}"
            try:
                with client.stream("GET", address) as answer:
                    if answer.status_code == 404:
                        continue
                    if answer.status_code != 200:
                        raise Unavailable("GitHub did not answer. Import the file again in a few minutes")
                    size = 0
                    for part in answer.iter_bytes():
                        size += len(part)
                        if size > MAX_REPOSITORY:
                            raise Unavailable("The repository is larger than 50 MB")
                        target.write(part)
            except httpx.HTTPError:
                raise Unavailable("GitHub did not answer. Import the file again in a few minutes") from None
            target.seek(0)
            if not zipfile.is_zipfile(target):
                raise Unavailable("GitHub did not answer. Import the file again in a few minutes")
            return
    raise Unavailable("The repository was not found. It may be private, or the link is wrong")


# ---- Saving ----
def save(assignment_id: int, email: str, name: str, archive) -> str | None:
    """One student gets the repository as a submission. Returns why not, or None.

    The student may have handed in too, a moment ago or at this very moment. The same work: nothing changes. Other work: the one
    of the lecturer counts, and the one of the student is kept aside. save_submission() has the same rule for a student who
    comes second, and the database lets only one of them in at a time, so the result does not depend on who was first."""
    archive.seek(0)
    stored, text, note = uploads.store_archive(archive, models.Submission.IMPORTED)
    unused, asks_ai = stored, False
    try:
        with SessionLocal() as db:
            same_work.prepare(db, assignment_id, email, stored)
            begin_write(db)
            assignment = db.get(models.Assignment, assignment_id)
            if not assignment or email not in course_members(db, assignment.course_id):
                return "The assignment or the student is no longer in the course"
            publish_grades(db, assignment)
            submission = db.query(models.Submission).filter_by(assignment_id=assignment_id, student_email=email).first()
            if submission and (submission.final_grade_approved or submission.history):
                db.commit()
                return "This submission already has a grade, so it was not replaced"
            if submission and same_work.same(submission.stored_path, stored):
                db.commit()
                return None
            if submission and not submission.lecturer_was_first:  # also when an earlier import had already replaced the student's work
                stored = unused = uploads.rename(stored, models.Submission.IMPORTED_SECOND)
            if submission and not submission.imported:
                old = submission.set_aside(submission.filename, submission.stored_path, submission.submitted_at)
                submission.put_version(shown_name(name), stored, text, note)  # the file it returns is the one that was kept aside
                log.info("Submission %s: the work of the lecturer counts, and the other one was kept aside", submission.id)
            elif submission:
                old = submission.put_version(shown_name(name), stored, text, note)
            else:
                submission, old = models.Submission(assignment_id=assignment_id, student_email=email), None
                db.add(submission)
                submission.put_version(shown_name(name), stored, text, note)
                notify(db, [email], assignment.course_id, "submission_added", "Your lecturer added your submission", assignment.title,
                       "assignment", assignment_id)
            submission.ai_status, submission.ai_error = review.first_status(submission)
            db.flush()
            number, asks_ai = submission.id, submission.ai_status == "pending"
            db.commit()
            unused = old  # only now: until the commit it is the new file that would be left over
    finally:
        uploads.remove(unused)
    if asks_ai:
        ai.background(review.review_in_background, number, stored)
    return None


def shown_name(repository: str) -> str:
    return f"github.com/{repository}"[:255]


def import_row(assignment_id: int, row: dict):
    row["state"] = "downloading"
    try:
        with tempfile.TemporaryFile() as archive:
            download(row["repository"], archive)
            reasons = [save(assignment_id, email, row["link"], archive) for email in row["emails"]]
        kept = [reason for reason in reasons if reason]
        row.update(state="kept" if len(kept) == len(reasons) else "saved", message=kept[0] if kept else "")
    except Unavailable as error:
        row.update(state="failed", message=str(error))
    except Exception:
        log.exception("Line %s of a table of submissions was not saved", row["line"])
        row.update(state="failed", message="This line could not be saved. Import the file again")


def run_import(assignment_id: int, job: dict):
    try:
        with ThreadPoolExecutor(DOWNLOADS) as pool:
            list(pool.map(lambda row: import_row(assignment_id, row), [row for row in job["rows"] if row["state"] == "waiting"]))
    finally:
        job["state"] = "done"


# ---- Routes ----
def view(job: dict | None) -> dict:
    """Without what only the server needs."""
    if not job:
        return {"state": "idle", "rows": []}
    return {"state": job["state"], "rows": [{key: row[key] for key in ("line", "who", "link", "state", "message")} for row in job["rows"]]}


def start(db: Session, assignment_id: int, user: models.User, name: str, content: bytes) -> dict:
    lines = read_table(name, content)
    assignment = assignment_for_lecturer(db, assignment_id, user)  # things may have changed during the upload
    members = course_people(db, assignment.course_id)
    require(members, 409, "Add students to the course first")
    rows = plan(lines, members)
    if invites.is_test(user.email):
        require(len(rows) <= MAX_TEST_LINES, 413, f"The test account can import up to {MAX_TEST_LINES} lines")
    if JOBS.get(assignment_id, {}).get("state") == "running":
        refuse(409, "RUNNING", "Another file is being imported now. Wait until it ends")
    job = JOBS[assignment_id] = {"state": "running", "rows": rows}
    answer = view(job)
    ai.background(run_import, assignment_id, job)
    return answer


@router.post("/assignments/{assignment_id}/import", max_body_size=MAX_TABLE + uploads.FORM_OVERHEAD)
async def import_submissions(assignment_id: int, request: Request, user: auth.CurrentUser, db: auth.Db):
    """Multipart: file, a table (.xlsx or .csv) with a student and a GitHub link in each line. The work goes on in the background."""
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
    return view(JOBS.get(assignment_id))
