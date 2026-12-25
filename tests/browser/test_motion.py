"""Buttons that answer a press with a motion: the page changes first, and nothing is left over."""
import re
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect

from .conftest import COURSE


def open_course(page):
    page.evaluate("id => openCourseView(id, 'Course')", COURSE)
    expect(page.locator("#course-tabs")).to_be_visible()


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_course_menu_travels_and_leaves_nothing_behind(people, hebrew):
    page = people("student@example.com", hebrew=hebrew)
    open_course(page)
    for place in ("work", "page", "lectures", "work"):  # faster than the motion
        page.click(f'#course-tabs [data-go="{place}"]')
        expect(page.locator(f'#course-tabs [data-go="{place}"]')).to_have_attribute("aria-current", re.compile("."))
    expect(page.locator(".mo-lit")).to_have_count(0)
    expect(page.locator(".mo-going")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_no_motion_for_whoever_asked_for_less(people):
    page = people("student@example.com")
    page.emulate_media(reduced_motion="reduce")
    open_course(page)
    page.evaluate("""() => { window.made = 0; const animate = Element.prototype.animate;
      Element.prototype.animate = function (...given) { window.made++; return animate.apply(this, given); }; }""")
    page.click('#course-tabs [data-go="work"]')
    page.wait_for_timeout(100)
    assert page.evaluate("window.made") == 0 and page.locator(".mo-lit").count() == 0


def test_a_student_opens_what_they_handed_in(people, server):
    lecturer, student = people("lecturer@example.com"), people("student@example.com", hebrew=True)
    made = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Recursion", "description": "Solve it", "due_date": str(date.today() + timedelta(days=9))}).json()
    student.request.post(f"{server.url}/api/assignments/{made['assignment_id']}/submissions", multipart={
        "files": {"name": "stack.py", "mimeType": "text/plain", "buffer": b"stack = [1]"}})
    student.evaluate("id => openAssignmentView(id, 'Recursion')", made["assignment_id"])
    expect(student.locator(".my-file strong")).to_have_text(re.compile(r"^הוגש ב-.*\d{4} בשעה \d\d:\d\d$"))
    with student.expect_popup() as opened:
        student.get_by_role("link", name="פתיחת הקובץ").click()
    expect(opened.value.locator("body")).to_contain_text("stack = [1]")


def test_a_missed_lecture_says_so(people, api, classroom):
    student = people("student@example.com", hebrew=True)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/headcount", {"people": 0})
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    open_course(student)
    expect(student.locator(f'[data-session-id="{classroom.id}"] .assignment-chip')).to_have_text("נעדרתם")
