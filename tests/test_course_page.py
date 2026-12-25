"""The course page: from a syllabus, by Gemini or by rules, and only after the lecturer publishes it."""
import base64
import json

import pytest

from backend.core import models
from backend.courses import page
from backend.homework import uploads
from backend.services import ai
from conftest import COURSE

HERE = f"/api/courses/{COURSE}/page"
SYLLABUS = """Data structures
How data is kept in memory.

Weekly plan:
Week 1: Stacks
Week 2: Queues

Grade
- Assignments: 40%
- Exam: 60%
"""


def titles(answer):
    return [(section["title"], section["kind"]) for section in answer.json()["sections"]]


def test_rules_make_a_page_without_a_key(lecturer, student):
    draft = lecturer.post(f"{HERE}/syllabus", data={"text": SYLLABUS})
    assert titles(draft) == [("Data structures", "text"), ("Weekly plan", "schedule"), ("Grade", "grades")]
    assert draft.json()["sections"][1]["items"][0] == {"name": "Week 1", "detail": "Stacks"} and draft.json()["by_ai"] is False
    assert student.get(HERE).json()["sections"] == []  # not published yet
    body = {"sections": draft.json()["sections"], "published": True}
    assert lecturer.put(HERE, json=body).json()["published"] is True
    assert titles(student.get(HERE)) == titles(draft)
    assert any(item["kind"] == "course_page" for item in student.get("/api/notifications").json()["items"])


def test_hebrew_syllabus():
    text = "על הקורס:\nמבוא קצר למבני נתונים.\n\nתוכנית:\nשבוע 1: מחסנית\nשבוע 2: תור\n\nהרכב הציון:\nמטלות: 40%\nמבחן: 60%"
    under_a_name = "מבוא לתכנות\nעל הקורס\nלומדים לכתוב תוכניות.\n\nנושאים\nמשתנים\nלולאות"
    assert [(s["title"], len(s["items"])) for s in page.by_rules(under_a_name)] == [("על הקורס", 1), ("נושאים", 2)]
    assert page.by_rules("Topics\nStacks\nQueues")[0]["title"] == "Topics"
    assert [(s["title"], s["kind"]) for s in page.by_rules(text)] == [("על הקורס", "text"), ("תוכנית", "schedule"), ("הרכב הציון", "grades")]


def test_gemini_sorts_the_syllabus_and_a_failure_falls_back(lecturer, monkeypatch):
    monkeypatch.setattr(ai, "ready", lambda: True)
    reply = {"sections": [{"title": "Plan", "items": [{"name": "Week 1", "detail": "Stacks"}, {"name": "Week 2", "detail": "Queues"}, {}]},
                          {"title": "Empty", "items": []}]}
    monkeypatch.setattr(ai, "generate", lambda *_, **__: json.dumps(reply))
    made = lecturer.post(f"{HERE}/syllabus", data={"text": SYLLABUS})
    assert made.json()["by_ai"] is True and titles(made) == [("Plan", "schedule")]
    monkeypatch.setattr(ai, "generate", lambda *_, **__: "no")
    assert lecturer.post(f"{HERE}/syllabus", data={"text": SYLLABUS}).json()["by_ai"] is False


def test_gemini_reads_the_pdf_itself(lecturer, monkeypatch):
    """A scan has no text, so the file goes along. Nothing is invented when Gemini does not answer."""
    sent = []

    def generate(parts, **_):
        sent.append(parts)
        return json.dumps({"sections": [{"title": "Plan", "items": [{"name": "Week 1", "detail": "Stacks"}]}]})
    monkeypatch.setattr(uploads, "extract_text", lambda path: ("", "No text"))
    scan = {"file": ("scan.pdf", b"%PDF-1.4 scan", "application/pdf")}
    without_key = lecturer.post(f"{HERE}/syllabus", files=scan)
    assert without_key.status_code == 422 and not sent and lecturer.get(HERE).json()["can_ask_ai"] is False
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", generate)
    assert lecturer.post(f"{HERE}/syllabus", files=scan).json()["by_ai"] is True
    prompt, attached = sent[0]
    assert base64.b64decode(attached["inline_data"]["data"]) == scan["file"][1] and "Never add anything" in prompt["text"]
    assert lecturer.get(HERE).json()["can_ask_ai"] is True

    def busy(*_, **__):
        raise ai.GeminiError("busy", 503)
    monkeypatch.setattr(ai, "generate", busy)
    assert lecturer.post(f"{HERE}/syllabus", files=scan).status_code == 503
    assert titles(lecturer.get(HERE)) == [("Plan", "text")]  # the page that was there stays
    lecturer.delete(HERE)


def test_the_file_is_kept_replaced_and_deleted(lecturer, student, db):
    def stored():
        return list(uploads.ROOT.glob("syllabus-*"))
    for name in ("one.txt", "two.txt"):
        assert lecturer.post(f"{HERE}/syllabus", files={"file": (name, SYLLABUS.encode(), "text/plain")}).json()["file_name"] == name
        assert len(stored()) == 1
    assert student.get(f"{HERE}/syllabus").status_code == 404  # still a draft
    lecturer.put(HERE, json={"sections": lecturer.get(HERE).json()["sections"], "published": True})
    assert student.get(f"{HERE}/syllabus").content == SYLLABUS.encode()
    assert lecturer.post(f"{HERE}/syllabus", files={"file": ("a.exe", b"x", "text/plain")}).status_code == 415
    assert lecturer.post(f"{HERE}/syllabus", files={"file": ("a.txt", b" ", "text/plain")}).status_code == 422
    assert len(stored()) == 1 and student.get(HERE).json()["published"] is True  # a bad file changes nothing
    assert lecturer.delete(HERE).status_code == 200 and stored() == [] and db.query(models.CoursePage).count() == 0


def test_a_deleted_course_takes_its_syllabus_along(lecturer):
    course = lecturer.post("/api/courses", json={"title": "Short"}).json()["course_id"]
    lecturer.post(f"/api/courses/{course}/page/syllabus", files={"file": ("a.txt", SYLLABUS.encode(), "text/plain")})
    assert lecturer.delete(f"/api/courses/{course}").status_code == 200 and not list(uploads.ROOT.glob("syllabus-*"))


@pytest.mark.parametrize("sections", [[], [{"title": "", "items": [{"name": "x"}]}], [{"title": "x", "items": []}]])
def test_an_empty_page_is_refused(lecturer, sections):
    assert lecturer.put(HERE, json={"sections": sections, "published": True}).status_code == 422


def test_only_the_lecturer_changes_it(student, outsider, other_lecturer):
    for client in (student, outsider, other_lecturer):
        assert client.post(f"{HERE}/syllabus", data={"text": SYLLABUS}).status_code == 403
        assert client.put(HERE, json={"sections": [{"title": "x", "items": [{"name": "x"}]}], "published": True}).status_code == 403
        assert client.delete(HERE).status_code == 403
    assert outsider.get(HERE).status_code == 403
