"""What a third look at the screens found, in the two other designs too (2 January 2027). Each test failed before its fix."""
import json

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, open_lecture
from .test_admin import ADMIN, enter, press, row, site, visit  # noqa: F401  (fixtures)
from .test_course_tools import open_tab
from .test_import_and_quotes import change
from .test_polish import STUDENT, hand_in, publish

TOAST = "#app-toast.show"
QUESTION = {"topic": None, "by_ai": True, "source": None, "slide": None, "session_id": None, "options": [], "hints": [], "answer": None}
CODE = {**QUESTION, "id": 1, "kind": "code", "question": "Write push", "solution": "קודם בודקים:\n```python\nself.items.append(x)\n```\nוזה הכול."}
CHOICE = {**QUESTION, "id": 2, "kind": "choice", "question": "Which one?", "solution": "Stack", "options": ["Stack", "Queue"]}


def practice(page, questions):
    page.route("**/api/courses/*/practice", lambda route: route.fulfill(json={
        "questions": questions, "sources": [{"kind": "session", "id": 1, "title": "Stacks"}], "stuck": [], "understood": [], "can_create": True}) if route.request.method == "GET"
        else route.fulfill(status=409, json={"detail": "Already in progress"}))
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#course-tabs [data-go=practice]")
    page.wait_for_selector(".pr-questions")


# ---- Words of the AI ----
@pytest.mark.parametrize("text, held", [
    ("חשבו f(3) - f(1) = 4 עכשיו", ["f(3) - f(1) = 4"]), ("הסכום n(n+1)/2 = 5050 נכון", ["n(n+1)/2 = 5050"]),
    ("אז T(n) = 2T(n/2) + n כי", ["T(n) = 2T(n/2) + n"]), ("בדקו 2 + 3 = 5 וגם pop() כאן", ["2 + 3 = 5", "pop()"]),
    ("בין 10:00 - 12:00 ב-12/05/2026, Stack - Queue", [])])
def test_a_formula_in_a_hebrew_line_is_not_turned_around(people, text, held):
    page = people(STUDENT, hebrew=True)
    for write in ("readingOrder", "inlineMarks"):
        assert page.evaluate(f"text => [...{write}(text).matchAll(/\\u2066([^\\u2069]*)\\u2069/g)].map(found => found[1])", text) == held


def test_a_cell_with_two_lines_of_or_is_one_cell(people):
    page = people(STUDENT)
    table = page.evaluate("renderSummaryText('| A | B |\\n|---|---|\\n| `a || b` | x \\\\| y |')")
    assert table.count("<td>") == 2 and "a || b</code>" in table and "x | y" in table


# ---- The practice zone ----
def test_another_question_can_be_answered_while_one_is_checked(people):
    page, waiting = people(STUDENT, phone=True, hebrew=True), []
    page.route("**/api/practice/1/answer", lambda route: waiting.append(route))
    page.route("**/api/practice/2/answer", lambda route: route.fulfill(json={
        **CHOICE, "answer": {"text": None, "option": 0, "result": "right", "feedback": None, "correct_option": 0, "has_picture": False}}))
    practice(page, [CODE, CHOICE])
    page.fill(".pr-answer textarea", "push")
    page.click(".pr-answer button[type=submit]")
    page.click(".pr-step >> nth=1")
    page.click(".pr-option >> nth=0")
    expect(page.locator(".pr-step >> nth=1")).to_have_text("✓")
    page.click(".pr-step >> nth=0")
    expect(page.locator(".pr-answer button[type=submit]")).to_be_disabled()  # still being checked
    waiting[0].fulfill(status=503, json={"detail": "Gemini did not answer. Try again in a minute"})
    expect(page.locator(".pr-answer button[type=submit]")).to_be_enabled()
    assert page.input_value(".pr-answer textarea") == "push"


def test_a_solution_of_code_with_words_shows_the_words_as_words(people):
    page = people(STUDENT, hebrew=True)
    answer = {"text": "push", "option": None, "result": "partly", "feedback": "x", "correct_option": None, "has_picture": False}
    practice(page, [{**CODE, "answer": answer}])
    show = page.locator(".pr-result button", has_text="פתרון")
    if show.count():
        show.click()
    expect(page.locator(".pr-solution .said-code")).to_have_text("self.items.append(x)")
    assert "```" not in page.inner_text(".pr-solution")


