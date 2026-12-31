"""Notes from people who used the site in class: slides from the projector window, how far the class got, the file of an
assignment without a download, and grades that wait for the due date."""
import os
from datetime import datetime, timedelta, timezone

import pytest
from playwright.sync_api import expect

from tests.browser.conftest import COURSE, make_pdf, open_lecture, sideways

WORK = {"name": "stack.py", "mimeType": "text/x-python", "buffer": b"class Stack: pass"}


def picture(page, name):
    """Only when a folder is asked for: SHOTS=folder pytest ..."""
    if os.getenv("SHOTS"):
        page.wait_for_timeout(700)
        page.screenshot(path=f"{os.environ['SHOTS']}/{name}.png")


def at(**ahead):
    return f"{datetime.now(timezone.utc) + timedelta(**ahead):%Y-%m-%dT%H:%MZ}"


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_projector_window_moves_the_slides(people, classroom, hebrew):
    classroom.slides(3)
    lecturer = classroom.lecturer
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
    open_lecture(lecturer, classroom.id)
    screen = lecturer.context.new_page()
    screen.goto(lecturer.url.split("/#")[0].rstrip("/") + f"/projector#{classroom.id}")
    place, back, following = screen.locator("#pj-position"), screen.locator("#pj-back"), screen.locator("#pj-next")
    say = "שקופית {} מתוך 3" if hebrew else "Slide {} of 3"
    expect(place).to_have_text(say.format(1))
    assert back.get_attribute("aria-disabled") == "true"
    following.click()
    expect(place).to_have_text(say.format(2))
    expect(lecturer.locator(".ls-position")).to_have_text(say.format(2))  # the class moves with it
    picture(screen, f"projector-{hebrew}")
    following.click()
    expect(place).to_have_text(say.format(3))
    following.click(force=True)  # the last slide
    assert following.get_attribute("aria-disabled") == "true"
    back.click()
    expect(place).to_have_text(say.format(2))
    screen.keyboard.press("PageDown")
    expect(place).to_have_text(say.format(3))
    assert sideways(screen) <= 0
    # A lost connection is said in the language of the page, and the message leaves when the next press works.
    screen.wait_for_function("projector.state.slide === 3 && !projector.mover.wanted")  # the number changes before the server answers
    screen.route("**/slide", lambda route: route.abort())
    back.click()
    expect(screen.locator("#pj-notice")).to_have_text("אין חיבור לשרת" if hebrew else "Could not reach the server")
    screen.unroute("**/slide")
    back.click()
    expect(place).to_have_text(say.format(2))
    expect(screen.locator("#pj-notice")).to_be_hidden()
    # With the check-in code beside the slide everything still fits on a small screen.
    screen.set_viewport_size({"width": 1024, "height": 600})
    assert screen.evaluate("document.documentElement.scrollHeight - innerHeight") <= 0


def test_quick_presses_on_the_clicker_are_never_lost(people):
    """Next, back, next: news about the first press arrives while the second one is on its way."""
    sent = people("lecturer@example.com").evaluate("""async () => {
        const sent = [], answers = [];
        const mover = slideMover(1, (path, {slide}) => { sent.push(slide); return new Promise(done => answers.push(done)); }, () => {});
        const answer = async () => { answers.shift()(); await new Promise(done => setTimeout(done)); };
        mover.go(2); await answer();
        mover.go(1); mover.go(2); mover.confirmed(2);  // the news is of the first press
        await answer();
        return sent;
    }""")
    assert sent == [2, 1, 2]


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_line_about_who_did_not_understand_appears_only_when_somebody_did_not(people, api, classroom, hebrew):
    classroom.slides(3)
    lecturer, student = classroom.lecturer, people("student@example.com")
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("document.querySelector('.ls-board img')?.naturalWidth > 0")
    assert not lecturer.is_visible(".ls-lost")
    picture(lecturer, f"everyone-understands-{hebrew}")
    api(student, "POST", f"/api/sessions/{classroom.id}/lost", {"lost": True, "slide": 1, "note": "Why?"})
    expect(lecturer.locator(".ls-lost")).to_be_visible()
    expect(lecturer.locator(".ls-notes li")).to_have_text("Why?")
    api(student, "POST", f"/api/sessions/{classroom.id}/lost", {"lost": False, "slide": 1})
    expect(lecturer.locator(".ls-lost")).to_be_hidden()


