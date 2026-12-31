"""What happens by itself around a due date: grades come out together, and students get updates by email. No email is sent here."""
from datetime import timedelta

import httpx
import pytest

from conftest import COURSE, LECTURER, STUDENT, STUDENT2
from backend.core import models
from backend.homework import deadlines, email_updates
from backend.homework.due import due_utc
from backend.services import mail


def at(**ahead):
    return f"{models.utcnow() + timedelta(**ahead):%Y-%m-%dT%H:%MZ}"


def create(lecturer, due, title="Ex1"):
    return lecturer.post(f"/api/courses/{COURSE}/assignments", data={"title": title, "description": "Write a stack", "due_date": due}).json()["assignment_id"]


def move(lecturer, assignment, due):
    assert lecturer.patch(f"/api/assignments/{assignment}", data={"title": "Ex1", "description": "Write a stack", "due_date": due}).status_code == 200


def submit(client, assignment, text=b"class Stack: pass"):
    assert client.post(f"/api/assignments/{assignment}/submissions", files={"files": ("stack.py", text)}).status_code == 200


def works(lecturer, assignment):
    return {row["student_email"]: row for row in lecturer.get(f"/api/assignments/{assignment}/submissions").json()}


def grade(lecturer, assignment, email=STUDENT, value=88, **extra):
    row = works(lecturer, assignment)[email]
    answer = lecturer.post(f"/api/submissions/{row['id']}/grade", json={"grade": value, "approved": True, "version": row["version"], **extra})
    assert answer.status_code == 200
    return answer.json()


def mine(client, assignment):
    return client.get(f"/api/assignments/{assignment}/my-submission").json()


def news(client):
    return [note["kind"] for note in client.get("/api/notifications").json()["items"]]


@pytest.fixture
def pass_due(db):
    """The due date of an assignment passes, and a minute later the server looks."""
    def make(assignment):
        db.query(models.Assignment).filter_by(id=assignment).update({"due_date": at(minutes=-2)})
        db.commit()
        deadlines.look()
    return make


@pytest.fixture
def sent(monkeypatch):
    """A mail service that keeps what it was asked to send."""
    messages = []
    monkeypatch.setattr(mail, "ready", lambda: True)
    monkeypatch.setattr(mail, "send", lambda *message: messages.append(message))
    return messages


# ---- Grades ----
def test_a_grade_before_the_due_date_is_hidden_until_it_passes(lecturer, student, student2, pass_due):
    assignment = create(lecturer, at(days=3))
    submit(student, assignment)
    submit(student2, assignment)
    assert grade(lecturer, assignment, feedback="Good work")["held"]
    row = works(lecturer, assignment)[STUDENT]
    assert row["final_grade_approved"] and row["held"] and row["llm_grade"] == "88"
    deadlines.look()  # too early
    seen, listed = mine(student, assignment), student.get("/api/assignments").json()[0]["my_submission"]
    assert (seen["llm_grade"], seen["feedback"], seen["final_grade_approved"]) == (None, None, False)
    assert listed == {"graded": False, "grade": None, "revision": False, "revision_due": None}
    assert "grade_approved" not in news(student)

    pass_due(assignment)
    seen = mine(student, assignment)
    assert (seen["llm_grade"], seen["feedback"], seen["final_grade_approved"]) == ("88", "Good work", True)
    assert news(student).count("grade_approved") == 1
    assert mine(student2, assignment)["llm_grade"] is None and "grade_approved" not in news(student2)  # nobody approved it
    deadlines.look()
    assert news(student).count("grade_approved") == 1


def test_an_earlier_due_date_publishes_and_a_later_one_takes_nothing_back(lecturer, student):
    assignment = create(lecturer, at(days=3))
    submit(student, assignment)
    grade(lecturer, assignment)
    move(lecturer, assignment, at(hours=-1))
    assert mine(student, assignment)["llm_grade"] == "88"
    move(lecturer, assignment, at(days=3))
    assert mine(student, assignment)["llm_grade"] == "88"
    assert not grade(lecturer, assignment, value=90)["held"]  # the student already has a grade: a correction is seen at once
    assert mine(student, assignment)["llm_grade"] == "90"


def test_a_new_version_before_the_due_date_waits_for_a_new_grade(lecturer, student, pass_due):
    assignment = create(lecturer, at(days=3))
    submit(student, assignment)
    grade(lecturer, assignment)
    submit(student, assignment, b"class Better: pass")
    assert mine(student, assignment)["previous"] is None  # the student never saw a grade, so there is none to keep
    row = works(lecturer, assignment)[STUDENT]
    assert not row["final_grade_approved"] and not row["held"]
    pass_due(assignment)
    assert mine(student, assignment)["llm_grade"] is None


