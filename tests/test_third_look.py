"""Faults that a third look at the server found (2 January 2027). Each test failed before its fix."""
import json
from datetime import datetime

import pytest

from backend.core import models
from backend.core.database import SessionLocal
from backend.courses import page as course_page
from backend.homework import imports, review
from backend.learning import practice_ai
from backend.services import ai
from backend.services.github import Repository
from test_admin_import import FILE, place, results, send as send_people  # noqa: F401  (a fixture)
from test_assignments import create, gemini, submitted  # noqa: F401  (a fixture)
from test_course_page import HERE, SYLLABUS
from test_imports import NOA, OMER, excel, github, homework, now, repository, rows, send, submissions  # noqa: F401  (fixtures)

STACK = "https://github.com/noa/stack"


# ---- The table of the submissions ----
def test_a_partner_who_is_written_by_name_gets_the_work_too(lecturer, homework, github, now, db):  # noqa: F811
    db.query(models.User).filter_by(email=OMER).update({"name": "Omer Levi"})
    db.commit()
    send(lecturer, homework, excel([[NOA, "\u200fOmer  Levi\u200e", STACK]]))
    assert set(submissions(lecturer, homework)) == {NOA, OMER}


def planned(lines, members):
    """What each line will do: the students who get the work, and what the lecturer is told."""
    job = imports.ImportJob.plan(1, list(enumerate([[*cells, STACK] for cells in lines], 2)), members)
    return [(row.emails, row.state, row.note) for row in job.rows]


def test_a_name_beside_an_email_never_takes_the_work_of_somebody_else():
    members = {NOA: "Noa", OMER: "Noa Levi"}
    assert planned([["Noa", "Levi", OMER], ["Noa", "Cohen", NOA]], members) == [([OMER], "waiting", ""), ([NOA], "waiting", "")]
    members = {NOA: "", OMER: "Dana Levi"}  # two people with one name, and one of them has no name here yet
    assert planned([["Dana Levi", NOA], ["Dana Levi", OMER]], members) == [([NOA], "waiting", ""), ([OMER], "waiting", "")]
    [(emails, _, note)] = planned([["Dana Levi", NOA]], members)
    assert emails == [NOA] and note.startswith("Dana Levi is written without an email")
    members = {NOA: "Noa Cohen", OMER: "Omer Levi"}  # each partner sent a line, and names the other
    assert planned([[NOA, "Omer Levi"], [OMER, "Noa Cohen"]], members) == [([NOA], "waiting", ""), ([OMER], "waiting", "")]
    assert planned([["Noa", "Levi"]], {NOA: "Noa", OMER: "Noa Levi"}) == [([OMER], "waiting", "")]


def test_an_address_with_a_mistake_is_said_and_a_private_one_is_not(lecturer, homework, github, now):  # noqa: F811
    send(lecturer, homework, excel([[NOA, "omerr@" + NOA.split("@")[1], STACK]]))
    line = rows(lecturer, homework)[0]
    assert line["state"] == "saved" and line["message"].endswith("has the address omerr@" + NOA.split("@")[1])
    send(lecturer, homework, excel([["noa.private@gmail.test", NOA, STACK]]))
    assert rows(lecturer, homework)[0]["message"] == ""


def test_a_branch_with_a_hebrew_name(lecturer, homework, github, now, db):  # noqa: F811
    github.sites["noa/stack@refs/heads/הגשה"] = repository(**{"final.py": "branch = 1"})
    send(lecturer, homework, excel([[NOA, STACK + "/tree/%D7%94%D7%92%D7%A9%D7%94"]]))
    assert "branch = 1" in db.query(models.Submission).one().extracted_text
    assert Repository.in_cells([STACK + "/tree/a/%2e%2e/x"]) is None


# ---- The AI ----
def test_a_mistake_of_ours_does_not_promise_another_try(lecturer, student, gemini):  # noqa: F811
    submission = submitted(student, create(lecturer).json()["assignment_id"])
    with SessionLocal.begin() as db:
        row = db.get(models.Submission, submission)
        row.ai_status, row.ai_error = "review_failed", "Gemini is busy" + review.RETRYING
        version = row.stored_path
    review.Review(submission, version).give_up()
    with SessionLocal() as db:
        assert db.get(models.Submission, submission).ai_error == "The review stopped. Re-run the review"


