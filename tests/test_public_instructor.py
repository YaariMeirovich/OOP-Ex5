"""The code-free test lecturer: a real demo lecture is possible, and nothing outside the sandbox is."""
import io
import re

import openpyxl
import pytest
from PIL import Image

from backend.accounts import auth, sandbox
from backend.classroom import example
from backend.core import invites, models
from backend.core.database import SessionLocal
from backend.services import ai
from conftest import COURSE, LECTURER, STUDENT
from test_hosting import LEARNERS, TEACHER_CODE, enter, site  # noqa: F401  (site is a fixture)
from test_permissions import DECK, routes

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


def begin(teacher, course=invites.COURSE):
    return teacher.post("/api/sessions/start", json={"course_id": course}).json()["session_id"]


def send_slides(teacher, lecture):
    return teacher.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")})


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
    lecture = begin(teacher)
    here = f"/api/sessions/{lecture}"
    assert send_slides(teacher, lecture).status_code == 200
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
    """docs/guides/demo-script.md, minute by minute with the public accounts, and what is in the files."""
    teacher, students = stage
    example.prepare(SessionLocal, invites.COURSE, example.PUBLIC)
    # 0-2: what the last class found hard, with the notes and without names
    hard = teacher.get(f"/api/sessions/{teacher.get(f'{HERE}/sessions').json()[-1]['id']}/unclear")
    assert [(row["slide"], row["students"], len(row["notes"])) for row in hard.json()["slides"]] == [(3, 3, 2), (2, 1, 1)]
    assert "@" not in hard.text and "סטודנט 1" not in hard.text
    # 2-4: the lecturer uploads slides, and three students check in
    lecture = begin(teacher)
    here = f"/api/sessions/{lecture}"
    assert send_slides(teacher, lecture).status_code == 200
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
        (f"חשבון סטודנט {number}", "Present" if number < 4 else "Absent") for number in range(1, 6)]
    details = dict(book["Lecture"].values)
    assert (details["Headcount"], details["Check-ins"], details["Students in the course"],
            details["Approved with a difference"]) == (3, 3, 5, "No")
    # 5-8: slides, "I'm lost" with a note, and one question twice
    assert teacher.post(f"{here}/slide", json={"slide": 3}).status_code == 200
    assert students[0].post(f"{here}/lost", json={"lost": True, "slide": 3, "note": "Why?"}).status_code == 200
    poll = teacher.post(f"{here}/polls", json={
        "question": "A phone misses two updates and reconnects. Which slide should appear?", "is_concept": True, "correct_option": 2,
        "options": ["The slide where it stopped", "The first slide it missed", "The slide the class is on now"]}).json()["poll_id"]
    for step, votes in (("revote", (0, 1, 2)), ("close", (2, 2, 2))):
        for student, option in zip(students, votes):
            assert student.post(f"/api/polls/{poll}/vote", json={"option": option}).status_code == 200
        assert teacher.post(f"/api/polls/{poll}/{step}").status_code == 200
    # 8-10: the lecture ends, the picture of what was not clear is ready, and one file has all lectures
    assert teacher.post(f"{here}/close", json={}).status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(teacher.get(f"{HERE}/attendance-report").content))
    header, *rows = book["Course attendance"].values
    assert len(header) == 5 + 3
    assert [row[3:5] for row in rows] == [(3, 3), (3, 3), (3, 3), (0, 3), (0, 3)]


def test_a_visitor_can_do_what_a_real_account_can(stage):
    """The same request gets the same answer from a visitor and from a real account, on every route that changes something."""
    teacher, (learner, *_) = stage
    course = own_course(teacher)
    for visitor, account in ((teacher, "lecturer"), (learner, "student")):
        for path, method in routes():
            if method in ("GET", "HEAD", "OPTIONS") or not path.startswith("/api/") or path.startswith(
                    ("/api/auth/", "/api/zoom/", "/api/institution/")):
                continue
            url = re.sub(r"{\w+}", "987654", path.replace("{course_id}", course).replace("{email}", LEARNERS[1] + invites.DOMAIN))
            answer = visitor.request(method, url, json={})
            assert "test account" not in answer.text.lower(), (account, method, path, answer.text)


