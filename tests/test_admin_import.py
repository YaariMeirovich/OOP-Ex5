"""People from a CSV file into an institution: the preview, the import itself, and the exported file."""
import csv
import io

import pytest

from admin_tools import ADMIN, LEARNER, PROF, can_sign_in, find, institution, person
from backend.admin import transfer, users
from backend.core import models
from conftest import STUDENT

FILE = "email,role,name\nnew@uni.example.org,student,נועה לוי\nprof@uni.example.org,lecturer,Dana Cohen\n"


def send(admin, step, content, place, **more):
    content = content.encode() if isinstance(content, str) else content
    return admin.post(f"/api/admin/import/{step}", data={"institution_id": place, **more}, files={"file": ("list.csv", content, "text/csv")})


def results(admin, content, place):
    answer = send(admin, "preview", content, place)
    assert answer.status_code == 200, answer.text
    return [row["result"] for row in answer.json()["rows"]]


@pytest.fixture
def place(admin):
    return institution(admin)


def test_preview_changes_nothing_and_confirm_adds(app, admin, db, place):
    count = db.query(models.User).count()
    seen = send(admin, "preview", FILE, place).json()
    assert seen["new"] == 2 and seen["institution"]["name"] == "Ariel University"
    assert seen["rows"][0] == {"line": 2, "email": "new@uni.example.org", "name": "נועה לוי", "role": "student", "result": "new"}
    db.expire_all()
    assert db.query(models.User).count() == count and not can_sign_in(app, PROF)
    assert send(admin, "confirm", FILE, place, digest=seen["digest"]).json() == {"added": 2}
    assert can_sign_in(app, PROF) and can_sign_in(app, "new@uni.example.org")
    assert find(admin, "new@uni.example.org")["name"] == "נועה לוי"
    assert find(admin, PROF)["role"] == "lecturer" and find(admin, PROF)["institution"]["id"] == place
    line = admin.get("/api/admin/activity").json()["items"][0]
    assert (line["action"], line["detail"]) == ("csv_imported", "2")
    assert results(admin, FILE, place) == ["exists", "exists"]
    assert send(admin, "confirm", FILE, place, digest=send(admin, "preview", FILE, place).json()["digest"]).status_code == 422


@pytest.mark.parametrize("content", [
    "\ufeff" + FILE, FILE.replace("\n", "\r\n"), FILE.replace(",", ";"), FILE.replace(",", "\t"), FILE.encode("cp1255"),
    "\n\n" + FILE + "\n\n", FILE.replace("email,role,name", " Email , ROLE ,Name"),
    "name,notes,email,role\nנועה,x,new@uni.example.org,סטודנטית\nDana,,PROF@uni.example.org ,מרצה\n",
    "email,role,name,,\nnew@uni.example.org,student,N,,\nprof@uni.example.org,Lecturer,D,,\n",
    'email,role,name\nnew@uni.example.org,student,"Levi, Noa"\nprof@uni.example.org,instructor,D\n'])
def test_files_as_people_really_save_them(admin, place, content):
    assert results(admin, content, place) == ["new", "new"]


@pytest.mark.parametrize("content", [
    "", "   \n", "just text", "email,name\na@uni.example.org,A\n", "email,email,role,name\n", b"\x00\x01\x02\xff\xfe",
    'email,role,name\na@uni.example.org,student,"A\n', "email,role,name\na@uni.example.org,student,A\0\n",
    "email,role,name\n" + "x\n" * (transfer.MOST_ROWS + 1)])
def test_a_file_that_is_not_a_list_is_refused(admin, place, content):
    answer = send(admin, "preview", content, place)
    assert answer.status_code == 422, answer.text


