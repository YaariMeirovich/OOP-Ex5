"""Courses, enrollment, roles and notifications. Ported from the Ex2 suite."""
import pytest

from backend.accounts import auth
from backend.classroom import media
from backend.core import models
from backend.core.database import SessionLocal
from backend.courses import courses
from backend.homework import assignments
from conftest import COURSE, LECTURER, OTHER_LECTURER, OUTSIDER, STUDENT, STUDENT2


def make_course(client, title="Software Engineering"):
    response = client.post("/api/courses", json={"title": title})
    assert response.status_code == 200, response.text
    return response.json()["course_id"]


def course_ids(client):
    return [course["course_id"] for course in client.get("/api/courses").json()]


def notifications(client):
    return client.get("/api/notifications").json()


# ---- Courses ----
def test_create_course_generates_unique_ids(lecturer):
    first, second = make_course(lecturer), make_course(lecturer)
    assert first.startswith("CRS-") and len(first) == 10 and first != second
    assert course_ids(lecturer) == [COURSE, first, second]


def test_taken_course_id_is_skipped(lecturer, monkeypatch):
    numbers = iter([1, 1, 2])
    monkeypatch.setattr(courses.secrets, "randbelow", lambda _: next(numbers))
    assert [make_course(lecturer), make_course(lecturer)] == ["CRS-100001", "CRS-100002"]


@pytest.mark.parametrize("title", ["", "   ", "x" * 101])
def test_invalid_course_name(lecturer, title):
    assert lecturer.post("/api/courses", json={"title": title}).status_code == 422
    assert lecturer.patch(f"/api/courses/{COURSE}", json={"title": title}).status_code == 422


def test_each_role_sees_only_its_own_courses(lecturer, student, outsider, other_lecturer):
    new = make_course(lecturer)
    assert course_ids(lecturer) == [COURSE, new]
    assert course_ids(student) == [COURSE]
    assert course_ids(outsider) == course_ids(other_lecturer) == []


def test_client_cannot_choose_an_identity(student, lecturer, db):
    """Ex2 trusted an email in the request. Extra fields and parameters now change nothing."""
    extra = {"lecturer_email": LECTURER, "email": LECTURER, "role": "lecturer"}
    assert student.post("/api/courses", params=extra, json={"title": "X", **extra}).status_code == 403
    assert len(student.get("/api/courses", params=extra).json()) == 1
    created = lecturer.post("/api/courses", json={"title": "Mine", "lecturer_email": OTHER_LECTURER}).json()
    assert db.query(models.Course).filter_by(course_id=created["course_id"]).one().lecturer_email == LECTURER


def test_course_id_only_creates_a_request(lecturer, outsider, db):
    course_id = make_course(lecturer)
    for _ in range(2):  # asking twice makes one request and one notification
        answer = outsider.post("/api/courses/join", json={"course_id": f" {course_id} ", "email": STUDENT})
        assert answer.json() == {"course_id": course_id, "status": "requested"}  # no title for a guessed ID
    assert course_ids(outsider) == [] and lecturer.get(f"/api/courses/{course_id}/students").json() == []
    waiting = lecturer.get(f"/api/courses/{course_id}/join-requests").json()
    assert [r["email"] for r in waiting] == [OUTSIDER]
    assert db.query(models.Notification).filter_by(kind="join_request", recipient_email=LECTURER).count() == 1


def test_lecturer_approves_a_request(lecturer, outsider):
    course_id = make_course(lecturer)
    outsider.post("/api/courses/join", json={"course_id": course_id})
    path = f"/api/courses/{course_id}/join-requests"
    assert lecturer.post(path, json={"email": OUTSIDER, "approve": True}).status_code == 200
    assert course_ids(outsider) == [course_id] and lecturer.get(path).json() == []
    assert outsider.post("/api/courses/join", json={"course_id": course_id}).json()["status"] == "enrolled"
    assert lecturer.post(path, json={"email": OUTSIDER, "approve": True}).status_code == 404
    lecturer.delete(f"/api/courses/{course_id}/students/{OUTSIDER}")  # a removed student has to ask again
    assert outsider.post("/api/courses/join", json={"course_id": course_id}).json()["status"] == "requested"
    assert course_ids(outsider) == []


