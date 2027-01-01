"""Institutions and people in the admin portal: adding, editing, disabling, the numbers and the activity log."""

import pytest
from sqlalchemy import event

import main
from admin_tools import ADMIN, LEARNER, PROF, can_sign_in, enter, find, institution, person
from backend.accounts import members, roster
from backend.admin import users
from backend.core import database, models
from conftest import COURSE, LECTURER, STUDENT
from fastapi.testclient import TestClient


def reason(answer):
    detail = answer.json()["detail"]
    return answer.status_code, detail["code"] if isinstance(detail, dict) else None


def log(admin):
    return [row["action"] for row in admin.get("/api/admin/activity").json()["items"]]


# ---- Institutions ----
def test_add_edit_and_find_an_institution(admin):
    place = institution(admin, "  אוניברסיטת   אריאל ", english_name="Ariel University", short_name="אריאל")
    row = admin.get(f"/api/admin/institutions/{place}").json()
    assert (row["name"], row["english_name"], row["short_name"], row["active"]) == ("אוניברסיטת אריאל", "Ariel University", "אריאל", True)
    assert row["created_at"] and row["lecturers"] == row["students"] == row["people"] == 0
    changed = admin.patch(f"/api/admin/institutions/{place}", json={"name": "אריאל", "short_name": ""}).json()
    assert changed["name"] == "אריאל" and changed["short_name"] == "" and changed["english_name"] == "Ariel University"
    institution(admin, "Haifa")
    for words, names in (("ariel", ["אריאל"]), ("אריא", ["אריאל"]), ("%", []), ("", ["Haifa", "אריאל"])):
        assert [row["name"] for row in admin.get("/api/admin/institutions", params={"q": words}).json()["items"]] == names
    assert log(admin) == ["institution_added", "institution_renamed", "institution_added"]
    assert admin.get("/api/admin/activity").json()["items"][1]["detail"] == "אוניברסיטת אריאל → אריאל"
    assert admin.patch(f"/api/admin/institutions/{place}", json={"name": "אריאל"}).status_code == 200
    assert len(log(admin)) == 3  # nothing changed, so nothing is written


@pytest.mark.parametrize("body", [{}, {"name": ""}, {"name": "   "}, {"name": "x" * 101}, {"name": "a\x07b"}, {"name": "---"},
                                  {"name": "Ok", "short_name": "x" * 21}, {"name": "Ok", "english_name": "x" * 101}])
def test_a_wrong_institution_is_refused(admin, body):
    assert admin.post("/api/admin/institutions", json=body).status_code == 422
    assert admin.get("/api/admin/institutions").json()["total"] == 0 and log(admin) == []


def test_the_same_institution_twice_is_refused(admin):
    first = institution(admin, "Tel Aviv University", english_name="TAU")
    for body in ({"name": "tel-aviv  UNIVERSITY"}, {"name": "tau"}, {"name": "תל אביב", "english_name": "Tel Aviv University"}):
        assert reason(admin.post("/api/admin/institutions", json=body)) == (409, "SAME_INSTITUTION")
    second = institution(admin, "Haifa")
    assert reason(admin.patch(f"/api/admin/institutions/{second}", json={"name": "Tel Aviv University"})) == (409, "SAME_INSTITUTION")
    assert admin.patch(f"/api/admin/institutions/{first}", json={"name": "TEL AVIV UNIVERSITY"}).status_code == 200


def test_disabling_an_institution_stops_its_people_and_keeps_their_work(app, admin, db):
    place = institution(admin)
    person(admin, place, PROF, "lecturer")
    person(admin, place)
    alone = person(admin, place, "off@uni.example.org", active=False)
    _, teacher = enter(app, PROF)
    course = teacher.post("/api/courses", json={"title": "Algebra"}).json()["course_id"]
    teacher.post(f"/api/courses/{course}/students", json={"emails": [LEARNER]})
    row = admin.post(f"/api/admin/institutions/{place}/deactivate").json()
    assert (row["active"], row["people"], row["lecturers"], row["students"], row["disabled"]) == (False, 3, 1, 2, 1)
    assert teacher.get("/api/auth/me").status_code == 401 and not can_sign_in(app, LEARNER)
    assert find(admin, LEARNER)["state"] == "institution_off"
    body = {"name": "X", "email": "new@uni.example.org", "role": "student", "institution_id": place}
    assert reason(admin.post("/api/admin/users", json=body)) == (409, "INSTITUTION_OFF")
    overview = admin.get("/api/admin/overview").json()
    assert (overview["institutions"], overview["inactive_institutions"]) == (0, 1)
    admin.post(f"/api/admin/institutions/{place}/reactivate")
    _, teacher = enter(app, PROF)
    assert [row["course_id"] for row in teacher.get("/api/courses").json()] == [course]
    assert db.query(models.StudentCourse).filter_by(course_id=course, student_email=LEARNER).count() == 1
    assert can_sign_in(app, LEARNER) and not can_sign_in(app, "off@uni.example.org")
    assert find(admin, "off@uni.example.org")["id"] == alone


