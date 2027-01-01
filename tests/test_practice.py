"""The training zone: questions from the material, four ways to answer, and what happens without a key."""
import io
import json
import re

import pytest
from PIL import Image

from backend.classroom import example
from backend.core import models
from backend.core.database import SessionLocal
from backend.learning import practice
from backend.services import ai
from conftest import COURSE, STUDENT, STUDENT2

HERE = f"/api/courses/{COURSE}/practice"


@pytest.fixture
def ready(app):
    example.prepare(SessionLocal, COURSE)


def by_kind(client):
    return {row["kind"]: row for row in client.get(HERE).json()["questions"]}


def new(kind="choice", **fields):
    return {"kind": kind, "question": f"A {kind} question", "solution": "Because", "lecture": 1, "slide": 2,
            **({"options": ["a", "b"], "correct_option": 1} if kind == "choice" else {}), **fields}


@pytest.fixture
def gemini(monkeypatch):
    """gemini.reply is the next answer; gemini.sent holds everything that was sent."""
    class Fake:
        sent, reply = [], None
    fake = Fake()
    fake.sent = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", lambda parts, **_: fake.sent.append(parts) or json.dumps(fake.reply))
    return fake


# ---- Answers without a key ----
def test_a_choice_is_checked_here(ready, student):
    question = by_kind(student)["choice"]
    assert question["solution"] is None and question["correct_option"] is None
    path = f"/api/practice/{question['id']}/answer"
    wrong = student.post(path, json={"option": 0}).json()
    assert wrong["answer"]["result"] == "wrong" and wrong["solution"] is None and wrong["correct_option"] is None
    right = student.post(path, json={"option": 1}).json()
    assert right["answer"]["result"] == "right" and right["correct_option"] == 1 and right["solution"]
    assert [student.post(path, json=body).status_code for body in ({"option": 9}, {"text": "x"}, {})] == [400, 400, 400]


@pytest.mark.parametrize("kind", ["code", "text"])
def test_an_open_answer_is_compared_with_the_solution(ready, student, kind):
    path = f"/api/practice/{by_kind(student)[kind]['id']}"
    assert student.post(f"{path}/self", json={"right": True}).status_code == 409  # nothing to compare yet
    assert student.post(f"{path}/answer", json={"text": "  "}).status_code == 400
    sent = student.post(f"{path}/answer", json={"text": "def f():\n    pass"}).json()
    assert sent["answer"] == {"option": None, "text": "def f():\n    pass", "result": None, "feedback": ""} and sent["solution"]
    assert student.post(f"{path}/self", json={"right": True}).json()["answer"]["result"] == "right"


def test_answers_are_private(ready, student, student2, outsider):
    question = by_kind(student)["text"]
    student.post(f"/api/practice/{question['id']}/answer", json={"text": "SECRET"})
    assert "SECRET" not in student2.get(HERE).text and by_kind(student2)["text"]["solution"] is None
    assert outsider.get(HERE).status_code == 403


def test_the_training_zone_is_only_for_students(ready, student, lecturer, gemini):
    path = f"/api/practice/{by_kind(student)['text']['id']}"
    calls = [lecturer.get(HERE), lecturer.post(HERE, json={}), lecturer.post(f"{path}/answer", json={"text": "x"}), lecturer.delete(path)]
    assert [call.status_code for call in calls] == [403] * 4 and gemini.sent == []
    assert student.delete(path).status_code == 403  # the ready questions belong to the whole course


# ---- New questions ----
def test_a_student_makes_private_questions(ready, student, student2, gemini):
    gemini.reply = {"questions": [new(), new("code"), new("choice", options=["a"]), new("math", solution=""), new("song")]}
    made = student.post(HERE, json={"count": 5}).json()["questions"][:2]
    assert {row["kind"] for row in made} == {"choice", "code"} and all(row["mine"] and row["by_ai"] for row in made)
    assert all((row["session_id"], row["slide"]) == (1, 2) for row in made)
    material = gemini.sent[0][0]["text"]
    assert "What if the stack is empty?" in material and "@" not in material
    assert len(student2.get(HERE).json()["questions"]) == 4
    path = f"/api/practice/{made[0]['id']}"
    assert student2.post(f"{path}/answer", json={"option": 1}).status_code == student2.delete(path).status_code == 404
    assert student.delete(path).status_code == 200


