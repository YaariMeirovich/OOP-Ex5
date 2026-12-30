"""Rare moments that a review of the server found: each one lost something or said something wrong."""
import io
import sqlite3
from contextlib import closing

import openpyxl
import pytest

from conftest import COURSE, LECTURER, STUDENT
from backend.classroom import drafts, media
from backend.core import backup, models
from backend.core.common import shorten
from backend.core.database import SessionLocal
from backend.homework import deadlines
from backend.homework.comparison import overlaps
from test_deadlines import at, create, grade, mine, sent, submit, works  # noqa: F401  (sent is a fixture)


def due_passes(assignment):
    """The due date passes, and the server has not looked yet."""
    with SessionLocal.begin() as db:
        db.query(models.Assignment).filter_by(id=assignment).update({"due_date": at(minutes=-1)})


def save(lecturer, assignment, **body):
    row = works(lecturer, assignment)[STUDENT]
    return lecturer.post(f"/api/submissions/{row['id']}/grade", json={"grade": 70, "approved": True, "version": row["version"], **body})


# ---- Homework ----
def test_a_late_upload_keeps_the_grade_that_waited(lecturer, student):
    assignment = create(lecturer, at(days=1))
    submit(student, assignment)
    assert grade(lecturer, assignment, feedback="Good work")["held"]
    due_passes(assignment)
    submit(student, assignment, b"a late version")
    previous = mine(student, assignment)["previous"]
    assert previous["grade"] == "88" and previous["feedback"] == "Good work"


@pytest.mark.parametrize("assignment_due, revision_due", [(7, 2), (-7, -1)])
def test_a_revision_is_never_due_before_the_student_sees_it(lecturer, student, assignment_due, revision_due):
    assignment = create(lecturer, at(days=assignment_due))
    submit(student, assignment)
    asked = {"items": ["Add tests"], "due_date": at(days=revision_due)}
    assert save(lecturer, assignment, revision=asked).status_code == 400
    assert works(lecturer, assignment)[STUDENT]["final_grade_approved"] is False
    assert save(lecturer, assignment, revision=asked | {"due_date": at(days=9)}).status_code == 200


def test_the_reminder_of_a_revision_does_not_say_that_nothing_was_submitted(lecturer, student, sent):  # noqa: F811
    assignment = create(lecturer, at(days=-1))
    submit(student, assignment)
    grade(lecturer, assignment, revision={"items": ["Add tests"], "due_date": at(hours=20)})
    deadlines.look()
    texts = [text for to, _, text, *_ in sent if to == STUDENT]
    assert any("your revision" in text for text in texts)
    assert not any("not submitted" in text for text in texts)


def test_a_grade_that_was_withdrawn_and_approved_again_is_emailed(lecturer, student, sent):  # noqa: F811
    assignment = create(lecturer, at(days=-1))
    submit(student, assignment)
    grade(lecturer, assignment)
    save(lecturer, assignment, approved=False)
    deadlines.look()
    assert not sent
    grade(lecturer, assignment, value=95)
    deadlines.look()
    deadlines.look()
    assert len(sent) == 1


def test_a_student_who_left_is_not_counted_as_waiting(lecturer, student, student2):
    assignment = create(lecturer, at(days=1))
    submit(student, assignment)
    submit(student2, assignment)
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}")
    numbers = lecturer.get(f"/api/assignments/{assignment}/progress").json()
    assert (numbers["waiting"], numbers["submitted"]) == (1, 1)


def test_a_title_from_a_pdf_does_not_break_the_excel_file(lecturer):
    assignment = create(lecturer, "2020-01-01", title="Stack\uffff and\ufffe queue")
    file = lecturer.get(f"/api/assignments/{assignment}/grades-report")
    assert openpyxl.load_workbook(io.BytesIO(file.content))["Assignment"]["B2"].value == "Stack and queue"


def test_shared_words_are_counted_once():
    pairs = overlaps({"A": "push pop push stack", "B": "stack queue", "C": "", "D": "PUSH pop stack"})
    assert [(p["student_a"], p["student_b"], p["token_overlap_percent"]) for p in pairs] == [
        ("A", "D", 100.0), ("A", "B", 25.0), ("B", "D", 25.0)]


