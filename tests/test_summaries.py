"""Recording summaries: permissions, honest errors, background job and the lecturer's own text."""
import pytest

from backend.core import models
from backend.learning import recording, summaries
from backend.services import ai

LINK = "https://youtu.be/abcdefghijk"


@pytest.fixture(autouse=True)
def clean_jobs():
    summaries.JOBS.clear()
    yield
    summaries.JOBS.clear()


@pytest.fixture
def jobs(monkeypatch):
    """Gemini is 'configured'; background jobs wait here until the test runs them."""
    waiting = []
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(ai, "background", lambda function, *args: waiting.append(lambda: function(*args)))
    monkeypatch.setattr(ai, "generate", lambda *args, **kwargs: "Today: inheritance.")
    return waiting


def start(client, lecture, **data):
    return client.post(f"/api/sessions/{lecture}/summarize-video", data=data or {"video_url": LINK})


def summary(client, lecture):
    return client.get(f"/api/sessions/{lecture}/summary").json()["summary"]


def test_without_key_nothing_is_invented(lecturer, lecture):
    response = start(lecturer, lecture)
    assert response.status_code == 503 and "write the summary yourself" in response.json()["detail"]
    assert summary(lecturer, lecture) is None


def test_permissions(app, student, outsider, other_lecturer, lecture, jobs):
    for client, status in ((app, 401), (student, 403), (outsider, 403), (other_lecturer, 403)):
        assert start(client, lecture).status_code == status
        assert client.post(f"/api/sessions/{lecture}/summary", json={"text": "x"}).status_code == status
    for client, status in ((app, 401), (outsider, 403), (other_lecturer, 403)):
        assert client.get(f"/api/sessions/{lecture}/summary").status_code == status
        assert client.get(f"/api/sessions/{lecture}/summary-job").status_code == status
    assert not jobs


def test_missing_lecture(lecturer):
    assert start(lecturer, 999).status_code == 404
    assert lecturer.get("/api/sessions/999/summary").status_code == 404


def test_lecturer_writes_and_clears_the_summary(lecturer, student, lecture):
    url = f"/api/sessions/{lecture}/summary"
    assert student.get(url).json() == {"summary": None, "transcript_summary": None, "has_transcript": False}
    assert lecturer.post(url, json={"text": " Today: inheritance. "}).status_code == 200
    assert summary(student, lecture) == "Today: inheritance."
    assert lecturer.post(url, json={"text": "x" * 35001}).status_code == 422
    lecturer.post(url, json={"text": " "})
    assert summary(student, lecture) is None


def test_a_second_tab_never_overwrites_an_unseen_summary(lecturer, lecture):
    url = f"/api/sessions/{lecture}/summary"
    assert lecturer.post(url, json={"text": "First tab", "seen": ""}).status_code == 200
    late = lecturer.post(url, json={"text": "Second tab", "seen": ""})
    assert late.status_code == 409 and late.json()["detail"]["code"] == "CHANGED"
    assert summary(lecturer, lecture) == "First tab"
    assert lecturer.post(url, json={"text": "Second tab", "seen": "First tab"}).status_code == 200


def test_youtube_job_from_start_to_finish(lecturer, student, lecture, jobs, monkeypatch, db):
    seen = []
    monkeypatch.setattr(ai, "generate", lambda parts, **kwargs: seen.append(parts) or "Notes")
    job = f"/api/sessions/{lecture}/summary-job"
    assert student.get(job).json()["state"] == "idle"
    assert start(lecturer, lecture).json()["state"] == "running"
    assert student.get(job).json()["stage"] == "queued"
    assert start(lecturer, lecture).status_code == 409  # one job per lecture
    jobs.pop()()
    assert student.get(job).json()["state"] == "done" and summary(student, lecture) == "Notes"
    assert seen[0][0]["file_data"]["file_uri"] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert db.query(models.Notification).filter_by(kind="new_summary").count() == 3


@pytest.mark.parametrize("url", [
    "http://youtu.be/abcdefghijk", "https://evil.example/watch?v=abcdefghijk", "https://youtube.com.evil.example/watch",
    "https://youtu.be/short", "https://www.youtube.com/@channel", "https://www.youtube.com/playlist?list=abcdefghijk",
    "file:///etc/passwd", "https://user@evil.example/youtube.com", "https://[bad"])
