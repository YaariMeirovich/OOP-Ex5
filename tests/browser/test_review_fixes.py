"""Problems that simulated students, lecturers and a QA reviewer found by using the finished pages."""
from tests.browser.conftest import COURSE, open_lecture, sideways


def test_back_and_reload_stay_inside_the_app(people, classroom):
    phone = people("student@example.com", phone=True)
    phone.evaluate("id => openCourseView(id)", COURSE)
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    open_lecture(phone, classroom.id)
    steps = phone.evaluate("history.length")
    for _ in range(2):
        phone.reload()
        phone.wait_for_selector("#session-view-section:not(.hidden)")
    assert phone.evaluate("history.length") == steps  # a reload is not a new step
    phone.go_back()
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    phone.reload()
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    phone.go_back()
    phone.wait_for_selector("#dashboard-section:not(.hidden)")
    phone.go_forward()
    phone.wait_for_selector("#course-view-section:not(.hidden)")


def test_a_break_after_a_vote_reaches_the_projector(api, classroom):
    lecturer = classroom.lecturer
    classroom.slides()
    open_lecture(lecturer, classroom.id)
    with lecturer.context.expect_page() as popup:
        lecturer.click("#btn-project")
    projector = popup.value

    def part(**json):
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"minutes": 5, "session_id": classroom.id, "start": True, **json})
    part(kind="question", title="Which one?", options=["This", "That"])
    projector.wait_for_selector("#pj-stage[data-main=poll]")
    part(kind="break", title="Break")
    projector.wait_for_selector("#pj-stage[data-main=task]")
    projector.click("#pj-switch")
    projector.wait_for_selector("#pj-stage[data-main=slide]")
    projector.click("#pj-switch")
    projector.wait_for_selector("#pj-stage[data-main=task]")


def test_a_double_click_on_start_does_not_end_the_part(api, classroom):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": "Loops", "minutes": 5, "session_id": classroom.id})
    open_lecture(lecturer, classroom.id)
    lecturer.dblclick("[data-key=start]")
    lecturer.wait_for_selector("[data-key=end]")
    lecturer.wait_for_timeout(600)
    assert lecturer.locator("[data-key=end]").count() == 1
    assert lecturer.evaluate("document.activeElement !== document.body"), "the keyboard keeps its place"


def test_the_next_class_comes_back_after_a_half_written_answer(api, classroom):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/courses/{COURSE}/promises", {"text": "Send the proof"})
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click(".po-list .btn")
    lecturer.fill("#promise-answer", "Half an")
    open_lecture(lecturer, classroom.id)
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.wait_for_selector("#course-next [data-key=add-part]")


def test_a_long_course_name_fits_a_phone(people, api, classroom):
    api(classroom.lecturer, "PATCH", f"/api/courses/{COURSE}", {"title": "Introduction to the theory and practice of very long course names in higher education"})
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    phone.wait_for_timeout(400)
    assert sideways(phone) == 0


def test_back_closes_an_open_window_and_a_newer_page_wins(people, classroom):
    phone = people("student@example.com", phone=True)
    phone.evaluate("id => openCourseView(id)", COURSE)
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    phone.evaluate("promptEnrollCourse()")
    phone.go_back()
    phone.wait_for_selector("#join-course-overlay", state="hidden")
    assert phone.is_visible("#course-view-section")
    # A lecture that answers late does not replace the page that was opened after it.
    phone.route("**/status", lambda route: (phone.wait_for_timeout(700), route.continue_()))
    phone.evaluate("id => { openLecture(id); goHome(); }", classroom.id)
    phone.wait_for_timeout(1500)
    assert phone.is_visible("#dashboard-section") and not phone.is_visible("#session-view-section")


