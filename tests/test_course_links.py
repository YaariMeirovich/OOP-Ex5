"""The invitation link of a course: who can make it, what it opens, and when it stops."""
import pytest

from backend.core import invites, models
from backend.core.database import SessionLocal
from backend.courses import links
from conftest import COURSE, OUTSIDER
from test_courses import course_ids, notifications
from test_hosting import site  # noqa: F401  (a fixture)
from test_public_instructor import stage  # noqa: F401  (a fixture)

LINK = f"/api/courses/{COURSE}/link"


def join(client, token):
    return client.post("/api/courses/join-link", json={"token": token})


def test_a_student_with_the_link_is_in_the_course(lecturer, outsider, db):
    assert lecturer.get(LINK).json() == {"token": None}
    token = lecturer.post(LINK).json()["token"]
    assert len(token) >= 32 and lecturer.get(LINK).json() == {"token": token}
    outsider.post("/api/courses/join", json={"course_id": COURSE})  # an older request is not needed any more
    answer = join(outsider, token).json()
    assert answer["course_id"] == COURSE and answer["joined"] is True
    assert course_ids(outsider) == [COURSE] and db.query(models.JoinRequest).count() == 0
    assert join(outsider, token).json()["joined"] is False  # a second press changes nothing
    assert db.query(models.StudentCourse).filter_by(student_email=OUTSIDER).count() == 1
    assert [note["kind"] for note in notifications(outsider)["items"]] == ["enrolled"]


def test_an_old_link_and_a_link_that_is_off_open_nothing(lecturer, outsider):
    old = lecturer.post(LINK).json()["token"]
    new = lecturer.post(LINK).json()["token"]
    assert old != new and join(outsider, old).status_code == 404
    assert lecturer.delete(LINK).json() == lecturer.delete(LINK).json() == {"token": None}
    assert join(outsider, new).status_code == 404 and course_ids(outsider) == []


def test_only_the_lecturer_of_the_course_sees_and_changes_it(lecturer, student, other_lecturer):
    token = lecturer.post(LINK).json()["token"]
    for client in (student, other_lecturer):
        assert {client.request(method, LINK).status_code for method in ("GET", "POST", "DELETE")} <= {403, 404}
        assert token not in client.get("/api/courses").text
    assert token not in student.get(f"/api/courses/{COURSE}").text
    assert join(other_lecturer, token).status_code == 403  # a lecturer does not become a student by mistake
    assert lecturer.get(LINK).json() == {"token": token}


def test_a_declined_student_stays_out(lecturer, outsider):
    token = lecturer.post(LINK).json()["token"]
    outsider.post("/api/courses/join", json={"course_id": COURSE})
    lecturer.post(f"/api/courses/{COURSE}/join-requests", json={"email": OUTSIDER, "approve": False})
    assert join(outsider, token).status_code == 403 and course_ids(outsider) == []


def test_guessing_is_stopped(lecturer, outsider, monkeypatch):
    monkeypatch.setattr(links, "TRIES_PER_HOUR", 3)
    token = lecturer.post(LINK).json()["token"]
    assert [join(outsider, f"guess-{n}").status_code for n in range(5)] == [404, 404, 404, 429, 429]
    assert join(outsider, token).status_code == 429


def test_the_sign_in_page_gets_only_the_name_of_the_course(lecturer, app, db):
    old, new = (lecturer.post(LINK).json()["token"] for _ in range(2))
    app.cookies.clear()
    ask = lambda token: app.post("/api/courses/link-title", json={"token": token})  # noqa: E731
    assert ask(new).json() == {"title": db.query(models.Course).filter_by(course_id=COURSE).one().title}
    assert ask(old).status_code == 404 and ask(old).json()["detail"]["code"] == "NO_LINK"
    lecturer.delete(LINK)
    assert ask(new).status_code == 404


def test_guessing_before_the_sign_in_is_stopped(lecturer, app, monkeypatch):
    monkeypatch.setattr(links, "TRIES_PER_ADDRESS", 3)
    token = lecturer.post(LINK).json()["token"]
    app.cookies.clear()
    tries = [token] * 5 + ["guess"] * 4 + [token]  # the right link never counts
    assert [app.post("/api/courses/link-title", json={"token": one}).status_code for one in tries] == [200] * 5 + [404] * 3 + [429] * 2


@pytest.mark.parametrize("token", ["", "x" * 81])
def test_a_token_has_a_sensible_length(outsider, token):
    assert join(outsider, token).status_code == 422


def test_the_link_goes_with_the_course(lecturer, outsider, db):
    course = lecturer.post("/api/courses", json={"title": "Short"}).json()["course_id"]
    token = lecturer.post(f"/api/courses/{course}/link").json()["token"]
    assert lecturer.delete(f"/api/courses/{course}").status_code == 200
    assert db.query(models.CourseLink).count() == 0 and join(outsider, token).status_code == 404


def test_test_accounts_and_real_people_stay_apart(stage):  # noqa: F811
    teacher, (learner, *_) = stage
    course = teacher.post("/api/courses", json={"title": "Mine"}).json()["course_id"]
    token = teacher.post(f"/api/courses/{course}/link").json()["token"]
    assert join(learner, token).json()["joined"] is True
    with SessionLocal() as db:
        db.add(models.Course(course_id="CRS-900000", title="Real", lecturer_email="someone@place.example"))
        db.add(models.CourseLink(course_id="CRS-900000", token="real-course-token"))
        db.commit()
        assert not invites.is_test("someone@place.example")
    refused = join(learner, "real-course-token")
    assert refused.status_code == 403 and "Test accounts" in refused.json()["detail"]
