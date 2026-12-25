"""A public server on Railway: refused mistakes, a saved secret, email over HTTPS and private invite codes."""
import os
import subprocess
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.accounts import auth, limits, roster
from backend.services import mail
from backend.core import config, hub, invites, models
from backend.classroom import attendance, live
from backend.services import ai
import main
from backend.accounts import sandbox
from backend.classroom import media
from tools import serve
from conftest import COURSE, LECTURER, ROOT, STUDENT

TEACHER_CODE, LEARNER_CODE = "teacher-code-for-tests-only", "learner-code-for-tests-only"
LEARNERS = [f"learner{n}" for n in range(1, 6)]


@pytest.fixture
def site(app, monkeypatch):
    """The application as a public site with invite codes, reached over HTTPS."""
    for name, value in {"DEMO": "0", "RAILWAY_PROJECT_ID": "test", "RAILWAY_PUBLIC_DOMAIN": "class.up.railway.app",
                        "INSTRUCTOR_INVITE_CODE": TEACHER_CODE, "LEARNER_INVITE_CODE": LEARNER_CODE}.items():
        monkeypatch.setenv(name, value)
    auth.init()

    def browser():
        client = TestClient(main.app, base_url="https://class.up.railway.app")
        client.portal = app.portal
        return client
    return browser


def enter(client, account, code, **headers):
    return client.post("/api/auth/invite", json={"account": account, "code": code}, headers=headers)


# ---- Start ----
def start(tmp_path, code="import main", **env):
    clean = {name: value for name, value in os.environ.items() if name not in ("DEMO", "JWT_SECRET", "DEMO_USE_SERVICES")}
    return subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                          env={**clean, "SMARTCLASS_DATA_DIR": str(tmp_path), "RAILWAY_PROJECT_ID": "test",
                               "RAILWAY_VOLUME_MOUNT_PATH": str(tmp_path), **env})


def test_railway_refuses_the_demo_and_a_missing_volume(tmp_path):
    demo = start(tmp_path, DEMO="1")
    assert demo.returncode == 1 and "DEMO=1" in demo.stderr and "Traceback" not in demo.stderr
    for mount in ("", str(tmp_path / "elsewhere")):
        lost = start(tmp_path, RAILWAY_VOLUME_MOUNT_PATH=mount)
        assert lost.returncode == 1 and "volume" in lost.stderr
    assert not (tmp_path / "real").exists()
    assert start(tmp_path).returncode == 0


def test_secret_is_created_once_and_survives_a_restart(tmp_path):
    show = "import hashlib; from backend.accounts import auth; print(hashlib.sha256(auth.key()).hexdigest())"
    first, second = start(tmp_path, show), start(tmp_path, show)
    assert first.returncode == 0 and first.stdout == second.stdout
    secret = (tmp_path / "jwt_secret").read_text()
    assert len(secret) >= 32 and secret not in first.stdout + first.stderr
    assert start(tmp_path, show, JWT_SECRET="x" * 40).stdout != first.stdout
    assert "at least 32" in start(tmp_path, show, JWT_SECRET="short").stderr  # a bad value is not silently replaced
    (tmp_path / "jwt_secret").write_text("")
    assert "damaged" in start(tmp_path, show).stderr


def test_port_comes_from_the_hosting_service(monkeypatch):
    monkeypatch.delenv("PORT", raising=False)
    assert serve.command()[-3:] == ["8000", "--workers", "1"]
    monkeypatch.setenv("PORT", "4321")
    assert serve.command()[-3:] == ["4321", "--workers", "1"]
    monkeypatch.setenv("PORT", "80; rm")
    with pytest.raises(SystemExit):
        serve.command()


# ---- Address ----
def test_qr_and_websocket_use_the_public_domain(site, monkeypatch):
    teacher, learner = site(), site()
    assert enter(teacher, "instructor", TEACHER_CODE).status_code == 200
    assert enter(learner, "learner1", LEARNER_CODE).status_code == 200
    lecture = teacher.post("/api/sessions/start", json={"course_id": invites.COURSE}).json()["session_id"]
    qr = teacher.get(f"/api/sessions/{lecture}/qr").json()
    assert qr["qr_text"].startswith("https://class.up.railway.app/#checkin=")
    monkeypatch.setenv("PUBLIC_URL", "https://own.example/")
    assert config.public_url() == "https://own.example"

    class Socket:
        def __init__(self, origin):
            self.headers = {"origin": origin, "host": "10.0.0.1:8000"}
    monkeypatch.delenv("PUBLIC_URL")
    assert live.same_origin(Socket("https://class.up.railway.app"))
    assert not live.same_origin(Socket("https://evil.example"))
    assert teacher.post("/api/auth/logout", headers={"origin": "https://evil.example"}).status_code == 403
    assert attendance.config is config


