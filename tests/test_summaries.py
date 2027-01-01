"""Recording summaries: permissions, honest errors, background job and the lecturer's own text."""
import pytest

from backend.core import models
from backend.learning import recording, summaries, summary_job
from backend.services import ai

LINK = "https://youtu.be/abcdefghijk"


@pytest.fixture
def waited():
    """The seconds that a job waited for Google, without really waiting."""
    return []


@pytest.fixture(autouse=True)
def clean_jobs(monkeypatch, waited):
    summary_job.SummaryJob.newest.clear()
    monkeypatch.setattr(summary_job.time, "sleep", waited.append)
    yield
    summary_job.SummaryJob.newest.clear()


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
    assert summary_job.SummaryJob.newest[lecture].state == "error"


# ---- the three steps: transcript, summary, check

@pytest.fixture
def steps(monkeypatch):
    """What Gemini answers in each step. A list is one answer for each part, and an error is raised. The questions are in steps.asked."""
    class Steps:
        transcript, summary, checked, cut, asked = "[00:01] A stack is last in, first out.", "Draft about stacks", "Checked summary about stacks", [], []

        def answer(self, parts, finish=None, **options):
            text = parts[-1]["text"]
            if text.startswith(recording.FACTS):
                self.pieces.append(text)
                return self.facts
            step = "transcript" if text.startswith(recording.TRANSCRIBE) else "checked" if text.startswith(recording.CHECK) else "summary"
            self.asked.append((step, text, {**options, "video": "file_data" in parts[0]}))
            reply = getattr(self, step)
            reply = (reply.pop(0) if len(reply) > 1 else reply[0]) if isinstance(reply, list) else reply
            if isinstance(reply, Exception):
                raise reply
            if finish is not None:
                finish["cut"] = bool(self.cut and self.cut.pop(0))
            return reply
    fake = Steps()
    fake.cut, fake.asked, fake.pieces, fake.facts = [], [], [], "NONE"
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
    monkeypatch.setattr(summary_job.media, "slide_texts", lambda number: ["Stacks", "", "Queues"])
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


# ---- headings, language and the limits of Google

def test_the_headings_are_ours_and_in_the_language_of_the_lecture():
    """The instructions once came out as a heading: "In short: two to four sentences on the main idea"."""
    text = "## SHORT\nמחסנית היא מבנה נתונים.\n\n## LECTURE: \n### מחסנית [00:10]\nהסבר\n## **EXAMPLES**\n\n## ANNOUNCEMENTS\nתרגיל ביום ראשון"
    assert recording.with_headings(text) == ("## בקצרה\nמחסנית היא מבנה נתונים.\n\n## מהלך ההרצאה\n### מחסנית [00:10]\nהסבר\n"
                                             "## הודעות\nתרגיל ביום ראשון")
    assert recording.with_headings("## SHORT: A stack.\n## LECTURE\nMore") == "## In short\nA stack.\n## The lecture\nMore"
    assert recording.with_headings("No marks at all") == "No marks at all"


@pytest.mark.parametrize("text, language", [("היום נלמד על Stack ועל Queue", "Hebrew"), ("Today: stacks", ""), ("Сегодня стек", "Russian"),
                                            ("מחסנית\n```\nclass Stack: def push(self, item): self.items.append(item)\n```", "Hebrew"), ("", "")])
def test_the_language_of_a_text(text, language):
    assert recording.language_of(text) == language


def test_a_summary_in_another_language_is_written_again(lecturer, lecture, jobs, monkeypatch, steps):
    """A Hebrew lecture once got an English summary."""
    steps.transcript, steps.summary, steps.checked = "[00:01] מחסנית היא מבנה נתונים", ["A stack is a structure", "מחסנית היא מבנה"], "A stack is a structure again"
    assert run(lecturer, lecture, jobs, monkeypatch, steps) == "מחסנית היא מבנה"  # a check that changes the language is not used
    assert [step for step, *_ in steps.asked] == ["transcript", "summary", "summary", "checked"]
    assert "write everything in Hebrew" in steps.asked[1][1]


def test_a_full_quota_waits_and_goes_on_from_the_transcript_alone(lecturer, lecture, jobs, monkeypatch, steps, waited):
    """A lecture of 67 minutes once lost its summary, because Google limits what is sent in a minute."""
    steps.summary = [ai.GeminiError("quota", 429), "Draft about stacks"]
    assert run(lecturer, lecture, jobs, monkeypatch, steps) == "Checked summary about stacks"
    assert [options["video"] for step, _, options in steps.asked if step == "summary"] == [True, False] and waited == [65]


