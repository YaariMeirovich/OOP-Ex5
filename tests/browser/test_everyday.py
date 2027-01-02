"""What a lecturer and a student do most days: slides, votes, topics to practice again, and who submitted the homework."""
import io
import re
from pathlib import Path

import openpyxl
import pytest
from PIL import Image
from playwright.sync_api import expect

from .conftest import COURSE, agree, make_pdf, open_checkin, open_lecture, sideways

STUDENT = "student@example.com"


def picture():
    file = io.BytesIO()
    Image.new("RGB", (900, 600), "white").save(file, "PNG")
    return file.getvalue()


@pytest.fixture
def homework(people, server):
    """An assignment of the demo course, and the page of its lecturer."""
    lecturer = people("lecturer@example.com")
    answer = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Recursion exercise", "description": "Solve it on paper", "due_date": "2030-03-01"})
    assert answer.ok, answer.text()
    return lecturer, answer.json()["assignment_id"]


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_new_file_takes_the_place_of_the_slides(people, api, classroom, hebrew):
    classroom.slides(5)
    student = people(STUDENT, phone=True)
    lecturer = classroom.lecturer
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
    open_lecture(lecturer, classroom.id)
    open_lecture(student, classroom.id)
    before = student.wait_for_selector(".ls-board img").get_attribute("src")
    lecturer.set_input_files(".ls-replace input", files=[{"name": "new.pdf", "mimeType": "application/pdf", "buffer": make_pdf(2)}])
    question = agree(lecturer)
    assert ("להחליף את המצגת?" if hebrew else "Replace the slides?") in question
    assert not hebrew or not re.search("[a-z]{3}", question)
    student.wait_for_function("before => document.querySelector('.ls-board img').getAttribute('src') !== before", arg=before)
    expect(student.locator(".ls-position")).to_contain_text("2")  # the new file has two slides
    assert student.locator(".ls-replace").count() == 0
    student.wait_for_function("document.querySelector('.ls-board img').naturalWidth > 100")


def test_a_student_sees_the_slide_on_the_whole_screen(people, api, classroom):
    classroom.slides(3)
    student = people(STUDENT, phone=True)
    student.evaluate("() => { Element.prototype.requestFullscreen = () => Promise.reject(new Error('not on an iPhone')); }")
    open_lecture(student, classroom.id)
    student.click(".ls-full")
    box = student.locator(".ls-main").bounding_box()
    assert (box["x"], box["y"], box["width"], box["height"]) == (0, 0, 375, 780)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 2})  # the class goes on
    student.wait_for_function("SCLive.view().slide === 2")
    assert student.locator(".ls-main.is-full").count() == 1
    student.click(".ls-full")
    assert student.locator(".ls-main.is-full").count() == 0 and student.locator("body.slide-over").count() == 0


