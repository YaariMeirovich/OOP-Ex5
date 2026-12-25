"""Worth another look in real browsers: from "I'm lost" in class to "Clear now" at home, and what never leaves the phone."""
import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways

STUDENT = "student@example.com"
PANEL, ROW, SAID = ".al .st-toggle", ".al-row", ".al > [role=status]"
FOCUSED = "document.activeElement.dataset.key || document.activeElement.getAttribute('aria-controls')"
MARKS = """() => Object.keys(localStorage).filter(key => key.startsWith('sc-lost:') && !key.includes(':had:'))
  .flatMap(key => JSON.parse(localStorage.getItem(key)).slides)"""


def ask(api, lecturer, lecture, slide=None, student=None, option=0, text=None):
    """A closed concept question. The second answer is right."""
    if slide:
        api(lecturer, "POST", f"/api/sessions/{lecture}/slide", {"slide": slide})
    poll = api(lecturer, "POST", f"/api/sessions/{lecture}/polls", {"question": text or f"What is on slide {slide}?", "options": ["Wrong", "Right"],
                                                                   "is_concept": True, "correct_option": 1})["poll_id"]
    if student:
        api(student, "POST", f"/api/polls/{poll}/vote", {"option": option})
    api(lecturer, "POST", f"/api/polls/{poll}/close")
    return poll


def end(api, classroom):
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})


def course(page):
    page.evaluate("id => openCourseView(id)", COURSE)
    page.wait_for_selector("#course-next h2")
    page.wait_for_load_state("networkidle")


def press(page, text):
    page.wait_for_selector(".ls-pulse")
    page.wait_for_function("SCLive.connected")
    page.click(".ls-pulse")
    page.wait_for_selector(f".ls-pulse:has-text('{text}')")


def said(page, text):
    page.wait_for_function("([node, text]) => document.querySelector(node).textContent.includes(text)", arg=[SAID, text])


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_press_stays_on_the_phone_and_clearing_it_sends_nothing(people, api, classroom, hebrew):
    classroom.slides(3)
    phone = people(STUDENT, phone=True, hebrew=hebrew)
    phone.set_viewport_size({"width": 360, "height": 740})
    lost, clear_now = ("לא הבנתי", "עכשיו הבנתי") if hebrew else ("m lost", "I understand now")  # the quotes of the selector
    open_lecture(phone, classroom.id)
    assert ("הסימון שלכם נשמר רק בטלפון הזה" if hebrew else "Your own mark stays only on this phone") in phone.inner_text(".ls-promise")
    press(phone, clear_now)
    phone.wait_for_function(f"({MARKS})().join() === '1'")
    press(phone, lost)  # "I understand now" takes it back
    phone.wait_for_function(f"({MARKS})().length === 0")
    press(phone, clear_now)
    phone.wait_for_function(f"({MARKS})().join() === '1'")
    course(phone)  # the lecture is still running
    assert phone.locator(".al:not(.hidden)").count() == 0 and phone.locator("[data-key=againagain], [data-key=practiceagain]").count() == 0
    end(api, classroom)
    course(phone)
    row = phone.locator("[data-key=practiceagain]")
    assert ("שקופית אחת לחזרה" if hebrew else "1 slide to revisit") in row.inner_text()
    assert phone.get_attribute(PANEL, "aria-expanded") == "false" and phone.text_content(SAID) == ""
    row.click()
    phone.wait_for_selector(ROW)
    assert phone.evaluate(FOCUSED) == "study-again"
    phone.click(ROW)
    assert ("אין שאלה על השקופית הזאת" if hebrew else "There is no question for this slide") in phone.inner_text(".al-body")
    assert all(box["height"] >= 44 for box in (phone.locator(".al-choice .btn").nth(n).bounding_box() for n in (0, 1)))
    assert sideways(phone) == 0
    phone.wait_for_load_state("networkidle")
    sent = []
    phone.on("request", lambda request: sent.append((request.method, request.url)))
    phone.locator(".al-choice .btn").first.click()
    phone.wait_for_selector(".al-done")
    said(phone, "עברתם על הכול" if hebrew else "You have been through everything")
    phone.wait_for_timeout(1500)
    assert [request for request in sent if request[0] != "GET" or f"/sessions/{classroom.id}" in request[1]] == []
    assert phone.evaluate(MARKS) == [] and row.count() == 0
    assert phone.evaluate(FOCUSED) == "study-again"
    phone.locator(".al-cleared .btn").click()  # Undo is as quiet as the rest
    phone.wait_for_selector(ROW)
    assert phone.evaluate(MARKS) == [1] and [request for request in sent if request[0] != "GET"] == []


