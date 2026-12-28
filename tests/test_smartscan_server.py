"""SmartScan on the server: what test_count.py does not already check. Gemini is always replaced."""
import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from PIL import Image

from backend.classroom import count
from backend.core import models
from backend.core.database import SessionLocal
from test_count import error_code, gemini, state, token_of, upload  # noqa: F401  (gemini is a fixture)


def still(shade):
    """A full camera frame as the browser sends it. Each one is a different picture."""
    output = BytesIO()
    Image.new("RGB", (1920, 1080), (shade, shade, shade)).save(output, "JPEG", quality=90)
    return output.getvalue()


def send(client, lecture, stills, token=None):
    files = [("files", (f"smartscan-{i + 1}.jpg", content, "image/jpeg")) for i, content in enumerate(stills)]
    return client.post(f"/api/sessions/{lecture}/photos", files=files, data={"consent": "true"},
                       headers={"X-Photo-Token": token} if token else {})


@pytest.mark.parametrize("phone", [False, True])
def test_three_stills_are_one_question_and_never_a_sum(app, lecturer, lecture, gemini, phone):  # noqa: F811
    gemini.reply = '{"counts":[31,28,30]}'
    token = token_of(lecturer, lecture) if phone else None
    answer = send(app if phone else lecturer, lecture, [still(40), still(120), still(200)], token)
    assert answer.json() == {"counts": [31, 28, 30], "median": 30, "min": 28, "max": 31, "disagree": False}
    (prompt, *photos), = gemini.calls  # one call with three pictures
    assert len(photos) == 3 and len({photo["inline_data"]["data"] for photo in photos}) == 3
    assert "do not add" in prompt["text"]


def test_one_still_has_nothing_to_agree_with(lecturer, lecture, gemini):  # noqa: F811
    gemini.reply = '{"counts":[24]}'
    assert send(lecturer, lecture, [still(90)]).json() == {"counts": [24], "median": 24, "min": 24, "max": 24, "disagree": None}


def test_the_estimate_changes_no_attendance_and_approves_nothing(lecturer, lecture, gemini, db):  # noqa: F811
    db.add(models.AttendanceRecord(session_id=lecture, student_email="student@example.com", student_name="Noa"))
    db.commit()
    lecturer.post(f"/api/sessions/{lecture}/headcount", json={"people": 7})
    before = state(lecturer, lecture)
    gemini.reply = '{"counts":[40,41,42]}'
    assert send(lecturer, lecture, [still(40), still(120), still(200)]).status_code == 200
    after = state(lecturer, lecture)
    assert after["photo"]["median"] == 41
    same = [key for key in before if key != "photo"]
    assert {key: after[key] for key in same} == {key: before[key] for key in same}
    assert after["headcount"] == 7 and after["checked_in_count"] == 1 and after["attendance_approved"] is False


def test_a_fourth_still_is_refused_before_gemini(app, lecturer, lecture, gemini):  # noqa: F811
    token = token_of(lecturer, lecture)
    assert send(app, lecture, [still(shade) for shade in (40, 90, 140, 190)], token).status_code == 400
    after = state(lecturer, lecture)
    assert gemini.calls == [] and after["photo"] is None and after["qr_enabled"] is True


def test_the_wrong_person_sends_nothing(lecturer, student, other_lecturer, lecture, gemini):  # noqa: F811
    assert send(student, lecture, [still(90)]).status_code == 403
    assert send(other_lecturer, lecture, [still(90)]).status_code in (403, 404)
    assert gemini.calls == [] and state(lecturer, lecture)["photo"] is None


@pytest.mark.parametrize("action", ["approve", "close", "reset-attendance"])
def test_a_scan_that_outlives_its_link_is_refused(app, lecturer, lecture, gemini, action):  # noqa: F811
    """The phone opened the camera while the link was good, and sends after the lecturer finished."""
    token = token_of(lecturer, lecture)
    assert send(app, lecture, [still(90)], token).status_code == 200
    lecturer.post(f"/api/sessions/{lecture}/{action}", json={"approve_mismatch": True})
    assert error_code(send(app, lecture, [still(120)], token)) == (403, "PHOTO_LINK_INVALID")
    assert len(gemini.calls) == 1


