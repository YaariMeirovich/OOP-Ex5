"""Homework with a revision, and attendance from the count to the Excel file."""
import contextlib
import io
import sqlite3
from pathlib import Path

import openpyxl
import pytest

from .conftest import COURSE, open_checkin, open_lecture, sideways

FIRST = b"class Stack:\n    def push(self, x): ...\n"
SECOND = b"class Stack:\n    def push(self, x): ...\n    def pop(self): ...\n"


def upload(name, content):
    return [{"name": name, "mimeType": "text/x-python", "buffer": content}]


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_homework_revision(people, api, server, hebrew):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people("student@example.com", phone=True, hebrew=hebrew)
    made = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2026-12-01"})  # it passed, so an approved grade is published at once
    assignment = made.json()["assignment_id"]

    def open_homework(page):
        page.evaluate("id => openAssignmentView(id)", assignment)
        page.wait_for_selector("#assignment-view-section:not(.hidden)")

    open_homework(student)
    if student.is_hidden("#submit-assignment-overlay"):
        student.click("#open-submit-popup")
    student.click("#submit-assignment-button")
    student.wait_for_selector("#submit-progress .failed")  # no file yet
    student.set_input_files("#student-file-upload", upload("stack.py", FIRST))
    assert student.is_hidden("#submit-progress")  # that message is not true any more
    student.click("#submit-assignment-button")
    student.wait_for_selector(".my-waiting")
    # The lecturer approves the grade and asks for two changes.
    open_homework(lecturer)
    card = lecturer.locator(".student-submission-card")
    card.locator(".grade-input").fill("70")
    card.locator("[id^=feedback-]").fill("Good start.\nLook at pop again.")
    card.locator(".revision-toggle input").check()
    card.locator("input[type=date]").fill("2030-04-09")
    card.locator(".revision-fields textarea").fill("Add a pop method\nAdd tests")
    card.locator("button", has_text="אישור ציון" if hebrew else "Approve grade").click()
    lecturer.wait_for_selector(".student-submission-card.approved")
    # The student sees the list, ticks what is done and sends a new version. The old grade stays.
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #assignment-view-section:not(.hidden)")
    open_homework(student)
    student.wait_for_selector(".revision-card:has-text('Add a pop method')")
    assert student.inner_text(".lecturer-words") == "Good start.\nLook at pop again."
    student.wait_for_selector("#assignment-due:has-text('2030')")  # the details arrive after the feedback on a slow computer
    assert ("9.4.2030" if hebrew else "2030-04-09") in student.inner_text("#assignment-due")
    assert ("1.12.2026" if hebrew else "2026-12-01") in student.inner_text("#assignment-original-due")
    student.click("#open-submit-popup")
    assert ("9.4.2030" if hebrew else "2030-04-09") in student.inner_text("#submit-popup-meta")
    student.locator("#submit-revision-items input").first.check()
    student.fill("#submit-revision-note", "Added pop")
    student.set_input_files("#student-file-upload", upload("a_very_long_name_" * 9 + ".py", SECOND))
    remove, dialog = (student.locator(s).bounding_box() for s in ("#pending-files-list button", ".submit-dialog"))
    assert dialog["x"] <= remove["x"] and remove["x"] + remove["width"] <= dialog["x"] + dialog["width"]
    assert sideways(student) <= 0
    student.click("#submit-assignment-button")
    student.wait_for_selector(".my-waiting")
    student.wait_for_selector(".my-grade:has-text('70')")
    # Old and new side by side, then the final grade.
    lecturer.wait_for_selector(".versions")
    lecturer.click(".versions summary")
    lecturer.wait_for_selector(".versions-diff:has-text('def pop')")
    card.locator(".grade-input").fill("90")
    card.locator("button", has_text="אישור ציון" if hebrew else "Approve grade").click()
    lecturer.wait_for_selector(".student-submission-card.approved")
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #assignment-view-section:not(.hidden)")
    open_homework(student)
    student.wait_for_selector(".my-grade:has-text('90')")


def test_homework_opens_at_its_top(people, server):
    lecturer, student = people("lecturer@example.com", phone=True), people("student@example.com", phone=True)
    for number in range(12):
        lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
            "title": f"Exercise {number}", "description": "Write a stack\n" * 40, "due_date": "2030-03-01"})
    for page in (lecturer, student):
        page.evaluate("id => openCourseView(id)", COURSE)
        page.click("#course-tabs [data-go=work]")
        page.click(".course-assignment-tile >> nth=11")  # far down the page
        page.wait_for_selector("#assignment-instructions:has-text('Write a stack')")
        assert page.evaluate("scrollY") == 0