def test_declined_student_cannot_ask_again_but_can_be_added(lecturer, outsider):
    course_id = make_course(lecturer)
    outsider.post("/api/courses/join", json={"course_id": course_id})
    lecturer.post(f"/api/courses/{course_id}/join-requests", json={"email": OUTSIDER, "approve": False})
    again = outsider.post("/api/courses/join", json={"course_id": course_id})
    assert again.status_code == 403 and again.json()["detail"]["code"] == "DECLINED"
    assert course_ids(outsider) == [] and lecturer.get(f"/api/courses/{course_id}/join-requests").json() == []
    lecturer.post(f"/api/courses/{course_id}/students", json={"emails": [OUTSIDER]})
    assert course_ids(outsider) == [course_id]


def test_nobody_else_answers_requests(lecturer, outsider, student, other_lecturer):
    outsider.post("/api/courses/join", json={"course_id": COURSE})
    path = f"/api/courses/{COURSE}/join-requests"
    for client in (outsider, student, other_lecturer):
        assert client.get(path).status_code == 403
        assert client.post(path, json={"email": OUTSIDER, "approve": True}).status_code == 403
    assert course_ids(outsider) == []


def test_join_refusals(outsider, other_lecturer):
    assert outsider.post("/api/courses/join", json={"course_id": "CRS-0"}).status_code == 404
    assert other_lecturer.post("/api/courses/join", json={"course_id": COURSE}).status_code == 403


def test_details_and_overview(student, lecture):
    assert student.get(f"/api/courses/{COURSE}").json() == {
        "course_id": COURSE, "title": "Introduction to Computer Science", "description": "", "trial": False}
    assert student.get(f"/api/courses/{COURSE}/overview").json() == {
        "sessions_count": 1, "students_count": 3, "assignments_count": 0}
    assert student.get("/api/courses/CRS-0").status_code == 404


def test_rename_course_notifies_students(lecturer, student):
    assert lecturer.patch(f"/api/courses/{COURSE}", json={"title": "  OOP 2026  "}).json()["title"] == "OOP 2026"
    assert student.get(f"/api/courses/{COURSE}").json()["title"] == "OOP 2026"
    news = notifications(student)["items"]
    assert "course_renamed" in [n["kind"] for n in news] and {n["course_title"] for n in news} == {"OOP 2026"}


def test_delete_course_removes_everything(lecturer, student, lecture, db, monkeypatch):
    removed_media, removed_files = [], []
    monkeypatch.setattr(media, "remove", removed_media.append)
    monkeypatch.setattr(assignments, "remove_files", lambda assignment: removed_files.append(assignment.id))
    db.add(models.Assignment(course_id=COURSE, title="HW", due_date="2030-01-01"))
    db.commit()
    assert lecturer.delete(f"/api/courses/{COURSE}").status_code == 200
    assert removed_media == [lecture] and len(removed_files) == 1
    for table in (models.Course, models.Session, models.Assignment, models.StudentCourse, models.Notification):
        assert db.query(table).count() == 0
    assert student.get(f"/api/sessions/{lecture}/status").status_code == 404
    new_course = make_course(lecturer)
    assert lecturer.post("/api/sessions/start", json={"course_id": new_course}).json()["session_id"] > lecture


# ---- Students of a course ----
def test_lecturer_adds_and_removes_a_student(lecturer, outsider, lecture, monkeypatch):
    kicked = []
    monkeypatch.setattr(courses.hub, "kick", lambda email, session_ids: kicked.append((email, session_ids)))
    url = f"/api/courses/{COURSE}/students"
    assert lecturer.post(url, json={"emails": [" Outsider@Example.com "]}).json()["added"] == [OUTSIDER]
    assert lecturer.post(url, json={"emails": [OUTSIDER]}).json()["already"] == [OUTSIDER]
    assert {"email": OUTSIDER, "name": "Not Enrolled", "waiting": False} in lecturer.get(url).json()
    assert outsider.get(f"/api/sessions/{lecture}/status").status_code == 200
    assert lecturer.delete(f"{url}/{OUTSIDER}").status_code == 200
    assert kicked == [(OUTSIDER, {lecture})]  # an open live screen is closed too
    assert outsider.get(f"/api/sessions/{lecture}/status").status_code == 403
    assert lecturer.delete(f"{url}/{OUTSIDER}").status_code == 404


