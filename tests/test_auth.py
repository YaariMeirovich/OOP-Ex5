"""Sign-in: one-time codes, signed sessions, the CSV roster and email delivery (always a fake server)."""
import sys
import subprocess
import os
import smtplib
import time
from concurrent.futures import ThreadPoolExecutor

import jwt
import pytest
from fastapi.testclient import TestClient

from backend.accounts import auth, limits, roster
from backend.services import mail
import main
from backend.core import models
from conftest import COURSE, LECTURER, ROOT, STUDENT, STUDENT2

HEADER = "email,name,course_id,course_title,role\n"
UNKNOWN = "unknown@example.com"


def request_code(client, email=STUDENT):
    return client.post("/api/auth/request-otp", json={"email": email})


def verify(client, code, email=STUDENT):
    return client.post("/api/auth/verify-otp", json={"email": email, "code": code})


def wrong(code):
    return "00000001" if code == "00000000" else "00000000"


@pytest.fixture
def clock(monkeypatch):
    """clock(seconds) moves the time seen by auth.py and limits.py forward."""
    class Clock:
        offset = 0

        def time(self):
            return time.time() + self.offset

        def __call__(self, seconds):
            self.offset += seconds
    fake = Clock()
    monkeypatch.setattr(auth, "time", fake)
    monkeypatch.setattr(limits, "time", fake)
    return fake


# ---- One-time codes ----
def test_sign_in_and_single_use(app):
    assert app.get("/api/auth/me").status_code == 401
    code = request_code(app, " Student@Example.COM ").json()["demo_code"]
    response = verify(app, code, "STUDENT@example.com")
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"] and "SameSite=lax" in response.headers["set-cookie"]
    assert app.get("/api/auth/me").json() == {"email": STUDENT, "name": "Noa Student", "role": "student"}
    assert verify(app, code).status_code == 401


def test_one_code_a_minute(app, clock):
    first = request_code(app).json()["demo_code"]
    assert request_code(app).status_code == 429
    clock(auth.OTP_WAIT_SECONDS + 1)
    second = request_code(app).json()["demo_code"]
    if first != second:
        assert verify(app, first).status_code == 401  # only the newest code counts
    assert verify(app, second).status_code == 200


def test_unregistered_email_gets_the_same_answers(app):
    known, unknown = request_code(app), request_code(app, UNKNOWN)
    answer = known.json()
    answer.pop("demo_code")
    assert (known.status_code, answer) == (unknown.status_code, unknown.json())
    assert unknown.status_code == 200
    known, unknown = request_code(app), request_code(app, UNKNOWN)
    assert known.status_code == unknown.status_code == 429
    assert known.json() == unknown.json()
    known, unknown = verify(app, "00000000"), verify(app, "00000000", UNKNOWN)
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())


def test_five_wrong_guesses_cancel_the_code(app):
    code = request_code(app).json()["demo_code"]
    for _ in range(auth.OTP_ATTEMPTS):
        assert verify(app, wrong(code)).status_code == 401
    assert verify(app, code).status_code == 401


def test_code_expires(app, clock):
    code = request_code(app).json()["demo_code"]
    clock(auth.OTP_SECONDS)
    assert verify(app, code).status_code == 401


def test_code_belongs_to_one_email(app):
    code = request_code(app).json()["demo_code"]
    other = request_code(app, STUDENT2).json()["demo_code"]
    if code != other:
        assert verify(app, code, STUDENT2).status_code == 401


@pytest.mark.parametrize("code", ["12345", "1234567", "abcdef", ""])
def test_malformed_code_is_refused(app, code):
    assert verify(app, code).status_code == 422


def test_address_limit(app, monkeypatch):
    monkeypatch.setattr(auth, "ADDRESS_LIMIT", 2)
    assert [request_code(app, f"a{n}@example.com").status_code for n in range(3)] == [200, 200, 429]


def test_code_is_stored_only_as_a_digest(app, db):
    code = request_code(app).json()["demo_code"]
    assert code.encode() not in db.get(models.LoginChallenge, STUDENT).digest


def in_parallel(app, count, action):
    """Run action(client) in several browsers at the same moment."""
    def run(_):
        client = TestClient(main.app)
        client.portal = app.portal
        return action(client).status_code
    with ThreadPoolExecutor(count) as pool:
        return sorted(pool.map(run, range(count)))


def test_parallel_requests_redeem_a_code_once(app):
    code = request_code(app).json()["demo_code"]
    assert in_parallel(app, 6, lambda client: verify(client, code)) == [200] + [401] * 5


