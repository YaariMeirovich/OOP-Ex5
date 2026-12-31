"""Small faults that people found while they studied with the site as students."""
import re
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, open_checkin, open_lecture, sideways
from .test_course_link import start
from .test_course_tools import open_tab, questions  # noqa: F401 (a fixture)

STUDENT = "student@example.com"
CONTRAST = """button => {
  const canvas = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const seen = (...colors) => { canvas.fillStyle = '#fff'; canvas.fillRect(0, 0, 1, 1);
    colors.forEach(color => { canvas.fillStyle = color; canvas.fillRect(0, 0, 1, 1); });
    const [r, g, b] = [...canvas.getImageData(0, 0, 1, 1).data].map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b; };
  const under = [];  // a button without a colour of its own shows what is behind it
  for (let node = button; node; node = node.parentElement) under.unshift(getComputedStyle(node).backgroundColor);
  const [a, b] = [seen(...under), seen(...under, getComputedStyle(button).color)].sort((a, b) => b - a);
  return (a + .05) / (b + .05);
}"""


@pytest.fixture
def homework(people, server):
    lecturer = people("lecturer@example.com")
    made = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Recursion exercise", "description": "Solve it", "due_date": str(date.today() - timedelta(days=9))})
    return lecturer, made.json()["assignment_id"]


def hand_in(page, server, assignment, *files):
    answer = page.request.post(f"{server.url}/api/assignments/{assignment}/submissions", multipart={
        "files": files[0]} if len(files) == 1 else {f"file{'s' * (n == 0)}": file for n, file in enumerate(files)})
    assert answer.ok, answer.text()


def code(name="stack.py"):
    return {"name": name, "mimeType": "text/plain", "buffer": b"stack = []"}


@pytest.mark.parametrize("layer", [False, True], ids=["browser", "iphone"])
def test_a_poll_calls_also_in_full_screen(people, api, classroom, layer):
    classroom.slides(3)
    student = people(STUDENT, phone=layer, hebrew=True)
    if layer:
        student.evaluate("() => { Element.prototype.requestFullscreen = () => Promise.reject(new Error('not on an iPhone')); }")
    open_lecture(student, classroom.id)
    student.click(".ls-full")
    strip = student.locator(".ls-full-vote")
    student.wait_for_function("document.querySelector('.ls-main').matches(':fullscreen, .is-full')")
    expect(strip).to_be_hidden()
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {
        "question": "Which end?", "options": ["Top", "Bottom"], "duration_seconds": None, "is_active": True})
    expect(strip).to_be_visible()
    assert strip.locator("span").evaluate(CONTRAST) >= 4.5
    box, size = strip.bounding_box(), student.viewport_size
    assert box["x"] >= 0 and box["x"] + box["width"] <= size["width"] and box["y"] + box["height"] <= size["height"]
    strip.locator("button").click()
    student.wait_for_function("!document.querySelector('.ls-main').matches(':fullscreen, .is-full')")
    expect(strip).to_be_hidden()
    expect(student.locator("button.sc-poll-option").first).to_be_in_viewport()
    student.locator("button.sc-poll-option").first.click()
    student.wait_for_function("!pollWaitingForMe()")
    student.click(".ls-full")  # nothing waits any more
    student.wait_for_timeout(300)
    expect(strip).to_be_hidden()


def test_the_buttons_on_the_slide_can_be_read_under_the_pointer(people, classroom):
    classroom.slides(3)
    student = people(STUDENT)
    open_lecture(student, classroom.id)
    student.add_style_tag(content="* { transition: none !important; }")
    buttons = [".ls-full", ".ls-pulse", ".ls-ask"]
    for full in (False, True):
        if full:
            student.click(".ls-full")
            student.wait_for_function("document.fullscreenElement")
            buttons = [".ls-full"]
        for button in buttons:
            student.hover(button)
            assert student.locator(button).evaluate(CONTRAST) >= 4.5, button


