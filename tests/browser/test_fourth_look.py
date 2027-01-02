"""What agents found on 2 January 2027: names that were translated, the keyboard after an action, and pages that stayed behind."""
import pytest
from playwright.sync_api import expect

from .conftest import COURSE, agree, open_lecture
from .test_course_tools import open_tab
from .test_drafts import prepare, write_poll
from .test_polish import STUDENT, hand_in, publish
from .test_second_look import course_of

LECTURER = "lecturer@example.com"


def assignment_page(page, assignment):
    page.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    page.wait_for_function("() => currentAssignmentDetails")


# ---- Words ----
def test_a_title_stays_as_it_was_written_in_a_notification_and_in_the_tab(people, api):
    lecturer, page = people(LECTURER), people(STUDENT, hebrew=True)
    assignment = publish(lecturer, api, "2099-01-01")
    page.evaluate("loadNotifications()")
    page.click("#notification-wrap button")
    note = page.locator("#notification-items .notice-entry").first
    expect(note.locator("span").first).to_have_text("Build a stack")
    assert note.locator("strong").inner_text() != "New assignment published"
    assignment_page(page, assignment)
    expect(page).to_have_title("Build a stack · SmartClass Live")


def test_one_counted_student_is_said_in_the_singular(people):
    page = people(LECTURER, hebrew=True)
    said = page.evaluate("SC_I18N.t('1 counted: 0 checked in and 1 added as late.')")
    assert said.startswith("נספר סטודנט אחד:")
    assert page.evaluate("SC_I18N.t('Remove option 2')") == "הסרת אפשרות 2"
    page.click(".lang-toggle:visible")
    expect(page).to_have_title("My courses · SmartClass Live")
    page.click(".lang-toggle:visible")
    expect(page).to_have_title("הקורסים שלי · SmartClass Live")


# ---- Pages that stayed behind ----
def test_saving_without_a_change_tells_nobody(people, api):
    page, student = people(LECTURER), people(STUDENT)
    assignment_page(page, publish(page, api, "2099-01-01"))
    page.click("[data-click=openEditAssignment]")
    page.fill("#edit-assignment-description", "Write it in Python\nand test it")
    page.click("#edit-assignment-save")
    expect(page.locator("#app-toast")).to_contain_text("Students were notified")
    page.wait_for_function("() => currentAssignmentDetails.description.includes('test it')")
    before = len(api(student, "GET", "/api/notifications")["items"])
    page.click("[data-click=openEditAssignment]")
    page.click("#edit-assignment-save")
    expect(page.locator("#app-toast")).to_have_text("✓ Assignment updated")
    assert len(api(student, "GET", "/api/notifications")["items"]) == before
    page.click("[data-click=openEditAssignment]")
    page.fill("#edit-assignment-title", "Build a queue")
    page.click("#edit-assignment-save")
    expect(page.locator("#app-toast")).to_contain_text("Students were notified")
    assert len(api(student, "GET", "/api/notifications")["items"]) == before + 1


def test_a_window_closes_with_the_assignment_that_was_deleted(people, api):
    lecturer, page = people(LECTURER), people(STUDENT)
    assignment = publish(lecturer, api, "2099-01-01")
    course_of(page)
    assignment_page(page, assignment)
    page.click("#open-submit-popup")
    api(lecturer, "DELETE", f"/api/assignments/{assignment}")
    page.wait_for_selector("#course-view-section:not(.hidden)")
    expect(page.locator("#submit-assignment-overlay")).to_be_hidden()


def test_the_windows_close_also_when_the_course_was_deleted(people, api):
    page = people(LECTURER)
    course = api(page, "POST", "/api/courses", {"title": "Trial", "trial": True})["course_id"]
    page.evaluate("id => openCourseView(id)", course)
    page.request.post(page.url.split("/#")[0].rstrip("/") + f"/api/courses/{course}/assignments",
                      multipart={"title": "First", "description": "Write it", "due_date": "2099-01-01"})
    assignment_page(page, api(page, "GET", f"/api/courses/{course}/assignments")[0]["id"])
    page.click("[data-click=openEditAssignment]")
    page.fill("#edit-assignment-title", "Second")
    page.keyboard.press("Escape")
    expect(page.locator("#sure-overlay")).to_be_visible()
    api(page, "DELETE", f"/api/courses/{course}")
    page.wait_for_selector("#dashboard-section:not(.hidden)")
    expect(page.locator("#sure-overlay")).to_be_hidden()
    expect(page.locator("#edit-assignment-overlay")).to_be_hidden()


