"""The optional photo estimate. Gemini is always replaced; these tests say nothing about its accuracy."""
import base64
from io import BytesIO

import pytest
from PIL import Image

from backend.classroom import count
from backend.services import pictures
from backend.core import models
from backend.services import ai

CONSENT = {"consent": "true"}


def photo(size=(1800, 200), kind="JPEG", **options):
    output = BytesIO()
    Image.new("RGB", size, "white").save(output, kind, **options)
    return output.getvalue()


def upload(client, lecture, photos=1, data=CONSENT, content=None, **options):
    files = [("files", ("class.jpg", photo() if content is None else content, "image/jpeg"))] * photos
    return client.post(f"/api/sessions/{lecture}/photos", files=files, data=data, **options)


def error_code(response):
    return response.status_code, response.json()["detail"]["code"]


def state(lecturer, lecture):
    return lecturer.get(f"/api/sessions/{lecture}/live-state").json()


def token_of(lecturer, lecture):
    path = lecturer.get(f"/api/sessions/{lecture}/photo-link").json()["path"]
    start, token = path.split("&t=")
    assert start == f"/mobile-photo#s={lecture}"
    return token


@pytest.fixture
def gemini(monkeypatch):
    """gemini.reply is the next answer, or a function that builds it; gemini.calls records the requests."""
    class Gemini:
        reply, calls = '{"counts":[20]}', []

        def generate(self, parts, json_mode=False, timeout=90, config=None):
            self.calls.append(parts)
            return self.reply() if callable(self.reply) else self.reply
    fake = Gemini()
    fake.calls = []
    monkeypatch.setattr(ai, "ready", lambda: True)
    monkeypatch.setattr(ai, "generate", fake.generate)
    return fake


def test_counts_are_never_added_and_never_become_the_headcount(lecturer, lecture, gemini):
    gemini.reply = '{"counts":[19,12,18]}'
    expected = {"counts": [19, 12, 18], "median": 18, "min": 12, "max": 19, "disagree": True}
    assert upload(lecturer, lecture, 3).json() == expected
    after = state(lecturer, lecture)
    assert after["photo"].pop("counted_at").endswith("Z")
    assert after["photo"] == expected
    assert after["headcount"] is None and after["crosscheck"]["status"] == "no_count"
    assert after["qr_enabled"] is False and after["checked_in_count"] == 0


def test_estimate_does_not_replace_a_headcount(lecturer, lecture, gemini):
    lecturer.post(f"/api/sessions/{lecture}/headcount", json={"people": 7})
    assert upload(lecturer, lecture).status_code == 200
    assert state(lecturer, lecture)["headcount"] == 7


def test_two_photos_and_an_empty_room(lecturer, lecture, gemini):
    gemini.reply = '{"counts":[18,19]}'
    assert upload(lecturer, lecture, 2).json()["median"] == 18.5
    gemini.reply = '{"counts":[0]}'
    assert upload(lecturer, lecture).json() == {"counts": [0], "median": 0, "min": 0, "max": 0, "disagree": None}
    assert state(lecturer, lecture)["photo"]["counts"] == [0]


@pytest.mark.parametrize("counts,disagree", [
    ([30], None), ([30, 31], False), ([20, 40], True),
    ([3, 5], False), ([3, 6], True),               # small room: 2 people of difference are allowed
    ([97, 100, 112], False), ([96, 100, 112], True)])  # large room: 15% of the median
def test_photos_that_disagree(lecturer, lecture, gemini, counts, disagree):
    gemini.reply = f'{{"counts":{counts}}}'
    assert upload(lecturer, lecture, len(counts)).json()["disagree"] is disagree
    assert state(lecturer, lecture)["photo"]["disagree"] is disagree


def test_photos_are_shrunk_turned_and_stripped(lecturer, lecture, gemini):
    exif = Image.Exif()
    exif[270], exif[274] = "PRIVATE_METADATA", 6  # description, and "turn 90 degrees"
    original = photo(exif=exif, comment=b"PRIVATE_COMMENT")
    assert b"PRIVATE_METADATA" in original and b"PRIVATE_COMMENT" in original
    assert upload(lecturer, lecture, content=original).status_code == 200
    (prompt, part), = gemini.calls
    assert "do not add" in prompt["text"]
    sent = base64.b64decode(part["inline_data"]["data"])
    assert b"PRIVATE" not in sent
    with Image.open(BytesIO(sent)) as image:
        assert image.height == 1600 and image.width < 200 and not image.getexif()


@pytest.mark.parametrize("kind", ["PNG", "WEBP", "MPO"])  # MPO: the JPEG with a preview that many phones save
def test_other_photo_formats(lecturer, lecture, gemini, kind):
    options = {"save_all": True, "append_images": [Image.new("RGB", (40, 30))]} if kind == "MPO" else {}
    assert upload(lecturer, lecture, content=photo(kind=kind, **options)).status_code == 200


@pytest.mark.parametrize("data", [{}, {"consent": "false"}, {"consent": ""}])
def test_consent_is_required(lecturer, lecture, gemini, data):
    assert error_code(upload(lecturer, lecture, data=data)) == (422, "CONSENT_REQUIRED")
    assert gemini.calls == [] and state(lecturer, lecture)["qr_enabled"] is True


