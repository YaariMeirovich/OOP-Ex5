"""Signing in with a code by email on a public site, in a real browser. The mail service is a stand-in: nothing is sent."""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from .conftest import Server, sideways

NEW, LISTED, LECTURER = "noa@place.example.com", "listed@place.example.com", "lecturer2@example.com"
WRONG = "הקוד שגוי או שפג תוקפו. בדקו אותו או בקשו קוד חדש"


class MailSite(Server):
    app = "tests.browser.mail_app:app"

    def __init__(self, **settings):
        super().__init__(DEMO="0", JWT_SECRET="", RAILWAY_PROJECT_ID="test", PUBLIC_TEST_LEARNERS="1",
                         BREVO_API_KEY="stand-in-key", EMAIL_FROM="SmartClass <codes@example.com>", **settings)
        self.pages, self.passed = [], 0

    def mails(self):
        file = Path(self.data, "sent.jsonl")
        return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] if file.exists() else []

    def code(self, email, number=1):
        """The code in the email with this number; it is sent after the answer to the page."""
        for _ in range(50):
            mine = [mail for mail in self.mails() if mail["to"] == [{"email": email}]]
            if len(mine) >= number:
                return re.search(r"code is (\d{8})\.", mine[number - 1]["textContent"])[1]
            self.pages[0].wait_for_timeout(100)
        raise AssertionError(f"No email number {number} to {email}")

    def wait(self, seconds):
        """Time passes for the server and for every open page."""
        self.passed += seconds
        Path(self.data, "later.txt").write_text(str(self.passed))
        for page in self.pages:
            page.clock.fast_forward(seconds * 1000)


@pytest.fixture
def site(request):
    running = MailSite(**getattr(request, "param", {}))
    yield running
    running.stop()


@pytest.fixture
def visit(chromium, site):
    contexts, problems = [], []

    def make(path="/"):
        context = chromium.new_context(viewport={"width": 390, "height": 844}, locale="en-US")
        contexts.append(context)
        context.route(lambda url: not url.startswith((site.url, "data:", "blob:")), lambda route: route.abort())
        page = context.new_page()
        page.set_default_timeout(10_000)
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.clock.install()
        site.pages.append(page)
        page.goto(site.url + path)
        page.click(".login-lang")
        expect(page.locator("#try-student")).to_be_visible()
        return page
    yield make
    for context in contexts:
        context.close()
    assert not problems


def ask(page, email):
    page.fill("#email-input", email)
    page.click("#otp-request")
    expect(page.locator("#otp-input")).to_be_focused()


def other(code):
    return "00000000" if code != "00000000" else "11111111"


def sign_in(page, code):
    page.fill("#otp-input", code)
    page.press("#otp-input", "Enter")


@pytest.mark.parametrize("site", [{"OPEN_STUDENT_SIGNUP": "1"}], indirect=True)
def test_a_new_student_signs_in_with_a_code_from_the_email(site, visit):
    page = visit()
    message = page.locator("#login-msg")
    ask(page, NEW)
    expect(message).to_contain_text("חפשו קוד בן 8 ספרות")
    first = site.code(NEW)
    mail = site.mails()[0]
    assert mail["url"] == "https://api.brevo.com/v3/smtp/email" and mail["key"] == "stand-in-key"
    assert mail["sender"] == {"name": "SmartClass", "email": "codes@example.com"}
    assert first not in page.content() and page.is_hidden("#demo-code")  # only the email has it
    expect(page.locator("#otp-resend")).to_be_disabled()
    page.click("#otp-request")
    expect(message).to_have_text(re.compile("אפשר לבקש קוד חדש בעוד"))
    sign_in(page, other(first))
    expect(message).to_have_text(WRONG)
    assert sideways(page) <= 0

    site.wait(61)
    page.click("#otp-resend")
    second = site.code(NEW, 2)
    if first != second:
        sign_in(page, first)  # a new code cancels the one before it
        expect(message).to_have_text(WRONG)
    site.wait(301)
    expect(message).to_have_text("פג תוקף קוד האימות. בקשו קוד חדש.")
    expect(page.locator("#otp-signin")).to_be_disabled()
    late = page.request.post(site.url + "/api/auth/verify-otp", data={"email": NEW, "code": second})
    assert late.status == 401  # the server refuses it too

    page.click("#otp-resend")
    third = site.code(NEW, 3)
    page.fill("#signup-name", "נועה כהן")
    sign_in(page, third)
    expect(page.locator("#badge-name")).to_have_text("נועה כהן")
    expect(page.locator("#badge-role")).to_have_text("סטודנט")
    expect(page.locator("#dashboard-section h1")).to_be_focused()  # the keyboard goes on from the sign-in
    page.reload()
    expect(page.locator("#dashboard-user-name")).to_have_text("נועה כהן")