def test_a_student_without_a_course_and_lectures_reads_hebrew(people, api):
    lecturer = people("lecturer2@example.com")
    course = api(lecturer, "POST", "/api/courses", {"title": "Empty"})["course_id"]
    page = people(STUDENT, hebrew=True)
    lines = page.evaluate("""() => ['Open the link that your lecturer sent, or paste it in “Join a course”.',
        'No lectures yet. They appear here when they end.', 'Submitted files: queue.py, notebook.png'].map(SC_I18N.t)""")
    assert course and lines[2] == "הקבצים שהוגשו: queue.py, notebook.png"
    assert not any(re.search("[a-z]{3}", line) for line in lines[:2]), lines


def test_the_words_of_the_lecturer_stay_with_the_old_grade(people, api, server, homework):
    lecturer, assignment = homework
    student = people(STUDENT)
    hand_in(student, server, assignment, code())
    sent = api(lecturer, "GET", f"/api/assignments/{assignment}/submissions")[0]
    api(lecturer, "POST", f"/api/submissions/{sent['id']}/grade", {
        "grade": 81, "approved": True, "version": sent["version"], "feedback": "Look at the empty stack."})
    student.evaluate("id => openAssignmentView(id, 'Recursion exercise')", assignment)
    expect(student.locator(".lecturer-words")).to_have_text("Look at the empty stack.")
    student.click("#open-submit-popup")
    student.set_input_files("#student-file-upload", code("stack2.py"))
    student.click("#submit-assignment-button")
    student.wait_for_selector(".my-waiting")
    expect(student.locator(".my-grade")).to_contain_text("81")
    expect(student.locator(".lecturer-words")).to_have_text("Look at the empty stack.")
    # Graded again without new words: the old words are still beside the old grade.
    sent = api(lecturer, "GET", f"/api/assignments/{assignment}/submissions")[0]
    api(lecturer, "POST", f"/api/submissions/{sent['id']}/grade", {"grade": 90, "approved": True, "version": sent["version"]})
    student.evaluate("loadMyAssignmentSubmission()")
    expect(student.locator(".my-grade")).to_contain_text("90")
    expect(student.locator("#student-feedback-box")).to_contain_text("Look at the empty stack.")


def test_a_practice_answer_survives_a_reload_for_its_owner_only(people, questions):  # noqa: F811
    phone = people(STUDENT, phone=True)
    open_tab(phone, "practice")
    phone.click(".pr-step >> nth=2")
    phone.fill(".pr-answer textarea", "First come, first served")
    phone.reload()
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    open_tab(phone, "practice")
    expect(phone.locator(".pr-answer textarea")).to_have_value("First come, first served")
    phone.click(".pr-answer button[type=submit]")  # sent: nothing is kept
    phone.wait_for_selector(".pr-result")
    assert "First come" not in phone.evaluate("JSON.stringify(sessionStorage)")
    phone.click(".pr-step >> nth=1")
    phone.fill(".pr-answer textarea", "mine = 1")
    phone.evaluate("logout()")
    phone.wait_for_selector("#login-section:not(.hidden)")
    assert "mine" not in phone.evaluate("JSON.stringify(sessionStorage)")
    phone.evaluate("""async () => { const json = {email: 'student2@example.com'}, {demo_code: code} = await api('/api/auth/request-otp', {method: 'POST', json});
        await api('/api/auth/verify-otp', {method: 'POST', json: {...json, code}}); enterApp(await api('/api/auth/me'), true); }""")
    open_tab(phone, "practice")
    phone.click(".pr-step >> nth=1")
    expect(phone.locator(".pr-answer textarea")).to_have_value("")