def test_a_press_without_a_connection_is_kept_and_never_sent_later(people, api, classroom):
    classroom.slides(3)
    phone = people(STUDENT, phone=True, hebrew=True)
    open_lecture(phone, classroom.id)
    phone.wait_for_selector(".ls-pulse")
    phone.wait_for_load_state("networkidle")
    phone.context.set_offline(True)
    phone.click(".ls-pulse")
    phone.wait_for_selector(".ls-pulse-note:has-text('הסימון לא נשלח למרצה. כשהחיבור חוזר, לחצו שוב. השקופית נשמרה בטלפון הזה.')")
    assert phone.evaluate(MARKS) == [1]
    sent = []
    phone.on("request", lambda request: sent.append(request.url))
    phone.context.set_offline(False)
    phone.wait_for_function("SCLive.connected", timeout=30_000)
    phone.wait_for_timeout(1500)
    assert not [url for url in sent if url.endswith("/lost")]
    phone.reload()
    end(api, classroom)
    course(phone)
    phone.wait_for_selector("[data-key=practiceagain]")


def test_a_refused_press_is_not_kept(people, classroom):
    classroom.slides(3)
    phone = people(STUDENT, phone=True)
    open_lecture(phone, classroom.id)
    phone.route("**/lost", lambda route: route.fulfill(status=500, json={"detail": "x"}))
    phone.wait_for_selector(".ls-pulse")
    phone.click(".ls-pulse")
    phone.wait_for_selector("#app-toast.show")
    assert phone.evaluate(MARKS) == [] and phone.inner_text(".ls-pulse-note") == ""


def test_signing_out_deletes_the_marks_and_another_account_never_sees_them(people, api, classroom):
    classroom.slides(3)
    phone = people(STUDENT, phone=True)
    open_lecture(phone, classroom.id)
    press(phone, "I understand now")
    phone.wait_for_function(f"({MARKS})().join() === '1'")
    end(api, classroom)
    course(phone)
    phone.evaluate("currentUser.email = 'student2@example.com'")
    assert phone.evaluate("id => SCAgain.step(id)", COURSE) is None
    phone.evaluate("currentUser.email = 'student@example.com'")
    phone.click("#logout-btn")
    phone.wait_for_selector("#login-section:not(.hidden)")
    phone.wait_for_function("!Object.keys(localStorage).some(key => key.startsWith('sc-lost:'))")


@pytest.mark.parametrize("phone, hebrew", [(True, True), (False, False)], ids=["phone-he", "desktop-en"])
def test_the_question_again_the_slide_and_back(people, api, classroom, phone, hebrew):
    classroom.slides(4)
    student = people(STUDENT, phone=phone, hebrew=hebrew)
    for slide in (2, 3):
        ask(api, classroom.lecturer, classroom.id, slide, student)
    end(api, classroom)
    course(student)
    student.click("[data-key=practiceagain]")
    first, second = f"{classroom.id}:2", f"{classroom.id}:3"
    student.click(f"[data-key='{first}']")
    form = student.locator(".al .pr-card")

    def pick(option):
        form.locator(".pr-option").nth(option).click()
        form.locator("button[type=submit]").click()
    pick(0)
    said(student, "לא זו. חזרו לשקופית ונסו שוב." if hebrew else "Not this one. Look at the slide and try again.")
    assert student.locator(".al .pr-option.right").count() == 0
    # To the slide, and back to the same row.
    student.click(".al-slide")
    student.wait_for_function("SCLive.view().slide === 2")
    student.click(".sn-back button")
    student.wait_for_selector(".al-body")
    assert student.evaluate(FOCUSED) == first
    student.wait_for_load_state("networkidle")
    assert student.evaluate(FOCUSED) == first and sideways(student) == 0
    student.click(".al-slide")
    student.wait_for_function("SCLive.view().slide === 2")
    student.go_back()  # the button of the browser does the same
    student.wait_for_selector(".al-body")
    assert student.evaluate(FOCUSED) == first
    pick(1)
    said(student, "נכון" if hebrew else "Correct")
    assert student.locator(".al .pr-option.right").count() == 1
    # Not yet: it stays. Clear now: the next row has the keyboard.
    student.locator(".al-choice .btn").nth(1).click()
    said(student, "השקופית נשארה ברשימה" if hebrew else "Kept in your list")
    assert student.evaluate(FOCUSED) == first
    student.click(f"[data-key='{first}']")
    student.locator(".al-choice .btn").first.click()
    said(student, "סימנתם שזה ברור" if hebrew else "Marked as clear")
    assert student.evaluate(FOCUSED) == second
    student.locator(".al-cleared .btn").click()
    student.wait_for_function(f"({FOCUSED}) === '{first}'")
    for key in (first, second):
        student.click(f"[data-key='{key}']")
        student.locator(".al-choice .btn").first.click()
        student.wait_for_selector(f"[data-key='undo:{key}']")
    student.wait_for_selector(".al-done")
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #course-view-section:not(.hidden)")
    course(student)
    assert student.locator("[data-key=practiceagain]").count() == 0
    student.click(PANEL)
    student.wait_for_selector(".al-done")  # there was something once, so the page says that nothing is left


