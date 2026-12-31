"""The chat of the training zone: what Gemini receives, what is kept, who can read it, and what happens when it fails."""
import pytest

from backend.classroom import example
from backend.core import models
from backend.core.database import SessionLocal
from backend.learning import tutor
from backend.services import ai
from conftest import COURSE, STUDENT

HERE = f"/api/courses/{COURSE}/practice/chat"


@pytest.fixture
def ready(app):
    example.prepare(SessionLocal, COURSE)


@pytest.fixture
def gemini(monkeypatch):
    """gemini.sent holds (question, options) of every call. An exception in gemini.reply is raised."""
    class Fake:
        sent, reply = [], "A stack is like a pile of plates."
    fake = Fake()
    fake.sent = []

    def generate(parts, **options):
        fake.sent.append((parts[0]["text"], options))
        if isinstance(fake.reply, Exception):
            raise fake.reply
        return fake.reply
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", generate)
    return fake


def ask(client, text="What is a stack?"):
    return client.post(HERE, json={"text": text})


def test_a_question_an_answer_and_what_gemini_knows(ready, student, gemini):
    assert student.get(HERE).json() == {"messages": [], "can_ask": True}
    seen = ask(student, "  Noa Student asks: what is a stack? noa@example.com ").json()["messages"]
    assert [(row["by_ai"], row["text"]) for row in seen] == [
        (False, "Noa Student asks: what is a stack? noa@example.com"), (True, "A stack is like a pile of plates.")]
    question, options = gemini.sent[0]
    assert "Noa" not in question and "@" not in question
    assert options["history"] == [] and options["tries"] == 1 and options["quick"]  # the light model first, and its backup at once
    assert "What if the stack is empty?" in options["system"] and "never write their solution" in options["system"]
    ask(student, "And a queue?")
    history = gemini.sent[1][1]["history"]
    assert [row["role"] for row in history] == ["user", "model"] and "Noa" not in str(history)
    assert student.get(HERE).json()["messages"][2]["text"] == "And a queue?"


def test_the_chat_knows_the_homework_and_what_was_marked(ready, lecturer, student, gemini, db):
    lecturer.post(f"/api/courses/{COURSE}/assignments", data={"title": "Trees", "description": "Draw a tree", "due_date": "2030-01-01"})
    db.query(models.SlideFlag).delete()
    db.add(models.SlideFlag(session_id=1, student_email=STUDENT, slide=2, note="Why C first?"))
    db.commit()
    ask(student)
    system = gemini.sent[0][1]["system"]
    assert "Draw a tree" in system.split("GRADED ASSIGNMENTS:")[1].split("SLIDES THAT")[0]
    assert "Why C first?" in system.split("NOT UNDERSTOOD:")[1].split("NEWEST LECTURE")[0]


def test_slides_that_were_not_shown_stay_out(lecturer, student, lecture, gemini):
    lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", example.EN.slides.read_bytes(), "application/pdf")})
    ask(student)
    assert "What is a stack?" in gemini.sent[0][1]["system"] and "What if the stack is empty?" not in gemini.sent[0][1]["system"]


def test_a_course_without_slides_still_has_a_chat(student, gemini):
    assert ask(student).status_code == 200


def test_the_chat_is_private(ready, student, student2, lecturer, outsider, gemini):
    ask(student, "SECRET")
    assert student2.get(HERE).json()["messages"] == []
    assert [client.get(HERE).status_code for client in (lecturer, outsider)] == [403, 403]
    assert ask(lecturer).status_code == ask(outsider).status_code == lecturer.delete(HERE).status_code == 403
    student2.delete(HERE)
    assert len(student.get(HERE).json()["messages"]) == 2 and len(gemini.sent) == 1


def test_a_failure_saves_nothing(ready, student, gemini):
    gemini.reply = ai.GeminiError("busy", 503)
    assert ask(student).json()["detail"]["code"] == "AI_FAILED" and student.get(HERE).json()["messages"] == []


def test_a_failure_does_not_count_for_the_day(ready, student, gemini, monkeypatch):
    monkeypatch.setattr(tutor, "QUESTIONS_PER_DAY", 1)
    gemini.reply = ai.GeminiError("busy", 503)
    assert [ask(student).status_code for _ in range(2)] == [503, 503]
    gemini.reply = "An answer"
    assert [ask(student).status_code for _ in range(2)] == [200, 429]


def test_without_a_key_nothing_is_invented(ready, student):
    assert ask(student).json()["detail"]["code"] == "AI_NOT_CONFIGURED"
    assert student.get(HERE).json() == {"messages": [], "can_ask": False}


def test_limits(ready, student, gemini, monkeypatch):
    assert [ask(student, text).status_code for text in ("  ", "x" * 4001)] == [422, 422]
    monkeypatch.setattr(tutor, "MAX_KEPT", 4)
    monkeypatch.setattr(tutor, "REMEMBERED", 2)
    for number in range(3):
        last = ask(student, f"Question {number}").json()["messages"]
    assert [row["text"] for row in last if not row["by_ai"]] == ["Question 1", "Question 2"]
    assert len(gemini.sent[2][1]["history"]) == 2
    monkeypatch.setattr(tutor, "QUESTIONS_PER_DAY", 3)
    assert ask(student).status_code == 429 and len(gemini.sent) == 3


def test_a_new_chat_and_a_deleted_course(ready, student, lecturer, gemini, db):
    ask(student)
    assert student.delete(HERE).json() == {"messages": [], "can_ask": True}
    ask(student)
    assert lecturer.delete(f"/api/courses/{COURSE}").status_code == 200
    assert db.query(models.TutorMessage).count() == 0
