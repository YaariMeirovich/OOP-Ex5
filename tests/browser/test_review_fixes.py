"""Problems that simulated students, lecturers and a QA reviewer found by using the finished pages."""
from tests.browser.conftest import COURSE, agree, open_checkin, open_lecture, sideways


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


def test_the_slide_comes_first_once_attendance_is_done(api, classroom):
    lecturer = classroom.lecturer
    classroom.slides()
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/headcount", {"people": 0})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/approve", {"approve_mismatch": False})
    lecturer.set_viewport_size({"width": 1366, "height": 768})
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("document.querySelector('#live-stage').getBoundingClientRect().top < 520")


def test_the_keyboard_keeps_its_place_after_a_check_in(people, api, classroom):
    phone = people("student@example.com", phone=True)
    open_checkin(phone, classroom.id)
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
    open_checkin(phone, classroom.id)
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
    lecturer.click("#tab-polls")
    lecturer.click("#btn-create-poll")
    lecturer.fill("#poll-question", "Which")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student2@example.com", "kind": "no_phone"})
    lecturer.wait_for_selector("#attendance-exceptions .count-chip", state="attached")
    assert lecturer.evaluate("document.activeElement.id") == "poll-question"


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
    tile.wait_for()
    assert str(page.evaluate("new Date().getFullYear()")) in tile.locator("small").first.inner_text()
    open_lecture(page, classroom.id)
    page.click("#btn-delete-lecture")
    asked = agree(page)
    page.wait_for_selector("#course-view-section:not(.hidden)")
    tile.wait_for(state="detached")
    assert 'למחוק את ההרצאה "Sorting"?' in asked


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
    page.click("#course-tabs [data-go=students]")
    page.wait_for_selector(".roster-row")
    names = page.locator(".roster-remove").evaluate_all("nodes => nodes.map(node => [node.innerText, node.getAttribute('aria-label')])")
    assert all(text == "Remove" for text, _ in names) and len({label for _, label in names}) == len(names) > 1
    page.locator(".roster-remove").first.click()
    page.click("#sure-no")  # nobody is removed
    assert page.is_hidden("#sure-overlay") and page.locator(".roster-row").count() == len(names)
    page.locator(".roster-remove").first.click()
    agree(page)
    page.wait_for_function("count => document.querySelectorAll('.roster-row').length === count", arg=len(names) - 1)


def test_a_clicker_moves_the_slides_on_the_page_of_the_lecturer(people, classroom):
    lecturer, student = classroom.lecturer, people("student@example.com")
    classroom.slides(3)
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_selector(".ls-board img")
    lecturer.wait_for_function("SCLive.connected")  # before the first message there is no slide to move
    for key, slide in (("PageDown", 2), ("PageDown", 3), ("PageDown", 3), ("PageUp", 2)):
        lecturer.keyboard.press(key)
        lecturer.wait_for_function("slide => SCLive.view().slide === slide", arg=slide)
    lecturer.click("#tab-forum")
    if lecturer.is_visible("#session-forum-input"):
        lecturer.focus("#session-forum-input")
        lecturer.keyboard.press("PageDown")
        assert lecturer.evaluate("SCLive.view().slide") == 2  # somebody is writing
    # After class the keys scroll the page again.
    assert lecturer.request.post(lecturer.url.split("#")[0].rstrip("/") + f"/api/sessions/{classroom.id}/close", data={"approve_mismatch": True}).ok
    open_lecture(student, classroom.id)
    student.wait_for_selector(".ls-board img")
    before = student.evaluate("SCLive.view().slide")
    student.keyboard.press("PageDown")
    student.wait_for_timeout(300)
    assert student.evaluate("SCLive.view().slide") == before


def test_a_note_does_not_move_the_slide_buttons(people, api, classroom):
    lecturer, student = classroom.lecturer, people("student@example.com")
    lecturer.set_viewport_size({"width": 1366, "height": 768})
    classroom.slides(3)
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("document.querySelector('.ls-board img')?.naturalWidth > 0")
    lecturer.wait_for_timeout(600)
    before = lecturer.locator(".ls-nav").bounding_box()
    api(student, "POST", f"/api/sessions/{classroom.id}/lost", {"lost": True, "slide": 1, "note": "Why?"})
    lecturer.wait_for_selector(".ls-notes li")
    assert lecturer.locator(".ls-nav").bounding_box() == before


def test_hebrew_words_for_the_buttons_of_the_lecturer(people):
    page = people("lecturer@example.com", hebrew=True)
    said = page.evaluate("['Approve anyway', 'Approve Noa', 'Delete מחסנית', 'Delete Lecture #3', 'Delete lecture', 'Delete lecture #3?\\n\\nIts slides, attendance, questions, polls and summary will be removed. This cannot be undone.'].map(SC_I18N.t)")
    assert said[:5] == ["אישור בכל זאת", "אישור: Noa", "מחיקת מחסנית", "מחיקת הרצאה 3", "מחיקת הרצאה"] and said[5].startswith("למחוק את הרצאה 3?")


def test_a_notification_that_starts_in_english_reads_from_the_right(people, api, classroom):
    student = people("student@example.com")
    api(student, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "מה קורה אם עושים pop למחסנית ריקה?"})
    lecturer = classroom.lecturer
    lecturer.evaluate("SC_I18N.toggle()")
    lecturer.click("#notification-button")
    message = lecturer.locator(".notice-entry span", has_text="pop")
    message.wait_for()
    # The name stands first, at the right end of the line, and not at its left.
    left = """node => { const text = node.firstChild, at = i => { const r = document.createRange(); r.setStart(text, i); r.setEnd(text, i + 1); return r.getBoundingClientRect().left; };
        return [at(0), at(text.length - 1)]; }"""
    first, last = message.evaluate(left)
    assert first > last
