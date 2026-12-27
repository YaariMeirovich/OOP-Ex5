"""The roster CSV: people, courses and enrollments in one file. The membership files are in members.py."""
import argparse
import csv
import re
from pathlib import Path

from backend.core import access, invites, models
from backend.core.common import valid_email
from backend.core.database import SessionLocal

CSV_HEADER = ["email", "name", "course_id", "course_title", "role"]


def import_csv(path) -> int:
    """Merge a UTF-8 roster of users and courses. Any bad row cancels the whole import."""
    rows, people, titles, lecturers, seen = [], {}, {}, {}, set()
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != CSV_HEADER:
            raise ValueError("Expected header " + ",".join(CSV_HEADER))
        for raw in reader:
            where = f"row {reader.line_num}"
            if None in raw or None in raw.values():
                raise ValueError(f"Wrong number of columns at {where}")
            email, name, course, title, role = (raw[column].strip() for column in CSV_HEADER)
            email = email.lower()
            if not valid_email(email) or invites.is_test(email) or not 1 <= len(name) <= 100 or role not in ("student", "lecturer"):
                raise ValueError(f"Invalid email, name or role at {where}")
            if access.is_super_admin(email):
                raise ValueError(f"The address at {where} is reserved for the administrator")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", course) or not 1 <= len(title) <= 100:
                raise ValueError(f"Invalid course at {where}")
            if people.setdefault(email, (name, role)) != (name, role):
                raise ValueError(f"Conflicting name or role for the same email at {where}")
            if titles.setdefault(course, title) != title or (email, course) in seen:
                raise ValueError(f"Conflicting title or duplicate enrollment at {where}")
            if role == "lecturer" and lecturers.setdefault(course, email) != email:
                raise ValueError(f"A course has one lecturer; second lecturer at {where}")
            seen.add((email, course))
            rows.append((email, course, role))
    with SessionLocal.begin() as db:
        for email, (name, role) in people.items():
            user = db.query(models.User).filter_by(email=email).first()
            if user and user.role != role:
                raise ValueError(f"{email} is already registered as {user.role}")
            if user:
                if not access.managed(db, email):  # the admin portal decides about the names of its people
                    user.name = name
            else:
                db.add(models.User(email=email, name=name, role=role))
        for course_id, title in titles.items():
            course = db.query(models.Course).filter_by(course_id=course_id).first()
            owner = lecturers.get(course_id)
            if not course and not owner:
                raise ValueError(f"New course {course_id} needs a lecturer row")
            if course and invites.is_test(course.lecturer_email):
                raise ValueError(f"{course_id} belongs to the test accounts. Use another course ID")
            if course and owner and course.lecturer_email != owner:
                raise ValueError(f"{course_id} already belongs to another lecturer")
            if course:
                course.title = title
            else:
                db.add(models.Course(course_id=course_id, title=title, description="", lecturer_email=owner))
        db.flush()
        for email, course_id, role in rows:
            if role == "student" and not db.query(models.StudentCourse).filter_by(
                    student_email=email, course_id=course_id).first():
                if not access.may_join(db, db.query(models.Course).filter_by(course_id=course_id).one(), email):
                    raise ValueError(f"{email} and the lecturer of {course_id} belong to different institutions")
                db.add(models.StudentCourse(student_email=email, course_id=course_id))
    return len(rows)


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
