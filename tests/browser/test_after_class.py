"""Problems found in a full simulated semester: the desk of the lecturer, messages on a phone, and words that said too much."""
import re

import pytest

from tests.browser.conftest import COURSE, agree, open_lecture, sideways

LAPTOP = {"width": 1366, "height": 768}
PLACE = "node => { const {top, bottom} = node.getBoundingClientRect(); return [top, bottom, innerHeight]; }"


def check_in(api, lecturer, lecture, *students):
    code = api(lecturer, "GET", f"/api/sessions/{lecture}/qr")["qr_code"]
    for student in students:
        api(student, "POST", "/api/attendance/scan", {"session_id": lecture, "qr_code": code})


@pytest.mark.parametrize("hebrew", [False, True])
def test_the_first_poll_stays_in_front_of_the_lecturer(classroom, hebrew):
    lecturer = classroom.lecturer
    classroom.slides()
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
    agree(lecturer)
    lecturer.wait_for_selector("#session-header:not(.live)")
    lecturer.click("#tab-attendance")
    lecturer.wait_for_selector("#summary-count-text:visible")
    lecturer.wait_for_timeout(800)
    line = lecturer.inner_text("#summary-count-text").split(" · ")
    assert line == (["הנוכחות נשמרה בלי ספירה", f"3 נכחו {everybody}"] if hebrew
                    else ["Attendance saved without a headcount", f"3 present {everybody}"])


