"""Problems found in a full simulated semester: the desk of the lecturer, messages on a phone, and words that said too much."""
import re

import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways

LAPTOP = {"width": 1366, "height": 768}
PLACE = "node => { const {top, bottom} = node.getBoundingClientRect(); return [top, bottom, innerHeight]; }"


def check_in(api, lecturer, lecture, *students):
    code = api(lecturer, "GET", f"/api/sessions/{lecture}/qr")["qr_code"]
    for student in students:
        api(student, "POST", "/api/attendance/scan", {"session_id": lecture, "qr_code": code})


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_first_poll_stays_in_front_of_the_lecturer(api, classroom, hebrew):
    lecturer = classroom.lecturer
    for title in ("Loops", "Lists", "Trees"):
        api(lecturer, "POST", f"/api/courses/{COURSE}/parts", {"kind": "talk", "title": title, "minutes": 5, "session_id": classroom.id})
    lecturer.set_viewport_size(LAPTOP)
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
    open_lecture(lecturer, classroom.id)
    lecturer.click("#tab-polls")
    lecturer.click("#btn-create-poll")
    lecturer.fill("#poll-question", "Which one is faster?")
    for number, text in enumerate(("Stack", "Queue")):
        lecturer.locator(".poll-option-input").nth(number).fill(text)
    lecturer.click("#poll-compose-form button[type=submit]")
    card = lecturer.locator("#session-polls-list .poll-card")
    card.wait_for()
    lecturer.wait_for_timeout(1500)  # the boxes above it load again
    top, bottom, height = card.evaluate(PLACE)
    assert 60 < top and bottom <= height, (top, bottom)
    assert card.evaluate("node => node === document.activeElement")
    assert lecturer.evaluate("document.querySelector('.room-keys [data-key=attendance]')?.getAttribute('aria-current')") is None


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_attendance_after_class_says_what_was_measured(people, api, classroom, hebrew):
    lecturer = classroom.lecturer
    check_in(api, lecturer, classroom.id, *(people(f"student{n}@example.com") for n in ("", 2, 3)))
    lecturer.set_viewport_size(LAPTOP)
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
    open_lecture(lecturer, classroom.id)
    everybody = "מתוך 3 סטודנטים בקורס" if hebrew else "of 3 students in the course"
    lecturer.wait_for_function("text => document.querySelector('#checkin-share-text').textContent === text", arg=everybody)
    lecturer.evaluate("void endLecture()")
    lecturer.wait_for_selector("#summary-count-text:visible")
    lecturer.wait_for_timeout(800)
    line = lecturer.inner_text("#summary-count-text").split(" · ")
    assert line == (["הנוכחות נשמרה בלי ספירה", f"3 נכחו {everybody}"] if hebrew
                    else ["Attendance saved without a headcount", f"3 present {everybody}"])


def test_after_class_the_desk_opens_at_its_top(people, api, classroom):
    lecturer = classroom.lecturer
    check_in(api, lecturer, classroom.id, people("student@example.com"))
    lecturer.set_viewport_size(LAPTOP)
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("scrollTo({top: 500, behavior: 'instant'}) || scrollY > 200")
    lecturer.evaluate("void endLecture()")
    lecturer.wait_for_selector("#session-header:not(.live)")
    lecturer.wait_for_timeout(1000)
    assert lecturer.evaluate("[scrollY, document.activeElement.id]") == [0, "lecture-title"]


def test_present_is_said_only_when_the_check_ins_are_everybody(people, api, classroom):
    lecturer = classroom.lecturer
    check_in(api, lecturer, classroom.id, people("student@example.com"))
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/headcount", {"people": 1})
    open_lecture(lecturer, classroom.id)
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/approve", {"approve_mismatch": False})
    lecturer.wait_for_selector("#summary-count-text:has-text('1 present of 3 students in the course')")
    lecturer.evaluate("SC_I18N.toggle()")
    assert "אחד נכח מתוך 3 סטודנטים בקורס" in lecturer.inner_text("#summary-count-text")
    lecturer.evaluate("SC_I18N.toggle()")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student2@example.com", "kind": "late"})
    lecturer.wait_for_selector("#summary-count-text:has-text('1 checked in')")  # two are present now


