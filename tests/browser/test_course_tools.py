"""The parts of a course around the lecture: slides that were not understood, practice, the course page and joining by email."""
import base64
import contextlib
import json
import sqlite3
from pathlib import Path

import pytest

from tests.browser.conftest import COURSE, agree, open_lecture, sideways

PICTURE = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
SYLLABUS = """Weekly plan
Week 1: Stacks
Week 2: Queues

Grade
Assignments: 40%
Exam: 60%"""
QUESTIONS = [("choice", "Which end does pop use?", ["The bottom", "The top"], 1, "The last item that was added is at the top."),
             ("code", "Write is_empty.", None, None, "def is_empty(stack):\n    return len(stack) == 0"),
             ("text", "What is a queue?", None, None, "First in, first out."),
             ("math", "How many items are left after 5 push and 2 pop?", None, None, "5 - 2 = 3")]


def open_tab(page, name):
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click(f"#course-tabs [data-go={name}]")


@pytest.fixture
def questions(server):
    """Practice questions as the AI would have written them. No AI is asked in a test."""
    with contextlib.closing(sqlite3.connect(Path(server.data, "demo", "smartclass.db"))) as db, db:
        for kind, question, options, right, solution in reversed(QUESTIONS):  # the newest comes first
            db.execute("INSERT INTO practice_questions (course_id, kind, question, options, correct_option, solution, source, by_ai, created_at)"
                       " VALUES (?, ?, ?, ?, ?, ?, 'Lecture 1', 1, '2030-01-01 10:00:00')",
                       (COURSE, kind, question, json.dumps(options), right, solution))


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_slide_that_was_not_understood_reaches_the_lecturer(people, api, classroom, hebrew):
    lecturer, student, other = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew), people("student2@example.com", phone=True)
    classroom.slides()
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    for page in (lecturer, student, other):
        open_lecture(page, classroom.id)
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
        assert student.locator(".ls-pulse").inner_text().strip() == "לא הבנתי"
    for page in (student, other):
        page.click(".ls-pulse")
        page.wait_for_selector(".ls-pulse.on")
    student.fill(".ls-note input", "What does pop return?")
    student.click(".ls-note button")
    lecturer.wait_for_selector(".ls-notes li:has-text('What does pop return?')")
    size = api(lecturer, "GET", f"/api/sessions/{classroom.id}/unclear")["class_size"]
    share = f"{round(200 / size)}%"
    assert share in lecturer.inner_text(".ls-lost") and "Noa" not in lecturer.inner_text("#live-stage")
    assert sideways(student) <= 0
    lecturer.click("#btn-end-lecture")
    agree(lecturer)
    # After the lecture this is the first thing the lecturer sees. There is no AI here, so no topics are invented.
    row = lecturer.locator("#unclear-box .un-slide")
    row.wait_for()
    assert lecturer.get_attribute("#tab-unclear", "aria-selected") == "true"
    assert row.count() == 1 and "What does pop return?" in row.inner_text()
    assert share in row.inner_text() and (f"2 מתוך {size}" if hebrew else f"2 of {size}") in row.inner_text()
    assert lecturer.locator(".un-report").count() == 0 and "Noa" not in lecturer.inner_text("#unclear-box")
    row.locator(".un-thumb").click()
    lecturer.wait_for_function("SCLive.view().slide === 3")
    # The slides stay with the students, and the note of one is not shown to another.
    other.wait_for_selector("#live-stage img")
    assert not other.is_visible("#tab-unclear") and "What does pop return?" not in other.inner_text("body")


