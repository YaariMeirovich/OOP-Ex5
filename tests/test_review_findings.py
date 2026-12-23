"""Findings of the independent correctness review: each test failed before its fix."""
import os
import subprocess
import sys

import ai
import assignments
import media
import models
import pytest
from conftest import COURSE, ROOT, STUDENT


def concept(lecturer, lecture, question):
    answer = lecturer.post(f"/api/sessions/{lecture}/polls", json={
        "question": question, "options": ["A", "B"], "is_concept": True, "correct_option": 1})
    assert answer.status_code == 200, answer.text
    return answer.json()["poll_id"]


def start(lecturer):
    return lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]


def test_plan_topic_never_shows_another_questions_numbers(lecturer, student, student2, sign_in, lecture):
    old = concept(lecturer, lecture, "Recursion")
    lecturer.post(f"/api/polls/{old}/close")
    topic = {"kind": "poll", "source_id": str(old), "label": "Recursion"}
    assert lecturer.post(f"/api/courses/{COURSE}/plan", json=topic).status_code == 200
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    later = start(lecturer)
    new = concept(lecturer, later, "Sorting")
    assert new != old
    for client in (student, student2, sign_in("student3@example.com")):
        assert client.post(f"/api/polls/{new}/vote", json={"option": 0}).status_code == 200
    lecturer.post(f"/api/sessions/{later}/close", json={})
    page = lecturer.get(f"/api/courses/{COURSE}/next-class").json()
    assert page["plan"][0]["label"] == "Recursion" and page["plan"][0]["before"] is None
    assert "Sorting" in [item["label"] for item in page["suggestions"]]


def test_comments_wait_until_a_concept_vote_closes(lecturer, student, student2, lecture):
    poll = concept(lecturer, lecture, "Which end?")
    path = f"/api/polls/{poll}/comments"
    assert student.post(path, json={"message": "It is B"}).json()["detail"]["code"] == "COMMENTS_PAUSED"
    assert student2.get(f"/api/sessions/{lecture}/polls").json()[0]["comments_paused"] is True
    lecturer.post(f"/api/polls/{poll}/close")
    assert student.post(path, json={"message": "It was B"}).status_code == 200
    seen = student2.get(f"/api/sessions/{lecture}/polls").json()[0]
    assert seen["comments_paused"] is False and seen["comments"][0]["message"] == "It was B"


def test_attendance_changes_reach_phones(lecturer, student, lecture):
    with student.websocket_connect(f"/ws/sessions/{lecture}") as phone:
        def wait(**wanted):
            for _ in range(20):
                state = phone.receive_json()
                if all(state.get(name) == value for name, value in wanted.items()):
                    return
            raise AssertionError(f"{wanted} never arrived")
        wait(attendance_open=True)
        lecturer.post(f"/api/sessions/{lecture}/qr-control", json={"enabled": False})
        wait(attendance_open=False)
        lecturer.post(f"/api/sessions/{lecture}/reset-attendance")
        wait(attendance_open=True)
        lecturer.post(f"/api/sessions/{lecture}/close", json={})
        wait(is_active=False)


def test_interrupted_reviews_start_again(lecturer, student, monkeypatch, db):
    fields = {"title": "Stack", "description": "Write a stack", "due_date": "2030-01-01"}
    made = lecturer.post(f"/api/courses/{COURSE}/assignments",
                         files={name: (None, value) for name, value in fields.items()}).json()["assignment_id"]
    student.post(f"/api/assignments/{made}/submissions", files={"files": ("a.py", b"class Stack: pass")})
    db.query(models.Submission).update({"ai_status": "pending"})
    db.commit()
    started = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "background", lambda function, *args: started.append(args[0]))
    assignments.requeue_reviews()
    assert started == [db.query(models.Submission).filter_by(student_email=STUDENT).one().id]


def test_demo_ignores_keys_of_the_computer(monkeypatch):
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ZOOM_ACCOUNT_ID", "ZOOM_CLIENT_ID", "ZOOM_CLIENT_SECRET", "ZOOM_HOST"):
        monkeypatch.setenv(name, "test-only")
    assert ai.ready() and media.zoom_ready()  # DEMO_USE_SERVICES=1 in the tests
    monkeypatch.delenv("DEMO_USE_SERVICES")
    assert not ai.ready() and not media.zoom_ready()
    monkeypatch.setenv("DEMO", "0")
    assert ai.ready() and media.zoom_ready()


@pytest.mark.parametrize("demo,folder", [("1", "demo"), ("0", "real")])
def test_demo_and_real_data_are_separate(tmp_path, demo, folder):
    env = {**os.environ, "DEMO": demo, "SMARTCLASS_DATA_DIR": str(tmp_path)}
    shown = subprocess.run([sys.executable, "-c", "import database, theme; print(database.DB_PATH); print(theme.CHOICE)"],
                           cwd=ROOT, env=env, capture_output=True, text=True, check=True).stdout.split("\n")
    assert shown[0].strip() == str(tmp_path / folder / "smartclass.db") and shown[1].strip() == str(tmp_path / "theme.txt")


def test_key_sentences_do_not_run_together():
    assert media.key_sentences("Cookies identify a session\nSessions expire after a day") == \
        "Cookies identify a session. Sessions expire after a day."
