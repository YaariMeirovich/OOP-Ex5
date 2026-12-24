"""Check this slide in real browsers: from "I'm lost" on three phones to a decision, one step at a time."""
import re

import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways

STUDENTS = ["student@example.com", "student2@example.com", "student3@example.com"]
BUTTON, MAIN = ".ls-check button", ".ck-foot .btn-ink"


def step(page, name):
    page.wait_for_selector(f"#slide-check[data-step={name}]:not(.hidden)")
    page.wait_for_timeout(750)  # a second click of a double click is ignored this long


def write(page, question="What is on top?", answers=("The oldest", "The newest"), correct=2):
    page.fill("#ck-question", question)
    for number, text in enumerate(answers):
        page.fill(f"[data-answer='{number}']", text)
    page.check(f".ck-answer:nth-of-type({correct}) input[type=radio]")


def focused(page):
    return page.evaluate("document.activeElement.id")


@pytest.fixture
def lost(people, api, classroom):
    """A live lecture on slide 2 with three students who pressed "I'm lost". lost(hebrew) returns their phones."""
    def make(hebrew=False):
        classroom.slides(3)
        api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 2})
        phones = [people(email, phone=True, hebrew=hebrew) for email in STUDENTS]
        for page in phones:
            open_lecture(page, classroom.id)
            page.click(".ls-pulse")
        if hebrew:
            classroom.lecturer.evaluate("SC_I18N.toggle()")
        classroom.lecturer.set_viewport_size({"width": 1366, "height": 768})
        open_lecture(classroom.lecturer, classroom.id)
        classroom.lecturer.wait_for_selector(BUTTON)
        return phones
    return make


def answer(phones, options):
    for page, option in zip(phones, options):
        page.click("#tab-polls")
        page.click(f"button.sc-poll-option >> nth={option}")
        page.wait_for_selector("button.sc-poll-option[aria-pressed=true]")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_from_lost_to_clear(classroom, lost, hebrew):
    desk, phones = classroom.lecturer, lost(hebrew)
    with desk.context.expect_page() as popup:
        desk.click("#btn-project")
    board = popup.value
    label = "הצבעה על שקופית 2" if hebrew else "Vote about slide 2"
    assert desk.inner_text(BUTTON) == ("בדיקת השקופית" if hebrew else "Check this slide")
    assert desk.locator(BUTTON).bounding_box()["height"] >= 44
    assert "2" in desk.inner_text("#slide-check-said")
    desk.click(BUTTON)
    step(desk, "form")
    assert focused(desk) == "ck-title"
    assert desk.is_visible(".ls-board img") and desk.is_hidden("#class-run") and desk.is_hidden(".session-extras-grid")
    foot = desk.locator(MAIN).bounding_box()
    assert foot["y"] + foot["height"] <= 768, "the main button is in sight without scrolling"
    write(desk)
    desk.click(MAIN)
    step(desk, "first")
    assert focused(desk) == "ck-title"
    phones[0].wait_for_selector(f"#vote-bar:has-text('{label}')")
    board.wait_for_selector(f".pj-poll-slide:has-text('{label}')")
    answer(phones[:1], (0,))
    desk.wait_for_function(f"document.querySelector('.ck-count').innerText.includes({'אחד הצביע' if hebrew else '1 voted'!r})")
    answer(phones[1:], (0, 1))
    desk.wait_for_function("document.querySelector('.ck-count').innerText.includes('3')")
    desk.click(MAIN)
    step(desk, "explain")
    phones[0].wait_for_selector("button.sc-poll-option", state="detached")
    assert phones[0].locator(".pv-is-correct, .sc-poll-results").count() == 0, "the answer is still hidden"
    board.wait_for_selector("#pj-stage[data-main=slide]")
    desk.click(MAIN)
    step(desk, "second")
    board.wait_for_selector("#pj-stage[data-main=poll]")
    phones[0].wait_for_selector("button.sc-poll-option")
    answer(phones, (1, 1, 1))
    desk.wait_for_function("document.querySelector('.ck-count').innerText.includes('3')")
    desk.click(MAIN)
    step(desk, "result")
    text = desk.inner_text(".ck-body")
    assert ("קודם אחת מתוך 3, עכשיו 3 מתוך 3" if hebrew else "first 1 of 3, now 3 of 3") in text
    assert ("לא הבינו כששאלתם: 3" if hebrew else "Lost when you asked: 3") in text
    if hebrew:
        assert not re.search(r"[A-Za-z]{3,}", desk.inner_text(".ck-head") + desk.inner_text(".ck-foot") + desk.inner_text("#slide-check-said"))
    desk.click(MAIN)
    step(desk, "done")
    phones[0].wait_for_selector(".ls-pulse:not(.on)", state="attached")
    desk.click(MAIN)
    desk.wait_for_selector("#slide-check.hidden", state="attached")
    assert desk.locator(BUTTON).count() == 0
    assert max(sideways(page) for page in (desk, *phones, board)) <= 0
    desk.click("#btn-end-lecture")
    desk.wait_for_selector(f".ls-heat-check:has-text('{'סומן כברור' if hebrew else 'Marked as clear'}')")
    desk.evaluate("id => openCourseView(id)", COURSE)
    desk.wait_for_selector(f".pl-evidence:has-text('{'קודם אחת מתוך 3' if hebrew else 'first 1 of 3'}')")


