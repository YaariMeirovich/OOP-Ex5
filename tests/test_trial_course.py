"""A trial course: real names and work, and nobody but the lecturer ever hears about it."""
# ruff: noqa: F811  (fixtures of the other files)
import pytest

from backend.core import models
from backend.homework import deadlines, email_updates, second_opinion
from backend.services import ai
from conftest import LECTURER, STUDENT
from test_deadlines import at, sent  # noqa: F401  (sent is a fixture)
from test_imports import excel, github, now, repository, rows, send, submissions  # noqa: F401

STRANGER, PARTNER = "noa.levi@school.ac.il", "dan.bar@school.ac.il"  # invented, and without an account


@pytest.fixture
def trial(lecturer):
    course = lecturer.post("/api/courses", json={"title": "Trial", "trial": True}).json()["course_id"]
    added = lecturer.post(f"/api/courses/{course}/students", json={
        "emails": [STRANGER, PARTNER, STUDENT], "names": {STRANGER: "Noa  Levi", PARTNER: "Dan Bar"}}).json()
    assert sorted(added["added"]) == sorted([STRANGER, PARTNER, STUDENT]) and not added["waiting"]
    return course


def homework(lecturer, course, due=None):
    answer = lecturer.post(f"/api/courses/{course}/assignments", data={"title": "Ex4", "description": "Write a stack", "due_date": due or at(hours=5)})
    assert answer.status_code == 200, answer.text
    return answer.json()["assignment_id"]


def test_nobody_is_told_anything(lecturer, trial, github, now, sent, db):
    """The whole way: students, assignment, import, grade, the reminder and the due date."""
    work = homework(lecturer, trial)
    send(lecturer, work, excel([["Noa Levi", "github.com/noa/stack"], ["Dan Bar", "github.com/omer/stack"], [STUDENT, "github.com/noa/stack"]]))
    assert [row["state"] for row in rows(lecturer, work)] == ["saved"] * 3
    assert {email: row["student_name"] for email, row in submissions(lecturer, work).items()} | {STUDENT: ""} == {
        STRANGER: "Noa Levi", PARTNER: "Dan Bar", STUDENT: ""}
    empty = homework(lecturer, trial)  # nobody handed in, so a real course would send reminders
    row = submissions(lecturer, work)[STRANGER]
    assert lecturer.post(f"/api/submissions/{row['id']}/grade", json={"grade": 90, "approved": True, "version": row["version"]}).status_code == 200
    deadlines.look()
    db.query(models.Assignment).filter_by(id=work).update({"due_date": "2026-01-01"})
    db.commit()
    deadlines.look()
    lecturer.patch(f"/api/courses/{trial}", json={"title": "Another name"})
    lecturer.delete(f"/api/assignments/{empty}")
    db.expire_all()
    assert not sent and db.query(models.EmailUpdate).count() == 0
    assert not [row for row in db.query(models.Notification).filter_by(course_id=trial) if row.recipient_email != LECTURER]
    assert db.query(models.CourseInvite).filter_by(course_id=trial).count() == db.query(models.StudentCourse).filter_by(course_id=trial).count() == 0


def test_an_update_that_is_already_waiting_is_not_sent(lecturer, trial, sent, db):
    work = homework(lecturer, trial)
    db.add(models.EmailUpdate(assignment_id=work, email=STRANGER, kind="new_assignment", about="", state="waiting"))
    db.commit()
    email_updates.send_waiting()
    assert not sent


def test_a_student_on_the_list_cannot_find_it(lecturer, student, trial, github, now):
    work = homework(lecturer, trial)
    send(lecturer, work, excel([[STUDENT, "github.com/noa/stack"]]))
    file = submissions(lecturer, work)[STUDENT]["id"]
    assert trial not in str(student.get("/api/courses").json()) and trial not in str(student.get("/api/assignments").json())
    for path in (f"courses/{trial}", f"courses/{trial}/assignments", f"assignments/{work}", f"assignments/{work}/my-submission", f"submissions/{file}/file"):
        assert student.get(f"/api/{path}").status_code == 403
    assert student.post("/api/courses/join", json={"course_id": trial}).status_code == 404
    assert lecturer.post(f"/api/courses/{trial}/link").status_code == 409


def test_it_opens_no_account(app, trial, db):
    app.post("/api/auth/request-otp", json={"email": STRANGER})
    assert db.query(models.LoginChallenge).filter_by(email=STRANGER).count() == 0


def test_names_stay_here(lecturer, trial, github, now, monkeypatch):
    """The work of two: both names are hidden from Gemini, and a name of one word hides nothing in the work of others."""
    read = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(second_opinion.Reviewer, "ask", lambda self, quick=False: read.append(self.work.answer) or {"score": 80, "review": "Good"})
    monkeypatch.setattr(second_opinion.solutions, "of", lambda *_: "")
    lecturer.post(f"/api/courses/{trial}/students", json={"emails": ["or@school.ac.il"], "names": {"or@school.ac.il": "Or"}})
    work = homework(lecturer, trial)
    github.sites["noa/stack"] = repository(**{"README.md": f"By Noa Levi and Dan Bar, {PARTNER}", "main.py": "x = a or b\n"})
    send(lecturer, work, excel([["Noa Levi", "github.com/noa/stack"]]))
    assert len(read) == 2 and submissions(lecturer, work)[STRANGER]["llm_grade"] == "80"
    assert "Noa" not in read[0] and "Dan" not in read[0] and "@" not in read[0] and "a or b" in read[0]


def test_the_list_can_be_corrected_and_everything_is_deleted(lecturer, trial, db):
    again = lecturer.post(f"/api/courses/{trial}/students", json={"emails": [STRANGER], "names": {STRANGER: "Noa Cohen"}}).json()
    assert again["already"] == [STRANGER]
    lecturer.post(f"/api/courses/{trial}/students", json={"emails": [STRANGER]})  # without a name, the old one stays
    people = {row["email"]: row["name"] for row in lecturer.get(f"/api/courses/{trial}/students").json()}
    assert people[STRANGER] == "Noa Cohen" and len(people) == 3
    assert lecturer.get(f"/api/courses/{trial}/overview").json()["students_count"] == 3
    assert lecturer.delete(f"/api/courses/{trial}/students/{PARTNER}").status_code == 200
    homework(lecturer, trial)
    assert lecturer.delete(f"/api/courses/{trial}").status_code == 200
    assert db.query(models.TrialStudent).count() == db.query(models.TrialCourse).count() == 0


def test_an_ordinary_course_is_as_before(lecturer, student, db):
    course = lecturer.post("/api/courses", json={"title": "Real"}).json()["course_id"]
    lecturer.post(f"/api/courses/{course}/students", json={"emails": [STUDENT, STRANGER], "names": {STRANGER: "Noa Levi"}})
    assert course in str(student.get("/api/courses").json())
    assert db.query(models.CourseInvite).filter_by(course_id=course).count() == 1 and db.query(models.TrialStudent).count() == 0
