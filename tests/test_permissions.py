"""Sweeps every route of the application, so a new route without a permission check fails here."""
import re

import pytest
from conftest import COURSE, STUDENT
from fastapi.routing import APIRoute
from starlette.websockets import WebSocketDisconnect

import main
from backend.core import config, models

PUBLIC = {"/", "/projector", "/mobile-photo", "/api/health", "/api/auth/request-otp", "/api/auth/verify-otp", "/api/auth/invite",
          "/api/auth/logout", "/api/institution/members", "/api/zoom/webhook"}
# Reachable without a course: each returns or changes only the caller's own data.
OWN_DATA = {"/api/join-requests", "/api/auth/me", "/api/courses", "/api/courses/join", "/api/notifications", "/api/notifications/read-all"}
DECK = config.EXAMPLES / "demo.pdf"


def routes():
    def walk(items, prefix=""):
        for item in items:
            if isinstance(item, APIRoute):
                yield prefix + item.path, item
            elif hasattr(item, "routes"):
                yield from walk(item.routes, prefix)
    found = [(path, method) for path, route in walk(main.app.routes) for method in route.methods]
    if len(found) < 40:  # newer FastAPI versions keep included routers nested; the schema lists them all
        found = [(path, method.upper()) for path, item in main.app.openapi()["paths"].items() for method in item]
    return sorted(set(found))


# Valid bodies, so that a refusal comes from the permission check and not from validation.
BODIES = {
    "/parts": {"kind": "talk", "title": "x", "minutes": 5}, "PATCH /api/parts/": {"kind": "talk", "title": "x", "minutes": 5},
    "PUT /api/sessions/{session_id}/visit": {"slides": [1]}, "/order": {"ids": []}, "/leave": {"to": "drop"}, "/signal": {"state": "done"},
    "/promises/{promise_id}/answer": {"text": "x"}, "/promises": {"text": "x"}, "/promise": {"on": True}, "/wait": {"on": True},
    "PUT /api/courses/{course_id}/prep": {"goal": "x"}, "/prep/answer": {"prep_id": 1, "needs": []},
    "PUT /api/sessions/{session_id}/another-look/{slide}": {"action": "clear", "version": "x"},
    "PUT /api/sessions/{session_id}/another-look/{slide}/ask": {},
    "PUT /api/sessions/{session_id}/notes/{slide}": {"text": "x"}, "/answer": {"option": 0},
    "PATCH /api/polls/{poll_id}/practice": {"in_practice": False},
    "/plan": {"kind": "own", "label": "x"}, "PATCH /api/plan/": {"done": True},
    "PATCH /api/courses/": {"title": "x"}, "/students": {"email": STUDENT}, "/join-requests": {"email": STUDENT, "approve": True},
    "/sessions/start": {"course_id": COURSE}, "/qr-control": {"enabled": True}, "/headcount": {"people": 3},
    "/approve": {"approve_mismatch": True}, "/close": {"approve_mismatch": True}, "PATCH /api/sessions/": {"title": "x"},
    "/attendance/scan": {"qr_code": "QR-00000000"}, "/forum": {"message": "x"}, "/replies": {"message": "x"},
    "/me-too": {"on": True},
    "/checks/{poll_id}/decide": {"decision": "clear"},  # before "/decide", which ends the same way
    "/from-home": {"number": "0000"}, "/exceptions": {"email": STUDENT, "kind": "late"}, "/decide": {"ids": [1], "accept": True},
    "/status": {"status": "got_it"}, "/polls": {"question": "x", "options": ["a", "b"]}, "/vote": {"option": 0},
    "/check": {"slide": 1, "question": "x", "options": ["a", "b"], "correct_option": 0},
    "/comments": {"message": "x"}, "/slide": {"slide": 1}, "/lost": {"lost": True}, "/summary": {"text": "x"},
    "/grade": {"grade": "90", "approved": True, "version": "x"}, "/read-course": {"course_id": COURSE},
}


