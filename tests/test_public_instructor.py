"""The code-free test lecturer: a real demo lecture is possible, and nothing outside the sandbox is."""
import io
import re
from datetime import timedelta

import openpyxl
import pytest

from backend.accounts import auth, sandbox
from backend.classroom import example
from backend.core import invites, models
from backend.core.database import SessionLocal
from conftest import COURSE, LECTURER, STUDENT
from test_hosting import LEARNERS, TEACHER_CODE, enter, site  # noqa: F401  (site is a fixture)
from test_permissions import routes

HERE = f"/api/courses/{invites.COURSE}"


@pytest.fixture
def stage(site, monkeypatch):  # noqa: F811
    """(public lecturer, public students) on the public site."""
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    monkeypatch.setenv("PUBLIC_TEST_INSTRUCTOR", "1")
    teacher, *students = [site() for _ in range(4)]
    assert teacher.post("/api/auth/invite", json={"account": "instructor"}).json()["public"] is True
    for number, client in enumerate(students, 1):
        assert client.post("/api/auth/invite", json={"account": f"learner{number}"}).status_code == 200
    return teacher, students


def begin(teacher):
    return teacher.post("/api/sessions/start", json={"course_id": invites.COURSE}).json()["session_id"]


def test_both_settings_are_separate(site, monkeypatch):  # noqa: F811
    client = site()
    assert client.post("/api/auth/invite", json={"account": "instructor"}).status_code == 401
    monkeypatch.setenv("PUBLIC_TEST_INSTRUCTOR", "1")
    assert client.get("/api/auth/invite").json() == {"open": ["instructor"], "code": LEARNERS}
    assert client.post("/api/auth/invite", json={"account": "instructor"}).status_code == 200
    monkeypatch.delenv("PUBLIC_TEST_INSTRUCTOR")
    assert client.get("/api/auth/me").status_code == 401


def test_the_lecturer_opens_together_with_the_students(site, monkeypatch):  # noqa: F811
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    client = site()
    assert client.get("/api/auth/invite").json() == {"open": ["instructor", *LEARNERS], "code": []}
    assert client.post("/api/auth/invite", json={"account": "instructor"}).json()["public"] is True  # with the sandbox limits
    monkeypatch.setenv("PUBLIC_TEST_INSTRUCTOR", "0")
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/invite", json={"account": "instructor"}).status_code == 401


def test_a_whole_demo_lecture(stage):
    teacher, students = stage
    assert teacher.put(f"{HERE}/prep", json={"goal": "Read", "topics": ["Stacks"]}).status_code == 200
    lecture = begin(teacher)
    here = f"/api/sessions/{lecture}"
    assert teacher.get(f"{here}/slides/1").status_code == 200
    teacher.post(f"{here}/qr-control", json={"enabled": True})
    code = teacher.get(f"{here}/qr").json()["qr_code"]
    for student in students:
        assert student.post("/api/attendance/scan", json={"session_id": lecture, "qr_code": code}).status_code == 200
    assert teacher.post(f"{here}/headcount", json={"people": 3}).status_code == 200
    assert teacher.post(f"{here}/approve", json={}).status_code == 200
    assert teacher.post(f"{here}/slide", json={"slide": 2}).status_code == 200
    post = students[0].post(f"{here}/forum", json={"message": "Why?"}).json()["id"]
    assert teacher.post(f"/api/forum/{post}/replies", json={"message": "Because"}).status_code == 200
    poll = teacher.post(f"{here}/polls", json={"question": "Q", "options": ["a", "b"], "is_concept": True,
                                               "correct_option": 1}).json()["poll_id"]
    for turn in (0, 1):
        for student in students:
            assert student.post(f"/api/polls/{poll}/vote", json={"option": turn}).status_code == 200
        assert teacher.post(f"/api/polls/{poll}/{('revote', 'close')[turn]}").status_code == 200
    assert teacher.get(f"{here}/attendance-report").status_code == 200
    assert teacher.post(f"{here}/close", json={}).status_code == 200


