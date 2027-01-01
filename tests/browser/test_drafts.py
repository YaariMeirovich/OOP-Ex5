"""Preparing a lecture the evening before, and opening it in class."""
import re

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, agree, make_pdf, open_lecture, sideways

STUDENT = "student@example.com"


def prepare(lecturer, title="Stacks"):
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click("#btn-new-lecture")
    lecturer.click("#btn-rename-draft")
    lecturer.fill("#draft-view-section .title-edit input", title)
    lecturer.keyboard.press("Enter")
    expect(lecturer.locator("#draft-title")).to_have_text(title)
    lecturer.set_input_files("#draft-slides-file", files=[{"name": "s.pdf", "mimeType": "application/pdf", "buffer": make_pdf(3)}])
    expect(lecturer.locator(".draft-slides img")).to_have_count(3)


def write_poll(lecturer, question, options, kind="one", correct=None):
    lecturer.click(".draft-polls .panel-top button")
    lecturer.fill("#draft-poll-question", question)
    for number, option in enumerate(options):
        lecturer.fill(f".draft-poll-form .poll-option-row input >> nth={number}", option)
    lecturer.select_option("#draft-poll-kind", kind)
    if correct:
        lecturer.select_option("#draft-poll-correct", correct)
    lecturer.click(".draft-poll-form button[type=submit]")
    expect(lecturer.locator(".draft-poll h3", has_text=question)).to_be_visible()


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_lecture_is_prepared_and_then_started(people, hebrew):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people(STUDENT, phone=True, hebrew=hebrew)
    prepare(lecturer)
    write_poll(lecturer, "Which item leaves first?", ["The last one", "The first one"])
    write_poll(lecturer, "What is on top?", ["A", "B"], "concept", "B")
    if hebrew:
        page = lecturer.inner_text("#draft-view-section")
        for own in ("Stacks", "Which item leaves first?", "The last one", "The first one", "What is on top?", "PDF", "PowerPoint"):
            page = page.replace(own, "")
        assert "בהכנה" in page and not re.search("[a-z]{3}", page), page
    # The class sees nothing of it, and a reload brings the lecturer back to the same page.
    student.evaluate("id => openCourseView(id)", COURSE)
    student.wait_for_selector("#past-sessions-list .course-empty")
    assert "Stacks" not in student.inner_text("body") and student.is_hidden("#btn-new-lecture") and student.is_hidden("#drafts")
    lecturer.reload()
    expect(lecturer.locator("#draft-title")).to_have_text("Stacks")
    lecturer.click("#draft-view-section .crumb")
    row = lecturer.locator("#drafts-list .course-assignment-tile")
    expect(row).to_contain_text("Stacks")
    expect(row).to_contain_text("3 שקופיות" if hebrew else "3 slides")
    row.click()
    lecturer.click("#btn-start-draft")
    agree(lecturer)
    lecturer.wait_for_selector("#session-header.live")
    lecturer.wait_for_selector(".ls-board img")
    lecture = lecturer.evaluate("currentSessionId")
    open_lecture(student, lecture)
    expect(student.locator("#session-header")).to_contain_text("Stacks")
    # Every poll waits for the lecturer.
    student.click("#tab-polls")
    assert student.locator("#session-polls-list .poll-card").count() == 0 and student.is_hidden("#prepared-polls")
    lecturer.click("#tab-polls")
    waiting = lecturer.locator(".prepared-poll")
    expect(waiting).to_have_count(2)
    waiting.first.locator("button").click()
    student.wait_for_selector("#session-polls-list button.sc-poll-option")
    expect(waiting).to_have_count(1)
    waiting.first.locator("button").click()  # one vote at a time, and the poll does not disappear
    expect(lecturer.locator("#app-toast")).to_have_class(re.compile("error"))
    expect(waiting.first.locator("button")).to_be_enabled()


def test_a_prepared_poll_is_changed_and_removed(people):
    lecturer = people("lecturer@example.com", phone=True)
    prepare(lecturer)
    write_poll(lecturer, "What is on top?", ["A", "B"], "concept", "B")
    lecturer.click(".draft-poll .row-edit")
    assert lecturer.input_value("#draft-poll-correct") == "B" and lecturer.input_value("#draft-poll-kind") == "concept"
    lecturer.fill("#draft-poll-question", "What leaves first?")
    # New slides do not touch a poll that is being written.
    lecturer.set_input_files("#draft-slides-file", files=[{"name": "s.pdf", "mimeType": "application/pdf", "buffer": make_pdf(2)}])
    expect(lecturer.locator(".draft-slides img")).to_have_count(2)
    assert lecturer.input_value("#draft-poll-question") == "What leaves first?"
    lecturer.click(".draft-poll-form button[type=submit]")
    expect(lecturer.locator(".draft-poll h3")).to_have_text("What leaves first?")
    assert lecturer.inner_text(".draft-poll li.right") == "B" and sideways(lecturer) <= 0
    lecturer.click(".draft-poll .row-remove")
    agree(lecturer)
    expect(lecturer.locator(".draft-poll")).to_have_count(0)
    lecturer.click("#draft-view-section .page-actions .row-remove")
    agree(lecturer)
    lecturer.wait_for_selector("#course-view-section:not(.hidden)")
    assert lecturer.is_hidden("#drafts")