def test_a_student_sees_the_results_after_the_vote(people, api, classroom):
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Ready?", "options": ["Yes", "No"]})
    first, second = people(STUDENT, phone=True), people("student2@example.com", phone=True, hebrew=True)
    for page in (first, second):
        open_lecture(page, classroom.id)
        page.click("#tab-polls")
        page.wait_for_selector("#session-polls-list button.sc-poll-option")
    first.click("#session-polls-list button.sc-poll-option >> nth=0")
    expect(first.locator("#session-polls-list")).to_contain_text("100%")
    expect(second.locator("#session-polls-list")).to_contain_text("התוצאות יוצגו אחרי שתצביעו")
    assert "%" not in second.inner_text("#session-polls-list")
    second.click("#session-polls-list button.sc-poll-option >> nth=1")
    expect(second.locator("#session-polls-list")).to_contain_text("50%")
    expect(first.locator("#session-polls-list")).to_contain_text("50%")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_what_i_did_not_understand_waits_for_me_after_class(people, api, classroom, hebrew):
    classroom.slides(3)
    student = people(STUDENT, phone=True, hebrew=hebrew)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 2})
    open_lecture(student, classroom.id)
    student.wait_for_function("SCLive.view().slide === 2")
    student.click(".ls-pulse")
    student.fill(".ls-note input", "Why the top?")
    student.click(".ls-note button")
    student.wait_for_timeout(300)
    assert student.is_hidden("#my-marks")  # during class the slide itself is on the screen
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    student.wait_for_selector("#my-marks:not(.hidden)")
    text = student.inner_text("#my-marks")
    assert "Why the top?" in text and ("מה לא הבנתי" if hebrew else "What I did not understand") in text
    student.click("#my-marks .stuck-slide")
    student.wait_for_function("SCLive.view().slide === 2")
    student.evaluate("id => openCourseView(id)", COURSE)
    student.click("#course-tabs [data-go=practice]")
    topic = student.locator(".pr-stuck .topic")
    expect(topic).to_contain_text("Why the top?")
    # The student says that it is clear by now, and may take it back.
    topic.locator(".pr-clear").click()
    expect(student.locator(".pr-stuck h3")).to_have_text("✓ הבנתם את כל הנושאים שסימנתם" if hebrew else "✓ You understood every topic you marked")
    student.click(".topic-done summary")
    student.click(".topic-done .topic button:has-text('%s')" % ("עוד לא הבנתי" if hebrew else "Not clear yet"))
    expect(student.locator(".topic-list > .topic .pr-clear")).to_be_visible()
    assert sideways(student) <= 0
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    assert lecturer.is_hidden("#my-marks")


def test_a_closed_check_in_is_one_line(people, api, classroom):
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/qr-control", {"enabled": False})
    student = people(STUDENT, phone=True, hebrew=True)
    open_checkin(student, classroom.id)
    line = student.wait_for_selector("#student-attendance-closed:not(.hidden)")
    assert line.inner_text() == "הרישום נסגר. אם אתם בכיתה, פנו למרצה."
    assert student.is_hidden("#student-active-tools h2")
    assert student.locator("#student-active-tools").bounding_box()["height"] < 90


def test_the_home_page_lists_the_homework(people, homework):
    lecturer, _ = homework
    student = people(STUDENT, phone=True, hebrew=True)
    tile = student.locator("#home-work-list .course-assignment-tile", has_text="Recursion exercise")
    expect(tile).to_contain_text("1.3.2030")
    expect(tile).to_contain_text("לא הוגש")
    lecturer.evaluate("goHome()")
    expect(lecturer.locator("#home-work-list")).to_contain_text("Recursion exercise")
    expect(lecturer.locator("#home-work-list")).to_contain_text(re.compile(r"\d of \d submitted"))
    tile.click()
    student.wait_for_selector("#assignment-view-section:not(.hidden)")
    student.wait_for_selector("#student-not-submitted:not(.hidden)")  # it moves the button under it
    student.click("#open-submit-popup")
    student.set_input_files("#student-file-upload", files=[{"name": "page.png", "mimeType": "image/png", "buffer": picture()}])
    student.click("#submit-assignment-button")  # a photo of the notebook is an answer too
    student.wait_for_selector(".my-waiting")
    student.evaluate("goHome()")
    expect(tile).to_contain_text("מחכה לציון")


def test_a_screenshot_is_pasted_into_the_homework(people, homework):
    student = people(STUDENT)
    student.evaluate("id => openAssignmentView(id)", homework[1])
    student.wait_for_selector("#assignment-view-section:not(.hidden)")
    if student.is_hidden("#submit-assignment-overlay"):
        student.click("#open-submit-popup")
    student.evaluate("""() => {
      const data = new DataTransfer();
      data.items.add(new File([new Uint8Array(20)], 'image.png', {type: 'image/png'}));
      document.dispatchEvent(new ClipboardEvent('paste', {clipboardData: data, bubbles: true, cancelable: true}));
    }""")
    expect(student.locator("#pending-files-list")).to_contain_text("screenshot-1.png")


