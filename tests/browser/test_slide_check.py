"""Check this slide in real browsers: from "I'm lost" on three phones to a decision, one step at a time."""
import re

import pytest

from tests.browser.conftest import COURSE, open_lecture, read_qr, sideways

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
    assert ("כשפתחתם את השאלה, 3 סטודנטים לא הבינו" if hebrew else "Lost when you asked: 3") in text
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


# ---- Found by fresh testers ----
LONG = ("When a student loses the connection in the middle of the lecture and returns ten minutes later, while the lecturer has already "
        "moved three slides forward and opened a new question about the last one, which slide will the screen of this student show first, "
        "and what decides it, given that every connection starts with a full state?")
LONG_ANSWERS = ("The first slide that was missed, and then all the others one after the other until the class is here",
                "The slide on the board now, because the server sends the current state on every new connection",
                "Nothing at all, until the lecturer presses the refresh button or opens the whole lecture again now",
                "Only the slides that were marked as important, and then a message that the connection was lost")


def make_check(api, desk, lecture, phones, question="What is on top?", answers=("The oldest", "The newest"), first=(0, 0, 1)):
    poll = api(desk, "POST", f"/api/sessions/{lecture}/check", {"slide": 2, "question": question, "options": list(answers), "correct_option": 1})["poll_id"]
    for page, option in zip(phones, first):
        api(page, "POST", f"/api/polls/{poll}/vote", {"option": option})
    return poll


@pytest.mark.parametrize("size", [(1366, 768), (1920, 1080)], ids=["laptop", "hd"])
def test_the_projector_shows_every_answer_beside_the_code(people, api, classroom, lost, size):
    desk, lecture = classroom.lecturer, classroom.id
    lost()
    board = people("lecturer@example.com", hebrew=True)
    board.set_viewport_size({"width": size[0], "height": size[1]})
    board.goto(board.url.split("/#")[0].rstrip("/") + f"/projector#{lecture}")
    for length in (60, 130, 300):
        poll = make_check(api, desk, lecture, (), LONG[:length], LONG_ANSWERS)
        board.wait_for_function("text => document.querySelector('.pj-poll h1')?.innerText.includes(text)", arg=LONG[:40])
        board.wait_for_timeout(300)
        assert board.is_visible("#pj-qr")
        seen = board.evaluate("""() => { const main = document.querySelector('#pj-main').getBoundingClientRect(), answers = [...document.querySelectorAll('.pj-poll .sc-poll-option')];
          return {count: answers.length, inside: answers.every(node => { const box = node.getBoundingClientRect(); return box.top >= main.top && box.bottom <= main.bottom && box.left >= main.left && box.right <= main.right; }),
                  type: parseFloat(getComputedStyle(answers[0]).fontSize), qr: document.querySelector('#pj-qr').offsetWidth, over: document.querySelector('#pj-main').scrollHeight - document.querySelector('#pj-main').clientHeight}; }""")
        assert seen["count"] == 4 and seen["inside"] and seen["over"] <= 0, (length, seen)
        assert seen["type"] >= size[1] / 48 and seen["qr"] >= size[0] * .17, (length, seen)
        api(desk, "POST", f"/api/polls/{poll}/close")
    assert "#checkin=" in read_qr(board, "#pj-qr")


def test_a_part_does_not_close_the_check(api, classroom, lost):
    desk, lecture = classroom.lecturer, classroom.id
    phones = lost()
    poll = make_check(api, desk, lecture, phones)
    api(desk, "POST", f"/api/checks/{poll}/explain")
    desk.click("#tab-forum")
    desk.click("[data-key=now]")
    desk.fill("#part-title", "Write one line")
    desk.click(".rn-form [type=submit]")
    desk.wait_for_selector(".rn-form :text('Finish the slide check first')")
    desk.click("#tab-polls")
    assert desk.locator("button:has-text('Discuss and revote')").count() == 0
    desk.click(".poll-card button:has-text('Vote again')")
    desk.wait_for_selector("#app-toast:has-text('Second vote is open')")
    assert "discuss" not in desk.inner_text("#app-toast")


