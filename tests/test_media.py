"""Deck rendering and the Zoom client. Zoom answers come from a mock transport."""
import hmac
import io
import json
import time
import zipfile
from pathlib import Path

import httpx
import pypdfium2 as pdf
import pytest
from fastapi import HTTPException

from backend.classroom import media
from backend.core import config, models
from conftest import COURSE

DECK = (config.EXAMPLES / "demo.pdf").read_bytes()


# ---- Decks ----
def test_real_pdf_and_failed_upload():
    assert media.save_deck(901, "deck.PDF", DECK) == 3
    for number in (1, 2, 3):
        assert (media.folder(901) / f"{number}.png").read_bytes().startswith(b"\x89PNG")
    assert "push puts an item on top" in media.slide_texts(901)[0]
    for name, data, status in (("a.pdf", b"broken", 422), ("a.exe", DECK, 415), ("", DECK, 415),
                               ("a.pdf", b"x" * (media.MAX_DECK + 1), 413)):
        with pytest.raises(HTTPException) as error:
            media.save_deck(902, name, data)
        assert error.value.status_code == status
    assert not media.folder(902).exists() and media.slide_texts(902) == []
    media.remove(901)
    assert not media.folder(901).exists()
    assert not [path for path in media.folder(901).parent.iterdir() if path.name.startswith("tmp")]


def pptx(name="ppt/presentation.xml", content=b"<xml/>"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, content)
    return stream.getvalue()


def test_pptx(monkeypatch):
    monkeypatch.delenv("SOFFICE", raising=False)
    monkeypatch.setattr(media.shutil, "which", lambda _: None)
    with pytest.raises(HTTPException) as error:
        media.save_deck(903, "deck.pptx", pptx())
    assert error.value.status_code == 503 and "LibreOffice" in error.value.detail["message"]

    def convert(command, **options):
        assert options["timeout"] == 60 and command[0] == "soffice"
        (Path(command[-1]).parent / "slides.pdf").write_bytes(DECK)
    monkeypatch.setenv("SOFFICE", "soffice")
    monkeypatch.setattr(media.subprocess, "run", convert)
    assert media.save_deck(903, "deck.pptx", pptx()) == 3
    media.remove(903)
    monkeypatch.setattr(media, "MAX_UNZIPPED", 1000)
    for bad in (b"not a zip", pptx("other.xml"), pptx(content=b"0" * 5000)):
        with pytest.raises(HTTPException) as error:
            media.save_deck(903, "deck.pptx", bad)
        assert error.value.status_code == 422


# ---- Zoom ----
@pytest.fixture
def zoom(monkeypatch):
    """zoom(handler) sends every Zoom request to the handler."""
    for name in ("ACCOUNT_ID", "CLIENT_ID", "CLIENT_SECRET", "HOST", "WEBHOOK_SECRET"):
        monkeypatch.setenv("ZOOM_" + name, "test")

    def install(handler):
        transport = httpx.MockTransport(handler)

        def post(url, **options):
            auth, timeout = options.pop("auth", None), options.pop("timeout")
            with httpx.Client(transport=transport, auth=auth, timeout=timeout) as client:
                return client.post(url, **options)

        def stream(method, url, follow_redirects, timeout, **options):
            return httpx.Client(transport=transport, follow_redirects=follow_redirects,
                                timeout=timeout).stream(method, url, **options)
        monkeypatch.setattr(media.httpx, "post", post)
        monkeypatch.setattr(media.httpx, "stream", stream)
    return install


def test_zoom_addresses():
    for good in ("https://zoom.us/j/1", "https://us02web.zoom.us/j/1"):
        assert media.is_zoom_url(good)
    for bad in ("http://zoom.us/j/1", "https://evilzoom.us/", "https://zoom.us.evil.com/", "https://zoom.us@evil.com/",
                "https://evil.com\\.zoom.us/", "https://evil.com/zoom.us", "https://[", "", None, 5):
        assert not media.is_zoom_url(bad), bad


def test_create_meeting(zoom):
    join = "https://us02web.zoom.us/j/123"

    def answer(request):
        if request.url.path == "/oauth/token":
            return httpx.Response(200, json={"access_token": "token"})
        assert request.url.host == "api.zoom.us" and request.headers["authorization"] == "Bearer token"
        return httpx.Response(201, json={"id": 123, "join_url": join})
    zoom(answer)
    assert media.create_meeting("Trees") == ("123", join)
    join = "https://evil.example/j/123"
    with pytest.raises(HTTPException) as error:
        media.create_meeting("Trees")
    assert error.value.status_code == 502
    zoom(lambda request: httpx.Response(401))
    with pytest.raises(HTTPException) as error:
        media.create_meeting("Trees")
    assert error.value.status_code == 502


def test_transcript_token_never_leaves_zoom(zoom):
    asked = []

    def answer(request):
        asked.append(request.url.host)
        assert request.url.host.endswith("zoom.us") and request.headers["authorization"] == "Bearer secret"
        if request.url.path == "/file":
            return httpx.Response(200, text="WEBVTT\n\n1\n00:00 --> 00:02\nNoa Student: Hello class.")
        target = {"/moved": "https://files.zoom.us/file", "/loop": "/loop"}.get(request.url.path,
                                                                             "https://evil.example/steal")
        return httpx.Response(302, headers={"location": target})
    zoom(answer)
    assert media.transcript_text(media.download_transcript("https://zoom.us/moved", "secret")) == "Hello class."
    for bad in ("https://zoom.us/bad", "https://zoom.us/loop", "https://evil.example/file"):
        with pytest.raises(ValueError):
            media.download_transcript(bad, "secret")
    assert "evil.example" not in asked


