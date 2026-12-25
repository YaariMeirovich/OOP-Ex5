"""The class plan runs a whole lecture: written on the course page, started from one button, seen on every screen."""
import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways


def add_part(page, kind, title, minutes, options=()):
    page.click("[data-key=add-part]")
    page.select_option("#part-kind", kind)
    if title:
        page.fill("#part-title", title)
    page.fill("#part-minutes", str(minutes))
    for index, text in enumerate(options):
        page.fill(f"[data-key=answer{index}]", text)
    if options:
        page.check(".rn-option:nth-of-type(1) input[type=radio]")
    page.click(".rn-form [type=submit]")
    page.wait_for_selector(".rn-form", state="detached")


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_plan_runs_the_lecture_on_every_screen(people, api, classroom, hebrew):
    lecturer, phone = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew)
    for part in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]:
        api(lecturer, "DELETE", f"/api/parts/{part['id']}")
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.wait_for_selector("[data-key=add-part]")
    add_part(lecturer, "task", "Draw a queue <b>now</b>", 5)
    add_part(lecturer, "question", "What leaves a queue first?", 3, ("The oldest", "The newest"))
    add_part(lecturer, "break", "", 10)
    lecturer.click(".rn-plan li:nth-child(3) [data-key^='Move up']")
    lecturer.wait_for_function("document.querySelectorAll('.rn-plan li')[1].innerText.includes('10 minutes')")
    lecturer.click(".rn-plan li:nth-child(2) [data-key^='Move down']")
    lecturer.wait_for_function("document.querySelectorAll('.rn-plan li')[2].innerText.includes('10 minutes')")

    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    open_lecture(phone, lecture)
    lecturer.wait_for_selector("[data-key=start]")
    with lecturer.context.expect_page() as popup:
        lecturer.click("#btn-project")
    projector = popup.value
    lecturer.click("[data-key=start]")
    phone.wait_for_selector(".rn-task")
    assert phone.inner_text(".rn-task strong") == "Draw a queue <b>now</b>", "the text is never read as HTML"
    projector.wait_for_selector("#pj-stage[data-main=task]")
    clocks = [page.inner_text(place) for page, place in ((phone, ".rn-clock"), (projector, ".pj-task-clock"), (lecturer, ".rn-clock"))]
    seconds = [int(clock.split(":")[0]) * 60 + int(clock.split(":")[1]) for clock in clocks]
    assert max(seconds) - min(seconds) <= 3 and 280 < max(seconds) <= 300
    phone.click("[data-key=stuck]")
    lecturer.wait_for_function("document.querySelector('.rn-totals').innerText.includes('Fewer than 3')")
    phone.reload()  # the clock and the answer are saved
    phone.wait_for_selector("[data-key=stuck][aria-pressed=true]")
    assert sideways(phone) == 0 and sideways(lecturer) == 0
    lecturer.click("[data-key=more]")
    phone.wait_for_function("Number(document.querySelector('.rn-clock').textContent.split(':')[0]) >= 6")

    lecturer.click("[data-key=start]")
    phone.wait_for_selector(".rn-task", state="detached")
    projector.wait_for_selector("#pj-stage[data-main=poll]")
    lecturer.click("#btn-end-lecture")
    phone.click("[data-key=outline]")  # one line on a phone, until it is wanted
    phone.wait_for_selector(".rn-list li:nth-child(2)")
    lecturer.wait_for_selector(".rn-moved")  # the break was not reached, and only the lecturer reads where it went
    assert phone.locator(".rn-moved").count() == 0
    phone.click(".rn-list [data-key^=poll]")
    phone.wait_for_function("document.activeElement.innerText.includes('What leaves a queue first?')")
    parts = api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]
    assert [part["kind"] for part in parts].count("break") == 1 and parts[-1]["moved_from"]


def test_a_slow_list_never_offers_the_running_part_again(people, api, classroom):
    """The clock comes at once and the list of parts can come late: the next button must already start the next part."""
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    for title in ("First part", "Second part", "Third part"):
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": title, "minutes": 5})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    lecturer.wait_for_selector(".rn-next:has-text('First part')")
    held, holding = [], [True]
    lecturer.route(f"**/api/sessions/{lecture}/parts", lambda route: held.append(route) if holding else route.continue_())
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now:has-text('First part')")
    lecturer.wait_for_timeout(800)
    assert "Second part" in lecturer.inner_text(".rn-next")
    slow = held.pop()
    old = slow.fetch()  # read now, and it arrives after a newer one
    holding.clear()
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now:has-text('Second part')")
    lecturer.wait_for_selector(".rn-next:has-text('Third part')")
    slow.fulfill(response=old)
    lecturer.wait_for_timeout(500)
    assert "Second part" in lecturer.inner_text(".rn-now") and "Third part" in lecturer.inner_text(".rn-next")