def own_course(teacher, title="Mine"):
    return teacher.post("/api/courses", json={"title": title}).json()["course_id"]


def test_a_visitor_manages_a_course_from_start_to_end(stage):
    """Create, rename, students, lectures, homework, delete: as with a real lecturer account."""
    teacher, (first, second, _) = stage
    course = own_course(teacher)
    here = f"/api/courses/{course}"
    assert teacher.patch(here, json={"title": "Renamed"}).status_code == 200
    assert first.post("/api/courses/join", json={"course_id": course}).json()["status"] == "requested"
    asked = teacher.get(f"{here}/join-requests").json()[0]["email"]
    assert teacher.post(f"{here}/join-requests", json={"email": asked, "approve": True}).status_code == 200
    other = LEARNERS[1] + invites.DOMAIN
    assert teacher.post(f"{here}/students", json={"emails": [other]}).status_code == 200
    assert second.get(here).json()["title"] == "Renamed"
    assert teacher.delete(f"{here}/students/{other}").status_code == 200
    assert second.get(here).status_code == 403
    lecture = teacher.post("/api/sessions/start", json={"course_id": course}).json()["session_id"]
    assert teacher.delete(f"/api/sessions/{lecture}").status_code == 409  # it is live
    assert teacher.patch(f"/api/sessions/{lecture}", json={"title": "Queues"}).status_code == 200
    assert teacher.post(f"/api/sessions/{lecture}/close", json={}).status_code == 200
    assert teacher.delete(f"/api/sessions/{lecture}").status_code == 200
    assert teacher.delete(here).status_code == 200
    assert teacher.get("/api/courses").json()[0]["course_id"] == invites.COURSE and len(teacher.get("/api/courses").json()) == 1


def test_a_visitor_sends_a_syllabus_file(stage, monkeypatch):
    """The file is kept as in a real course, and Gemini reads until the shared number of the day is used."""
    teacher, _ = stage
    course = own_course(teacher, "Algorithms")
    page, syllabus = f"/api/courses/{course}/page", {"file": ("plan.txt", b"Plan:\nWeek 1: Graphs\nWeek 2: Trees", "text/plain")}
    made = teacher.post(f"{page}/syllabus", files=syllabus)
    assert made.status_code == 200 and made.json()["sections"][0]["title"] == "Plan" and made.json()["file_name"] == "plan.txt"
    assert teacher.get(f"{page}/syllabus").status_code == 200
    assert teacher.post(f"{HERE}/page/syllabus", files=syllabus).status_code == 200  # the sample course is a course like any other

    monkeypatch.setattr(sandbox, "AI_CALLS_PER_DAY", 1)
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", lambda *_, **__: '{"sections": [{"title": "AI", "items": [{"name": "x"}]}]}')
    assert [teacher.post(f"{page}/syllabus", files=syllabus).json()["by_ai"] for _ in range(2)] == [True, False]
    assert teacher.get(page).json()["can_ask_ai"] is False


def test_the_number_of_files_is_limited(stage, monkeypatch):
    teacher, _ = stage
    lecture = begin(teacher)
    monkeypatch.setattr(sandbox, "UPLOADS_PER_ADDRESS", 1)
    assert [send_slides(teacher, lecture).status_code for _ in range(2)] == [200, 429]
    monkeypatch.setattr(sandbox, "UPLOADS_PER_ADDRESS", 100)
    monkeypatch.setattr(sandbox, "FREE_SPACE", 10 ** 18)  # a disk that is almost full
    assert send_slides(teacher, lecture).status_code == 429
    assert teacher.post(f"/api/sessions/{lecture}/slide", json={"slide": 2}).status_code == 200  # the lecture goes on