def test_only_the_lecturer_sees_who_did_not_submit(people, api, homework):
    lecturer, assignment = homework
    lecturer.evaluate("id => openAssignmentView(id)", assignment)
    lecturer.wait_for_selector("#assignment-progress:not(.hidden)")
    lecturer.click("#assignment-progress summary")
    expect(lecturer.locator(".hw-missing")).to_contain_text(STUDENT)
    with lecturer.expect_download() as download:
        lecturer.click("#assignment-progress button")
    sheet = openpyxl.load_workbook(io.BytesIO(Path(download.value.path()).read_bytes())).active
    assert any(STUDENT in str(cell) for row in sheet.values for cell in row)
    student = people(STUDENT)
    student.evaluate("id => openAssignmentView(id)", assignment)
    student.wait_for_selector("#assignment-view-section:not(.hidden)")
    assert student.is_hidden("#assignment-progress")
    api(student, "GET", f"/api/assignments/{assignment}/progress", status=403)
    api(student, "GET", f"/api/assignments/{assignment}/grades-report", status=403)


def test_an_email_that_was_not_added_is_shown_with_the_reason(people):
    lecturer = people("lecturer@example.com", hebrew=True)
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click("#course-tabs [data-go=students]")
    lecturer.click("#btn-add-student")
    lecturer.fill("#ask-lines", "new.person@example.com\nwrong-address\nlecturer2@example.com")
    lecturer.click("#ask-submit")
    error = lecturer.locator("#ask-error")
    expect(error).to_contain_text("wrong-address")
    text = error.inner_text()
    assert "זו לא כתובת מייל מלאה" in text and "זה חשבון של מרצה" in text and "נוסף" not in text
    assert "סטודנט אחד נוסף" in lecturer.inner_text("#ask-done")  # good news is not red
    assert lecturer.input_value("#ask-lines").split() == ["wrong-address", "lecturer2@example.com"]  # only what is left to fix


def test_back_to_an_assignment_that_was_deleted(people, server):
    page = people("lecturer@example.com", hebrew=True)
    number = page.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stacks", "due_date": "2030-01-01T10:00Z", "description": "Write a stack"}).json()["assignment_id"]
    page.evaluate("course => openCourseView(course, 'Course')", COURSE)
    page.evaluate("id => openAssignmentView(id, 'Stacks')", number)
    page.wait_for_selector("#assignment-instructions:has-text('Write a stack')")
    page.click("#assignment-lecturer-actions [data-click=deleteCurrentAssignment]")
    page.click("#sure-yes")
    page.wait_for_selector("#course-view-section:visible")
    page.go_back()
    page.wait_for_selector("#app-toast:has-text('המטלה')")
    page.wait_for_selector("#course-view-section:visible")
    assert page.is_hidden("#assignment-view-section")


def test_a_lecturer_without_courses_reads_hebrew(people, server):
    page = people("lecturer@example.com", hebrew=True)
    for course in page.request.get(f"{server.url}/api/courses").json():
        assert page.request.delete(f"{server.url}/api/courses/{course['course_id']}").ok
    page.reload()
    assert page.locator(".empty-state p").inner_text() == 'צרו את הראשון בכפתור "קורס חדש".'


def test_the_lecture_fits_a_very_narrow_phone(classroom):
    classroom.slides(3)
    page = classroom.lecturer
    page.set_viewport_size({"width": 320, "height": 640})
    open_lecture(page, classroom.id)
    page.wait_for_selector(".ls-replace")
    assert sideways(page) <= 0


