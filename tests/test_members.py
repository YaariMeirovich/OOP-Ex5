"""institution/*.csv: preview, apply, switching off and on, and the same over HTTPS."""
import os
import subprocess
import sys

import pytest

from backend.accounts import auth, limits, members, sync
from backend.services import mail
from backend.core import access, invites, models
from conftest import COURSE, LECTURER, OUTSIDER, ROOT, STUDENT, STUDENT2
from waiting import a_minute_later

KEY = "sync-key-for-tests-only-0123456789abcdef"


def lists(students=(), lecturers=()):
    return {"student": [[email, email.split("@")[0]] for email in students],
            "lecturer": [[email, email.split("@")[0]] for email in lecturers]}


def update(db, *args, **more):
    data = lists(*args)
    return members.apply(db, data, members.compare(db, data)["digest"], **more)


def test_preview_changes_nothing_and_apply_adds(app, db):
    data = lists(["New.One@Example.com"], ["prof@example.com"])
    changes = members.compare(db, data)
    assert [row[0] for row in changes["add"]] == ["new.one@example.com", "prof@example.com"]
    assert db.query(models.Member).count() == 0 and not db.query(models.User).filter_by(email="prof@example.com").first()
    members.apply(db, data, changes["digest"])
    assert db.query(models.User).filter_by(email="prof@example.com").one().role == "lecturer"
    assert db.query(models.StudentCourse).filter_by(student_email="new.one@example.com").count() == 0
    again = members.compare(db, data)
    assert not any(again[kind] for kind in ("add", "adopt", "rename", "activate", "deactivate"))


def test_removed_person_is_switched_off_and_keeps_history(app, db, student, lecturer, lecture):
    student.post(f"/api/sessions/{lecture}/forum", json={"message": "My question"})
    update(db, [STUDENT, STUDENT2])
    assert student.get("/api/auth/me").status_code == 200
    update(db, [STUDENT2])
    assert student.get("/api/auth/me").status_code == 401
    a_minute_later()
    assert "demo_code" not in app.post("/api/auth/request-otp", json={"email": STUDENT}).json()
    assert lecturer.post(f"/api/courses/{COURSE}/students", json={"emails": [STUDENT]}).json()["refused"] == [{"email": STUDENT, "reason": "blocked"}]
    db.expire_all()
    assert db.query(models.User).filter_by(email=STUDENT).count() == 1
    assert db.query(models.StudentCourse).filter_by(student_email=STUDENT).count() == 1
    assert lecturer.get(f"/api/sessions/{lecture}/forum").json()[0]["message"] == "My question"
    changes = update(db, [STUDENT, STUDENT2])
    assert [row[0] for row in changes["activate"]] == [STUDENT]
    a_minute_later()
    assert "demo_code" in app.post("/api/auth/request-otp", json={"email": STUDENT}).json()


def test_a_code_sent_before_the_removal_does_not_work(app, db):
    update(db, [STUDENT, STUDENT2])
    code = app.post("/api/auth/request-otp", json={"email": STUDENT}).json()["demo_code"]
    update(db, [STUDENT2])
    assert app.post("/api/auth/verify-otp", json={"email": STUDENT, "code": code}).status_code == 401


def test_sign_up_does_not_bring_a_removed_person_back(app, db, monkeypatch):
    update(db, [STUDENT, STUDENT2])
    update(db, [STUDENT2])
    monkeypatch.setenv("DEMO", "0")
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    monkeypatch.setattr(mail, "ready", lambda: True)
    sent = []
    monkeypatch.setattr(auth, "deliver", lambda *args: sent.append(args))
    assert app.post("/api/auth/request-otp", json={"email": STUDENT}).status_code == 200
    assert sent == []


def test_other_people_are_never_touched(app, db):
    before = {u.email: (u.name, u.role) for u in db.query(models.User)}
    update(db, ["new@example.com"])
    update(db, ["other@example.com"], allow_many=True)
    after = {u.email: (u.name, u.role) for u in db.query(models.User)}
    assert before.items() <= after.items() and OUTSIDER in after and not access.blocked(db, OUTSIDER)


def test_large_removal_needs_a_decision(app, db):
    everybody = [f"s{n}@example.com" for n in range(10)]
    update(db, everybody)
    for left in ([], everybody[:4]):
        with pytest.raises(members.ListError, match="allow-many"):
            update(db, left)
    assert db.query(models.Member).filter_by(active=True).count() == 10
    update(db, everybody[:7])
    update(db, [], allow_many=True)
    assert db.query(models.Member).filter_by(active=True).count() == 0


def test_apply_does_only_what_the_preview_showed(app, db):
    data = lists(["new@example.com"])
    digest = members.compare(db, data)["digest"]
    db.add(models.User(email="new@example.com", name="Signed Up", role="student"))
    db.commit()
    with pytest.raises(members.ListError, match="changed after the preview"):
        members.apply(db, data, digest)


@pytest.mark.parametrize(("data", "words"), [
    (lists(["not-an-email"]), "not an email"),
    (lists(["a@example.com", "A@example.com"]), "twice"),
    (lists(["a@example.com"], ["a@example.com"]), "both files"),
    (lists([invites.LEARNERS[0]]), "test account"),
    (lists([LECTURER]), "keeps its role"),
    ({"student": [["a@example.com", " "]], "lecturer": []}, "name"),
    ({"student": [["a@example.com", "x\u202ey"]], "lecturer": []}, "name")])
def test_a_mistake_cancels_everything(app, db, data, words):
    data["student"].append(["fine@example.com", "Fine"])
    with pytest.raises(members.ListError, match=words):
        members.compare(db, data)