def test_a_check_asks_before_it_ends_a_task(api, classroom, lost):
    desk, lecture = classroom.lecturer, classroom.id
    lost()
    api(desk, "POST", f"/api/courses/{COURSE}/parts", {"kind": "task", "title": "Sketch it", "minutes": 5, "session_id": lecture, "start": True})
    desk.click(BUTTON)
    step(desk, "form")
    write(desk)
    desk.click(MAIN)
    desk.wait_for_selector(".ck-problem:has-text('A task is running')")
    assert desk.input_value("#ck-question") == "What is on top?"
    desk.click(".ck-problem button")
    step(desk, "first")
    assert desk.locator("#class-run .rn-clock").count() == 0


def test_the_arrows_rest_while_the_question_is_written(classroom, lost):
    desk = classroom.lecturer
    lost()
    desk.click(BUTTON)
    step(desk, "form")
    desk.evaluate("document.activeElement.blur()")
    desk.keyboard.press("ArrowRight")
    desk.keyboard.press("ArrowLeft")
    desk.keyboard.press("ArrowLeft")
    desk.wait_for_timeout(300)
    assert desk.evaluate("SCLive.view().slide") == 2
    desk.click(".ck-close")
    desk.keyboard.press("ArrowRight")
    desk.wait_for_function("SCLive.view().slide === 3")


def test_a_question_that_left_the_plan_is_asked_as_a_new_one(api, classroom, lost):
    desk, lecture = classroom.lecturer, classroom.id
    part = api(desk, "POST", f"/api/courses/{COURSE}/parts", {"kind": "question", "title": "Which end?", "minutes": 5,
        "options": ["Top", "Bottom"], "correct_option": 0, "session_id": lecture})["id"]
    lost()
    desk.click(BUTTON)
    desk.click(".ck-planned:has-text('Which end?')")
    api(desk, "DELETE", f"/api/parts/{part}")
    desk.wait_for_timeout(750)
    desk.click(MAIN)
    desk.wait_for_selector(".ck-problem:has-text('no longer waiting in the plan')")
    assert desk.input_value("#ck-question") == "Which end?"
    desk.click(MAIN)
    step(desk, "first")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_an_undecided_slide_stays_reachable(api, classroom, lost, hebrew):
    desk, lecture = classroom.lecturer, classroom.id
    phones = lost(hebrew)
    first = make_check(api, desk, lecture, phones)
    desk.click(BUTTON)
    api(desk, "POST", f"/api/polls/{first}/close")
    api(desk, "POST", f"/api/sessions/{lecture}/slide", {"slide": 3})
    desk.wait_for_function("SCLive.view().slide === 3")
    for page in phones:
        page.wait_for_function("SCLive.view().slide === 3")
        api(page, "POST", f"/api/sessions/{lecture}/lost", {"lost": True, "slide": 3})
    desk.wait_for_function("document.querySelectorAll('.ls-readout strong')[1].textContent === '3'")
    assert "2" in desk.inner_text("#ck-title"), "the open decision is not taken away by the next slide"
    desk.click(".ck-close")
    desk.wait_for_selector(f".ls-check button:has-text('{'בדיקת השקופית' if hebrew else 'Check this slide'}')")
    desk.click(BUTTON)
    step(desk, "form")
    assert desk.locator(BUTTON).count() == 0, "nothing to go back to while it is open"
    waits = f".ck-waiting button:has-text('{'שקופית 2 מחכה להחלטה שלכם' if hebrew else 'Slide 2 is waiting for your decision'}')"
    assert desk.is_visible(waits)
    write(desk, "Another question?")
    desk.click(MAIN)
    step(desk, "first")
    assert desk.locator(".ck-waiting").count() == 0
    desk.click(MAIN)  # nobody voted
    step(desk, "result")
    assert ("אף אחד לא הצביע" if hebrew else "Nobody voted") in desk.inner_text(".ck-body")
    desk.click(MAIN)
    step(desk, "done")
    desk.click(waits)
    step(desk, "result")
    assert "2" in desk.inner_text("#ck-title")
    desk.click(".ck-foot .btn-quiet")
    step(desk, "done")
    assert desk.locator(".ck-waiting button").count() == 0
    decided = {item["slide"]: item["check"]["decision"] for item in api(desk, "GET", f"/api/sessions/{lecture}/question-heatmap")["slides"] if item["check"]}
    assert decided == {2: "next", 3: "clear"}