def test_a_message_never_covers_the_vote(people, api, classroom):
    phone = people("student@example.com", phone=True, hebrew=True)
    phone.set_viewport_size({"width": 360, "height": 740})
    classroom.slides()
    open_lecture(phone, classroom.id)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Ready?", "options": ["Yes", "No"]})
    phone.wait_for_selector("#tab-polls")
    phone.evaluate("setSessionTab('forum'); scrollTo({top: 0, behavior: 'instant'})")
    phone.wait_for_selector("#vote-bar:not(.hidden)")
    phone.context.set_offline(True)
    phone.click(".ls-pulse")
    phone.wait_for_selector("#app-toast.show:has-text('אין חיבור')")
    phone.wait_for_timeout(400)  # it slides in
    toast, bar = (phone.locator(name).bounding_box() for name in ("#app-toast", "#vote-bar"))
    assert toast["y"] + toast["height"] <= bar["y"], (toast, bar)
    assert sideways(phone) == 0


def test_the_offline_message_leaves_when_the_connection_is_back(people, classroom):
    phone = people("student@example.com", phone=True, hebrew=True)
    classroom.slides()
    open_lecture(phone, classroom.id)
    phone.wait_for_selector(".ls-pulse")
    phone.wait_for_load_state("networkidle")  # an answer that is still on its way would take the message back
    phone.context.set_offline(True)
    phone.click(".ls-pulse")
    phone.wait_for_selector("#app-toast.show:has-text('אין חיבור')")
    # Only the connection comes back: nothing else is asked from the server that could take the message away.
    phone.evaluate("clearTimeout(toastTimer); window.api = () => new Promise(() => {}); null")
    phone.context.set_offline(False)
    phone.wait_for_selector("#live-connection:not(.lost)", state="attached")
    phone.wait_for_selector("#app-toast:not(.show)", state="attached", timeout=1000)


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_note_about_an_unreadable_file_stands_apart(people, api, server, hebrew):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people("student@example.com", phone=True, hebrew=hebrew)
    answer = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Exercise", "description": "Write a stack", "due_date": "2030-03-01",
        "file": {"name": "brief.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 broken"}})
    assert answer.ok, answer.text()
    for page in (lecturer, student):
        page.evaluate("id => openAssignmentView(id, 'Exercise')", answer.json()["assignment_id"])
        page.wait_for_selector("#assignment-reference-link:not(.hidden)")
        assert page.inner_text("#assignment-instructions") == "Write a stack"
    note = lecturer.inner_text("#assignment-file-note")
    assert note.startswith("מוצג רק לכם" if hebrew else "Visible only to you")
    assert not hebrew or not re.search("Visible|attached|Could not", note)
    assert not student.is_visible("#assignment-file-note") and student.text_content("#assignment-file-note") == ""


def test_the_delete_question_speaks_about_lectures(people):
    lecturer = people("lecturer@example.com")
    asked = []
    lecturer.on("dialog", lambda dialog: asked.append(dialog.message))
    lecturer.route("**/api/courses/*", lambda route: route.abort())  # nothing is deleted here
    for _ in range(2):
        lecturer.evaluate("deleteCourse({title: 'Trees', course_id: 'CRS-1'})")
        lecturer.evaluate("SC_I18N.toggle()")
    assert "its lectures, assignments" in asked[0] and "session" not in asked[0]
    assert "ההרצאות" in asked[1] and "delete" not in asked[1]


def test_a_question_without_an_answer_waits_on_the_course_page(people, api, classroom):
    student = people("student@example.com", phone=True, hebrew=True)
    posts = [api(student, "POST", f"/api/sessions/{classroom.id}/forum", {"message": text})["id"] for text in ("Why is it empty?", "And a queue?")]
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})

    def course_page():
        student.reload()
        student.wait_for_selector("#dashboard-section:not(.hidden), #course-view-section:not(.hidden), #session-view-section:not(.hidden)")
        student.evaluate("id => openCourseView(id)", COURSE)
        student.wait_for_selector("#course-next h2")
        if student.locator("[data-key=all]").count():
            student.click("[data-key=all]")
        return student.locator(".pl-waiting")
    row = course_page()
    assert row.count() == 1 and "2 מהשאלות שלכם עוד מחכות לתשובה" in row.inner_text()
    api(classroom.lecturer, "POST", f"/api/forum/{posts[1]}/replies", {"message": "The same"})
    row = course_page()
    assert "Why is it empty?" in row.inner_text() and "השאלה שלכם עוד מחכה לתשובה" in row.inner_text()
    assert sideways(student) == 0
    row.click()
    student.wait_for_function("document.activeElement.innerText.includes('Why is it empty?')")
    api(classroom.lecturer, "POST", f"/api/forum/{posts[0]}/replies", {"message": "Nobody pushed yet"})
    assert course_page().count() == 0