def test_a_revision_request_comes_out_with_the_grade(lecturer, student, pass_due):
    assignment = create(lecturer, at(days=3))
    submit(student, assignment)
    grade(lecturer, assignment, revision={"items": ["Add tests"], "due_date": None})
    assert mine(student, assignment)["revision"] is None
    assert works(lecturer, assignment)[STUDENT]["revision"]["items"][0]["text"] == "Add tests"
    pass_due(assignment)
    assert mine(student, assignment)["revision"]["items"][0]["text"] == "Add tests" and "revision_requested" in news(student)


def test_an_approval_can_be_taken_back_and_deleting_leaves_nothing(lecturer, student, db):
    assignment = create(lecturer, at(days=3))
    submit(student, assignment)
    grade(lecturer, assignment)
    grade(lecturer, assignment, approved=False)
    assert db.query(models.HeldGrade).count() == 0
    grade(lecturer, assignment)
    assert lecturer.delete(f"/api/assignments/{assignment}").status_code == 200
    assert db.query(models.HeldGrade).count() == db.query(models.EmailUpdate).count() == 0


def test_the_lecturer_hears_only_when_everyone_submitted(lecturer, student, student2, sign_in, db):
    assignment = create(lecturer, at(days=3))
    others = [email for email, in db.query(models.StudentCourse.student_email).filter_by(course_id=COURSE) if email not in (STUDENT, STUDENT2)]
    for client in (student, *map(sign_in, others)):
        submit(client, assignment)
    submit(student, assignment)
    assert news(lecturer) == []
    submit(student2, assignment)
    submit(student2, assignment)
    assert news(lecturer) == ["all_submitted"]


def test_a_day_without_an_hour_ends_at_midnight_in_israel():
    assert str(due_utc("2027-01-03"))[:16] == "2027-01-03 21:59" and str(due_utc("2027-07-03"))[:16] == "2027-07-03 20:59"


# ---- Emails ----
def to(sent, email):
    return [subject for address, subject, *_ in sent if address == email]


def test_a_new_assignment_and_its_grade_arrive_once(lecturer, student, sent, pass_due):
    assignment = create(lecturer, at(days=3), 'Trees\n<b>"2"</b>')
    deadlines.look()
    deadlines.look()
    assert len(to(sent, STUDENT)) == 1 and to(sent, LECTURER) == []
    _, subject, text, page = sent[0]
    assert "\n" not in subject and "מטלה חדשה" in subject and "New assignment" in text and "<b>" not in page
    submit(student, assignment)
    grade(lecturer, assignment)
    deadlines.look()
    assert len(to(sent, STUDENT)) == 1
    pass_due(assignment)
    grade(lecturer, assignment, value=91)
    deadlines.look()
    assert len(to(sent, STUDENT)) == 2 and "פורסם ציון" in to(sent, STUDENT)[1]
    assert not any("88" in part or "91" in part for message in sent for part in message)  # the grade itself is only on the site


def test_a_reminder_goes_only_to_whoever_did_not_submit(lecturer, student, student2, sent, db):
    assignment = create(lecturer, at(days=3))
    submit(student, assignment)
    deadlines.look()
    sent.clear()
    db.query(models.Assignment).update({"due_date": at(hours=20)})
    db.commit()
    deadlines.look()
    deadlines.look()
    assert to(sent, STUDENT) == [] and len(to(sent, STUDENT2)) == 1 and "תזכורת" in to(sent, STUDENT2)[0]


def test_an_assignment_for_tomorrow_is_one_email_and_a_late_one_is_none(lecturer, student, sent):
    create(lecturer, at(hours=5))
    create(lecturer, at(hours=-5))
    deadlines.look()
    assert len(to(sent, STUDENT)) == 1


def test_a_revision_has_a_reminder_of_its_own(lecturer, student, sent, db):
    assignment = create(lecturer, at(days=-1))
    submit(student, assignment)
    grade(lecturer, assignment, revision={"items": ["Add tests"], "due_date": at(hours=10)})
    deadlines.look()
    assert ["נדרש תיקון" in subject for subject in to(sent, STUDENT)] == [True, False] and "תזכורת" in to(sent, STUDENT)[1]


