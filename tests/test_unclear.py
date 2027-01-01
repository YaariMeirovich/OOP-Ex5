""""I'm lost" with a note, and what the lecturer sees after class."""
import json

import pytest
from backend.classroom import live, unclear
from backend.core import config, models
from backend.services import ai
from conftest import COURSE, STUDENT

DECK = config.EXAMPLES / "demo.pdf"


@pytest.fixture
def slides(lecturer, lecture):
    """The path of a live lecture with three slides."""
    path = f"/api/sessions/{lecture}"
    assert lecturer.post(f"{path}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")}).status_code == 200
    return path


def mark(client, path, **body):
    return client.post(f"{path}/lost", json={"lost": True, **body})


def test_a_mark_with_a_note_reaches_the_lecturer_without_a_name(slides, lecture, lecturer, student, student2):
    assert mark(student, slides, slide=1).json() == {"slide": 1, "lost": True, "note": ""}
    assert mark(student, slides, slide=1, note=" Why C? ").json()["note"] == "Why C?"
    assert mark(student, slides, slide=1).json()["note"] == "Why C?"  # pressing again keeps the note
    mark(student2, slides, slide=1)
    seen = live.snapshot(lecture)
    assert (seen["lecturer"]["lost_count"], seen["lecturer"]["lost_notes"]) == (2, ["Why C?"])
    assert "lost" not in json.dumps([seen["student"], seen["projector"]])
    picture = lecturer.get(f"{slides}/unclear")
    assert picture.json()["slides"] == [{"slide": 1, "title": "What is a stack?", "students": 2, "percent": 67, "notes": ["Why C?"], "questions": 0, "waiting": 0}]
    assert "@" not in picture.text and "Noa" not in picture.text
    assert student.get(f"{slides}/unclear").json() == {"mine": [{"slide": 1, "title": "What is a stack?", "note": "Why C?"}], "can_practice": False}  # and nobody else's


def test_an_earlier_slide_can_be_marked_and_a_later_one_cannot(slides, lecture, lecturer, student):
    lecturer.post(f"{slides}/slide", json={"slide": 2})
    assert mark(student, slides, slide=1).status_code == 200
    assert live.snapshot(lecture)["lecturer"]["lost_count"] == 0  # the number beside slide 2 is about slide 2
    assert mark(student, slides, slide=3).json()["detail"]["code"] == "NOT_SHOWN"
    assert [mark(student, slides, slide=number).status_code for number in (0, 4, -1)] == [400, 400, 400]
    assert student.post(f"{slides}/lost", json={"lost": False, "slide": 1}).json()["lost"] is False
    assert student.get(f"{slides}/unclear").json() == {"mine": [], "can_practice": False}


def test_who_and_when(slides, lecturer, student, outsider):
    assert mark(lecturer, slides).status_code == mark(outsider, slides).status_code == 403
    assert mark(student, slides, note="x" * 301).status_code == 422
    lecturer.post(f"{slides}/close", json={"approve_mismatch": True})
    assert mark(student, slides).json()["detail"]["code"] == "ENDED"


def test_nothing_to_mark_without_slides(lecture, student):
    refused = mark(student, f"/api/sessions/{lecture}", note="Too fast")
    assert refused.status_code == 409 and live.snapshot(lecture)["lecturer"]["lost_notes"] == []


def test_percentages_of_the_class(slides, lecture, lecturer, student, student2, db):
    """Out of whoever checked in or marked a slide. When nobody checked in, out of the whole course."""
    enrolled = db.query(models.StudentCourse).filter_by(course_id=COURSE).count()
    assert live.snapshot(lecture)["lecturer"]["class_size"] == enrolled
    assert student2.post("/api/attendance/scan", json={"session_id": lecture, "qr_code": lecturer.get(f"{slides}/qr").json()["qr_code"]}).status_code == 200
    mark(student, slides, slide=1)
    seen = live.snapshot(lecture)["lecturer"]
    assert (seen["lost_count"], seen["class_size"], seen["lost_percent"]) == (1, 2, 50)
    picture = lecturer.get(f"{slides}/unclear").json()
    assert (picture["class_size"], picture["slides"][0]["percent"]) == (2, 50)