def test_a_note_that_was_not_sent_waits_beside_its_own_slide(people, api, classroom):
    lecturer, student = classroom.lecturer, people(STUDENT)
    classroom.slides()
    open_lecture(student, classroom.id)
    student.click(".ls-pulse")
    student.fill(".ls-note input", "What does pop return?")
    student.click("#session-forum-input")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 2})
    student.wait_for_function("SCLive.view().slide === 2")
    expect(student.locator(".ls-note input")).to_have_value("What does pop return?")
    expect(student.locator(".ls-pulse-note")).to_have_text("Your note is about slide 1.")
    student.click(".ls-note button")
    expect(student.locator(".ls-note")).to_be_hidden()
    mine = {mark["slide"]: mark["note"] for mark in api(student, "GET", f"/api/sessions/{classroom.id}/unclear")["mine"]}
    assert mine == {1: "What does pop return?"}
    # A note that is deleted instead does not hold the slide.
    student.click(".ls-pulse")
    student.fill(".ls-note input", "Never mind")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    expect(student.locator(".ls-pulse-note")).to_have_text("Your note is about slide 2.")
    student.fill(".ls-note input", "")
    student.click("#session-forum-input")
    expect(student.locator(".ls-note")).to_be_hidden()


def test_a_late_note_leaves_the_box_to_the_slide_on_the_screen(people, api, classroom):
    lecturer, student = classroom.lecturer, people(STUDENT)
    classroom.slides()
    open_lecture(student, classroom.id)
    note, says = student.locator(".ls-note input"), student.locator(".ls-pulse-note")

    def turn(slide):
        api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": slide})
        student.wait_for_function("slide => SCLive.view().slide === slide", arg=slide)

    student.click(".ls-pulse")
    note.fill("About the first")
    student.click(".ls-note button")
    expect(says).to_contain_text("sees your note")
    turn(2)
    student.click(".ls-pulse")
    note.fill("About the second")
    turn(1)
    expect(says).to_have_text("Your note is about slide 2.")
    student.click(".ls-note button")
    expect(note).to_have_value("About the first")
    expect(student.get_by_text("Your note was sent.")).to_be_visible()
    turn(2)
    expect(note).to_have_value("About the second")
    expect(says).to_contain_text("sees your note")


def test_the_call_to_a_lecture_is_not_answered_by_typing(people, api):
    lecturer, student = people("lecturer@example.com"), people(STUDENT)
    open_tab(student, "practice")
    student.evaluate("""() => { const field = document.createElement('textarea'); field.id = 'words'; document.querySelector('#practice').append(field); field.focus(); }""")
    student.wait_for_function("notificationInitialized")
    student.keyboard.type("Last in")
    lecture = start(lecturer, api)
    expect(student.locator("#sure-title")).to_contain_text("has started", timeout=9000)
    student.keyboard.type(" first out ")
    student.keyboard.press("Enter")
    student.wait_for_timeout(300)
    expect(student.locator("#sure-overlay")).to_be_visible()
    student.keyboard.press("Tab")
    assert student.evaluate("document.activeElement.id") == "sure-no"
    student.keyboard.press("Tab")
    assert student.evaluate("document.activeElement.id") == "sure-yes"
    # The lecture ended without this student: the question goes away, and the words are where they were.
    api(lecturer, "POST", f"/api/sessions/{lecture}/close", {"approve_mismatch": True})
    expect(student.locator("#sure-overlay")).to_be_hidden(timeout=9000)
    assert student.evaluate("[document.activeElement.id, document.activeElement.value]") == ["words", "Last in"]


def test_a_file_that_cannot_be_read_is_refused_at_once(people, homework):
    student = people(STUDENT, hebrew=True)
    student.evaluate("id => openAssignmentView(id)", homework[1])
    student.click("#open-submit-popup")
    student.set_input_files("#student-file-upload", [code("bad.exe"), code("good.py")])
    expect(student.locator("#pending-files-list li")).to_have_count(1)
    expect(student.locator("#submit-progress .failed")).to_contain_text("סוג קובץ לא נתמך: bad.exe")
    assert student.locator("#app-toast.show").count() == 0
    student.set_input_files("#student-file-upload", code("other.py"))
    expect(student.locator("#submit-progress")).to_be_hidden()
    # What only the server can see is also said once.
    student.set_input_files("#student-file-upload", {"name": "empty.py", "mimeType": "text/plain", "buffer": b""})
    student.click("#submit-assignment-button")
    expect(student.locator("#submit-progress .failed")).to_be_visible()
    assert student.locator("#app-toast.show").count() == 0