def test_transcript_limits(zoom, monkeypatch):
    monkeypatch.setattr(media, "MAX_TRANSCRIPT", 10)
    zoom(lambda request: httpx.Response(200, text="WEBVTT" + "x" * 100))
    with pytest.raises(ValueError):
        media.download_transcript("https://zoom.us/file", "secret")
    with pytest.raises(ValueError):
        media.transcript_text("<html>")


def send(client, event, secret=b"test", age=0):
    stamp = str(int(time.time()) - age)
    body = event if isinstance(event, bytes) else json.dumps(event).encode()
    mac = hmac.new(secret, f"v0:{stamp}:".encode() + body, "sha256").hexdigest()
    return client.post("/api/zoom/webhook", content=body,
                       headers={"x-zm-request-timestamp": stamp, "x-zm-signature": "v0=" + mac})


def test_webhook_signature_and_replay(app, zoom, monkeypatch):
    event = {"event": "endpoint.url_validation", "payload": {"plainToken": "abc"}}
    assert send(app, event).json()["encryptedToken"] == hmac.new(b"test", b"abc", "sha256").hexdigest()
    assert send(app, event, b"wrong").status_code == 401
    assert send(app, event, age=600).status_code == send(app, event, age=-600).status_code == 401
    assert app.post("/api/zoom/webhook", json=event).status_code == 401
    for bad in (b"{", b"[]", b'{"event":"endpoint.url_validation"}'):
        assert send(app, bad).status_code == 400
    monkeypatch.setattr(media, "MAX_WEBHOOK", 10)
    assert send(app, event).status_code == 413
    monkeypatch.delenv("ZOOM_WEBHOOK_SECRET")
    assert send(app, event, b"").status_code == 401


def test_transcript_event_is_idempotent(app, zoom, db):
    lecture = models.Session(course_id=COURSE, zoom_meeting_id="123")
    other = models.Session(course_id=COURSE)
    db.add_all([lecture, other])
    db.commit()
    answers = iter(["WEBVTT\n\n00:00 --> 00:02\nA queue is first in first out.", "WEBVTT\n\nChanged later."])
    calls = []

    def answer(request):
        calls.append(str(request.url))
        return httpx.Response(200, text=next(answers))
    zoom(answer)

    def event(account="test"):
        return {"event": "recording.transcript_completed", "download_token": "token",
                "payload": {"account_id": account, "object": {"id": 123, "recording_files": [
                    {"file_type": "MP4", "download_url": "https://zoom.us/video"},
                    {"file_type": "TRANSCRIPT", "download_url": "https://evil.example/file"},
                    {"file_type": "TRANSCRIPT", "download_url": "https://zoom.us/file"}]}}}
    assert send(app, event("another")).status_code == 200 and not calls
    for _ in range(3):
        assert send(app, event()).json() == {"ok": True}
    assert calls == ["https://zoom.us/file"]
    # Two deliveries that overlap may both download, but the first saved text stays.
    media.save_transcript(lecture.id, "https://zoom.us/file", "token")
    db.expire_all()
    assert lecture.transcript_summary == "A queue is first in first out."
    assert other.transcript_summary is None


def test_slide_title_is_the_biggest_line():
    """demo.pdf starts every slide with a small running header; a plan topic needs the real title."""
    with pdf.PdfDocument(config.EXAMPLES / "demo.pdf") as deck:
        assert media.slide_title(deck[2].get_textpage()) == "What if the stack is empty?"


def one_page(*lines: tuple) -> bytes:
    """A PDF of one slide. A line: the size of its letters, its place from the left and from the bottom, its words."""
    words = "\n".join(f"BT /F {size} Tf {left} {bottom} Td ({text}) Tj ET" for size, left, bottom, text in lines)
    return f"""%PDF-1.4
1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj
2 0 obj <</Type/Pages/Kids[3 0 R]/Count 1>> endobj
3 0 obj <</Type/Page/Parent 2 0 R/MediaBox[0 0 720 540]/Contents 4 0 R/Resources<</Font<</F 5 0 R>>>>>> endobj
4 0 obj <</Length {len(words)}>> stream
{words}
endstream endobj
5 0 obj <</Type/Font/Subtype/Type1/BaseFont/Helvetica>> endobj
trailer <</Root 1 0 R>>""".encode()


@pytest.mark.parametrize("lines, title", [
    ([(12, 60, 510, "Course 101"), (44, 60, 440, "Exceptions: how they"), (44, 60, 387, "propagate on the stack"), (32, 60, 330, "A body line")],
     "Exceptions: how they propagate on the stack"),
    ([(44, 60, 440, "sum on no xs"), (36, 60, 390, "But (a body) Line")], "sum on no xs"),  # the size of the font, and not of the letters in it
    ([(28, 60, 400 - 34 * number, f"Line {number}") for number in range(6)], "Line 0"),  # a slide that is all text
])
def test_a_title_of_two_lines_is_read_whole(lines, title):
    with pdf.PdfDocument(one_page(*lines)) as deck:
        assert media.slide_title(deck[0].get_textpage()) == title