def test_an_open_practice_question_is_solved_in_the_list(people, api, classroom):
    classroom.slides(3)
    student = people(STUDENT, phone=True)
    poll = ask(api, classroom.lecturer, classroom.id, 2)
    api(classroom.lecturer, "PATCH", f"/api/polls/{poll}/practice", {"in_practice": True, "explanation": "Only the top moves."})
    end(api, classroom)
    course(student)
    assert not student.is_visible(PANEL) and "Practice questions" in student.inner_text(".pl-step.pl-practice")
    api(student, "POST", f"/api/practice/{poll}/answer", {"option": 0})
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #course-view-section:not(.hidden)")
    course(student)
    student.click("[data-key=practiceagain]")
    student.click(ROW)
    student.locator(".al .pr-option").nth(1).click()
    student.click(".al button[type=submit]")
    student.wait_for_selector(".al .pr-status:has-text('Only the top moves.')")
    assert student.locator(".al-choice .btn").count() == 1  # the server has no reason left
    student.wait_for_selector(".st-panel:not(.al) .st-count:has-text('All solved')")
    student.click(".al-choice .btn")
    student.wait_for_selector(ROW, state="detached")
    assert api(student, "GET", f"/api/courses/{COURSE}/practice")[0]["solved"]


def test_an_old_tab_loads_the_list_again(people, api, server, classroom):
    classroom.slides(3)
    first = people(STUDENT)
    ask(api, classroom.lecturer, classroom.id, 2, first)
    end(api, classroom)
    second = first.context.new_page()
    second.goto(server.url)
    second.wait_for_selector("#dashboard-section:not(.hidden)")
    for page in (first, second):
        course(page)
        page.click(PANEL)
        page.click(ROW)
    first.locator(".al-choice .btn").first.click()
    first.wait_for_selector(".al-done")
    second.locator(".al-choice .btn").first.click()
    second.wait_for_selector("#app-toast.show:has-text('This slide changed meanwhile')")
    second.wait_for_selector(".al-done")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_the_marks_of_the_phone_stay_when_the_server_does_not_answer(people, api, classroom, hebrew):
    classroom.slides(3)
    phone = people(STUDENT, phone=True, hebrew=hebrew)
    open_lecture(phone, classroom.id)
    press(phone, "עכשיו הבנתי" if hebrew else "I understand now")
    phone.wait_for_function(f"({MARKS})().join() === '1'")  # the server accepted it before the class moves on
    ask(api, classroom.lecturer, classroom.id, 2, phone)
    phone.route("**/another-look", lambda route: route.abort())  # before the lecture ends, because the page may load the list at once
    end(api, classroom)
    phone.wait_for_selector("#session-header:not(.live)")
    course(phone)
    phone.click(PANEL)
    failed = "לא הצלחנו לטעון את כל הרשימה." if hebrew else "We could not load the whole list."
    assert failed in phone.inner_text(".al-failed") and phone.locator(ROW).count() == 1
    assert sideways(phone) == 0
    phone.unroute("**/another-look")
    phone.click(".al-failed .btn")
    phone.wait_for_function("document.querySelectorAll('.al-row').length === 2 && !document.querySelector('.al-failed')")


def test_the_first_three_then_all_and_only_one_open(people, api, classroom):
    classroom.slides(5)
    student = people(STUDENT, phone=True, hebrew=True)
    for slide in range(1, 6):
        api(student, "PUT", f"/api/sessions/{classroom.id}/notes/{slide}",
            {"text": "", "bookmark": True, "version": 0})
    end(api, classroom)
    course(student)
    assert "5 שקופיות לחזרה" in student.inner_text("[data-key=practiceagain]")
    student.click(PANEL)
    assert student.locator(ROW).count() == 3
    student.click(".al-all:has-text('הצגת הכול')")
    assert student.locator(ROW).count() == 5
    for number in (0, 4):
        student.locator(ROW).nth(number).click()
    assert student.locator(".al-body").count() == 1 and student.locator(".al [aria-expanded=true]").count() == 2