def test_a_part_that_ends_asks_if_its_topic_was_covered(people, api, classroom):
    """Two topics are taught as parts. One press covers the first, and the second stays for the next class."""
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    for part in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]:
        api(lecturer, "DELETE", f"/api/parts/{part['id']}")
    for title in ("Why two stacks?", "What is a deque?"):
        api(lecturer, "POST", f"/api/courses/{COURSE}/plan", {"kind": "own", "label": title})
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": title, "minutes": 5})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now >> text=Why two stacks?")
    assert lecturer.locator(".rn-taught").count() == 0
    lecturer.click("[data-key=start]")  # the next part starts at once: the question about the first one stays
    lecturer.wait_for_selector(".rn-taught >> text=Why two stacks?")
    lecturer.wait_for_timeout(800)  # a press that comes at once is the second half of a double click
    lecturer.click("[data-key=taught]")
    lecturer.wait_for_selector(".rn-taught", state="detached")
    lecturer.click("[data-key=end]")
    lecturer.wait_for_selector(".rn-taught >> text=What is a deque?")
    lecturer.wait_for_timeout(800)
    lecturer.click("[data-key=later]")
    lecturer.wait_for_selector(".rn-taught", state="detached")
    topics = {item["label"]: item["done"] for item in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["plan"]}
    assert topics["Why two stacks?"] is True and topics["What is a deque?"] is False
    assert sideways(lecturer) == 0
    with lecturer.expect_response(f"**/api/sessions/{lecture}/plan"), lecturer.expect_response(f"**/api/sessions/{lecture}/parts"):
        lecturer.reload()  # the same lecture opens again. "Return to it next class" was an answer: no second question
    lecturer.wait_for_function("SCLive.connected")
    lecturer.wait_for_timeout(500)
    assert lecturer.locator(".rn-taught").count() == 0


def test_the_last_topic_can_be_covered_after_the_lecture_ended(people, api, classroom):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    for part in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]:
        api(lecturer, "DELETE", f"/api/parts/{part['id']}")
    api(lecturer, "POST", f"/api/courses/{COURSE}/plan", {"kind": "own", "label": "Why two stacks?"})
    api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": "Why two stacks?", "minutes": 5})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now >> text=Why two stacks?")
    api(lecturer, "POST", f"/api/sessions/{lecture}/close", {})
    lecturer.wait_for_selector(".rn-taught >> text=Why two stacks?")
    lecturer.wait_for_timeout(800)
    lecturer.click("[data-key=taught]")
    lecturer.wait_for_selector(".rn-taught", state="detached")
    plan = api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["plan"]
    assert next(item for item in plan if item["label"] == "Why two stacks?")["done"] is True


def test_a_vote_from_another_phone_is_shown_after_the_connection_returns(people, api, classroom):
    phone = people("student@example.com", phone=True)
    phone.add_init_script("""window.sockets = []; const Real = WebSocket;
        window.WebSocket = class extends Real { constructor(...all) { super(...(window.cut ? ['ws://127.0.0.1:9'] : all)); window.sockets.push(this); } };""")
    phone.reload()
    phone.wait_for_selector("#logout-btn:visible")
    open_lecture(phone, classroom.id)
    phone.wait_for_function("SCLive.connected")
    poll = api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "First out?", "options": ["Old", "New"]})
    phone.click("#tab-polls")
    phone.wait_for_selector("#session-polls-list >> text=First out?")
    phone.evaluate("window.cut = true; window.sockets.forEach(socket => socket.close())")
    phone.wait_for_function("!SCLive.connected")
    number = poll.get("poll_id") or poll["id"]
    api(phone, "POST", f"/api/polls/{number}/vote", {"option": 1, "round": 1, "chosen": True})
    assert phone.locator("#session-polls-list [aria-pressed=true]").count() == 0
    phone.evaluate("window.cut = false")
    phone.wait_for_selector("#session-polls-list [aria-pressed=true]:has-text('New')", timeout=30_000)