def test_the_numbers_are_the_real_numbers(app, admin, monkeypatch):
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    before = admin.get("/api/admin/overview").json()
    place = institution(admin)
    person(admin, place, PROF, "lecturer")
    for number in range(3):
        person(admin, place, f"s{number}@uni.example.org", active=number != 2)
    after = admin.get("/api/admin/overview").json()
    assert after["lecturers"] - before["lecturers"] == 1 and after["students"] - before["students"] == 2
    assert after["people"] == after["lecturers"] + after["students"] and after["disabled"] == 1 and after["institutions"] == 1
    assert after["unassigned"] == before["unassigned"] == before["people"]
    with TestClient(main.app):  # the start creates the fictional test accounts; they are never counted
        assert admin.get("/api/admin/overview").json() == after
    everybody = admin.get("/api/admin/users").json()
    assert everybody["counts"]["all"] == everybody["total"] == before["people"] + 4
    assert not any("test.smartclass" in row["email"] for row in everybody["items"])


def test_an_institution_is_never_deleted(admin):
    assert not any("delete" in item for path, item in main.app.openapi()["paths"].items() if path.startswith("/api/admin"))
    assert admin.delete(f"/api/admin/institutions/{institution(admin)}").status_code == 405
    assert admin.get("/api/admin/institutions/999").status_code == admin.get("/api/admin/users/9999").status_code == 404


# ---- People ----
@pytest.mark.parametrize("change, status", [
    ({"email": "no-at-sign"}, 422), ({"email": "a@b"}, 422), ({"email": ""}, 422), ({"email": f"  {LEARNER.upper()} "}, 409),
    ({"email": "learner1@test.smartclass.example"}, 422), ({"role": "admin"}, 422), ({"role": "administrator"}, 422),
    ({"role": "super_admin"}, 422), ({"role": ""}, 422), ({"institution_id": 999}, 404), ({"institution_id": None}, 422),
    ({"name": " "}, 422), ({"name": "x" * 101}, 422)])
def test_a_wrong_person_is_refused(admin, db, change, status):
    place = institution(admin)
    person(admin, place)
    count = db.query(models.User).count()
    body = {"name": "Someone", "email": "someone@uni.example.org", "role": "student", "institution_id": place, **change}
    assert admin.post("/api/admin/users", json=body).status_code == status
    db.expire_all()
    assert db.query(models.User).count() == count and log(admin) == ["user_added", "institution_added"]


def test_only_the_people_of_a_disabled_institution_are_signed_out(app, admin):
    closed, other = institution(admin), institution(admin, "Haifa")
    person(admin, closed)
    person(admin, other, "stays@uni.example.org")
    (_, goes), (_, stays) = enter(app, LEARNER), enter(app, "stays@uni.example.org")
    assert goes.get("/api/auth/me").status_code == stays.get("/api/auth/me").status_code == 200
    admin.post(f"/api/admin/institutions/{closed}/deactivate")
    assert (goes.get("/api/auth/me").status_code, stays.get("/api/auth/me").status_code) == (401, 200)
    for status, names in (("active", ["Haifa"]), ("inactive", ["Ariel University"])):
        assert [row["name"] for row in admin.get("/api/admin/institutions", params={"status": status}).json()["items"]] == names


def test_the_log_says_what_was_changed_in_a_person(admin):
    who = person(admin, institution(admin))
    for change, detail in (({"role": "lecturer"}, "role"), ({"email": "new@uni.example.org"}, "email"),
                           ({"email": "two@uni.example.org", "role": "student"}, "email, role"), ({"name": "Dana"}, "name")):
        assert admin.patch(f"/api/admin/users/{who}", json=change).status_code == 200
        assert admin.get("/api/admin/activity").json()["items"][0]["detail"] == detail