@pytest.mark.parametrize("hebrew, phone", [(False, False), (True, True), (True, False)])
def test_after_class_the_page_says_how_far_the_class_got(people, api, classroom, hebrew, phone):
    classroom.slides(5)
    lecturer, student = classroom.lecturer, people("student@example.com", hebrew=hebrew, phone=phone)
    for slide in (3, 2):  # back to an earlier slide at the end: the class still got to 3
        api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": slide})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    for page in (student, lecturer):
        open_lecture(page, classroom.id)
        line = page.locator(".ls-reached")
        expect(line).to_contain_text("בהרצאה הגענו עד שקופית 3 מתוך 5" if hebrew and page is student else "In class we got up to slide 3 of 5")
        page.wait_for_function("document.querySelector('.ls-board img')?.naturalWidth > 0")
        picture(page, f"reached-{'student' if page is student else 'lecturer'}-{hebrew}-{phone}")
        line.locator("button").click()
        expect(page.locator(".ls-position")).to_contain_text("3")
        expect(line.locator("button")).to_be_hidden()
        assert sideways(page) <= 0


@pytest.mark.parametrize("hebrew, phone", [(False, False), (True, True), (True, False)])
def test_the_file_opens_and_the_grade_waits_for_the_due_date(people, api, server, hebrew, phone):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people("student@example.com", hebrew=hebrew, phone=phone)
    fields = {"title": "HW2", "description": "Read the file and submit"}
    path = f"{server.url}/api/courses/{COURSE}/assignments"
    assignment = lecturer.request.post(path, multipart={**fields, "due_date": at(days=3), "file": {
        "name": "HW2.pdf", "mimeType": "application/pdf", "buffer": make_pdf(1)}}).json()["assignment_id"]
    student.evaluate("id => openAssignmentView(id, 'HW2')", assignment)
    view = student.locator("#assignment-reference-view")
    expect(view).to_have_text("צפייה בקובץ" if hebrew else "View the file")
    expect(view).to_be_visible()  # its address arrives with the details of the assignment
    picture(student, f"assignment-{hebrew}-{phone}")
    shown = student.request.get(server.url + view.get_attribute("href"))
    assert shown.headers["content-disposition"].startswith("inline") and view.get_attribute("target") == "_blank"
    assert sideways(student) <= 0

    student.request.post(f"{server.url}/api/assignments/{assignment}/submissions", multipart={"files": WORK})
    lecturer.evaluate("id => openAssignmentView(id, 'HW2')", assignment)
    lecturer.fill(".grade-input", "93")
    lecturer.click(".sub-grade button")
    expect(lecturer.locator(".sub-chip")).to_have_text("✓ הציון נשמר ועוד לא פורסם" if hebrew else "✓ Grade saved, not published yet")
    lecturer.locator(".grade-held").scroll_into_view_if_needed()
    picture(lecturer, f"grade-held-{hebrew}-{phone}")
    student.evaluate("loadMyAssignmentSubmission()")
    student.wait_for_selector(".my-waiting")
    assert "93" not in student.inner_text("#assignment-view-section")
    lecturer.request.patch(f"{server.url}/api/assignments/{assignment}", multipart={**fields, "due_date": at(minutes=-5)})
    student.evaluate("loadMyAssignmentSubmission()")
    expect(student.locator(".my-grade")).to_contain_text("93")


def test_a_file_that_no_browser_shows_can_only_be_downloaded(people, server):
    lecturer, student = people("lecturer@example.com"), people("student@example.com")
    assignment = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "HW3", "description": "Read", "due_date": at(days=3),
        "file": {"name": "HW3.zip", "mimeType": "application/zip", "buffer": b"PK"}}).json()["assignment_id"]
    student.evaluate("id => openAssignmentView(id, 'HW3')", assignment)
    expect(student.locator("#assignment-reference-link")).to_be_visible()
    assert not student.is_visible("#assignment-reference-view")


@pytest.mark.parametrize("hebrew", [False, True])
def test_a_student_turns_the_emails_off_and_on(people, hebrew):
    """The server of the tests has no mail service, so its answer is a stand-in here."""
    student, choice = people("student@example.com", hebrew=hebrew, phone=True), {"available": True, "on": True, "has_mailbox": True}

    def answer(route):
        if route.request.method == "POST":
            choice.update(route.request.post_data_json)
        route.fulfill(json=choice)
    student.route("**/api/email-updates", answer)
    student.click("#notification-button")
    box = student.locator("#email-updates-on")
    expect(box).to_be_checked()
    picture(student, f"emails-{hebrew}")
    box.click()
    expect(box).not_to_be_checked()
    assert choice["on"] is False
    student.click("#notification-button")
    student.click("#notification-button")
    expect(box).not_to_be_checked()


def test_a_mark_that_was_not_loaded_is_asked_for_again(people, api, classroom):
    """One request that fails when the lecture opens. The button said "I'm lost" about a slide that was already marked."""
    classroom.slides(3)
    student = people("student@example.com")
    api(student, "POST", f"/api/sessions/{classroom.id}/lost", {"lost": True, "slide": 1})
    failed = []
    student.route("**/unclear", lambda route: (failed.append(1), route.abort()) if not failed else route.continue_())
    open_lecture(student, classroom.id)
    student.wait_for_selector(".ls-pulse.on", timeout=12_000)
    assert failed