def test_count_approve_and_download(people, api, classroom):
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    board.wait_for_selector("#live-qr-img[src^=data]")
    code = board.inner_text("#live-qr-text").strip()
    student = people("student@example.com", phone=True)
    open_checkin(student, classroom.id)
    student.fill("#scan-qr-token", code)
    student.click("#checkin-submit")
    student.wait_for_selector(".checkin-card-msg.ok")
    board.click("#qr-toggle-button")
    board.wait_for_selector("#lecturer-active-tools[data-stage=verify]")
    board.fill("#manual-people-count", "2")  # two people in the room, one check-in
    board.press("#manual-people-count", "Enter")
    board.wait_for_function("/2/.test(document.querySelector('#live-headcount').textContent)")
    state = api(board, "GET", f"/api/sessions/{classroom.id}/live-state")
    assert state["crosscheck"]["status"] != "match", state["crosscheck"]
    board.locator("#attendance-crosscheck button", has_text="pprove").click()
    board.wait_for_selector("#session-attendance-summary:not(.hidden)")
    with board.expect_download() as download:
        board.click("#attendance-report-link")
    rows = list(openpyxl.load_workbook(io.BytesIO(open(download.value.path(), "rb").read())).active.values)
    text = str(rows)
    assert "student@example.com" in text and "Noa Student" in text
    # The course page has one file for all lectures.
    api(board, "POST", f"/api/sessions/{classroom.id}/close", {})
    board.evaluate("id => openCourseView(id)", COURSE)
    with board.expect_download() as download:
        board.click("#btn-course-attendance")
    header, *rows = openpyxl.load_workbook(io.BytesIO(open(download.value.path(), "rb").read()))["Course attendance"].values
    assert {row[1]: row[5] for row in rows}["student@example.com"] == "Present" and len(header) == 6


def test_more_check_ins_than_people_suggests_another_count(people, api, classroom):
    board = classroom.lecturer
    student = people("student@example.com")
    api(student, "POST", "/api/attendance/scan", {
        "session_id": classroom.id, "qr_code": api(board, "GET", f"/api/sessions/{classroom.id}/qr")["qr_code"]})
    open_lecture(board, classroom.id)
    board.wait_for_function("document.querySelector('#live-checkin-count').textContent === '1'")
    board.click("#qr-toggle-button")
    board.wait_for_selector("#app-toast.show")
    board.fill("#manual-people-count", "0")
    board.press("#manual-people-count", "Enter")
    board.wait_for_selector("#attendance-crosscheck.more_checkins")
    assert not board.locator("#app-toast.show", has_text="Now count").count()  # that is done
    names = board.locator("#attendance-crosscheck button")
    assert [text[:5] for text in names.all_inner_texts()] == ["Start", "Count", "Appro"]
    assert board.locator("#attendance-crosscheck .btn-marker").inner_text() == "Count the room again"
    assert board.locator("#attendance-crosscheck .btn-quiet").count() == 2