def test_every_tab_says_its_result_and_the_class_is_drawn(people, api, classroom):
    lecturer, student = classroom.lecturer, people("student@example.com")
    classroom.slides(4)
    check_in(api, lecturer, classroom.id, student, people("student2@example.com"))
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 2})
    api(student, "POST", f"/api/sessions/{classroom.id}/lost", {"lost": True, "slide": 2, "note": "Why?"})
    api(student, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Is it on the exam?"})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    lecturer.set_viewport_size(LAPTOP)
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_selector("#unclear-box .un-slide")
    seats = "all => all.map(seat => seat.className === 'on')"
    assert lecturer.eval_on_selector_all("#unclear-box .un-slide .seats i", seats) == [True, False]  # one of the two who came
    lecturer.wait_for_function("document.querySelector('.un-thumb img').naturalWidth > 0")
    figures = "() => Object.fromEntries([...document.querySelectorAll('.tab-figure')].map(node => [node.parentElement.dataset.tab, node.textContent]))"
    lecturer.wait_for_function(f"Object.keys(({figures})()).length === 5")
    assert lecturer.evaluate(figures) == {"unclear": "50%", "summary": "–", "forum": "1", "polls": "0", "attendance": "2"}
    lecturer.click("#tab-forum")
    assert "1 question is waiting" in lecturer.inner_text("#forum-line")
    lecturer.click("#tab-attendance")
    assert lecturer.eval_on_selector_all("#attendance-seats i", seats) == [True, True, False]  # of the three in the course
    # All the slides stand on the wall in the light look, and the hard one carries its number.
    strip = lecturer.locator(".strip-slide")
    assert strip.count() == 4 and lecturer.locator(".strip-hard").all_inner_texts() in (["50%"], [""])
    if strip.first.is_visible():
        strip.nth(2).click()
        lecturer.wait_for_function("SCLive.view().slide === 3")
        assert strip.nth(2).get_attribute("aria-current") == "true"
    assert sideways(lecturer) <= 0
    # The next lecture starts without any of it, and a student never has it.
    open_lecture(student, classroom.id)
    student.wait_for_selector("#tab-summary:visible")
    assert student.locator(".slide-strip").count() == 0 and student.locator(".tab-figure:visible").count() == 0


def test_after_class_the_desk_opens_at_its_top(people, api, classroom):
    lecturer = classroom.lecturer
    check_in(api, lecturer, classroom.id, people("student@example.com"))
    lecturer.set_viewport_size(LAPTOP)
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("scrollTo({top: 500, behavior: 'instant'}) || scrollY > 200")
    lecturer.evaluate("void endLecture()")
    agree(lecturer)
    lecturer.wait_for_selector("#session-header:not(.live)")
    lecturer.wait_for_timeout(1000)
    assert lecturer.evaluate("[scrollY, document.activeElement.id]") == [0, "lecture-title"]


def test_present_is_said_only_when_the_check_ins_are_everybody(people, api, classroom):
    lecturer = classroom.lecturer
    check_in(api, lecturer, classroom.id, people("student@example.com"))
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/headcount", {"people": 1})
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_selector("#lecturer-active-tools[data-stage=verify]")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/approve", {"approve_mismatch": False})
    lecturer.wait_for_selector("#summary-count-text:has-text('1 present of 3 students in the course')")
    lecturer.evaluate("SC_I18N.toggle()")
    assert "אחד נכח מתוך 3 סטודנטים בקורס" in lecturer.inner_text("#summary-count-text")
    lecturer.evaluate("SC_I18N.toggle()")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student2@example.com", "kind": "late"})
    lecturer.wait_for_selector("#summary-count-text:has-text('2 present of 3 students in the course · 1 checked in · 1 arrived late')")
    assert "2 נכחו מתוך 3 סטודנטים בקורס · אחד נרשם · אחד הגיע באיחור" in in_hebrew(lecturer, "#summary-count-text")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": False})
    lecturer.wait_for_selector("#tab-attendance .tab-figure:text-is('2')", state="attached")
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/exceptions", {"email": "student3@example.com", "kind": "no_phone"})
    lecturer.evaluate("loadLecturerLiveState()")
    lecturer.wait_for_selector("#tab-attendance .tab-figure:text-is('3')", state="attached")
    lecturer.click("#tab-attendance")
    assert lecturer.locator("#attendance-seats i.on").count() == 3


def test_the_names_after_class_wait_for_a_press(people, api, classroom):
    lecturer, student = classroom.lecturer, people("student@example.com")
    check_in(api, lecturer, classroom.id, student)
    number = api(lecturer, "GET", f"/api/sessions/{classroom.id}/live-state")["exceptions"]["call_number"]
    api(people("student2@example.com"), "POST", f"/api/sessions/{classroom.id}/from-home", {"number": number})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    asked = []
    lecturer.on("request", lambda request: asked.append(request.url) if "attendance-names" in request.url else None)
    lecturer.set_viewport_size({"width": 320, "height": 700})
    open_lecture(lecturer, classroom.id)
    lecturer.click("#tab-attendance")
    lecturer.wait_for_selector("#attendance-names-button:visible")
    assert not asked and lecturer.is_hidden("#attendance-names")  # the page may be on the screen of the class
    lecturer.click("#attendance-names-button")
    lecturer.wait_for_selector("#attendance-names .an-group")
    groups = """all => all.map(box => [box.querySelector('h4').textContent, ...[...box.querySelectorAll('small')].map(node => node.textContent)])"""
    assert lecturer.eval_on_selector_all(".an-group", groups) == [
        ["Were absent 1", "student3@example.com"], ["Waiting for your decision 1", "student2@example.com"], ["Were present 1", "student@example.com"]]
    # A decision on the same page moves the person, and the names stay open.
    lecturer.evaluate("document.querySelector('#attendance-exceptions details').open = true")
    lecturer.click("#attendance-exceptions button:text-is('Accept')")
    lecturer.wait_for_selector(".an-group:has-text('Were present 2')")
    assert lecturer.locator(".an-group").count() == 2
    lecturer.evaluate("document.querySelector('.an-group span[dir]').textContent = 'n'.repeat(90)")
    assert sideways(lecturer) <= 0
    lecturer.evaluate("SC_I18N.toggle()")
    assert lecturer.locator(".an h4").all_inner_texts() == ["נעדרו 1", "נכחו 2"]
    assert lecturer.inner_text("#attendance-names-button") == "הסתרת שמות"
    lecturer.click("#attendance-names-button")
    assert lecturer.is_hidden("#attendance-names") and lecturer.text_content("#attendance-names") == ""
    lecturer.click("#attendance-names-button")
    lecturer.wait_for_selector("#attendance-names .an-group")
    open_lecture(lecturer, classroom.id)  # opened again, the names are hidden again
    assert lecturer.is_hidden("#attendance-names")


def in_hebrew(page, selector):
    page.evaluate("SC_I18N.toggle()")
    text = page.inner_text(selector)
    page.evaluate("SC_I18N.toggle()")
    return text


def test_nobody_to_add_after_class_shows_no_empty_box(people, api, classroom):
    lecturer = classroom.lecturer
    check_in(api, lecturer, classroom.id, *(people(f"student{n}@example.com") for n in ("", 2, 3)))
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    open_lecture(lecturer, classroom.id)
    lecturer.click("#tab-attendance")
    lecturer.wait_for_selector("#summary-count-text:has-text('3 present')")
    assert lecturer.is_hidden("#attendance-exceptions")
    # Somebody joins the course later: there is a person to add again.
    api(lecturer, "POST", f"/api/courses/{COURSE}/students", {"emails": ["extra1@example.com"]})
    lecturer.evaluate("loadLecturerLiveState()")
    lecturer.click("#attendance-exceptions summary")
    lecturer.select_option("#attendance-exceptions select >> nth=0", "extra1@example.com")
    lecturer.click("#attendance-exceptions .ax-add button")
    lecturer.wait_for_selector("#summary-count-text:has-text('4 present · 3 checked in · 1 arrived late')")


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
    assert ("רק אתם רואים" if hebrew else "Visible only to you") in note
    assert not hebrew or not re.search("Visible|attached|Could not", note)
    assert not student.is_visible("#assignment-file-note") and student.text_content("#assignment-file-note") == ""


def test_the_delete_question_speaks_about_lectures(people):
    lecturer = people("lecturer@example.com")
    asked = []
    lecturer.route("**/api/courses/*", lambda route: route.abort())  # nothing is deleted here
    for _ in range(2):
        lecturer.evaluate("void deleteCourse({title: 'Trees', course_id: 'CRS-1'})")
        asked.append(agree(lecturer))
        lecturer.evaluate("SC_I18N.toggle()")
    assert "its lectures, assignments" in asked[0] and "session" not in asked[0]
    assert "ההרצאות" in asked[1] and "delete" not in asked[1]
