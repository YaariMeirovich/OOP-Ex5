"""People from a CSV file into one institution, and a list of people into a CSV file.

An import only adds. It never changes, moves or disables an account that exists, and who is missing from the file is not
touched. The page sends the file twice: once to look, and once with the digest of what it showed."""
import csv
import hashlib
import io
import json
from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Response, UploadFile

from backend.accounts import auth
from backend.admin import accounts, users
from backend.admin.guard import Admin, record
from backend.admin.institutions import find_active
from backend.core import models
from backend.core.common import refuse, require, write_lock
from backend.core.rules import DIRECTION
from backend.homework.due import ISRAEL
from backend.services.excel import safe_cell

router = APIRouter(prefix="/api/admin", tags=["admin"])
COLUMNS = ("email", "role", "name")
MOST_BYTES, MOST_ROWS = 900_000, 5000
ROLES = {"student": "student", "learner": "student", "סטודנט": "student", "סטודנטית": "student",
         "lecturer": "lecturer", "instructor": "lecturer", "מרצה": "lecturer"}


def read_rows(content: bytes) -> list[tuple[int, dict | None]]:
    """[(line in the file, {column: text})]. None: the line has another number of columns than the titles."""
    require(len(content) <= MOST_BYTES, 413, "The file is too large. Split it into smaller files")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = content.decode("cp1255")  # Excel on a Hebrew computer, saved as plain "CSV"
        except UnicodeDecodeError:
            refuse(422, "BAD_FILE", "This file could not be read. In Excel, save it as \"CSV UTF-8\"")
    text = DIRECTION.sub("", text)
    first = next((line for line in text.splitlines() if line.strip()), "")
    separator = max(",;\t", key=first.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator, strict=True)
    try:
        lines = [(reader.line_num, row) for row in reader if any(cell.strip() for cell in row)]
    except csv.Error:
        refuse(422, "BAD_FILE", "This is not a complete CSV file. A quotation mark is open or in the wrong place")
    titles = [cell.strip().lower() for cell in lines[0][1]] if lines else []
    if "\0" in text or any(titles.count(name) != 1 for name in COLUMNS):
        refuse(422, "BAD_TITLES", "The first line must have the titles: email, role, name")
    require(len(lines) - 1 <= MOST_ROWS, 422, f"At most {MOST_ROWS} people in one file")
    while titles and not titles[-1]:
        titles.pop()  # Excel adds empty columns
    found = []
    for number, row in lines[1:]:
        while len(row) > len(titles) and not row[-1].strip():
            row.pop()
        found.append((number, dict(zip(titles, row)) if len(row) == len(titles) else None))
    return found


def look(db, institution: models.Institution, content: bytes) -> dict:
    """What an import would do. Reads only."""
    known = {email: (role, place) for email, role, place in accounts.people(db).with_entities(
        models.User.email, models.User.role, models.ManagedAccount.institution_id)}
    result, seen = [], set()
    for number, row in read_rows(content):
        email, name, role = "", "", None
        if row is None:
            problem = "bad_columns"
        else:
            email, name = row["email"].strip().lower(), " ".join(row["name"].split())
            role = ROLES.get(row["role"].strip().lower())
            problem = users.why_not_email(email)
            if not problem and email in seen:
                problem = "twice"
            elif not problem and email in known:
                same = known[email] == (role, institution.id)
                problem = "exists" if same else "exists_unassigned" if known[email] == (role, None) else "conflict"
            elif not problem and not role:
                problem = "bad_role"
            elif not problem and (not 1 <= len(name) <= 100 or not name.isprintable()):
                problem = "bad_name"
            seen.add(email)
        result.append({"line": number, "email": email[:254], "name": name[:100], "role": role, "result": problem or "new"})
    new = [[row["email"], row["name"], row["role"]] for row in result if row["result"] == "new"]
    digest = hashlib.sha256(json.dumps([institution.id, new]).encode()).hexdigest()
    return {"institution": {"id": institution.id, "name": institution.name}, "rows": result, "new": len(new), "digest": digest}


@router.post("/import/preview")
def preview(file: UploadFile, institution_id: Annotated[int, Form()], admin: Admin, db: auth.Db):
    return look(db, find_active(db, institution_id), file.file.read())


@router.post("/import/confirm")
def confirm(file: UploadFile, institution_id: Annotated[int, Form()], digest: Annotated[str, Form(max_length=64)],
            admin: Admin, db: auth.Db):
    """Everybody the preview marked as new, or nobody."""
    content = file.file.read()
    with write_lock(db):
        institution = find_active(db, institution_id)
        plan = look(db, institution, content)
        if plan["digest"] != digest:
            refuse(409, "CHANGED", "The accounts changed after the preview. Look at the new preview first")
        require(plan["new"], 422, "There is nobody new in this file")
        now = models.utcnow()
        for row in plan["rows"]:
            if row["result"] == "new":
                users.create(db, None, row["email"], row["name"], row["role"], institution.id, True, now)
        record(db, admin, "csv_imported", institution=institution, detail=str(plan["new"]))
    return {"added": plan["new"]}


@router.get("/export")
def export(admin: Admin, db: auth.Db, filters: Annotated[users.Filters, Depends()]):
    """The list as it is on the page, with all its pages. The first columns fit an import."""
    file = io.StringIO()
    writer = csv.writer(file, quoting=csv.QUOTE_ALL)  # so ; inside a name never starts a new cell with a formula
    writer.writerow([*COLUMNS, "institution", "status", "date_added"])
    for row in users.rows(filters.apply(accounts.people(db))):
        user, added, _, institution, state = row
        day = added.replace(tzinfo=UTC).astimezone(ISRAEL).date().isoformat() if added else ""
        writer.writerow([safe_cell(text) for text in (user.email, user.role, user.name, institution or "", state, day)])
    return Response("\ufeff" + file.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="smartclass-users.csv"'})


@router.get("/template")
def template(admin: Admin):
    """With the mark that lets Excel show Hebrew names."""
    return Response("\ufeffemail,role,name\r\n", media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="smartclass-template.csv"'})