def test_a_place_that_does_not_exist_is_dropped(ready, student, gemini):
    gemini.reply = {"questions": [new(lecture=99, slide=1)]}
    seen = student.post(HERE, json={"source": "lecture", "source_id": 1, "count": 1}).json()["questions"][0]
    assert (seen["mine"], seen["source"], seen["session_id"]) == (True, "Stacks", None)


def test_only_the_wanted_kind_and_source(ready, lecturer, student, gemini):
    lecturer.post(f"/api/courses/{COURSE}/assignments", data={"title": "Trees", "description": "Draw a tree", "due_date": "2030-01-01"})
    gemini.reply = {"questions": [new(), new("math")]}
    body = {"source": "assignment", "source_id": 1, "kind": "math", "count": 2}
    assert student.post(HERE, json=body).json()["questions"][0]["source"] == "Trees"
    assert "Draw a tree" in gemini.sent[0][0]["text"] and "stack" not in gemini.sent[0][0]["text"].split("MATERIAL:")[1]
    assert student.post(HERE, json={**body, "source_id": 77}).status_code == 409


def test_questions_on_one_lecture_use_only_its_slides(ready, student, gemini, db):
    first, second = (row.id for row in db.query(models.Session).filter_by(course_id=COURSE).order_by(models.Session.id))
    gemini.reply = {"questions": [new(lecture=second)]}
    asked = student.post(HERE, json={"source": "lecture", "source_id": second})
    assert asked.status_code == 200, asked.text
    material = gemini.sent[0][0]["text"].split("MATERIAL:")[1]
    assert re.findall(r'"lecture": (\d+)', material) == [str(second)]


def test_slides_that_were_not_shown_stay_out(lecturer, student, lecture, gemini):
    deck = example.EN.slides.read_bytes()
    lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", deck, "application/pdf")})
    gemini.reply = {"questions": [new(lecture=lecture, slide=1)]}
    assert student.post(HERE, json={}).status_code == 200
    assert "What is a stack?" in gemini.sent[0][0]["text"] and "What if the stack is empty?" not in gemini.sent[0][0]["text"]


def test_one_odd_question_does_not_lose_the_others(ready, student, gemini):
    gemini.reply = {"questions": [None, "text", new(kind=["choice"]), new(lecture=[1], slide={}), new(options=None)]}
    questions = student.post(HERE, json={"count": 3}).json()["questions"]
    assert [row["session_id"] for row in questions if row["mine"]] == [None]


def test_the_right_answer_is_one_of_the_options():
    """Otherwise every student who answers is told that the answer is wrong."""
    choice = models.ChoiceQuestion
    assert choice.extra_fields({"options": ["a", "b"], "correct_option": 1}) == {"options": ["a", "b"], "correct_option": 1}
    for correct in (2, -1, "1", None):
        with pytest.raises(ValueError):
            choice.extra_fields({"options": ["a", "b"], "correct_option": correct})


def test_no_answer_from_gemini_does_not_use_up_the_day(ready, student, monkeypatch, gemini):
    monkeypatch.setattr(practice, "ROUNDS_PER_DAY", 1)
    monkeypatch.setattr(practice, "HINTS_PER_DAY", 1)
    monkeypatch.setattr(practice, "CHECKS_PER_DAY", 1)
    path, works = f"/api/practice/{by_kind(student)['text']['id']}", ai.generate

    def busy(*args, **options):
        raise ai.GeminiError("busy", 503)
    calls = (HERE, {}), (f"{path}/hint", {}), (f"{path}/answer", {"text": "x"})
    monkeypatch.setattr(ai, "generate", busy)
    assert [student.post(url, json=body).status_code for url, body in calls * 2] == [503] * 6
    monkeypatch.setattr(ai, "generate", works)
    gemini.reply = {"questions": [new()], "result": "right", "feedback": "Good"}
    assert [student.post(url, json=body).status_code for url, body in calls * 2] == [200] * 3 + [429] * 3