def test_a_reload_returns_to_the_slide_and_the_question(people, api, classroom):
    classroom.slides()
    phone = people("student@example.com", phone=True)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 4})
    question = api(phone, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Why is it empty?", "slide": 4})["id"]
    for number in range(8):
        api(phone, "POST", f"/api/sessions/{classroom.id}/forum", {"message": f"Another question {number}", "slide": 1})
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    open_lecture(phone, classroom.id)
    phone.evaluate("id => { setSessionTab('forum'); SCLive.show(4); showQuestion(id); }", question)
    for _ in range(2):
        phone.wait_for_function("SCLive.view().slide === 4 && document.activeElement.innerText.includes('Why is it empty?')")
        phone.wait_for_function("(({top, bottom}) => top >= 0 && bottom <= innerHeight)(document.activeElement.getBoundingClientRect())")
        phone.reload()
    phone.wait_for_selector("#tab-forum[aria-selected=true]")


def test_a_task_is_seen_and_said_correctly_further_down_the_page(people, api, classroom):
    lecturer, phone = classroom.lecturer, people("student@example.com", phone=True)
    classroom.slides()
    open_lecture(phone, classroom.id)
    phone.fill("#session-forum-input", "Is it on?")
    phone.click(".forum-composer button[type=submit]")
    phone.wait_for_selector("#session-forum-posts :text('Is it on?')")
    phone.wait_for_function("document.activeElement !== document.body")  # the keyboard keeps its place
    phone.wait_for_function("document.querySelector('#live-stage img')?.naturalHeight > 0")
    phone.wait_for_function("scrollTo({top: document.body.scrollHeight, behavior: 'instant'}) || scrollY > 500")
    open_lecture(lecturer, classroom.id)
    lecturer.click("[data-key=now]")  # with the mouse: the first letter already goes into the field
    lecturer.wait_for_function("document.activeElement.id === 'part-title'")
    lecturer.keyboard.type("Draw a queue")
    lecturer.fill("#part-minutes", "1")
    lecturer.click(".rn-form [type=submit]")
    phone.wait_for_selector("#task-bar:not(.hidden)")
    phone.wait_for_function("document.querySelector('#task-bar .rn-clock').textContent.startsWith('0:')")
    assert phone.inner_text("#class-run-said") == "A new task has started" and sideways(phone) == 0
    phone.click("#task-bar button")
    phone.wait_for_selector("#task-bar.hidden", state="attached")
    phone.wait_for_timeout(9000)
    phone.reload()
    phone.wait_for_function("document.querySelector('#class-run-said').textContent === 'Less than a minute left'")
    lecturer.click("[data-key=more]")
    phone.wait_for_function("document.querySelector('#class-run-said').textContent === 'More time was added'")


def test_a_vote_during_a_task_gives_the_projector_back(api, classroom):
    lecturer = classroom.lecturer
    classroom.slides()
    open_lecture(lecturer, classroom.id)
    with lecturer.context.expect_page() as popup:
        lecturer.click("#btn-project")
    projector = popup.value
    api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "task", "title": "Draw", "minutes": 5, "session_id": classroom.id, "start": True})
    projector.wait_for_selector("#pj-stage[data-main=task]")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Ready?", "options": ["Yes", "No"]})
    projector.wait_for_selector("#pj-stage[data-main=poll]")
    poll = api(lecturer, "GET", f"/api/sessions/{classroom.id}/polls")[0]["poll_id"]
    api(lecturer, "POST", f"/api/polls/{poll}/close")
    projector.wait_for_function("document.querySelector('#pj-switch').textContent === 'Show task'")
    projector.click("#pj-switch")
    projector.wait_for_selector("#pj-stage[data-main=task]")


def test_the_slide_comes_first_once_attendance_is_done_and_a_promise_waits_after_class(people, api, classroom):
    lecturer = classroom.lecturer
    classroom.slides()
    question = api(people("student@example.com"), "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Is there a proof?"})["id"]
    api(lecturer, "POST", f"/api/forum/{question}/promise", {"on": True})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/headcount", {"people": 0})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/approve", {"approve_mismatch": False})
    lecturer.set_viewport_size({"width": 1366, "height": 768})
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("document.querySelector('#live-stage').getBoundingClientRect().top < 520")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})
    lecturer.wait_for_selector("#lecture-plan [data-key=next-class]")
    assert "Is there a proof?" in lecturer.inner_text("#lecture-plan")
    lecturer.click("#lecture-plan [data-key=next-class]")
    lecturer.wait_for_selector("#course-next .po-list")
    assert lecturer.evaluate("document.querySelector('#course-next .po-owed').nextElementSibling.classList.contains('rn-plan')")