def test_an_ended_lecture_does_not_wait_half_a_minute(classroom, api):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.wait_for_function("() => SCLive.connected")
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page.wait_for_function("() => !currentSessionIsActive")
    with page.expect_request("**/api/notifications*", timeout=9000):
        pass
    with page.expect_request("**/api/notifications*", timeout=9000):
        pass


def test_a_new_course_name_reaches_the_tab_and_the_lecture(people, api, classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    api(page, "PATCH", f"/api/courses/{COURSE}", {"title": "Algorithms"})
    page.evaluate("verifyCurrentCourseAccess()")
    expect(page.locator("#session-course-name")).to_have_text("Algorithms")
    expect(page).to_have_title("Algorithms · SmartClass Live")


# ---- The keyboard goes on from where it was ----
def focused(page, selector):
    page.wait_for_function("selector => document.activeElement?.matches(selector)", arg=selector)


def test_after_a_grade_the_keyboard_is_at_the_next_work(people, api, server):
    page = people(LECTURER)
    assignment = publish(page, api, "2099-01-01")
    for email in (STUDENT, "student2@example.com"):
        hand_in(people(email), api, server, assignment)
    assignment_page(page, assignment)
    expect(page.locator(".student-submission-card")).to_have_count(2)
    for left in (1, 0):
        page.fill(".student-submission-card:not(.approved) .grade-input >> nth=0", "90")
        page.focus(".student-submission-card:not(.approved) .sub-grade button >> nth=0")
        page.keyboard.press("Enter")
        expect(page.locator(".student-submission-card:not(.approved)")).to_have_count(left)
        focused(page, ".student-submission-card[aria-label]" + (":not(.approved)" if left else ".approved"))


def test_after_publishing_or_removing_the_keyboard_stays_on_the_page(people):
    page = people(LECTURER)
    course_of(page)
    open_tab(page, "work")
    page.click("#btn-create-assignment")
    page.fill("#new-assignment-title", "Trees")
    page.fill("#new-assignment-description", "Write a tree")
    page.focus("#assignment-publish-button")
    page.keyboard.press("Enter")
    focused(page, "#btn-create-assignment")
    open_tab(page, "students")
    page.focus(".roster-remove >> nth=0")
    page.keyboard.press("Enter")
    agree(page)
    focused(page, "#course-students-heading")


@pytest.mark.parametrize("key", ["Escape", "Enter"])
def test_after_a_new_name_the_keyboard_is_at_its_button(people, key):
    page = people(LECTURER)
    course_of(page)
    page.focus("#btn-rename-course")
    page.keyboard.press("Enter")
    focused(page, ".title-edit input")
    page.keyboard.press(key)
    focused(page, "#btn-rename-course, #current-course-title")


def test_files_and_options_are_removed_without_losing_the_keyboard(people, api):
    lecturer, page = people(LECTURER), people(STUDENT)
    assignment_page(page, publish(lecturer, api, "2099-01-01"))
    page.click("#open-submit-popup")
    page.evaluate("addPendingFiles([new File(['a'], 'a.py'), new File(['b'], 'b.py')])")
    page.focus("#pending-files-list button >> nth=1")
    page.keyboard.press("Enter")
    focused(page, "[aria-label='Remove a.py']")
    page.keyboard.press("Enter")
    focused(page, "#submit-assignment-button")
    prepare(lecturer)
    write_poll(lecturer, "What is on top?", ["A", "B"])
    focused(lecturer, ".draft-polls .panel-top button")
    lecturer.click(".draft-poll .row-edit")
    lecturer.focus("[aria-label='Remove option 2']")
    lecturer.keyboard.press("Enter")
    focused(lecturer, "[aria-label='Remove option 1']")


def test_a_question_that_was_sent_is_said(classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.click("#tab-forum")
    page.fill("#session-forum-input", "Is everybody here?")
    page.click(".forum-composer button[type=submit]")
    expect(page.locator("#app-toast[role=status]")).to_have_text("✓ Question sent")