def test_one_of_two_requests_of_the_same_moment_gets_a_code(app):
    assert in_parallel(app, 6, request_code) == [200] + [429] * 5


def test_a_limit_holds_when_many_ask_at_once():
    """The threads of the server take turns anywhere, also between the question and the count."""
    events, often = limits.RecentEvents(), sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        with ThreadPoolExecutor(16) as pool:
            for turn in range(40):
                answers = list(pool.map(lambda _, turn=turn: events.count_and_check("x", str(turn), 10, 60), range(64)))
                assert answers.count(False) == 10
    finally:
        sys.setswitchinterval(often)


def test_old_events_are_forgotten_and_one_can_be_taken_back(monkeypatch, clock):
    monkeypatch.setattr(limits.RecentEvents, "MANY", 3)
    events = limits.RecentEvents()
    events.take_back("x", "never counted")
    assert [events.count_and_check("x", "a", 2, 60) for _ in range(3)] == [False, False, True]
    events.take_back("x", "a")
    assert not events.is_over("x", "a", 2, 60)
    clock(61)
    assert not events.is_over("x", "a", 1, 60)
    for name in "bcd":
        events.count_and_check("x", name, 1, 60)
    clock(limits.LONGEST_WINDOW)
    events.count_and_check("x", "e", 1, 60)
    assert [name for _, name in events._times] == ["e"]


def test_parallel_wrong_guesses_are_all_counted(app, db):
    code = request_code(app).json()["demo_code"]
    assert in_parallel(app, 8, lambda client: verify(client, wrong(code))) == [401] * 8
    assert db.get(models.LoginChallenge, STUDENT).attempts == auth.OTP_ATTEMPTS
    assert verify(app, code).status_code == 401


# ---- Session cookie ----
def test_logout_ends_the_session_on_the_server(student):
    copied = student.cookies["session"]
    assert student.post("/api/auth/logout").status_code == 200
    student.cookies.set("session", copied)
    assert student.get("/api/auth/me").status_code == 401


def test_logout_without_a_session_is_harmless(app):
    assert app.post("/api/auth/logout").status_code == 200


def test_forged_and_expired_tokens(app, student):
    claims = jwt.decode(student.cookies["session"], options={"verify_signature": False})
    no_id = {name: claims[name] for name in ("sub", "exp")}
    forged = {
        "garbage": "not-a-jwt",
        "wrong key": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "no signature": jwt.encode(claims, None, algorithm="none"),
        "expired": jwt.encode({**claims, "exp": int(time.time()) - 1}, auth.key(), algorithm="HS256"),
        "someone else's login": jwt.encode({**claims, "sub": LECTURER}, auth.key(), algorithm="HS256"),
        "unknown login": jwt.encode({**claims, "jti": "made-up"}, auth.key(), algorithm="HS256"),
        "no login id": jwt.encode(no_id, auth.key(), algorithm="HS256"),
    }
    for reason, token in forged.items():
        app.cookies.clear()
        app.cookies.set("session", token)
        assert app.get("/api/auth/me").status_code == 401, reason
    assert student.get("/api/auth/me").status_code == 200


def test_login_expires_on_the_server_too(student, clock):
    clock(auth.SESSION_SECONDS + 1)
    assert student.get("/api/auth/me").status_code == 401


def test_removed_user_loses_access(student, db):
    db.query(models.User).filter_by(email=STUDENT).delete()
    db.commit()
    assert student.get("/api/auth/me").status_code == 401


def test_secret_is_required_outside_the_demo(monkeypatch):
    monkeypatch.setenv("DEMO", "0")
    monkeypatch.setenv("JWT_SECRET", "too short")
    with pytest.raises(RuntimeError):
        auth.key()


# ---- Email delivery ----
class FakeSMTP:
    """Records what a real server would receive."""
    sent, steps, fail = [], [], False

    def __init__(self, host, port, timeout):
        self.steps.append((host, port))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context):
        self.steps.append("tls")

    def login(self, user, password):
        self.steps.append("login")

    def send_message(self, message):
        if self.fail:
            raise smtplib.SMTPServerDisconnected()
        self.sent.append(message)


@pytest.fixture
def smtp(app, monkeypatch):
    values = {"DEMO": "0", "SMTP_HOST": "smtp.test", "SMTP_USER": "user", "SMTP_PASSWORD": "pw",
              "SMTP_FROM": "noreply@example.com"}
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    FakeSMTP.sent, FakeSMTP.steps, FakeSMTP.fail = [], [], False
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    return FakeSMTP


