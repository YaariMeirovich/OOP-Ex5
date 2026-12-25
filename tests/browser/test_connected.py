"""The features that connect home, class and the next lecture, as people use them on their own screens."""
import io

import openpyxl
import pytest

from tests.browser.conftest import open_checkin, open_lecture, sideways


@pytest.mark.parametrize("hebrew", [False, True])
def test_attendance_from_home_is_decided_by_the_lecturer(people, api, classroom, hebrew):
    lecturer, phone = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew)
    open_lecture(lecturer, classroom.id)
    open_checkin(phone, classroom.id)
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
    open_checkin(late, classroom.id)
    late.wait_for_selector(".ax-receipt")
    assert "you were absent" in late.inner_text(".ax-receipt")
    lecturer.select_option(".ax-add select >> nth=0", "student3@example.com")
    lecturer.click(".ax-add button")  # after the approval, without a restart
    late.wait_for_function("document.querySelector('.ax-receipt')?.innerText.includes('arrived late')")