# ---- Invite codes ----
def test_invite_opens_only_its_own_fictional_accounts(site, db):
    client = site()
    assert client.get("/api/health").json()["invites"] is True
    assert client.get("/api/auth/invite").json() == {"open": [], "code": ["instructor", *LEARNERS]}
    for account, code in (("instructor", LEARNER_CODE), ("learner1", TEACHER_CODE), ("learner6", LEARNER_CODE),
                          (STUDENT, LEARNER_CODE), ("instructor", "קוד שגוי")):
        assert enter(client, account, code).status_code in (401, 422)
    assert client.get("/api/auth/me").status_code == 401
    answer = enter(client, "learner2", LEARNER_CODE)
    assert answer.json() == {"email": "learner2" + invites.DOMAIN, "name": "חשבון סטודנט 2", "role": "student"}
    assert "Secure" in answer.headers["set-cookie"] and "HttpOnly" in answer.headers["set-cookie"]
    assert LEARNER_CODE not in answer.text + str(answer.headers)
    assert [c["course_id"] for c in client.get("/api/courses").json()] == [invites.COURSE]


def test_wrong_invites_are_throttled_per_visitor(site):
    guesser, other = site(), site()
    for _ in range(auth.INVITE_FAILURES):
        assert enter(guesser, "instructor", "wrong", **{"x-real-ip": "203.0.113.5"}).status_code == 401
    assert enter(guesser, "instructor", TEACHER_CODE, **{"x-real-ip": "203.0.113.5"}).status_code == 429
    assert enter(other, "instructor", TEACHER_CODE, **{"x-real-ip": "203.0.113.6"}).status_code == 200


def test_changing_or_removing_a_code_ends_its_sign_ins(site, monkeypatch):
    client = site()
    enter(client, "learner1", LEARNER_CODE)
    assert client.get("/api/auth/me").status_code == 200
    monkeypatch.setenv("LEARNER_INVITE_CODE", "another-code-for-tests-only")
    assert client.get("/api/auth/me").status_code == 401
    monkeypatch.delenv("LEARNER_INVITE_CODE")
    assert client.get("/api/auth/me").status_code == 401
    assert enter(client, "learner1", "").status_code == 401
    assert enter(client, "learner1", LEARNER_CODE).status_code == 401


def test_restart_keeps_what_the_test_lecturer_changed(site, db):
    teacher = site()
    enter(teacher, "instructor", TEACHER_CODE)
    teacher.patch(f"/api/courses/{invites.COURSE}", json={"title": "My title"})
    auth.init()
    assert db.query(models.Course).filter_by(course_id=invites.COURSE).one().title == "My title"
    assert db.query(models.User).filter(models.User.email.endswith(invites.DOMAIN)).count() == 6


def test_weak_or_equal_codes_stop_the_server_without_showing_them(site, monkeypatch):
    monkeypatch.setenv("LEARNER_INVITE_CODE", "short-code")
    with pytest.raises(RuntimeError) as error:
        auth.init()
    assert "short-code" not in str(error.value)
    monkeypatch.setenv("LEARNER_INVITE_CODE", TEACHER_CODE)
    with pytest.raises(RuntimeError):
        auth.init()


def test_without_codes_and_in_a_demo_there_is_no_invite(app, monkeypatch):
    monkeypatch.setenv("INSTRUCTOR_INVITE_CODE", TEACHER_CODE)  # DEMO=1 in the tests
    assert app.get("/api/auth/invite").json() == {"open": [], "code": []} and enter(app, "instructor", TEACHER_CODE).status_code == 404


# ---- Email over HTTPS ----
@pytest.fixture
def resend(site, monkeypatch):
    sent = []

    def post(url, **request):
        sent.append((url, request))
        return httpx.Response(post.status, request=httpx.Request("POST", url))
    post.status = 200
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setenv("EMAIL_FROM", "SmartClass <codes@example.com>")
    monkeypatch.setattr(mail.httpx, "post", post)
    return post, sent