def test_a_transcript_without_its_end_does_not_replace_the_recording(monkeypatch, steps):
    steps.summary = [ai.GeminiError("busy", 503), "Draft"]
    monkeypatch.setattr(ai, "generate", steps.answer)
    recording.write({"file_data": {}}, "A stack", [], wait=lambda seconds: None, complete=False)
    assert [options["video"] for *_, options in steps.asked] == [True, True]


def test_other_errors_do_not_wait(monkeypatch, steps, waited):
    steps.summary = ai.GeminiError("bad key", 403)
    monkeypatch.setattr(ai, "generate", steps.answer)
    with pytest.raises(ai.GeminiError):
        recording.write({"file_data": {}}, "A stack", [], waited.append)
    assert not waited and len(steps.asked) == 1


def test_a_failed_summary_is_written_later_from_the_saved_transcript(lecturer, student, other_lecturer, lecture, jobs, monkeypatch, steps):
    url = f"/api/sessions/{lecture}/summarize-transcript"
    assert lecturer.post(url).status_code == 400  # no transcript yet
    steps.summary = ai.GeminiError("quota", 429)
    monkeypatch.setattr(ai, "generate", steps.answer)
    start(lecturer, lecture)
    jobs.pop()()
    assert "transcript was saved" in lecturer.get(f"/api/sessions/{lecture}/summary-job").json()["error"]
    assert [client.post(url).status_code for client in (student, other_lecturer)] == [403, 403] and not jobs
    steps.asked.clear()
    steps.summary = "Draft about stacks"
    assert lecturer.post(url).status_code == 200 and lecturer.post(url).status_code == 409
    jobs.pop()()
    assert summary(lecturer, lecture) == "Checked summary about stacks"
    assert [(step, options["video"]) for step, _, options in steps.asked] == [("summary", False), ("checked", False)]


def test_code_that_nobody_said_is_removed():
    """Without the recording, the model once added famous examples that were not in the lecture."""
    far = "[00:01] We call append on the items list. " + "[05:00] Other things about design. " * 100 + "And return the result."
    text = ("## EXAMPLES\n- **Famous example**:\n  ```python\n  items = list(range(9))\n  result = sorted(items)\n  return result\n  ```\n"
            "- **Append**:\n```python\nitems.append(1)\n```\n- **From a slide**:\n```python\nprint(sorted(names))\n```\nThe end")
    kept = recording.without_unsaid_code(text, far, ["print(sorted(names))"])
    assert "Famous" not in kept and "range" not in kept and "**Append**" in kept and "items.append(1)" in kept and "sorted(names)" in kept and "The end" in kept


@pytest.mark.parametrize("first, removed", [(None, False), (ai.GeminiError("quota", 429), True)])
def test_code_is_looked_for_only_when_the_recording_was_not_seen(lecturer, lecture, jobs, monkeypatch, steps, first, removed):
    """What the lecturer only showed is in the recording and not in the transcript."""
    code = "Stacks\n```\nqueue.popleft()\n```\nMore about stacks"
    steps.summary, steps.checked = [first, code] if first else code, code
    assert ("popleft" not in run(lecturer, lecture, jobs, monkeypatch, steps)) is removed


def test_a_long_lecture_is_read_in_pieces_so_that_no_fact_is_lost(lecturer, lecture, jobs, monkeypatch, steps):
    """In 67 minutes the summary once lost the rules of the course and the points in the exam."""
    steps.transcript, steps.facts = "\n".join(f"[{n}:00] " + "A stack is last in, first out. " * 20 for n in range(60)), "- One question, 15 points [10:00]"
    run(lecturer, lecture, jobs, monkeypatch, steps)
    assert len(steps.pieces) == 3 and "[0:00]" in steps.pieces[0] and "[59:00]" in steps.pieces[-1]
    assert all(text.count("One question, 15 points") == 3 for step, text, _ in steps.asked if step != "transcript")


def test_a_short_lecture_needs_no_pieces(lecturer, lecture, jobs, monkeypatch, steps):
    run(lecturer, lecture, jobs, monkeypatch, steps)
    assert not steps.pieces and "FACTS OF THIS LECTURE" not in steps.asked[1][1]


def test_one_very_long_paragraph_is_one_piece(steps, monkeypatch):
    monkeypatch.setattr(ai, "generate", steps.answer)
    recording.facts("word " * recording.PIECE)
    assert len(steps.pieces) == 1 and "word" in steps.pieces[0]