def test_a_student_without_a_phone_is_part_of_the_class(slides, lecture, lecturer, student):
    qr = lecturer.get(f"{slides}/qr").json()["qr_code"]
    assert student.post("/api/attendance/scan", json={"session_id": lecture, "qr_code": qr}).status_code == 200
    assert lecturer.post(f"{slides}/exceptions", json={"email": "student2@example.com", "kind": "no_phone"}).status_code == 200
    mark(student, slides, slide=1)
    seen = live.snapshot(lecture)["lecturer"]
    assert (seen["class_size"], seen["lost_percent"]) == (2, 50)


def test_a_removed_student_is_not_counted(slides, lecture, lecturer, student):
    mark(student, slides)
    assert lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}").status_code == 200
    assert live.snapshot(lecture)["lecturer"]["lost_count"] == 0


def test_the_hardest_slide_comes_first(slides, lecturer, student, student2):
    lecturer.post(f"{slides}/slide", json={"slide": 3})
    student.post(f"{slides}/forum", json={"message": "Why?", "slide": 2})
    lecturer.post(f"{slides}/forum", json={"message": "Read this", "slide": 1})  # an announcement is not a question
    for client in (student, student2):
        mark(client, slides, slide=3)
    rows = lecturer.get(f"{slides}/unclear").json()["slides"]
    assert [(row["slide"], row["students"], row["questions"], row["waiting"]) for row in rows] == [(3, 2, 0, 0), (2, 0, 1, 1)]


REPLY = {"overview": "The empty stack was hard.", "topics": [
    {"title": "Empty stack", "slides": [1, 9, "2"], "why": "What pop returns", "idea": "Show an error"}, {"title": " ", "slides": []}]}


@pytest.fixture
def gemini(monkeypatch):
    """What was sent, and the reply that comes back."""
    calls = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", lambda parts, **_: calls.append(parts[0]["text"]) or json.dumps(REPLY))
    monkeypatch.setattr(ai, "background", lambda function, *args: function(*args))
    return calls


def test_the_report_is_written_when_the_lecture_ends(slides, lecturer, student, gemini):
    mark(student, slides, note="Noa Student does not get pop, noa@example.com")
    lecturer.post(f"{slides}/close", json={"approve_mismatch": True})
    report = lecturer.get(f"{slides}/unclear").json()["report"]
    assert report["topics"] == [{"title": "Empty stack", "slides": [1], "why": "What pop returns", "idea": "Show an error",
                                 "students": 1, "percent": 33}]
    assert "Noa" not in gemini[0] and "noa@" not in gemini[0] and "does not get pop" in gemini[0]
    assert "What is a stack?" in gemini[0].split('"slide_text": "')[1]  # the words of the slide that was marked, and not of the next one
    assert student.get(f"{slides}/unclear").json().keys() == {"mine", "can_practice"}


def test_no_key_and_bad_answers_invent_nothing(slides, lecturer, student, monkeypatch, db):
    path = f"{slides}/unclear/report"
    mark(student, slides)
    monkeypatch.setattr(ai, "ready", lambda: False)
    assert lecturer.post(path).json()["detail"]["code"] == "AI_NOT_CONFIGURED"
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", lambda *_, **__: '{"overview": "", "topics": []}')
    assert lecturer.post(path).json()["detail"]["code"] == "AI_INVALID"

    def busy(*_, **__):
        raise ai.GeminiError("busy", 503)
    monkeypatch.setattr(ai, "generate", busy)
    assert lecturer.post(path).json()["detail"]["code"] == "AI_FAILED"
    assert student.post(path).status_code == 403 and db.query(models.UnclearReport).count() == 0


def test_nothing_is_sent_when_nothing_was_marked(slides, lecturer, gemini):
    assert lecturer.post(f"{slides}/unclear/report").status_code == 409
    lecturer.post(f"{slides}/close", json={"approve_mismatch": True})
    assert gemini == []


def test_the_report_is_asked_for_by_hand(slides, lecturer, student, gemini, db):
    mark(student, slides)
    for _ in range(2):
        assert lecturer.post(f"{slides}/unclear/report").json()["report"]["overview"] == REPLY["overview"]
    assert db.query(models.UnclearReport).count() == 1 and unclear.MAX_TOPICS == 6
