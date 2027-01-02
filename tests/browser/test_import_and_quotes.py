"""The Excel import, the quotes of a review, and the summary with its transcript, on the real page. GitHub and Gemini are not asked."""
import io
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import openpyxl
import pytest

from .conftest import COURSE, open_lecture, sideways

SUMMARY = """## In short
A stack is **last in, first out**. <script>bad()</script>

## The lecture
### Push and pop [12:30]
> **Stack**: a list that is used only at its end.

- `push` adds at the end
- pop removes the last one

| Action | Cost |
|---|---|
| push | O(1) |

```
items = []
items.append(1)
```"""


def table():
    book, output = openpyxl.Workbook(), io.BytesIO()
    book.active.append(["student@example.com", "https://github.com/noa/stack"])
    book.save(output)
    return {"name": "class.xlsx", "mimeType": "application/octet-stream", "buffer": output.getvalue()}


def change(server, sql, *values):
    with closing(sqlite3.connect(Path(server.data, "demo", "smartclass.db"))) as db, db:
        db.execute(sql, values)


@pytest.fixture
def homework(people, api):
    """The page of an assignment, for the lecturer, and its number."""
    def make(hebrew=False, **options):
        page = people("lecturer@example.com", hebrew=hebrew, **options)
        answer = page.request.post(f"{page.url.split('/#')[0].rstrip('/')}/api/courses/{COURSE}/assignments",
                                   multipart={"title": "Stacks", "description": "Write a stack", "due_date": "2026-12-01"})
        number = answer.json()["assignment_id"]
        return page, number
    return make


def open_homework(page, number):
    page.evaluate("id => openAssignmentView(id, 'Stacks')", number)
    page.wait_for_selector("#import-button:visible")


@pytest.mark.parametrize("hebrew, phone", [(False, False), (True, True)], ids=["en", "he-phone"])
def test_import_from_the_button_to_the_answer_of_every_line(homework, hebrew, phone):
    page, number = homework(hebrew=hebrew, phone=phone)
    steps = [{"state": "running", "rows": [{"line": 2, "who": "Noa Student", "link": "noa/stack", "state": "downloading", "message": ""},
                                           {"line": 3, "who": "Somebody", "link": "x/y", "state": "failed", "message": "No student of this course was found in this line"}]}]
    steps.append({"state": "done", "rows": [{**steps[0]["rows"][0], "state": "saved"}, steps[0]["rows"][1]]})
    sent, lost = [], []

    def answer(route):
        if route.request.method == "POST":
            sent.append(route.request.post_data_buffer)
            return route.fulfill(json=steps[0])
        if sent and not lost:  # the internet is gone for a moment, and the page asks again
            return lost.append(route.abort())
        route.fulfill(json=steps[1] if sent else {"state": "idle", "rows": []})
    page.route("**/api/assignments/*/import", answer)
    open_homework(page, number)
    assert page.is_hidden("#import-result")
    page.set_input_files("#import-file", table())
    page.wait_for_selector("#import-result li")
    assert page.is_disabled("#import-button") and b"class.xlsx" in sent[0]
    title = "נוספו 1 מתוך 2" if hebrew else "Added 1 of 2"
    page.wait_for_selector(f"#import-result .import-title:has-text('{title}')")
    first, second = page.locator("#import-result li").all_inner_texts()
    assert "Somebody" in first and ("לא נמצא בשורה" if hebrew else "No student of this course") in first  # the problem comes first
    assert "Noa Student" in second and "noa/stack" in second and not page.is_disabled("#import-button")
    assert sideways(page) <= 0


def test_a_refused_file_says_why(homework):
    page, number = homework()
    open_homework(page, number)
    page.set_input_files("#import-file", {"name": "a.xlsx", "mimeType": "x/y", "buffer": b"not excel"})
    page.wait_for_selector("#app-toast:has-text('could not be read')")
    assert not page.is_disabled("#import-button") and page.is_hidden("#import-result")


