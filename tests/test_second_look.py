"""Faults that a second look at the whole server found (1 January 2027). Each test failed before its fix."""
import json
from contextlib import ExitStack

import httpx
import pytest

from backend.accounts import roster
from backend.classroom import media
from backend.core import models
from backend.core.config import EXAMPLES
from backend.core.database import SessionLocal
from backend.homework import review
from backend.learning import practice_ai
from backend.services import ai, mail
import test_deadlines as homework
from admin_tools import enter, institution, person
from conftest import COURSE, STUDENT
from test_assignments import REVIEW, create, gemini, grade, listing, submitted  # noqa: F401  (gemini is a fixture)
from test_hosting import ask, brevo, resend, site  # noqa: F401  (fixtures)


def test_a_slow_gemini_never_takes_every_thread(student, lecturer, lecture, monkeypatch):
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", lambda *args, **more: "An answer")
    chat = f"/api/courses/{COURSE}/practice/chat"
    with ExitStack() as waiting:
        while ai.SEATS._value:
            waiting.enter_context(ai.seat())
        refused = student.post(chat, json={"text": "Why?"})
        assert refused.status_code == 503 and refused.json()["detail"]["code"] == "AI_FAILED"
        with pytest.raises(Exception, match="AI_FAILED"):
            practice_ai.call(lambda: "never asked")
    assert ai.SEATS._value == 20
    assert student.post(chat, json={"text": "Why?"}).status_code == 200


def test_a_seat_is_free_again_after_a_failure():
    with pytest.raises(ValueError), ai.seat():
        raise ValueError
    assert ai.SEATS._value == 20


@pytest.mark.parametrize("error, left", [(httpx.ConnectError("down"), 0), (httpx.ReadTimeout("who knows"), 1)])
def test_a_mail_service_that_is_down_does_not_use_up_the_day(site, brevo, monkeypatch, db, error, left):  # noqa: F811
    def fail(*args):
        raise error
    monkeypatch.setattr(mail, "send", fail)
    assert ask(site(), STUDENT).status_code == 200
    assert db.query(models.LoginChallenge).count() == 0
    assert db.query(models.MailCount).one().sent == left


def test_a_revision_without_a_date_is_never_late(lecturer, student):
    assignment = homework.create(lecturer, homework.at(days=1))
    homework.submit(student, assignment)
    with SessionLocal.begin() as db:
        db.query(models.Assignment).update({"due_date": homework.at(minutes=-1)})
    row = listing(lecturer, assignment)[0]
    grade(lecturer, row["id"], 70, revision={"items": ["Add tests"], "due_date": None})
    homework.submit(student, assignment, b"v2")
    assert listing(lecturer, assignment)[0]["due_date"] is None
    assert student.get(f"/api/assignments/{assignment}/my-submission").json()["due_date"] is None
    assert lecturer.get(f"/api/assignments/{assignment}/grades-report").status_code == 200


def test_a_removed_student_does_not_come_back_with_an_old_invitation(app, admin, lecturer):
    students, new = f"/api/courses/{COURSE}/students", "new@uni.example.org"
    assert lecturer.post(students, json={"emails": [new]}).json()["waiting"] == [new]
    person(admin, institution(admin), new)
    assert lecturer.post(students, json={"emails": [new]}).json()["added"] == [new]
    assert [row["waiting"] for row in lecturer.get(students).json() if row["email"] == new] == [False]
    assert lecturer.delete(f"{students}/{new}").status_code == 200
    assert new not in [row["email"] for row in lecturer.get(students).json()]
    assert enter(app, new)[1].get("/api/courses").json() == []


def test_a_grade_typed_between_two_tries_of_the_ai_stays(lecturer, student, gemini, monkeypatch):  # noqa: F811
    assignment = create(lecturer).json()["assignment_id"]
    gemini.reply = ai.GeminiError("busy", 503)
    submission = submitted(student, assignment)
    run, delays = gemini.jobs.pop(0)

    def sleep(seconds):
        if seconds == 20:
            assert grade(lecturer, submission, 55, approved=False).status_code == 200
            gemini.reply = json.dumps(REVIEW)
    monkeypatch.setattr(review.time, "sleep", sleep)
    run(*delays)
    row = listing(lecturer, assignment)[0]
    assert row["llm_grade"] == "55" and row["ai_status"] == "reviewed"


def test_slides_of_a_course_deleted_meanwhile_leave_no_files(lecturer, monkeypatch):
    course = lecturer.post("/api/courses", json={"title": "Short"}).json()["course_id"]
    draft = lecturer.post(f"/api/courses/{course}/drafts", json={"title": "First"}).json()["id"]
    save = media.save_deck

    def slowly(*args):
        assert lecturer.delete(f"/api/courses/{course}").status_code == 200
        return save(*args)
    monkeypatch.setattr(media, "save_deck", slowly)
    deck = next(EXAMPLES.rglob("*.pdf")).read_bytes()
    assert lecturer.post(f"/api/drafts/{draft}/slides", files={"file": ("a.pdf", deck)}).status_code == 404
    assert not (media.DATA_DIR / "media" / f"draft-{draft}").exists()


def test_a_roster_file_cannot_open_a_trial_course(lecturer, student, tmp_path):
    course = lecturer.post("/api/courses", json={"title": "Trial", "trial": True}).json()["course_id"]
    file = tmp_path / "roster.csv"
    file.write_text(f"email,name,course_id,course_title,role\n{STUDENT},Dana,{course},Trial,student\n", encoding="utf-8")
    with pytest.raises(ValueError, match="trial course"):
        roster.import_csv(file)
    assert course not in [row["course_id"] for row in student.get("/api/courses").json()]


def test_an_unreadable_file_is_named_also_without_ai(lecturer, student):
    assignment = create(lecturer).json()["assignment_id"]
    answer = student.post(f"/api/assignments/{assignment}/submissions", files={"files": ("work.docx", b"PK not a document")})
    assert answer.status_code != 200 or answer.json()["ai_status"] == "pending_content"
