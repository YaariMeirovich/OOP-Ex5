"""Who belongs to the institution: institution/lecturers.csv and institution/students.csv (email,name).

People that the admin portal manages are left alone too: the portal decides about them, and compare() lists them.

The two files are the complete list of the people they manage. Somebody who is removed from a file is switched off,
not deleted: the account cannot sign in, its open sign-ins end, and all its history stays. Adding the line again
switches the account on. Everybody else is left alone: test accounts, people from the older roster command and
people who signed up by themselves. The files say nothing about courses.
"""
import csv
import hashlib
import json
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.core import access, config, invites, models
from backend.core.common import begin_write, valid_email

FOLDER = config.PROJECT / "institution"
FILES = {"lecturer": "lecturers.csv", "student": "students.csv"}
MOST_PEOPLE = 20_000


class ListError(ValueError):
    """One or more problems in the files. Nothing was changed."""


# ---- Files ----
def read_file(path: Path) -> list[list[str]]:
    """[[email, name], ...] exactly as written. A missing file is an error, never an empty list."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as file:
            rows = [row for row in csv.reader(file) if any(cell.strip() for cell in row)]
    except FileNotFoundError:
        raise ListError(f"{path} does not exist. Create the empty files with: python manage.py members init") from None
    except (UnicodeDecodeError, csv.Error):
        raise ListError(f"{path.name}: save the file as \"CSV UTF-8\"") from None
    if not rows or [cell.strip().lower() for cell in rows[0]] != ["email", "name"]:
        raise ListError(f"{path.name}: the first line must be exactly: email,name")
    if wrong := [number for number, row in enumerate(rows[1:], 2) if len(row) != 2]:
        raise ListError(f"{path.name}: row {wrong[0]} does not have two columns. "
                        "Put a name that contains a comma in \"quotes\"")
    return rows[1:]


def read_folder() -> dict[str, list[list[str]]]:
    return {role: read_file(FOLDER / name) for role, name in FILES.items()}


def clean(lists: dict) -> dict[str, tuple[str, str]]:
    """{email: (name, role)}. Reports all the problems at once."""
    people, problems = {}, []
    if sum(len(rows) for rows in lists.values()) > MOST_PEOPLE:
        raise ListError(f"At most {MOST_PEOPLE} people")
    for role, file in FILES.items():
        for number, row in enumerate(lists[role], 2):
            email, name = row[0].strip().lower(), " ".join(row[1].split())
            where = f"{file}, row {number}"  # row 1 holds the titles
            if not valid_email(email):
                problems.append(f"{where}: this is not an email address")
            elif invites.is_test(email):
                problems.append(f"{where}: {email} is a test account")
            elif access.is_super_admin(email):
                problems.append(f"{where}: this address is reserved for the administrator")
            elif not 1 <= len(name) <= 100 or not name.isprintable():
                problems.append(f"{where}: the name must have 1 to 100 letters")
            elif email in people:
                other = "twice" if people[email][1] == role else "in both files"
                problems.append(f"{where}: {email} appears {other}")
            else:
                people[email] = name, role
    if problems:
        raise ListError("\n".join(problems[:20] + [f"... and {len(problems) - 20} more"] * (len(problems) > 20)))
    return people


# ---- Compare and apply ----
def compare(db: Session, lists: dict) -> dict:
    """What would change. Reads only."""
    people = clean(lists)
    users = {user.email: user for user in db.query(models.User)}
    members = {member.email: member for member in db.query(models.Member)}
    portal = {email for email, in db.query(models.User.email).join(
        models.ManagedAccount, models.ManagedAccount.user_id == models.User.id)}
    in_portal = [[email, name, role] for email, (name, role) in sorted(people.items()) if email in portal]
    people = {email: person for email, person in people.items() if email not in portal}
    changes = {"add": [], "adopt": [], "rename": [], "activate": [], "deactivate": []}
    problems = []
    for email, (name, role) in sorted(people.items()):
        user, member = users.get(email), members.get(email)
        if user and user.role != role:
            problems.append(f"{email} already has a {user.role} account, and an account keeps its role. "
                            "Use another email for the other role")
        elif not user:
            changes["add"].append([email, name, role])
        else:
            if not member:
                changes["adopt"].append([email, name, role])
            elif not member.active:
                changes["activate"].append([email, name, role])
            if user.name != name:
                changes["rename"].append([email, name, role])
    if problems:
        raise ListError("\n".join(problems[:20]))
    current = [member for member in members.values() if member.active and member.email not in portal]
    changes["deactivate"] = [[m.email, users[m.email].name if m.email in users else m.email, m.role]
                             for m in sorted(current, key=lambda m: m.email) if m.email not in people]
    removed = {role: sum(row[2] == role for row in changes["deactivate"]) for role in FILES}
    many = any(count and (count == total or total > 3 and count > total // 2) for role, count in removed.items()
               for total in [sum(m.role == role for m in current)])
    digest = hashlib.sha256(json.dumps(changes, sort_keys=True).encode()).hexdigest()[:16]
    return {**changes, "people": len(people), "portal": in_portal, "many_removed": many, "digest": digest}


def apply(db: Session, lists: dict, digest: str, allow_many: bool = False) -> dict:
    """Everything or nothing, and only what the preview with this digest showed."""
    begin_write(db)
    try:
        changes = compare(db, lists)
        if changes["digest"] != digest:
            raise ListError("The accounts changed after the preview. Look at a new preview first")
        if changes["many_removed"] and not allow_many:
            raise ListError("This would switch off a whole list or more than half of it. If that is right, "
                            "add --allow-many")
        now = models.utcnow()
        for email, name, role in changes["add"]:
            db.merge(models.User(email=email, name=name, role=role))
        for email, name, _ in changes["rename"]:
            db.query(models.User).filter_by(email=email).update({"name": name})
        for email, _, role in changes["add"] + changes["adopt"] + changes["activate"]:
            db.merge(models.Member(email=email, role=role, active=True, changed_at=now))
        gone = [row[0] for row in changes["deactivate"]]
        for email in gone:
            db.get(models.Member, email).active = False
            db.get(models.Member, email).changed_at = now
            db.execute(delete(models.LoginSession).where(models.LoginSession.email == email))
            db.execute(delete(models.LoginChallenge).where(models.LoginChallenge.email == email))
        db.commit()
        return changes
    except BaseException:
        db.rollback()
        raise