def test_a_question_of_the_plan_a_reload_and_the_other_tabs(api, classroom, lost):
    desk = classroom.lecturer
    for part in api(desk, "GET", f"/api/sessions/{classroom.id}/parts")["parts"]:
        api(desk, "DELETE", f"/api/parts/{part['id']}")
    api(desk, "POST", f"/api/courses/{COURSE}/parts", {"kind": "question", "title": "Which end?", "minutes": 5,
        "options": ["Top", "Bottom"], "correct_option": 0, "session_id": classroom.id})
    phones = lost()
    desk.click(BUTTON)
    desk.click(".ck-planned")
    assert desk.input_value("#ck-question") == "Which end?" and desk.input_value("[data-answer='1']") == "Bottom"
    desk.reload()  # the half-written question comes back with its answer
    step(desk, "form")
    assert desk.input_value("#ck-question") == "Which end?" and desk.is_checked(".ck-answer:nth-of-type(1) input[type=radio]")
    desk.click(MAIN)
    step(desk, "first")
    assert api(desk, "GET", f"/api/sessions/{classroom.id}/parts")["parts"][0]["status"] == "current"
    answer(phones, (0, 0, 1))
    desk.click(MAIN)
    step(desk, "explain")
    desk.reload()
    step(desk, "explain")
    desk.click("#tab-forum")
    desk.wait_for_selector("#slide-check.hidden", state="attached")
    assert desk.is_visible(".session-extras-grid") and desk.inner_text(BUTTON) == "Back to the check"
    desk.reload()  # it was left, so the page does not push it to the front again
    desk.wait_for_selector(BUTTON)
    assert desk.is_hidden("#slide-check")
    desk.click(BUTTON)
    step(desk, "explain")
    desk.click(".ck-close")
    assert desk.evaluate("document.activeElement.matches('.ls-check button')")
    desk.click(BUTTON)
    step(desk, "explain")
    desk.click(".ck-foot .btn-quiet")  # no second vote
    step(desk, "result")
    assert "Correct in the first vote: 2 of 3" in desk.inner_text(".ck-body")
    desk.click(".ck-foot .btn-quiet")
    step(desk, "done")
    assert "Slide 2" in str(api(desk, "GET", f"/api/courses/{COURSE}/next-class")["plan"])


