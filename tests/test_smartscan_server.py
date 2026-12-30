"""The photo of the guided camera on the server: what test_count.py does not already check. Gemini is always replaced."""
import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from PIL import Image

from backend.classroom import count
from backend.core import models
from backend.core.database import SessionLocal
from test_count import error_code, gemini, heads, state, token_of, upload  # noqa: F401  (gemini is a fixture)


def still(shade):
    """A full camera frame as the browser sends it. Each one is a different picture."""
    output = BytesIO()
    Image.new("RGB", (1920, 1080), (shade, shade, shade)).save(output, "JPEG", quality=90)
    return output.getvalue()


def send(client, lecture, picture, token=None):
    return client.post(f"/api/sessions/{lecture}/photos", files={"files": ("class.jpg", picture, "image/jpeg")}, data={"consent": "true"},
                       headers={"X-Photo-Token": token} if token else {})


@pytest.mark.parametrize("phone", [False, True])
def test_one_photo_is_one_question(app, lecturer, lecture, gemini, phone):  # noqa: F811
    gemini.reply = heads(31)
    token = token_of(lecturer, lecture) if phone else None
    assert send(app if phone else lecturer, lecture, still(40), token).json()["people"] == 31
    (photo, prompt), = gemini.calls
    assert "inline_data" in photo and "text" in prompt


def test_the_estimate_changes_no_attendance_and_approves_nothing(lecturer, lecture, gemini, db):  # noqa: F811
    db.add(models.AttendanceRecord(session_id=lecture, student_email="student@example.com", student_name="Noa"))
    db.commit()
    lecturer.post(f"/api/sessions/{lecture}/headcount", json={"people": 7})
    before = state(lecturer, lecture)
    gemini.reply = heads(41)
    assert send(lecturer, lecture, still(40)).status_code == 200
    after = state(lecturer, lecture)
    assert after["photo"]["people"] == 41
    same = [key for key in before if key != "photo"]
    assert {key: after[key] for key in same} == {key: before[key] for key in same}
    assert after["headcount"] == 7 and after["checked_in_count"] == 1 and after["attendance_approved"] is False


def test_the_wrong_person_sends_nothing(lecturer, student, other_lecturer, lecture, gemini):  # noqa: F811
    assert send(student, lecture, still(90)).status_code == 403
    assert send(other_lecturer, lecture, still(90)).status_code in (403, 404)
    assert gemini.calls == [] and state(lecturer, lecture)["photo"] is None


@pytest.mark.parametrize("action", ["approve", "close", "reset-attendance"])
def test_a_scan_that_outlives_its_link_is_refused(app, lecturer, lecture, gemini, action):  # noqa: F811
    """The phone opened the camera while the link was good, and sends after the lecturer finished."""
    token = token_of(lecturer, lecture)
    assert send(app, lecture, still(90), token).status_code == 200
    lecturer.post(f"/api/sessions/{lecture}/{action}", json={"approve_mismatch": True})
    assert error_code(send(app, lecture, still(120), token)) == (403, "PHOTO_LINK_INVALID")
    assert len(gemini.calls) == 1


def test_photos_of_an_old_round_do_not_close_the_new_check_in(lecturer, lecture, gemini, monkeypatch):  # noqa: F811
    """The attendance starts again while the photos are still on their way to the server."""
    from backend.services import uploads
    read_form = uploads.read_form

    async def slow(*args):
        form = await read_form(*args)
        with SessionLocal() as db:
            db.get(models.Session, lecture).restart_attendance()
            db.commit()
        return form
    monkeypatch.setattr(uploads, "read_form", slow)
    assert error_code(send(lecturer, lecture, still(90))) == (409, "RESTARTED")
    after = state(lecturer, lecture)
    assert gemini.calls == [] and after["photo"] is None and after["qr_enabled"] is True


def test_an_answer_for_the_phone_after_a_restart_is_dropped(app, lecturer, lecture, gemini):  # noqa: F811
    token = token_of(lecturer, lecture)

    def restarted():
        assert lecturer.post(f"/api/sessions/{lecture}/reset-attendance", json={}).status_code == 200
        return heads(31)
    gemini.reply = restarted
    assert error_code(send(app, lecture, still(40), token)) == (409, "RESTARTED")
    after = state(lecturer, lecture)
    assert after["photo"] is None and after["qr_enabled"] is True


def test_a_late_answer_does_not_cover_a_newer_one(lecturer, lecture, monkeypatch, gemini):  # noqa: F811
    """The first request was cancelled on the page, but it had already reached the server."""
    first_is_in, second_is_saved = threading.Event(), threading.Event()

    asked = []

    def ask(photo):
        asked.append(photo)
        if len(asked) == 1:
            first_is_in.set()
            assert second_is_saved.wait(20)
            return [[5, 5]]
        return [[5, 5], [50, 50]]
    monkeypatch.setattr(count, "ask_gemini", ask)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(send, lecturer, lecture, still(90))
        assert first_is_in.wait(20)
        assert send(lecturer, lecture, still(150)).status_code == 200
        second_is_saved.set()
        assert error_code(first.result(30)) == (409, "REPLACED")
    assert state(lecturer, lecture)["photo"]["people"] == 2


def test_photos_that_the_page_kept_from_an_old_round_are_refused(lecturer, lecture, gemini):  # noqa: F811
    lecturer.post(f"/api/sessions/{lecture}/reset-attendance", json={})
    files = [("files", ("class.jpg", still(90), "image/jpeg"))]
    url = f"/api/sessions/{lecture}/photos"
    assert error_code(lecturer.post(url, files=files, data={"consent": "true", "round": "1"})) == (409, "RESTARTED")
    assert gemini.calls == [] and state(lecturer, lecture)["qr_enabled"] is True
    assert lecturer.post(url, files=files, data={"consent": "true", "round": "2"}).status_code == 200


@pytest.mark.parametrize("value,shown", [(None, True), ("", True), ("1", True), ("0", False)])
def test_health_says_whether_the_scan_is_on(app, monkeypatch, value, shown):
    if value is None:
        monkeypatch.delenv("SMARTSCAN", raising=False)
    else:
        monkeypatch.setenv("SMARTSCAN", value)
    assert app.get("/api/health").json()["smartscan"] is shown


def test_a_photo_file_works_when_the_guided_camera_is_off(lecturer, lecture, gemini, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SMARTSCAN", "0")
    assert upload(lecturer, lecture).status_code == 200