def test_the_points_show_the_words_they_stand_on(homework, people, server):
    page, number = homework()
    student = people("student@example.com")
    assert student.request.post(f"{server.url}/api/assignments/{number}/submissions", multipart={
        "files": {"name": "a.py", "mimeType": "text/plain", "buffer": b"def push(): <b>x</b>"}}).ok
    review = {"score": 70, "review": "Good", "strengths": [], "improvements": [], "criteria": [
        {"name": "Push", "score": 40, "max_score": 60, "notes": "works", "evidence": ["def push(): <b>x</b>"], "unproved": False},
        {"name": "Tests", "score": 30, "max_score": 40, "notes": "few", "evidence": [], "unproved": True}]}
    change(server, "UPDATE submissions SET llm_review = ?, llm_grade = '70', ai_status = 'reviewed'", json.dumps(review))
    open_homework(page, number)
    assert page.locator(".evidence").all_inner_texts() == ["def push(): <b>x</b>"]  # shown as text, never as a tag
    assert page.locator(".evidence-missing").count() == 1 and "40/60" in page.inner_text(".my-criteria")
    change(server, "UPDATE submissions SET final_grade_approved = 1")
    student.evaluate("id => openAssignmentView(id, 'Stacks')", number)
    student.wait_for_selector(".evidence")
    assert student.locator(".evidence-missing").count() == 0  # a doubt about the AI is for the lecturer


def test_the_lecturer_sees_what_to_doubt_in_a_review(homework, people, server):
    page, number = homework()
    student = people("student@example.com")
    assert student.request.post(f"{server.url}/api/assignments/{number}/submissions", multipart={
        "files": {"name": "a.py", "mimeType": "text/plain", "buffer": b"def push(): pass"}}).ok
    points = [{"name": "Push", "score": 20, "max_score": 100, "notes": "n", "evidence": [], "unproved": False, "corrected": True}]
    second = {"score": 84, "review": "The kinder one", "criteria": points, "model": "model-b"}
    review = {"score": 40, "review": "Good", "strengths": [], "improvements": [], "criteria": points, "model": "model-a", "instead": "Gemini error 429", "not_run": True,
              "far": True, "second": second, "solution": "Question 1: <b>42</b>"}
    change(server, "UPDATE submissions SET llm_review = ?, llm_grade = '40', ai_status = 'reviewed'", json.dumps(review))
    open_homework(page, number)
    doubts = page.inner_text(".review-doubts")
    assert "The code was not run" in doubts and "far apart: 40 and 84" in doubts and "model-a, model-b" in doubts
    assert page.locator(".evidence-missing:visible").count() == 1 and "The kinder one" not in doubts
    for part in page.locator(".review-more > summary").all():
        part.click()
    opened = page.inner_text(".review-doubts")
    assert "The kinder one" in opened and "Gemini error 429" in opened and "Question 1: <b>42</b>" in opened  # shown as text, never as a tag
    assert sideways(page) <= 0
    change(server, "UPDATE submissions SET final_grade_approved = 1")
    student.evaluate("id => openAssignmentView(id, 'Stacks')", number)
    student.wait_for_selector(".my-criteria")
    assert student.locator(".review-doubts, .evidence-missing").count() == 0


@pytest.mark.parametrize("prefix, told", [("import", True), ("import-second", False)])
def test_the_student_is_told_only_when_the_lecturer_was_first(homework, people, server, prefix, told):
    """The import is written into the database, because GitHub is not asked here."""
    page, number = homework()
    student = people("student@example.com", hebrew=True)
    assert student.request.post(f"{server.url}/api/assignments/{number}/submissions", multipart={
        "files": {"name": "a.py", "mimeType": "text/plain", "buffer": b"first = 1"}}).ok
    with closing(sqlite3.connect(Path(server.data, "demo", "smartclass.db"))) as db:
        stored, = db.execute("SELECT stored_path FROM submissions").fetchone()
    folder = Path(server.data, "demo", "uploads")
    (folder / stored).rename(folder / f"{prefix}-abc.py")
    change(server, "UPDATE submissions SET stored_path = ?, filename = 'github.com/noa/stack'", f"{prefix}-abc.py")
    student.evaluate("id => openAssignmentView(id, 'Stacks')", number)
    student.wait_for_selector(".my-waiting")
    words = "המרצה כבר הגיש עבורכם"
    assert student.locator(f".lecturer-first:has-text('{words}')").count() == int(told)
    student.click("#open-submit-popup")
    student.set_input_files("#student-file-upload", {"name": "b.py", "mimeType": "text/plain", "buffer": b"second = 2"})
    student.click("#submit-assignment-button")
    student.wait_for_selector(f"#app-toast:has-text('{words if told else 'הוגש'}')")
    assert sideways(student) <= 0