def test_edit_a_person(app, admin, db):
    ariel, haifa = institution(admin), institution(admin, "Haifa")
    who = person(admin, ariel)
    url = f"/api/admin/users/{who}"
    assert admin.get(url).json()["fixed"] is False
    assert admin.patch(url, json={"name": "נועה לוי"}).json()["name"] == "נועה לוי"
    assert admin.patch(url, json={"institution_id": haifa}).json()["institution"]["name"] == "Haifa"
    changed = admin.patch(url, json={"email": " New.Address@Uni.example.org ", "role": "lecturer"}).json()
    assert (changed["email"], changed["role"], changed["id"]) == ("new.address@uni.example.org", "lecturer", who)
    assert can_sign_in(app, "new.address@uni.example.org") and not can_sign_in(app, LEARNER)
    assert reason(admin.patch(url, json={"email": STUDENT})) == (409, "EMAIL_EXISTS")
    assert admin.patch(url, json={"role": "admin"}).status_code == 422
    assert set(log(admin)) == {"user_edited", "user_assigned", "user_added", "institution_added"}


def test_an_account_with_work_keeps_its_email_and_role(admin, db):
    """The email is the key of all the work, so a change would lose it. The name can change."""
    for email, role in ((STUDENT, "lecturer"), (LECTURER, "student")):
        row = find(admin, email)
        assert admin.get(f"/api/admin/users/{row['id']}").json()["fixed"] is True
        for change in ({"role": role}, {"email": "x@uni.example.org"}):
            assert reason(admin.patch(f"/api/admin/users/{row['id']}", json=change)) == (409, "ACCOUNT_IN_USE")
        assert admin.patch(f"/api/admin/users/{row['id']}", json={"name": "New Name"}).json()["name"] == "New Name"
    db.expire_all()
    assert db.query(models.StudentCourse).filter_by(student_email=STUDENT, course_id=COURSE).count() == 1


def test_disable_and_reactivate_keep_everything(app, admin, student, lecturer, lecture):
    student.post(f"/api/sessions/{lecture}/forum", json={"message": "My question"})
    who = find(admin, STUDENT)["id"]
    admin.post(f"/api/admin/users/{who}/deactivate")
    admin.post(f"/api/admin/users/{who}/deactivate")  # again: no change and no second line
    assert log(admin) == ["user_deactivated"]
    assert lecturer.get(f"/api/sessions/{lecture}/forum").json()[0]["message"] == "My question"
    assert [row["email"] for row in admin.get("/api/admin/users", params={"status": "disabled"}).json()["items"]] == [STUDENT]
    admin.post(f"/api/admin/users/{who}/reactivate")
    _, again = enter(app, STUDENT)
    assert again.get("/api/courses").json()[0]["course_id"] == COURSE


def test_lists_have_pages_filters_and_order(admin):
    place = institution(admin)
    for number in range(30):
        person(admin, place, f"s{number:02}@uni.example.org", name=f"Student {number:02}")
    person(admin, place, PROF, "lecturer", "Aaron")

    def ask(**filters):
        return admin.get("/api/admin/users", params={"institution": place, **filters}).json()
    first = ask()
    assert (first["total"], len(first["items"]), first["items"][0]["name"]) == (31, 25, "Aaron")
    assert first["counts"] == {"all": 31, "student": 30, "lecturer": 1, "disabled": 0}
    assert len(ask(page=2)["items"]) == 6 and ask(page=99)["items"] == [] and ask(page=-5)["page"] == 1
    assert ask(role="lecturer")["total"] == 1 and ask(q="student 07")["total"] == 1 and ask(q="s0%")["total"] == 0
    assert ask(down=True)["items"][0]["name"] == "Student 29"
    assert admin.get("/api/admin/users", params={"sort": "password"}).status_code == 422
    assert admin.get("/api/admin/users", params={"unassigned": True}).json()["total"] > 0


def test_a_list_does_not_ask_the_database_for_every_row(admin, request):
    place = institution(admin)
    asked = []

    def listen(*args):
        asked.append(args[2])
    event.listen(database.engine, "before_cursor_execute", listen)
    request.addfinalizer(lambda: event.remove(database.engine, "before_cursor_execute", listen))

    def questions():
        asked.clear()
        for path in ("users", "institutions", "overview", "activity"):
            assert admin.get(f"/api/admin/{path}").status_code == 200
        return len(asked)
    few = questions()
    for number in range(20):
        person(admin, place, f"s{number}@uni.example.org")
        institution(admin, f"Place {number}")
    assert questions() <= few + 3 + 25 * 2  # the activity log is one page of at most 25 lines


