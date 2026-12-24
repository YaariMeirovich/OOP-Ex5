from conftest import LECTURER


def test_application_starts_and_signs_in(lecturer):
    assert lecturer.get("/api/auth/me").json() == {"email": LECTURER, "name": "Dana Lecturer", "role": "lecturer"}


def test_health_never_reports_secrets(app):
    assert app.get("/api/health").json() == {"ok": True, "demo": True, "email": False, "invites": False, "signup": False,
                                            "gemini": False, "zoom": False}


def test_cross_site_write_is_blocked(app):
    response = app.post("/api/auth/request-otp", json={"email": LECTURER}, headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
