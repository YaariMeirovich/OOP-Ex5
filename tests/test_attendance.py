"""Lectures, rotating QR, check-in, cross-check, approval and the report. Ported from the Ex2 suite."""
import csv
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import openpyxl
import pytest
from sqlalchemy.exc import IntegrityError

from backend.classroom import attendance, attendance_report, media
from backend.services import report_words
from backend.classroom.room_check import RoomCheck
from backend.classroom.rotating_code import RotatingCode
from backend.core import models
from conftest import COURSE, STUDENT, STUDENT2


def code_now(lecture):
    return RotatingCode(lecture).at(time.time())


def scan(client, lecture, code=None, **extra):
    return client.post("/api/attendance/scan",
                       json={"session_id": lecture, "qr_code": code or code_now(lecture), **extra})


def post(client, lecture, action, **body):
    return client.post(f"/api/sessions/{lecture}/{action}", json=body)


def state(lecturer, lecture):
    return lecturer.get(f"/api/sessions/{lecture}/live-state").json()


def error_code(response):
    return response.status_code, response.json()["detail"]["code"]


@pytest.fixture
def frozen(monkeypatch):
    """Stops the clock used by the QR, one second into a slot. frozen.now can be moved."""
    class Clock:
        now = (time.time() // RotatingCode.SECONDS) * RotatingCode.SECONDS + 1

        def time(self):
            return self.now
    clock = Clock()
    monkeypatch.setattr(attendance, "time", clock)
    return clock


# ---- Lectures ----
def test_one_live_lecture_per_course(lecturer, lecture):
    again = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()
    assert again == {"session_id": lecture, "course_id": COURSE, "already_active": True}


def test_parallel_starts_open_one_lecture(lecturer, db):
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(
            lambda _: lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json(), range(6)))
    assert len({a["session_id"] for a in answers}) == 1 and db.query(models.Session).count() == 1
    assert [a["already_active"] for a in answers].count(False) == 1


def test_status_for_each_role(lecturer, student, lecture):
    status = student.get(f"/api/sessions/{lecture}/status").json()
    assert status.pop("started_at").endswith("Z")
    assert status == {"session_id": lecture, "course_id": COURSE, "course_title": "Introduction to Computer Science",
                      "role": "student", "title": None, "number": 1, "is_active": True, "attendance_open": True,
                      "attendance_approved": False, "checked_in": False, "slide": 1, "slide_count": 0,
                      "zoom_url": None, "ended_at": None,
                      "my_attendance": {"said": "none", "approved": False, "exception": None, "time": None}}
    assert lecturer.get(f"/api/sessions/{lecture}/status").json()["role"] == "lecturer"
    scan(student, lecture)
    assert student.get(f"/api/sessions/{lecture}/status").json()["checked_in"] is True


def test_rename_lecture(lecturer, student, lecture):
    url = f"/api/sessions/{lecture}"
    assert lecturer.patch(url, json={"title": " Inheritance "}).json()["title"] == "Inheritance"
    assert student.get(f"{url}/status").json()["title"] == "Inheritance"
    assert lecturer.patch(url, json={"title": " "}).json()["title"] is None  # back to "Lecture #N"
    assert lecturer.patch(url, json={"title": "x" * 201}).status_code == 422


def test_every_course_counts_its_own_lectures(lecturer, lecture):
    """The first lecture of a new course is number 1, also when other courses had lectures before it."""
    other = lecturer.post("/api/courses", json={"title": "Second"}).json()["course_id"]
    first = lecturer.post("/api/sessions/start", json={"course_id": other}).json()["session_id"]
    post(lecturer, first, "close")
    lecturer.post("/api/sessions/start", json={"course_id": other})
    assert [row["number"] for row in lecturer.get(f"/api/courses/{other}/sessions").json()] == [2, 1]
    assert lecturer.get(f"/api/sessions/{lecture}/status").json()["number"] == 1


def test_closed_lecture_becomes_past(lecturer, student, lecture):
    assert post(lecturer, lecture, "close").status_code == 200
    past, = student.get(f"/api/courses/{COURSE}/sessions").json()
    assert past["id"] == lecture and past["is_active"] is False and past["ended_at"].endswith("Z")
    new = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
    assert [s["id"] for s in student.get(f"/api/courses/{COURSE}/sessions").json()] == [new, lecture]


