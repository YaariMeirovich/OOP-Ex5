"""Attendance of students at home, late or without a phone: who may ask, who decides, and what the reports say."""
import io

import openpyxl
import pytest

from backend.classroom import exceptions
from backend.core import models
from conftest import COURSE, STUDENT, STUDENT2
from test_attendance import error_code, post, scan, state


def number(db, lecture):
    db.expire_all()
    return exceptions.call_number(db.get(models.Session, lecture))


def ask(client, lecture, code):
    return client.post(f"/api/sessions/{lecture}/from-home", json={"number": code})


def add(lecturer, lecture, email, kind):
    return lecturer.post(f"/api/sessions/{lecture}/exceptions", json={"email": email, "kind": kind})


def decide(lecturer, lecture, accept, *ids):
    return lecturer.post(f"/api/sessions/{lecture}/exceptions/decide", json={"ids": list(ids), "accept": accept})


def entries(lecturer, lecture):
    return state(lecturer, lecture)["exceptions"]["entries"]


def mine(client, lecture):
    return client.get(f"/api/sessions/{lecture}/status").json()["my_attendance"]


def book(answer):
    assert answer.status_code == 200, answer.text
    return openpyxl.load_workbook(io.BytesIO(answer.content))


def rows(lecturer, lecture):
    sheet = book(lecturer.get(f"/api/sessions/{lecture}/attendance-report"))["Attendance Report"]
    return {row[1]: row for row in sheet.iter_rows(min_row=2, values_only=True)}


def details(lecturer, lecture):
    return dict(book(lecturer.get(f"/api/sessions/{lecture}/attendance-report"))["Lecture"].iter_rows(min_row=2, values_only=True))


def test_a_student_at_home_asks_and_the_lecturer_decides(lecturer, student, lecture, db):
    post(lecturer, lecture, "headcount", people=0)  # counting the room closes check-in, not the door for people at home
    assert ask(student, lecture, number(db, lecture)).json()["said"] == "waiting"
    [entry] = entries(lecturer, lecture)
    assert (entry["email"], entry["kind"], entry["status"]) == (STUDENT, "home", "waiting")
    assert decide(lecturer, lecture, True, entry["id"]).json() == {"changed": 1}
    assert decide(lecturer, lecture, True, entry["id"]).json() == {"changed": 0}  # a double click does not notify twice
    assert mine(student, lecture)["said"] == "present"
    assert [n["title"] for n in student.get("/api/notifications").json()["items"]
            if n["kind"] == "attendance"] == ["Attendance from home accepted"]


def test_home_is_never_compared_with_the_headcount(lecturer, student, student2, lecture, db):
    scan(student2, lecture)
    ask(student, lecture, number(db, lecture))
    decide(lecturer, lecture, True, entries(lecturer, lecture)[0]["id"])
    check = post(lecturer, lecture, "headcount", people=1).json()["crosscheck"]
    assert (check["status"], check["scanned"], check["without_phone"]) == ("match", 1, 0)
    assert state(lecturer, lecture)["checked_in_count"] == 1


def test_no_phone_counts_in_the_room_and_late_does_not(lecturer, student2, lecture):
    assert add(lecturer, lecture, STUDENT, "no_phone").status_code == 200
    check = post(lecturer, lecture, "headcount", people=1).json()["crosscheck"]
    assert (check["status"], check["without_phone"]) == ("match", 1)
    add(lecturer, lecture, STUDENT2, "late")
    crosscheck = state(lecturer, lecture)["crosscheck"]
    assert (crosscheck["status"], crosscheck["late"], crosscheck["without_phone"]) == ("match", 1, 1)