def test_every_kind_of_question_has_its_own_way_to_answer(people, questions):
    phone = people("student@example.com", phone=True)
    open_tab(phone, "practice")
    phone.click(".pr-option:has-text('The bottom')")
    phone.wait_for_selector(".pr-result.wrong")
    assert "The last item" not in phone.inner_text("#practice")  # the solution waits until it is asked for
    phone.click(".pr-actions button:has-text('Try again')")
    phone.click(".pr-option:has-text('The top')")
    phone.wait_for_selector(".pr-result.right")
    phone.click("button:has-text('Next question')")
    # Code: an editor that keeps the indent.
    phone.focus(".pr-code")
    phone.keyboard.type("def is_empty(stack):")
    phone.keyboard.press("Enter")
    phone.keyboard.type("return not stack")
    assert phone.input_value(".pr-code") == "def is_empty(stack):\n    return not stack"
    assert phone.inner_text(".pr-lines").split() == ["1", "2"]
    # Each number stands beside its line, in a font where every letter has the same width.
    look = phone.evaluate("""() => ['.pr-lines', '.pr-code'].map(s => { const c = getComputedStyle(document.querySelector(s));
        return [c.whiteSpaceCollapse || c.whiteSpace, c.lineHeight, c.fontFamily.includes('monospace')].join(); })""")
    assert look[0] == look[1] and "true" in look[0] and "preserve" in look[0]
    phone.click(".pr-answer button[type=submit]")
    phone.wait_for_selector(".pr-solution:has-text('len(stack) == 0')")
    phone.click("button:has-text('Yes, I got it')")
    phone.click("button:has-text('Next question')")
    # Text. What was typed is still there after a look at another question.
    phone.fill(".pr-answer textarea", "Like people")
    phone.click(".pr-step >> nth=3")
    phone.wait_for_selector(".pr-card h3:has-text('How many items')")
    assert phone.locator(".pr-photo").count() == 0  # a photo needs the AI, so it is not offered here
    phone.click(".pr-step >> nth=2")
    assert phone.input_value(".pr-answer textarea") == "Like people"
    phone.click(".pr-answer button[type=submit]")
    phone.click("button:has-text('Not completely')")
    phone.wait_for_selector(".pr-step.partly, .pr-step.wrong")
    assert phone.locator(".pr-step.right").count() == 2 and sideways(phone) <= 0


def test_a_math_answer_takes_signs_text_and_a_picture(people, questions):
    phone = people("student@example.com", phone=True, hebrew=True)

    def with_ai(route):
        answer = route.fetch()
        route.fulfill(response=answer, json={**answer.json(), "can_create": True})
    phone.route("**/practice", with_ai)
    open_tab(phone, "practice")
    phone.click(".pr-step >> nth=3")
    phone.wait_for_selector(".pr-photo button:has-text('צילום')")
    phone.fill(".pr-answer textarea", "3")
    phone.click(".pr-sign:has-text('≤')")
    assert phone.input_value(".pr-answer textarea") == "3≤"
    phone.set_input_files(".pr-photo input[type=file]", {"name": "page.png", "mimeType": "image/png", "buffer": PICTURE})
    phone.wait_for_selector(".pr-picture:not(.hidden) img")
    phone.click(".pr-step >> nth=0")
    phone.click(".pr-step >> nth=3")
    phone.wait_for_selector(".pr-picture img")  # both wait for the student
    assert phone.input_value(".pr-answer textarea") == "3≤" and sideways(phone) <= 0
    sent = []
    phone.route("**/photo", lambda route: sent.append(route.request.post_data_buffer) or route.abort())
    phone.click(".pr-answer button[type=submit]")
    phone.wait_for_function("document.querySelector('#app-toast')?.classList.contains('show')")
    assert PICTURE in sent[0] and "3≤".encode() in sent[0]