def test_failures_and_limits(ready, student, monkeypatch, gemini):
    gemini.reply = {"questions": []}
    assert student.post(HERE, json={}).json()["detail"]["code"] == "AI_INVALID"
    monkeypatch.setattr(practice, "ROUNDS_PER_DAY", 1)
    assert student.post(HERE, json={}).status_code == 429
    monkeypatch.setattr(ai, "ready", lambda: False)
    assert student.post(HERE, json={}).json()["detail"]["code"] == "AI_NOT_CONFIGURED"
    assert student.get(HERE).json()["can_create"] is False


# ---- Answers that Gemini checks ----
def test_an_open_answer_is_checked(ready, student, gemini):
    path = f"/api/practice/{by_kind(student)['text']['id']}"
    gemini.reply = {"result": "partly", "feedback": "Add an example."}
    seen = student.post(f"{path}/answer", json={"text": "Noa Student: undo"}).json()
    assert seen["answer"]["result"] == "partly" and seen["answer"]["feedback"] == "Add an example." and seen["solution"] is None
    assert "Noa" not in gemini.sent[0][0]["text"]
    assert student.post(f"{path}/solution").json()["solution"]
    assert student.post(f"{path}/self", json={"right": True}).status_code == 409  # a checked result is not replaced
    gemini.reply = {"result": "great", "feedback": "x"}
    assert student.post(f"{path}/answer", json={"text": "x"}).json()["detail"]["code"] == "AI_INVALID"


def test_a_photo_of_the_notebook(ready, student, gemini, db):
    questions, file = by_kind(student), io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(file, "PNG")
    photo = {"file": ("page.png", file.getvalue(), "image/png")}
    gemini.reply = {"result": "right", "feedback": "Correct."}
    seen = student.post(f"/api/practice/{questions['math']['id']}/photo", files=photo)
    assert seen.json()["answer"]["result"] == "right" and seen.json()["solution"]
    assert gemini.sent[0][1]["inline_data"]["mime_type"] == "image/jpeg"
    assert [column.name for column in models.PracticeAnswer.__table__.columns if "photo" in column.name] == []  # it is not kept
    assert student.post(f"/api/practice/{questions['text']['id']}/photo", files=photo, data={"text": "See the drawing"}).json()["answer"]["text"] == "See the drawing"
    assert "See the drawing" in gemini.sent[1][0]["text"]
    assert student.post(f"/api/practice/{questions['code']['id']}/photo", files=photo).status_code == 400
    assert student.post(f"/api/practice/{questions['math']['id']}/photo", files={"file": ("a.png", b"x", "image/png")}).status_code == 422


# ---- The slides that the student marked ----
def mark(db, slide, email=STUDENT, session_id=1):
    db.add(models.SlideFlag(session_id=session_id, student_email=email, slide=slide))
    db.commit()


def test_practice_starts_from_what_the_student_marked(ready, student, student2, gemini, db):
    db.query(models.SlideFlag).delete()
    db.commit()
    assert student.get(HERE).json()["stuck"] == [] and student.post(HERE, json={"source": "stuck"}).status_code == 409
    mark(db, 2)
    mark(db, 3, STUDENT2)
    [place] = student.get(HERE).json()["stuck"]
    assert (place["session_id"], [row["slide"] for row in place["slides"]]) == (1, [2]) and place["slides"][0]["title"]
    gemini.reply = {"questions": [new(slide=2)]}
    made = student.post(HERE, json={"source": "stuck", "count": 1}).json()
    prompt = gemini.sent[0][0]["text"]
    texts = json.loads(prompt.split("MATERIAL:\n")[1])
    assert [slide["slide"] for item in texts for slide in item["slides"]] == [2] and "did not understand" in prompt
    question = made["questions"][0]
    assert made["stuck"] and question["source"] == place["title"]
    student.post(f"/api/practice/{question['id']}/answer", json={"option": 0})
    assert student.get(HERE).json()["stuck"]  # a wrong answer: the slide stays
    student.post(f"/api/practice/{question['id']}/answer", json={"option": 1})
    assert student.get(HERE).json()["stuck"] == [] and student2.get(HERE).json()["stuck"][0]["slides"][0]["slide"] == 3


