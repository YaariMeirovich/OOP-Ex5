"""WebSocket room, slide sync, the anonymous signal and what each screen may see."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from starlette.websockets import WebSocketDisconnect

from backend.accounts import auth
from backend.classroom import live, media
from backend.classroom.lost_signals import signals
from backend.core import config, database, hub, models
from conftest import COURSE, LECTURER, STUDENT

DECK = config.EXAMPLES / "demo.pdf"


@pytest.fixture
def lecture(app):
    signals.restart()  # a new test database starts again from lecture 1
    with database.SessionLocal.begin() as db:
        row = models.Session(course_id=COURSE, title="Trees", slide_count=3)
        db.add(row)
        db.flush()
        return row.id


def connect(client, lecture, view=None, **options):
    return client.websocket_connect(f"/ws/sessions/{lecture}" + (f"?view={view}" if view else ""), **options)


def until(ws, condition, limit=20):
    """Next state that satisfies the condition. Merged updates make the exact number of messages vary."""
    for _ in range(limit):
        state = ws.receive_json()
        if state["type"] == "state" and condition(state):
            return state
    raise AssertionError("The expected state never arrived")


def close_code(ws):
    with pytest.raises(WebSocketDisconnect) as error:
        for _ in range(20):
            ws.receive_json()
    return error.value.code


def post(client, path, **body):
    response = client.post(path, json=body)
    assert response.status_code == 200, response.text
    return response.json()


# ---- Who may connect ----
def test_close_codes(app, lecture, lecturer, student, outsider, other_lecturer):
    for client, room, view, code in ((app, lecture, None, 4401), (outsider, lecture, None, 4403),
                                     (other_lecturer, lecture, "projector", 4403), (student, lecture, "projector", 4403),
                                     (lecturer, lecture, "admin", 4403), (student, 9999, None, 4404)):
        with connect(client, room, view) as ws:
            assert close_code(ws) == code


def test_other_sites_cannot_connect(lecture, student, monkeypatch):
    for origin in ("https://evil.example", "null", "http://testserver.evil.example"):
        with pytest.raises(WebSocketDisconnect):
            with connect(student, lecture, headers={"origin": origin}):
                pytest.fail("A foreign site connected")
    with connect(student, lecture, headers={"origin": "http://testserver"}) as ws:
        assert ws.receive_json()["type"] == "me"
    monkeypatch.setenv("PUBLIC_URL", "https://class.example")
    with connect(student, lecture, headers={"origin": "https://class.example"}) as ws:
        assert ws.receive_json()["type"] == "me"


def test_logout_closes_every_window_of_that_login_only(lecture, lecturer, sign_in, monkeypatch):
    monkeypatch.setattr(auth, "OTP_WAIT_SECONDS", 0)
    second = sign_in(LECTURER)  # the same lecturer on another computer
    with connect(lecturer, lecture) as page, connect(lecturer, lecture, "projector") as projector, \
            connect(second, lecture) as other:
        for ws in (page, projector, other):
            until(ws, lambda state: True)
        assert lecturer.post("/api/auth/logout").status_code == 200
        assert close_code(page) == close_code(projector) == 4401
        assert len(hub._rooms[lecture].clients) == 1
        hub.publish(lecture)
        until(other, lambda state: True)
    with connect(lecturer, lecture) as ws:
        assert close_code(ws) == 4401


def test_removed_student_is_disconnected(lecture, student, student2):
    with connect(student, lecture) as gone, connect(student2, lecture) as stays:
        until(gone, lambda state: True)
        with database.SessionLocal.begin() as db:
            db.query(models.StudentCourse).filter_by(student_email=STUDENT).delete()
        hub.kick(STUDENT, session_ids=[lecture])
        assert close_code(gone) == 4403
        until(stays, lambda state: True)
    with connect(student, lecture) as ws:
        assert close_code(ws) == 4403


def test_periodic_check_ends_an_expired_login(lecture, student, monkeypatch):
    monkeypatch.setattr(live, "RECHECK_SECONDS", 0.1)
    with connect(student, lecture) as ws:
        until(ws, lambda state: True)
        with database.SessionLocal.begin() as db:
            db.query(models.LoginSession).update({"expires": 1})
        assert close_code(ws) == 4401


def test_deleted_lecture_closes_the_room(lecture, student):
    with connect(student, lecture) as ws:
        until(ws, lambda state: True)
        with database.SessionLocal.begin() as db:
            db.delete(db.get(models.Session, lecture))
        hub.publish(lecture)
        assert close_code(ws) == 4404


# ---- What each screen receives ----
def test_slide_sync_and_reconnect(lecture, lecturer, student):
    path = f"/api/sessions/{lecture}/slide"
    with connect(student, lecture) as ws:
        assert ws.receive_json() == {"type": "me", "role": "student", "checked_in": False, "lost": False}
        assert until(ws, lambda state: True)["slide"] == 1
        post(lecturer, path, slide=3)
        until(ws, lambda state: state["slide"] == 3)
    with connect(student, lecture) as ws:
        assert until(ws, lambda state: True)["slide"] == 3
    assert student.post(path, json={"slide": 1}).status_code == 403
    for bad in (0, 4, -1):
        assert lecturer.post(path, json={"slide": bad}).status_code == 400
    assert lecturer.post(path, json={"slide": "x"}).status_code == 422
    with database.SessionLocal.begin() as db:
        db.get(models.Session, lecture).is_active = False
    assert lecturer.post(path, json={"slide": 1}).status_code == 409
    assert student.post(f"/api/sessions/{lecture}/lost", json={"lost": True}).status_code == 409


def test_concept_results_do_not_leak_through_any_screen(lecture, lecturer, student, student2):
    poll = post(lecturer, f"/api/sessions/{lecture}/polls", question="FIFO?", options=["Queue", "Stack"],
                is_concept=True, correct_option=0)["poll_id"]
    with connect(student, lecture) as phone, connect(lecturer, lecture, "projector") as projector, \
            connect(lecturer, lecture) as desk:
        def check(votes, number):
            for ws in (phone, projector):
                state = until(ws, lambda s: (s["polls"][0]["total_votes"], s["polls"][0]["round"]) == (votes, number))
                raw = json.dumps(state)
                for name in ("results", "first_results", "correct_option"):
                    assert f'"{name}": null' in raw and raw.count(f'"{name}"') == 1
            return until(desk, lambda s: (s["polls"][0]["total_votes"], s["polls"][0]["round"]) == (votes, number))

        post(student, f"/api/polls/{poll}/vote", option=1)
        post(student2, f"/api/polls/{poll}/vote", option=1)
        staff = check(2, 1)["polls"][0]
        assert staff["results"] == [0, 2] and staff["correct_option"] == 0
        post(lecturer, f"/api/polls/{poll}/revote")
        post(student, f"/api/polls/{poll}/vote", option=0)
        check(1, 2)
        post(lecturer, f"/api/polls/{poll}/close")
        for ws in (phone, projector):
            view = until(ws, lambda s: not s["polls"][0]["is_active"])["polls"][0]
            assert (view["results"], view["first_results"], view["correct_option"]) == ([1, 0], [0, 2], 0)


def test_projector_shows_no_personal_or_forum_content(lecture, lecturer, student):
    poll = post(lecturer, f"/api/sessions/{lecture}/polls", question="Ready?", options=["Yes", "No"])["poll_id"]
    post(student, f"/api/polls/{poll}/comments", message="SECRET-COMMENT")
    question = post(student, f"/api/sessions/{lecture}/forum", message="SECRET-QUESTION")["id"]
    post(lecturer, f"/api/forum/{question}/replies", message="SECRET-REPLY")
    with database.SessionLocal.begin() as db:
        db.add(models.AttendanceRecord(session_id=lecture, student_email=STUDENT, student_name="Noa Student"))
    with connect(lecturer, lecture, "projector") as ws, connect(student, lecture) as phone:
        assert ws.receive_json()["role"] == "projector"
        assert phone.receive_json()["checked_in"]
        state = until(ws, lambda s: s["online"] == 1)
        raw = json.dumps(state)
        for private in ("SECRET", "Noa", "Dana", "@", "comments", "lost"):
            assert private not in raw
        assert state["checked_in_count"] == 1 and state["polls"][0]["results"] == [0, 0]
        view = until(phone, lambda s: True)
        assert not {"online", "checked_in_count", "lost_count"} & view.keys()
        assert view["polls"][0]["comments"][0]["message"] == "SECRET-COMMENT"
        assert "SECRET-QUESTION" not in json.dumps(view)


def test_lost_is_an_anonymous_count(lecture, lecturer, student, student2, db):
    path = f"/api/sessions/{lecture}/lost"
    with connect(lecturer, lecture) as desk:
        for client in (student, student, student2):  # pressing twice counts once
            assert post(client, path, lost=True) == {"lost": True}
        state = until(desk, lambda s: s["lost_count"] == 2)
        raw = json.dumps(state)
        for private in ("@", "Noa", "Omer"):
            assert private not in raw
        assert signals.is_lost(lecture, STUDENT)
        assert STUDENT not in repr(vars(signals))
        with connect(student, lecture) as ws:
            assert ws.receive_json()["lost"]
            assert "lost" not in json.dumps(until(ws, lambda s: True))
        post(student, path, lost=False)
        until(desk, lambda s: s["lost_count"] == 1)
        post(lecturer, f"/api/sessions/{lecture}/slide", slide=2)
        until(desk, lambda s: s["slide"] == 2 and s["lost_count"] == 0)
    assert lecturer.post(path, json={"lost": True}).status_code == 403


@pytest.fixture
def class_of(sign_in):
    """class_of(n) enrolls and signs in n more students."""
    def make(count):
        emails = [f"extra{number}@example.com" for number in range(count)]
        with database.SessionLocal.begin() as db:
            for email in emails:
                db.add(models.User(email=email, name="Extra Student", role="student"))
                db.add(models.StudentCourse(student_email=email, course_id=COURSE))
        return [sign_in(email) for email in emails]
    return make


def peaks(client, lecture):
    slides = client.get(f"/api/sessions/{lecture}/question-heatmap").json()["slides"]
    return [item["lost_peak"] for item in slides]


def test_lost_peak_is_remembered_for_the_lecturer(lecture, lecturer, class_of, db):
    path, slide = f"/api/sessions/{lecture}/lost", f"/api/sessions/{lecture}/slide"
    students = class_of(4)
    for student in students[:2]:
        for _ in range(3):  # repeated taps
            post(student, path, lost=True, slide=1)
    with connect(students[0], lecture) as one, connect(students[0], lecture) as two:  # two tabs, then a reconnect
        assert one.receive_json()["lost"] and two.receive_json()["lost"]
        post(students[0], path, lost=True)
    assert peaks(lecturer, lecture) == [None, None, None] and db.query(models.SlidePulse).count() == 0
    post(students[2], path, lost=True)
    post(students[2], path, lost=True)
    assert peaks(lecturer, lecture) == [3, None, None]
    for student in students[:3]:
        post(student, path, lost=False)
    post(lecturer, slide, slide=2)
    signals.restart()  # what a restart does
    assert peaks(lecturer, lecture) == [3, None, None]
    post(lecturer, slide, slide=1)
    for student in students[:3]:
        post(student, path, lost=True)
    assert peaks(lecturer, lecture) == [3, None, None]
    post(students[3], path, lost=True)
    assert peaks(lecturer, lecture) == [4, None, None]

    raw = students[0].get(f"/api/sessions/{lecture}/question-heatmap").text
    assert "lost" not in raw and "peak" not in raw
    assert "peak" not in json.dumps(live.snapshot(lecture))
    columns = set(models.SlidePulse.__table__.columns.keys())
    assert columns <= {"id", "session_id", "slide", "peak"}  # no person and no time
    db.delete(db.get(models.Session, lecture))
    db.commit()
    assert db.query(models.SlidePulse).count() == 0


def test_lost_without_slides_stores_nothing(lecture, class_of, db):
    db.get(models.Session, lecture).slide_count = 0
    db.commit()
    for student in class_of(3):
        post(student, f"/api/sessions/{lecture}/lost", lost=True)
    assert signals.count(lecture) == 3 and db.query(models.SlidePulse).count() == 0


def test_late_tap_is_not_credited_to_the_next_slide(lecture, lecturer, class_of):
    path, slide = f"/api/sessions/{lecture}/lost", f"/api/sessions/{lecture}/slide"
    students = class_of(8)
    with ThreadPoolExecutor(9) as pool:  # every tap is about slide 1, the lecturer moves on meanwhile
        taps = [pool.submit(student.post, path, json={"lost": True, "slide": 1}) for student in students[:4]]
        move = pool.submit(lecturer.post, slide, json={"slide": 2})
        taps += [pool.submit(student.post, path, json={"lost": True, "slide": 1}) for student in students[4:]]
    accepted = [tap.result().status_code for tap in taps].count(200)
    assert move.result().status_code == 200
    assert all(tap.result().json()["detail"]["code"] == "SLIDE_CHANGED"
               for tap in taps if tap.result().status_code != 200)
    assert peaks(lecturer, lecture) == [accepted if accepted >= 3 else None, None, None]
    assert not signals.count(lecture)
    late = students[0].post(path, json={"lost": True, "slide": 1})
    assert late.status_code == 409 and not signals.count(lecture)
    assert post(students[0], path, lost=False, slide=1) == {"lost": False}


def test_forum_and_summary_revisions(lecture, lecturer, student):
    def revisions():
        view = live.snapshot(lecture)["student"]
        return view["forum_rev"], view["summary_rev"]

    seen = [revisions()]
    first, second = (post(student, f"/api/sessions/{lecture}/forum", message="Q")["id"] for _ in range(2))
    seen.append(revisions())
    for question in (first, second):
        post(lecturer, f"/api/forum/{question}/replies", message="A")
    post(student, f"/api/forum/{first}/status", status="got_it")
    post(student, f"/api/forum/{second}/status", status="unclear")
    seen.append(revisions())
    post(student, f"/api/forum/{first}/status", status="unclear")
    post(student, f"/api/forum/{second}/status", status="got_it")
    seen.append(revisions())
    assert len({forum for forum, _ in seen}) == 4 and len({summary for _, summary in seen}) == 1
    with database.SessionLocal.begin() as db:
        db.get(models.Session, lecture).transcript_summary = "Text"
    assert revisions()[1] != seen[0][1]


# ---- Slides and Zoom routes ----
def test_upload_slides(lecture, lecturer, student, outsider):
    path = f"/api/sessions/{lecture}/slides"
    deck = {"file": ("deck.pdf", DECK.read_bytes())}
    with database.SessionLocal.begin() as db:
        db.get(models.Session, lecture).slide_count = 0
    assert student.post(path, files=deck).status_code == 403
    assert lecturer.post(path, files={"file": ("deck.pdf", b"broken")}).status_code == 422
    assert student.get(path + "/1").status_code == 404
    with live.one_at_a_time("slides", lecture):
        assert lecturer.post(path, files=deck).status_code == 409
    with connect(student, lecture) as ws:
        assert lecturer.post(path, files=deck).json() == {"slide_count": 3}
        until(ws, lambda s: s["slide_count"] == 3)
    assert lecturer.post(path, files=deck).status_code == 409
    image = student.get(path + "/1")
    assert image.headers["content-type"] == "image/png" and image.content.startswith(b"\x89PNG")
    assert lecturer.get(path + "/4").status_code == student.get(path + "/0").status_code == 404
    assert outsider.get(path + "/1").status_code == 403
    summary = lecturer.get(f"/api/sessions/{lecture}/slide-summary").json()
    assert summary["method"] == "extractive" and [s["slide"] for s in summary["slides"]] == [1, 2, 3]
    assert outsider.get(f"/api/sessions/{lecture}/slide-summary").status_code == 403
    media.remove(lecture)
    assert student.get(path + "/1").status_code == 404


def test_students_cannot_look_ahead_during_the_lecture(lecture, lecturer, student):
    path = f"/api/sessions/{lecture}"
    with database.SessionLocal.begin() as db:
        db.get(models.Session, lecture).slide_count = 0
    assert lecturer.post(path + "/slides", files={"file": ("deck.pdf", DECK.read_bytes())}).status_code == 200

    def visible(client):
        images = [client.get(f"{path}/slides/{number}") for number in (1, 2, 3)]
        assert all(r.json()["detail"]["code"] == "NOT_SHOWN" for r in images if r.status_code == 403)
        text = [item["slide"] for item in client.get(path + "/slide-summary").json()["slides"]]
        shown = [number for number, r in enumerate(images, 1) if r.status_code == 200]
        assert shown == text
        return shown
    assert visible(student) == [1]
    # The projector window is the lecturer's login with ?view=projector, so it loads any slide at once.
    assert visible(lecturer) == [1, 2, 3]
    post(lecturer, path + "/slide", slide=2)
    post(lecturer, path + "/slide", slide=1)
    assert visible(student) == [1, 2]  # going back does not hide what was shown
    with connect(student, lecture) as phone, connect(lecturer, lecture, "projector") as projector, \
            connect(lecturer, lecture) as desk:
        for ws in (phone, projector, desk):
            assert until(ws, lambda s: True)["max_slide"] == 2
        post(lecturer, path + "/slide", slide=3)
        for ws, client in ((phone, student), (projector, lecturer)):
            state = until(ws, lambda s: s["slide"] == 3)
            assert state["max_slide"] == 3
            assert client.get(f"{path}/slides/3").status_code == 200  # ready when the screen hears about it
    with database.SessionLocal.begin() as db:
        row = db.get(models.Session, lecture)
        row.slide = row.max_slide = 1
    assert visible(student) == [1]
    with database.SessionLocal.begin() as db:
        db.get(models.Session, lecture).is_active = False
    assert visible(student) == [1, 2, 3]
    media.remove(lecture)


def test_zoom_link(lecture, lecturer, student, monkeypatch):
    path = f"/api/sessions/{lecture}/zoom"
    assert student.post(path).status_code == 403
    assert lecturer.post(path).status_code == 503
    calls = []
    monkeypatch.setattr(media, "create_meeting", lambda title: calls.append(title) or ("77", "https://zoom.us/j/77"))
    for _ in range(2):
        assert lecturer.post(path).json() == {"zoom_url": "https://zoom.us/j/77"}
    assert calls == ["Trees"]
    assert live.snapshot(lecture)["student"]["zoom_url"] == "https://zoom.us/j/77"