def test_a_new_grade_stays_on_the_bell_until_it_is_opened(people, api, server, homework):
    lecturer, assignment = homework
    student = people(STUDENT)
    hand_in(student, server, assignment, code())
    api(student, "POST", "/api/notifications/read-all")
    sent = api(lecturer, "GET", f"/api/assignments/{assignment}/submissions")[0]
    api(lecturer, "POST", f"/api/submissions/{sent['id']}/grade", {"grade": 81, "approved": True, "version": sent["version"]})
    student.evaluate("id => openCourseView(id)", COURSE)
    student.reload()
    student.wait_for_selector("#course-view-section:not(.hidden)")
    student.wait_for_timeout(1000)
    expect(student.locator("#notification-count")).to_have_text("1")
    student.click("#course-tabs [data-go=work]")
    student.click(".course-assignment-tile:visible")
    student.wait_for_selector(".my-grade")
    expect(student.locator("#notification-count")).to_be_hidden(timeout=9000)


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_mistyped_code_says_to_check_the_digits(people, classroom, hebrew):
    student = people(STUDENT, phone=True, hebrew=hebrew)
    open_checkin(student, classroom.id)
    student.fill("#scan-qr-token", "12345678")
    student.keyboard.press("Enter")
    expect(student.locator("#checkin-result .problem")).to_contain_text("בדקו את הספרות" if hebrew else "Check the digits")


def test_a_note_and_the_part_of_the_course_survive_a_reload(people, api, classroom):
    classroom.slides(2)
    student = people(STUDENT)
    open_lecture(student, classroom.id)
    student.click(".ls-pulse")
    student.fill(".ls-note input", "Why is it on top")
    student.reload()
    expect(student.locator(".ls-note input")).to_have_value("Why is it on top")
    student.click("#checkin-later")
    student.click(".ls-note button")
    expect(student.locator(".ls-pulse-note")).to_contain_text("sees your note")
    student.evaluate("id => openCourseView(id, 'Course')", COURSE)
    student.click('#course-tabs [data-go="work"]')
    student.reload()
    expect(student.locator('#course-tabs [data-go="work"]')).to_have_attribute("aria-current", "true")


def test_all_eight_digits_of_the_code_are_seen_on_a_narrow_phone(people, classroom):
    student = people(STUDENT, phone=True)
    student.set_viewport_size({"width": 320, "height": 640})
    open_checkin(student, classroom.id)
    student.fill("#scan-qr-token", "98765432")
    assert student.eval_on_selector("#scan-qr-token", "field => field.scrollWidth <= field.clientWidth")
    assert student.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_names_of_several_files_keep_their_direction(people, server, homework):
    student = people(STUDENT, hebrew=True)
    hand_in(student, server, homework[1], code("stack (גרסה סופית).py"), code("b.txt"))
    student.evaluate("id => openAssignmentView(id, 'Recursion exercise')", homework[1])
    expect(student.locator(".my-file small")).to_have_text("הקבצים שהוגשו: \u2068stack (גרסה סופית).py\u2069, \u2068b.txt\u2069")
    expect(student.locator(".my-file a")).to_have_text("הורדת הקבצים")