def test_a_question_that_is_being_written_survives_the_end_of_the_lecture(people, api, classroom):
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    phone.click("#tab-forum")
    box = phone.locator(".forum-composer textarea")
    box.click()
    phone.keyboard.type("Does a queue ")
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    phone.wait_for_selector("#session-header:not(.live)")
    phone.keyboard.type("always wait?")
    assert box.input_value() == "Does a queue always wait?"
    phone.click(".forum-composer button[type=submit], .forum-composer .primary-btn")
    phone.locator("#session-forum-posts").get_by_text("Does a queue always wait?").wait_for()


def test_two_tabs_of_one_student_show_the_same_marks(people, api, classroom):
    classroom.slides(2)
    first = people("student@example.com", phone=True)
    open_lecture(first, classroom.id)
    second = first.context.new_page()
    second.goto(first.url)
    second.wait_for_selector("#logout-btn:visible")
    open_lecture(second, classroom.id)
    second.wait_for_function("SCLive.connected")
    first.click(".ls-pulse")
    second.wait_for_selector(".ls-pulse.on")
    second.click(".ls-pulse")
    first.wait_for_selector(".ls-pulse:not(.on)")


def empty_plan(api, classroom, *parts):
    """A new lecture whose plan holds only these parts."""
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    for part in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["parts"]:
        api(lecturer, "DELETE", f"/api/parts/{part['id']}")
    for part in parts:
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"minutes": 5, **part})
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, lecture)
    lecturer.wait_for_selector("[data-key=start]")
    return lecturer, lecture


def test_a_quick_start_after_another_button_counts(api, classroom):
    """Start, +2 minutes and Start within a second are three meant presses, by mouse and by keyboard."""
    lecturer, _ = empty_plan(api, classroom, {"kind": "task", "title": "First task"}, {"kind": "task", "title": "Second task"},
                             {"kind": "task", "title": "Third task"})
    quick = """async detail => {
        const press = key => { const node = document.querySelector(`#class-run [data-key=${key}]`);
            node.dispatchEvent(new MouseEvent('click', {bubbles: true, detail, clientX: detail && 900, clientY: detail && 400})); };
        const seen = title => new Promise(done => { const look = () => document.querySelector('.rn-now')?.innerText.includes(title) ? done() : setTimeout(look, 5); look(); });
        const next = document.querySelector('.rn-next strong').textContent;
        press('start'); await seen(next); press('more'); press('start');
    }"""
    lecturer.evaluate(quick, 1)
    lecturer.wait_for_selector(".rn-now:has-text('Second task')")
    lecturer.wait_for_timeout(800)
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-now:has-text('Third task')")


def test_a_vote_that_arrives_during_a_press_of_the_space_bar_does_not_lose_it(people, api, classroom):
    lecturer, lecture = empty_plan(api, classroom, {"kind": "question", "title": "First out?", "options": ["Old", "New"], "correct_option": 0},
                                   {"kind": "talk", "title": "The next topic"})
    student = people("student@example.com", phone=True)
    lecturer.click("[data-key=start]")
    lecturer.wait_for_selector(".rn-votes:has-text('0 voted')")
    poll = api(lecturer, "GET", f"/api/sessions/{lecture}/polls")[0]["poll_id"]
    lecturer.wait_for_timeout(800)
    lecturer.focus("[data-key=start]")
    lecturer.keyboard.down(" ")
    api(student, "POST", f"/api/polls/{poll}/vote", {"option": 1, "round": 1, "chosen": True})
    lecturer.wait_for_selector(".rn-votes:has-text('1 voted')")
    lecturer.keyboard.up(" ")
    lecturer.wait_for_selector(".rn-now:has-text('The next topic')")


def test_a_hebrew_question_that_starts_with_code_is_read_from_the_right(people, api, classroom):
    words = "pop אחרי push A, push B, push C. מה חוזר?"
    lecturer, lecture = empty_plan(api, classroom, {"kind": "task", "title": words})
    phone = people("student@example.com", phone=True, hebrew=True)
    open_lecture(phone, lecture)
    lecturer.click("[data-key=start]")
    phone.wait_for_selector(".rn-task strong")
    for page, place in ((phone, ".rn-task strong"), (lecturer, ".rn-now strong")):
        assert page.locator(place).text_content() == f"\u200f{words}"
    field = phone.locator("#session-forum-input")
    field.fill(words)
    assert field.evaluate("node => getComputedStyle(node).direction") == "rtl"
    assert field.input_value() == words  # what is sent has no invisible mark
    field.fill("Why does pop return C?")
    assert field.evaluate("node => getComputedStyle(node).direction") == "ltr"