def test_additions_after_the_approval_change_nothing_that_was_approved(lecturer, student, student2, lecture):
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=1)
    post(lecturer, lecture, "approve", approve_mismatch=False)
    post(lecturer, lecture, "close", approve_mismatch=False)
    assert add(lecturer, lecture, STUDENT2, "no_phone").status_code == 200  # also when the lecture is over
    said = details(lecturer, lecture)
    assert (said["Headcount"], said["Check-ins"], said["Approved with a difference"]) == (1, 1, "No")
    row = rows(lecturer, lecture)[STUDENT2]
    assert (row[3], row[4]) == ("Present", "Room") and row[5].startswith("No working phone, ") and row[5].endswith("after approval")
    [entry] = entries(lecturer, lecture)
    assert entry["after_approval"]
    assert lecturer.delete(f"/api/sessions/{lecture}/exceptions/{entry['id']}").status_code == 200
    assert rows(lecturer, lecture)[STUDENT2][3] == "Absent"


def test_a_mistake_is_corrected_after_the_approval_and_the_approved_numbers_stay(lecturer, student, lecture):
    add(lecturer, lecture, STUDENT, "no_phone")
    add(lecturer, lecture, STUDENT2, "late")
    post(lecturer, lecture, "headcount", people=2)
    assert post(lecturer, lecture, "close", approve_mismatch=False).status_code == 200
    for entry in entries(lecturer, lecture):
        assert lecturer.delete(f"/api/sessions/{lecture}/exceptions/{entry['id']}").status_code == 200
    people = rows(lecturer, lecture)
    assert [people[email][3] for email in (STUDENT, STUDENT2)] == ["Absent", "Absent"]
    assert people[STUDENT][5] == "No working phone, removed after approval"
    assert details(lecturer, lecture)["Approved with a difference"] == "No"  # as it was at the approval
    assert mine(student, lecture)["said"] == "absent"
    assert error_code(add(lecturer, lecture, STUDENT, "late")) == (409, "KIND_APPROVED")  # never a silent other reason
    assert "as without a working phone." in add(lecturer, lecture, STUDENT, "late").json()["detail"]["message"]
    assert "as arrived late." in add(lecturer, lecture, STUDENT2, "no_phone").json()["detail"]["message"]
    assert add(lecturer, lecture, STUDENT, "no_phone").status_code == 200  # it was right after all
    assert rows(lecturer, lecture)[STUDENT][3] == "Present"
    assert error_code(add(lecturer, lecture, STUDENT, "late")) == (409, "ADDED")


def test_the_reports_say_where_and_why(lecturer, student, student2, lecture, db):
    ask(student, lecture, number(db, lecture))
    ask(student2, lecture, number(db, lecture))
    first, second = entries(lecturer, lecture)
    decide(lecturer, lecture, True, first["id"])
    assert post(lecturer, lecture, "close", approve_mismatch=False).status_code == 200
    people = rows(lecturer, lecture)
    assert people[STUDENT][3:5] == ("Present", "Home, declared") and not people[STUDENT][5]
    assert people[STUDENT2][3:5] == ("Not decided", "Home, declared")  # never a silent "Absent"
    said = details(lecturer, lecture)
    assert (said["From home, declared"], said["From home, not decided"]) == (1, 1)
    course = book(lecturer.get(f"/api/courses/{COURSE}/attendance-report"))
    by_email = {row[1]: row for row in course["Course attendance"].iter_rows(min_row=2, values_only=True)}
    assert by_email[STUDENT][3:] == (1, 1, "Present, home") and by_email[STUDENT2][3:] == (0, 0, "Not decided")
    assert mine(student2, lecture)["said"] == "waiting"
    decide(lecturer, lecture, False, second["id"])  # after the lecture ended
    assert rows(lecturer, lecture)[STUDENT2][3] == "Absent"
    assert mine(student2, lecture) == {**mine(student2, lecture), "said": "absent"}
    assert mine(student2, lecture)["exception"]["status"] == "declined"