# ---- Lectures ----
def test_a_slide_marked_again_is_not_understood_again(lecturer, student, lecture):
    with SessionLocal.begin() as db:
        db.query(models.Session).filter_by(id=lecture).update({"slide_count": 3, "slide": 3, "max_slide": 3})

    def lost(yes):
        assert student.post(f"/api/sessions/{lecture}/lost", json={"lost": yes, "slide": 2}).status_code == 200
    lost(True)
    student.put(f"/api/courses/{COURSE}/practice/topics", json={"session_id": lecture, "slide": 2, "understood": True})
    assert not student.get(f"/api/courses/{COURSE}/practice").json()["stuck"]
    lost(False)
    lost(True)
    assert student.get(f"/api/courses/{COURSE}/practice").json()["stuck"]


def test_a_server_that_stops_while_a_lecture_starts_keeps_the_slides(lecturer, monkeypatch):
    draft = lecturer.post(f"/api/courses/{COURSE}/drafts", json={"title": "Stacks"}).json()["id"]
    prepared = media.folder(media.DraftSlides(draft))
    prepared.mkdir(parents=True)
    (prepared / "1.png").write_bytes(b"picture")
    with SessionLocal.begin() as db:
        db.query(models.LectureDraft).filter_by(id=draft).update({"slide_count": 1})
    real = media.copy_to_lecture

    def stop(*numbers):
        real(*numbers)
        raise SystemExit
    monkeypatch.setattr(media, "copy_to_lecture", stop)
    with SessionLocal() as db, pytest.raises(SystemExit):
        drafts.start(draft, db.query(models.User).filter_by(email=LECTURER).one(), db)
    monkeypatch.setattr(media, "copy_to_lecture", real)
    lecture = lecturer.post(f"/api/drafts/{draft}/start").json()["session_id"]
    assert (media.folder(lecture) / "1.png").read_bytes() == b"picture"
    assert not prepared.exists()


# ---- Texts ----
def test_a_syllabus_keeps_every_line(lecturer):
    text = "Books:\n: Knuth\n\nPlan:\n" + "\n".join(f"- topic {number}" for number in range(60))
    sections = lecturer.post(f"/api/courses/{COURSE}/page/syllabus", data={"text": text}).json()["sections"]
    assert sum(len(section["items"]) for section in sections) == 61
    body = {"published": True, "sections": [{"title": section["title"], "items": section["items"]} for section in sections]}
    assert lecturer.put(f"/api/courses/{COURSE}/page", json=body).status_code == 200


def test_long_news_is_cut_between_words():
    assert shorten("short") == "short"
    assert shorten("one two three", 9) == "one two…"
    assert shorten("a" * 20, 9) == "a" * 9 + "…"


def test_a_later_due_date_does_not_pass_a_revision_that_waits(lecturer, student):
    assignment = create(lecturer, at(days=1))
    submit(student, assignment)
    assert save(lecturer, assignment, revision={"items": ["Add tests"], "due_date": at(days=3)}).json()["held"]
    form = {"title": "Build a stack", "description": "Write it in Python"}
    assert lecturer.patch(f"/api/assignments/{assignment}", data={**form, "due_date": at(days=7)}, files={"x": b""}).status_code == 400
    assert lecturer.patch(f"/api/assignments/{assignment}", data={**form, "due_date": at(days=2)}, files={"x": b""}).status_code == 200


# ---- Copies of the database ----
def test_one_copy_a_day_for_the_last_week(lecturer, lecture, tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "FOLDER", tmp_path / "backups")
    (tmp_path / "backups").mkdir()
    for day in range(10, 20):
        (tmp_path / "backups" / f"smartclass-2026-01-{day}.db").touch()
    backup.copy_of_today()
    copies = sorted((tmp_path / "backups").iterdir())
    assert len(copies) == backup.KEEP and copies[0].name == "smartclass-2026-01-14.db"
    with closing(sqlite3.connect(copies[-1])) as copy:
        assert copy.execute("SELECT id FROM sessions WHERE id = ?", (lecture,)).fetchone() == (lecture,)
    before = copies[-1].stat().st_mtime_ns
    backup.copy_of_today()  # once a day is enough
    assert copies[-1].stat().st_mtime_ns == before
