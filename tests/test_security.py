"""Findings of the independent correctness review: each test failed before its fix."""
import contextlib
import os
import re
import sqlite3
import subprocess
import sys

from backend.classroom import media
from backend.core import config, models
from backend.homework import review
from backend.services import ai
import pytest
from conftest import COURSE, ROOT, STUDENT


def concept(lecturer, lecture, question):
    answer = lecturer.post(f"/api/sessions/{lecture}/polls", json={
        "question": question, "options": ["A", "B"], "is_concept": True, "correct_option": 1})
    assert answer.status_code == 200, answer.text
    return answer.json()["poll_id"]


def start(lecturer):
    return lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]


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
    monkeypatch.setattr(ai, "background", lambda *_: None)  # the review of the upload itself must not end after the lines below
    fields = {"title": "Stack", "description": "Write a stack", "due_date": "2030-01-01"}
    made = lecturer.post(f"/api/courses/{COURSE}/assignments",
                         files={name: (None, value) for name, value in fields.items()}).json()["assignment_id"]
    student.post(f"/api/assignments/{made}/submissions", files={"files": ("a.py", b"class Stack: pass")})
    db.query(models.Submission).update({"ai_status": "pending"})
    db.commit()
    started = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "background", lambda function, *args: started.append(function.__self__.submission_id))
    review.requeue_reviews()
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
    shown = subprocess.run([sys.executable, "-c", "from backend.core import database, theme; print(database.DB_PATH); print(theme.CHOICE)"],
                           cwd=ROOT, env=env, capture_output=True, text=True, check=True).stdout.split("\n")
    assert shown[0].strip() == str(tmp_path / folder / "smartclass.db") and shown[1].strip() == str(tmp_path / "theme.txt")


def test_key_sentences_do_not_run_together():
    assert media.key_sentences("Cookies identify a session\nSessions expire after a day") == \
        "Cookies identify a session. Sessions expire after a day."


# ---- Second review ----
def make_assignment(lecturer, title="Stack"):
    fields = {"title": title, "description": "Write a stack", "due_date": "2030-01-01"}
    return lecturer.post(f"/api/courses/{COURSE}/assignments",
                         files={name: (None, value) for name, value in fields.items()}).json()["assignment_id"]


def test_numbers_of_deleted_work_are_not_reused(lecturer):
    first = make_assignment(lecturer)
    assert lecturer.delete(f"/api/assignments/{first}").status_code == 200
    assert make_assignment(lecturer) != first


def test_second_tab_cannot_replace_an_approved_grade(lecturer, student):
    made = make_assignment(lecturer)
    student.post(f"/api/assignments/{made}/submissions", files={"files": ("a.py", b"class Stack: pass")})
    seen = lecturer.get(f"/api/assignments/{made}/submissions").json()[0]
    path, revision = f"/api/submissions/{seen['id']}/grade", {"items": ["Fix tests"], "due_date": None}
    assert lecturer.post(path, json={"grade": 90, "approved": True, "version": seen["version"],
                                    "revision": revision}).status_code == 200
    late = lecturer.post(path, json={"grade": 60, "approved": True, "version": seen["version"]})
    assert late.status_code == 409 and late.json()["detail"]["code"] == "CHANGED"


def test_old_restart_question_keeps_the_new_round(lecturer, student, lecture, db):
    path = f"/api/sessions/{lecture}/reset-attendance"
    seen = lecturer.get(f"/api/sessions/{lecture}/live-state").json()["attendance_round"]
    assert lecturer.post(path, json={"round": seen}).status_code == 200
    db.add(models.AttendanceRecord(session_id=lecture, student_email=STUDENT, student_name="Noa Student"))
    db.commit()
    assert lecturer.post(path, json={"round": seen}).json()["detail"]["code"] == "ROUND_CHANGED"
    assert student.get(f"/api/sessions/{lecture}/status").json()["checked_in"] is True


def test_late_first_vote_is_not_a_second_vote(lecturer, student, student2, lecture):
    poll = concept(lecturer, lecture, "Which end?")
    student2.post(f"/api/polls/{poll}/vote", json={"option": 0})
    lecturer.post(f"/api/polls/{poll}/revote")
    path = f"/api/polls/{poll}/vote"
    assert student.post(path, json={"option": 0, "round": 1}).json()["detail"]["code"] == "ROUND_CHANGED"
    assert student.post(path, json={"option": 0, "round": 2}).status_code == 200


def test_review_waiting_for_a_retry_starts_again(lecturer, student, monkeypatch, db):
    started = []
    monkeypatch.setattr(ai, "background", lambda function, *args: started.append(function.__self__.submission_id))  # first, or the review of the upload writes its own state later
    made = make_assignment(lecturer)
    student.post(f"/api/assignments/{made}/submissions", files={"files": ("a.py", b"class Stack: pass")})
    db.query(models.Submission).update({"ai_status": "review_failed", "ai_error": "Busy" + review.RETRYING})
    db.commit()
    started.clear()
    monkeypatch.setattr(ai, "ready", lambda: True)
    review.requeue_reviews()
    assert len(started) == 1