@pytest.mark.parametrize("phone, hebrew", [(True, False), (True, True), (False, True)], ids=["phone-en", "phone-he", "desktop-he"])
def test_changed_or_withdrawn_request_keeps_what_the_student_prepared(people, api, server, phone, hebrew):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people("student@example.com", phone=phone, hebrew=hebrew)
    assignment = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2026-12-01"}).json()["assignment_id"]
    path = f"/api/assignments/{assignment}/submissions"
    student.request.post(server.url + path, multipart={"files": {"name": "a.py", "mimeType": "text/x-python", "buffer": FIRST}})

    def ask(*items):
        sub = api(lecturer, "GET", path)[0]
        api(lecturer, "POST", f"/api/submissions/{sub['id']}/grade", {
            "grade": 70, "approved": True, "version": sub["version"], "revision": {"items": items} if items else None})

    def ticks():
        return student.evaluate("""[...document.querySelectorAll('#submit-revision-items label')]
            .map(row => [row.textContent, row.querySelector('input').checked])""")

    def prepared():
        return (student.locator("#pending-files-list li").count(), student.input_value("#submit-revision-note"))
    ask("Add tests", "Fix title")
    student.evaluate("id => openAssignmentView(id)", assignment)
    student.wait_for_selector(".revision-card")
    label = student.inner_text("#open-submit-popup")
    assert label == ("הגישו גרסה מתוקנת" if hebrew else "Submit a revised version")
    student.evaluate("loadMyAssignmentSubmission()")  # the regular refresh, without any change
    student.wait_for_load_state("networkidle")
    assert student.inner_text("#open-submit-popup") == label
    student.click("#open-submit-popup")
    student.locator("#submit-revision-items input").first.check()
    student.fill("#submit-revision-note", "Three new tests")
    student.set_input_files("#student-file-upload", upload("stack2.py", SECOND))
    # The list changes while the dialog is open.
    ask("Rewrite proof", "Add tests", "Fix title")
    student.click("#submit-assignment-button")
    student.wait_for_selector("#submit-revision-items label:has-text('Rewrite proof')")
    assert ticks() == [["Rewrite proof", False], ["Add tests", True], ["Fix title", False]]
    assert prepared() == (1, "Three new tests") and sideways(student) <= 0
    # Then it is withdrawn: the note is still in sight, and the page says it will not be sent.
    ask()
    student.click("#submit-assignment-button")
    student.wait_for_selector("#submit-revision-items", state="hidden")
    assert prepared() == (1, "Three new tests") and student.is_visible("#submit-revision-note")
    assert ("בלי ההערה" if hebrew else "will not be sent") in student.inner_text("#submit-revision-title")
    # And asked again: the note is sent with the right item.
    ask("Fix title", "Add tests")
    student.click("#submit-assignment-button")
    student.wait_for_selector("#submit-revision-items label:has-text('Add tests')")
    student.locator("#submit-revision-items label", has_text="Add tests").locator("input").check()
    # Another upload of the same student is still running: a quiet message, nothing is lost.
    student.route("**" + path, lambda route: route.fulfill(status=409, json={"detail": "Already in progress"}), times=1)
    student.click("#submit-assignment-button")
    student.wait_for_selector(".submit-wait")
    assert student.locator("#submit-progress .failed").count() == 0 and prepared()[0] == 1
    student.click("#submit-assignment-button")
    student.wait_for_selector(".my-waiting")
    answer = api(lecturer, "GET", path)[0]["previous"]["revision"]
    assert answer["note"] == "Three new tests"
    assert [item["text"] for item in answer["items"] if item["done"]] == ["Add tests"]


def test_number_that_differs_from_the_photo_asks_first(people, api, server, classroom):
    """The estimate is written into the database: no photo is sent anywhere."""
    with contextlib.closing(sqlite3.connect(Path(server.data, "demo", "smartclass.db"))) as db, db:
        db.execute("UPDATE sessions SET photo_counts = '[31]', photo_counted_at = '2030-01-01 10:00:00' WHERE id = ?",
                   (classroom.id,))
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    board.click("#qr-toggle-button")
    board.wait_for_selector("#lecturer-active-tools[data-stage=verify]")

    def type_count(number, answer):
        board.fill("#manual-people-count", number)
        board.press("#manual-people-count", "Enter")
        board.wait_for_selector("#sure-overlay:not(.hidden)")
        assert "The estimate is 31" in board.inner_text("#sure-title") + board.inner_text("#sure-text")
        board.click(answer)
        board.wait_for_timeout(500)
        return api(board, "GET", f"/api/sessions/{classroom.id}/live-state")["crosscheck"]["people"]
    assert type_count("12", "#sure-no") is None
    assert type_count("12", "#sure-yes") == 12


def test_late_work_and_changed_homework_are_shown(people, api, server):
    lecturer, student = people("lecturer@example.com"), people("student@example.com", phone=True)
    made = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2020-03-01"})
    assignment = made.json()["assignment_id"]
    student.evaluate("id => openAssignmentView(id, 'Stack')", assignment)
    student.wait_for_selector("#assignment-instructions:has-text('Write a stack')")
    if student.is_hidden("#submit-assignment-overlay"):
        student.click("#open-submit-popup")
    student.set_input_files("#student-file-upload", upload("stack.py", FIRST))
    student.click("#submit-assignment-button")
    student.wait_for_selector(".late-note:has-text('Submitted after the due date')")
    lecturer.evaluate("id => openAssignmentView(id, 'Stack')", assignment)
    lecturer.wait_for_selector(".sub-late:has-text('Submitted late')")
    # The student's open page follows a change of the homework.
    assert lecturer.request.patch(f"{server.url}/api/assignments/{assignment}", multipart={
        "title": "Queue", "description": "Write a queue", "rubric": "", "due_date": "2031-05-02", "remove_file": "false"}).ok
    student.evaluate("refreshCurrentView(true)")
    student.wait_for_selector("#assignment-instructions:has-text('Write a queue')")
    assert student.inner_text("#assignment-view-title") == "Queue"
    assert student.text_content("#nav-assignment-title") == "Queue" and student.title().startswith("Queue")
    student.wait_for_selector(".late-note", state="detached")