def test_the_ten_minute_demo_of_the_docs(stage):
    """docs/testing-strategy.md, "10-minute demo", minute by minute with the public accounts, and what is in the files."""
    teacher, students = stage
    example.prepare(SessionLocal, invites.COURSE)
    # 0-2: the example of the last two lectures, and the preparation from its open topic
    page = teacher.get(f"{HERE}/next-class").json()
    assert [(item["done"], bool(item["returned_in"])) for item in page["plan"]] == [(False, False), (True, True)]
    topic = page["plan"][0]
    prep = teacher.put(f"{HERE}/prep", json={"goal": "Read slide 3 again", "topics": [topic["label"]]}).json()
    prep_id = teacher.get(f"{HERE}/next-class").json()["prep"]["id"]
    assert prep and all(s.post(f"{HERE}/prep/answer", json={"prep_id": prep_id, "needs": needs}).status_code == 200
                        for s, needs in zip(students, ([0], [0], [])))
    # 2-4: the sample slides are already in the lecture, and three students check in
    here = f"/api/sessions/{begin(teacher)}"
    assert teacher.get(f"{here}/status").json()["slide_count"] == 3
    code = teacher.get(f"{here}/qr").json()["qr_code"]
    for student in students:
        assert student.post("/api/attendance/scan", json={"session_id": int(here.split("/")[-1]), "qr_code": code}).status_code == 200
    # 4-5: a wrong count is noticed, the right one is approved
    assert teacher.post(f"{here}/headcount", json={"people": 2}).json()["crosscheck"]["status"] == "more_checkins"
    assert teacher.post(f"{here}/approve", json={}).status_code == 409
    assert teacher.post(f"{here}/headcount", json={"people": 3}).json()["crosscheck"]["status"] == "match"
    assert teacher.post(f"{here}/approve", json={}).status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(teacher.get(f"{here}/attendance-report").content))
    assert [(row[0], row[3]) for row in list(book.active.values)[1:]] == [
        (f"Test Learner {number}", "Present" if number < 4 else "Absent") for number in range(1, 6)]
    details = dict(book["Lecture"].values)
    assert (details["Headcount"], details["Check-ins"], details["Students in the course"],
            details["Approved with a difference"]) == (3, 3, 5, "No")
    # 5-8: slides and the question of the topic, twice
    assert teacher.post(f"{here}/slide", json={"slide": 3}).status_code == 200
    poll = teacher.post(f"{here}/polls", json={
        "question": "A phone misses two updates and reconnects. Which slide should appear?", "is_concept": True, "correct_option": 2,
        "options": ["The slide where it stopped", "The first slide it missed", "The slide the class is on now"],
        "plan_item_id": topic["id"]}).json()["poll_id"]
    for step, votes in (("revote", (0, 1, 2)), ("close", (2, 2, 2))):
        for student, option in zip(students, votes):
            assert student.post(f"/api/polls/{poll}/vote", json={"option": option}).status_code == 200
        assert teacher.post(f"/api/polls/{poll}/{step}").status_code == 200
    # 8-10: the result is beside the topic, it is ticked, the lecture ends, and one file has all lectures
    asked = next(item for item in teacher.get(f"{HERE}/next-class").json()["plan"] if item["id"] == topic["id"])
    assert asked["now"]["both"] == {"voters": 3, "before": 1, "after": 3}
    assert teacher.patch(f"/api/plan/{topic['id']}", json={"done": True}).status_code == 200
    assert teacher.post(f"{here}/close", json={}).status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(teacher.get(f"{HERE}/attendance-report").content))
    header, *rows = book["Course attendance"].values
    assert len(header) == 5 + 3
    assert [row[3:5] for row in rows] == [(3, 3), (3, 3), (3, 3), (0, 3), (0, 3)]


