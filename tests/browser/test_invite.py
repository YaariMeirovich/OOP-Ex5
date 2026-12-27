"""The public test site: private invite codes in a real browser, and a restart in the middle of a lecture."""
import os

import pytest
from playwright.sync_api import expect

from .conftest import Server, agree, make_pdf

TEACHER_CODE, LEARNER_CODE = "teacher-code-for-tests-only", "learner-code-for-tests-only"


@pytest.fixture
def public_site():
    running = Server(DEMO="0", JWT_SECRET="", RAILWAY_PROJECT_ID="test", INSTRUCTOR_INVITE_CODE=TEACHER_CODE,
                     LEARNER_INVITE_CODE=LEARNER_CODE)
    yield running
    running.stop()


@pytest.fixture
def open_site():
    """Test learners for everybody, and open sign-up. No email leaves: nobody asks for a code of a real address."""
    running = Server(DEMO="0", JWT_SECRET="", RAILWAY_PROJECT_ID="test", INSTRUCTOR_INVITE_CODE=TEACHER_CODE,
                     PUBLIC_TEST_LEARNERS="1", OPEN_STUDENT_SIGNUP="1", BREVO_API_KEY="not-a-key",
                     EMAIL_FROM="SmartClass <codes@example.com>")
    yield running
    running.stop()


@pytest.fixture
def visitor(chromium, request):
    public_site = request.getfixturevalue("open_site" if "open_site" in request.fixturenames else "public_site")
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


def try_account(page, account):
    page.click("#try-other summary")
    page.select_option("#try-account", account)
    page.click("#try-enter")


def enter(page, account, code):
    page.select_option("#invite-account", account)
    page.fill("#invite-code", code)
    page.click("#invite-signin")


def test_invite_codes_open_a_lecture_that_survives_a_restart(visitor, public_site):
    teacher, learner = visitor(), visitor(phone=True)
    # The role that needs a code says so and opens the code field. No code is ever shown.
    expect(teacher.locator("#try-lecturer-code")).to_be_visible()
    teacher.click("#try-lecturer")
    expect(teacher.locator("#invite-code")).to_be_focused()
    assert teacher.locator("#invite-account").input_value() == "instructor"
    learner.click("#try-student")
    expect(teacher.locator("#demo-note")).to_be_hidden()
    enter(teacher, "instructor", LEARNER_CODE)
    expect(teacher.locator("#invite-msg")).to_have_text("This invite code does not open this account")
    if os.getenv("SHOTS"):
        teacher.screenshot(path=os.path.join(os.environ["SHOTS"], "login.png"))
    enter(teacher, "instructor", TEACHER_CODE)
    teacher.click("#tour-welcome .join-cancel")
    teacher.click(".course-card .course-title")
    teacher.click("#btn-new-lecture")
    teacher.click("#btn-start-draft")
    agree(teacher)
    teacher.wait_for_selector("#session-view-section:not(.hidden)")

    learner.click(".login-lang")
    expect(learner.locator("#invite-toggle")).to_have_text("יש לי קוד הזמנה")
    expect(learner.locator("#invite-account option").nth(1)).to_have_text("חשבון סטודנט 1")
    assert learner.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if os.getenv("SHOTS"):
        learner.screenshot(path=os.path.join(os.environ["SHOTS"], "login-he.png"), full_page=True)
    enter(learner, "learner3", LEARNER_CODE)
    expect(learner.locator(".course-card.is-live")).to_be_visible()

    public_site.stop()
    public_site.start()  # JWT_SECRET is empty: the saved secret must be the same one
    for page in (teacher, learner):
        page.reload()
    expect(teacher.locator("#session-view-section")).to_be_visible()  # back in the lecture
    expect(learner.locator(".course-card.is-live")).to_be_visible()