def test_one_odd_item_of_the_ai_does_not_lose_the_others(monkeypatch):
    good = {"kind": "choice", "question": "Which?", "solution": "Stack", "options": ["a", "b"], "correct_option": 0}
    reply = json.dumps({"questions": [{**good, "options": 5}, good]})
    assert len(practice_ai.clean_questions(reply, "any", 3, [])) == 1
    sections = [{"title": "Plan", "items": ["odd", {"name": "Week 1", "detail": "Stacks"}]}]
    monkeypatch.setattr(ai, "generate", lambda *_, **__: json.dumps({"sections": sections}))
    assert course_page.by_gemini("Plan")[0]["items"] == [{"name": "Week 1", "detail": "Stacks"}]


def test_a_correction_that_was_saved_while_the_syllabus_was_read_stays(lecturer, monkeypatch):
    mine = {"sections": [{"title": "Mine", "items": [{"name": "Corrected", "detail": ""}]}], "published": False}
    lecturer.put(HERE, json=mine)

    def slow(text, pdf):
        lecturer.put(HERE, json={**mine, "sections": [{"title": "Mine, corrected", "items": mine["sections"][0]["items"]}]})
        return [{"title": "Plan", "kind": "text", "items": []}]
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(course_page, "by_gemini", slow)
    answer = lecturer.post(f"{HERE}/syllabus", data={"text": SYLLABUS})
    assert answer.status_code == 409 and answer.json()["detail"]["code"] == "CHANGED"
    assert lecturer.get(HERE).json()["sections"][0]["title"] == "Mine, corrected"
    lecturer.delete(HERE)


# ---- Saved, and the answer was lost on the way ----
def test_pressing_save_again_is_not_a_change_in_another_window(lecturer, student):
    sections = [{"title": "Plan", "items": [{"name": "Week 1", "detail": "Stacks"}]}]
    lecturer.put(HERE, json={"sections": sections, "published": False})
    change = {"sections": [{**sections[0], "title": "The plan"}], "published": False, "seen": lecturer.get(HERE).json()["updated_at"]}
    assert lecturer.put(HERE, json=change).status_code == lecturer.put(HERE, json=change).status_code == 200
    assert lecturer.put(HERE, json={**change, "sections": sections}).status_code == 409
    lecturer.delete(HERE)
    assignment = create(lecturer).json()["assignment_id"]
    shown = lecturer.get(f"/api/assignments/{assignment}").json()
    form = {"title": "New name", "description": "Write a stack", "due_date": "2099-01-01", "seen": shown["version"]}
    assert lecturer.patch(f"/api/assignments/{assignment}", data=form).status_code == 200
    assert lecturer.patch(f"/api/assignments/{assignment}", data=form).status_code == 200
    assert lecturer.patch(f"/api/assignments/{assignment}", data={**form, "title": "Old name"}).status_code == 409


# ---- The admin page ----
def test_the_file_and_the_page_give_the_same_day(admin, place, db):  # noqa: F811
    send_people(admin, "confirm", FILE, place, digest=send_people(admin, "preview", FILE, place).json()["digest"])
    db.query(models.ManagedAccount).update({"added_at": datetime(2027, 1, 1, 22, 30)})  # half past midnight in Israel
    db.commit()
    assert '"2027-01-02"' in admin.get("/api/admin/export").text


@pytest.mark.parametrize("mark", ["\u200f", "\u202b", "\ufeff"])
def test_hidden_marks_of_a_copied_list_are_not_a_mistake(admin, place, mark):  # noqa: F811
    content = f"email,role,name\n{mark}new@uni.example.org,student{mark},{mark}נועה לוי\n"
    assert results(admin, content, place) == ["new"]
    assert send_people(admin, "preview", content, place).json()["rows"][0]["name"] == "נועה לוי"