def test_real_mode_emails_the_code_and_marks_the_cookie_secure(app, smtp):
    response = request_code(app)
    assert response.status_code == 200 and "demo_code" not in response.json()
    assert smtp.steps == [("smtp.test", 587), "tls", "login"]  # the password is sent only after TLS starts
    message, = smtp.sent
    assert message["To"] == STUDENT
    code = message.get_body(("plain",)).get_content().split("code is ")[1][:8]
    login = verify(app, code)
    assert login.status_code == 200 and "Secure" in login.headers["set-cookie"]


def test_real_mode_sends_nothing_to_an_unregistered_email(app, smtp):
    known, unknown = request_code(app), request_code(app, UNKNOWN)
    assert known.json() == unknown.json()
    assert [message["To"] for message in smtp.sent] == [STUDENT]


def test_failed_delivery_cancels_the_code(app, smtp, db, clock):
    smtp.fail = True
    assert request_code(app).status_code == 200
    assert db.get(models.LoginChallenge, STUDENT) is None
    smtp.fail = False
    clock(auth.OTP_WAIT_SECONDS + 1)
    assert request_code(app).status_code == 200
    assert len(smtp.sent) == 1


def test_real_mode_without_smtp_says_so(app, monkeypatch):
    monkeypatch.setenv("DEMO", "0")
    assert request_code(app).status_code == 503


# ---- CSV roster ----
def import_text(tmp_path, text):
    file = tmp_path / "roster.csv"
    file.write_text(text, encoding="utf-8-sig")
    return roster.import_csv(file)


def test_import_merges_and_can_be_repeated(app, db, tmp_path):
    text = (HEADER + "Prof@Example.com,פרופ כהן,NEW-1,מבוא,lecturer\n"
            f"{STUDENT},Noa Student,NEW-1,מבוא,student\n")
    assert import_text(tmp_path, text) == import_text(tmp_path, text) == 2
    assert db.query(models.User).filter_by(email="prof@example.com").one().name == "פרופ כהן"
    assert db.query(models.StudentCourse).filter_by(course_id="NEW-1").count() == 1
    assert db.query(models.StudentCourse).filter_by(course_id=COURSE).count() == 3  # the old course is untouched


@pytest.mark.parametrize("row", [
    "bad-email,Name,NEW-1,Title,student",
    "a@example.com,,NEW-1,Title,student",
    "a@example.com,Name,NEW-1,Title,admin",
    "a@example.com,Name,bad id!,Title,student",
    "a@example.com,Name,NEW-1,,student",
    "a@example.com,Name,NEW-1,Title",
    "a@example.com,Name,NEW-1,Title,student,extra",
    "a@example.com,Name,NEW-1,Another title,student",
    "second@example.com,Name,NEW-1,Title,lecturer",
    "prof@example.com,Prof,NEW-1,Title,lecturer",
    "a@example.com,Name,NEW-2,No lecturer,student",
    f"{STUDENT},Noa Student,NEW-3,Title,lecturer",
    f"{LECTURER},Dana Lecturer,NEW-1,Title,student",
    f"prof@example.com,Prof,{COURSE},Introduction to Computer Science,lecturer",
])
def test_one_bad_row_cancels_the_whole_import(app, db, tmp_path, row):
    before = [db.query(table).count() for table in (models.User, models.Course, models.StudentCourse)]
    with pytest.raises(ValueError):
        import_text(tmp_path, HEADER + "prof@example.com,Prof,NEW-1,Title,lecturer\n" + row + "\n")
    db.expire_all()
    assert [db.query(table).count() for table in (models.User, models.Course, models.StudentCourse)] == before


def test_wrong_header_is_refused(app, tmp_path):
    with pytest.raises(ValueError, match="header"):
        import_text(tmp_path, "email,name\na@example.com,A\n")


def test_roster_command(tmp_path):
    file = tmp_path / "roster.csv"
    file.write_text("email,name,course_id,course_title,role\nl@example.com,Lea,NEW-1,New course,lecturer\n", encoding="utf-8")
    done = subprocess.run([sys.executable, "manage.py", "roster", str(file)], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, "SMARTCLASS_DATA_DIR": str(tmp_path)})
    assert done.returncode == 0 and "Imported 1 enrollments" in done.stdout, done.stderr