def test_words_of_the_lecturer_that_were_not_sent_survive_a_reload(people, api, server):
    lecturer, student = people("lecturer@example.com"), people("student@example.com")
    other = api(lecturer, "POST", "/api/courses", {"title": "Another course"})["course_id"]

    def open_course(course):
        lecturer.evaluate("id => openCourseView(id)", course)
        lecturer.click("#course-tabs [data-go=work]")
    open_course(COURSE)
    lecturer.click("#btn-create-assignment")
    lecturer.fill("#new-assignment-title", "Half a title")
    lecturer.fill("#new-assignment-description", "Half of the instructions")
    lecturer.fill("#new-assignment-date", "2030-01-03")
    lecturer.reload()
    lecturer.wait_for_selector("#course-view-section:not(.hidden)")
    lecturer.click("#course-tabs [data-go=work]")
    assert lecturer.is_visible("#assignment-studio") and lecturer.input_value("#new-assignment-title") == "Half a title"
    assert lecturer.input_value("#new-assignment-description") == "Half of the instructions"
    assert lecturer.input_value("#new-assignment-date") == "2030-01-03"
    # The words belong to one course, and a form that was closed stays closed.
    open_course(other)
    assert lecturer.is_hidden("#assignment-studio")
    lecturer.click("#btn-create-assignment")
    assert lecturer.input_value("#new-assignment-title") == ""
    open_course(COURSE)
    lecturer.click("#assignment-studio .assignment-close")
    lecturer.reload()
    lecturer.wait_for_selector("#course-view-section:not(.hidden)")
    lecturer.click("#course-tabs [data-go=work]")
    assert lecturer.is_hidden("#assignment-studio")
    lecturer.click("#btn-create-assignment")
    assert lecturer.input_value("#new-assignment-title") == "Half a title"
    lecturer.click("#assignment-publish-button")
    lecturer.wait_for_selector("#assignments-list .course-assignment-tile:has-text('Half a title')")
    assert "Half" not in lecturer.evaluate("JSON.stringify(sessionStorage)")
    # The same for a grade and the words beside it, until they are sent.
    homework = next(row["id"] for row in api(lecturer, "GET", "/api/assignments") if row["title"] == "Half a title")
    sent = student.request.post(f"{server.url}/api/assignments/{homework}/submissions", multipart={
        "files": {"name": "stack.py", "mimeType": "text/x-python", "buffer": FIRST}})
    assert sent.ok, sent.text()
    lecturer.evaluate("id => openAssignmentView(id)", homework)
    lecturer.fill(".grade-input", "64")
    lecturer.fill("[id^=feedback-]", "Half a sentence")
    lecturer.reload()
    lecturer.wait_for_selector(".student-submission-card")
    assert lecturer.input_value(".grade-input") == "64" and lecturer.input_value("[id^=feedback-]") == "Half a sentence"
    lecturer.click(".student-submission-card button:has-text('Approve grade')")
    lecturer.wait_for_selector("#app-toast:has-text('Saved')")
    assert "Half" not in lecturer.evaluate("JSON.stringify(sessionStorage)")
    lecturer.fill("[id^=feedback-]", "Half a second one")
    lecturer.evaluate("logout()")  # in one of the looks the button is inside a menu
    lecturer.wait_for_selector("#login-section:not(.hidden)")
    assert "Half" not in lecturer.evaluate("JSON.stringify(sessionStorage)")


