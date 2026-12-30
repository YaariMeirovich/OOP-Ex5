"""Browser tests: the real server in its own process and real Chromium pages. Every test has its own data folder."""
import io
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pypdfium2
import pytest
import zxingcpp
from PIL import Image, ImageDraw
from playwright.sync_api import Error, Frame, Page, TimeoutError, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
COURSE = "CRS-101"
PEOPLE = """email,name,course_id,course_title,role
lecturer2@example.com,Other Lecturer,CRS-202,Another course,lecturer
outsider@example.com,Not Enrolled,CRS-202,Another course,student
extra1@example.com,Extra One,CRS-202,Another course,student
extra2@example.com,Extra Two,CRS-202,Another course,student
"""


def wait_for_function(view, expression, arg=None, timeout=10_000):
    """Playwright's own wait uses eval() inside the page, and our Content-Security-Policy refuses eval() for everybody.
    This one asks from outside, so the pages are tested with the same policy that visitors get."""
    end = time.monotonic() + timeout / 1000
    while True:
        try:
            if view.evaluate(expression, arg):
                return
            problem = "it stayed false"
        except TimeoutError:
            raise
        except Error as error:  # the page is changing, or the element is not there yet
            problem = error.message
        if time.monotonic() > end:
            raise TimeoutError(f"Waited {timeout} ms for {expression}: {problem}")
        (view if isinstance(view, Page) else view.page).wait_for_timeout(30)


Page.wait_for_function = Frame.wait_for_function = wait_for_function


class Server:
    app = "main:app"

    def __init__(self, **settings):
        self.data = tempfile.mkdtemp(prefix="smartclass-browser-")
        self.env = {name: value for name, value in os.environ.items()
                    if not name.startswith(("GEMINI_", "GOOGLE_API", "ZOOM_", "SMTP_", "RESEND_", "BREVO_", "RAILWAY_"))
                    and name not in ("PUBLIC_URL", "EMAIL_FROM", "INSTRUCTOR_INVITE_CODE", "LEARNER_INVITE_CODE",
                                     "PUBLIC_TEST_LEARNERS", "PUBLIC_TEST_INSTRUCTOR", "OPEN_STUDENT_SIGNUP", "SUPER_ADMIN_EMAIL", "SUPER_ADMIN_NAME", "ADMIN_MANAGED_ACCESS", "MEMBERS_SYNC_KEY", "EMAIL_DAILY_LIMIT", "DEMO_LANGUAGE")}
        self.env.update(SMARTCLASS_DATA_DIR=self.data, DEMO="1", PYTHONIOENCODING="utf-8",
                        JWT_SECRET="test-only-secret-test-only-secret-1234", RAILWAY_VOLUME_MOUNT_PATH=self.data)
        self.env.update(settings)
        roster = Path(self.data, "people.csv")
        roster.write_text(PEOPLE, encoding="utf-8")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.url = f"http://localhost:{self.port}"
        # The same tests run on every look: TEST_THEME=light, future or classic.
        subprocess.run([sys.executable, "manage.py", "theme", os.getenv("TEST_THEME", "light")], cwd=ROOT, env=self.env,
                       check=True, capture_output=True)
        self.start()  # loads the demo roster into the empty database
        subprocess.run([sys.executable, "manage.py", "roster", str(roster)], cwd=ROOT, env=self.env, check=True,
                       capture_output=True)

    def start(self):
        self.log = open(Path(self.data, "server.log"), "ab")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", self.app, "--port", str(self.port), "--log-level", "warning"],
            cwd=ROOT, env=self.env, stdout=self.log, stderr=self.log)
        for _ in range(150):
            try:
                if httpx.get(f"{self.url}/api/health", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.1)
        raise RuntimeError(Path(self.data, "server.log").read_text(encoding="utf-8", errors="replace")[-2000:])

    def stop(self):
        self.process.kill()
        self.process.wait()
        self.log.close()


@pytest.fixture(autouse=True)
def no_network():
    """The API tests block the network inside this process; here the server is a real one on localhost."""