def test_files_are_checked_before_anything_else(tmp_path):
    with pytest.raises(members.ListError, match="does not exist"):
        members.read_file(tmp_path / "students.csv")
    for content, words in (("mail,name\n".encode(), "first line"), ("email;name\n".encode(), "first line"), (b"", "first line"),
                           ("email,name\na@example.com,Cohen, Noa\n".encode(), "two columns"),
                           ("email,name\na@example.com,נועה\n".encode("cp1255"), "UTF-8")):
        (tmp_path / "students.csv").write_bytes(content)
        with pytest.raises(members.ListError, match=words):
            members.read_file(tmp_path / "students.csv")
    (tmp_path / "students.csv").write_text('email,name\n\n a@example.com ,"Cohen, נועה"\n', encoding="utf-8-sig")
    assert members.read_file(tmp_path / "students.csv") == [[" a@example.com ", "Cohen, נועה"]]


def test_examples_are_valid_and_real_files_are_ignored():
    folder = ROOT / "institution"
    people = members.clean({"lecturer": members.read_file(folder / "lecturers.example.csv"),
                            "student": members.read_file(folder / "students.example.csv")})
    assert len(people) == 3
    ignored = subprocess.run(["git", "check-ignore", "institution/students.csv", "institution/lecturers.csv",
                              "institution/students.example.csv"], cwd=ROOT, capture_output=True, text=True)
    if ignored.returncode != 128:  # 128: not a git checkout
        assert ignored.stdout.split() == ["institution/students.csv", "institution/lecturers.csv"]
    assert "institution" in (ROOT / ".dockerignore").read_text().split()


# ---- Over HTTPS ----
def push(client, students, key=KEY, **more):
    return client.post("/api/institution/members", headers={"Authorization": f"Bearer {key}"},
                       json={"students": lists(students)["student"], "lecturers": [], **more})


@pytest.fixture
def server(app, student, student2, monkeypatch):
    monkeypatch.setenv("DEMO", "0")
    monkeypatch.setenv("MEMBERS_SYNC_KEY", KEY)
    return app


def test_sync_previews_applies_and_signs_out(server, student, db):
    changes = push(server, [STUDENT, STUDENT2]).json()
    assert len(changes["adopt"]) == 2 and db.query(models.Member).count() == 0
    assert push(server, [STUDENT, STUDENT2], apply=True, digest="old").status_code == 409
    assert push(server, [STUDENT, STUDENT2], apply=True, digest=changes["digest"]).status_code == 200
    assert student.get("/api/auth/me").status_code == 200
    changes = push(server, [STUDENT2]).json()
    push(server, [STUDENT2], apply=True, digest=changes["digest"])
    assert student.get("/api/auth/me").status_code == 401


def test_sync_closes_an_open_lecture_screen(app, student, lecture, monkeypatch):
    monkeypatch.setenv("MEMBERS_SYNC_KEY", KEY)
    monkeypatch.setattr(sync, "key", lambda: KEY)  # DEMO=1 in the tests
    with student.websocket_connect(f"/ws/sessions/{lecture}") as screen:
        assert screen.receive_json()["type"] == "me"
        for people in ([STUDENT, STUDENT2], [STUDENT2]):
            digest = push(app, people).json()["digest"]
            assert push(app, people, apply=True, digest=digest).status_code == 200
        while (message := screen.receive())["type"] != "websocket.close":
            pass
        assert message["code"] == 4403


def test_sync_is_closed_without_a_key_and_throttles_wrong_ones(server, monkeypatch):
    assert push(server, [], key="wrong").status_code == 401
    assert push(server, [], key="").status_code == 401
    for _ in range(sync.FAILURES):
        last = push(server, [], key="wrong").status_code
    assert last == 429 and push(server, []).status_code == 429
    limits.events.clear()
    assert push(server, []).status_code == 200
    monkeypatch.delenv("MEMBERS_SYNC_KEY")
    assert push(server, []).status_code == 404
    monkeypatch.setenv("MEMBERS_SYNC_KEY", KEY)
    monkeypatch.setenv("DEMO", "1")
    assert push(server, []).status_code == 404
    monkeypatch.setenv("DEMO", "0")
    monkeypatch.setenv("MEMBERS_SYNC_KEY", "short")
    with pytest.raises(RuntimeError):
        sync.check()


# ---- The command ----
def test_command_on_this_computer(tmp_path):
    """manage.py members, with a copy of the project's folder setting so that no real file is opened."""
    start = ("import sys; from pathlib import Path; from backend.accounts import members; "
             "members.FOLDER = Path(sys.argv.pop(1)); from tools import members as tool; tool.main()")

    def run(*args, answer=""):
        env = {**os.environ, "SMARTCLASS_DATA_DIR": str(tmp_path / "data"), "PYTHONIOENCODING": "utf-8"}
        return subprocess.run([sys.executable, "-c", start, str(tmp_path / "institution"), *args], cwd=ROOT, env=env,
                              input=answer, capture_output=True, text=True, encoding="utf-8")
    assert run("init").stdout.count("Created") == 2 and run("init").stdout.count("Kept") == 2
    file = tmp_path / "institution" / "students.csv"
    file.write_text("email,name\nnoa@example.com,נועה\n", encoding="utf-8-sig")
    assert "noa@example.com" in run("preview").stdout
    assert "Nothing was changed" in run("apply", answer="no\n").stderr
    assert "Done" in run("apply", answer="yes\n").stdout
    assert "Nothing to change" in run("preview").stdout
    assert "https" in run("preview", "--site", "http://school.example").stderr
