"""Problems that independent reviewers found and proved. Each test failed before its fix."""
import ast
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.accounts import auth, members, sandbox, sync
from backend.classroom import media
from backend.core import hub, invites, models
from conftest import LECTURER, ROOT, STUDENT
from test_hosting import ask, brevo, resend, site, world  # noqa: F401  (fixtures)
from test_members import KEY


@pytest.fixture
def signup(brevo, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    monkeypatch.setenv("EMAIL_DAILY_LIMIT", "4")
    return brevo


@pytest.fixture
def public_lecturer(site, monkeypatch):  # noqa: F811
    """The test lecturer that every visitor can open without a code."""
    monkeypatch.setenv("PUBLIC_TEST_INSTRUCTOR", "1")
    client = site()
    assert client.post("/api/auth/invite", json={"account": "instructor"}).status_code == 200
    return client


def test_self_made_accounts_do_not_use_up_the_mail_of_the_institution(site, signup, db):  # noqa: F811
    for number in range(4):  # one mailbox with many addresses, all of them signed up
        db.add(models.User(email=f"me+{number}@example.com", name="Me", role="student"))
    db.commit()
    for number in range(4):
        assert ask(site(), f"me+{number}@example.com").status_code == 200
    assert len(signup[1]) == 2  # half of the day
    assert ask(site(), STUDENT).status_code == 200
    assert len(signup[1]) == 3


def test_a_stranger_does_not_use_up_the_codes_of_somebody(site, brevo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(auth, "CODES_PER_DAY", 1)
    stranger, owner = site(), site()
    stranger.headers["x-real-ip"], owner.headers["x-real-ip"] = "203.0.113.1", "203.0.113.2"
    assert ask(stranger, STUDENT).status_code == 200
    auth._last_code.clear()
    assert ask(stranger, STUDENT).status_code == 429
    assert ask(owner, STUDENT).status_code == 200


def test_photo_link_ends_when_the_lecturer_is_switched_off(app, lecturer, lecture, db):
    path = lecturer.get(f"/api/sessions/{lecture}/photo-link").json()["path"]
    token = path.split("t=")[1]
    db.add(models.Member(email=LECTURER, role="lecturer", active=False))
    db.commit()
    answer = app.post(f"/api/sessions/{lecture}/photos", headers={"x-photo-token": token},
                      files={"files": ("a.jpg", b"x", "image/jpeg")})
    assert answer.status_code == 403 and "PHOTO_LINK_INVALID" in answer.text


def test_the_largest_list_fits_and_strangers_send_nothing(site, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MEMBERS_SYNC_KEY", KEY)
    people = [[f"student.number.{n}@university.example.com", "ישראלה ישראלי-כהן"] for n in range(members.MOST_PEOPLE)]
    body = {"lecturers": [], "students": people}
    client = site()
    assert client.post("/api/institution/members", content=b"no json").status_code == 401  # the key comes first
    answer = client.post("/api/institution/members", json=body, headers={"authorization": f"Bearer {KEY}"})
    assert answer.status_code == 200 and len(answer.json()["add"]) == members.MOST_PEOPLE
    bad = client.post("/api/institution/members", content=b"no json", headers={"authorization": f"Bearer {KEY}"})
    assert bad.status_code == 422 and sync.MAX_BYTES > 1_000_000


def test_one_address_cannot_use_all_public_changes_of_the_day(world, monkeypatch):  # noqa: F811
    _, visitor, *_ = world
    monkeypatch.setattr(auth, "WRITES_PER_ADDRESS", 2)
    now = time.time()
    monkeypatch.setattr(auth.time, "time", lambda: now)
    allowed = 0
    for _ in range(12):  # two in every ten minutes
        now += auth.WRITE_WINDOW + 1
        allowed += [visitor.post("/api/notifications/read-all").status_code for _ in range(2)].count(200)
    assert allowed == 20


def test_parallel_requests_do_not_overfill_a_public_room(world, monkeypatch):  # noqa: F811
    teacher, visitor, *_ = world
    monkeypatch.setitem(sandbox.LIMITS, models.ForumPost, 3)
    lecture = teacher.post("/api/sessions/start", json={"course_id": invites.COURSE}).json()["session_id"]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda n: visitor.post(f"/api/sessions/{lecture}/forum",
                                                     json={"message": f"Question {n}"}).status_code, range(16)))
    assert codes.count(200) == 3 and codes.count(429) == 13


def test_sample_slides_are_added_after_a_failed_start(public_lecturer, monkeypatch):
    teacher, real, body = public_lecturer, media.save_deck, {"course_id": invites.COURSE}

    def broken(*_args):
        raise RuntimeError("no memory")
    monkeypatch.setattr(media, "save_deck", broken)
    with pytest.raises(RuntimeError):
        teacher.post("/api/sessions/start", json=body)
    monkeypatch.setattr(media, "save_deck", real)
    again = teacher.post("/api/sessions/start", json=body).json()
    assert again["already_active"]
    assert teacher.get(f"/api/sessions/{again['session_id']}/status").json()["slide_count"] > 0


def test_a_deleted_or_forgotten_lecture_closes_its_files_and_polls(public_lecturer, monkeypatch, db):
    teacher = public_lecturer
    told = []
    monkeypatch.setattr(hub, "publish", told.append)
    monkeypatch.setattr(sandbox, "KEPT_LECTURES", 1)

    def begin():
        return teacher.post("/api/sessions/start", json={"course_id": invites.COURSE}).json()["session_id"]
    first = begin()
    assert first in told  # screens that were already open see the slides
    folder = media.folder(first)
    assert folder.exists()
    lecture = db.get(models.Session, first)
    lecture.started_at -= sandbox.LONGEST_LECTURE * 2
    db.commit()
    told.clear()
    second = begin()
    assert second != first and first in told
    db.expire_all()
    assert db.get(models.Session, first) is None and not folder.exists()  # only one lecture is kept
    monkeypatch.setattr(sandbox, "KEPT_LECTURES", 5)
    poll = teacher.post(f"/api/sessions/{second}/polls", json={"question": "Ready?", "options": ["Yes", "No"]}).json()
    db.get(models.Session, second).started_at -= sandbox.LONGEST_LECTURE * 2
    db.commit()
    told.clear()
    begin()
    db.expire_all()
    assert second in told and not db.get(models.Session, second).is_active
    assert not db.get(models.Poll, poll["poll_id"]).is_active


def test_students_do_not_take_the_place_of_the_lecturer(monkeypatch):
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    monkeypatch.setattr(invites, "is_open", lambda _email: True)

    class FullRoom:
        clients = {hub.Client(None, "learner1", "student", str(n), "campus") for n in range(100)}
    monkeypatch.setattr(hub, "_rooms", {1: FullRoom})
    assert hub.crowded("campus", "student") and not hub.crowded("home", "student")
    assert not hub.crowded("campus", "lecturer") and not hub.crowded("campus", "projector")


def test_the_browser_never_mixes_two_versions(app):
    for path in ("/static/js/app.js", "/static/css/style.css", "/theme.css"):
        answer = app.get(path)
        assert answer.headers["cache-control"] == "no-cache"
    assert app.get("/static/js/app.js", headers={
        "if-none-match": app.get("/static/js/app.js").headers["etag"]}).status_code == 304
    for name in ("index", "projector", "mobile-photo"):
        page = (ROOT / "frontend" / f"{name}.html").read_text(encoding="utf-8")
        links = re.findall(r'"(/(?:static/(?:js|css)/[^"]+|theme\.css[^"]*))"', page)
        assert links and all(link.endswith("?v=12") for link in links)  # copies cached before this rule are not used


def test_packages_do_not_import_each_other_in_a_circle():
    needs = {}
    for file in (ROOT / "backend").rglob("*.py"):
        parts = file.relative_to(ROOT).with_suffix("").parts
        if len(parts) < 3:
            continue
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("backend."):
                needs.setdefault(parts[1], set()).add(node.module.split(".")[1])
    needs = {name: found - {name} for name, found in needs.items()}
    while free := [name for name in needs if not needs[name] & needs.keys()]:
        for name in free:
            del needs[name]
    assert not needs, f"These packages need each other: {needs}"