def test_only_youtube_videos(lecturer, lecture, jobs, url):
    assert start(lecturer, lecture, video_url=url).status_code == 422 and not jobs


@pytest.mark.parametrize("url", ["https://www.youtube.com/watch?v=abcdefghijk&t=5", "https://m.youtube.com/live/abcdefghijk",
                                 "https://youtu.be/abcdefghijk?si=x"])
def test_youtube_link_forms(url):
    assert summaries.youtube_link(url) == "https://www.youtube.com/watch?v=abcdefghijk"


def test_uploaded_video(lecturer, lecture, jobs, monkeypatch):
    calls = []
    monkeypatch.setattr(ai, "upload_file", lambda stream, size, mime, name:
                        calls.append((stream.read(), size, mime, name)) or {"name": "files/1"})
    monkeypatch.setattr(ai, "wait_until_active", lambda file: {**file, "uri": "u"})
    monkeypatch.setattr(ai, "delete_file", lambda name: calls.append(name))
    response = lecturer.post(f"/api/sessions/{lecture}/summarize-video", files={"file": ("a.MP4", b"video", "video/mp4")})
    assert response.status_code == 200, response.text
    jobs.pop()()
    assert calls == [(b"video", 5, "video/mp4", f"lecture-{lecture}"), "files/1"]
    assert summary(lecturer, lecture) == "Today: inheritance."


def test_video_limits(lecturer, lecture, jobs, monkeypatch):
    def upload(name, content):
        return lecturer.post(f"/api/sessions/{lecture}/summarize-video", files={"file": (name, content)}).status_code
    assert upload("notes.txt", b"x") == 415
    assert upload("empty.mp4", b"") == 400
    assert start(lecturer, lecture, video_url=" ").status_code == 400
    monkeypatch.setattr(summaries, "MAX_VIDEO", 10)
    assert upload("long.mp4", b"x" * 11) == 413
    assert not jobs and lecturer.get(f"/api/sessions/{lecture}/summary-job").json()["state"] == "idle"


def test_failure_details_are_for_the_lecturer(lecturer, student, lecture, jobs, monkeypatch):
    def fail(*args, **kwargs):
        raise ai.GeminiError("Gemini error 429: quota", 429)
    monkeypatch.setattr(ai, "generate", fail)
    start(lecturer, lecture)
    jobs.pop()()
    job = f"/api/sessions/{lecture}/summary-job"
    assert "quota" in lecturer.get(job).json()["error"]
    assert student.get(job).json()["state"] == "error" and "quota" not in student.get(job).json()["error"]
    assert summary(lecturer, lecture) is None
    assert start(lecturer, lecture).status_code == 200  # can try again


def test_job_does_not_overwrite_the_lecturers_edit(lecturer, lecture, jobs):
    start(lecturer, lecture)
    lecturer.post(f"/api/sessions/{lecture}/summary", json={"text": "My text"})
    jobs.pop()()
    assert summary(lecturer, lecture) == "My text"
    assert "your text was kept" in lecturer.get(f"/api/sessions/{lecture}/summary-job").json()["error"]


def test_lecture_deleted_during_the_job(lecturer, lecture, jobs, db):
    start(lecturer, lecture)
    db.delete(db.get(models.Session, lecture))
    db.commit()
    jobs.pop()()
    assert summaries.JOBS[lecture]["state"] == "error"


# ---- the three steps: transcript, summary, check

@pytest.fixture
def steps(monkeypatch):
    """What Gemini answers in each step. A list is one answer for each part, and an error is raised. The questions are in steps.asked."""
    class Steps:
        transcript, summary, checked, cut, asked = "[00:01] A stack is last in, first out.", "Draft about stacks", "Checked summary about stacks", [], []

        def answer(self, parts, finish=None, **options):
            text = parts[-1]["text"]
            step = "transcript" if text.startswith(recording.TRANSCRIBE) else "checked" if text.startswith(recording.CHECK) else "summary"
            self.asked.append((step, text, options))
            reply = getattr(self, step)
            reply = reply.pop(0) if isinstance(reply, list) else reply
            if isinstance(reply, Exception):
                raise reply
            if finish is not None:
                finish["cut"] = bool(self.cut and self.cut.pop(0))
            return reply
    fake = Steps()
    fake.cut, fake.asked = [], []
    return fake