def test_the_names_on_the_page_are_those_of_the_report(lecturer, student, student2, lecture, db):
    path = f"/api/sessions/{lecture}/attendance-names"
    third = "student3@example.com"

    def names(client=lecturer):
        said = client.get(path).json()
        return {group: [person["email"] for person in people] for group, people in said.items() if isinstance(people, list)}
    scan(student, lecture)
    ask(student2, lecture, number(db, lecture))
    assert not lecturer.get(path).json()["approved"]
    assert names() == {"absent": [], "waiting": [STUDENT2], "unknown": [], "present": [STUDENT]}  # nobody is absent yet
    post(lecturer, lecture, "close", approve_mismatch=True)
    assert student.get(path).status_code == 403  # also a student of the course, after class
    assert names() == {"absent": [third], "waiting": [STUDENT2], "unknown": [], "present": [STUDENT]}
    decide(lecturer, lecture, True, entries(lecturer, lecture)[0]["id"])
    add(lecturer, lecture, third, "late")
    assert names() == {"absent": [], "waiting": [], "unknown": [], "present": sorted([STUDENT, STUDENT2, third], key=lambda email: rows(lecturer, lecture)[email][0])}
    decide(lecturer, lecture, False, entries(lecturer, lecture)[0]["id"])
    assert names()["absent"] == [STUDENT2]
    said = {"absent": "Absent", "present": "Present"}
    assert {email: said[group] for group, people in names().items() for email in people} == {
        email: row[3] for email, row in rows(lecturer, lecture).items()}
    db.query(models.ClassList).delete()  # like a lecture of an older version
    db.commit()
    assert (names()["absent"], names()["unknown"]) == ([], [STUDENT2])


def test_a_wrong_number_is_refused_and_guessing_is_limited(lecturer, student, lecture, db):
    right = number(db, lecture)
    wrong = "0000" if right != "0000" else "1111"
    assert error_code(ask(student, lecture, wrong)) == (400, "WRONG_NUMBER")
    for _ in range(4):
        ask(student, lecture, wrong)
    assert error_code(ask(student, lecture, right)) == (429, "TOO_MANY_TRIES")
    assert entries(lecturer, lecture) == []


def test_a_declined_student_cannot_ask_until_it_is_accepted(lecturer, student, lecture, db):
    ask(student, lecture, number(db, lecture))
    [entry] = entries(lecturer, lecture)
    decide(lecturer, lecture, False, entry["id"])
    assert ask(student, lecture, number(db, lecture)).json()["exception"]["status"] == "declined"
    decide(lecturer, lecture, True, entry["id"])  # a decision can be changed
    assert mine(student, lecture)["said"] == "present"


def test_a_scan_wins_but_the_request_from_home_stays_visible(lecturer, student, lecture, db):
    ask(student, lecture, number(db, lecture))
    assert scan(student, lecture).json()["status"] == "checked_in"
    [entry] = entries(lecturer, lecture)  # asked from home and then scanned: perhaps a shared code, so the lecturer sees it
    assert entry["scanned"] and mine(student, lecture)["exception"] is None
    assert post(lecturer, lecture, "exceptions/decide", ids=[entry["id"]], accept=True).json()["changed"] == 0
    assert error_code(ask(student, lecture, number(db, lecture))) == (409, "CHECKED_IN")
    assert error_code(add(lecturer, lecture, STUDENT, "late")) == (409, "CHECKED_IN")


def test_a_restart_clears_everything_and_changes_the_number(lecturer, student, lecture, db):
    before = number(db, lecture)
    ask(student, lecture, before)
    assert post(lecturer, lecture, "reset-attendance", round=1).status_code == 200
    assert entries(lecturer, lecture) == [] and number(db, lecture) != before


def test_deleting_the_lecture_deletes_the_entries(lecturer, student, lecture, db):
    ask(student, lecture, number(db, lecture))
    post(lecturer, lecture, "close", approve_mismatch=False)
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    assert db.query(models.AttendanceException).count() == 0


@pytest.mark.parametrize("path,body", [("exceptions", {"email": STUDENT2, "kind": "late"}),
                                       ("exceptions/decide", {"ids": [1], "accept": True})])
def test_a_student_cannot_decide(student, lecture, path, body):
    assert student.post(f"/api/sessions/{lecture}/{path}", json=body).status_code == 403


def test_the_number_and_the_names_reach_only_the_lecturer(lecturer, student, lecture, db):
    code = number(db, lecture)
    ask(student, lecture, code)
    assert "call_number" not in student.get(f"/api/sessions/{lecture}/status").text
    with student.websocket_connect(f"/ws/sessions/{lecture}") as phone, \
            lecturer.websocket_connect(f"/ws/sessions/{lecture}?view=projector") as wall:
        for socket in (phone, wall):
            socket.receive_json()
            text = str(socket.receive_json())
            assert STUDENT not in text and "call_number" not in text