def test_problems_keep_the_text_and_say_what_to_do(api, classroom, lost):
    desk = classroom.lecturer
    lost()
    desk.click(BUTTON)
    step(desk, "form")
    desk.click(MAIN)
    assert "mark the correct one" in desk.inner_text(".ck-problem") and focused(desk) == "ck-question"
    write(desk)
    assert desk.inner_text(".ck-problem") == ""
    desk.focus(".ck-answers button")
    for key in ("ArrowRight", "ArrowLeft", "ArrowRight"):
        desk.keyboard.press(key)
    desk.focus(".ck-answer:nth-of-type(2) input[type=radio]")
    desk.keyboard.press("ArrowUp")
    assert desk.is_checked(".ck-answer:nth-of-type(1) input[type=radio]")
    assert desk.evaluate("SCLive.view().slide") == 2, "the arrow keys of the form never move the class"
    route = f"**/api/sessions/{classroom.id}/check"
    desk.route(route, lambda call: call.abort())
    desk.click(MAIN)
    desk.wait_for_selector(".ck-problem:has-text('Your text is still here')")
    desk.unroute(route)
    api(desk, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    desk.wait_for_function("SCLive.view().slide === 3")
    desk.click(MAIN)
    desk.wait_for_selector(".ck-problem:has-text('The class is on slide 3 now')")
    desk.click(".ck-problem button")
    desk.wait_for_function("SCLive.view().slide === 2")
    poll = api(desk, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Break?", "options": ["Yes", "No"]})["poll_id"]
    desk.click(MAIN)
    desk.wait_for_selector(".ck-problem:has-text('A vote is already open')")
    assert desk.input_value("#ck-question") == "What is on top?"
    desk.click(".ck-problem button")
    desk.wait_for_function("document.activeElement.innerText.includes('Break?')")
    api(desk, "POST", f"/api/polls/{poll}/close")
    desk.click(BUTTON)
    step(desk, "form")
    desk.dblclick(MAIN)
    step(desk, "first")
    assert [item["is_active"] for item in api(desk, "GET", f"/api/sessions/{classroom.id}/polls")] == [True, False]


def test_an_open_vote_comes_before_an_empty_form(api, classroom, lost):
    desk = classroom.lecturer
    lost()
    api(desk, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Break?", "options": ["Yes", "No"]})
    desk.click(BUTTON)
    step(desk, "busy")
    assert desk.locator("#ck-question").count() == 0
    desk.click(MAIN)
    desk.wait_for_function("document.activeElement.innerText.includes('Break?')")


def test_the_phone_of_the_lecturer(people, api, classroom, lost):
    lost()
    phone = people("lecturer@example.com", phone=True, hebrew=True)
    phone.set_viewport_size({"width": 360, "height": 740})
    open_lecture(phone, classroom.id)
    phone.wait_for_selector(BUTTON)
    button, cell = phone.locator(BUTTON).bounding_box(), phone.locator(".ls-readout:has(.ls-check)").bounding_box()
    assert button["height"] >= 44 and button["width"] > cell["width"] * .8
    phone.click(BUTTON)
    step(phone, "form")
    main = phone.locator(MAIN).bounding_box()
    assert main["y"] + main["height"] <= 740 and sideways(phone) <= 0
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    phone.wait_for_selector("#slide-check.hidden", state="attached")  # nothing was written, and that slide is gone


def test_no_slides_no_button_and_no_slide_words(people, api, classroom):
    desk = classroom.lecturer
    phones = [people(email, phone=True) for email in STUDENTS]
    for page in phones:
        open_lecture(page, classroom.id)
        page.click(".ls-pulse")
    open_lecture(desk, classroom.id)
    desk.wait_for_function("document.querySelectorAll('.ls-readout strong')[1]?.textContent === '3'")
    assert desk.locator(BUTTON).count() == 0
    api(desk, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Break?", "options": ["Yes", "No"]})
    phones[0].wait_for_selector("#vote-bar:has-text('A poll is open')")
    phones[0].click("#tab-polls")
    assert "slide" not in phones[0].inner_text(".poll-card").lower()