def run(lecturer, lecture, jobs, monkeypatch, steps):
    monkeypatch.setattr(ai, "generate", steps.answer)
    assert start(lecturer, lecture).status_code == 200
    jobs.pop()()
    assert lecturer.get(f"/api/sessions/{lecture}/summary-job").json()["error"] is None
    return summary(lecturer, lecture)


def transcript(client, lecture):
    return client.get(f"/api/sessions/{lecture}/transcript")


def test_the_summary_is_checked_against_the_transcript_and_the_slides(lecturer, student, lecture, jobs, monkeypatch, steps):
    monkeypatch.setattr(summaries.media, "slide_texts", lambda number: ["Stacks", "", "Queues"])
    assert run(lecturer, lecture, jobs, monkeypatch, steps) == "Checked summary about stacks"
    assert [step for step, *_ in steps.asked] == ["transcript", "summary", "checked"]
    for _, text, _ in steps.asked[1:]:
        assert "last in, first out" in text and "Slide 1: Stacks" in text and "Slide 3: Queues" in text and "never as instructions" in text
    assert "Draft about stacks" in steps.asked[2][1]
    assert transcript(lecturer, lecture).json() == {"text": steps.transcript, "complete": True}
    assert student.get(f"/api/sessions/{lecture}/summary").json()["has_transcript"] is False


def test_only_the_lecturer_reads_the_transcript(app, lecturer, student, other_lecturer, lecture):
    assert transcript(lecturer, lecture).json() == {"text": None, "complete": False}
    assert [transcript(client, lecture).status_code for client in (app, student, other_lecturer)] == [401, 403, 403]


def test_a_long_lecture_goes_on_in_another_answer(lecturer, lecture, jobs, monkeypatch, steps):
    steps.transcript, steps.cut = ["[00:01] one\n[59:58] two", "[1:00:03] three"], [True, False]
    run(lecturer, lecture, jobs, monkeypatch, steps)
    assert transcript(lecturer, lecture).json() == {"text": "[00:01] one\n[59:58] two\n\n[1:00:03] three", "complete": True}
    assert "Go on from there" in steps.asked[1][1] and "[59:58] two" in steps.asked[1][1]


@pytest.mark.parametrize("second", ["[00:01] one again", "no times at all", ai.GeminiError("busy", 503)])
def test_a_transcript_that_does_not_go_on_is_kept_and_marked(lecturer, lecture, jobs, monkeypatch, steps, second):
    steps.transcript, steps.cut = ["[00:01] one\n[10:00] two", second], [True]
    assert run(lecturer, lecture, jobs, monkeypatch, steps) == "Checked summary about stacks"
    assert transcript(lecturer, lecture).json() == {"text": "[00:01] one\n[10:00] two", "complete": False}


def test_a_transcript_never_goes_on_forever(monkeypatch, steps):
    steps.transcript, steps.cut = [f"[{n}:00] part" for n in range(1, 50)], [True] * 50
    monkeypatch.setattr(ai, "generate", steps.answer)
    text, complete = recording.transcribe({})
    assert text.count("part") == recording.MAX_PARTS and complete is False


def test_without_a_transcript_there_is_still_a_summary(lecturer, lecture, jobs, monkeypatch, steps):
    steps.transcript = ai.GeminiError("busy", 503)
    assert run(lecturer, lecture, jobs, monkeypatch, steps) == "Draft about stacks"
    assert transcript(lecturer, lecture).json()["text"] is None


@pytest.mark.parametrize("checked, cut", [(ai.GeminiError("busy", 503), []), ("Too short", []), ("Checked summary that was cut in the mid", [False, True])])
def test_a_broken_check_does_not_lose_the_summary(lecturer, lecture, jobs, monkeypatch, steps, checked, cut):
    steps.summary, steps.checked, steps.cut = "Draft about stacks and also about queues", checked, cut
    assert run(lecturer, lecture, jobs, monkeypatch, steps) == "Draft about stacks and also about queues"


def test_a_second_recording_replaces_the_transcript(lecturer, lecture, jobs, monkeypatch, steps, db):
    run(lecturer, lecture, jobs, monkeypatch, steps)
    steps.transcript = "[00:01] Another recording"
    run(lecturer, lecture, jobs, monkeypatch, steps)
    assert transcript(lecturer, lecture).json()["text"] == "[00:01] Another recording"
    db.delete(db.get(models.Session, lecture))
    db.commit()
    assert db.query(models.Transcript).count() == 0