def test_emails_open_the_course(app, lecturer, other_lecturer, db):
    """Who has an account is in at once. Who has none gets one at the first sign-in with that email."""
    url, new = f"/api/courses/{COURSE}/students", "nobody@example.com"
    code = {"email": new}
    assert "demo_code" not in app.post("/api/auth/request-otp", json=code).json()
    answer = lecturer.post(url, json={"emails": [OUTSIDER, STUDENT, new, new.upper(), OTHER_LECTURER, "not an email"]})
    assert answer.json() == {"added": [OUTSIDER], "already": [STUDENT], "waiting": [new], "refused": [
        {"email": OTHER_LECTURER, "reason": "lecturer"}, {"email": "not an email", "reason": "not_an_email"}]}
    assert {"email": new, "name": new, "waiting": True} in lecturer.get(url).json()
    auth._last_code.clear()
    code["code"] = app.post("/api/auth/request-otp", json=code).json()["demo_code"]
    assert app.post("/api/auth/verify-otp", json=code).json()["role"] == "student"
    assert course_ids(app) == [COURSE] and db.query(models.CourseInvite).count() == 0


def test_an_email_can_be_taken_back_before_the_first_sign_in(app, lecturer):
    url = f"/api/courses/{COURSE}/students"
    lecturer.post(url, json={"emails": ["nobody@example.com"]})
    assert lecturer.delete(f"{url}/nobody@example.com").status_code == 200
    assert "demo_code" not in app.post("/api/auth/request-otp", json={"email": "nobody@example.com"}).json()


# ---- Permissions ----
LECTURER_ROUTES = [
    ("PATCH", "/api/courses/{course}", {"title": "Hacked"}),
    ("DELETE", "/api/courses/{course}", None),
    ("GET", "/api/courses/{course}/students", None),
    ("POST", "/api/courses/{course}/students", {"emails": [STUDENT]}),
    ("DELETE", f"/api/courses/{{course}}/students/{STUDENT2}", None),
    ("POST", "/api/sessions/start", {"course_id": COURSE}),
    ("PATCH", "/api/sessions/{lecture}", {"title": "Hacked"}),
    ("DELETE", "/api/sessions/{lecture}", None),
    ("GET", "/api/sessions/{lecture}/qr", None),
    ("POST", "/api/sessions/{lecture}/qr-control", {"enabled": False}),
    ("GET", "/api/sessions/{lecture}/live-state", None),
    ("POST", "/api/sessions/{lecture}/headcount", {"people": 5}),
    ("POST", "/api/sessions/{lecture}/approve", {"approve_mismatch": True}),
    ("POST", "/api/sessions/{lecture}/reset-attendance", None),
    ("POST", "/api/sessions/{lecture}/close", {"approve_mismatch": True}),
    ("GET", "/api/sessions/{lecture}/attendance-report", None),
    ("GET", "/api/sessions/{lecture}/attendance-names", None),
    ("GET", "/api/courses/{course}/attendance-report", None),
    ("GET", "/api/sessions/{lecture}/photo-link", None),
    ("POST", "/api/sessions/{lecture}/photos", None),
]
MEMBER_ROUTES = [("GET", path, None) for path in (
    "/api/courses/{course}", "/api/courses/{course}/overview", "/api/courses/{course}/sessions",
    "/api/sessions/{lecture}/status")]


@pytest.mark.parametrize("method,path,body", LECTURER_ROUTES)
def test_lecturer_routes_refuse_everyone_else(app, lecture, student, other_lecturer, method, path, body):
    url = path.format(course=COURSE, lecture=lecture)
    assert app.request(method, url, json=body).status_code == 401
    assert student.request(method, url, json=body).status_code == 403
    assert other_lecturer.request(method, url, json=body).status_code == 403