def test_the_due_hour_is_the_same_moment_in_every_time_zone(people, api, server):
    lecturer = people("lecturer@example.com", zone="Asia/Jerusalem")
    here, abroad = (people(email, phone=True, hebrew=True, zone=zone) for email, zone in (
        ("student@example.com", "Asia/Jerusalem"), ("student2@example.com", "America/New_York")))
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click("#course-tabs [data-go=work]")
    lecturer.click("#btn-create-assignment")
    assert lecturer.input_value("#new-assignment-hour") == "23:59"
    lecturer.fill("#new-assignment-title", "Stack")
    lecturer.fill("#new-assignment-description", "Write a stack")
    lecturer.fill("#new-assignment-date", "2030-01-03")
    lecturer.click("#assignment-publish-button")
    lecturer.wait_for_selector(".course-assignment-due:has-text('Due: 2030-01-03 at 23:59')")
    row = api(lecturer, "GET", "/api/assignments")[0]
    assert row["due_date"] == "2030-01-03T21:59Z"
    for page, text in ((here, "3.1.2030 בשעה 23:59"), (abroad, "3.1.2030 בשעה 16:59")):
        page.evaluate("refreshCurrentView(true)")
        page.wait_for_selector(f"#home-work-list .course-assignment-due:text-is('להגשה עד: {text}')")
        page.evaluate("id => openAssignmentView(id, 'Stack')", row["id"])
        page.wait_for_selector(f"#assignment-due:text-is('להגשה עד: {text}')")
        page.click("#open-submit-popup")
        page.wait_for_selector(f"#submit-popup-meta:has-text('להגשה עד {text}.')")
        assert sideways(page) <= 0
    # The edit form shows the same hour. A minute that has just passed is late at once, although the day is not over.
    lecturer.evaluate("id => openAssignmentView(id, 'Stack')", row["id"])
    lecturer.wait_for_selector("#assignment-due:has-text('23:59')")
    lecturer.evaluate("openEditAssignment()")
    assert (lecturer.input_value("#edit-assignment-date"), lecturer.input_value("#edit-assignment-hour")) == ("2030-01-03", "23:59")
    date, hour = lecturer.evaluate("(d => [localDate(d), localHour(d)])(new Date(Date.now() - 60000))")
    lecturer.fill("#edit-assignment-date", date)
    lecturer.fill("#edit-assignment-hour", hour)
    lecturer.click("#edit-assignment-save")
    lecturer.wait_for_selector(f"#assignment-due:has-text('Due: {date} at {hour}')")
    here.reload()
    here.wait_for_selector("#dashboard-section:not(.hidden), #assignment-view-section:not(.hidden)")
    here.evaluate("loadNotifications()")
    here.wait_for_function("hour => document.querySelector('#notification-items').textContent.includes(`בשעה ${hour}`)", arg=hour)
    here.evaluate("id => openAssignmentView(id, 'Stack')", row["id"])
    here.wait_for_selector(f"#assignment-due:has-text('{hour}')")
    here.click("#open-submit-popup")
    here.wait_for_selector("#submit-popup-meta:has-text('ההגשה תסומן כמאוחרת')")
    here.set_input_files("#student-file-upload", upload("stack.py", FIRST))
    here.click("#submit-assignment-button")
    here.wait_for_selector(".late-note")
    lecturer.wait_for_selector(".sub-late")


def test_typed_text_waits_for_its_owner_only(people, api, classroom):
    lecturer = classroom.lecturer
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})  # the summary is written after class
    open_lecture(lecturer, classroom.id)
    lecturer.evaluate("setSessionTab('summary')")
    lecturer.fill("#summary-editor", "Half a summary")
    lecturer.evaluate("goHome()")
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("byId('summary-editor').value === 'Half a summary'")
    lecturer.reload()
    lecturer.wait_for_function("byId('summary-editor').value === 'Half a summary'")
    # The session ends, and another lecturer signs in on the same page.
    lecturer.evaluate("byId('new-assignment-title').value = 'My draft'; sessionExpired()")
    lecturer.fill("#email-input", "lecturer2@example.com")
    lecturer.click("#otp-request")
    code = lecturer.wait_for_selector("#demo-code:not(.hidden)").inner_text()[-8:]
    lecturer.fill("#otp-input", code)
    lecturer.click("#otp-signin")
    lecturer.wait_for_selector("#dashboard-section:not(.hidden)")
    assert lecturer.input_value("#new-assignment-title") == "" and lecturer.input_value("#summary-editor") == ""


def test_summary_is_saved_without_losing_words(people, api, classroom):
    lecturer, url = classroom.lecturer, f"/api/sessions/{classroom.id}/summary"
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {})  # the summary is written after class
    open_lecture(lecturer, classroom.id)
    lecturer.evaluate("setSessionTab('summary')")
    lecturer.fill("#summary-editor", "First")
    # More is typed while the first text is on its way.
    lecturer.evaluate("""() => { const saving = saveSessionSummary(), editor = byId('summary-editor');
        editor.value = 'First and more'; editor.dispatchEvent(new Event('input')); return saving; }""")
    assert api(lecturer, "GET", url)["summary"] == "First" and lecturer.input_value("#summary-editor") == "First and more"
    # Another tab saves meanwhile: nothing is replaced until this lecturer has seen it.
    api(lecturer, "POST", url, {"text": "From another tab"})
    lecturer.evaluate("saveSessionSummary()")
    lecturer.wait_for_selector("#ai-summary-text:has-text('From another tab')")
    assert lecturer.input_value("#summary-editor") == "First and more"
    lecturer.evaluate("saveSessionSummary()")
    lecturer.wait_for_selector("#ai-summary-text:has-text('First and more')")
