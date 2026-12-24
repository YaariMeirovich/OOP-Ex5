"""The learning loop in real browsers: plan, prepare, ask in class, look back, practise and see the next result."""
import re

import pytest

from .conftest import COURSE, ROOT, open_lecture, sideways

STUDENTS = ["student@example.com", "student2@example.com", "student3@example.com"]


def open_course(page):
    page.evaluate("id => openCourseView(id)", COURSE)
    page.wait_for_selector("#course-view-section:not(.hidden)")


def vote(page, option):
    page.click(f"#session-polls-list button.sc-poll-option >> nth={option}")
    page.wait_for_selector("#session-polls-list button.sc-poll-option[aria-pressed=true]")


def test_topic_from_plan_to_practice(people, api):
    lecturer = people("lecturer@example.com")
    students = [people(email, phone=True, hebrew=email == STUDENTS[2]) for email in STUDENTS]
    # Before class: one topic; every student says what they need.
    item = api(lecturer, "POST", f"/api/courses/{COURSE}/plan", {"kind": "own", "label": "Which end does pop use?"})
    api(lecturer, "PUT", f"/api/courses/{COURSE}/prep", {"goal": "Read about stacks", "topics": ["Push and pop"]})
    open_course(students[0])
    students[0].wait_for_selector("#course-next:has-text('Read about stacks')")
    assert sideways(students[0]) <= 0
    prep = api(students[0], "GET", f"/api/courses/{COURSE}/my-steps")["prep"]["id"]
    for page in students:
        api(page, "POST", f"/api/courses/{COURSE}/prep/answer", {"prep_id": prep, "needs": [0]})
    # In class: the lecturer sees the need and asks the planned question from the plan card.
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    for page in (lecturer, *students):
        open_lecture(page, lecture)
    lecturer.wait_for_selector("#lecture-plan:has-text('Push and pop')")
    if not lecturer.is_visible("#lecture-plan button"):
        lecturer.click("#lecture-plan summary")
    lecturer.click("#lecture-plan button:has-text('Ask a concept question')")
    assert lecturer.input_value("#poll-question") == "Which end does pop use?"
    for number, text in enumerate(("The bottom", "The top")):
        lecturer.fill(f"#poll-options-list input >> nth={number}", text)
    lecturer.select_option("#poll-correct", "The top")
    lecturer.click("#poll-compose-form button[type=submit]")
    for page in students:
        page.click("#tab-polls")
        page.wait_for_selector("#session-polls-list button.sc-poll-option")
        assert page.locator(".pv-is-correct").count() == 0
    for page, option in zip(students, (0, 0, 1)):
        vote(page, option)
    lecturer.click("button:has-text('Discuss and revote')")
    for page in students:
        page.wait_for_function("!document.querySelector('#session-polls-list .sc-poll-option[aria-pressed=true]')")
        vote(page, 1)
    poll = api(lecturer, "GET", f"/api/sessions/{lecture}/polls")[0]
    raw = str(api(students[0], "GET", f"/api/sessions/{lecture}/polls"))
    assert not re.search(r"'correct_option': \d", raw), raw
    lecturer.wait_for_function("document.querySelector('#session-polls-list').innerText.includes('3')")
    lecturer.click("button:has-text('Close voting')")
    students[0].wait_for_selector("text=Of the 3 who voted twice: 1 correct before, 3 after")
    # The lecturer keeps the question for practice, with an explanation.
    lecturer.wait_for_selector(".pv-practice:not(.hidden)")
    lecturer.fill(".pv-practice textarea", "A stack adds and removes at the top.")
    lecturer.click(".pv-practice button:has-text('Add to practice')")
    lecturer.wait_for_selector("text=In practice")
    api(lecturer, "POST", f"/api/sessions/{lecture}/close", {})
    # After class: no answer in the data before the student solves it, and the result is on the plan.
    before = str(api(students[0], "GET", f"/api/courses/{COURSE}/practice"))
    assert "adds and removes" not in before
    wrong = api(students[0], "POST", f"/api/practice/{poll['poll_id']}/answer", {"option": 0})
    assert not wrong["correct"] and "adds and removes" not in str(wrong)
    assert "adds and removes" in str(api(students[0], "POST", f"/api/practice/{poll['poll_id']}/answer", {"option": 1}))
    plan = api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["plan"]
    assert plan[0]["id"] == item["id"] and plan[0]["now"] == {
        "correct": 3, "voters": 3, "both": {"voters": 3, "before": 1, "after": 3}}


