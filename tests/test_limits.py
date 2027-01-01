"""Findings of the independent security review: each test failed before its fix."""
import io
import logging
import time
import zipfile

from backend.homework import review
from backend.app import PrivateLog
import pytest
from backend.services import uploads
from conftest import COURSE, STUDENT


def docx(xml: str) -> bytes:
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    return file.getvalue()


def test_docx_text_and_a_tiny_bomb():
    text = uploads._docx(io.BytesIO(docx(
        '<w:p><w:r><w:t>a &lt; b</w:t></w:r><w:tab/><w:t xml:space="preserve"> שלום</w:t></w:p><w:p><w:t>end</w:t></w:p>')))
    assert text == "a < b\t שלום\nend\n"
    started = time.perf_counter()
    for bomb in ("<w:p/>" * 2_000_000, "<w:p></w:p>" * 1_000_000, "<w:t " * 2_000_000):
        uploads._docx(io.BytesIO(docx(bomb)))
    assert time.perf_counter() - started < 5


@pytest.mark.parametrize("path", ["/api/auth/request-otp", "/api/sessions/1/slides", "/api/courses/join"])
def test_large_body_is_refused_before_sign_in(app, path):
    json_type = {"content-type": "application/json"}
    for body in (b"x" * 3_000_000, (b"x" * 100_000 for _ in range(30))):  # with and without a declared length
        answer = app.post(path, content=body, headers=json_type)
        assert answer.status_code in (401, 413) and len(answer.content) < 500


def test_errors_do_not_repeat_the_input(app):
    answer = app.post("/api/auth/verify-otp", json={"email": "a@b.example", "code": "my-secret"})
    assert answer.status_code == 422 and "my-secret" not in answer.text


def test_huge_numbers_are_a_normal_error(lecturer, lecture):
    assert lecturer.get(f"/api/sessions/{10 ** 20}/status").status_code == 422
    assert lecturer.post(f"/api/sessions/{lecture}/forum", json={"message": "x", "slide": 10 ** 30}).status_code in (400, 422)


def test_removed_student_gets_no_more_course_content(lecturer, student, lecture):
    question = student.post(f"/api/sessions/{lecture}/forum", json={"message": "Why?"}).json()["id"]
    assert lecturer.delete(f"/api/courses/{COURSE}/students/{STUDENT}").status_code == 200
    lecturer.post(f"/api/forum/{question}/replies", json={"message": "Exam answer"})
    assert "Exam answer" not in student.get("/api/notifications").text


def test_redaction_is_fast():
    started = time.perf_counter()
    assert review.redact("a" * 45_000 + " dana@example.com", ["Dana Levi"]).endswith("[email]")
    assert time.perf_counter() - started < 1


def test_access_log_has_no_private_words():
    record = logging.LogRecord("uvicorn.access", 20, "", 0, "%s %s %s %s %s",
                               ("1.1.1.1", "GET", "/api/courses/A/students/dana%40example.com?q=my+worry", "1.1", 200), None)
    PrivateLog().filter(record)
    assert "dana" not in record.getMessage() and "worry" not in record.getMessage()
    assert "/api/courses/A/students/[email]" in record.getMessage()


def test_a_full_name_is_hidden_in_every_form_it_is_written():
    names = ["נועם אלון", "Dana Levi", "Dan"]
    for text, hidden in [("שייך לנועם אלון.", "שייך ל[student]."), ("אלון נועם", "[student]"), ("ושנועם-אלון", "וש[student]"),
                         ("hw1_dana_levi.py", "hw1_[student].py"), ("DanaLevi2", "[student]2"), ("Levi, Dana", "[student]")]:
        assert review.redact(text, names) == hidden
    for other in ("dan_count = danger", "danalevine", "נועם אלונים", "Dana and Levi"):  # words of the work itself
        assert review.redact(other, names) == other