@pytest.mark.parametrize("site", [{"OPEN_STUDENT_SIGNUP": "1"}], indirect=True)
def test_enter_twice_sends_one_request(site, visit):
    """The second Enter used to ask again, and its refusal covered the answer of the first."""
    page = visit()
    sent = []
    page.on("request", lambda request: request.method == "POST" and "/api/auth/" in request.url and sent.append(request.url.rsplit("/", 1)[1]))
    twice = """id => [1, 2].forEach(() => document.getElementById(id).dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true, cancelable: true})))"""
    page.fill("#email-input", NEW)
    page.evaluate(twice, "email-input")
    expect(page.locator("#login-msg")).to_contain_text("חפשו קוד בן 8 ספרות")
    page.fill("#otp-input", site.code(NEW))
    page.evaluate(twice, "otp-input")
    expect(page.locator("#badge-role")).to_have_text("סטודנט")
    assert sent == ["request-otp", "verify-otp"]


def test_only_listed_people_sign_in_and_the_answers_are_the_same(site, visit):
    """Without open sign-up: a lecturer of the roster, and a student whose email the lecturer added to a course."""
    teacher = visit()
    ask(teacher, LECTURER)
    sign_in(teacher, site.code(LECTURER))
    teacher.wait_for_selector("#dashboard-section:not(.hidden)")
    added = teacher.request.post(site.url + "/api/courses/CRS-202/students", data={"emails": [LISTED]})
    assert added.ok, added.text()

    said = []
    for email in ("stranger@place.example.com", LISTED):
        page = visit()
        ask(page, email)
        sign_in(page, "00000000" if email != LISTED else other(site.code(LISTED)))
        expect(page.locator("#login-msg")).to_have_text(WRONG)
        page.reload()
        expect(page.locator("#mail-on")).to_be_visible()
        ask(page, email)
        expect(page.locator("#login-msg")).to_have_text("חכו דקה לפני בקשת קוד חדש")
        said.append(page.inner_text("#email-way"))
    assert said[0].replace("stranger", "listed") == said[1]
    assert {mail["to"][0]["email"] for mail in site.mails()} == {LECTURER, LISTED}
    sign_in(page, site.code(LISTED))  # the code from before the reload still works
    expect(page.locator(".course-card")).to_have_count(1)


def test_a_second_visit_asks_only_for_the_page_itself(chromium):
    site = MailSite()
    context = chromium.new_context()
    try:
        page = context.new_page()
        site.pages.append(page)
        page.goto(site.url)
        page.wait_for_load_state("networkidle")
        page.goto(site.url)
        page.wait_for_load_state("networkidle")
        asked = page.evaluate("performance.getEntriesByType('resource').filter(file => file.name.includes('/static/') && file.transferSize > 0).map(file => file.name)")
        assert not [name for name in asked if name.endswith((".woff2",)) or "?v=" in name], asked
    finally:
        context.close()
        site.stop()


def test_a_code_works_when_its_answer_was_lost(site, visit):
    """The second code was sent, but the page never heard about it. The clock of the first one must not refuse it."""
    page = visit()
    ask(page, LECTURER)
    site.code(LECTURER)
    site.wait(301)
    expect(page.locator("#otp-signin")).to_be_disabled()
    lost = "**/api/auth/request-otp"
    page.route(lost, lambda route: (route.fetch(), route.abort()))
    page.click("#otp-resend")
    second = site.code(LECTURER, 2)
    expect(page.locator("#login-msg")).to_contain_text("אין חיבור")
    page.unroute(lost)
    page.click("#otp-resend")
    expect(page.locator("#login-msg")).to_contain_text("דקה")
    expect(page.locator("#otp-timer-box")).to_be_hidden()
    sign_in(page, second)
    page.wait_for_selector("#dashboard-section:not(.hidden)")