def test_every_line_says_what_is_wrong_with_it(admin, db, place):
    haifa = institution(admin, "Haifa")
    person(admin, place, "here@uni.example.org")
    person(admin, haifa, "there@uni.example.org")
    lines = {"new@uni.example.org,student,A": "new", "NEW@uni.example.org ,student,B": "twice", "nobody,student,A": "bad_email",
             "a1@uni.example.org,dean,A": "bad_role", "a2@uni.example.org,admin,A": "bad_role", "a3@uni.example.org,student,": "bad_name",
             "a4@uni.example.org,student": "bad_columns", "a5@uni.example.org,student,A,B": "bad_columns",
             f"{ADMIN},student,A": "reserved", "learner1@test.smartclass.example,student,A": "fictional",
             "here@uni.example.org,student,Other": "exists", "here2@uni.example.org,lecturer,A": "new",
             "there@uni.example.org,student,A": "conflict", f"{STUDENT},student,A": "exists_unassigned",
             "lecturer@example.com,student,A": "conflict"}
    content = "email,role,name\n" + "\n".join(lines) + "\n"
    assert dict(zip(lines, results(admin, content, place))) == lines
    digest = send(admin, "preview", content, place).json()["digest"]
    before = {user.email: (user.name, user.role) for user in db.query(models.User)}
    assert send(admin, "confirm", content, place, digest=digest).json() == {"added": 2}
    db.expire_all()
    after = {user.email: (user.name, user.role) for user in db.query(models.User)}
    assert {email: after.get(email) for email in before} == before and len(after) == len(before) + 2  # nobody removed or changed
    assert find(admin, "there@uni.example.org")["institution"]["id"] == haifa and find(admin, STUDENT)["institution"] is None


def test_everybody_or_nobody(admin, db, place, monkeypatch):
    digest = send(admin, "preview", FILE, place).json()["digest"]
    count, real, made = db.query(models.User).count(), users.create, []

    def second_fails(*args):
        made.append(args)
        if len(made) == 2:
            raise RuntimeError("The disk is full")
        return real(*args)
    monkeypatch.setattr(users, "create", second_fails)
    with pytest.raises(RuntimeError):
        send(admin, "confirm", FILE, place, digest=digest)
    db.expire_all()
    assert len(made) == 2 and db.query(models.User).count() == count
    assert db.query(models.ManagedAccount).count() == 0


def test_only_what_the_preview_showed_is_imported(admin, place):
    digest = send(admin, "preview", FILE, place).json()["digest"]
    other = send(admin, "confirm", FILE + "more@uni.example.org,student,More\n", place, digest=digest)
    assert other.status_code == 409 and other.json()["detail"]["code"] == "CHANGED"
    assert send(admin, "confirm", FILE, institution(admin, "Haifa"), digest=digest).status_code == 409
    person(admin, place, PROF, "lecturer")
    assert send(admin, "confirm", FILE, place, digest=digest).status_code == 409


def test_a_disabled_institution_takes_nobody(admin, place):
    admin.post(f"/api/admin/institutions/{place}/deactivate")
    assert send(admin, "preview", FILE, place).status_code == 409


def test_a_very_large_file_is_refused(admin, place):
    assert send(admin, "preview", b"x" * 950_000, place).status_code == 413


def test_the_exported_file_is_safe_and_can_be_imported(admin, place):
    person(admin, place, name="=HYPERLINK(\"http://evil.example\")")
    person(admin, place, "off@uni.example.org", name="נועה;=1+1", active=False)
    person(admin, institution(admin, "Haifa"), PROF, "lecturer")
    answer = admin.get("/api/admin/export", params={"institution": place})
    assert answer.headers["content-type"].startswith("text/csv") and "attachment" in answer.headers["content-disposition"]
    assert answer.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(answer.content.decode("utf-8-sig"))))
    assert {row["email"]: row["status"] for row in rows} == {LEARNER: "active", "off@uni.example.org": "disabled"}
    assert all(row["institution"] == "Ariel University" for row in rows)
    assert next(row for row in rows if row["email"] == LEARNER)["name"][0] not in "=+-@"
    assert set(rows[0]) == {"email", "role", "name", "institution", "status", "date_added"}  # no codes, no sessions
    assert results(admin, answer.content, place) == ["exists", "exists"]
    assert '"נועה;=1+1"' in answer.content.decode("utf-8-sig")  # in quotation marks, so it stays one cell
    only = admin.get("/api/admin/export", params={"institution": place, "status": "disabled"}).content.decode("utf-8-sig")
    assert LEARNER not in only and "off@uni.example.org" in only


def test_the_template_has_the_titles(admin, place):
    assert admin.get("/api/admin/template").content.decode("utf-8-sig").strip() == "email,role,name"


def test_a_full_file_is_fast_enough(admin, place):
    content = "email,role,name\n" + "".join(f"s{n}@uni.example.org,student,Student {n}\n" for n in range(transfer.MOST_ROWS))
    digest = send(admin, "preview", content, place).json()["digest"]
    assert send(admin, "confirm", content, place, digest=digest).json() == {"added": transfer.MOST_ROWS}
    assert admin.get("/api/admin/overview").json()["students"] >= transfer.MOST_ROWS
