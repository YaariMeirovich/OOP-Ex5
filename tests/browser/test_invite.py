"""The public test site: private invite codes in a real browser, and a restart in the middle of a lecture."""
import os

import pytest
from playwright.sync_api import expect

from .conftest import Server

TEACHER_CODE, LEARNER_CODE = "teacher-code-for-tests-only", "learner-code-for-tests-only"


@pytest.fixture
def public_site():
    running = Server(DEMO="0", JWT_SECRET="", RAILWAY_PROJECT_ID="test", INSTRUCTOR_INVITE_CODE=TEACHER_CODE,
                     LEARNER_INVITE_CODE=LEARNER_CODE)
    yield running
    running.stop()


@pytest.fixture
def visitor(chromium, public_site):
    contexts, problems = [], []

    def make(phone=False):
        context = chromium.new_context(viewport={"width": 375, "height": 780} if phone else {"width": 1300, "height": 850},
                                       locale="en-US")
        contexts.append(context)
        context.route(lambda url: not url.startswith((public_site.url, "data:", "blob:")), lambda route: route.abort())
        page = context.new_page()
        page.set_default_timeout(10_000)
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.goto(public_site.url)
        return page
    yield make
    for context in contexts:
        context.close()
    assert not problems


def enter(page, account, code):
    page.select_option("#invite-account", account)
    page.fill("#invite-code", code)
    page.click("#invite-signin")


def test_invite_codes_open_a_lecture_that_survives_a_restart(visitor, public_site):
    teacher, learner = visitor(), visitor(phone=True)
    # Without email the panel is open at once, and no code is ever shown.
    expect(teacher.locator("#invite-box")).to_be_visible()
    expect(teacher.locator("#demo-note")).to_be_hidden()
    enter(teacher, "instructor", LEARNER_CODE)
    expect(teacher.locator("#invite-msg")).to_have_text("This invite code does not open this account")
    if os.getenv("SHOTS"):
        teacher.screenshot(path=os.path.join(os.environ["SHOTS"], "login.png"))
    enter(teacher, "instructor", TEACHER_CODE)
    teacher.click(".course-card .course-title")
    teacher.click("#start-lecture-btn, button:has-text('Start new lecture')")
    teacher.wait_for_selector("#session-view-section:not(.hidden)")

    learner.click(".login-lang")
    expect(learner.locator("#invite-toggle")).to_have_text("יש לי קוד הזמנה")
    expect(learner.locator("#invite-account option").nth(1)).to_have_text("סטודנט לבדיקה 1")
    assert learner.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if os.getenv("SHOTS"):
        learner.screenshot(path=os.path.join(os.environ["SHOTS"], "login-he.png"), full_page=True)
    enter(learner, "learner3", LEARNER_CODE)
    expect(learner.locator(".course-card.is-live")).to_be_visible()

    public_site.stop()
    public_site.start()  # JWT_SECRET is empty: the saved secret must be the same one
    for page in (teacher, learner):
        page.reload()
        expect(page.locator(".course-card.is-live")).to_be_visible()
