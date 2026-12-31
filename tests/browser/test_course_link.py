"""The invitation link of a course, and a lecture that starts and comes to the screens of the students."""
import re

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, agree, open_lecture, sideways

STUDENT = "student2@example.com"


def link_of(lecturer, api, title="Networks"):
    """A new course with an invitation link, made on the screen."""
    course = api(lecturer, "POST", "/api/courses", {"title": title})["course_id"]
    lecturer.evaluate("([id, title]) => openCourseView(id, title)", [course, title])
    lecturer.click("#course-tabs [data-go=students]")
    lecturer.click("#course-link .btn-ink")
    field = lecturer.locator("#course-link input")
    expect(field).to_have_value(re.compile(r"/#join=[\w-]{32}$"))
    return field.input_value()


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_the_link_leads_through_the_sign_in_into_the_course(people, api, hebrew):
    lecturer = people("lecturer@example.com", hebrew=hebrew)
    link = link_of(lecturer, api)
    if hebrew:
        assert not re.search("[A-Za-z]{2}", lecturer.inner_text("#course-link"))
    phone = people(phone=True, hebrew=hebrew, path="/" + link.split("/", 3)[3])
    expect(phone.locator("#login-invited")).to_be_visible()
    assert "join=" not in phone.url and sideways(phone) <= 0
    phone.reload()  # the mail program took the place of the browser on the phone
    expect(phone.locator("#login-invited")).to_be_visible()
    phone.fill("#email-input", STUDENT)
    phone.click("#otp-request")
    phone.wait_for_selector("#demo-code:not(.hidden)")
    phone.fill("#otp-input", re.search(r"\d{8}", phone.inner_text("#demo-code"))[0])
    phone.click("#otp-signin")
    expect(phone.locator("#course-view-section h1")).to_have_text("Networks")
    expect(phone.locator("#app-toast")).to_contain_text("נכנסתם לקורס" if hebrew else "You are in the course")
    expect(phone.locator("#app-toast")).to_contain_text("Networks")
    expect(phone.locator("#tour-welcome")).to_be_hidden()
    lecturer.evaluate("loadCourseStudents()")
    expect(lecturer.locator("#course-students-list")).to_contain_text(STUDENT)
    phone.reload()  # used once: a reload opens the same page, and nothing asks to join again
    expect(phone.locator("#course-view-section h1")).to_have_text("Networks")


def test_a_pasted_link_and_a_link_that_was_replaced(people, api):
    lecturer, student = people("lecturer@example.com"), people(STUDENT)
    old = link_of(lecturer, api)
    lecturer.click("#course-link button:has-text('New link')")
    assert "stops working" in agree(lecturer)
    field = lecturer.locator("#course-link input")
    expect(field).not_to_have_value(old)
    student.click("#btn-enroll")
    student.fill("#join-course-id", old)
    student.click("#join-course-submit")
    expect(student.locator("#join-course-error")).to_contain_text("does not work any more")
    student.fill("#join-course-id", field.input_value())
    student.click("#join-course-submit")
    expect(student.locator("#course-view-section h1")).to_have_text("Networks")
    expect(student.locator("#join-course-overlay")).to_be_hidden()
    lecturer.click("#course-link button:has-text('Turn off')")
    agree(lecturer)
    expect(lecturer.locator("#course-link input")).to_have_count(0)
    # The lecturer who opens a link by mistake stays where they are.
    lecturer.evaluate("location.hash = 'join=abc'")
    expect(lecturer.locator("#app-toast")).to_contain_text("for students")


def test_the_sign_in_page_names_the_course(people, api):
    title = "Data <b>Structures</b> 2"
    lecturer = people("lecturer@example.com")
    link = link_of(lecturer, api, title)
    path = "/" + link.split("/", 3)[3]
    phone = people(phone=True, hebrew=True, path=path)
    invited = phone.locator("#login-invited")
    expect(invited).to_have_text(f"הוזמנתם לקורס {title}התחברו כסטודנטים, ותיכנסו אליו.")
    expect(invited.locator("bdi")).to_have_css("unicode-bidi", "isolate")
    # A long name in one word stays inside a narrow phone.
    phone.set_viewport_size({"width": 320, "height": 640})
    phone.evaluate("document.querySelector('#login-invited bdi').textContent = 'W'.repeat(100)")
    assert sideways(phone) <= 0 and phone.evaluate("(b => b.scrollWidth <= b.clientWidth)(byId('login-invited'))")
    # The server does not answer: the sentence without the name.
    phone.route("**/api/courses/link-title", lambda route: route.abort())
    phone.reload()
    expect(invited).to_have_text("הוזמנתם לקורס. התחברו כסטודנטים, ותיכנסו אליו.")
    # Turned off meanwhile: it is said before the sign-in, and the sign-in goes on as usual.
    phone.unroute("**/api/courses/link-title")
    lecturer.click("#course-link button:has-text('Turn off')")
    agree(lecturer)
    expect(lecturer.locator("#course-link input")).to_have_count(0)
    phone.reload()
    expect(invited).to_have_text("הקישור הזה כבר לא פעיל. בקשו מהמרצה קישור חדש.")
    phone.click("#try-student")
    expect(phone.locator("#dashboard-section")).to_be_visible()
    expect(phone.locator("#app-toast.show")).to_have_count(0)


def start(lecturer, api):
    draft = api(lecturer, "POST", f"/api/courses/{COURSE}/drafts", {"title": "Stacks"})["id"]
    return api(lecturer, "POST", f"/api/drafts/{draft}/start")["session_id"]


def test_a_lecture_that_starts_comes_to_the_students(people, api):
    lecturer, home, writing = people("lecturer@example.com"), people("student@example.com", phone=True), people("student2@example.com")
    writing.evaluate("id => openCourseView(id)", COURSE)
    writing.click("#course-tabs [data-go=practice]")
    for page in (home, writing):
        page.wait_for_function("notificationInitialized")
    lecture = start(lecturer, api)
    # At home it opens by itself, on the check-in.
    expect(home.locator("#session-header.live")).to_contain_text("Stacks", timeout=9000)
    expect(home.locator("#student-checkin-controls")).to_be_visible()
    # In the middle of the practice it asks, and "no" leaves everything as it is.
    expect(writing.locator("#sure-title")).to_contain_text("has started", timeout=9000)
    writing.click("#sure-no")
    expect(writing.locator("#practice")).to_be_visible()
    # Whoever left the lecture is not pulled back into it.
    home.evaluate("goHome()")
    home.evaluate("loadNotifications()")
    home.wait_for_timeout(300)
    expect(home.locator("#dashboard-section")).to_be_visible()
    open_lecture(home, lecture)
    expect(home.locator(".session-tabs button:visible")).to_have_count(2)


def test_the_link_waits_for_the_connection_and_is_not_drawn_again(people, api):
    lecturer = people("lecturer@example.com")
    link = link_of(lecturer, api)
    lecturer.focus("#course-link .btn-ink")
    with lecturer.expect_response("**/link"):  # the page asks again every few seconds
        lecturer.evaluate("announceCourse()")
    lecturer.wait_for_timeout(200)
    assert lecturer.evaluate("document.activeElement.textContent") == "Copy the link"
    student = people(STUDENT)
    student.route("**/api/courses/join-link", lambda route: route.abort())
    student.evaluate("hash => { location.hash = hash; }", link.split("#")[1])
    expect(student.locator("#app-toast")).to_be_visible()
    student.unroute("**/api/courses/join-link")
    student.reload()
    expect(student.locator("#course-view-section h1")).to_have_text("Networks")
