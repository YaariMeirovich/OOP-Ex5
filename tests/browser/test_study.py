"""Studying alone in real browsers: private notes that survive slide changes and restarts, and practice with a way back."""
import re

import pytest

from .conftest import COURSE, open_lecture, sideways

STUDENT = "student@example.com"
NOTE, TOGGLE, STATE = "#slide-notes textarea", "#slide-notes .sn-toggle", "#slide-notes .sn-state"


def open_note(page, lecture):
    open_lecture(page, lecture)
    page.wait_for_function("SCLive.view().slide > 0")
    page.click(TOGGLE)
    page.wait_for_selector(NOTE)


def notes(api, page, lecture):
    return {note["slide"]: note["text"] for note in api(page, "GET", f"/api/sessions/{lecture}/notes")}


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_draft_stays_with_its_slide_during_class_and_a_restart(people, api, server, classroom, hebrew):
    classroom.slides(4)
    lecturer, student = classroom.lecturer, people(STUDENT, phone=True, hebrew=hebrew)
    open_lecture(lecturer, classroom.id)
    if lecturer.locator(".projecting").count():
        lecturer.click("#qr-project-button")
    move = lecturer.locator(".ls-nav button").nth(1)
    open_note(student, classroom.id)
    student.click(NOTE)
    student.keyboard.type("One: push adds")
    move.click()  # the lecturer goes on while the student is still writing
    student.wait_for_selector("#live-return")
    student.keyboard.type(" at the top")
    assert student.input_value(NOTE) == "One: push adds at the top"
    assert student.evaluate("SCLive.view().slide") == 1
    student.click("#live-return button")
    student.wait_for_function("SCLive.view().slide === 2")
    assert student.input_value(NOTE) == ""
    # The server goes away in the middle of the next note.
    server.stop()
    student.wait_for_function("!SCLive.connected")
    student.click(NOTE)
    student.keyboard.type("Two: written offline")
    student.wait_for_selector(STATE + ".sn-problem")
    assert sideways(student) <= 0
    server.start()
    student.wait_for_function("SCLive.connected", timeout=30_000)
    student.wait_for_function("s => /^(Saved|נשמר)$/.test(document.querySelector(s).textContent)", arg=STATE, timeout=30_000)
    lecturer.wait_for_function("SCLive.connected", timeout=30_000)
    move.click()
    student.wait_for_function("SCLive.view().slide === 2 && document.querySelector('#live-return')")
    assert student.input_value(NOTE) == "Two: written offline"
    student.click("#live-return button")
    student.wait_for_function("SCLive.view().slide === 3")
    assert student.input_value(NOTE) == ""
    assert notes(api, student, classroom.id) == {1: "One: push adds at the top", 2: "Two: written offline"}


def test_draft_survives_closing_the_page_while_the_server_is_down(people, api, server, classroom):
    classroom.slides(2)
    student = people(STUDENT, phone=True)
    open_note(student, classroom.id)
    server.stop()
    student.click(NOTE)
    student.keyboard.type("Kept on this phone")
    student.wait_for_selector(STATE + ".sn-problem")
    server.start()
    student.goto(server.url)
    student.wait_for_selector("#dashboard-section:not(.hidden), #session-view-section:not(.hidden)")
    open_lecture(student, classroom.id)
    student.wait_for_selector("#slide-notes:has-text('Kept on this phone')")
    # The old page may have saved it while closing, so this page does not always say "Saved".
    student.wait_for_function("Object.keys(localStorage).every(key => !localStorage.getItem(key).includes('Kept on this phone'))")
    assert notes(api, student, classroom.id) == {1: "Kept on this phone"}


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_two_tabs_keep_both_texts(people, api, server, classroom, hebrew):
    classroom.slides(2)
    first = people(STUDENT, phone=True, hebrew=hebrew)
    second = first.context.new_page()
    second.goto(server.url)
    second.wait_for_selector("#dashboard-section:not(.hidden), #session-view-section:not(.hidden)")
    for page in (first, second):
        open_note(page, classroom.id)
        page.wait_for_load_state("networkidle")
    first.fill(NOTE, "From the first tab")
    first.wait_for_function("s => /^(Saved|נשמר)$/.test(document.querySelector(s).textContent)", arg=STATE)
    second.fill(NOTE, "From the second tab")
    second.wait_for_selector(".sn-conflict:has-text('From the first tab')")
    assert second.input_value(NOTE) == "From the second tab"  # nothing is mixed before the student decides
    assert sideways(second) <= 0
    second.click(".sn-conflict button >> nth=0")
    second.wait_for_function("s => /^(Saved|נשמר)$/.test(document.querySelector(s).textContent)", arg=STATE)
    saved = notes(api, first, classroom.id)[1]
    assert "From the first tab" in saved and "From the second tab" in saved