def test_the_keyboard_keeps_its_place_after_a_check_in(people, api, classroom):
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    phone.fill("#scan-qr-token", "00000000")
    phone.keyboard.press("Enter")
    phone.wait_for_function("document.querySelector('#checkin-result').contains(document.activeElement)")
    phone.reload()
    phone.wait_for_selector("#scan-qr-token:visible")
    phone.fill("#scan-qr-token", api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/qr")["qr_code"][3:])
    phone.keyboard.press("Enter")
    phone.wait_for_function("document.querySelector('#checkin-result').contains(document.activeElement)")
    phone.wait_for_selector("#student-attendance-closed:not(.hidden)")
    assert phone.evaluate("document.activeElement.id") == "student-attendance-closed"


def test_the_student_reads_the_attendance_once(people, api, classroom):
    phone, base = people("student@example.com", phone=True), f"/api/sessions/{classroom.id}"
    open_lecture(phone, classroom.id)
    phone.fill("#scan-qr-token", api(classroom.lecturer, "GET", f"{base}/qr")["qr_code"][3:])
    phone.keyboard.press("Enter")
    phone.wait_for_function("document.activeElement.id === 'student-attendance-closed'")
    api(classroom.lecturer, "POST", f"{base}/headcount", {"people": 1})
    api(classroom.lecturer, "POST", f"{base}/approve", {"approve_mismatch": False})
    phone.locator("#my-attendance").get_by_text("You are on the attendance list").wait_for()
    assert phone.is_hidden("#student-attendance-closed")
    assert phone.evaluate("document.activeElement.className") == "ax-receipt"  # the keyboard keeps its place


def test_the_attendance_card_never_takes_the_keyboard(people, api, classroom):
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_selector("#attendance-exceptions summary")
    lecturer.click("[data-key=now]")
    lecturer.wait_for_function("document.activeElement.id === 'part-title'")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student2@example.com", "kind": "no_phone"})
    lecturer.wait_for_selector("#attendance-exceptions .count-chip", state="attached")
    assert lecturer.evaluate("document.activeElement.id") == "part-title"


def test_a_course_is_renamed_in_place(people, classroom):
    """While the field is open, the old name and its button are not shown beside it."""
    page = classroom.lecturer
    page.evaluate("id => openCourseView(id)", COURSE)
    page.wait_for_selector("#course-view-section:not(.hidden)")
    page.click("#course-view-section .rename-btn")
    page.wait_for_selector("#course-view-section .title-row.editing input")
    assert not page.is_visible("#current-course-title") and not page.is_visible("#course-view-section .title-row > .rename-btn")
    page.fill("#course-view-section .title-row input", "Data structures")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('#current-course-title').textContent === 'Data structures'")
    assert page.is_visible("#current-course-title")


def test_an_ended_lecture_has_a_date_and_is_deleted_by_its_name(api, classroom):
    page = classroom.lecturer
    api(page, "PATCH", f"/api/sessions/{classroom.id}", {"title": "Sorting"})
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page.evaluate("SC_I18N.toggle()")
    page.evaluate("id => openCourseView(id)", COURSE)
    tile = page.locator(f"#past-sessions-list .lecture-row[data-session-id='{classroom.id}']")
    page.locator(".stat-strip button").first.click()  # Lectures
    tile.wait_for()
    assert str(page.evaluate("new Date().getFullYear()")) in tile.locator("small").first.inner_text()
    asked = []
    page.once("dialog", lambda dialog: (asked.append(dialog.message), dialog.accept()))
    tile.locator(".lecture-delete").click()
    tile.wait_for(state="detached")
    assert 'למחוק את ההרצאה "Sorting"?' in asked[0]


def test_code_inside_a_hebrew_sentence_keeps_its_brackets(people, api, classroom):
    """Without help, the brackets of "stack.pop()" at the end of a Hebrew line jump to its other side."""
    text = "מה מחזירה הפעולה stack.pop()"
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": text, "options": ["Top", "Bottom"]})
    phone = people("student@example.com", phone=True, hebrew=True)
    open_lecture(phone, classroom.id)
    heading = phone.wait_for_selector("#session-polls-list .poll-card > strong")
    word, bracket = heading.evaluate("""node => {
      const text = node.firstChild, at = text.data.indexOf('stack'), range = document.createRange();
      return [at, text.data.indexOf(')')].map(start => { range.setStart(text, start); range.setEnd(text, start + 1); return range.getBoundingClientRect().left; });
    }""")
    assert bracket > word
    assert api(phone, "GET", f"/api/sessions/{classroom.id}/polls")[0]["question"] == text  # only the page adds the marks


def test_a_student_is_removed_by_a_named_button(people, api, classroom):
    page = classroom.lecturer
    page.evaluate("id => openCourseView(id)", COURSE)
    page.locator(".stat-strip button").nth(2).click()  # Students
    page.wait_for_selector(".roster-row")
    names = page.locator(".roster-remove").evaluate_all("nodes => nodes.map(node => [node.innerText, node.getAttribute('aria-label')])")
    assert all(text == "Remove" for text, _ in names) and len({label for _, label in names}) == len(names) > 1
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator(".roster-remove").first.click()
    page.wait_for_function("count => document.querySelectorAll('.roster-row').length === count", arg=len(names) - 1)