def test_close_ends_live_polls_and_keeps_timed_ones(lecturer, lecture, db):
    db.add_all([models.Poll(session_id=lecture, question="live", options=["a", "b"]),
                models.Poll(session_id=lecture, question="timed", options=["a", "b"], closes_at=models.utcnow())])
    db.commit()
    post(lecturer, lecture, "close")
    assert {p.question: p.is_active for p in db.query(models.Poll)} == {"live": False, "timed": True}


def test_delete_past_lecture_with_its_data(lecturer, student, lecture, db, monkeypatch):
    removed = []
    monkeypatch.setattr(media, "remove", removed.append)
    scan(student, lecture)
    db.add_all([models.Poll(session_id=lecture, question="Q?", options=["a", "b"]),
                models.ForumPost(session_id=lecture, student_email=STUDENT, student_name="Noa", message="?")])
    db.commit()
    assert error_code(lecturer.delete(f"/api/sessions/{lecture}")) == (409, "LIVE")
    post(lecturer, lecture, "close", approve_mismatch=True)
    assert removed == []
    assert lecturer.delete(f"/api/sessions/{lecture}").status_code == 200
    assert removed == [lecture]
    for table in (models.Session, models.AttendanceRecord, models.Poll, models.ForumPost, models.Notification):
        assert db.query(table).count() == 0
    # The number is not reused: a student still on the old page gets "not found", not the new lecture.
    assert lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"] > lecture
    assert student.get(f"/api/sessions/{lecture}/status").status_code == 404