def test_practice_and_assignments_are_in_the_course_and_practice_only_for_students(people, api, classroom, questions):
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    assert not phone.is_visible("#live-stage")  # no slides: no slide area and no "I'm lost"
    # During class only the questions and the polls.
    assert phone.locator(".session-tabs button:visible").evaluate_all("all => all.map(tab => tab.dataset.tab)") == ["forum", "polls"]
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    phone.wait_for_selector("#tab-summary:not(.hidden)")
    assert phone.locator(".session-tabs button:visible").evaluate_all("all => all.map(tab => tab.dataset.tab)") == ["summary", "forum", "polls"]
    phone.click("#session-header .crumb")
    phone.click("#course-tabs [data-go=practice]")
    phone.click("#practice .pr-option:has-text('The top')")
    phone.wait_for_selector("#practice .pr-result.right")
    phone.click("#course-tabs [data-go=work]")
    phone.wait_for_selector("#assignments-list > *")
    assert sideways(phone) <= 0
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    lecturer.click("#session-header .crumb")
    lecturer.wait_for_selector("#course-tabs [data-go=work]")
    assert not lecturer.is_visible("#course-tabs [data-go=practice]")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_syllabus_becomes_a_page_that_students_see_after_publishing(people, hebrew):
    lecturer, student = people("lecturer@example.com", hebrew=hebrew), people("student@example.com", phone=True, hebrew=hebrew)
    open_tab(lecturer, "page")
    if hebrew:  # the text alone
        lecturer.click(".cp-paste summary")
        lecturer.fill(".cp-upload textarea", SYLLABUS)
        lecturer.click(".cp-upload button[type=submit]")
    else:
        lecturer.set_input_files(".cp-upload input[type=file]", {"name": "syllabus.txt", "mimeType": "text/plain", "buffer": SYLLABUS.encode()})
    lecturer.wait_for_selector(".cp-schedule li:has-text('Stacks')")
    assert lecturer.locator(".cp-grades li").count() == 2
    open_tab(student, "page")
    student.wait_for_selector("#course-page .course-empty")
    assert "Stacks" not in student.inner_text("body")
    lecturer.click(".row-edit >> nth=0")
    lecturer.fill(".cp-edit textarea", "\n".join(f"Week {week}: Stacks" for week in range(1, 42)))
    lecturer.click(".cp-edit button[type=submit]")
    lecturer.wait_for_selector("#app-toast.show:has-text('40')")  # says what is wrong, and nothing is lost
    lecturer.fill(".cp-edit textarea", "Week 1: Stacks and lists\nWeek 2: Queues")
    lecturer.click(".row-edit >> nth=0")  # another part: what was typed here stays
    assert lecturer.input_value(".cp-edit textarea").startswith("Week 1: Stacks and lists")
    lecturer.click(".cp-edit button[type=submit]")
    lecturer.click(".cp-state button:has-text('%s')" % ("פרסום" if hebrew else "Publish"))
    lecturer.wait_for_selector(".cp-state.published")
    open_tab(student, "page")
    student.wait_for_selector(".cp-schedule li:has-text('Stacks and lists')")
    assert student.locator("#course-page button:not(.area-help)").count() == 0 and sideways(student) <= 0


def test_students_join_by_email(people, api):
    lecturer = people("lecturer@example.com")
    open_tab(lecturer, "students")
    before = lecturer.locator(".roster-row").count()
    lecturer.click("#btn-add-student")
    lecturer.fill("#ask-lines", "extra1@example.com, Extra Two <extra2@example.com>\nstudent@example.com")
    lecturer.click("#ask-submit")
    lecturer.wait_for_selector("#ask-overlay", state="hidden")
    lecturer.wait_for_selector("#app-toast.show:has-text('2 students added')")
    lecturer.wait_for_function("count => document.querySelectorAll('.roster-row').length > count", arg=before)
    student = people("extra1@example.com", phone=True)
    student.wait_for_selector(".course-card >> nth=1")
    assert COURSE in str(api(student, "GET", "/api/courses"))
    # A bad address is always said, also beside a good one. A name is not a bad address.
    lecturer.click("#btn-add-student")
    lecturer.fill("#ask-lines", "noa.example.com, new1@example.com\nNoa Levi, new2@example.com\nnoa.levi <new3@example.com>")
    lecturer.click("#ask-submit")
    lecturer.wait_for_selector("#ask-error:has-text('noa.example.com')")
    assert lecturer.input_value("#ask-lines") == "noa.example.com" and "added" not in lecturer.inner_text("#ask-error")
    assert lecturer.inner_text("#ask-done") == "✓ 3 students were added."
    colours = lecturer.evaluate("['#ask-done', '#ask-error'].map(id => getComputedStyle(document.querySelector(id)).color)")
    assert colours[0] != colours[1]
    lecturer.evaluate("SC_I18N.toggle()")
    assert lecturer.inner_text("#ask-done") == "✓ 3 סטודנטים נוספו."