def test_code_is_sent_over_https_and_signs_in(site, resend):
    client = site()
    answer = client.post("/api/auth/request-otp", json={"email": STUDENT})
    assert answer.status_code == 200 and "demo_code" not in answer.json()
    (url, request), = resend[1]
    assert url == "https://api.resend.com/emails" and request["headers"] == {"Authorization": "Bearer test-key"}
    assert request["json"]["to"] == [STUDENT]
    code = request["json"]["text"].split("code is ")[1][:8]
    assert code not in answer.text
    assert client.post("/api/auth/verify-otp", json={"email": STUDENT, "code": code}).status_code == 200


def test_refused_email_cancels_the_code_and_logs_no_secret(site, resend, db, caplog):
    resend[0].status = 403
    assert site().post("/api/auth/request-otp", json={"email": STUDENT}).status_code == 200
    assert db.get(models.LoginChallenge, STUDENT) is None
    assert "403" in caplog.text and "test-key" not in caplog.text and STUDENT not in caplog.text


def test_no_email_is_sent_to_a_fictional_account(site, resend):
    assert site().post("/api/auth/request-otp", json={"email": invites.INSTRUCTOR}).status_code == 200
    assert resend[1] == []


@pytest.fixture
def brevo(site, resend, monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "brevo-key")
    return resend


def test_brevo_sends_the_code_and_is_used_first(site, brevo):
    assert site().post("/api/auth/request-otp", json={"email": STUDENT}).status_code == 200
    (url, request), = brevo[1]
    assert url == "https://api.brevo.com/v3/smtp/email" and request["headers"] == {"api-key": "brevo-key"}
    body = request["json"]
    assert body["sender"] == {"name": "SmartClass", "email": "codes@example.com"} and body["to"] == [{"email": STUDENT}]
    assert "code is " in body["textContent"]


def test_a_key_without_a_valid_sender_is_not_ready(site, monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "brevo-key")
    assert not mail.ready()
    monkeypatch.setenv("EMAIL_FROM", "not an address")
    assert not mail.ready()


# ---- Public test learners: a closed sandbox ----
@pytest.fixture
def world(site, monkeypatch):
    """(test lecturer, public test student, real lecturer, real student), all signed in."""
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    monkeypatch.setenv("PUBLIC_TEST_INSTRUCTOR", "0")  # this lecturer has a private code
    teacher, visitor = site(), site()
    assert enter(teacher, "instructor", TEACHER_CODE).status_code == 200
    assert visitor.post("/api/auth/invite", json={"account": "learner1"}).status_code == 200
    monkeypatch.setenv("DEMO", "1")
    real = []
    for email in (LECTURER, STUDENT):
        client = site()
        code = client.post("/api/auth/request-otp", json={"email": email}).json()["demo_code"]
        client.post("/api/auth/verify-otp", json={"email": email, "code": code})
        real.append(client)
    monkeypatch.setenv("DEMO", "0")
    return teacher, visitor, *real


def test_visitor_opens_only_a_learner_without_a_code(site, monkeypatch):
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    monkeypatch.setenv("PUBLIC_TEST_INSTRUCTOR", "0")  # this lecturer has a private code
    client = site()
    assert client.get("/api/auth/invite").json() == {"open": LEARNERS, "code": ["instructor"]}
    for account in ("instructor", "learner6", STUDENT):
        assert client.post("/api/auth/invite", json={"account": account}).status_code in (401, 422)
    assert client.post("/api/auth/invite", json={"account": "learner1"}).json()["role"] == "student"
    monkeypatch.delenv("PUBLIC_TEST_LEARNERS")
    assert client.get("/api/auth/me").status_code == 401  # switching it off ends the visits
    monkeypatch.delenv("LEARNER_INVITE_CODE")
    assert client.post("/api/auth/invite", json={"account": "learner1"}).status_code == 401