def test_a_poll_that_was_not_saved_is_never_lost(people):
    lecturer = people("lecturer@example.com")
    prepare(lecturer)
    write_poll(lecturer, "What is on top?", ["A", "B"])
    lecturer.click(".draft-polls .panel-top button")
    lecturer.fill("#draft-poll-question", "Half a poll")
    lecturer.fill(".draft-poll-form .poll-option-row input >> nth=0", "First")
    lecturer.select_option("#draft-poll-kind", "concept")

    def still_there():
        expect(lecturer.locator(".draft-poll-form .sc-feedback")).to_have_text("This poll is not saved yet.")
        expect(lecturer.locator("#draft-poll-question")).to_have_value("Half a poll")
        assert lecturer.input_value(".draft-poll-form .poll-option-row input >> nth=0") == "First"
        assert lecturer.input_value("#draft-poll-kind") == "concept"
    lecturer.click("#draft-view-section .crumb")
    lecturer.click("#drafts-list .course-assignment-tile")
    still_there()
    lecturer.reload()
    still_there()
    lecturer.click(".draft-poll .row-edit")  # another poll opens in its place
    expect(lecturer.locator("#draft-poll-question")).to_have_value("What is on top?")
    lecturer.click("#btn-start-draft")
    still_there()  # and the lecture does not start without it
    assert lecturer.is_hidden("#sure-overlay") and "not saved yet" in lecturer.inner_text("#app-toast")
    lecturer.click(".draft-poll-form .btn-quiet")
    lecturer.click("#btn-start-draft")
    agree(lecturer)
    lecturer.wait_for_selector("#session-header.live")


def test_a_double_press_does_not_close_the_question(people, classroom):
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    lecturer.evaluate("void endLecture()")
    lecturer.wait_for_selector("#sure-overlay:not(.hidden)")
    lecturer.evaluate("byId('sure-overlay').click()")  # the second press, beside the window
    assert lecturer.is_visible("#sure-dialog")
    lecturer.wait_for_timeout(650)
    lecturer.evaluate("byId('sure-overlay').click()")
    assert lecturer.is_hidden("#sure-dialog")


def test_a_poll_that_is_written_in_class_survives_a_reload(classroom, api):
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    lecturer.evaluate("setSessionTab('polls')")
    lecturer.click("#btn-create-poll")
    lecturer.fill("#poll-question", "Which end?")
    lecturer.locator(".poll-option-input").first.fill("Top")
    lecturer.reload()
    lecturer.wait_for_function("byId('poll-question').value === 'Which end?'")
    assert lecturer.locator(".poll-option-input").first.input_value() == "Top"
    # It belongs to this lecture, and does not wait in the form of the next one.
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    following = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, following)
    assert lecturer.input_value("#poll-question") == "" == lecturer.locator(".poll-option-input").first.input_value()


def test_a_lecture_that_ends_does_not_cancel_the_page_that_is_loading(classroom, api):
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    following = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    waiting = []
    lecturer.route(f"**/api/sessions/{following}/status", waiting.append)
    lecturer.evaluate("id => void openLecture(id)", following)
    lecturer.evaluate("refreshSessionStatus()")
    expect(lecturer.locator("#session-status-text")).to_have_text("This lecture has ended")
    lecturer.wait_for_timeout(100)
    waiting[0].continue_()
    lecturer.unroute(f"**/api/sessions/{following}/status")
    expect(lecturer.locator("#session-status-text")).to_contain_text("Live now")
    assert lecturer.evaluate("currentSessionId") == following


def test_a_student_who_joins_during_the_lecture_appears_at_once(classroom, server):
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    share = lecturer.locator("#checkin-share-text")
    lecturer.wait_for_function("byId('checkin-share-text').textContent.includes('3 students')")
    lecturer.request.post(f"{server.url}/api/courses/{COURSE}/students", data={"emails": ["outsider@example.com"]})
    lecturer.wait_for_function("byId('checkin-share-text').textContent.includes('4 students')")
    assert "4" in share.inner_text()


def test_saving_the_summary_twice_is_not_a_conflict(classroom, api):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    lecturer.evaluate("id => openLecture(id)", classroom.id)
    lecturer.wait_for_function("byId('ai-summary-text').textContent.includes('Write a summary')")
    lecturer.evaluate("byId('summary-editor').value = 'A stack'; saveSessionSummary(); saveSessionSummary();")
    lecturer.wait_for_function("document.querySelector('#app-toast')?.textContent.includes('Summary saved')")