def test_a_designed_summary_and_the_transcript_for_the_lecturer(people, server, classroom, api):
    page = classroom.lecturer
    api(page, "POST", f"/api/sessions/{classroom.id}/summary", {"text": SUMMARY})
    change(server, "INSERT INTO transcripts (session_id, text, complete, written_at) VALUES (?, ?, 0, '2026-12-01 10:00:00')",
           classroom.id, "[00:05] Hello.\n[12:30] A stack is <i>last in</i>.")
    student = people("student@example.com")
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    for who in (page, student):
        open_lecture(who, classroom.id)
        who.wait_for_selector("#tab-summary:visible")
        who.evaluate("setSessionTab('summary')")
        body = who.locator("#ai-summary-text")
        body.locator("h5").wait_for()
        assert [body.locator(tag).count() for tag in ("h4", "h5", "blockquote", "li", "table tr", "pre", "script")] == [2, 1, 1, 2, 2, 1, 0]
        assert body.locator("time").inner_text() == "12:30" and "<script>bad()" in body.inner_text()
        assert body.locator("pre").inner_text() == "items = []\nitems.append(1)"
    assert student.is_hidden("#lecture-transcript")
    page.click("#lecture-transcript summary")
    page.wait_for_selector("#transcript-text p")
    assert page.locator("#transcript-text time").all_inner_texts() == ["00:05", "12:30"]
    assert "<i>last in</i>" in page.inner_text("#transcript-text") and page.is_visible("#transcript-partial")


def test_a_server_that_started_again_says_so(homework, classroom, api):
    """The import and the summary run in the memory of the server, so an update of the site stops them."""
    page, number = homework()
    row = {"line": 2, "who": "Noa Student", "link": "noa/stack", "state": "waiting", "message": ""}
    steps = [{"state": "running", "rows": [row]}, {"state": "idle", "rows": []}]
    open_homework(page, number)
    page.route("**/api/assignments/*/import", lambda route: route.fulfill(json=steps.pop(0) if steps else {"state": "idle", "rows": []}))
    page.set_input_files("#import-file", table())
    page.get_by_text("Import the same file again").wait_for()
    assert not page.is_disabled("#import-button") and page.is_hidden("#import-result")
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    jobs = [{"state": "running", "stage": "transcribing", "error": None, "stage_elapsed": 1, "elapsed": 1}]
    page.route("**/summary-job", lambda route: route.fulfill(json=jobs.pop() if jobs else {"state": "idle"}))
    open_lecture(page, classroom.id)
    page.evaluate("setSessionTab('summary')")
    page.locator("#video-summary-progress", has_text="in the middle of the summary. Start it again").wait_for(state="attached")  # hidden: no key here
    assert not page.is_disabled("#summarize-video-button")


def test_what_the_ai_writes_is_shown_without_its_marks(homework, people, server):
    """Gemini writes light Markdown. A Hebrew line that starts with code is read from the right, and nothing in the text becomes a tag."""
    page, number = homework()
    student = people("student@example.com", phone=True)
    assert student.request.post(f"{server.url}/api/assignments/{number}/submissions", multipart={
        "files": {"name": "a_very_long_name_of_a_source_file_of_the_first_homework.py", "mimeType": "text/plain", "buffer": b"def push(): pass"}}).ok
    review = {"score": 90, "review": "### סיכום\n`push` עובדת.\n1. **בדיקות:** <i>חסרות</i>\n```python\nraise NotImplementedError('a long line of code has more letters than the Hebrew')\n```", "strengths": ["`pop` בודקת רשימה ריקה"], "improvements": [],
              "criteria": [{"name": "Push", "score": 90, "max_score": 100, "notes": "`push` **עובדת**", "evidence": ["**kwargs and **more"], "unproved": False}]}
    change(server, "UPDATE submissions SET llm_review = ?, llm_grade = '90', ai_status = 'reviewed'", json.dumps(review))
    page.set_viewport_size({"width": 390, "height": 800})
    open_homework(page, number)
    change(server, "UPDATE submissions SET final_grade_approved = 1")
    student.evaluate("id => openAssignmentView(id, 'Stacks')", number)
    for who, words in ((page, ".sub-review"), (student, ".my-review-text"), (page, ".feedback-item .ai-words")):
        text = who.locator(words)
        text.wait_for()
        assert "**" not in text.inner_text() and "###" not in text.inner_text() and "`" not in text.inner_text() and "<i>חסרות</i>" in text.inner_text()
        assert text.locator("h4").count() == 1 and text.locator("ol > li > strong").count() == 1
        line = text.locator("p").evaluate("p => ({all: p.getBoundingClientRect().right, code: p.querySelector('code').getBoundingClientRect().right})")
        assert abs(line["all"] - line["code"]) < 3  # the first word of the line stands at its right, whatever the code below it says
        assert text.evaluate("node => node.dir") == "rtl" and text.locator("pre").get_attribute("dir") == "ltr"
        assert who.locator(".evidence").first.inner_text() == "**kwargs and **more"  # a quote stays as the student wrote it
        assert sideways(who) <= 0


