"""Answers still coming: a promise stays open until everybody can read an answer."""
import pytest

from backend.core import models
from conftest import COURSE, STUDENT


@pytest.fixture
def question(student, lecture):
    return student.post(f"/api/sessions/{lecture}/forum", json={"message": "Why does it loop?"}).json()["id"]


def promise(lecturer, post, on=True):
    return lecturer.post(f"/api/forum/{post}/promise", json={"on": on})


def aloud(lecturer, text="Send the second proof"):
    return lecturer.post(f"/api/courses/{COURSE}/promises", json={"text": text})


def answer(lecturer, number, text="Because of the index", **extra):
    return lecturer.post(f"/api/promises/{number}/answer", json={"text": text, **extra})


def status(client, lecture):
    return client.get(f"/api/sessions/{lecture}/forum").json()[0]["status"]


def listed(student):
    return student.get(f"/api/courses/{COURSE}/my-steps").json()["promises"]


def test_a_promise_stays_open_when_a_classmate_replies(lecturer, student, student2, lecture, question):
    assert promise(lecturer, question).status_code == 200
    student2.post(f"/api/forum/{question}/replies", json={"message": "I think it is the index"})
    assert status(student, lecture) == "promised"
    heat = lecturer.get(f"/api/sessions/{lecture}/question-heatmap").json()
    assert heat["general"] == 1
    steps = student.get(f"/api/courses/{COURSE}/my-steps").json()["steps"]
    assert "confirm" not in [item["kind"] for item in steps]  # nothing to confirm before the answer came
    [item] = listed(student2)
    assert (item["text"], item["status"], item["post_id"]) == ("Why does it loop?", "open", question)
    assert "Noa" not in str(item) and STUDENT not in str(item) and item["waiting"] is None


def test_a_reply_of_the_lecturer_is_the_promised_answer(lecturer, student, lecture, question):
    promise(lecturer, question)
    lecturer.post(f"/api/forum/{question}/replies", json={"message": "The index starts at 0"})
    assert status(student, lecture) == "not_confirmed"
    [item] = listed(student)
    assert (item["status"], item["answer"]) == ("answered", "The index starts at 0")
    student.post(f"/api/forum/{question}/status", json={"status": "unclear"})  # so it still has to come
    assert listed(student)[0]["status"] == "open" and status(student, lecture) == "unclear"
    lecturer.post(f"/api/forum/{question}/replies", json={"message": "Look at line 3"})
    student.post(f"/api/forum/{question}/status", json={"status": "got_it"})
    assert status(student, lecture) == "got_it" and listed(student)[0]["answer"] == "Look at line 3"


def test_everybody_who_waits_hears_about_the_answer(lecturer, student, student2, sign_in, lecture, question):
    promise(lecturer, question)
    number = listed(student2)[0]["id"]
    student2.post(f"/api/promises/{number}/wait", json={"on": True})
    student2.post(f"/api/promises/{number}/wait", json={"on": True})  # a double tap counts once
    assert student.post(f"/api/promises/{number}/wait", json={"on": True}).status_code == 403  # the asker waits already
    assert listed(student)[0]["waiting"] is None  # two people are a small group
    sign_in("student3@example.com").post(f"/api/promises/{number}/wait", json={"on": True})
    assert listed(student)[0]["waiting"] == 3
    assert answer(lecturer, number).json() == {"status": "answered"}
    assert answer(lecturer, number).status_code == 409
    for person in (student, student2):
        titles = [n["title"] for n in person.get("/api/notifications").json()["items"]]
        assert titles.count("The answer you waited for") == 1
    replies = student.get(f"/api/sessions/{lecture}/forum").json()[0]["replies"]
    assert [reply["message"] for reply in replies] == ["Because of the index"]


def test_a_spoken_promise_waits_for_the_next_lecture(lecturer, student, lecture):
    number = aloud(lecturer).json()["id"]
    assert aloud(lecturer).json()["id"] == number  # a double click
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    following = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    [item] = lecturer.get(f"/api/sessions/{following}/plan").json()["promises"]
    assert (item["text"], item["session_id"]) == ("Send the second proof", lecture)
    assert answer(lecturer, number, "It is not in the material of this course", can_answer=False).json() == {"status": "cannot"}
    assert lecturer.get(f"/api/sessions/{following}/plan").json()["promises"] == []
    assert listed(student)[0]["answer"] == "It is not in the material of this course"


def test_a_mistake_can_be_taken_back_and_an_answer_cannot(lecturer, student, lecture, question):
    promise(lecturer, question)
    promise(lecturer, question, on=False)
    assert listed(student) == [] and status(student, lecture) == "unanswered"
    number = aloud(lecturer).json()["id"]
    assert lecturer.delete(f"/api/promises/{number}").status_code == 200
    number = aloud(lecturer).json()["id"]
    answer(lecturer, number)
    assert lecturer.delete(f"/api/promises/{number}").status_code == 409


def test_deleting_the_lecture_keeps_only_what_was_said_aloud(lecturer, student, lecture, question, db):
    promise(lecturer, question)
    aloud(lecturer)
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    assert [(row.text, row.session_id) for row in db.query(models.Promise)] == [("Send the second proof", None)]
    assert listed(student)[0]["lecture_title"] is None


def test_only_the_lecturer_promises_and_answers(student, lecturer, lecture, question):
    assert promise(student, question).status_code == 403
    assert aloud(student).status_code == 403
    number = aloud(lecturer).json()["id"]
    assert answer(student, number).status_code == 403 and student.delete(f"/api/promises/{number}").status_code == 403