def test_a_lecture_without_slides_opens_its_question(people, api, classroom):
    student = people(STUDENT, phone=True)
    ask(api, classroom.lecturer, classroom.id, None, student, text="Which end does pop use?")
    end(api, classroom)
    course(student)
    assert "1 topic to revisit" in student.inner_text("[data-key=practiceagain]")
    student.click(PANEL)
    student.click(ROW)
    assert "Which end does pop use?" in student.inner_text(ROW) and "null" not in student.inner_text(".al")
    student.click(".al-slide")
    student.wait_for_selector("#session-polls-list .poll-card:visible")
    assert student.evaluate("currentSessionId") == classroom.id


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_question_that_only_the_phone_lists_is_checked_on_the_phone(people, api, classroom, hebrew):
    """The student voted right and pressed "I'm lost". A request for a new try would tell the server about the press."""
    classroom.slides(3)
    phone = people(STUDENT, phone=True, hebrew=hebrew)
    open_lecture(phone, classroom.id)
    press(phone, "עכשיו הבנתי" if hebrew else "I understand now")
    phone.wait_for_function(f"({MARKS})().join() === '1'")
    ask(api, classroom.lecturer, classroom.id, 1, phone, option=1)
    end(api, classroom)
    # The page of the finished lecture points to the list.
    open_lecture(phone, classroom.id)
    phone.wait_for_selector(".sn-back:has-text('%s')" % ("שקופית אחת לחזרה" if hebrew else "1 slide to revisit"))
    phone.click(".sn-back .btn")
    phone.wait_for_selector(ROW)
    phone.click(ROW)
    phone.wait_for_load_state("networkidle")  # opening the page marks notifications as read; that is not about the list
    sent = []
    phone.on("request", lambda request: sent.append(f"{request.method} {request.url}"))
    phone.locator(".pr-card input").first.check()
    phone.click(".pr-card [type=submit]")
    phone.wait_for_selector(".pr-status:has-text('%s')" % ("לא זו." if hebrew else "Not this one."))
    assert phone.locator(".pr-right").count() == 0
    phone.locator(".pr-card input").last.check()
    phone.click(".pr-card [type=submit]")
    phone.wait_for_selector(".pr-right")
    phone.wait_for_timeout(500)
    assert [request for request in sent if not request.startswith("GET")] == []
    assert sideways(phone) == 0


def test_a_press_that_was_not_sent_can_be_taken_back(people, classroom):
    classroom.slides(3)
    phone = people(STUDENT, phone=True)
    open_lecture(phone, classroom.id)
    phone.wait_for_selector(".ls-pulse")
    phone.wait_for_load_state("networkidle")
    phone.context.set_offline(True)
    phone.click(".ls-pulse")
    phone.click(".ls-pulse-note button")
    phone.wait_for_selector(".ls-pulse-note:has-text('The mark was removed from this phone.')")
    assert phone.evaluate(MARKS) == [] and phone.evaluate("document.activeElement.matches('.ls-pulse')")


def test_the_page_says_when_the_browser_saves_nothing(people, classroom):
    classroom.slides(3)
    phone = people(STUDENT, phone=True)
    open_lecture(phone, classroom.id)
    phone.wait_for_function("SCLive.connected")
    phone.evaluate("() => { Storage.prototype.setItem = () => { throw new Error('full'); }; }")
    phone.click(".ls-pulse")
    phone.wait_for_selector(".ls-pulse-note:has-text('did not save the slide for later')")


def test_a_mark_is_listed_without_the_server_even_when_the_phone_did_not_see_the_end(people, api, classroom):
    classroom.slides(3)
    phone = people(STUDENT, phone=True)
    open_lecture(phone, classroom.id)
    press(phone, "I understand now")
    phone.evaluate("goHome()")
    end(api, classroom)
    phone.route("**/another-look", lambda route: route.abort())
    course(phone)
    phone.click(PANEL)
    phone.wait_for_selector(ROW)
    assert phone.locator(ROW).count() == 1


def test_the_list_of_one_student_is_never_shown_to_the_next_one(people, api, classroom):
    """The session ended by itself and somebody else signed in on the same page, without a reload."""
    classroom.slides(3)
    page = people(STUDENT)
    ask(api, classroom.lecturer, classroom.id, 1, page)
    end(api, classroom)
    course(page)
    page.click(PANEL)
    page.wait_for_selector(ROW)
    page.evaluate("sessionExpired()")
    page.route("**/another-look", lambda route: route.abort())
    page.evaluate("currentUser = {email: 'student2@example.com', name: 'Another student', role: 'student'}")
    page.evaluate("id => openCourseView(id)", COURSE)
    page.wait_for_selector(".al-failed", state="attached")
    assert page.locator(ROW).count() == 0
