"""The finished example of the demo and of the public test course."""
import pytest
from conftest import COURSE

from backend.classroom import example, media
from backend.core import models
from backend.core.database import SessionLocal
from backend.core.example_texts import EN, HE

HERE = f"/api/courses/{COURSE}"


@pytest.fixture
def ready(lecturer):
    example.prepare(SessionLocal, COURSE)


def test_it_shows_every_part_of_a_course(lecturer, student, ready):
    second, first = lecturer.get(f"{HERE}/sessions").json()
    hard = lecturer.get(f"/api/sessions/{first['id']}/unclear").json()
    assert (hard["slides"][0]["title"], hard["slides"][0]["students"], hard["students"]) == ("What if the stack is empty?", 3, 3)
    assert hard["slides"][0]["notes"] == list(EN.hard_notes) and hard["report"] is None  # no invented AI text
    assert student.get(f"/api/sessions/{first['id']}/summary").json()["summary"] == EN.summary
    assert [q["kind"] for q in student.get(f"{HERE}/practice").json()["questions"]] == ["choice", "code", "text", "math"]
    page = student.get(f"{HERE}/page").json()
    assert [section["kind"] for section in page["sections"]] == ["text", "schedule", "grades", "list"] and not page["by_ai"]
    assert all(media.folder(lecture["id"]).is_dir() for lecture in (first, second))


def test_it_is_added_once_and_the_choice_of_the_lecturer_stays(lecturer, ready, db):
    for _ in range(2):
        example.prepare(SessionLocal, COURSE)
    assert (db.query(models.Session).count(), db.query(models.PracticeQuestion).count(), db.query(models.PollVote).count()) == (2, 4, 9)
    first = db.query(models.Session).order_by(models.Session.id).first().id
    assert lecturer.delete(f"/api/sessions/{first}").status_code == 200
    example.prepare(SessionLocal, COURSE)
    assert db.query(models.Session).count() == 1


def test_the_older_example_in_english_is_replaced(lecturer, ready, db):
    mine = models.Session(course_id=COURSE, title="My own lecture", is_active=False)
    db.add(mine)
    db.commit()
    example.replace_older(SessionLocal, COURSE)
    example.prepare(SessionLocal, COURSE, HE)
    assert {row["title"] for row in lecturer.get(f"{HERE}/sessions").json()} == {"My own lecture", *HE.titles}