# ---- Rotating QR ----
def test_qr_payload(lecturer, lecture, frozen, monkeypatch):
    data = lecturer.get(f"/api/sessions/{lecture}/qr").json()
    code = RotatingCode(lecture).of_slot(int(frozen.now // 10))
    assert data == {"qr_enabled": True, "qr_code": code, "expires_in_seconds": 9, "period_seconds": 10,
                    "qr_text": f"http://testserver/#checkin={lecture}.{code[3:]}"}
    monkeypatch.setenv("PUBLIC_URL", "https://smartclass.example/")
    assert lecturer.get(f"/api/sessions/{lecture}/qr").json()["qr_text"].startswith(
        f"https://smartclass.example/#checkin={lecture}.")
    frozen.now += 10
    assert lecturer.get(f"/api/sessions/{lecture}/qr").json()["qr_code"] != code


def test_student_never_receives_the_code(student, lecture):
    assert student.get(f"/api/sessions/{lecture}/qr").status_code == 403
    assert code_now(lecture)[3:] not in student.get(f"/api/sessions/{lecture}/status").text


@pytest.mark.parametrize("age,accepted", [(0, True), (1, True), (2, False), (-1, False)])
def test_code_is_valid_for_its_slot_and_the_next(student, lecture, frozen, age, accepted):
    response = scan(student, lecture, RotatingCode(lecture).of_slot(int(frozen.now // 10) - age))
    assert response.status_code == (200 if accepted else 400)
    if not accepted:
        assert error_code(response) == (400, "QR_EXPIRED")


def test_code_of_another_lecture_is_refused(student, lecture, frozen):
    assert error_code(scan(student, lecture, RotatingCode(lecture + 1).of_slot(int(frozen.now // 10))))[1] == "QR_EXPIRED"
    assert error_code(scan(student, lecture, "קוד"))[1] == "QR_EXPIRED"


def test_pause_and_reopen(lecturer, student, lecture):
    assert post(lecturer, lecture, "qr-control", enabled=False).json() == {"qr_enabled": False}
    assert lecturer.get(f"/api/sessions/{lecture}/qr").json() == {"qr_enabled": False}
    assert error_code(scan(student, lecture)) == (409, "CLOSED")
    assert student.get(f"/api/sessions/{lecture}/status").json()["attendance_open"] is False
    assert post(lecturer, lecture, "qr-control", enabled=True).json()["qr_enabled"] is True
    assert scan(student, lecture).status_code == 200


# ---- Check-in ----
def test_check_in_uses_the_signed_in_identity(lecturer, student, lecture):
    response = scan(student, lecture, email=STUDENT2, student_email=STUDENT2, student_name="Someone Else")
    assert response.json()["status"] == "checked_in" and response.json()["time"].endswith("Z")
    row, = state(lecturer, lecture)["students"]
    assert row == {"name": "Noa Student", "email": STUDENT, "time": response.json()["time"]}


def test_already_checked_in_is_success_even_later(lecturer, student, lecture):
    first = scan(student, lecture).json()
    for code in (None, "QR-00000000"):
        again = scan(student, lecture, code)
        assert again.status_code == 200
        assert (again.json()["status"], again.json()["time"]) == ("already", first["time"])
    post(lecturer, lecture, "close", approve_mismatch=True)
    assert scan(student, lecture).json()["status"] == "already"


def test_who_cannot_check_in(app, lecturer, student, outsider, lecture):
    assert scan(app, lecture).status_code == 401
    assert error_code(scan(lecturer, lecture)) == (403, "NOT_STUDENT")
    assert error_code(scan(outsider, lecture)) == (403, "NOT_ENROLLED")
    assert scan(student, 9999, "QR-00000000").status_code == 404
    post(lecturer, lecture, "close")
    assert error_code(scan(student, lecture)) == (409, "CLOSED")


def test_parallel_scans_make_one_row(student, student2, lecture, db):
    code = code_now(lecture)
    with ThreadPoolExecutor(16) as pool:
        answers = list(pool.map(lambda n: scan((student, student2)[n % 2], lecture, code), range(16)))
    assert [a.status_code for a in answers] == [200] * 16
    assert sorted(a.json()["status"] for a in answers) == ["already"] * 14 + ["checked_in"] * 2
    assert db.query(models.AttendanceRecord).count() == 2


def test_database_refuses_a_duplicate_row(student, lecture, db):
    scan(student, lecture)
    db.add(models.AttendanceRecord(session_id=lecture, student_email=STUDENT, student_name="Copy"))
    with pytest.raises(IntegrityError):
        db.commit()


# ---- Cross-check and approval ----
@pytest.mark.parametrize("scanned,people,status,difference", [
    (5, None, "no_count", None), (10, 7, "more_checkins", 3), (7, 10, "more_people", 3),
    (8, 8, "match", 0), (0, 0, "match", 0)])
def test_crosscheck(scanned, people, status, difference):
    result = RoomCheck(scanned, people).as_dict()
    assert (result["status"], result["difference"], result["scanned"], result["people"]) == (
        status, difference, scanned, people)


def test_crosscheck_says_how_many_did_not_check_in():
    assert RoomCheck(1, 1).message == "1 check-in matches the headcount."
    assert RoomCheck(3, 5).message == "5 students counted, 3 checked in. 2 students did not check in."
    assert RoomCheck(3, 4).message.endswith("1 student did not check in.")


def test_crosscheck_says_it_in_the_right_number():
    assert RoomCheck(2, 1).message.startswith("2 checked in but 1 student was counted.")
    assert RoomCheck(3, 2).message.startswith("3 checked in but 2 students were counted.")
    assert RoomCheck(3, 5, late=2).message == "5 counted: 3 checked in and 2 added as late."


@pytest.mark.parametrize("action", ["approve", "close"])
def test_missing_headcount_needs_an_explicit_choice(lecturer, student, lecture, action):
    scan(student, lecture)
    assert error_code(post(lecturer, lecture, action)) == (409, "NO_HEADCOUNT")
    before = state(lecturer, lecture)
    assert before["is_active"] and before["qr_enabled"] and not before["attendance_approved"]  # nothing changed
    assert post(lecturer, lecture, action, approve_mismatch=True).json()["approved_with_discrepancy"] is True


@pytest.mark.parametrize("action", ["approve", "close"])
def test_more_check_ins_than_people_needs_an_explicit_choice(lecturer, student, student2, lecture, action):
    scan(student, lecture)
    scan(student2, lecture)
    assert post(lecturer, lecture, "headcount", people=1).json()["crosscheck"]["status"] == "more_checkins"
    assert error_code(post(lecturer, lecture, action)) == (409, "MORE_CHECKINS")
    assert post(lecturer, lecture, action, approve_mismatch=True).status_code == 200
    assert state(lecturer, lecture)["approved_with_discrepancy"] is True


@pytest.mark.parametrize("people", [1, 30])
def test_normal_approval(lecturer, student, lecture, people):
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=people)
    approved = post(lecturer, lecture, "approve")
    assert approved.status_code == 200 and approved.json()["approved_with_discrepancy"] is False
    after = state(lecturer, lecture)
    assert after["is_active"] and after["attendance_approved"] and after["report_ready"] and not after["qr_enabled"]
    assert after["approved_at"] == approved.json()["approved_at"]


def test_empty_list_needs_no_headcount(lecturer, lecture):
    response = post(lecturer, lecture, "close")
    assert response.status_code == 200 and response.json()["checked_in_count"] == 0
    assert response.json()["approved_with_discrepancy"] is False


def test_approval_is_final_until_a_restart(lecturer, student, student2, lecture):
    scan(student, lecture)
    first = post(lecturer, lecture, "approve", approve_mismatch=True).json()
    assert error_code(post(lecturer, lecture, "qr-control", enabled=True)) == (409, "APPROVED")
    assert error_code(post(lecturer, lecture, "headcount", people=1)) == (409, "APPROVED")
    assert error_code(scan(student2, lecture)) == (409, "CLOSED")
    assert post(lecturer, lecture, "approve").json() == first  # a repeated click keeps the first approval
    assert post(lecturer, lecture, "close").json()["approved_with_discrepancy"] is True


def test_headcount_locks_check_in(lecturer, student, lecture):
    post(lecturer, lecture, "headcount", people=10)
    assert error_code(scan(student, lecture)) == (409, "CLOSED")


@pytest.mark.parametrize("people", [-1, 1001, 2.5, "7", True, None])
def test_invalid_headcount(lecturer, lecture, people):
    assert post(lecturer, lecture, "headcount", people=people).status_code == 422


def test_restart_clears_the_round(lecturer, student, lecture, db):
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=0)
    post(lecturer, lecture, "approve", approve_mismatch=True)
    db.get(models.Session, lecture).photo_counts = [3]
    db.commit()
    assert post(lecturer, lecture, "reset-attendance").json()["qr_enabled"] is True
    after = state(lecturer, lecture)
    assert (after["checked_in_count"], after["headcount"], after["photo"], after["approved_at"]) == (0, None, None, None)
    assert after["qr_enabled"] and not after["approved_with_discrepancy"] and not after["report_ready"]
    assert scan(student, lecture).json()["status"] == "checked_in"


def test_ended_lecture_cannot_change(lecturer, lecture):
    post(lecturer, lecture, "close")
    for action, body in (("qr-control", {"enabled": True}), ("headcount", {"people": 1}), ("reset-attendance", {}),
                         ("close", {})):
        assert error_code(post(lecturer, lecture, action, **body)) == (409, "ENDED")
    assert lecturer.get(f"/api/sessions/{lecture}/qr").json() == {"qr_enabled": False}


def test_live_state_lists_everyone_newest_first(lecturer, lecture, db):
    db.add_all([models.AttendanceRecord(session_id=lecture, student_email=f"s{n}@example.com", student_name=f"S{n}")
                for n in range(100)])
    db.commit()
    students = state(lecturer, lecture)["students"]
    assert len(students) == 100
    assert [s["time"] for s in students] == sorted((s["time"] for s in students), reverse=True)


# ---- Report ----
def report(client, lecture, format="xlsx", **params):
    return client.get(f"/api/sessions/{lecture}/attendance-report", params={"format": format, **params})


def rows_of(response, format):
    if format == "csv":
        return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    sheet = openpyxl.load_workbook(io.BytesIO(response.content)).active
    assert all(cell.data_type != "f" for row in sheet for cell in row)
    return [[cell or "" for cell in row] for row in sheet.values]


@pytest.mark.parametrize("format", ["xlsx", "csv"])
def test_report_has_the_whole_roster(lecturer, student, student2, lecture, format):
    scan(student, lecture)
    scan(student2, lecture)
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT2}")  # left the course after checking in
    assert error_code(report(lecturer, lecture, format)) == (409, "NOT_APPROVED")
    post(lecturer, lecture, "approve", approve_mismatch=True)
    response = report(lecturer, lecture, format)
    assert f'filename="attendance_lecture_{lecture}.{format}"' in response.headers["content-disposition"]
    header, *rows = rows_of(response, format)
    assert header == ["Student Name", "Institutional Email", "Check-in time (UTC)", "Status", "Where", "Added by the lecturer"]
    assert [(r[0], r[1], bool(r[2]), r[3]) for r in rows] == [
        ("Lior Student", "student3@example.com", False, "Absent"),
        ("Noa Student", STUDENT, True, "Present"),
        ("Omer Student", STUDENT2, True, "Present")]


@pytest.mark.parametrize("format", ["xlsx", "csv"])
@pytest.mark.parametrize("name", ['=HYPERLINK("http://evil")', "+1", "-1", "@SUM(A1)", "\t=1", "\r=1"])
def test_report_neutralises_formulas(lecturer, lecture, db, format, name):
    db.query(models.User).filter_by(email=STUDENT).one().name = name
    db.commit()
    post(lecturer, lecture, "approve")
    response = report(lecturer, lecture, format)
    assert response.status_code == 200
    row, = [r for r in rows_of(response, format) if r[1] == STUDENT]
    assert row[0].startswith("'")


def test_report_keeps_hebrew_and_drops_control_characters(lecturer, lecture, db):
    db.query(models.User).filter_by(email=STUDENT).one().name = "נועה\x07 כהן"
    db.commit()
    post(lecturer, lecture, "approve")
    assert report(lecturer, lecture, "csv").content.startswith(b"\xef\xbb\xbf")
    for format in ("xlsx", "csv"):
        assert "נועה כהן" in [r[0] for r in rows_of(report(lecturer, lecture, format), format)]
    assert report(lecturer, lecture, "pdf").status_code == 422


@pytest.mark.parametrize("format", ["xlsx", "csv"])
@pytest.mark.parametrize("offset, zone, shown", [(120, "UTC+02:00", "2027-01-10 00:30:00"),
                                                 (-210, "UTC-03:30", "2027-01-09 19:00:00"), (0, "UTC", "2027-01-09 22:30:00")])
def test_report_uses_the_clock_of_the_lecturer(lecturer, student, lecture, db, format, offset, zone, shown):
    scan(student, lecture)
    post(lecturer, lecture, "approve", approve_mismatch=True)
    db.query(models.AttendanceRecord).one().timestamp = datetime(2027, 1, 9, 22, 30)
    db.commit()
    header, *rows = rows_of(report(lecturer, lecture, format, utc_offset=offset), format)
    assert header[2] == f"Check-in time ({zone})" and shown in [row[2] for row in rows]
    assert report(lecturer, lecture, format, utc_offset=9999).status_code == 422


def test_report_describes_the_lecture(lecturer, student, lecture):
    lecturer.patch(f"/api/sessions/{lecture}", json={"title": "=1+1"})
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=3)
    post(lecturer, lecture, "approve")
    book = openpyxl.load_workbook(io.BytesIO(report(lecturer, lecture, utc_offset=120).content))
    assert book.sheetnames == ["Attendance Report", "Lecture"]
    for sheet in book:
        assert sheet.freeze_panes == "A2" and all(cell.font.bold for cell in sheet[1])
        assert sheet.column_dimensions["A"].width > 20
        assert all(cell.data_type != "f" for row in sheet for cell in row)
    details = dict(book["Lecture"].values)
    assert details["Lecture"] == "'=1+1" and details["Course"]
    assert (details["Headcount"], details["Check-ins"], details["Approved with a difference"]) == (3, 1, "Yes")
    assert details["Students in the course"] >= 1
    assert details["Date (UTC+02:00)"] and details["Approved at (UTC+02:00)"]


def test_report_stays_available_after_the_lecture(lecturer, student, lecture):
    post(lecturer, lecture, "close")
    assert report(lecturer, lecture).status_code == 200
    assert report(student, lecture).status_code == 403


def test_changes_reach_live_screens(lecturer, student, lecture, monkeypatch):
    published = []
    monkeypatch.setattr(attendance.hub, "publish", published.append)
    scan(student, lecture)
    scan(student, lecture)  # "already" changes nothing
    post(lecturer, lecture, "headcount", people=1)
    post(lecturer, lecture, "approve")
    assert published == [lecture] * 3


def test_hebrew_files_have_no_english_words_of_ours(lecturer, student, lecture, db):
    """Names and titles stay as they were written, also when they are words of the report."""
    db.query(models.User).filter_by(email=STUDENT2).one().name = "Present"
    db.commit()
    scan(student, lecture)
    post(lecturer, lecture, "approve", approve_mismatch=True)
    header, *rows = rows_of(report(lecturer, lecture, "csv", language="he"), "csv")
    assert header == ["שם הסטודנט", "אימייל מוסדי", "שעת הרישום (UTC)", "מצב", "מקום", "נוספו על ידי המרצה"]
    assert {(row[0], row[3]) for row in rows} == {("Noa Student", "נכח"), ("Present", "נעדר"), ("Lior Student", "נעדר")}
    own = {"Noa Student", "Lior Student", "Present", "Algorithms", lecturer.get(f"/api/courses/{COURSE}").json()["title"]}
    for file in (report(lecturer, lecture, language="he"), course_file(lecturer, language="he")):
        book = openpyxl.load_workbook(io.BytesIO(file.content))
        assert all(sheet.sheet_view.rightToLeft for sheet in book)
        # An email stands under its own title and not at the edge of the next column, and a page has all the columns.
        assert {(cell.alignment.horizontal, cell.alignment.readingOrder) for sheet in book for row in sheet.iter_rows() for cell in row} == {("right", 2)}
        assert all(sheet.sheet_properties.pageSetUpPr.fitToPage and sheet.page_setup.fitToWidth == 1 for sheet in book)
        cells = [cell for sheet in book for row in sheet.values for cell in row if isinstance(cell, str)] + book.sheetnames
        assert not [cell for cell in cells if re.search("[A-Za-z]", cell.replace("UTC", "")) and "@" not in cell and cell not in own]
    assert report(lecturer, lecture, language="fr").status_code == 422


def test_every_word_of_the_report_is_translated():
    """Each fixed text in the rows, also the ones that only an older version or a late student brings."""
    fixed = [cell for row in attendance_report.READING for cell in row] + [
        *attendance_report.PRESENT.values(), attendance_report.NOT_KNOWN, attendance_report.NOT_DECIDED, attendance_report.HOME,
        attendance_report.CLASS_LIST_SAVED, attendance_report.CLASS_LIST_MISSING, "Asked after approval",
        "Arrived late, 2026-01-01 10:00:00, after approval", "No working phone, 2026-01-01 10:00:00",
        "Arrived late, removed after approval", "Asked from home at 2026-01-01 10:00:00, then checked in", "2026-01-01 Lecture #4"]
    assert not [text for text in fixed if re.search("[A-Za-z]", report_words.hebrew(text))]


# ---- The class list of the approval ----
def join(db, email, name="Late Joiner"):
    if not db.query(models.User).filter_by(email=email).first():
        db.add(models.User(email=email, name=name, role="student"))
    db.add(models.StudentCourse(student_email=email, course_id=COURSE))
    db.commit()


def course_file(client, **params):
    return client.get(f"/api/courses/{COURSE}/attendance-report", params=params)


@pytest.mark.parametrize("format", ["xlsx", "csv"])
def test_report_does_not_change_when_people_join_or_leave_later(lecturer, student, lecture, db, format):
    scan(student, lecture)
    post(lecturer, lecture, "headcount", people=1)
    post(lecturer, lecture, "approve")
    before = rows_of(report(lecturer, lecture, format), format)
    join(db, "late@example.com")
    for email in (STUDENT, STUDENT2):  # one who was there and one who was absent
        assert lecturer.delete(f"/api/courses/{COURSE}/students/{email}").status_code == 200
    post(lecturer, lecture, "close")
    assert rows_of(report(lecturer, lecture, format), format) == before
    assert {row[1]: row[3] for row in before[1:]} == {STUDENT: "Present", STUDENT2: "Absent", "student3@example.com": "Absent"}
    details = dict(openpyxl.load_workbook(io.BytesIO(report(lecturer, lecture).content))["Lecture"].values)
    assert details["Students in the course"] == 3 and details["Class list"] == attendance_report.CLASS_LIST_SAVED


def test_a_new_round_saves_a_new_class_list(lecturer, lecture, db):
    post(lecturer, lecture, "approve")
    join(db, "late@example.com")
    post(lecturer, lecture, "reset-attendance")
    assert db.query(models.ClassList).count() == 0
    post(lecturer, lecture, "approve")
    assert "late@example.com" in str(rows_of(report(lecturer, lecture), "xlsx"))


@pytest.mark.parametrize("format", ["xlsx", "csv"])
def test_an_old_report_says_that_its_class_list_was_not_saved(lecturer, student, lecture, db, format):
    scan(student, lecture)
    post(lecturer, lecture, "close", approve_mismatch=True)
    db.query(models.ClassList).delete()  # like a lecture of an older version
    db.commit()
    rows = {row[1]: row[3] for row in rows_of(report(lecturer, lecture, format), format)[1:]}
    assert rows[STUDENT] == "Present" and rows[STUDENT2] == attendance_report.NOT_KNOWN  # never "Absent"
    assert not state(lecturer, lecture)["class_list_saved"]
    details = dict(openpyxl.load_workbook(io.BytesIO(report(lecturer, lecture).content))["Lecture"].values)
    assert details["Class list"] == attendance_report.CLASS_LIST_MISSING


def test_course_file_has_every_approved_lecture(lecturer, student, student2, lecture, db):
    def finish(number, *who):
        for client in who:
            scan(client, number)
        post(lecturer, number, "close", approve_mismatch=True)

    def begin(title):
        number = lecturer.post("/api/sessions/start", json={"course_id": COURSE}).json()["session_id"]
        lecturer.patch(f"/api/sessions/{number}", json={"title": title})
        return number
    assert error_code(course_file(lecturer)) == (409, "NOT_APPROVED")
    finish(lecture, student, student2)
    db.query(models.ClassList).delete()  # the first one is from an older version
    db.commit()
    finish(begin("=Two"), student)
    lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT2}")
    join(db, "late@example.com", "=Late")
    finish(begin("Three"))
    begin("Still open")
    response = course_file(lecturer, utc_offset=120)
    assert "course_attendance.xlsx" in response.headers["content-disposition"]
    book = openpyxl.load_workbook(io.BytesIO(response.content))
    assert all(cell.data_type != "f" for sheet in book for row in sheet for cell in row)
    header, *rows = book["Course attendance"].values
    assert header[:5] == ("Student Name", "Institutional Email", "In the course today", "Present", "Out of")
    assert [name.split(" ", 1)[1] for name in header[5:]] == [f"Lecture #{lecture}", "=Two", "Three"]
    unknown = attendance_report.NOT_KNOWN
    assert {row[1]: row[2:] for row in rows} == {
        "late@example.com": ("Yes", 0, 1, unknown, "Not enrolled", "Absent"),
        "student3@example.com": ("Yes", 0, 2, unknown, "Absent", "Absent"),
        STUDENT: ("Yes", 2, 3, "Present", "Present", "Absent"),
        STUDENT2: ("No", 1, 2, "Present", "Absent", "Not enrolled")}
    about = list(book["Lectures"].values)
    assert [row[2:4] for row in about[1:]] == [("Not saved", 2), (3, 1), (3, 0)]


def test_course_file_is_only_for_the_lecturer_of_the_course(lecturer, other_lecturer, student, outsider, lecture):
    post(lecturer, lecture, "close")
    assert course_file(lecturer).status_code == 200
    assert {course_file(client).status_code for client in (other_lecturer, student, outsider)} <= {403, 404}


def test_no_headcount_is_never_reported_as_a_difference(lecturer, student, lecture):
    scan(student, lecture)
    post(lecturer, lecture, "approve", approve_mismatch=True)
    book = openpyxl.load_workbook(io.BytesIO(report(lecturer, lecture).content))
    assert dict(book["Lecture"].values)["Approved with a difference"] == "Not counted"
    course = openpyxl.load_workbook(io.BytesIO(lecturer.get(f"/api/courses/{COURSE}/attendance-report").content))
    header, row = list(course["Lectures"].values)[:2]
    assert dict(zip(header, row))["Approved with a difference"] == "Not counted"


def test_the_size_of_the_class_is_the_one_that_was_approved(lecturer, student, lecture, db):
    scan(student, lecture)
    post(lecturer, lecture, "approve", approve_mismatch=True)
    before = state(lecturer, lecture)["student_count"]
    db.add(models.User(email="late@example.com", name="Joined Later", role="student"))
    db.flush()
    db.add(models.StudentCourse(course_id=COURSE, student_email="late@example.com"))
    db.commit()
    assert state(lecturer, lecture)["student_count"] == before


def test_a_summer_lecture_keeps_its_hour_in_a_file_of_the_winter(lecturer, student, lecture, db):
    """One clock for the whole file moved the lectures before the change of the clock by an hour."""
    scan(student, lecture)
    post(lecturer, lecture, "close", approve_mismatch=True)
    row = db.get(models.Session, lecture)
    dates = []
    for month in (7, 12):
        row.started_at = datetime(2026, month, 5, 15, 0)
        db.commit()
        sheet = openpyxl.load_workbook(io.BytesIO(course_file(lecturer, utc_offset=120, time_zone="Asia/Jerusalem").content))["Lectures"]
        dates.append([cells[1] for cells in sheet.values])
    assert dates == [["Date (Israel time)", "2026-07-05 18:00:00"], ["Date (Israel time)", "2026-12-05 17:00:00"]]
