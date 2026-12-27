"""Every test run uses a temporary data folder and demo mode. No email, AI or Zoom call can leave the machine."""
import os
import sys
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["SMARTCLASS_DATA_DIR"] = tempfile.mkdtemp(prefix="smartclass-test-")
os.environ["DEMO"] = "1"
os.environ["DEMO_USE_SERVICES"] = "1"  # the services below are replaced by fakes
os.environ["JWT_SECRET"] = "test-only-secret-test-only-secret-1234"
for name in list(os.environ):
    if name.startswith(("GEMINI_", "GOOGLE_API", "ZOOM_", "SMTP_", "RESEND_", "BREVO_", "RAILWAY_")) or name in (
            "PUBLIC_URL", "EMAIL_FROM", "INSTRUCTOR_INVITE_CODE", "LEARNER_INVITE_CODE", "PUBLIC_TEST_LEARNERS", "PUBLIC_TEST_INSTRUCTOR",
            "OPEN_STUDENT_SIGNUP", "SUPER_ADMIN_EMAIL", "SUPER_ADMIN_NAME", "ADMIN_MANAGED_ACCESS", "MEMBERS_SYNC_KEY", "EMAIL_DAILY_LIMIT", "DEMO_LANGUAGE"):
        del os.environ[name]

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.accounts import auth, limits  # noqa: E402
from backend.core import database  # noqa: E402
import main  # noqa: E402
from backend.core import models  # noqa: E402

LECTURER, STUDENT, STUDENT2 = "lecturer@example.com", "student@example.com", "student2@example.com"
OUTSIDER, OTHER_LECTURER = "outsider@example.com", "lecturer2@example.com"
COURSE = "CRS-101"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """A test that forgets to replace an external call fails instead of using the network."""
    def blocked(self, request):
        raise AssertionError(f"Unexpected network call to {request.url.host}")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", blocked)


@pytest.fixture
def app():
    """The running application on an empty database with the demo roster and two extra accounts."""
    database.Base.metadata.drop_all(database.engine)
    shutil.rmtree(database.DATA_DIR / "media", ignore_errors=True)  # lecture numbers start again at 1
    auth._last_code.clear()
    limits._recent.clear()
    with TestClient(main.app) as client:
        with database.SessionLocal.begin() as db:
            db.add(models.User(email=OUTSIDER, name="Not Enrolled", role="student"))
            db.add(models.User(email=OTHER_LECTURER, name="Other Lecturer", role="lecturer"))
        yield client


@pytest.fixture
def sign_in(app):
    """sign_in(email) returns a separate browser (own cookie jar) signed in through the real API.

    It shares the running application, so WebSocket updates reach every client."""
    def make(email):
        client = TestClient(main.app)
        client.portal = app.portal  # same event loop as the hub
        code = client.post("/api/auth/request-otp", json={"email": email}).json()["demo_code"]
        assert client.post("/api/auth/verify-otp", json={"email": email, "code": code}).status_code == 200
        return client
    return make


@pytest.fixture
def lecturer(sign_in):
    return sign_in(LECTURER)


@pytest.fixture
def student(sign_in):
    return sign_in(STUDENT)


@pytest.fixture
def student2(sign_in):
    return sign_in(STUDENT2)


@pytest.fixture
def outsider(sign_in):
    return sign_in(OUTSIDER)


@pytest.fixture
def other_lecturer(sign_in):
    return sign_in(OTHER_LECTURER)


@pytest.fixture
def lecture(lecturer):
    """Id of a live lecture in the demo course."""
    return lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]


@pytest.fixture
def db(app):
    with database.SessionLocal() as session:
        yield session


@pytest.fixture
def admin(app, monkeypatch):
    """A browser of the administrator, signed in with a code like everybody else."""
    from admin_tools import ADMIN, enter
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", ADMIN)
    answer, client = enter(app, ADMIN)
    assert answer.json() == {"administrator": True}
    return client