def test_visitor_picks_a_test_learner_and_enters_without_a_code(visitor, open_site):
    page = visitor(phone=True)
    expect(page.locator("#try-box")).to_be_visible()
    expect(page.locator("#invite-toggle")).to_be_hidden()  # nobody needs a code
    expect(page.locator("#signup-note")).to_be_visible()
    page.click(".login-lang")
    expect(page.locator("#try-student strong")).to_have_text("כניסה כסטודנט")
    expect(page.locator("#signup-note")).to_contain_text("סטודנטים חדשים")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if os.getenv("SHOTS"):
        page.screenshot(path=os.path.join(os.environ["SHOTS"], "try-he.png"), full_page=True)
    page.click(".login-lang")
    if os.getenv("SHOTS"):
        wide = visitor()
        expect(wide.locator("#try-box")).to_be_visible()
        wide.screenshot(path=os.path.join(os.environ["SHOTS"], "try.png"), full_page=True)
    # The name field of a new student appears together with the code field. The address is reserved: no email is sent.
    page.fill("#email-input", "someone@place.example")
    page.click("#otp-request")
    expect(page.locator("#signup-name")).to_be_visible()
    page.click("#try-student")
    expect(page.locator("#badge-name")).to_have_text("חשבון סטודנט 1")
    expect(page.locator("#signup-name-box")).to_be_hidden()
    expect(page.locator(".course-card")).to_have_count(1)
    page.reload()
    expect(page.locator(".course-card")).to_have_count(1)


def test_opening_page_is_short_and_leaves_after_sign_in(visitor, open_site):
    """One look says what the site is and how to get in, in both languages."""
    wide, phone = visitor(), visitor(phone=True)
    english = """() => { const left = [], texts = document.createTreeWalker(document.querySelector("#login-section"), NodeFilter.SHOW_TEXT);
        while (texts.nextNode()) { const text = texts.currentNode.data.trim(), box = texts.currentNode.parentElement;
            if (/[a-z]{3}/i.test(text) && box.checkVisibility() && !box.closest("[data-no-translate], .login-lang, .login-foot")) left.push(text); }
        return left; }"""
    for page in (wide, phone):
        for _ in ("Hebrew", "English"):
            page.click(".login-lang")
            expect(page.locator("#try-lecturer")).to_be_in_viewport()
            expect(page.locator("#try-student")).to_be_in_viewport()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            if page.evaluate("document.documentElement.dir") == "rtl":
                assert page.evaluate(english) == []
    phone.click("#try-student")
    expect(phone.locator(".course-card")).to_have_count(1)
    expect(phone.locator("#login-section")).to_be_hidden()


def test_public_lecturer_and_student_meet_in_a_lecture(visitor, open_site):
    teacher, learner = visitor(), visitor(phone=True)
    teacher.click("#try-lecturer")
    teacher.click("#tour-welcome .join-cancel")
    expect(teacher.locator(".course-card-tools")).to_be_visible()  # the same tools as in a real account
    teacher.click(".course-card .course-title")
    teacher.click("#btn-new-lecture")
    teacher.click("#btn-start-draft")
    agree(teacher)
    expect(teacher.locator("#live-checkin-count")).to_be_visible()
    learner.click(".login-lang")
    try_account(learner, "learner2")
    learner.click(".course-card.is-live .course-card-footer > span:first-child")
    learner.click("#checkin-later")
    teacher.set_input_files("#slides-file", files=[{"name": "slides.pdf", "mimeType": "application/pdf", "buffer": make_pdf(3)}])
    expect(learner.locator("img[src*='/slides/1']").first).to_be_visible()  # a visitor uploads slides, and the students see them