def test_removed_student_is_not_lost_any_more(lecturer, student, lecture):
    from backend.classroom import live
    deck = (config.EXAMPLES / "demo.pdf").read_bytes()
    lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", deck, "application/pdf")})
    student.post(f"/api/sessions/{lecture}/lost", json={"lost": True})
    assert live.snapshot(lecture)["lecturer"]["lost_count"] == 1
    assert lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}").status_code == 200
    assert live.snapshot(lecture)["lecturer"]["lost_count"] == 0


def test_older_database_is_refused_and_not_changed(tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    with contextlib.closing(sqlite3.connect(folder / "smartclass.db")) as old, old:
        old.execute("CREATE TABLE polls (id INTEGER PRIMARY KEY, label TEXT)")
    before = (folder / "smartclass.db").read_bytes()
    env = {**os.environ, "DEMO": "1", "SMARTCLASS_DATA_DIR": str(tmp_path)}
    done = subprocess.run([sys.executable, "-c", "import main; from backend.core import database; database.create_tables()"],
                          cwd=ROOT, env=env, capture_output=True, text=True)
    assert done.returncode == 1 and "older version" in done.stderr and "Traceback" not in done.stderr
    with contextlib.closing(sqlite3.connect(folder / "smartclass.db")) as old:
        assert [row[0] for row in old.execute("SELECT name FROM sqlite_master")] == ["polls"]
    assert before[:16] == (folder / "smartclass.db").read_bytes()[:16]


def test_home_knows_which_course_is_live(lecturer, student, outsider, lecture):
    for person in (lecturer, student):
        assert person.get("/api/courses").json()[0]["live"]["session_id"] == lecture
    assert outsider.get("/api/courses").json() == []
    lecturer.post(f"/api/sessions/{lecture}/close", json={})
    assert student.get("/api/courses").json()[0]["live"] is None


def test_tables_of_removed_features_stay_and_do_not_block(tmp_path):
    """A database of an earlier version still has preparations, notes and plans. Their rows stay until their lecture goes."""
    script = """
from sqlalchemy import text
import main
from backend.core import database, models
from backend.accounts import auth
database.create_tables(); auth.init()
with database.engine.begin() as c:
    c.execute(text("CREATE TABLE notes (id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id), text TEXT)"))
    c.execute(text("CREATE TABLE note_marks (id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL REFERENCES notes(id))"))
database.create_tables(); database.create_tables()
with database.SessionLocal.begin() as db:
    db.add_all([models.Session(id=1, course_id="CRS-101"), models.Session(id=2, course_id="CRS-101")])
    db.flush()
    db.execute(text("INSERT INTO notes VALUES (1, 1, 'a'), (2, 2, 'b')")); db.execute(text("INSERT INTO note_marks VALUES (1, 1), (2, 2)"))
with database.SessionLocal.begin() as db:
    db.delete(db.get(models.Session, 1))
with database.SessionLocal() as db:
    print(db.execute(text("SELECT id FROM notes")).all(), db.execute(text("SELECT id FROM note_marks")).all())
"""
    env = {**os.environ, "DEMO": "1", "SMARTCLASS_DATA_DIR": str(tmp_path)}
    done = subprocess.run([sys.executable, "-c", script], cwd=ROOT, env=env, capture_output=True, text=True)
    assert done.stdout.strip() == "[(2,)] [(2,)]", done.stderr


def test_every_page_limits_scripts_camera_and_microphone(app, monkeypatch):
    headers = app.get("/").headers
    scripts = next(part for part in headers["Content-Security-Policy"].split("; ") if part.startswith("script-src"))
    assert scripts == "script-src 'self' 'wasm-unsafe-eval'"  # no 'unsafe-inline'
    assert headers["Permissions-Policy"] == "camera=(self), microphone=(), geolocation=()"
    assert "Strict-Transport-Security" not in headers  # a server on somebody's computer has no HTTPS
    monkeypatch.setenv("RAILWAY_PROJECT_ID", "test")
    assert "max-age" in app.get("/").headers["Strict-Transport-Security"]


def test_no_script_is_written_inside_a_page_and_every_button_has_an_action():
    """The browser refuses inline scripts, so a button with one would do nothing."""
    pages = {path.name: path.read_text(encoding="utf-8") for path in config.FRONTEND.glob("*.html")}
    for name, text in pages.items():
        assert not re.search(r"<script(?![^>]*\bsrc=)|<[^>]*\son[a-z]+\s*=", text), name
    actions = (config.FRONTEND / "js/actions.js").read_text(encoding="utf-8")
    used = set(re.findall(r' data-(?:click|submit|change|keydown|toggle|backdrop)="([\w.]+)', pages["index.html"]))
    known = set(re.findall(r"[\w.]+", actions))
    assert len(used) > 80 and used <= known, used - known