def test_visitors_use_a_small_amount_of_ai(stage, monkeypatch):
    """A photo of the class and practice questions work for a visitor, until the shared number of the day is used."""
    teacher, (learner, *_) = stage
    monkeypatch.setattr(ai, "ready", lambda: True)
    replies = iter(['{"heads": [[5, 5], [50, 50]]}', '{"questions": [{"kind": "text", "question": "Why?", "solution": "Because"}]}'])
    monkeypatch.setattr(ai, "generate", lambda *_, **__: next(replies))
    monkeypatch.setattr(sandbox, "AI_CALLS_PER_DAY", 2)
    lecture = begin(teacher)
    assert send_slides(teacher, lecture).status_code == 200
    picture = io.BytesIO()
    Image.new("RGB", (80, 60), "white").save(picture, "JPEG")
    photos = [("files", ("room.jpg", picture.getvalue(), "image/jpeg"))]
    send = lambda: teacher.post(f"/api/sessions/{lecture}/photos", files=photos, data={"consent": "true"})
    assert send().json()["people"] == 2
    assert learner.get(f"{HERE}/practice").json()["can_create"] is True
    assert learner.post(f"{HERE}/practice", json={"kind": "text", "count": 1}).status_code == 200
    assert send().status_code == 429 and learner.get(f"{HERE}/practice").json()["can_create"] is False


def test_the_ai_review_of_homework_is_counted_once(stage, monkeypatch):
    teacher, students = stage
    course = own_course(teacher)
    teacher.post(f"/api/courses/{course}/students", json={"emails": [f"{name}{invites.DOMAIN}" for name in LEARNERS[:3]]})
    fields = {"title": "Stack", "due_date": "2030-01-01", "description": "Write a stack"}
    task = f"/api/assignments/{teacher.post(f'/api/courses/{course}/assignments', data=fields).json()['assignment_id']}"
    monkeypatch.setattr(sandbox, "AI_CALLS_PER_DAY", 1)
    monkeypatch.setattr(ai, "background", lambda job, *args: job(*args))
    monkeypatch.setattr(ai, "generate", lambda *_, **__: '{"score": 80, "review": "Good"}')
    ready = False
    monkeypatch.setattr(ai, "ready", lambda: ready)
    for number, student in enumerate(students):  # without a key nothing is counted
        ready = number > 0
        assert student.post(f"{task}/submissions", files={"files": ("a.py", b"print(1)")}).status_code == 200
    states = {work["student_email"]: (work["ai_status"], work["ai_error"]) for work in teacher.get(f"{task}/submissions").json()}
    assert [states[f"{name}{invites.DOMAIN}"][0] for name in LEARNERS[:3]] == ["pending_configuration", "reviewed", "pending_configuration"]
    assert states[LEARNERS[2] + invites.DOMAIN][1] == sandbox.NO_AI_LEFT


def test_homework_with_files(stage):
    """The brief, the work and its correction are the files that people chose, as with real accounts."""
    teacher, (student, *_) = stage
    course = own_course(teacher)
    teacher.post(f"/api/courses/{course}/students", json={"emails": [LEARNERS[0] + invites.DOMAIN]})
    fields = {"title": "Stack", "due_date": "2026-12-01", "description": "Write a stack"}
    new = teacher.post(f"/api/courses/{course}/assignments", data=fields, files={"file": ("brief.txt", b"Use a list", "text/plain")})
    assert new.status_code == 200
    task = f"/api/assignments/{new.json()['assignment_id']}"
    assert teacher.patch(task, data={**fields, "title": "Stack 2"}).status_code == 200
    assert student.post(f"{task}/submissions", data={"note": "x"}).status_code == 400
    for grade, text in (("75", b"class A: pass"), ("95", b"class B: pass")):
        assert student.post(f"{task}/submissions", files={"files": ("stack.py", text)}).status_code == 200
        work = teacher.get(f"{task}/submissions").json()[0]
        assert teacher.get(f"/api/submissions/{work['id']}/file").content == text
        assert teacher.post(f"/api/submissions/{work['id']}/grade", json={"grade": grade, "approved": True, "version": work["version"]}).status_code == 200
        assert student.get(f"{task}/my-submission").json()["llm_grade"] == grade
    assert teacher.delete(task).status_code == 200