@pytest.mark.parametrize("method,path,body", MEMBER_ROUTES)
def test_member_routes_refuse_outsiders(app, lecture, student, outsider, other_lecturer, method, path, body):
    url = path.format(course=COURSE, lecture=lecture)
    assert student.request(method, url).status_code == 200
    assert app.request(method, url).status_code == 401
    assert outsider.request(method, url).status_code == 403
    assert other_lecturer.request(method, url).status_code == 403


# ---- Notifications ----
def test_students_are_notified_of_a_new_lecture(student, lecturer, lecture):
    data = notifications(student)
    item = data["items"][0]
    assert (item["kind"], item["course_id"], item["target_type"], item["target_id"], item["read"]) == (
        "new_session", COURSE, "session", lecture, False)
    assert item["created_at"].endswith("Z")
    assert data["unread_total"] == 1 and data["unread_by_course"] == {COURSE: 1}
    assert notifications(lecturer)["items"] == []


def test_mark_one_course_and_all_as_read_then_clear(student, student2, lecturer, lecture):
    lecturer.patch(f"/api/courses/{COURSE}", json={"title": "Renamed"})
    first = notifications(student)["items"][0]
    assert student.post(f"/api/notifications/{first['id']}/read").json()["updated"] == 1
    assert notifications(student)["items"][0]["read"] is True and notifications(student)["unread_total"] == 1
    assert student.post("/api/notifications/read-course", json={"course_id": COURSE}).json()["updated"] == 1
    assert notifications(student)["unread_by_course"] == {}
    assert student2.post("/api/notifications/read-all").json()["updated"] == 2
    assert student.delete("/api/notifications").json() == {"ok": True, "deleted": 2}
    assert notifications(student)["items"] == [] and len(notifications(student2)["items"]) == 2


def test_notifications_are_private(app, student, lecturer, outsider, lecture):
    item = notifications(student)["items"][0]
    assert lecturer.post(f"/api/notifications/{item['id']}/read").status_code == 404
    assert outsider.post("/api/notifications/read-course", json={"course_id": COURSE}).status_code == 403
    assert outsider.get("/api/notifications", params={"email": STUDENT}).json()["items"] == []
    assert app.get("/api/notifications").status_code == 401
    assert notifications(student)["unread_total"] == 1


def test_a_student_sees_only_their_own_waiting_requests(outsider, student, lecturer):
    outsider.post("/api/courses/join", json={"course_id": COURSE})
    assert outsider.get("/api/join-requests").json() == [COURSE]
    assert student.get("/api/join-requests").json() == [] == lecturer.get("/api/join-requests").json()


def test_a_new_grade_is_not_read_by_opening_the_course(student, lecture):
    with SessionLocal() as db:
        for kind in ("grade_approved", "new_assignment"):
            db.add(models.Notification(recipient_email=STUDENT, course_id=COURSE, kind=kind, title=kind, message="x", target_type="assignment", target_id=1))
        db.commit()
    assert student.post("/api/notifications/read-course", json={"course_id": COURSE}).json()["updated"] == 2
    assert [n["kind"] for n in notifications(student)["items"] if not n["read"]] == ["grade_approved"]


def test_the_lectures_are_numbered_and_say_which_has_a_summary(lecturer, student, db):
    lectures = [lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]]
    for _ in range(2):
        lecturer.post(f"/api/sessions/{lectures[-1]}/close", json={"approve_mismatch": True})
        lectures.append(lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"])
    db.get(models.Session, lectures[0]).transcript_summary = "From the recording"
    db.get(models.Session, lectures[1]).ai_summary = "Written"
    db.commit()
    for person in (lecturer, student):
        rows = {row["id"]: (row["number"], row["has_summary"]) for row in person.get(f"/api/courses/{COURSE}/sessions").json()}
        assert [rows[number] for number in lectures] == [(1, True), (2, True), (3, False)]
