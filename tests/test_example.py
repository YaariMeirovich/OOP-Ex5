"""The finished example of the demo and of the public test course."""
import pytest
from conftest import COURSE

from backend.classroom import example, media
from backend.core import models
from backend.core.database import SessionLocal

HERE = f"/api/courses/{COURSE}"


@pytest.fixture
def ready(lecturer):
    example.prepare(SessionLocal, COURSE)


def test_the_plan_shows_one_topic_from_start_to_end(lecturer, ready):
    plan = {item["label"]: item for item in lecturer.get(f"{HERE}/next-class").json()["plan"]}
    done, waiting = plan[example.HARD_TOPIC], plan[example.OPEN_QUESTION]
    assert done["done"] and done["evidence"]["peak"] == 3
    assert done["now"]["correct"] == 3 and done["now"]["both"] == {"voters": 3, "before": 1, "after": 3}
    assert not waiting["done"]
    assert all(media.folder(lecture["id"]).is_dir() for lecture in lecturer.get(f"{HERE}/sessions").json())


def test_it_is_added_once_and_a_deleted_topic_comes_back(lecturer, ready, db):
    item = db.query(models.PlanItem).filter_by(label=example.HARD_TOPIC).one()
    assert lecturer.delete(f"/api/plan/{item.id}").status_code == 200
    for _ in range(2):
        example.prepare(SessionLocal, COURSE)
    assert db.query(models.Session).count() == 2 and db.query(models.PlanItem).count() == 2
    assert db.query(models.PollVote).count() == 9


def test_the_choice_of_the_lecturer_stays(lecturer, ready, db):
    first = db.query(models.Session).order_by(models.Session.id).first().id
    assert lecturer.delete(f"/api/sessions/{first}").status_code == 200
    example.prepare(SessionLocal, COURSE)
    assert db.query(models.Session).count() == 1


def test_a_student_sees_that_a_shared_topic_came_back_and_nothing_else_of_the_plan(lecturer, student, outsider, ready, db):
    steps = student.get(f"{HERE}/my-steps").json()
    assert [(t["topic"], t["lecture_title"]) for t in steps["explained"]] == [(example.HARD_TOPIC, example.TITLES[1])]
    assert outsider.get(f"{HERE}/my-steps").status_code == 403
    # Covered, but never shared with students: it stays the lecturer's own note.
    private = lecturer.post(f"{HERE}/plan", json={"kind": "own", "label": "Private worry"}).json()["id"]
    lecturer.patch(f"/api/plan/{private}", json={"done": True})
    shared = db.query(models.PlanItem).filter_by(label=example.HARD_TOPIC).one().id
    lecturer.patch(f"/api/plan/{shared}", json={"done": False})
    assert student.get(f"{HERE}/my-steps").json()["explained"] == []