# Place: what the student reads, what the lecturer reads (None: the place is not for them).
EMPTY = {
    "#ai-summary-text": ("הסיכום יופיע כאן אחרי שהמרצה יפרסם אותו.", 'כתבו סיכום למטה ולחצו "שמירת הסיכום" כדי שהסטודנטים יראו אותו.'),
    "#session-polls-list": ("סקרים יופיעו כאן כשהמרצה יפתח אותם.", 'לחצו "סקר חדש" כדי לשאול את הכיתה.'),
    "#practice .course-empty": ("שאלות התרגול נכתבות ב-AI, והוא לא זמין כרגע.", None),
    "#assignments-list": ("מטלות יופיעו כאן אחרי שהמרצה יפרסם אותן.", 'לחצו "מטלה חדשה" כדי לפרסם מטלה לסטודנטים.'),
    "#course-page .course-empty": ("דף הקורס יופיע כאן אחרי שהמרצה יפרסם אותו.", None),
    "#notification-items": ("הרצאות, סקרים ומטלות חדשות יופיעו כאן.", "שאלות, הגשות ובקשות הצטרפות חדשות יופיעו כאן."),
    "#student-not-submitted": ("עדיין לא הגשתם את המטלה. הציון יופיע כאן אחרי שהמרצה יאשר אותו.", None),
    "#lecturer-submissions-container .course-empty": (None, "הגשות יופיעו כאן אחרי שהסטודנטים יגישו את המטלה."),
    "#assignment-feedback-list": ("משוב AI יופיע כאן אחרי שהמרצה יאשר את הציון.", "משוב AI יופיע כאן אחרי שה-AI יבדוק הגשה."),
}


@pytest.mark.parametrize("student", [True, False], ids=["student", "lecturer"])
def test_empty_places_say_what_will_come(people, api, server, classroom, student):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page = people("student@example.com" if student else "lecturer@example.com", phone=student, hebrew=True)

    def reads(place, press=None, visible=True):
        text = EMPTY[place][0 if student else 1]
        if text is None:
            return
        if press:
            page.click(press)
        node = page.locator(place)
        expect(node).to_have_text(text, use_inner_text=visible)
        if visible:
            expect(node).to_be_visible()
        assert not re.search("[A-Za-z]", text.replace("AI", "")) and sideways(page) <= 0

    page.evaluate("id => openCourseView(id)", COURSE)
    reads("#course-page .course-empty", '#course-tabs [data-go="page"]')
    reads("#practice .course-empty", '#course-tabs [data-go="practice"]')
    reads("#assignments-list", '#course-tabs [data-go="work"]')
    open_lecture(page, classroom.id)
    reads("#ai-summary-text", "#tab-summary")
    reads("#session-polls-list", "#tab-polls")
    if not student:  # the buttons that the sentences name are on the page
        for button in ("#btn-create-poll", "#btn-create-assignment", "#summary-editor-box button[data-click^=save]"):
            name = page.locator(button).text_content().strip("＋ ")
            assert any(f'"{name}"' in (texts[1] or "") for texts in EMPTY.values()), name

    made = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2030-03-01"}).json()
    page.evaluate("id => openAssignmentView(id)", made["assignment_id"])
    reads("#student-not-submitted")
    reads("#lecturer-submissions-container .course-empty")
    reads("#assignment-feedback-list", visible=False)  # shown only where the AI is connected
    api(page, "DELETE", "/api/notifications")
    page.evaluate("loadNotifications()")
    reads("#notification-items", "#notification-button")


def test_practice_without_slides_says_when_it_opens(people, api):
    """With the AI connected, a student can ask for questions as soon as the course has something to read."""
    page = people("student@example.com", hebrew=True)
    page.route("**/practice", lambda route: route.fulfill(json={"questions": [], "sources": [], "stuck": [], "understood": [], "can_create": True}))
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click('#course-tabs [data-go="practice"]')
    expect(page.locator("#practice .course-empty")).to_have_text("אחרי שהמרצה יפרסם מצגת או מטלה, תוכלו ליצור כאן שאלות תרגול.")


def test_the_bell_says_how_many_are_unread(people, server):
    lecturer, student = people("lecturer@example.com"), people("student@example.com", hebrew=True)
    before = student.evaluate("notificationState.unread_total")
    assert lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Queues", "due_date": "2030-01-01T10:00Z", "description": "Write a queue"}).ok
    student.evaluate("loadNotifications()")
    student.wait_for_selector(f"#notification-button[aria-label='התראות: {before + 1} שלא נקראו']")