def test_what_to_explain_and_the_offer_when_nothing_rose(api, classroom, lost):
    desk, lecture = classroom.lecturer, classroom.id
    phones = lost()
    poll = make_check(api, desk, lecture, phones, answers=("The oldest", "The newest"))
    desk.click(BUTTON)
    step(desk, "first")
    desk.click(MAIN)
    step(desk, "explain")
    assert desk.locator(".ck-explain dd").all_inner_texts() == ["The newest", "The oldest"]
    assert "2 chose it" in desk.inner_text(".ck-explain")
    desk.click(MAIN)
    step(desk, "second")
    for page, option in zip(phones, (0, 0, 1)):
        api(page, "POST", f"/api/polls/{poll}/vote", {"option": option})
    desk.wait_for_function("document.querySelector('.ck-count').innerText.includes('3')")
    desk.click(MAIN)
    step(desk, "result")
    assert desk.inner_text(MAIN) == "Bring back next class"
    desk.click(MAIN)
    step(desk, "done")
    api(desk, "POST", f"/api/sessions/{lecture}/check", {"slide": 2, "question": "Now?", "options": ["a", "b"], "correct_option": 0})
    step(desk, "first")
    desk.click(MAIN)
    step(desk, "result")
    desk.click(MAIN)
    desk.wait_for_selector("#app-toast:has-text('The topic of slide 2 was taken off the topics of the next class')")


def test_long_answers_grow_and_the_end_mentions_the_question(classroom, lost):
    desk = classroom.lecturer
    lost()
    desk.click(BUTTON)
    step(desk, "form")
    write(desk, LONG, LONG_ANSWERS[:2])
    whole = "nodes => nodes.every(node => node.scrollHeight <= node.clientHeight + 1)"
    assert desk.locator(".ck-step textarea").evaluate_all(whole)
    assert desk.locator("[data-answer='0']").bounding_box()["height"] > 60 and sideways(desk) <= 0
    desk.reload()
    step(desk, "form")
    assert desk.locator(".ck-step textarea").evaluate_all(whole)
    desk.evaluate("window.confirm = text => { window.asked = text; return false; }")
    desk.click("#btn-end-lecture")
    desk.wait_for_function("window.asked")
    assert "Your question about slide 2 was not asked yet" in desk.evaluate("window.asked")
    desk.focus("[data-answer='0']")
    desk.keyboard.press("Enter")  # an answer is one line, so Enter sends like before
    step(desk, "first")


def test_the_first_press_after_a_reload_counts(api, classroom, lost):
    """The pause that ignores a double click is for a button that was just replaced, not for a page that was just opened."""
    desk, phones = classroom.lecturer, lost()
    desk.click(BUTTON)
    step(desk, "form")
    write(desk)
    desk.click(MAIN)
    step(desk, "first")
    poll = api(desk, "GET", f"/api/sessions/{classroom.id}/polls")[0]["poll_id"]
    for page in phones:
        api(page, "POST", f"/api/polls/{poll}/vote", {"option": 0})
    api(desk, "POST", f"/api/polls/{poll}/close")
    step(desk, "result")
    desk.reload()
    desk.click("#slide-check[data-step=result]:not(.hidden) .ck-foot .btn >> text=Bring back next class")
    step(desk, "done")
