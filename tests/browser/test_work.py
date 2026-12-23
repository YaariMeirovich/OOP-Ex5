"""Homework with a revision, and attendance from the count to the Excel file."""
import io

import openpyxl
import pytest

from .conftest import COURSE, open_lecture, sideways

FIRST = b"class Stack:\n    def push(self, x): ...\n"
SECOND = b"class Stack:\n    def push(self, x): ...\n    def pop(self): ...\n"


def upload(name, content):
    return [{"name": name, "mimeType": "text/x-python", "buffer": content}]


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_homework_revision(people, api, server, hebrew):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people("student@example.com", phone=True, hebrew=hebrew)
    made = lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2030-03-01"})
    assignment = made.json()["assignment_id"]

    def open_homework(page):
        page.evaluate("id => openAssignmentView(id)", assignment)
        page.wait_for_selector("#assignment-view-section:not(.hidden)")

    open_homework(student)
    if student.is_hidden("#submit-assignment-overlay"):
        student.click("#open-submit-popup")
    student.set_input_files("#student-file-upload", upload("stack.py", FIRST))
    student.click("#submit-assignment-button")
    student.wait_for_selector(".my-waiting")
    # The lecturer approves the grade and asks for two changes.
    open_homework(lecturer)
    card = lecturer.locator(".student-submission-card")
    card.locator(".grade-input").fill("70")
    card.locator(".revision-toggle input").check()
    card.locator(".revision-fields textarea").fill("Add a pop method\nAdd tests")
    card.locator("button", has_text="עדכון" if hebrew else "Update grade").click()
    lecturer.wait_for_selector(".student-submission-card.approved")
    # The student sees the list, ticks what is done and sends a new version. The old grade stays.
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #assignment-view-section:not(.hidden)")
    open_homework(student)
    student.wait_for_selector(".revision-card:has-text('Add a pop method')")
    student.click("#open-submit-popup")
    student.locator("#submit-revision-items input").first.check()
    student.fill("#submit-revision-note", "Added pop")
    student.set_input_files("#student-file-upload", upload("stack2.py", SECOND))
    assert sideways(student) <= 0
    student.click("#submit-assignment-button")
    student.wait_for_selector(".my-waiting")
    student.wait_for_selector(".my-grade:has-text('70')")
    # Old and new side by side, then the final grade.
    lecturer.wait_for_selector(".versions")
    lecturer.click(".versions summary")
    lecturer.wait_for_selector(".versions-diff:has-text('def pop')")
    card.locator(".grade-input").fill("90")
    card.locator("button", has_text="עדכון" if hebrew else "Update grade").click()
    lecturer.wait_for_selector(".student-submission-card.approved")
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden), #assignment-view-section:not(.hidden)")
    open_homework(student)
    student.wait_for_selector(".my-grade:has-text('90')")


def test_count_approve_and_download(people, api, classroom):
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    board.wait_for_selector("#live-qr-img[src^=data]")
    code = board.inner_text("#live-qr-text").strip()
    student = people("student@example.com", phone=True)
    open_lecture(student, classroom.id)
    student.fill("#scan-qr-token", code)
    student.click("#checkin-submit")
    student.wait_for_selector(".checkin-card-msg.ok")
    if board.locator(".projecting").count():
        board.click("#qr-project-button")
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
