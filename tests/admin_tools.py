"""What the tests of the admin portal share. The administrator here is a made-up address."""
from fastapi.testclient import TestClient

import main
from backend.accounts import auth

ADMIN = "admin@smartclass.example.org"
PROF, LEARNER = "prof@uni.example.org", "learner@uni.example.org"


def browser(app):
    """A separate browser of the running application."""
    client = TestClient(main.app)
    client.portal = app.portal
    return client


def code_for(client, email):
    """None: the site did not send a code. The answer that the person sees is the same."""
    auth._last_code.clear()
    answer = client.post("/api/auth/request-otp", json={"email": email})
    assert answer.status_code == 200, answer.text
    return answer.json().get("demo_code")


def enter(app, email):
    """The answer to a correct code in a new browser, and that browser."""
    client = browser(app)
    return client.post("/api/auth/verify-otp", json={"email": email, "code": code_for(client, email)}), client


def can_sign_in(app, email):
    client = browser(app)
    code = code_for(client, email)
    return code is not None and client.post("/api/auth/verify-otp", json={"email": email, "code": code}).status_code == 200


def institution(admin, name="Ariel University", **more):
    answer = admin.post("/api/admin/institutions", json={"name": name, **more})
    assert answer.status_code == 200, answer.text
    return answer.json()["id"]


def person(admin, place, email=LEARNER, role="student", name="Noa Levi", **more):
    answer = admin.post("/api/admin/users", json={"name": name, "email": email, "role": role, "institution_id": place, **more})
    assert answer.status_code == 200, answer.text
    return answer.json()["id"]


def find(admin, email):
    return next(row for row in admin.get("/api/admin/users", params={"q": email}).json()["items"] if row["email"] == email)