def test_input_limits(lecturer, lecture, gemini, monkeypatch):
    assert upload(lecturer, lecture, 0).status_code == 422
    assert upload(lecturer, lecture, 4).status_code == 422
    assert lecturer.post(f"/api/sessions/{lecture}/photos", data={**CONSENT, "files": "text"}).status_code == 422
    assert error_code(upload(lecturer, lecture, content=b"not a photo")) == (422, "PHOTO_INVALID")
    assert error_code(upload(lecturer, lecture, content=photo(kind="GIF"))) == (422, "PHOTO_INVALID")
    assert error_code(upload(lecturer, lecture, content=b"")) == (413, "PHOTO_SIZE")
    monkeypatch.setattr(pictures, "MAX_PIXELS", 1000)
    assert upload(lecturer, lecture).status_code == 422
    monkeypatch.setattr(pictures, "MAX_BYTES", 100)
    assert error_code(upload(lecturer, lecture)) == (413, "PHOTO_SIZE")
    assert gemini.calls == [] and state(lecturer, lecture)["qr_enabled"] is True


def test_without_a_key_nothing_is_invented(lecturer, lecture):
    assert error_code(upload(lecturer, lecture)) == (503, "AI_NOT_CONFIGURED")
    after = state(lecturer, lecture)
    assert after["photo"] is None and after["qr_enabled"] is True


@pytest.mark.parametrize("reply", ['{"counts":[true]}', '{"counts":[1,2]}', '{"counts":[-1]}', '{"counts":[1001]}',
                                   '{"counts":[2.5]}', '{"counts":3}', '{"people":3}', "[3]", "bad"])
def test_unusable_answer_is_refused(lecturer, lecture, gemini, reply):
    gemini.reply = reply
    assert error_code(upload(lecturer, lecture)) == (502, "AI_INVALID")
    assert state(lecturer, lecture)["photo"] is None


def test_gemini_failure(lecturer, lecture, gemini):
    def fail():
        raise ai.GeminiError("quota")
    gemini.reply = fail
    assert error_code(upload(lecturer, lecture)) == (503, "AI_FAILED")
    assert state(lecturer, lecture)["photo"] is None


def test_no_write_transaction_while_gemini_works(lecturer, lecture, gemini, db):
    def reply():
        db.connection().exec_driver_sql("PRAGMA busy_timeout=0")
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")  # fails at once if the request holds the lock
        db.connection().exec_driver_sql("PRAGMA busy_timeout=15000")  # this connection goes back to the pool
        db.rollback()
        return '{"counts":[4]}'
    gemini.reply = reply
    assert upload(lecturer, lecture).status_code == 200


@pytest.mark.parametrize("action,code", [("reset-attendance", "RESTARTED"), ("approve", "APPROVED"),
                                         ("close", "ENDED")])
def test_result_of_an_old_round_is_dropped(lecturer, lecture, gemini, action, code):
    def reply():
        assert lecturer.post(f"/api/sessions/{lecture}/{action}", json={}).status_code == 200
        return '{"counts":[4]}'
    gemini.reply = reply
    assert error_code(upload(lecturer, lecture)) == (409, code)
    assert state(lecturer, lecture)["photo"] is None


# ---- Phone link ----
def test_phone_link_works_without_signing_in(app, lecturer, lecture, gemini):
    token = token_of(lecturer, lecture)
    assert token == token_of(lecturer, lecture)
    assert upload(app, lecture).status_code == 401
    for wrong in ("wrong", ""):
        assert error_code(upload(app, lecture, headers={"X-Photo-Token": wrong})) == (403, "PHOTO_LINK_INVALID")
    assert upload(app, lecture, headers={"X-Photo-Token": token}).status_code == 200
    assert app.get(f"/api/sessions/{lecture}/live-state").status_code == 401  # the token opens nothing else


def test_phone_link_belongs_to_one_lecture(app, lecturer, lecture, gemini):
    token = token_of(lecturer, lecture)
    course = lecturer.post("/api/courses", json={"title": "Second"}).json()["course_id"]
    second = lecturer.post("/api/sessions/start", json={"course_id": course}).json()["session_id"]
    assert upload(app, second, headers={"X-Photo-Token": token}).status_code == 403
    assert upload(app, 9999, headers={"X-Photo-Token": token}).status_code == 403


@pytest.mark.parametrize("action,code", [("approve", "APPROVED"), ("close", "ENDED")])
def test_phone_link_dies_with_the_round(app, lecturer, lecture, gemini, db, action, code):
    token = token_of(lecturer, lecture)
    lecturer.post(f"/api/sessions/{lecture}/{action}", json={})
    assert db.get(models.Session, lecture).photo_token is None
    assert upload(app, lecture, headers={"X-Photo-Token": token}).status_code == 403
    assert error_code(lecturer.get(f"/api/sessions/{lecture}/photo-link")) == (409, code)
    assert error_code(upload(lecturer, lecture)) == (409, code)


def test_restart_after_approval_makes_a_new_link(app, lecturer, lecture, gemini):
    old = token_of(lecturer, lecture)
    lecturer.post(f"/api/sessions/{lecture}/approve", json={})
    lecturer.post(f"/api/sessions/{lecture}/reset-attendance", json={})
    new = token_of(lecturer, lecture)
    assert new != old
    assert upload(app, lecture, headers={"X-Photo-Token": old}).status_code == 403
    assert upload(app, lecture, headers={"X-Photo-Token": new}).status_code == 200