def test_a_visitor_makes_a_course_with_a_student_and_homework(visitor, open_site):
    teacher, learner = visitor(), visitor(phone=True)
    teacher.click("#try-lecturer")
    teacher.click("#tour-welcome .join-cancel")
    teacher.click("#btn-new-course")
    teacher.fill("#ask-input", "Algorithms")
    teacher.click("#ask-submit")
    expect(teacher.locator("#course-guide")).to_be_visible()  # a new course says what to do first
    teacher.click("#nav-home")  # another one from inside a course, without going home first
    teacher.click(".side-course-new")
    teacher.fill("#ask-input", "Operating systems")
    teacher.click("#ask-submit")
    expect(teacher.locator("#course-view-section h1")).to_contain_text("Operating systems")
    teacher.click("#btn-delete-course")
    agree(teacher)
    expect(teacher.locator("#dashboard-section")).to_be_visible()  # the course is gone, so its page closes
    teacher.evaluate("goHome()")
    card = teacher.locator(".course-card", has_text="Algorithms")
    card.locator(".course-menu-btn").click()
    card.locator(".rename-course-action").click()
    expect(teacher.locator("#ask-input")).to_be_focused()
    expect(teacher.locator("#ask-input")).to_have_value("Algorithms")
    teacher.keyboard.press("Escape")
    expect(teacher.locator("#ask-overlay")).to_be_hidden()
    card.locator(".course-title").click()
    room = lambda name: teacher.click(f"#course-tabs [data-go={name}]")
    room("students")
    teacher.click("#btn-add-student")
    teacher.fill("#ask-lines", "nobody@place.example")
    teacher.click("#ask-submit")
    expect(teacher.locator("#ask-error")).to_contain_text("nobody@place.example")  # the window stays, with the reason
    teacher.fill("#ask-lines", "")
    teacher.click("#ask-choices button:has-text('Test Learner 1')")
    teacher.click("#ask-submit")
    expect(teacher.locator("#ask-overlay")).to_be_hidden()
    expect(teacher.locator(".roster-name")).to_have_text(["חשבון סטודנט 1"])
    room("work")
    teacher.click("#btn-create-assignment")
    expect(teacher.locator(".assignment-upload").first).to_be_visible()
    teacher.fill("#new-assignment-title", "Stack")
    teacher.fill("#new-assignment-date", "2030-01-01")
    teacher.fill("#new-assignment-description", "Write a stack")
    teacher.click("#assignment-publish-button")
    expect(teacher.locator("#assignments-list")).to_contain_text("Stack")
    learner.click("#try-student")
    learner.click("#tour-welcome .join-cancel")  # a new student is offered the quick tour first
    learner.locator(".course-card", has_text="Algorithms").locator(".course-title").click()
    learner.click("#course-tabs [data-go=work]")
    learner.locator("#assignments-list .course-assignment-title").click()
    learner.click("#open-submit-popup")
    learner.set_input_files("#student-file-upload", files=[{"name": "stack.py", "mimeType": "text/x-python", "buffer": b"class Stack: pass"}])
    learner.click("#submit-assignment-button")
    expect(learner.locator("#submit-assignment-overlay")).to_be_hidden()
    expect(learner.locator("#assignment-view-section")).to_contain_text("stack.py")
    teacher.evaluate("goHome()")
    card.locator(".course-menu-btn").click()
    card.locator(".delete-course-action").click()
    agree(teacher)
    expect(teacher.locator(".course-card")).to_have_count(1)


def test_another_account_in_a_second_tab_stops_the_first(open_site, visitor):
    """Otherwise the first tab still shows the lecturer, but writes in the name of the student."""
    first = visitor()
    first.click("#try-lecturer")
    first.click("#tour-welcome .join-cancel")
    first.wait_for_selector("#dashboard-section:not(.hidden)")
    second = first.context.new_page()
    second.goto(open_site.url)
    second.wait_for_selector("#dashboard-section:not(.hidden)")
    assert first.is_hidden("#account-changed")  # the same account in two tabs is fine
    second.evaluate("""() => fetch('/api/auth/invite', {method: 'POST', body: JSON.stringify({account: 'learner1'}),
                                headers: {'Content-Type': 'application/json'}})""")
    second.reload()
    first.wait_for_selector("#account-changed:not(.hidden)")
    first.click("#account-reload")
    expect(first.locator("#badge-name")).to_have_text("חשבון סטודנט 1")


def test_without_a_mail_service_the_email_form_says_so(visitor):
    page, asked = visitor(phone=True), []
    page.on("request", lambda request: asked.append(request.url) if "request-otp" in request.url else None)
    page.click(".login-lang")
    expect(page.locator("#try-lecturer")).to_be_visible()
    expect(page.locator("#try-student")).to_be_visible()
    expect(page.locator("#mail-on")).to_be_hidden()  # it promises a code
    message = page.locator("#login-msg")
    page.click("#otp-request")
    expect(message).to_have_text("שליחת קודים במייל עוד לא מחוברת באתר. בינתיים היכנסו עם אחד מחשבונות הבדיקה.")
    expect(message).to_be_in_viewport(ratio=1)
    page.evaluate("setLoginMessage('')")
    page.fill("#email-input", "someone@place.example")
    page.press("#email-input", "Enter")
    expect(message).to_contain_text("עוד לא מחוברת")
    expect(message).not_to_have_class("error")
    expect(page.locator("#otp-box")).to_be_hidden()
    assert not asked and page.evaluate("document.documentElement.scrollWidth <= innerWidth")