def test_photos_of_an_old_round_do_not_close_the_new_check_in(lecturer, lecture, gemini, monkeypatch):  # noqa: F811
    """The attendance starts again while the photos are still on their way to the server."""
    from backend.homework import uploads
    read_form = uploads.read_form

    async def slow(*args):
        form = await read_form(*args)
        with SessionLocal() as db:
            db.get(models.Session, lecture).restart_attendance()
            db.commit()
        return form
    monkeypatch.setattr(uploads, "read_form", slow)
    assert error_code(send(lecturer, lecture, [still(90)])) == (409, "RESTARTED")
    after = state(lecturer, lecture)
    assert gemini.calls == [] and after["photo"] is None and after["qr_enabled"] is True


def test_an_answer_for_the_phone_after_a_restart_is_dropped(app, lecturer, lecture, gemini):  # noqa: F811
    token = token_of(lecturer, lecture)

    def restarted():
        assert lecturer.post(f"/api/sessions/{lecture}/reset-attendance", json={}).status_code == 200
        return '{"counts":[31,28,30]}'
    gemini.reply = restarted
    assert error_code(send(app, lecture, [still(40), still(120), still(200)], token)) == (409, "RESTARTED")
    after = state(lecturer, lecture)
    assert after["photo"] is None and after["qr_enabled"] is True


def test_a_late_answer_does_not_cover_a_newer_one(lecturer, lecture, monkeypatch, gemini):  # noqa: F811
    """The first request was cancelled on the page, but it had already reached the server."""
    first_is_in, second_is_saved = threading.Event(), threading.Event()

    def ask(photos):
        if len(photos) == 1:
            first_is_in.set()
            assert second_is_saved.wait(20)
            return [11]
        return [30, 30]
    monkeypatch.setattr(count, "ask_gemini", ask)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(send, lecturer, lecture, [still(90)])
        assert first_is_in.wait(20)
        assert send(lecturer, lecture, [still(90), still(150)]).status_code == 200
        second_is_saved.set()
        assert error_code(first.result(30)) == (409, "REPLACED")
    assert state(lecturer, lecture)["photo"]["counts"] == [30, 30]


def test_photos_that_the_page_kept_from_an_old_round_are_refused(lecturer, lecture, gemini):  # noqa: F811
    lecturer.post(f"/api/sessions/{lecture}/reset-attendance", json={})
    files = [("files", ("smartscan-1.jpg", still(90), "image/jpeg"))]
    url = f"/api/sessions/{lecture}/photos"
    assert error_code(lecturer.post(url, files=files, data={"consent": "true", "round": "1"})) == (409, "RESTARTED")
    assert gemini.calls == [] and state(lecturer, lecture)["qr_enabled"] is True
    assert lecturer.post(url, files=files, data={"consent": "true", "round": "2"}).status_code in (200, 502)


def test_two_sends_at_once_never_mix(app, lecturer, lecture, monkeypatch, gemini):  # noqa: F811
    """The laptop and the phone together: two whole estimates, and the saved one is one of them."""
    both = threading.Barrier(2, timeout=20)

    def ask(photos):
        both.wait()  # both requests are inside Gemini at the same moment
        return [10] if len(photos) == 1 else [31, 28, 30]
    monkeypatch.setattr(count, "ask_gemini", ask)
    token = token_of(lecturer, lecture)
    with ThreadPoolExecutor(2) as pool:
        one = pool.submit(send, lecturer, lecture, [still(90)])
        three = pool.submit(send, app, lecture, [still(40), still(120), still(200)], token)
        answers = [one.result(30), three.result(30)]
    done = [answer.json()["counts"] for answer in answers if answer.status_code == 200]
    assert done and all(counts in ([10], [31, 28, 30]) for counts in done)
    assert all(error_code(answer) == (409, "REPLACED") for answer in answers if answer.status_code != 200)
    assert state(lecturer, lecture)["photo"]["counts"] in done


@pytest.mark.parametrize("value,shown", [(None, True), ("", True), ("1", True), ("0", False)])
def test_health_says_whether_the_scan_is_on(app, monkeypatch, value, shown):
    if value is None:
        monkeypatch.delenv("SMARTSCAN", raising=False)
    else:
        monkeypatch.setenv("SMARTSCAN", value)
    assert app.get("/api/health").json()["smartscan"] is shown


def test_the_old_photo_steps_work_when_the_scan_is_off(lecturer, lecture, gemini, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SMARTSCAN", "0")
    assert upload(lecturer, lecture).status_code == 200