def test_sandbox_and_real_courses_never_meet(world, db):
    teacher, visitor, lecturer, student = world
    for client, course in ((visitor, COURSE), (student, invites.COURSE)):
        answer = client.post("/api/courses/join", json={"course_id": course})
        unknown = client.post("/api/courses/join", json={"course_id": "CRS-000000"})
        assert (answer.status_code, answer.json()) == (unknown.status_code, unknown.json()) == (404, unknown.json())
    # The same answer for a real person and an unknown one: the test lecturer learns nothing about who is registered.
    known, unknown = (teacher.post(f"/api/courses/{invites.COURSE}/students", json={"emails": [email]})
                      for email in (STUDENT, "nobody@example.com"))
    assert known.json() == {**unknown.json(), "refused": [STUDENT]} and unknown.json()["refused"] == ["nobody@example.com"]
    assert lecturer.post(f"/api/courses/{COURSE}/students", json={"emails": [invites.LEARNERS[0]]}).json()["refused"] == [invites.LEARNERS[0]]
    assert db.query(models.JoinRequest).count() == 0
    assert visitor.post("/api/courses", json={"title": "Mine"}).status_code == 403


def test_a_wrong_row_in_the_database_still_opens_nothing(world, db):
    _, visitor, lecturer, student = world
    lecture = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    db.add(models.StudentCourse(student_email=invites.LEARNERS[0], course_id=COURSE))
    db.add(models.StudentCourse(student_email=STUDENT, course_id=invites.COURSE))
    db.commit()
    assert visitor.get(f"/api/courses/{COURSE}").status_code == 403
    assert visitor.get(f"/api/sessions/{lecture}/live-state").status_code == 403
    assert student.get(f"/api/courses/{invites.COURSE}").status_code == 403
    with visitor.websocket_connect(f"wss://class.up.railway.app/ws/sessions/{lecture}") as socket:
        assert socket.receive()["code"] == 4403


def test_roster_cannot_touch_the_sandbox(site, tmp_path):
    file = tmp_path / "roster.csv"
    header = "email,name,course_id,course_title,role\n"
    for row in (f"{invites.LEARNERS[0]},Name,{COURSE},Introduction to Computer Science,student",
                f"new@example.com,New,{invites.COURSE},x,student"):
        file.write_text(header + row + "\n", encoding="utf-8")
        with pytest.raises(ValueError):
            roster.import_csv(file)


def test_sandbox_never_uploads_publicly_or_uses_paid_services(world, monkeypatch):
    teacher, visitor, *_ = world
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(media, "zoom_ready", lambda: True)
    lecture = teacher.post("/api/sessions/start", json={"course_id": invites.COURSE}).json()["session_id"]
    assignment = teacher.post(f"/api/courses/{invites.COURSE}/assignments",
                              data={"title": "T", "description": "D", "due_date": "2030-01-01"})
    assert assignment.status_code == 200
    number = visitor.get(f"/api/courses/{invites.COURSE}/assignments").json()[0]["id"]
    sent = visitor.post(f"/api/assignments/{number}/submissions", files={"files": ("a.txt", b"x", "text/plain")})
    assert sent.status_code == 403 and sandbox.REFUSED in sent.text
    for path in (f"/api/sessions/{lecture}/zoom", f"/api/sessions/{lecture}/summarize-video",
                 f"/api/sessions/{lecture}/photos"):
        answer = teacher.post(path)
        assert answer.status_code == 403 and "AI or Zoom" in answer.text, path