def test_marks_of_the_ai_and_signs_of_python_are_told_apart(people):
    page = people("student@example.com", hebrew=True)
    shown = page.evaluate("""texts => texts.map(text => inlineMarks(text).replace(/ class="ai-code" dir="ltr"/g, ''))""", [
        "2**3 + 4**2", "f(**a, **b)", "`**kwargs` and `**args`", "**a** **b**", "**`pop`:** works", "**<b>**", "items[10:20]", "Loops [10:20]"])
    assert shown == ["2**3 + 4**2", "f(**a, **b)", "<code>**kwargs</code> and <code>**args</code>", "<strong>a</strong> <strong>b</strong>",
                     "<strong><code>pop</code>:</strong> works", "<strong>&lt;b&gt;</strong>", "items[10:20]", 'Loops <time dir="ltr">10:20</time>']


def test_a_long_file_name_does_not_widen_the_comparison_of_two_versions(homework, people, server):
    page, number = homework()
    student = people("student@example.com")

    def hand_in(code):
        assert student.request.post(f"{server.url}/api/assignments/{number}/submissions", multipart={"files": {
            "name": "final_version_of_homework_number_four_really_the_last_one_group_17.py", "mimeType": "text/plain", "buffer": code}}).ok
    hand_in(b"first = 1")
    work, = page.request.get(f"{server.url}/api/assignments/{number}/submissions").json()
    assert page.request.post(f"{server.url}/api/submissions/{work['id']}/grade", data={
        "grade": 70, "approved": True, "version": work["version"], "feedback": "a_long_word_" * 9, "revision": {"items": ["x" * 90]}}).ok
    hand_in(b"second = " + b"2" * 300)
    page.set_viewport_size({"width": 360, "height": 740})
    open_homework(page, number)
    page.locator(".versions > summary").click()
    page.wait_for_selector(".versions-diff")
    assert sideways(page) <= 0


def test_code_and_tables_in_a_summary_scroll_inside_themselves(classroom, people, server):
    """On a phone one long line of code made the whole page of the lecture twice as wide."""
    text = "## ירושה\n```python\nraise NotImplementedError('" + "a long line " * 9 + "')\n```\n| פעולה | הערה |\n|---|---|\n| חיפוש | " + "עוברים על כולם " * 9 + "|"
    change(server, "UPDATE sessions SET is_active = 0, ended_at = started_at, ai_summary = ?", text)
    student = people("student@example.com", hebrew=True, phone=True)
    student.evaluate("id => openLecture(id)", classroom.id)
    student.wait_for_selector("#ai-summary-text pre")
    assert sideways(student) <= 0
    change(server, "UPDATE sessions SET ai_summary = ?", "## " + "AbstractFactoryBean" * 6)
    change(server, "INSERT INTO unclear_reports VALUES (?, ?, '[]', '2026-12-31 10:00:00')", classroom.id, "AbstractFactoryBean" * 6)
    change(server, "INSERT INTO slide_flags (session_id, student_email, slide, note, created_at) VALUES (?, 'student@example.com', 1, '', '2026-12-31 10:00:00')", classroom.id)
    lecturer = classroom.lecturer
    lecturer.set_viewport_size({"width": 360, "height": 740})
    lecturer.reload()
    lecturer.wait_for_selector("#dashboard-section:not(.hidden)")  # a page that is still opening would take the place of the lecture
    lecturer.evaluate("id => openLecture(id)", classroom.id)
    for tab, text in (("#tab-summary", "#ai-summary-text h4"), ("#tab-unclear", "#unclear-line")):
        lecturer.click(tab)
        lecturer.wait_for_selector(text)
        assert sideways(lecturer) <= 0, tab
