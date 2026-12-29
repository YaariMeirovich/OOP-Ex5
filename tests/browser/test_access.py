"""What people with a small screen, a keyboard or a screen reader meet: the order of the headings and the place of the slide."""
import os

from playwright.sync_api import expect

from .conftest import COURSE, open_lecture

LEVELS = """() => [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')].filter(heading => heading.checkVisibility())
    .map(heading => [Number(heading.getAttribute('aria-level') || heading.tagName[1]), heading.textContent.trim()])"""


def check_headings(page, where):
    """A level is never skipped on the way down, so a list of headings shows the structure of the page."""
    levels = page.evaluate(LEVELS)
    assert levels and levels[0][0] == 1, (where, levels)
    for (before, _), (level, text) in zip(levels, levels[1:]):
        assert level <= before + 1, (where, text, levels)


def test_headings_never_skip_a_level(classroom, people, api):
    classroom.slides(2)
    lecturer, student = classroom.lecturer, people("student@example.com")
    answer = lecturer.request.post(lecturer.url.split("/#")[0].rstrip("/") + f"/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "due_date": "2026-12-01", "description": "Write a stack"})
    task = answer.json()["assignment_id"]
    student.request.post(lecturer.url.split("/#")[0].rstrip("/") + f"/api/assignments/{task}/submissions", multipart={
        "files": {"name": "stack.py", "mimeType": "text/plain", "buffer": b"class Stack: pass"}})
    work = api(lecturer, "GET", f"/api/assignments/{task}/submissions")[0]
    api(lecturer, "POST", f"/api/submissions/{work['id']}/grade", {
        "grade": 90, "approved": True, "version": work["version"], "feedback": "Good"})
    for who, page in (("lecturer", lecturer), ("student", student)):
        page.evaluate("goHome()")
        check_headings(page, f"{who}, home")
        page.evaluate("id => openCourseView(id, 'Course')", COURSE)
        expect(page.locator("#assignments-list")).to_contain_text("Stack")
        check_headings(page, f"{who}, course")
        for place in page.locator("#course-view-section [data-go]").all():
            if place.is_visible() and place.is_enabled():
                place.click()
                check_headings(page, f"{who}, {place.get_attribute('data-go')}")
        page.evaluate("id => openAssignmentView(id, 'Stack')", task)
        expect(page.locator("#assignment-view-section")).to_contain_text("Good" if who == "student" else "stack.py")
        check_headings(page, f"{who}, assignment")
        open_lecture(page, classroom.id)
        page.wait_for_selector("#live-stage img")
        check_headings(page, f"{who}, lecture")


def test_the_lecturer_sees_the_slide_while_people_check_in(classroom):
    """On a phone and a tablet the QR used to push the slide and its buttons a whole screen down."""
    page = classroom.lecturer
    classroom.slides(2)
    for width, height in ((390, 844), (820, 1180)):
        page.set_viewport_size({"width": width, "height": height})
        open_lecture(page, classroom.id)
        page.wait_for_selector("#live-qr-img:not(.hidden)")
        page.wait_for_function("document.querySelector('#live-stage img')?.naturalHeight > 0")
        slide, code = (page.locator(name).bounding_box() for name in ("#live-stage img", "#live-qr-img"))
        if os.getenv("TEST_THEME", "light") == "light":
            page.evaluate("scrollTo(0, 0)")
            slide = page.locator("#live-stage img").bounding_box()
            assert slide["y"] + slide["height"] < height, (width, slide)
            assert page.locator("#live-stage .ls-nav").bounding_box()["y"] < height
        assert slide["y"] != code["y"]