def test_every_other_change_is_refused(stage):
    """A new route is closed to visitors until somebody adds it to the list."""
    opened = set()
    for client in (stage[0], stage[1][0]):
        for path, method in routes():
            if method in ("GET", "HEAD", "OPTIONS") or not path.startswith("/api/") or path.startswith(
                    ("/api/auth/", "/api/zoom/")):
                continue
            url = path.replace("{course_id}", invites.COURSE).replace("{email}", LEARNERS[1] + invites.DOMAIN)
            answer = client.request(method, re.sub(r"{\w+}", "987654", url), json={})
            if not (answer.status_code == 403 and sandbox.REFUSED in answer.text):
                opened.add(path)
    assert not [p for p in opened if any(word in p for word in (
        "/slides", "/photos", "/zoom", "/summarize", "/assignments", "/submissions", "/students", "/join-requests"))]
    assert "/api/courses" not in opened and "/api/courses/{course_id}" not in opened
    assert "/api/sessions/{session_id}" not in opened  # no deleting, and no renaming on the page of others


def test_no_way_from_the_public_lecturer_to_real_data(stage, app, monkeypatch, db):
    teacher, _ = stage
    monkeypatch.setenv("DEMO", "1")
    code = app.post("/api/auth/request-otp", json={"email": LECTURER}).json()["demo_code"]
    monkeypatch.setenv("DEMO", "0")
    assert code
    lecture = models.Session(course_id=COURSE)
    db.add(lecture)
    db.commit()
    for path in (f"/api/courses/{COURSE}", f"/api/courses/{COURSE}/students", f"/api/courses/{COURSE}/sessions",
                 f"/api/sessions/{lecture.id}/live-state", f"/api/sessions/{lecture.id}/qr",
                 f"/api/sessions/{lecture.id}/attendance-report", f"/api/sessions/{lecture.id}/forum"):
        assert teacher.get(path).status_code == 403, path
    for path, body in ((f"/api/sessions/{lecture.id}/polls", {"question": "Q", "options": ["a", "b"]}),
                       (f"/api/sessions/{lecture.id}/forum", {"message": "x"}),
                       ("/api/sessions/start", {"course_id": COURSE})):
        assert teacher.post(path, json=body).status_code == 403, path
    assert STUDENT not in teacher.get("/api/notifications").text


def test_no_links_and_no_unlimited_content(stage, monkeypatch):
    teacher, students = stage
    link = teacher.put(f"{HERE}/prep", json={"goal": "x", "resource_url": "https://evil.example/"})
    assert link.status_code == 403
    lecture = begin(teacher)
    monkeypatch.setitem(sandbox.LIMITS, models.ForumPost, 2)
    codes = [students[0].post(f"/api/sessions/{lecture}/forum", json={"message": "x"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    monkeypatch.setattr(auth, "WRITES_PER_DAY", 0)
    assert teacher.post(f"/api/sessions/{lecture}/slide", json={"slide": 2}).status_code == 429


def test_old_lectures_are_tidied_and_a_forgotten_one_ends(stage, db, monkeypatch):
    teacher, _ = stage
    monkeypatch.setattr(sandbox, "KEPT_LECTURES", 2)
    ids = [begin(teacher)]
    for _ in range(3):
        db.query(models.Session).filter_by(id=ids[-1]).update(
            {"started_at": models.utcnow() - sandbox.LONGEST_LECTURE - timedelta(minutes=1)})
        db.commit()
        ids.append(begin(teacher))
    db.expire_all()
    rows = {s.id: s.is_active for s in db.query(models.Session)}
    assert rows == {ids[2]: False, ids[3]: True}
    assert begin(teacher) == ids[3]  # a second visitor joins the running lecture


def test_private_code_still_opens_the_full_test_lecturer(site):  # noqa: F811
    client = site()
    assert "public" not in enter(client, "instructor", TEACHER_CODE).json()
    assert client.post("/api/courses", json={"title": "Second test course"}).status_code == 200


def test_wrong_codes_of_one_visitor_do_not_lock_the_next_one_out(stage):
    teacher, students = stage
    lecture = begin(teacher)
    scan = {"session_id": lecture, "qr_code": "QR-00000000"}
    for _ in range(20):
        students[0].post("/api/attendance/scan", json=scan)
    assert students[0].post("/api/attendance/scan", json=scan).status_code == 429
    scan["qr_code"] = teacher.get(f"/api/sessions/{lecture}/qr").json()["qr_code"]
    assert students[0].post("/api/attendance/scan", json=scan, headers={"X-Real-IP": "203.0.113.9"}).status_code == 200