def test_look_back_moves_only_that_student(people, api, server, classroom):
    classroom.slides(5)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    looking, other = people(STUDENTS[0], phone=True), people(STUDENTS[1], phone=True)
    for page in (looking, other):
        open_lecture(page, classroom.id)
        page.wait_for_function("SCLive.view().slide === 3")
    looking.click(".ls-nav button >> nth=0")
    looking.wait_for_selector("#live-return")
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 4})
    other.wait_for_function("SCLive.view().slide === 4")
    looking.wait_for_selector("#live-return:has-text('The class is on slide 4.')")
    assert looking.evaluate("SCLive.view().slide") == 2
    assert looking.request.get(f"{server.url}/api/sessions/{classroom.id}/slides/5").status == 403  # not shown yet
    server.stop()
    looking.wait_for_function("!SCLive.connected")
    server.start()
    looking.wait_for_function("SCLive.connected", timeout=30_000)
    assert looking.evaluate("SCLive.view().slide") == 2
    looking.click("#live-return button")
    looking.wait_for_function("SCLive.view().slide === 4")
    assert looking.locator("#live-return").count() == 0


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


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_plan_card_shows_the_new_result_without_reload(people, api, hebrew):
    lecturer = people("lecturer@example.com", hebrew=hebrew)
    students = [people(email, phone=True) for email in STUDENTS]
    concept = {"question": "Which end does pop use?", "options": ["The bottom", "The top"], "is_concept": True, "correct_option": 1}

    def start():
        return api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]

    def answer(poll, options):
        for page, option in zip(students, options):
            api(page, "POST", f"/api/polls/{poll}/vote", {"option": option})
    # The first lecture: nobody was right, so the question goes into the plan.
    first = start()
    poll = api(lecturer, "POST", f"/api/sessions/{first}/polls", concept)["poll_id"]
    answer(poll, (0, 0, 0))
    api(lecturer, "POST", f"/api/sessions/{first}/close", {})
    for item in ({"kind": "poll", "source_id": str(poll), "label": "Pop"}, {"kind": "own", "label": "Queues"}):
        api(lecturer, "POST", f"/api/courses/{COURSE}/plan", item)
    # The next lecture: asked from the card, answered and closed, with the card open all the time.
    second = start()
    open_lecture(lecturer, second)
    lecturer.wait_for_selector("#lecture-plan summary", state="attached")
    if lecturer.locator(".projecting").count():
        lecturer.click("#qr-project-button")
    lecturer.click("#lecture-plan summary")
    lecturer.evaluate("window.sameLoad = true")
    row, other = (lecturer.locator("#lecture-plan .pl-plan li", has_text=text) for text in ("Pop", "Queues"))
    other.locator(".pl-covered").click()
    lecturer.wait_for_selector("#lecture-plan li.done")
    row.locator("button").click()
    for number, text in enumerate(concept["options"]):
        lecturer.fill(f"#poll-options-list input >> nth={number}", text)
    lecturer.select_option("#poll-correct", "The top")
    lecturer.click("#poll-compose-form button[type=submit]")
    lecturer.wait_for_selector("#session-polls-list button:has-text('%s')" % ("סגירת" if hebrew else "Close voting"))
    answer(api(lecturer, "GET", f"/api/sessions/{second}/polls")[0]["poll_id"], (1, 1, 0))
    row.locator("button").focus()
    # Closed on another screen of the lecturer, so the test itself does not move the focus on this one.
    tablet = lecturer.context.new_page()
    tablet.goto(lecturer.url.split("/#")[0])
    tablet.wait_for_selector("#dashboard-section:not(.hidden), #session-view-section:not(.hidden)")
    open_lecture(tablet, second)
    if tablet.locator(".projecting").count():
        tablet.click("#qr-project-button")
    tablet.click("button:has-text('%s')" % ("סגירת הה" if hebrew else "Close voting"))
    row.locator(".pl-trend").wait_for()
    text = row.locator(".pl-trend").inner_text()
    assert re.findall(r"\d", text) == ["0", "3", "2", "3"], text
    assert lecturer.evaluate("document.activeElement === document.querySelector('#lecture-plan li:not(.done) button')")
    assert lecturer.evaluate("window.sameLoad && document.querySelector('#lecture-plan details').open")
    assert other.count() == 1 and other.locator("input").is_checked()  # covered in this class, still on the card
    assert sideways(lecturer) <= 0


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_lost_slide_from_class_to_covered_and_never_back(people, api, server, hebrew):
    """The whole circle with the real slide words: lost, planned, prepared, asked, solved, covered."""
    lecturer = people("lecturer@example.com", hebrew=hebrew)
    students = [people(email, phone=True, hebrew=hebrew) for email in STUDENTS]
    first = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    deck = (ROOT / "examples" / "demo.pdf").read_bytes()
    assert lecturer.request.post(f"{server.url}/api/sessions/{first}/slides", multipart={
        "file": {"name": "slides.pdf", "mimeType": "application/pdf", "buffer": deck}}).ok
    api(lecturer, "POST", f"/api/sessions/{first}/slide", {"slide": 3})
    for page in students:
        open_lecture(page, first)
        page.click(".ls-pulse")
        page.wait_for_selector(".ls-pulse.on")
    open_lecture(lecturer, first)
    lecturer.wait_for_function("/3/.test(document.querySelector('.ls-readouts')?.innerText || '')")
    api(lecturer, "POST", f"/api/sessions/{first}/close", {})
    # The suggestion says what the slide is about, and goes into the plan.
    open_course(lecturer)
    row = lecturer.locator(".pl-suggestions li")
    row.wait_for()
    label = api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["suggestions"][0]["label"]
    words = label.split(": ", 1)[1]
    shown = f"שקופית 3: {words}" if hebrew else label
    assert row.locator("strong").inner_text() == shown
    row.locator("button").click()
    lecturer.wait_for_selector(".pl-plan li")
    row.wait_for(state="detached")
    # The big button brings the plan into the preparation.
    lecturer.click(".pl-class .btn-marker")
    assert lecturer.input_value("#pl-topic0") == shown
    lecturer.click(".pl-form button[type=submit]")
    lecturer.wait_for_selector(".pl-totals")
    assert lecturer.locator("[data-key=use]").count() == 1
    for page in students:
        open_course(page)
        assert page.locator(".pl-check").inner_text().strip() == shown
        assert sideways(page) <= 0
        page.click(".pl-check")
        page.click(".pl-prep .btn-marker")
        page.wait_for_selector(".pl-done")
    assert api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["suggestions"] == []  # no second copy
    # In class: asked from the card, everybody is right, and the earlier evidence stays beside the result.
    second = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, second)
    lecturer.wait_for_selector("#lecture-plan summary", state="attached")
    if lecturer.locator(".projecting").count():
        lecturer.click("#qr-project-button")
    lecturer.click("#lecture-plan summary")
    lecturer.click("#lecture-plan .pl-plan button")
    assert lecturer.input_value("#poll-question") == shown
    for number, text in enumerate(("Wrong", "Right")):
        lecturer.fill(f"#poll-options-list input >> nth={number}", text)
    lecturer.select_option("#poll-correct", "Right")
    lecturer.click("#poll-compose-form button[type=submit]")
    for page in students:
        open_lecture(page, second)
        page.click("#tab-polls")
        vote(page, 1)
    lecturer.click("#lecture-plan summary")
    lecturer.click("button:has-text('%s')" % ("סגירת הה" if hebrew else "Close voting"))
    trend = lecturer.locator("#lecture-plan .pl-trend")
    trend.wait_for(state="attached")
    lecturer.wait_for_selector(".pv-practice textarea")
    assert not lecturer.evaluate("document.activeElement.closest('.pv-practice')")
    assert not lecturer.evaluate("document.querySelector('#lecture-plan details').open")  # only the link opens it
    lecturer.click("#session-polls-list button:has-text('%s')" % ("חזרה לנושא" if hebrew else "Back to the topic"))
    trend.wait_for()
    assert lecturer.evaluate("document.activeElement.matches('#lecture-plan .pl-covered input')")
    assert re.findall(r"\d", trend.inner_text()) == ["3", "3", "3"], trend.inner_text()
    lecturer.click("#lecture-plan .pl-covered")
    lecturer.wait_for_selector("#lecture-plan li.done")
    api(lecturer, "POST", f"/api/sessions/{second}/close", {})
    # Covered: neither the slide nor the preparation nor the question suggests it again.
    open_course(lecturer)
    lecturer.wait_for_selector(".pl-plan li.done")
    assert re.findall(r"\d", lecturer.locator(".pl-class .pl-trend").inner_text()) == ["3", "3", "3"]
    assert lecturer.locator(".pl-suggestions").count() == 0


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_the_line_shows_what_came_back_and_what_waits(people, api, hebrew):
    """Two topics of one lecture: the covered bar ends at a lecture, the open one runs on to the next class."""
    lecturer = people("lecturer@example.com", hebrew=hebrew)
    students = [people(email) for email in STUDENTS]

    def lecture(topics=()):
        number = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
        for topic in topics:
            poll = api(lecturer, "POST", f"/api/sessions/{number}/polls", {
                "question": topic, "options": ["No", "Yes"], "is_concept": True, "correct_option": 1})["poll_id"]
            for student in students:
                api(student, "POST", f"/api/polls/{poll}/vote", {"option": 0})
            api(lecturer, "POST", f"/api/polls/{poll}/close")
            items.append(api(lecturer, "POST", f"/api/courses/{COURSE}/plan",
                             {"kind": "poll", "source_id": str(poll), "label": topic})["id"])
        api(lecturer, "POST", f"/api/sessions/{number}/close", {})
    items = []
    long_name = "Why does a balanced tree need a rotation after almost every insertion, and what does it cost? " * 2
    lecture(("Pop", long_name[:115]))
    lecture()
    api(lecturer, "PATCH", f"/api/plan/{items[0]}", {"done": True})
    open_course(lecturer)
    lanes = {done: lecturer.locator(f"#course-next .sm-lane{'.done' if done else ':not(.done)'}") for done in (True, False)}
    for lane in lanes.values():
        lane.wait_for()
    covered, waiting = (lanes[done].locator(".sm-bar").bounding_box() for done in (True, False))
    begins = (lambda box: box["x"] + box["width"]) if hebrew else (lambda box: box["x"])
    assert abs(begins(covered) - begins(waiting)) < 3  # both were marked in the first lecture
    assert waiting["width"] > covered["width"] * 1.8
    # A long semester on a phone: the line scrolls inside its box, and the names stay in view.
    for _ in range(11):
        lecture()
    phone = people("lecturer@example.com", phone=True, hebrew=hebrew)
    open_course(phone)
    phone.wait_for_selector("#course-next .sm-stop.earlier", state="attached")
    assert phone.locator("#course-next .sm-stop").count() == 13  # earlier ones, eleven lectures and the next class
    assert sideways(phone) <= 0
    name = phone.locator("#course-next .sm-lane:not(.done) .sm-name").bounding_box()
    assert name["x"] >= 0 and name["x"] + name["width"] <= 375
    # The lectures and the homework are one press away from the top.
    phone.locator(".stat-strip button").nth(1).click()
    phone.wait_for_function("document.activeElement.id === 'course-assignments-heading'")
    if phone.locator("[data-go=overview]").count():  # the default look shows one place of the course at a time
        phone.click("[data-go=overview]")
    phone.locator("#course-next .sm-stop button").last.click()
    phone.wait_for_selector("#session-view-section:not(.hidden)")


def test_lecturer_sees_how_the_same_students_moved(people, api, classroom):
    """Two of five are right in both votes. Only the lecturer learns that two students changed their answer."""
    board = classroom.lecturer
    emails = [*STUDENTS, "extra1@example.com", "extra2@example.com"]
    for email in emails[3:]:
        api(board, "POST", f"/api/courses/{COURSE}/students", {"email": email})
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
