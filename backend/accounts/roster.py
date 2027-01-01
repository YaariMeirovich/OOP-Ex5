"""The roster CSV: people, courses and enrollments in one file. The membership files are in members.py."""
import argparse
import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from backend.core import access, invites, models
from backend.core.common import valid_email
from backend.core.database import SessionLocal

CSV_HEADER = ["email", "name", "course_id", "course_title", "role"]


@dataclass
class Roster:
    """One file that was read and checked by itself, before it meets the database."""
    people: dict[str, tuple[str, str]] = field(default_factory=dict)    # email: (name, role)
    titles: dict[str, str] = field(default_factory=dict)                # course: title
    lecturers: dict[str, str] = field(default_factory=dict)             # course: email
    enrollments: dict[tuple[str, str], None] = field(default_factory=dict)  # (email, course), in the order of the file

    def add(self, email: str, name: str, course: str, title: str, role: str, where: str):
        email = email.lower()
        if not valid_email(email) or invites.is_test(email) or not 1 <= len(name) <= 100 or role not in ("student", "lecturer"):
            raise ValueError(f"Invalid email, name or role at {where}")
        if access.is_super_admin(email):
            raise ValueError(f"The address at {where} is reserved for the administrator")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", course) or not 1 <= len(title) <= 100:
            raise ValueError(f"Invalid course at {where}")
        if self.people.setdefault(email, (name, role)) != (name, role):
            raise ValueError(f"Conflicting name or role for the same email at {where}")
        if self.titles.setdefault(course, title) != title or (email, course) in self.enrollments:
            raise ValueError(f"Conflicting title or duplicate enrollment at {where}")
        if role == "lecturer" and self.lecturers.setdefault(course, email) != email:
            raise ValueError(f"A course has one lecturer; second lecturer at {where}")
        self.enrollments[email, course] = None


def read(path) -> Roster:
    roster = Roster()
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != CSV_HEADER:
            raise ValueError("Expected header " + ",".join(CSV_HEADER))
        for raw in reader:
            where = f"row {reader.line_num}"
            if None in raw or None in raw.values():
                raise ValueError(f"Wrong number of columns at {where}")
            roster.add(*(raw[column].strip() for column in CSV_HEADER), where=where)
    return roster


def save_person(db, email: str, name: str, role: str):
    user = db.query(models.User).filter_by(email=email).first()
    if not user:
        db.add(models.User(email=email, name=name, role=role))
    elif user.role != role:
        raise ValueError(f"{email} is already registered as {user.role}")
    elif not access.managed(db, email):  # the admin portal decides about the names of its people
        user.name = name


def save_course(db, course_id: str, title: str, owner: str | None):
    course = db.query(models.Course).filter_by(course_id=course_id).first()
    if not course:
        if not owner:
            raise ValueError(f"New course {course_id} needs a lecturer row")
        db.add(models.Course(course_id=course_id, title=title, description="", lecturer_email=owner))
        return
    if invites.is_test(course.lecturer_email):
        raise ValueError(f"{course_id} belongs to the test accounts. Use another course ID")
    if owner and course.lecturer_email != owner:
        raise ValueError(f"{course_id} already belongs to another lecturer")
    course.title = title


def enroll(db, email: str, course_id: str):
    if db.query(models.StudentCourse).filter_by(student_email=email, course_id=course_id).first():
        return
    course = db.query(models.Course).filter_by(course_id=course_id).one()
    if course.trial:
        raise ValueError(f"{course_id} is a trial course. Students cannot be in it")
    if not access.may_join(db, course, email):
        raise ValueError(f"{email} and the lecturer of {course_id} belong to different institutions")
    db.add(models.StudentCourse(student_email=email, course_id=course_id))


def import_csv(path) -> int:
    """Merge a UTF-8 roster of users and courses. Any bad row cancels the whole import."""
    roster = read(path)
    with SessionLocal.begin() as db:
        for email, (name, role) in roster.people.items():
            save_person(db, email, name, role)
        for course_id, title in roster.titles.items():
            save_course(db, course_id, title, roster.lecturers.get(course_id))
        db.flush()
        for email, course_id in roster.enrollments:
            if roster.people[email][1] == "student":
                enroll(db, email, course_id)
    return len(roster.enrollments)


if __name__ == "__main__":
    from backend.core import database
    parser = argparse.ArgumentParser(description="Merge users, courses and enrollments into SmartClass")
    parser.add_argument("csv", type=Path, help="Columns: " + ",".join(CSV_HEADER))
    args = parser.parse_args()
    database.create_tables()
    try:
        print(f"Imported {import_csv(args.csv)} enrollments into {database.DB_PATH}")
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