def test_no_email_after_turning_it_off_leaving_or_to_a_test_address(lecturer, student, student2, sent, db):
    assert student.get("/api/email-updates").json() == {"available": True, "on": True, "has_mailbox": True}
    assert student.post("/api/email-updates", json={"on": False}).json()["on"] is False
    assert not lecturer.get("/api/email-updates").json()["available"]
    db.add(models.StudentCourse(student_email="learner1@test.smartclass.example", course_id=COURSE))
    db.commit()
    create(lecturer, at(days=3))
    db.query(models.StudentCourse).filter_by(student_email=STUDENT2).delete()
    db.commit()
    deadlines.look()
    assert not {STUDENT, STUDENT2, "learner1@test.smartclass.example"} & {message[0] for message in sent}
    assert student.post("/api/email-updates", json={"on": True}).json()["on"] is True


def test_without_a_mail_service_nothing_waits(lecturer, student, db, monkeypatch):
    create(lecturer, at(days=3))
    deadlines.look()
    assert {state for state, in db.query(models.EmailUpdate.state)} == {"skipped"}


def test_updates_leave_half_of_the_daily_emails_for_sign_in_codes(lecturer, sent, monkeypatch, db):
    monkeypatch.setenv("EMAIL_DAILY_LIMIT", "4")
    create(lecturer, at(days=3))
    create(lecturer, at(days=4), "Ex2")
    for _ in range(3):
        deadlines.look()
    assert len(sent) == 2 and db.query(models.EmailUpdate).filter_by(state="waiting").count() > 0


def test_a_failing_mail_service_is_tried_three_times(lecturer, sent, monkeypatch, db):
    tries = []

    def fail(*message):
        tries.append(message[0])
        raise httpx.ConnectError("down")
    monkeypatch.setattr(mail, "send", fail)
    create(lecturer, at(days=3))
    students = db.query(models.StudentCourse).filter_by(course_id=COURSE).count()
    for _ in range(3 * students + 2):
        deadlines.look()
    assert len(tries) == 3 * students and {state for state, in db.query(models.EmailUpdate.state)} == {"failed"}


def test_what_the_mail_service_receives(monkeypatch):
    calls = []
    monkeypatch.setenv("BREVO_API_KEY", "key")
    monkeypatch.setenv("EMAIL_FROM", "SmartClass <noreply@example.com>")
    monkeypatch.setattr(mail.httpx, "post", lambda url, **request: calls.append(request["json"]) or httpx.Response(201, request=httpx.Request("POST", url)))
    mail.send(STUDENT, "Subject", "text", "<p>text</p>")
    mail.send(STUDENT, "Subject", "text")
    mail.send_code(STUDENT, "12345678")
    assert calls[0]["htmlContent"] == "<p>text</p>" and calls[0]["to"] == [{"email": STUDENT}]
    assert "htmlContent" not in calls[1]
    for words in (calls[2]["textContent"], calls[2]["htmlContent"]):  # in both languages
        assert "12345678" in words and "קוד הכניסה שלכם" in words and "It is valid for 5 minutes" in words


def test_names_in_two_languages_keep_their_order_in_an_email(lecturer, db):
    made = db.get(models.Assignment, create(lecturer, at(days=3), title="מטלה 3: <Lists>"))
    update = models.EmailUpdate(assignment=made, email=STUDENT, kind="new_assignment")
    _, text, page = email_updates.write(update, made.due_date)
    assert page.count("<bdi>מטלה 3: &lt;Lists&gt;</bdi>") == 2 and '"מטלה 3: <Lists>"' in text and "<bdi>" not in text


# ---- Reading the file without downloading it ----
def test_the_file_of_an_assignment_opens_in_the_browser(lecturer, student):
    for name, content, opens in (("HW2.pdf", b"%PDF-1.4 words", True), ("brief.html", b"<script>1</script>", True), ("brief.zip", b"PK", False)):
        made = lecturer.post(f"/api/courses/{COURSE}/assignments", files={"file": (name, content)},
                             data={"title": "Ex", "description": "x", "due_date": at(days=3)}).json()["assignment_id"]
        assert student.get(f"/api/assignments/{made}").json()["reference_can_view"] is opens
        shown = student.get(f"/api/assignments/{made}/reference", params={"view": True})
        assert shown.headers["content-disposition"].startswith("inline" if opens else "attachment")
        assert "html" not in shown.headers["content-type"]
        assert student.get(f"/api/assignments/{made}/reference").headers["content-disposition"].startswith("attachment")