@pytest.fixture(scope="session")
def chromium():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(
                args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        except Error as error:
            if os.getenv("REQUIRE_BROWSER"):
                raise
            pytest.skip(f"Chromium is not installed: {error.message.splitlines()[0]}")
        yield browser
        browser.close()


@pytest.fixture
def server():
    running = Server()
    yield running
    running.stop()


KNOWN = ("lecturer@example.com", "student@example.com", "student2@example.com", "student3@example.com")


@pytest.fixture
def people(chromium, server):
    """people(email, phone=, hebrew=) opens a signed-in page. Any JavaScript error fails the test."""
    contexts, problems = [], []

    def make(email=None, phone=False, hebrew=False, path="/", tour=False, zone=None):
        context = chromium.new_context(viewport={"width": 375, "height": 780} if phone else {"width": 1300, "height": 850},
                                       locale="en-US", accept_downloads=True, timezone_id=zone)
        contexts.append(context)
        # Only this server: the fonts and anything else outside the computer are not needed.
        context.route(re.compile(rf"^https?://(?!localhost:{server.port}|127\.0\.0\.1:{server.port})"),
                      lambda route: route.abort())
        if email:
            code = context.request.post(f"{server.url}/api/auth/request-otp", data={"email": email}).json()["demo_code"]
            assert context.request.post(f"{server.url}/api/auth/verify-otp", data={"email": email, "code": code}).ok
            context.add_init_script("localStorage.setItem('smartclass-signed-in', '1')")
        if not tour:  # these people already know the site: the quick tour has its own tests, in test_tour.py
            context.add_init_script("[%s].forEach(who => localStorage.setItem(`smartclass-tour:${who}`, 'skipped'))" % ", ".join(
                repr(who) for who in {email or "", *KNOWN}))
        page = context.new_page()
        page.set_default_timeout(10_000)
        page.on("pageerror", lambda error: problems.append(f"{email}: {error}"))
        page.on("dialog", lambda dialog: (problems.append(f"A window of the browser: {dialog.message}"), dialog.accept()))
        page.goto(server.url + path)
        if email:
            page.wait_for_selector("#dashboard-section:not(.hidden), #session-view-section:not(.hidden)")
        if hebrew:
            page.evaluate("SC_I18N.toggle()")
            assert page.get_attribute("html", "dir") == "rtl"
        return page
    yield make
    for context in contexts:
        context.close()
    assert not problems, problems


@pytest.fixture
def api(server):
    """api(page, method, path, body) calls the API as the person signed in on that page."""
    def call(page, method, path, body=None, status=200):
        answer = page.request.fetch(server.url + path, method=method, data=body)
        assert answer.status == status, (path, answer.status, answer.text()[:300])
        return answer.json() if "json" in answer.headers.get("content-type", "") else answer.body()
    return call


def make_pdf(pages):
    """A real PDF whose pages have different colours and big numbers."""
    images = []
    for number in range(1, pages + 1):
        image = Image.new("RGB", (960, 540), (40 * number % 256, 90, 140))
        ImageDraw.Draw(image).text((420, 200), str(number), fill="white", font_size=140)
        images.append(image)
    file = io.BytesIO()
    images[0].save(file, "PDF", save_all=True, append_images=images[1:])
    assert len(pypdfium2.PdfDocument(file.getvalue())) == pages
    return file.getvalue()


@pytest.fixture
def classroom(people, api):
    """A live lecture in the demo course: the lecturer's page and its id."""
    lecturer = people("lecturer@example.com")
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]

    def slides(pages=5):
        answer = lecturer.request.post(lecturer.url.split("/#")[0].rstrip("/") + f"/api/sessions/{lecture}/slides", multipart={
            "file": {"name": "slides.pdf", "mimeType": "application/pdf", "buffer": make_pdf(pages)}})
        assert answer.ok, answer.text()
    return SimpleNamespace(lecturer=lecturer, id=lecture, slides=slides)


def open_checkin(page, lecture):
    """Open a lecture as people first see it: a student who has to check in sees only that."""
    page.evaluate("id => openLecture(id)", lecture)
    page.wait_for_selector("#session-view-section:not(.hidden)")


def open_lecture(page, lecture):
    """Open a lecture and go in. A student who did not check in presses "Continue without checking in"."""
    open_checkin(page, lecture)
    if page.is_visible("#checkin-later"):
        page.click("#checkin-later")
        page.wait_for_selector("#session-view-section:not(.checking-in)")


def agree(page):
    """Say yes to the question on the screen, and return what it asked."""
    page.wait_for_selector("#sure-overlay:not(.hidden)")
    question = page.inner_text("#sure-title") + "\n" + page.inner_text("#sure-text")
    page.click("#sure-yes")
    return question


def read_qr(page, selector):
    """Decode the picture that people see, with a different library from the one that drew it."""
    page.wait_for_function("s => { const i = document.querySelector(s); return i && i.naturalWidth > 50; }", arg=selector)
    for _ in range(10):  # a picture taken exactly while the code changes cannot be read, like in class
        found = zxingcpp.read_barcodes(Image.open(io.BytesIO(page.locator(selector).screenshot())).convert("L"))
        if found:
            return found[0].text
        page.wait_for_timeout(200)
    raise AssertionError("The QR on the screen could not be read")


def sideways(page):
    """How many pixels the page is wider than the screen; 0 is right."""
    return page.evaluate("document.documentElement.scrollWidth - innerWidth")
