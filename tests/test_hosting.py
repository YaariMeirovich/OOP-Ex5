"""A public server on Railway: refused mistakes, a saved secret, email over HTTPS and private invite codes."""
import os
import subprocess
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

import attendance
import auth
import config
import invites
import live
import main
import models
import serve
from conftest import ROOT, STUDENT

TEACHER_CODE, LEARNER_CODE = "teacher-code-for-tests-only", "learner-code-for-tests-only"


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
    show = "import auth, hashlib; print(hashlib.sha256(auth.key()).hexdigest())"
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
    assert client.get("/api/auth/invite").json() == ["instructor"] + [f"learner{n}" for n in range(1, 6)]
    for account, code in (("instructor", LEARNER_CODE), ("learner1", TEACHER_CODE), ("learner6", LEARNER_CODE),
                          (STUDENT, LEARNER_CODE), ("instructor", "קוד שגוי")):
        assert enter(client, account, code).status_code in (401, 422)
    assert client.get("/api/auth/me").status_code == 401
    answer = enter(client, "learner2", LEARNER_CODE)
    assert answer.json() == {"email": "learner2" + invites.DOMAIN, "name": "Test Learner 2", "role": "student"}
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
    assert enter(client, "learner1", "").status_code == 422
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
    assert app.get("/api/auth/invite").json() == [] and enter(app, "instructor", TEACHER_CODE).status_code == 404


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
    monkeypatch.setattr(auth.httpx, "post", post)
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
