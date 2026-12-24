"""The features that connect home, class and the next lecture, as people use them on their own screens."""
import io

import openpyxl
import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways


@pytest.mark.parametrize("hebrew", [False, True])
def test_attendance_from_home_is_decided_by_the_lecturer(people, api, classroom, hebrew):
    lecturer, phone = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew)
    open_lecture(lecturer, classroom.id)
    open_lecture(phone, classroom.id)
    lecturer.click(".ax-card summary")
    number = lecturer.inner_text(".ax-number b")
    phone.click(".ax-open")
    phone.fill("#call-number", "12")
    phone.click(".ax-ask button[type=submit]")
    phone.wait_for_selector(".ax-problem:not(:empty)")
    phone.fill("#call-number", number)
    phone.click(".ax-ask button[type=submit]")
    phone.wait_for_selector(".ax-receipt")
    assert sideways(phone) == 0
    phone.reload()  # the request is saved, so the same line is back
    phone.wait_for_selector(".ax-receipt")
    lecturer.click(".ax-waiting button.btn-ink, .ax-list .btn-ink")
    phone.wait_for_selector("#student-active-tools.hidden", state="attached")
    # Somebody without a phone sits in the room, so the count of one person matches.
    lecturer.select_option(".ax-add select >> nth=0", "student2@example.com")
    lecturer.select_option(".ax-add select >> nth=1", "no_phone")
    lecturer.click(".ax-add button")
    lecturer.wait_for_selector(".ax-list li:nth-child(2)")
    lecturer.click("#qr-toggle-button")
    lecturer.fill("#manual-people-count", "1")
    lecturer.click(".headcount-form button")
    lecturer.click(".att-check.match .success-btn")
    lecturer.wait_for_selector("#session-attendance-summary:not(.hidden)")
    file = api(lecturer, "GET", f"/api/sessions/{classroom.id}/attendance-report")
    rows = {row[1]: row[3:5] for row in openpyxl.load_workbook(io.BytesIO(file))["Attendance Report"].iter_rows(values_only=True)}
    assert rows["student@example.com"] == ("Present", "Home, declared")
    assert rows["student2@example.com"] == ("Present", "Room") and rows["student3@example.com"][0] == "Absent"
    late = people("student3@example.com", phone=True)
    open_lecture(late, classroom.id)
    late.wait_for_selector(".ax-receipt")
    assert "you were absent" in late.inner_text(".ax-receipt")
    lecturer.select_option(".ax-add select >> nth=0", "student3@example.com")
    lecturer.click(".ax-add button")  # after the approval, without a restart
    late.wait_for_function("document.querySelector('.ax-receipt')?.innerText.includes('arrived late')")


@pytest.mark.parametrize("hebrew", [False, True])
def test_a_promised_answer_comes_back_until_it_is_written(people, api, classroom, hebrew):
    lecturer, phone, other = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew), people("student2@example.com", phone=True)
    question = api(phone, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Why does it stop early?"})["id"]
    open_lecture(lecturer, classroom.id)
    lecturer.click(".fq-promise")
    lecturer.wait_for_selector(".fq-promised")
    api(other, "POST", f"/api/forum/{question}/replies", {"message": "It starts at zero"})
    lecturer.click("#lecture-plan summary")
    lecturer.fill("[data-key=aloud]", "The second proof")
    lecturer.press("[data-key=aloud]", "Enter")
    lecturer.wait_for_selector("#lecture-plan .po-list li:nth-child(2)")
    for page in (phone, other):
        page.evaluate("id => openCourseView(id)", COURSE)
        page.wait_for_selector(".po-open")
        assert sideways(page) == 0
    assert phone.locator("[data-key^=wait]").count() == 1  # not on the student's own question
    other.click("[data-key^=wait]")
    other.wait_for_selector("[data-key^=wait][aria-pressed=true]")
    lecturer.click("#btn-end-lecture")
    lecturer.wait_for_selector("#btn-delete-lecture:not(.hidden)")
    following = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    open_lecture(lecturer, following)
    lecturer.click("#lecture-plan summary")
    lecturer.click("#lecture-plan [data-key^=answer] >> nth=0")
    lecturer.fill("#promise-answer", "range(5) ends at 4")
    lecturer.click(".po-form button[type=submit]")
    lecturer.wait_for_function("document.querySelectorAll('#lecture-plan .po-list li').length === 1")
    other.evaluate("id => openCourseView(id)", COURSE)
    other.click(f"#course-next [data-key=answer{question}]")  # said once, under "Where to continue", and it opens the question itself
    other.wait_for_function("document.activeElement?.classList.contains('forum-post')")
    assert "range(5) ends at 4" in other.evaluate("document.activeElement.innerText")