# ---- One class for each kind ----
def test_a_question_is_read_as_the_class_of_its_kind(ready, db):
    kinds = {row.kind: type(row) for row in db.query(models.PracticeQuestion)}
    assert kinds == {"choice": models.ChoiceQuestion, "code": models.CodeQuestion, "text": models.TextQuestion, "math": models.MathQuestion}
    assert list(kinds) and models.PracticeQuestion.kinds() == ["choice", "code", "text", "math"]
    assert all(cls.prompt_hint for cls in kinds.values())


def test_an_unknown_kind_is_refused(ready, student, gemini):
    assert student.post(HERE, json={"kind": "song"}).status_code == 422 and gemini.sent == []


def topics(body):
    return [[slide["slide"] for lecture in body[name] for slide in lecture["slides"]] for name in ("stuck", "understood")]


def test_a_student_says_what_is_clear_by_now(ready, student, student2, lecturer, gemini, db):
    db.query(models.SlideFlag).delete()
    db.commit()
    for slide in (2, 3):
        mark(db, slide)
    mark(db, 2, STUDENT2)
    say = lambda client, slide, understood: client.put(f"{HERE}/topics", json={"session_id": 1, "slide": slide, "understood": understood})  # noqa: E731
    assert topics(say(student, 2, True).json()) == [[3], [2]] and topics(student2.get(HERE).json()) == [[2], []]
    assert topics(say(student, 2, False).json()) == [[2, 3], []]
    assert say(student, 1, True).status_code == say(student2, 3, True).status_code == 404 and say(lecturer, 2, True).status_code == 403
    before = lecturer.get("/api/sessions/1/unclear").json()["slides"]
    # Questions about one topic only. A right answer closes it, also after "not clear yet", and the student may open it again.
    gemini.reply = {"questions": [new(slide=2)]}
    made = student.post(HERE, json={"source": "stuck", "source_id": 1, "slide": 2, "count": 1})
    texts = json.loads(gemini.sent[0][0]["text"].split("MATERIAL:\n")[1])
    assert [slide["slide"] for item in texts for slide in item["slides"]] == [2]
    student.post(f"/api/practice/{made.json()['questions'][0]['id']}/answer", json={"option": 1})
    assert topics(student.get(HERE).json()) == [[3], [2]]
    assert topics(say(student, 2, False).json()) == [[2, 3], []]
    say(student, 2, True)
    assert student.post(HERE, json={"source": "stuck", "source_id": 1, "slide": 2, "count": 1}).status_code == 409
    assert lecturer.get("/api/sessions/1/unclear").json()["slides"] == before  # the numbers of the lecturer stay


def test_hints_go_step_by_step_without_the_solution(ready, student, student2, gemini):
    questions = by_kind(student)
    path = f"/api/practice/{questions['choice']['id']}/hint"
    assert questions["choice"]["hints"] == []
    for number in range(1, 4):
        gemini.reply = f"Hint {number}"
        seen = student.post(path, json={"text": "Noa Student: maybe the top?"}).json()
        assert len(seen["hints"]) == number and seen["solution"] is None and seen["correct_option"] is None
    assert student.post(path, json={}).status_code == 409 and len(gemini.sent) == 3
    first, last = (gemini.sent[index][0]["text"] for index in (0, 2))
    assert "Never write the answer" in first and "maybe the top?" in first and "Noa" not in first
    assert "Hint 1" in last and "Hint 2" in last and "Hint 1" not in first
    assert len(by_kind(student)["choice"]["hints"]) == 3 and by_kind(student2)["choice"]["hints"] == []


def test_a_hint_needs_the_ai(ready, student, outsider):
    path = f"/api/practice/{by_kind(student)['text']['id']}/hint"
    assert student.post(path, json={}).json()["detail"]["code"] == "AI_NOT_CONFIGURED" and outsider.post(path, json={}).status_code == 403