def test_a_failure_in_the_middle_saves_nothing(admin, db, monkeypatch):
    place = institution(admin)
    count = db.query(models.User).count()

    def broken(*_args, **_more):
        raise RuntimeError("The disk is full")
    monkeypatch.setattr(users, "record", broken)
    with pytest.raises(RuntimeError):
        admin.post("/api/admin/users", json={"name": "X", "email": LEARNER, "role": "student", "institution_id": place})
    db.expire_all()
    assert db.query(models.User).count() == count


def test_everything_is_there_after_a_restart(app, admin):
    place = institution(admin)
    person(admin, place)
    off = person(admin, place, "off@uni.example.org", active=False)
    database.engine.dispose()
    with TestClient(main.app) as again:
        _, client = enter(again, ADMIN)
        assert client.get("/api/admin/institutions").json()["items"][0]["people"] == 2
        assert client.get(f"/api/admin/users/{off}").json()["state"] == "disabled"
        assert can_sign_in(again, LEARNER) and not can_sign_in(again, "off@uni.example.org")
        assert [row["action"] for row in client.get("/api/admin/activity").json()["items"]] == ["user_added", "user_added", "institution_added"]


# ---- The older ways to manage people ----
def test_the_membership_files_leave_people_of_the_portal_alone(app, admin, db):
    place = institution(admin)
    person(admin, place)
    person(admin, place, "off@uni.example.org", active=False)
    lists = {"student": [["file@uni.example.org", "From File"], ["off@uni.example.org", "Changed"]], "lecturer": []}
    changes = members.compare(db, lists)
    assert [row[0] for row in changes["add"]] == ["file@uni.example.org"]
    assert [row[0] for row in changes["portal"]] == ["off@uni.example.org"]
    members.apply(db, lists, changes["digest"])
    assert can_sign_in(app, LEARNER) and not can_sign_in(app, "off@uni.example.org")
    assert find(admin, "off@uni.example.org")["name"] == "Noa Levi"
    # Somebody of the files moves to the portal: from now on their line in the files decides nothing.
    who = find(admin, "file@uni.example.org")["id"]
    admin.patch(f"/api/admin/users/{who}", json={"institution_id": place})
    db.expire_all()
    empty = {"student": [], "lecturer": []}
    changes = members.compare(db, empty)
    assert changes["deactivate"] == []
    members.apply(db, empty, changes["digest"], allow_many=True)
    assert can_sign_in(app, "file@uni.example.org")


def test_somebody_the_files_disabled_can_be_enabled_here(app, admin, db):
    db.add(models.User(email=LEARNER, name="Gone", role="student"))
    db.add(models.Member(email=LEARNER, role="student", active=False))
    db.commit()
    row = find(admin, LEARNER)
    assert row["state"] == "disabled" and not can_sign_in(app, LEARNER)
    admin.post(f"/api/admin/users/{row['id']}/deactivate")
    assert log(admin) == ["user_deactivated"]  # from here on the portal decides, so there is a line
    place = institution(admin)
    assert admin.patch(f"/api/admin/users/{row['id']}", json={"institution_id": place}).json()["state"] == "disabled"
    assert admin.post(f"/api/admin/users/{row['id']}/reactivate").json()["state"] == "active"
    assert can_sign_in(app, LEARNER)


def test_the_roster_command_respects_the_portal(app, admin, tmp_path):
    ariel, haifa = institution(admin), institution(admin, "Haifa")
    person(admin, ariel, PROF, "lecturer", "Dana Cohen")
    person(admin, haifa)
    file = tmp_path / "people.csv"
    head = "email,name,course_id,course_title,role\n"
    file.write_text(f"{head}{PROF},Other Name,CRS-9,Algebra,lecturer\n", encoding="utf-8")
    roster.import_csv(file)
    assert find(admin, PROF)["name"] == "Dana Cohen"
    file.write_text(f"{head}{PROF},D,CRS-9,Algebra,lecturer\n{LEARNER},N,CRS-9,Algebra,student\n", encoding="utf-8")
    with pytest.raises(ValueError, match="different institutions"):
        roster.import_csv(file)


def test_the_pages_open_by_their_address(app):
    for path in ("/admin", "/admin/institutions", "/admin/institutions/7", "/admin/users", "/admin/activity"):
        answer = app.get(path)
        assert answer.status_code == 200 and "/static/js/admin/pages.js" in answer.text
    assert app.get("/admin/nothing").status_code == 404