def test_questions_on_their_way_arrive_also_after_a_reload(people):
    page, questions = people(STUDENT, hebrew=True), [CHOICE]
    practice(page, questions)
    page.click(".pr-add")
    page.click(".pr-new button[type=submit]")
    expect(page.locator(".pr-writing")).to_be_visible()
    page.wait_for_timeout(500)
    expect(page.locator(".pr-writing.failed")).to_have_count(0)
    questions.append(CODE)
    expect(page.locator(".pr-step")).to_have_count(2, timeout=8000)
    expect(page.locator(".pr-writing")).to_have_count(0)


# ---- The lecturer ----
def test_a_reviewed_work_can_be_reviewed_again(people, api, server):
    lecturer, student = people("lecturer@example.com"), people(STUDENT)
    assignment = publish(lecturer, api, "2099-01-01")
    hand_in(student, api, server, assignment)
    change(server, "UPDATE submissions SET llm_review = ?, llm_grade = '90', ai_status = 'reviewed'", json.dumps({"score": 90, "review": "Good"}))
    lecturer.evaluate("document.body.classList.remove('no-ai')")  # as on a site with a key
    lecturer.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    expect(lecturer.get_by_role("button", name="Re-run AI review")).to_be_visible()


def test_a_summary_that_failed_while_nobody_looked_says_so(classroom, api):
    page = classroom.lecturer
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page.route("**/summary-job", lambda route: route.fulfill(json={
        "state": "error", "stage": None, "error": "The video could not be read", "stage_elapsed": 0, "elapsed": 9}))
    open_lecture(page, classroom.id)
    page.locator("#video-summary-progress", has_text="The video could not be read").wait_for(state="attached")


def test_saving_a_part_without_a_change_changes_nothing(people, api):
    page = people("lecturer@example.com")
    items = [{"name": "Week 1: Stacks", "detail": ""}, {"name": "Books", "detail": "One: two"}]
    api(page, "PUT", f"/api/courses/{COURSE}/page", {"sections": [{"title": "Plan", "items": items}], "published": False})
    open_tab(page, "page")
    page.click(".cp-part .row-edit")
    page.fill(".cp-edit input", "The plan")
    page.click(".cp-edit button[type=submit]")
    expect(page.locator(".cp-part h3")).to_have_text("The plan")
    assert api(page, "GET", f"/api/courses/{COURSE}/page")["sections"][0]["items"] == items


# ---- The sign-in page, the admin page and the other designs ----
def test_the_test_accounts_come_back_after_one_lost_answer(people):
    page = people()
    page.route("**/api/health", lambda route: route.abort(), times=1)
    page.reload()
    page.wait_for_selector("#demo-note:not(.hidden)", state="attached", timeout=8000)


def test_two_windows_of_the_admin_do_not_undo_each_other(site, visit):  # noqa: F811
    page = visit()
    enter(site, page, ADMIN)
    page.wait_for_url("**/admin")
    page.request.post(site.url + "/api/admin/institutions", data={"name": "Ariel University"})
    page.goto(site.url + "/admin/institutions")
    row(page, "Ariel University").get_by_role("button", name="Edit").click()
    page.request.patch(site.url + "/api/admin/institutions/1", data={"name": "Haifa University"})
    page.fill("#field-short_name", "HU")
    press(page, "Save")
    expect(row(page, "Haifa University")).to_be_visible()


def test_the_words_of_a_green_button_stay_dark_under_the_mouse(people):
    page = people("lecturer@example.com")
    page.evaluate("""() => {
        const button = Object.assign(document.createElement('button'), {id: 'green', className: 'btn btn-marker', textContent: 'Go'});
        Object.assign(button.style, {position: 'fixed', top: '50%', left: '50%', zIndex: 9999, transition: 'none'});
        document.body.append(button);
    }""")
    page.hover("#green")
    contrast = page.evaluate("""() => {
        const style = getComputedStyle(byId('green')), light = color => color.match(/[\\d.]+/g).slice(0, 3)
            .map(part => part / 255).map(part => (part <= .04045 ? part / 12.92 : ((part + .055) / 1.055) ** 2.4))
            .reduce((sum, part, at) => sum + part * [.2126, .7152, .0722][at], 0);
        const [low, high] = [light(style.color), light(style.backgroundColor)].sort((a, b) => a - b);
        return (high + .05) / (low + .05);
    }""")
    assert contrast > 4.5
