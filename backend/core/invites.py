"""Fictional test accounts for a public test site. They live in a sandbox and never meet a real account.

INSTRUCTOR_INVITE_CODE opens one test lecturer, LEARNER_INVITE_CODE opens five test students.
PUBLIC_TEST_LEARNERS=1 opens all of them to every visitor without a code, and sandbox.py limits what a visitor can do.
PUBLIC_TEST_INSTRUCTOR=0 keeps the lecturer closed, and PUBLIC_TEST_INSTRUCTOR=1 opens only the lecturer. Without the variables this sign-in does not exist. Changing or removing a setting also ends the sign-ins that were made with it.
"""
import hmac
import os

from backend.core import config, models

DOMAIN = "@test.smartclass.example"  # .example can never be a real address, so no email is ever sent there
INSTRUCTOR = "instructor" + DOMAIN
LEARNERS = [f"learner{number}{DOMAIN}" for number in range(1, 6)]
COURSE = "TEST-101"
COURSE_NAME, INSTRUCTOR_NAME, LEARNER_NAME = "מבני נתונים (קורס לדוגמה)", "מרצה לדוגמה", "חשבון סטודנט {}"
OLDER_NAMES = ("Test course", "Test Instructor", "Test Learner {}")  # in the databases of earlier versions
MIN_LENGTH = 20
VARIABLES = {"lecturer": "INSTRUCTOR_INVITE_CODE", "student": "LEARNER_INVITE_CODE"}


def is_test(email: str) -> bool:
    return email.endswith(DOMAIN)


def is_open(email: str) -> bool:
    """A test account that every visitor can open."""
    if config.demo() or email not in (INSTRUCTOR, *LEARNERS):
        return False
    learners = os.getenv("PUBLIC_TEST_LEARNERS", "").strip()
    # A visitor needs both roles to see a lecture, so the lecturer follows the students unless it is set.
    return (os.getenv("PUBLIC_TEST_INSTRUCTOR", "").strip() or learners if email == INSTRUCTOR else learners) == "1"


def code_for(email: str) -> str:
    """The configured code of a test account, or an empty text. A demo has its own accounts."""
    if config.demo():
        return ""
    if email == INSTRUCTOR:
        return os.getenv(VARIABLES["lecturer"], "").strip()
    return os.getenv(VARIABLES["student"], "").strip() if email in LEARNERS else ""


def accounts() -> list[str]:
    return [email for email in [INSTRUCTOR, *LEARNERS] if is_open(email) or code_for(email)]


def check():
    """A short code could be guessed on a public site. The message never repeats the code."""
    codes = {name: value for name in VARIABLES.values() if (value := os.getenv(name, "").strip())}
    for name, value in codes.items():
        if len(value) < MIN_LENGTH:
            raise RuntimeError(f"{name} needs at least {MIN_LENGTH} random characters")
    if len(codes) == 2 and len(set(codes.values())) == 1:
        raise RuntimeError("INSTRUCTOR_INVITE_CODE and LEARNER_INVITE_CODE must be different")


def matches(email: str, code: str) -> bool:
    expected = code_for(email)
    return bool(expected) and hmac.compare_digest(expected.encode(), code.strip().encode())


def seed(db):
    """The test course is created once, together with the test lecturer. Later changes to it stay."""
    if not accounts():
        return
    rename_older(db)
    known = {email for email, in db.query(models.User.email)}
    first = INSTRUCTOR not in known
    if first:
        db.add(models.User(email=INSTRUCTOR, name=INSTRUCTOR_NAME, role="lecturer"))
    for number, email in enumerate(LEARNERS, 1):
        if email not in known:
            db.add(models.User(email=email, name=LEARNER_NAME.format(number), role="student"))
    db.flush()
    if first and not db.query(models.Course).filter_by(course_id=COURSE).first():
        db.add(models.Course(course_id=COURSE, title=COURSE_NAME, description="", lecturer_email=INSTRUCTOR))
        db.flush()
        db.add_all(models.StudentCourse(student_email=email, course_id=COURSE) for email in LEARNERS)


def rename_older(db):
    """The names of an earlier version were in English. Only those exact names change."""
    course, instructor, learner = OLDER_NAMES
    db.query(models.Course).filter_by(course_id=COURSE, title=course).update({"title": COURSE_NAME})
    db.query(models.User).filter_by(email=INSTRUCTOR, name=instructor).update({"name": INSTRUCTOR_NAME})
    for number, email in enumerate(LEARNERS, 1):
        db.query(models.User).filter_by(email=email, name=learner.format(number)).update({"name": LEARNER_NAME.format(number)})