def test_a_camera_closed_while_it_starts_is_turned_off(classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.evaluate("""() => {
        window.stopped = 0;
        const stream = {getTracks: () => [{stop() { window.stopped++; }}]};
        Object.defineProperty(navigator, 'mediaDevices', {value: {getUserMedia: () => new Promise(done => { window.allow = () => done(stream); })}});
        openClassCamera();
        closeClassCamera();
        window.allow();
    }""")
    page.wait_for_function("window.stopped === 1")
    assert page.is_hidden("#camera-overlay") and page.evaluate("classCameraStream") is None


def test_adding_a_late_student_can_be_tried_again(classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.click("#attendance-exceptions summary")
    form = page.locator("#attendance-exceptions .ax-add")
    form.locator("select").first.select_option(STUDENT)
    page.route("**/exceptions", lambda route: route.abort())
    form.locator("button").click()
    expect(page.locator("#app-toast")).to_be_visible()
    page.unroute("**/exceptions")
    expect(form.locator("button")).to_be_enabled()
    form.locator("select").first.select_option(STUDENT)
    form.locator("button").click()
    expect(page.locator("#attendance-exceptions .ax-list li")).to_have_count(1)


def test_a_double_press_in_attendance_is_sent_once(people, api, classroom):
    """The second request would get an error, such as "already approved", over a step that worked."""
    page, sent = classroom.lecturer, []
    api(page, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student2@example.com", "kind": "no_phone"})
    api(page, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student3@example.com", "kind": "no_phone"})
    open_lecture(page, classroom.id)
    page.click("#qr-toggle-button")
    page.fill("#manual-people-count", "1")
    page.on("request", lambda request: request.method in ("POST", "DELETE") and sent.append(request.url.split(f"/sessions/{classroom.id}")[-1]))
    page.locator(".headcount-form button").evaluate("button => { button.click(); button.click(); }")  # the page may still be scrolling to it
    page.get_by_text("✓ Headcount saved").wait_for()
    page.click("#attendance-exceptions summary")
    page.locator("#attendance-exceptions li", has_text="Student").first.get_by_role("button", name="Remove").evaluate("button => { button.click(); button.click(); }")
    page.get_by_text("✓ The numbers match").wait_for()
    page.dblclick("#attendance-crosscheck .success-btn")
    page.wait_for_selector("#attendance-crosscheck.approved", state="attached")
    assert [path.split("/")[1] for path in sent] == ["headcount", "exceptions", "approve"]
    assert "already" not in page.inner_text("body")


def test_words_written_while_a_question_is_sent_stay(people, classroom):
    student = people(STUDENT)
    open_checkin(student, classroom.id)
    student.evaluate("skipCheckin()")
    student.evaluate("setSessionTab('forum')")
    held = []
    student.route("**/forum", lambda route: held.append(route) if route.request.method == "POST" else route.continue_())
    student.fill("#session-forum-input", "What is a heap?")
    student.click(".forum-composer button[type=submit]")
    student.wait_for_function("document.querySelector('.forum-composer button[type=submit]').disabled")
    student.fill("#session-forum-input", "And what is a stack?")
    held[0].continue_()
    expect(student.locator(".forum-post")).to_have_count(1)
    assert student.input_value("#session-forum-input") == "And what is a stack?"


def test_a_reload_without_a_connection_comes_back_by_itself(people, classroom):
    student = people(STUDENT, hebrew=True)
    open_lecture(student, classroom.id)
    student.route("**/api/auth/me", lambda route: route.abort())
    student.reload()
    expect(student.locator("#login-msg")).to_have_text("אין חיבור ל-SmartClass. מנסים שוב…")
    student.unroute("**/api/auth/me")
    expect(student.locator("#session-view-section")).to_be_visible()
    assert not student.locator("#login-msg").text_content()


def test_the_submissions_stay_when_the_connection_drops_for_a_moment(homework, people, server):
    lecturer, number = homework
    student = people(STUDENT)
    assert student.request.post(f"{server.url}/api/assignments/{number}/submissions", multipart={
        "files": {"name": "work.py", "mimeType": "text/plain", "buffer": b"print(1)"}}).ok
    lecturer.evaluate("id => openAssignmentView(id, 'Recursion exercise')", number)
    lecturer.wait_for_selector(".student-submission-card")
    lecturer.route(f"**/api/assignments/{number}/**", lambda route: route.abort())
    lecturer.evaluate("Promise.all([loadAssignmentSubmissions(), loadAssignmentFeedbackForum()])")
    expect(lecturer.locator(".student-submission-card .grade-input")).to_be_visible()
    lecturer.unroute(f"**/api/assignments/{number}/**")
    lecturer.evaluate("loadAssignmentSubmissions()")
    expect(lecturer.locator(".student-submission-card")).to_have_count(1)


def test_a_recording_that_is_sent_while_the_lecturer_goes_home(classroom, api):
    page = classroom.lecturer
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    open_lecture(page, classroom.id)
    asked = []
    page.on("request", lambda request: asked.append(request.url) if "null" in request.url else None)
    page.route("**/summarize-video", lambda route: (page.evaluate("goHome()"), route.fulfill(json={"state": "running"})))
    page.evaluate("byId('summary-video-url').value = 'https://youtu.be/abc'; generateVideoSummary()")
    assert not asked and page.evaluate("byId('summarize-video-button').disabled") is False


def test_a_chosen_recording_belongs_to_one_lecture(classroom, api):
    page, video = classroom.lecturer, "#summary-video-file"
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    other = api(page, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    api(page, "POST", f"/api/sessions/{other}/close", {"approve_mismatch": True})
    open_lecture(page, classroom.id)
    page.set_input_files(video, {"name": "first.mp4", "mimeType": "video/mp4", "buffer": b"1"})
    page.evaluate("byId('summary-video-url').value = 'https://youtu.be/abc'")
    chosen = "[byId('summary-video-file').files.length, byId('summary-video-url').value, byId('video-drop-name').textContent]"
    open_lecture(page, classroom.id)
    assert page.evaluate(chosen) == [1, "https://youtu.be/abc", "first.mp4"]
    open_lecture(page, other)
    assert page.evaluate(chosen) == [0, "", "Choose a video file"]


def test_practice_opens_in_another_course_while_an_answer_is_checked(people, api, server):
    lecturer, student = people("lecturer@example.com"), people(STUDENT)
    other = api(lecturer, "POST", "/api/courses", {"title": "Second course"})["course_id"]
    api(lecturer, "POST", f"/api/courses/{other}/students", {"emails": [STUDENT]})
    question = {"id": 1, "kind": "text", "question": "What is a stack?", "options": None, "source": "Stacks", "session_id": None, "slide": None, "by_ai": False,
                "mine": False, "solution": None, "answer": None, "correct_option": None, "hints": []}
    rest = {"sources": [], "stuck": [], "understood": [], "can_create": True, "can_ask_ai": True}
    student.route("**/practice", lambda route: route.fulfill(json={**rest, "questions": [question] if COURSE in route.request.url else [{**question, "id": 2, "question": "What is a queue?"}]}))
    student.route("**/api/practice/1/answer", lambda route: None)  # the check takes long
    for course in (COURSE, other):
        student.evaluate("async course => { await openCourseView(course, 'Course', ''); showCourseTab('practice'); }", course)
        student.locator(".pr-answer textarea").fill("An answer")
        if course == COURSE:
            student.click(".pr-answer button[type=submit]")
        else:
            student.get_by_text("What is a queue?").wait_for()
            expect(student.locator(".pr-answer button[type=submit]")).to_be_enabled()


def test_code_in_a_question_keeps_its_steps_and_its_direction(people, api, classroom, server):
    """Code between Hebrew lines was read from the right and lost its steps."""
    student = people("student@example.com", hebrew=True, phone=True)
    python = "def push(self, item):\n    if item is None:  # ריק\n\n        raise ValueError('אין איבר')"
    api(student, "POST", f"/api/sessions/{classroom.id}/forum", {"message": f"למה זה נופל?\n{python}\npop אחרי push A. מה חוזר?"})
    post, = api(student, "GET", f"/api/sessions/{classroom.id}/forum")
    api(classroom.lecturer, "POST", f"/api/forum/{post['id']}/replies", {"message": "ככה:\n```java\nint x = 1;\n```"})
    open_lecture(student, classroom.id)
    student.click("#tab-forum")
    code = student.locator(".forum-post > p .said-code")
    code.wait_for()
    assert code.text_content() == python and code.evaluate("node => getComputedStyle(node).direction") == "ltr"
    assert [part.strip("\u200f") for part in student.locator(".forum-post > p .said-part").all_text_contents()] == ["למה זה נופל?", "pop אחרי push A. מה חוזר?"]
    assert student.locator(".forum-reply .said-code").text_content() == "int x = 1;"
    assert sideways(student) <= 0
    homework = classroom.lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stacks", "description": f"כתבו פונקציה כזאת:\n{python}\nבהצלחה", "due_date": "2030-01-01T21:59Z"}).json()
    student.evaluate("id => openAssignmentView(id, 'Stacks')", homework["assignment_id"])
    student.wait_for_selector("#assignment-instructions .said-code")
    assert student.text_content("#assignment-instructions .said-code") == python and sideways(student) <= 0
    # Words are not code: a list, one line with a call, and an English sentence that returns to something.
    plain = ["מה עושה pop()?", "1. first\n2. second", "I have two questions:\nreturn to slide 3 please", "x = 5"]
    assert student.evaluate("texts => texts.map(text => saidText('p', '', text).querySelectorAll('code').length)", plain) == [0, 0, 0, 0]


def test_notifications_are_read_on_a_page_zoomed_to_400_percent(people, api, classroom):
    """That is a window of 320 by 256. The heading used to stay over the whole list."""
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Which?", "options": ["A", "B"]})
    page = people("student@example.com", hebrew=True)
    page.set_viewport_size({"width": 320, "height": 256})
    page.click("#notification-button")
    last = page.locator("#notification-items .notice-entry").last
    last.scroll_into_view_if_needed()
    seen = last.evaluate("e => { const r = e.getBoundingClientRect(); return e.contains(document.elementFromPoint(r.left + r.width / 2, r.bottom - 12)); }")
    assert seen and sideways(page) == 0


def test_the_words_of_a_course_title_are_not_broken(people):
    """Two buttons beside the title left so little room that "Introduction" stood in two lines."""
    page = people("lecturer@example.com")
    for width in (1024, 1300, 375):
        page.set_viewport_size({"width": width, "height": 800})
        page.evaluate("id => openCourseView(id, 'Introduction to Computer Science')", COURSE)
        page.wait_for_function("() => document.querySelector('#current-course-title').textContent.includes('Introduction')")
        lines = page.evaluate("""() => {
            const text = document.querySelector('#current-course-title').firstChild, found = [];
            for (const word of text.data.matchAll(/\\S+/g)) {
                const range = document.createRange(); range.setStart(text, word.index); range.setEnd(text, word.index + word[0].length);
                found.push(new Set([...range.getClientRects()].map(r => Math.round(r.top))).size);
            }
            return found;
        }""")
        assert set(lines) == {1}, (width, lines)
        assert sideways(page) <= 0


def test_an_approved_lecture_does_not_ask_for_a_phone_link(classroom, api):
    """The server refuses it after the approval, and the page used to ask each time it was opened."""
    page, asked = classroom.lecturer, []
    page.on("request", lambda request: "/photo-link" in request.url and asked.append(request.url))
    open_lecture(page, classroom.id)
    page.wait_for_function("() => document.querySelector('#mobile-photo-link').href.includes('/mobile-photo')")
    assert len(asked) == 1
    api(page, "POST", f"/api/sessions/{classroom.id}/approve", {})
    page.reload()  # the page opens the same lecture again by itself
    page.wait_for_function("() => lastAttendanceState?.attendance_approved")
    page.wait_for_timeout(300)
    assert len(asked) == 1


def test_the_top_bar_stays_in_reach_while_a_lecture_scrolls_on_a_phone(people, classroom):
    """The name of the lecture used to slide over the bar and take the presses on its buttons."""
    classroom.slides()
    page = people("student@example.com", phone=True)
    open_lecture(page, classroom.id)
    page.wait_for_selector("#live-stage img")
    bar = """() => {
        const buttons = [...document.querySelectorAll('.topbar button')].filter(button => button.checkVisibility());
        return buttons.length > 2 && buttons.every(button => {
            const r = button.getBoundingClientRect(), top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            return button.contains(top);
        });
    }"""
    for place in (0, 20, 38, 60, 90):
        page.evaluate("place => window.scrollTo({top: place, behavior: 'instant'})", place)
        page.wait_for_function(bar)