@pytest.fixture
def practice(api, classroom):
    """Two closed concept questions from slides 2 and 3 of a lecture that ended."""
    classroom.slides(4)
    lecturer, made = classroom.lecturer, []
    for slide, text in ((2, "Which end does pop use?"), (3, "How long does push take?")):
        api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": slide})
        poll = api(lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {
            "question": text, "options": ["Wrong", "Right"], "is_concept": True, "correct_option": 1})["poll_id"]
        api(lecturer, "POST", f"/api/polls/{poll}/close")
        api(lecturer, "PATCH", f"/api/polls/{poll}/practice", {"in_practice": True, "explanation": "Only the top moves."})
        made.append(poll)
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    return made


@pytest.mark.parametrize("phone, hebrew", [(True, False), (True, True), (False, False), (False, True)],
                         ids=["phone-en", "phone-he", "desktop-en", "desktop-he"])
def test_missed_question_to_its_slide_and_back_until_solved(people, practice, phone, hebrew):
    student = people(STUDENT, phone=phone, hebrew=hebrew)
    student.evaluate("id => openCourseView(id)", COURSE)
    student.click(".pl-step.pl-practice")
    card = student.locator(".pr-card")
    card.locator("h3").wait_for()
    question = card.locator("h3").inner_text()
    slide = 2 if "pop" in question else 3

    def pick(option):
        card.locator(".pr-option").nth(option).click()
        card.locator("button[type=submit]").click()
    assert student.locator(".pl-missed").count() == 0
    # Wrong: no answer on the page, and a personal step appears at once.
    pick(0)
    student.wait_for_selector(".pr-option.wrong")
    assert "Only the top moves" not in student.content() and student.locator(".pr-option.right").count() == 0
    step = student.locator(".pl-step.pl-missed")
    step.wait_for()
    assert question in step.inner_text() and str(slide) in step.inner_text()
    assert sideways(student) <= 0
    # From the question to its slide and back.
    card.locator(".btn-ink").click()
    student.wait_for_function("n => SCLive.view().slide === n", arg=slide)
    student.wait_for_selector(".ls-board + .sn-back")  # directly under the slide
    student.click(".sn-back button")
    card.locator("h3").wait_for()
    assert card.locator("h3").inner_text() == question
    # The other question is open now. The personal step still leads to the missed one.
    card.locator(".pr-buttons .sc-text-btn").last.click()
    student.wait_for_function("q => document.querySelector('.pr-card h3').innerText !== q", arg=question)
    step.click()
    student.wait_for_function("n => SCLive.view().slide === n", arg=slide)
    assert sideways(student) <= 0
    student.click(".sn-back button")
    student.wait_for_function("q => document.querySelector('.pr-card h3')?.innerText === q", arg=question)
    # Solved: the explanation appears and the step is gone, also after loading the page again.
    pick(1)
    student.wait_for_selector(".pr-status:has-text('Only the top moves.')")
    step.wait_for(state="detached")
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #course-view-section:not(.hidden)")
    student.evaluate("id => openCourseView(id)", COURSE)
    student.wait_for_selector(".pl-step.pl-practice")
    assert step.count() == 0


def test_missed_step_is_private(people, practice, api):
    mine, other = people(STUDENT), people("student2@example.com")
    api(mine, "POST", f"/api/practice/{practice[0]}/answer", {"option": 0})
    for page in (mine, other):
        page.evaluate("id => openCourseView(id)", COURSE)
        page.wait_for_selector(".pl-step.pl-practice")
    assert mine.locator(".pl-missed").count() == 1 and other.locator(".pl-missed").count() == 0
    assert re.search("missed", str(api(other, "GET", f"/api/courses/{COURSE}/my-steps"))) is None