@pytest.fixture
def world(lecturer, student, lecture, db):
    """One of everything in the demo course. Returns the values for the path parameters."""
    lecturer.post(f"/api/sessions/{lecture}/slides", files={"file": ("d.pdf", DECK.read_bytes(), "application/pdf")})
    student.post(f"/api/sessions/{lecture}/forum", json={"message": "private question"})
    lecturer.post(f"/api/sessions/{lecture}/polls", json={"question": "Q", "options": ["a", "b"]})
    lecturer.post(f"/api/courses/{COURSE}/assignments",
                  data={"title": "HW", "description": "Do it", "due_date": "2030-01-01"},
                  files={"file": ("brief.txt", b"brief", "text/plain")})
    assignment = lecturer.get(f"/api/courses/{COURSE}/assignments").json()
    assert assignment, "the assignment must exist or the sweep proves nothing"
    sent = student.post("/api/assignments/1/submissions", files={"files": ("a.txt", b"answer", "text/plain")})
    assert sent.status_code == 200, sent.text
    # An approved version and a newer one, so the routes for older versions have something to protect.
    db.query(models.Submission).update({"final_grade_approved": True, "llm_grade": "90"})
    db.commit()
    assert student.post("/api/assignments/1/submissions", files={"files": ("b.txt", b"newer", "text/plain")}).status_code == 200
    for path in ("assignments/1/reference", "submissions/1/previous-file", "submissions/1/compare"):
        assert lecturer.get(f"/api/{path}").status_code == 200, path
    assert lecturer.put(f"/api/courses/{COURSE}/prep", json={"goal": "Read"}).status_code == 200
    assert lecturer.post(f"/api/courses/{COURSE}/plan", json={"kind": "own", "label": "x"}).status_code == 200
    assert lecturer.post(f"/api/courses/{COURSE}/promises", json={"text": "x"}).status_code == 200
    assert lecturer.post(f"/api/courses/{COURSE}/parts", json={**BODIES["/parts"], "session_id": lecture}).status_code == 200
    return {"course_id": COURSE, "email": STUDENT, "slide": 1, "page": 1, "number": 1, "n": 1, "session_id": lecture}


def call(client, path, method, world):
    url = re.sub(r"{(\w+)[^}]*}", lambda m: str(world.get(m[1], 1)), path)
    if method in ("POST", "PATCH", "PUT"):
        body = next((dict(b) for key, b in BODIES.items() if f"{method} {path}".endswith(key) or
                     (key[0] == "P" and f"{method} {path}".startswith(key) and path.count("/") == 3)), None)
        if path.endswith("/attendance/scan"):
            body["session_id"] = world["session_id"]
        if path.endswith("/photos"):
            return client.post(url, data={"consent": "true"}, files={"files": ("a.png", b"x", "image/png")})
        if path.endswith("/slides"):
            return client.post(url, files={"file": ("d.pdf", b"x", "application/pdf")})
        if path.endswith("/submissions"):
            return client.post(url, files={"files": ("a.txt", b"x", "text/plain")})
        if path.endswith("/summarize-video"):
            return client.post(url, data={"video_url": "https://youtu.be/x"})
        if path.endswith("/assignments") or path == "/api/assignments/{assignment_id}":
            return client.request(method, url, data={"title": "x", "description": "x", "due_date": "2030-01-01"})
        return client.request(method, url, json=body or {})
    return client.request(method, url)


def test_every_private_route_needs_a_sign_in(app, world):
    app.cookies.clear()
    open_routes = [(m, p) for p, m in routes() if p not in PUBLIC and call(app, p, m, world).status_code != 401]
    # The phone photo link works with its own token instead of a sign-in; without it the answer is a refusal.
    assert [r for r in open_routes if not r[1].endswith("/photos")] == []
    assert call(app, "/api/sessions/{session_id}/photos", "POST", world).status_code in (401, 403)


def test_outsider_who_guessed_the_course_id_gets_nothing(outsider, world):
    assert outsider.post("/api/courses/join", json={"course_id": COURSE}).json()["status"] == "requested"
    reached = {(m, p): r.status_code for p, m in routes() if p not in PUBLIC | OWN_DATA
               for r in [call(outsider, p, m, world)] if r.status_code not in (403, 404)}
    assert reached == {}
    assert outsider.get("/api/courses").json() == []
    with pytest.raises(WebSocketDisconnect) as closed, \
            outsider.websocket_connect(f"/ws/sessions/{world['session_id']}") as socket:
        socket.receive_json()
    assert closed.value.code == 4403


def test_another_courses_lecturer_gets_nothing(other_lecturer, world):
    reached = {(m, p): r.status_code for p, m in routes() if p not in PUBLIC | OWN_DATA
               for r in [call(other_lecturer, p, m, world)] if r.status_code not in (403, 404)}
    assert reached == {}


def test_the_sweep_is_not_fooled_by_missing_objects(outsider, other_lecturer, world):
    """These routes answer 404 when their object is missing. Here it exists, so only the permission check can refuse."""
    paths = [("GET", "/api/assignments/{assignment_id}/reference"), ("GET", "/api/submissions/{submission_id}/previous-file"),
             ("GET", "/api/submissions/{submission_id}/compare")]
    for person in (outsider, other_lecturer):
        assert [call(person, path, method, world).status_code for method, path in paths] == [403] * 3
    assert outsider.post("/api/courses/join", json={"course_id": COURSE}).json()["status"] == "requested"
    answer = other_lecturer.post(f"/api/courses/{COURSE}/join-requests", json={"email": "outsider@example.com", "approve": True})
    assert answer.status_code == 403 and outsider.get("/api/courses").json() == []
