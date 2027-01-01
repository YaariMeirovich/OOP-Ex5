"""Who can open the admin portal, and who can use the site when the portal decides about accounts."""
import logging
import re

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import main
from admin_tools import ADMIN, LEARNER, PROF, browser, can_sign_in, code_for, enter, find, institution, person
from backend.accounts import administrator, auth, limits
from backend.admin import accounts
from backend.core import access, database, models
from backend.services import mail
from conftest import COURSE, LECTURER, OUTSIDER, STUDENT, STUDENT2
from test_hosting import site  # noqa: F401  (a fixture)
from waiting import a_minute_later


def portal_routes():
    return [(path, method.upper()) for path, item in main.app.openapi()["paths"].items() if path.startswith("/api/admin")
            and path != "/api/admin/logout" for method in item]


def statuses(client):
    return {client.request(method, re.sub(r"{\w+}", "1", path)).status_code for path, method in portal_routes()}


# ---- Signing in ----
def test_only_a_correct_code_opens_the_portal(app, db, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    client = browser(app)
    code = code_for(client, ADMIN)
    wrong = "00000000" if code != "00000000" else "11111111"
    assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": wrong}).status_code == 401
    assert client.get("/api/admin/me").status_code == 401
    answer = client.post("/api/auth/verify-otp", json={"email": f"  {ADMIN.upper()} ", "code": code})
    assert answer.json() == {"administrator": True}
    assert client.get("/api/admin/me").json() == {"email": ADMIN, "name": "", "workspace": None}
    assert db.query(models.User).filter_by(email=ADMIN).count() == 0  # no lecturer or student account is made
    assert client.get("/api/auth/me").status_code == 401


def test_a_code_works_once_and_not_after_its_time(app, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    client = browser(app)
    code = code_for(client, ADMIN)
    body = {"email": ADMIN, "code": code}
    assert client.post("/api/auth/verify-otp", json=body).status_code == 200
    assert browser(app).post("/api/auth/verify-otp", json=body).status_code == 401
    body["code"] = code_for(client, ADMIN)
    now = auth.time.time()
    monkeypatch.setattr(auth, "time", type("Later", (), {"time": staticmethod(lambda: now + auth.OTP_SECONDS + 1)}))
    assert browser(app).post("/api/auth/verify-otp", json=body).status_code == 401


def test_guessing_the_code_is_limited(app, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    client = browser(app)
    code = code_for(client, ADMIN)
    wrong = "00000000" if code != "00000000" else "11111111"
    for _ in range(auth.OTP_ATTEMPTS):
        assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": wrong}).status_code == 401
    assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": code}).status_code == 401


def test_a_stranger_who_guesses_does_not_cancel_the_code_of_the_administrator(app, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    client = browser(app)
    code = code_for(client, ADMIN)
    wrong = "00000000" if code != "00000000" else "11111111"
    place = ["stranger"]
    monkeypatch.setattr(limits, "client_address", lambda _request: place[0])
    for _ in range(20):
        assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": wrong}).status_code == 401
    assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": code}).status_code == 401
    place[0] = "home"
    assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": code}).status_code == 200


def test_there_is_a_limit_for_guesses_from_everywhere(app, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    client = browser(app)
    code = code_for(client, ADMIN)
    wrong = "00000000" if code != "00000000" else "11111111"
    places = iter(range(1000))
    monkeypatch.setattr(limits, "client_address", lambda _request: str(next(places)))
    for _ in range(auth.ADMIN_ATTEMPTS):
        client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": wrong})
    assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": code}).status_code == 401


def test_the_next_person_at_this_computer_does_not_find_the_portal_open(app, admin):
    code = code_for(browser(app), STUDENT)
    assert admin.post("/api/auth/verify-otp", json={"email": STUDENT, "code": code}).status_code == 200
    assert admin.get("/api/auth/me").json()["email"] == STUDENT and admin.get("/api/admin/me").status_code == 403
    _, second = enter(app, ADMIN)
    assert second.post("/api/auth/logout").status_code == 200
    assert second.get("/api/admin/me").status_code == 401


def test_signing_out_works_after_the_portal_closed_by_itself(app, db, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", LECTURER)
    _, client = enter(app, LECTURER)
    client.post("/api/admin/workspace")
    db.query(models.AdminSession).update({"expires": 1})
    db.commit()
    assert client.get("/api/admin/me").status_code == 403
    assert client.post("/api/admin/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_signing_out_of_the_portal_never_ends_the_sign_in_of_somebody_else(app, admin, student):
    assert student.post("/api/admin/logout").status_code == 200
    assert student.get("/api/auth/me").status_code == 200 and admin.get("/api/admin/me").status_code == 200


def test_the_cookie_is_locked_down_and_only_its_hash_is_stored(app, db, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    answer, client = enter(app, ADMIN)
    cookie = answer.headers["set-cookie"]
    assert "Path=/api/admin" in cookie and "HttpOnly" in cookie and "samesite=strict" in cookie.lower()
    secret = client.cookies.get(administrator.COOKIE, path=administrator.PATH)
    stored = db.query(models.AdminSession).one()
    assert secret and secret != stored.digest == administrator.digest(secret)
    stored.expires = 1
    db.commit()
    assert client.get("/api/admin/me").status_code == 401


def test_everybody_else_is_refused_on_every_route(app, admin, student, lecturer):
    assert len(portal_routes()) >= 17
    assert statuses(browser(app)) == {401}
    assert statuses(student) == statuses(lecturer) == {403}
    forged = browser(app)
    forged.cookies.set(administrator.COOKIE, "a" * 43, path="/api/admin")
    assert statuses(forged) == {401}


@pytest.mark.parametrize("value", ["", "   ", "not-an-address", "a@b", "one@uni.example.org,two@uni.example.org",
                                   "learner1@test.smartclass.example"])
def test_a_missing_or_wrong_setting_closes_the_portal_only(app, admin, value, monkeypatch, caplog):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", value)
    assert access.super_admin() == "" and not access.is_super_admin("")
    assert admin.get("/api/admin/me").status_code == 401
    assert can_sign_in(app, STUDENT)
    assert bool(access.problems()) == bool(value.strip())
    assert not any(value.strip() and value.strip() in line for line in access.problems())  # the address is not logged


def test_the_public_test_accounts_are_refused(site, monkeypatch):  # noqa: F811
    monkeypatch.setenv("PUBLIC_TEST_LEARNERS", "1")
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    for account in ("learner1", "instructor"):
        guest = site()
        assert guest.post("/api/auth/invite", json={"account": account}).status_code == 200
        assert guest.get("/api/auth/me").status_code == 200 and statuses(guest) == {403}


def test_a_made_up_address_is_the_administrator_only_in_the_demo(app, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "admin@uni.example")
    assert access.super_admin()
    monkeypatch.setenv("DEMO", "0")
    assert access.super_admin() == ""


def test_the_operator_is_warned_in_the_log(app, monkeypatch, caplog):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "nobody")
    with caplog.at_level(logging.WARNING):
        auth.init()
    assert "SUPER_ADMIN_EMAIL is not a usable email address" in caplog.text and "nobody" not in caplog.text
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "")
    monkeypatch.setenv("ADMIN_MANAGED_ACCESS", "1")
    assert "nobody can add or approve accounts" in access.problems()[0]


def test_another_administrator_ends_the_old_sign_in_for_good(app, admin, monkeypatch):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "next@smartclass.example.org")
    assert admin.get("/api/admin/me").status_code == 401
    auth.init()  # the site restarts, because a setting changed
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    assert admin.get("/api/admin/me").status_code == 401


def test_an_ordinary_sign_in_never_becomes_an_administrator(app, student, db, monkeypatch):
    """The address of the setting already belongs to a student who is signed in."""
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", STUDENT)
    before = student.get("/api/courses").json()
    assert student.get("/api/admin/me").status_code == 403
    answer, client = enter(app, STUDENT)
    assert answer.json() == {"administrator": True} and client.get("/api/auth/me").status_code == 401
    assert client.get("/api/admin/me").json()["workspace"] == "student"
    assert client.post("/api/admin/workspace").json()["role"] == "student"  # a separate, clear action
    assert client.get("/api/courses").json() == before and before
    assert client.get("/api/auth/me").json()["administrator"] is True
    assert client.post("/api/admin/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == client.get("/api/admin/me").status_code == 401
    assert student.get("/api/auth/me").status_code == 200  # another browser keeps its ordinary sign-in


def test_the_administrator_without_an_account_has_no_workspace(admin):
    assert admin.post("/api/admin/workspace").status_code == 404


def test_signing_out_ends_every_computer(app, admin):
    _, second = enter(app, ADMIN)
    assert second.get("/api/admin/me").status_code == 200
    admin.post("/api/admin/logout")
    assert admin.get("/api/admin/me").status_code == second.get("/api/admin/me").status_code == 401


def test_the_address_of_the_administrator_is_not_shown_to_anybody(app, admin, lecturer):
    stranger = browser(app)
    for path in ("/", "/admin", "/admin/users", "/api/health", "/static/js/sign-in.js", "/static/js/admin/pages.js"):
        assert ADMIN not in stranger.get(path).text
    same = [stranger.post("/api/auth/request-otp", json={"email": email}) for email in (ADMIN, "nobody@uni.example.org")]
    assert [answer.status_code for answer in same] == [429, 200] or same[0].json()["message"] == same[1].json()["message"]
    assert ADMIN not in lecturer.get("/api/auth/me").text


def test_the_address_is_reserved(app, admin, db, monkeypatch, tmp_path):
    from backend.accounts import members, roster
    place = institution(admin)
    answer = admin.post("/api/admin/users", json={"name": "X", "email": ADMIN, "role": "student", "institution_id": place})
    assert answer.status_code == 422 and answer.json()["detail"]["code"] == "RESERVED"
    learner = person(admin, place)
    assert admin.patch(f"/api/admin/users/{learner}", json={"email": ADMIN}).status_code == 422
    with pytest.raises(members.ListError, match="reserved"):
        members.compare(db, {"student": [[ADMIN, "X"]], "lecturer": []})
    file = tmp_path / "people.csv"
    file.write_text(f"email,name,course_id,course_title,role\n{ADMIN},X,CRS-9,T,student\n", encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        roster.import_csv(file)
    monkeypatch.setenv("DEMO", "0")
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    monkeypatch.setattr(mail, "ready", lambda: True)
    sent = []
    monkeypatch.setattr(auth, "deliver", lambda *args: sent.append(args))
    client = TestClient(main.app, base_url="https://testserver")
    client.portal = app.portal
    a_minute_later()
    client.post("/api/auth/request-otp", json={"email": ADMIN})
    code = next(str(part) for part in sent[0] if re.fullmatch(r"\d{8}", str(part)))
    assert client.post("/api/auth/verify-otp", json={"email": ADMIN, "code": code, "name": "X"}).json() == {"administrator": True}
    db.expire_all()
    assert db.query(models.User).filter_by(email=ADMIN).count() == 0


def test_the_administrator_cannot_lock_themselves_out(app, monkeypatch, db):
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", STUDENT)
    monkeypatch.setenv("ADMIN_MANAGED_ACCESS", "1")
    _, client = enter(app, STUDENT)
    mine = find(client, STUDENT)
    assert mine["administrator"] and mine["state"] == "active"
    assert client.post(f"/api/admin/users/{mine['id']}/deactivate").json()["detail"]["code"] == "ADMINISTRATOR"
    for change in ({"email": "x@uni.example.org"}, {"role": "lecturer"}):
        assert client.patch(f"/api/admin/users/{mine['id']}", json=change).status_code == 409
    place = institution(client)
    assert client.post("/api/admin/users/assign", json={"users": [mine["id"]], "institution_id": place}).status_code == 200
    client.post(f"/api/admin/institutions/{place}/deactivate")
    assert client.get("/api/admin/me").status_code == 200 and can_sign_in(app, STUDENT)


# ---- Who can use the site ----
def test_new_people_sign_in_at_once_with_their_role(app, admin):
    place = institution(admin)
    person(admin, place)
    person(admin, place, PROF, "lecturer", "Dana Cohen")
    for email, role, name in ((LEARNER, "student", "Noa Levi"), (PROF, "lecturer", "Dana Cohen")):
        answer, client = enter(app, email)
        assert (answer.json()["role"], answer.json()["name"]) == (role, name)
        assert client.get("/api/courses").json() == [] and client.get("/api/admin/me").status_code == 403


def test_managed_access_lets_in_only_people_with_an_institution(app, admin, student, db, monkeypatch):
    place = institution(admin)
    person(admin, place)
    monkeypatch.setenv("ADMIN_MANAGED_ACCESS", "1")
    assert student.get("/api/auth/me").status_code == 401  # an open sign-in of an unassigned account ends too
    assert not can_sign_in(app, STUDENT) and not can_sign_in(app, "stranger@uni.example.org")
    assert can_sign_in(app, LEARNER) and can_sign_in(app, ADMIN)
    assert admin.get("/api/admin/overview").json()["managed_access"] is True
    assert find(admin, STUDENT)["state"] == "no_institution"
    assert admin.post("/api/admin/users/assign",
                      json={"users": [find(admin, STUDENT)["id"]], "institution_id": place}).json() == {"changed": 1}
    assert can_sign_in(app, STUDENT)


def test_managed_access_is_stronger_than_open_sign_up_and_invitations(app, admin, lecturer, db, monkeypatch):
    monkeypatch.setenv("OPEN_STUDENT_SIGNUP", "1")
    monkeypatch.setattr(mail, "ready", lambda: True)
    monkeypatch.setenv("DEMO", "0")
    assert auth.open_signup()
    monkeypatch.setenv("ADMIN_MANAGED_ACCESS", "1")
    assert not auth.open_signup()
    monkeypatch.setenv("DEMO", "1")
    place = institution(admin)
    admin.post("/api/admin/users/assign", json={"users": [find(admin, LECTURER)["id"]], "institution_id": place})
    _, teacher = enter(app, LECTURER)
    answer = teacher.post(f"/api/courses/{COURSE}/students", json={"emails": ["new@uni.example.org"]}).json()
    assert answer["refused"] == [{"email": "new@uni.example.org", "reason": "not_listed"}]
    db.add(models.CourseInvite(course_id=COURSE, email="old@uni.example.org"))
    db.commit()
    assert not can_sign_in(app, "old@uni.example.org")


def test_without_managed_access_nothing_changes_for_the_others(app, admin, student, lecturer):
    institution(admin)
    assert student.get("/api/courses").json() and lecturer.get("/api/courses").json()
    assert can_sign_in(app, STUDENT2) and can_sign_in(app, OUTSIDER)
    assert find(admin, STUDENT)["state"] == "active" and find(admin, STUDENT)["institution"] is None


@pytest.mark.parametrize("strict", ["", "1"])
def test_the_lists_and_the_sign_in_always_agree(app, admin, db, strict, monkeypatch):
    """accounts.works() answers for a whole list what access.blocked() answers for one person."""
    on, off = institution(admin, "On"), institution(admin, "Off")
    for place in (on, off):
        for number, active in enumerate((True, False)):
            person(admin, place, f"p{place}{number}@uni.example.org", active=active)
    admin.post(f"/api/admin/institutions/{off}/deactivate")
    for number, active in enumerate((True, False)):
        db.add(models.User(email=f"file{number}@uni.example.org", name="F", role="student"))
        db.add(models.Member(email=f"file{number}@uni.example.org", role="student", active=active))
    db.commit()
    loose = person(admin, on, "loose@uni.example.org")
    admin.patch(f"/api/admin/users/{loose}", json={"institution_id": None})
    monkeypatch.setenv("ADMIN_MANAGED_ACCESS", strict)
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", STUDENT)
    rows = accounts.people(db).with_entities(models.User.email, accounts.works(), accounts.state()).all()
    assert len(rows) >= 13
    assert {email: bool(works) for email, works, _ in rows} == {email: not access.blocked(db, email) for email, *_ in rows}
    assert all((state == "active") == bool(works) for _, works, state in rows)


def test_a_disabled_person_leaves_an_open_lecture(app, admin, student, lecture):
    who = find(admin, STUDENT)["id"]
    code = code_for(browser(app), STUDENT)
    with student.websocket_connect(f"/ws/sessions/{lecture}") as socket:
        socket.receive_json()
        assert admin.post(f"/api/admin/users/{who}/deactivate").json()["state"] == "disabled"
        with pytest.raises(WebSocketDisconnect):
            for _ in range(20):
                socket.receive_json()
    assert student.get("/api/auth/me").status_code == 401 and not can_sign_in(app, STUDENT)
    assert browser(app).post("/api/auth/verify-otp", json={"email": STUDENT, "code": code}).status_code == 401
    admin.post(f"/api/admin/users/{who}/reactivate")
    assert student.get("/api/auth/me").status_code == 401  # the old sign-in stays closed
    _, again = enter(app, STUDENT)
    assert again.get("/api/courses").json()


def test_people_of_two_institutions_do_not_share_a_course(app, admin, db):
    ariel, haifa = institution(admin), institution(admin, "Haifa University")
    person(admin, ariel, PROF, "lecturer")
    person(admin, ariel, "same@uni.example.org")
    person(admin, haifa, LEARNER)
    _, teacher = enter(app, PROF)
    course = teacher.post("/api/courses", json={"title": "Algebra"}).json()["course_id"]
    answer = teacher.post(f"/api/courses/{course}/students", json={"emails": [LEARNER, "same@uni.example.org"]}).json()
    assert answer["refused"] == [{"email": LEARNER, "reason": "other_institution"}]
    _, learner = enter(app, LEARNER)
    assert learner.post("/api/courses/join", json={"course_id": course}).status_code == 404
    link = teacher.post(f"/api/courses/{course}/link").json()
    token = link.get("token") or link["url"].rsplit("/", 1)[-1].split("=")[-1]
    assert learner.post("/api/courses/join-link", json={"token": token}).status_code == 403
    db.add(models.CourseInvite(course_id=course, email=LEARNER))
    db.commit()
    _, learner = enter(app, LEARNER)
    assert learner.get("/api/courses").json() == []
    same = find(admin, "same@uni.example.org")["id"]
    refused = admin.patch(f"/api/admin/users/{same}", json={"institution_id": haifa})
    assert refused.json()["detail"]["code"] == "OTHER_COURSES"
    assert admin.post("/api/admin/users/assign", json={"users": [find(admin, STUDENT)["id"], same], "institution_id": haifa}
                      ).json()["detail"]["message"].startswith("Noa Levi (same@uni.example.org) is in a course")
    assert find(admin, STUDENT)["institution"] is None  # all of them or nobody
    limits.events.clear()


def test_students_of_two_institutions_do_not_meet_at_a_lecturer_without_one(app, admin, db):
    ariel, haifa = institution(admin), institution(admin, "Haifa University")
    person(admin, ariel, "one@uni.example.org")
    person(admin, haifa, "two@uni.example.org")
    teacher = person(admin, ariel, PROF, "lecturer")
    _, client = enter(app, PROF)
    course = client.post("/api/courses", json={"title": "Algebra"}).json()["course_id"]
    client.post(f"/api/courses/{course}/students", json={"emails": ["one@uni.example.org", STUDENT]})
    admin.patch(f"/api/admin/users/{teacher}", json={"institution_id": None})
    answer = client.post(f"/api/courses/{course}/students", json={"emails": ["two@uni.example.org"]}).json()
    assert answer["refused"] == [{"email": "two@uni.example.org", "reason": "other_institution"}]
    who = find(admin, STUDENT)["id"]  # not assigned yet, in a course of Ariel
    assert admin.patch(f"/api/admin/users/{who}", json={"institution_id": haifa}).json()["detail"]["code"] == "OTHER_COURSES"
    assert admin.patch(f"/api/admin/users/{who}", json={"institution_id": ariel}).status_code == 200


def test_the_link_of_a_disabled_lecturer_says_nothing(app, admin, lecturer):
    token = lecturer.post(f"/api/courses/{COURSE}/link").json()["token"]
    stranger = browser(app)
    assert stranger.post("/api/courses/link-title", json={"token": token}).status_code == 200
    admin.post(f"/api/admin/users/{find(admin, LECTURER)['id']}/deactivate")
    assert stranger.post("/api/courses/link-title", json={"token": token}).status_code == 404


def test_an_older_database_opens_with_everybody_in_place(app, db, monkeypatch):
    """A database from before the portal: the four tables are missing. The start adds them and changes nothing else."""
    tables = [models.AdminAction, models.AdminSession, models.ManagedAccount, models.Institution]
    before = {table.name: db.execute(table.select()).all() for table in models.Base.metadata.sorted_tables
              if table not in [model.__table__ for model in tables]}
    db.close()
    models.Base.metadata.drop_all(database.engine, tables=[model.__table__ for model in tables])
    with TestClient(main.app) as again:
        with database.SessionLocal() as fresh:
            after = {name: fresh.execute(models.Base.metadata.tables[name].select()).all() for name in before}
            assert after == before and before["users"] and before["student_courses"]
            assert all(fresh.query(model).count() == 0 for model in tables)
        monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
        _, client = enter(again, ADMIN)
        assert client.get("/api/admin/overview").json()["unassigned"] == len(before["users"])
        assert can_sign_in(again, STUDENT)
