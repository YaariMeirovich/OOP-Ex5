"""Learning during a lecture in real browsers: voting twice, looking back at a slide, and questions."""
import re

import pytest

from .conftest import COURSE, open_lecture

STUDENTS = ["student@example.com", "student2@example.com", "student3@example.com"]


def vote(page, option):
    page.click(f"#session-polls-list button.sc-poll-option >> nth={option}")
    page.wait_for_selector("#session-polls-list button.sc-poll-option[aria-pressed=true]")


def test_a_question_before_and_after_a_discussion(people, api, classroom):
    """The class votes, talks and votes again. Nobody can see the right answer before the end."""
    lecturer, students = classroom.lecturer, [people(email, phone=True, hebrew=email == STUDENTS[2]) for email in STUDENTS]
    for page in (lecturer, *students):
        open_lecture(page, classroom.id)
    lecturer.click("#tab-polls")
    lecturer.click("#btn-create-poll")
    lecturer.fill("#poll-question", "Which end does pop use?")
    for number, text in enumerate(("The bottom", "The top")):
        lecturer.fill(f"#poll-options-list input >> nth={number}", text)
    if not lecturer.is_visible("#poll-correct"):
        lecturer.check("#poll-concept")
    lecturer.select_option("#poll-correct", "The top")
    lecturer.click("#poll-compose-form button[type=submit]")
    for page, option in zip(students, (0, 0, 1)):
        page.click("#tab-polls")
        page.wait_for_selector("#session-polls-list button.sc-poll-option")
        assert page.locator(".pv-is-correct").count() == 0
        vote(page, option)
    lecturer.click("button:has-text('Discuss and revote')")
    for page in students:
        page.wait_for_function("!document.querySelector('#session-polls-list .sc-poll-option[aria-pressed=true]')")
        vote(page, 1)
    raw = str(api(students[0], "GET", f"/api/sessions/{classroom.id}/polls"))
    assert not re.search(r"'correct_option': \d", raw), raw
    lecturer.wait_for_function("document.querySelector('#session-polls-list').innerText.includes('3')")
    lecturer.click("button:has-text('Close voting')")
    students[0].wait_for_selector("text=Of the 3 who voted twice: 1 correct before, 3 after")


def test_only_the_lecturer_moves_the_slides(people, api, server, classroom):
    classroom.slides(5)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    student = people(STUDENTS[0], phone=True)
    open_lecture(student, classroom.id)
    student.wait_for_function("SCLive.view().slide === 3")
    assert student.locator(".ls-nav button:not(.ls-full, .area-help)").count() == 0 and "3" in student.inner_text(".ls-position")
    student.keyboard.press("ArrowLeft")
    student.evaluate("SCLive.show(1)")
    student.wait_for_timeout(300)
    assert student.evaluate("SCLive.view().slide") == 3
    # The class moves on while a note is written: the slide changes, and the note stays with slide 3.
    student.click(".ls-pulse")
    student.fill(".ls-note input", "Why the top?")
    student.fill("#session-forum-input", "A question about this slide")
    student.focus(".ls-note input")
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 4})
    student.wait_for_function("SCLive.view().slide === 4")
    assert student.input_value(".ls-note input") == "Why the top?" and student.input_value("#forum-slide") == "3"
    student.keyboard.press("Enter")
    student.wait_for_function("document.querySelector('.ls-note').classList.contains('hidden')")
    assert api(student, "GET", f"/api/sessions/{classroom.id}/unclear") ["mine"] == [{"slide": 3, "title": "", "note": "Why the top?"}]
    assert student.request.get(f"{server.url}/api/sessions/{classroom.id}/slides/5").status == 403  # not shown yet
    # After class everybody moves freely.
    classroom.lecturer.request.post(f"{server.url}/api/sessions/{classroom.id}/close", data={"approve_mismatch": True})
    student.wait_for_selector("#session-header:not(.live)")
    student.click(".ls-nav button >> nth=0")
    student.wait_for_function("SCLive.view().slide === 3")


def test_me_too_and_question_answered(people, api, classroom):
    asker, classmate = people(STUDENTS[0], phone=True), people(STUDENTS[1], phone=True)
    api(asker, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Why is pop O(1)?"})
    for page in (asker, classmate):
        open_lecture(page, classroom.id)
        page.click("#tab-forum")
        page.wait_for_selector("#session-forum-posts:has-text('Why is pop')")
    assert asker.locator("button:has-text('Me too'):visible").count() == 0  # not on your own question
    classmate.click("button:has-text('Me too')")
    asker.wait_for_function("/Me too: 1/.test(document.querySelector('#session-forum-posts').innerText)")
    assert "student2@example.com" not in asker.request.get(
        asker.url.split("/#")[0].rstrip("/") + f"/api/sessions/{classroom.id}/forum").text()
    question = api(asker, "GET", f"/api/sessions/{classroom.id}/forum")[0]["id"]
    api(classroom.lecturer, "POST", f"/api/forum/{question}/replies", {"message": "Only the top moves."})
    asker.click("button:has-text('Got it')")
    asker.wait_for_selector("#session-forum-posts .fq-got_it")


def test_lecturer_sees_how_the_same_students_moved(people, api, classroom):
    """Two of five are right in both votes. Only the lecturer learns that two students changed their answer."""
    board = classroom.lecturer
    emails = [*STUDENTS, "extra1@example.com", "extra2@example.com"]
    api(board, "POST", f"/api/courses/{COURSE}/students", {"emails": emails[3:]})
    students = [people(email) for email in emails]
    poll = api(board, "POST", f"/api/sessions/{classroom.id}/polls", {
        "question": "Which end?", "options": ["Top", "Bottom"], "is_concept": True, "correct_option": 0})["poll_id"]
    for step, options in (("revote", (0, 0, 1, 1, 1)), ("close", (0, 1, 0, 1, 1))):
        for student, option in zip(students, options):
            api(student, "POST", f"/api/polls/{poll}/vote", {"option": option})
        api(board, "POST", f"/api/polls/{poll}/{step}")
    for page in (board, students[0]):
        open_lecture(page, classroom.id)
        page.click("#tab-polls")
        page.wait_for_selector("#session-polls-list .pv-both")
    assert [int(cell) for cell in board.locator(".pv-moves dd").all_inner_texts()] == [1, 1, 1, 2]
    assert students[0].locator(".pv-moves").count() == 0
    screen = board.context.new_page()
    screen.goto(board.url.split("/#")[0].rstrip("/") + f"/projector#{classroom.id}")
    screen.wait_for_selector("#pj-stage")
    assert screen.locator(".pv-moves").count() == 0


def test_course_menu_opens_and_closes_from_the_keyboard(people):
    page = people("lecturer@example.com")
    page.click("#nav-home")
    page.wait_for_selector("#side-course-list:not(.hidden) .side-course >> text=Introduction")
    page.locator("#side-course-list .side-course", has_text="Introduction").click()
    page.wait_for_selector("#course-view-section:not(.hidden)")
    if page.evaluate("coursesAreMenu()"):  # over the page, so it must not stay open
        page.wait_for_selector("#side-course-list", state="hidden")
        page.click("#nav-home")
        page.keyboard.press("Escape")
        page.wait_for_selector("#side-course-list", state="hidden")
        assert page.evaluate("document.activeElement.id") == "nav-home"
