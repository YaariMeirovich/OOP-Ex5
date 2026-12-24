"""Where a student continues: opened slides, answers since the last visit, and a lecture that was missed."""
from datetime import timedelta

import pytest

from backend.classroom import example
from backend.core import models
from conftest import COURSE, STUDENT
from test_permissions import DECK


@pytest.fixture
def slides(lecturer, lecture):
    lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")})
    return lecture


def visit(client, lecture, *slides, **extra):
    return client.put(f"/api/sessions/{lecture}/visit", json={"slides": list(slides), **extra})


def resume(client):
    return [item for item in client.get(f"/api/courses/{COURSE}/my-steps").json()["resume"] if item["title"] not in example.TITLES]


def end(lecturer, lecture):
    assert lecturer.post(f"/api/sessions/{lecture}/close", json={"approve_mismatch": True}).status_code == 200


def test_a_student_continues_at_the_first_slide_that_was_not_opened(lecturer, student, slides):
    assert visit(student, slides, 1, 3).json()["opened"] == [1], "a slide the class has not reached is not counted"
    lecturer.post(f"/api/sessions/{slides}/slide", json={"slide": 3})
    assert visit(student, slides, 3).json()["opened"] == [1, 3]
    assert resume(student) == [], "during the lecture the page of the lecture says it"
    end(lecturer, slides)
    found, = resume(student)
    assert (found["opened"], found["slides"], found["next_slide"], found["started"]) == (2, 3, 2, True)
    visit(student, slides, 2)
    assert resume(student) == []


def test_a_missed_lecture_leads_to_slides_answers_and_practice(lecturer, student, student2, slides):
    post = student2.post(f"/api/sessions/{slides}/forum", json={"message": "What is a deque?"}).json()["id"]
    lecturer.post(f"/api/forum/{post}/replies", json={"message": "Two ends"})
    lecturer.post(f"/api/sessions/{slides}/polls", json={"question": "Q", "options": ["a", "b"], "is_concept": True, "correct_option": 0})
    poll = lecturer.get(f"/api/sessions/{slides}/polls").json()[0]["poll_id"]
    lecturer.post(f"/api/polls/{poll}/close")
    assert lecturer.patch(f"/api/polls/{poll}/practice", json={"in_practice": True}).status_code == 200
    end(lecturer, slides)
    found, = resume(student)
    assert found["absent"] and not found["started"] and found["next_slide"] == 1
    assert [item["post_id"] for item in found["answers"]] == [post] and found["practice_question"] == poll
    first = visit(student, slides, 1).json()
    assert first["answers_total"] == 1 and not first["returned"]
    assert visit(student, slides, finished=True).json()["finished"] and resume(student) == []


def test_only_answers_after_the_last_visit_are_new(lecturer, student, student2, slides, db):
    old = student2.post(f"/api/sessions/{slides}/forum", json={"message": "Old one"}).json()["id"]
    new = student2.post(f"/api/sessions/{slides}/forum", json={"message": "New one"}).json()["id"]
    lecturer.post(f"/api/forum/{old}/replies", json={"message": "yes"})
    lecturer.post(f"/api/sessions/{slides}/slide", json={"slide": 3})
    visit(student, slides, 1, 2, 3)
    end(lecturer, slides)
    hour = models.utcnow() - timedelta(hours=1)
    db.query(models.LectureVisit).update({"seen_at": hour})
    db.query(models.ForumReply).update({"created_at": hour - timedelta(minutes=5)})
    db.commit()
    assert resume(student) == []
    lecturer.post(f"/api/forum/{new}/replies", json={"message": "today"})
    found, = resume(student)
    assert [item["post_id"] for item in found["answers"]] == [new] and found["next_slide"] is None
    for _ in range(2):  # a reload keeps what was new in this visit
        assert [item["post_id"] for item in visit(student, slides).json()["answers"]] == [new]
    assert resume(student) == [], "seen once, so the course page is quiet again"


def test_the_opened_slides_are_private(lecturer, student, student2, slides, db):
    visit(student, slides, 1)
    assert visit(lecturer, slides, 1).status_code == 403
    assert visit(student2, slides).json()["opened"] == []
    assert visit(student, slides, 0).status_code == 422
    for path in (f"/api/sessions/{slides}/parts", f"/api/courses/{COURSE}/next-class", f"/api/sessions/{slides}/live"):
        assert "opened" not in lecturer.get(path).text
    assert db.query(models.LectureVisit).filter_by(session_id=slides, student_email=STUDENT).count() == 1
    end(lecturer, slides)
    lecturer.delete(f"/api/sessions/{slides}")
    db.expire_all()
    assert db.query(models.LectureVisit).filter_by(session_id=slides).count() == 0


def test_a_student_who_was_in_class_is_not_told_that_slides_were_missed(lecturer, student, slides, db):
    db.add(models.AttendanceRecord(session_id=slides, student_email=STUDENT, student_name="Noa"))
    db.commit()
    end(lecturer, slides)
    assert resume(student) == []


def test_the_summary_is_news_until_the_page_showed_it(lecturer, student, slides):
    end(lecturer, slides)
    visit(student, slides, 1, 2, 3)
    lecturer.post(f"/api/sessions/{slides}/summary", json={"text": "What we did"})
    assert visit(student, slides).json()["summary"], "the page was open before the summary came"
    assert resume(student)[0]["summary"]
    visit(student, slides, summary_shown=True)
    assert resume(student) == []


def test_slides_the_class_did_not_reach_are_not_missing(lecturer, student, slides):
    lecturer.post(f"/api/sessions/{slides}/slide", json={"slide": 2})
    visit(student, slides, 1, 2)
    end(lecturer, slides)
    assert resume(student) == []