def test_public_writes_and_screens_are_limited(world, monkeypatch):
    teacher, visitor, *_ = world
    lecture = teacher.post("/api/sessions/start", json={"course_id": invites.COURSE}).json()["session_id"]
    monkeypatch.setattr(auth, "WRITES_PER_ADDRESS", 3)
    codes = [visitor.post("/api/notifications/read-all").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert visitor.get("/api/courses").status_code == 200  # reading and the lecturer are not affected
    assert teacher.post("/api/notifications/read-all").status_code == 200
    monkeypatch.setattr(hub, "PUBLIC_SCREENS", {"student": (9, 1), "staff": (9, 1)})
    with visitor.websocket_connect(f"wss://class.up.railway.app/ws/sessions/{lecture}") as first:
        assert first.receive_json()["type"] == "me" and first.receive_json()["type"] == "state"
        with visitor.websocket_connect(f"wss://class.up.railway.app/ws/sessions/{lecture}") as second:
            assert second.receive()["code"] == 1013
        with teacher.websocket_connect(f"wss://class.up.railway.app/ws/sessions/{lecture}") as third:
            assert third.receive_json()["type"] == "me"


# ---- Open sign-up ----
NEW = "new.person@example.com"


def ask(client, email=NEW):
    return client.post("/api/auth/request-otp", json={"email": email})


def last_code(sent):
    return sent[1][-1][1]["json"]["textContent"].split("code is ")[1][:8]


def test_unknown_email_gets_nothing_unless_sign_up_is_open(site, brevo, db):
    assert ask(site()).status_code == 200
    assert brevo[1] == [] and db.get(models.LoginChallenge, NEW) is None
    assert site().get("/api/health").json()["signup"] is False


def test_sign_up_creates_a_student_only_after_the_right_code(site, brevo, db, monkeypatch):
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    client = site()
    assert client.get("/api/health").json()["signup"] is True
    known, unknown = ask(client, STUDENT), ask(client)
    assert known.json() == unknown.json()  # the answer does not tell who is registered
    code = last_code(brevo)
    assert code not in unknown.text and db.query(models.User).filter_by(email=NEW).first() is None
    wrong = "00000001" if code == "00000000" else "00000000"
    assert client.post("/api/auth/verify-otp", json={"email": NEW, "code": wrong}).status_code == 401
    assert db.query(models.User).filter_by(email=NEW).first() is None
    answer = client.post("/api/auth/verify-otp", json={"email": NEW, "code": code, "name": " New \u202e  Person ",
                                                       "role": "lecturer"})
    assert answer.json() == {"email": NEW, "name": "New Person", "role": "student"}
    assert client.get("/api/courses").json() == []
    assert client.post("/api/courses", json={"title": "Mine"}).status_code == 403
    assert client.get(f"/api/courses/{COURSE}").status_code == 403
    assert client.post("/api/courses/join", json={"course_id": COURSE}).json()["status"] == "requested"
    assert client.get("/api/courses").json() == []  # the lecturer still decides


def test_sign_up_never_renames_a_registered_person(site, brevo, monkeypatch):
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    client = site()
    ask(client, STUDENT)
    answer = client.post("/api/auth/verify-otp", json={"email": STUDENT, "code": last_code(brevo), "name": "Other"})
    assert answer.json()["name"] == "Noa Student"


def test_closing_sign_up_stops_a_code_that_was_already_sent(site, brevo, monkeypatch):
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    client = site()
    ask(client)
    monkeypatch.delenv("OPEN_STUDENT_SIGNUP")
    assert client.post("/api/auth/verify-otp", json={"email": NEW, "code": last_code(brevo)}).status_code == 401


def test_daily_quota_is_stored_and_keeps_half_for_registered_people(site, brevo, db, monkeypatch):
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    monkeypatch.setenv("EMAIL_DAILY_LIMIT", "4")
    client = site()
    assert [ask(client, f"new{n}@example.com").status_code for n in range(3)] == [200, 200, 200]
    assert len(brevo[1]) == 2  # half of 4; the third got the usual answer and no email
    limits._recent.clear()  # like a restart: the count is in the database
    assert ask(client, STUDENT).status_code == ask(client, LECTURER).status_code == 200
    assert len(brevo[1]) == 4
    known, unknown = ask(client, "student2@example.com"), ask(client, "new9@example.com")
    assert known.status_code == unknown.status_code == 503 and known.json() == unknown.json()
    assert len(brevo[1]) == 4
    count, = db.query(models.MailCount).all()
    assert (count.sent, count.to_new) == (4, 2)
    monkeypatch.setenv("EMAIL_DAILY_LIMIT", "many")
    with pytest.raises(RuntimeError):
        auth.init()


def test_sign_up_is_limited_per_address_and_per_email(site, brevo, monkeypatch):
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    monkeypatch.setattr(auth, "NEW_PER_ADDRESS", 2)
    client = site()
    for n in range(4):
        ask(client, f"new{n}@example.com")
    ask(client, "someone@place.example")
    assert len(brevo[1]) == 2
    monkeypatch.setattr(auth, "CODES_PER_DAY", 1)
    monkeypatch.setattr(auth, "OTP_WAIT_SECONDS", 0)
    for email in (LECTURER, "nobody@example.com"):  # registered or not: the same answers
        assert [ask(client, email).status_code for _ in range(2)] == [200, 429]