def test_the_sample_course_is_a_course_like_any_other(stage, db):
    """What a visitor changes or deletes stays that way. Only a course that is gone or empty comes back at the next start."""
    teacher, (student, *_) = stage
    example.fill_if_empty(SessionLocal, invites.COURSE)
    first, second = [item["id"] for item in teacher.get(f"{HERE}/sessions").json()]
    assert teacher.patch(HERE, json={"title": "x"}).status_code == 200
    assert teacher.patch(f"/api/sessions/{first}", json={"title": "y"}).status_code == 200
    assert student.post(f"/api/sessions/{first}/forum", json={"message": "Hello"}).status_code == 200
    assert teacher.delete(f"/api/sessions/{second}").status_code == 200
    begin(teacher)
    example.fill_if_empty(SessionLocal, invites.COURSE)
    assert [row["title"] for row in teacher.get(f"{HERE}/sessions").json()] == [None, "y"]
    assert "Hello" in teacher.get(f"/api/sessions/{first}/forum").text
    assert teacher.delete(HERE).status_code == 200 and student.get("/api/courses").json() == []
    invites.seed(db)
    db.commit()
    example.fill_if_empty(SessionLocal, invites.COURSE)
    assert len(student.get(f"{HERE}/sessions").json()) == 2


def test_the_number_of_courses_and_lectures_is_limited(stage, monkeypatch):
    """Nothing is deleted to make room: the visitor is told that it is full."""
    teacher, _ = stage
    monkeypatch.setitem(sandbox.LIMITS, models.Course, 2)
    mine = own_course(teacher)
    assert teacher.post("/api/courses", json={"title": "x"}).status_code == 429
    monkeypatch.setitem(sandbox.LIMITS, models.Course, 100)
    monkeypatch.setattr(sandbox, "COURSES_PER_ADDRESS", 3)
    assert [teacher.post("/api/courses", json={"title": "x"}).status_code for _ in range(2)] == [200, 429]
    assert teacher.post("/api/courses", json={"title": "x"}, headers={"X-Real-IP": "203.0.113.9"}).status_code == 200
    monkeypatch.setitem(sandbox.LIMITS, models.Session, 1)
    lecture = begin(teacher, mine)
    assert begin(teacher, mine) == lecture  # the lecture that is open now
    teacher.post(f"/api/sessions/{lecture}/close", json={})
    assert teacher.post("/api/sessions/start", json={"course_id": mine}).status_code == 429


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
    lecture = begin(teacher)
    monkeypatch.setitem(sandbox.LIMITS, models.ForumPost, 2)
    codes = [students[0].post(f"/api/sessions/{lecture}/forum", json={"message": "x"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    monkeypatch.setattr(auth, "WRITES_PER_DAY", 0)
    assert teacher.post(f"/api/sessions/{lecture}/slide", json={"slide": 2}).status_code == 429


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


def test_a_visitor_imports_only_a_few_lines(stage, monkeypatch):
    """Anybody can open this account, so it cannot make the server download hundreds of repositories."""
    teacher, _ = stage
    course = own_course(teacher)
    teacher.post(f"/api/courses/{course}/students", json={"emails": [f"{LEARNERS[0]}{invites.DOMAIN}"]})
    work = teacher.post(f"/api/courses/{course}/assignments", data={"title": "Stack", "due_date": "2030-01-01", "description": "Write a stack"}).json()["assignment_id"]
    monkeypatch.setattr(ai, "background", lambda *_: None)
    send = lambda lines: teacher.post(f"/api/assignments/{work}/import", files={"file": ("a.csv", f"{LEARNERS[0]}{invites.DOMAIN},https://github.com/a/b\n" * lines)}).status_code
    assert (send(6), send(5)) == (413, 200)