def test_the_course_shows_one_part_at_a_time_and_keeps_the_place(people, classroom):
    student = people("student@example.com", phone=True)
    student.evaluate("id => openCourseView(id)", COURSE)
    assert student.locator("#course-tabs button:visible").count() == 4  # the list of students is for the lecturer
    for name in ("practice", "work", "page", "lectures"):
        student.click(f"#course-tabs [data-go={name}]")
        assert student.locator(".course-place:visible").count() == 1
        assert student.get_attribute("#course-tabs [aria-current]", "data-go") == name and sideways(student) <= 0
    student.click("#course-tabs [data-go=work]")
    open_lecture(student, classroom.id)
    student.click("#session-header .crumb")
    student.wait_for_selector("#course-tabs [data-go=work][aria-current]")


def test_a_hebrew_summary_line_that_starts_in_english_keeps_its_order(people):
    page = people("lecturer@example.com", hebrew=True)
    text = "# מחסנית\n- LIFO: אחרון נכנס ראשון יוצא"
    assert "rtl" in page.evaluate("text => renderSummaryText(text).match(/<ul dir=\"(\\w+)\"/)[1]", text)
    assert page.evaluate("directionOf('Stacks: last in, first out')") == "ltr"


def test_a_numbered_list_of_a_summary_keeps_its_numbers(people):
    page = people("lecturer@example.com")
    numbers = page.evaluate("""text => { const box = document.createElement('div'); box.innerHTML = renderSummaryText(text);
        return [...box.querySelectorAll('ol li')].map(li => li.value); }""", "1. push\n- on top\n2. pop\n\n3. peek")
    assert numbers == [1, 2, 3]  # each group once began at 1 again


def test_another_course_shows_its_page_while_a_syllabus_is_read(people, api):
    """Gemini reads a syllabus for up to a minute, and the lecturer goes on to another course."""
    page = people("lecturer@example.com")
    other = api(page, "POST", "/api/courses", {"title": "Second course", "description": ""})["course_id"]
    waiting = []
    page.route("**/page/syllabus", waiting.append)
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#course-tabs [data-go=page]")
    if page.locator(".cp-state").count():
        page.click("#course-page button:has-text('Replace the syllabus')")
    page.click(".cp-paste summary")
    page.fill(".cp-upload textarea", "Week 1: Stacks")
    page.click(".cp-upload button[type=submit]")
    page.wait_for_timeout(300)
    page.evaluate("id => openCourseView(id)", other)
    page.click("#course-tabs [data-go=page]")
    page.wait_for_selector(".cp-upload .cp-drop:enabled", timeout=5000)
    # Back in the first course, a second syllabus waits for the first, and the page says so.
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#course-tabs [data-go=page]")
    page.wait_for_selector(".cp-state, .cp-upload")
    if page.locator(".cp-state").count():
        page.click("#course-page button:has-text('Replace the syllabus')")
    page.click(".cp-paste summary")
    page.fill(".cp-upload textarea", "Week 1: Queues")
    page.click(".cp-upload button[type=submit]")
    page.wait_for_selector("#app-toast.show:has-text('Still working on this page')")
    assert len(waiting) == 1 and page.input_value(".cp-upload textarea") == "Week 1: Queues"
    waiting[0].abort()