def test_only_people_of_this_lecture_can_be_added(lecturer, outsider, lecture):
    assert add(lecturer, lecture, "outsider@example.com", "late").status_code == 404
    assert add(lecturer, lecture, STUDENT, "home").status_code == 422
    assert add(lecturer, lecture, STUDENT, "late").status_code == 200
    assert error_code(add(lecturer, lecture, STUDENT, "no_phone")) == (409, "ADDED")


def test_the_report_says_that_a_student_asked_from_home_and_then_scanned(lecturer, student, lecture, db):
    ask(student, lecture, number(db, lecture))
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=1)
    post(lecturer, lecture, "close", approve_mismatch=False)
    row = rows(lecturer, lecture)[STUDENT]
    assert row[3:5] == ("Present", "Room") and row[5].startswith("Asked from home at ")
    assert details(lecturer, lecture)["From home, not decided"] == 0


def test_a_late_student_explains_a_higher_count_and_nothing_else(lecturer, student, lecture):
    scan(student, lecture)
    add(lecturer, lecture, STUDENT2, "late")
    assert post(lecturer, lecture, "headcount", people=2).json()["crosscheck"]["status"] == "match"
    assert post(lecturer, lecture, "headcount", people=1).json()["crosscheck"]["status"] == "match"
    assert post(lecturer, lecture, "headcount", people=3).json()["crosscheck"]["status"] == "more_people"
    post(lecturer, lecture, "headcount", people=2)
    post(lecturer, lecture, "close", approve_mismatch=False)
    assert details(lecturer, lecture)["Approved with a difference"] == "No"


def test_opening_check_in_again_needs_a_new_count(lecturer, student, student2, lecture):
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=2)
    post(lecturer, lecture, "qr-control", enabled=True)
    scan(student2, lecture)  # perhaps with a code from a friend: the old number must not cover it
    assert state(lecturer, lecture)["crosscheck"]["status"] == "no_count"


def test_many_wrong_codes_stop(student, lecture):
    codes = [student.post("/api/attendance/scan", json={"session_id": lecture, "qr_code": "QR-00000000"}).status_code for _ in range(21)]
    assert codes == [400] * 20 + [429]


@pytest.mark.parametrize("over", [False, True])
def test_a_student_who_joined_after_the_approval_can_be_added(lecturer, student, lecture, over):
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=1)
    post(lecturer, lecture, "close" if over else "approve", approve_mismatch=False)
    late = "outsider@example.com"
    assert add(lecturer, lecture, late, "late").status_code == 404
    lecturer.post(f"/api/courses/{COURSE}/students", json={"emails": [late]})
    assert late in [email for email, _ in state(lecturer, lecture)["exceptions"]["can_add"]]
    assert late not in rows(lecturer, lecture)  # joining later is not an absence
    assert add(lecturer, lecture, late, "late").status_code == 200
    row = rows(lecturer, lecture)[late]
    assert row[3:5] == ("Present", "Room") and row[5].endswith("after approval")
    [entry] = entries(lecturer, lecture)
    lecturer.delete(f"/api/sessions/{lecture}/exceptions/{entry['id']}")
    assert late not in rows(lecturer, lecture) and state(lecturer, lecture)["student_count"] == details(lecturer, lecture)["Students in the course"]


def test_a_student_sees_which_lectures_they_missed(lecturer, student, student2, lecture):
    def missed(client):
        return [row["missed"] for row in client.get(f"/api/courses/{COURSE}/sessions").json()]
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=1)
    post(lecturer, lecture, "approve", approve_mismatch=False)
    assert missed(student2) == [False]  # the lecture still runs, and a late student can be added
    post(lecturer, lecture, "close", approve_mismatch=False)
    assert (missed(student), missed(student2), missed(lecturer)) == ([False], [True], [False])
    assert add(lecturer, lecture, STUDENT2, "late").status_code == 200
    assert missed(student2) == [False]
