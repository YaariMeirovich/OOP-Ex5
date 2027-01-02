"""What a third look at the screens found, in the two other designs too (2 January 2027). Each test failed before its fix."""
import json

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, open_lecture
from .test_admin import ADMIN, enter, press, row, site, visit  # noqa: F401  (fixtures)
from .test_course_tools import open_tab
from .test_drafts import prepare, write_poll
from .test_import_and_quotes import change
from .test_polish import STUDENT, hand_in, publish
from .test_second_look import course_of

TOAST = "#app-toast.show"
QUESTION = {"topic": None, "by_ai": True, "mine": True, "source": None, "slide": None, "session_id": None, "options": [], "hints": [], "answer": None}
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
    ("תרגיל 2 - Linked lists, שיעור 4 / Trees, מחסנית (LIFO) - Stack", []), ("הרצאה 3 - stack.pop() ואז i++ או ++i", ["stack.pop()", "i++", "++i"]),
    ("ראו https://en.wikipedia.org/wiki/Stack_(data), ואת https://a.test/b-1/c", ["https://en.wikipedia.org/wiki/Stack_(data)"]),
    ("הריצו git push --force ואז git commit --amend --no-edit, hw2--final.zip", ["hw2--final.zip"]), ("הריצו --force עכשיו", ["--force"]),
    ("הזהות 1 - sin(x) נכונה, (https://example.com/a)", ["1 - sin(x)"]), ("חשבו 100 - price * 2 = 50 כאן", ["100 - price * 2 = 50"]),
    ("הרצאה 3 - pop() ו-push(), תרגיל 2 - HTML + CSS", ["pop()", "push()"]),
    ("בין 10:00 - 12:00 ב-12/05/2026, Stack - Queue", [])])
def test_a_formula_in_a_hebrew_line_is_not_turned_around(people, text, held):
    page = people(STUDENT, hebrew=True)
    for write in ("readingOrder", "inlineMarks"):
        assert page.evaluate(f"text => [...{write}(text).matchAll(/\\u2066([^\\u2069]*)\\u2069/g)].map(found => found[1])", text) == held


def test_a_cell_with_two_lines_of_or_is_one_cell(people):
    page = people(STUDENT)
    table = page.evaluate("renderSummaryText('| A | B |\\n|---|---|\\n| `a || b` | x \\\\| y |')")
    assert table.count("<td>") == 2 and "a || b</code>" in table and "x | y" in table


def test_a_call_alone_in_a_hebrew_table_keeps_its_brackets(people):
    page = people(STUDENT, hebrew=True)
    assert page.evaluate("renderSummaryText('| פעולה | קוד |\\n|---|---|\\n| הוצאה | pop() |')").count("\u2066pop()\u2069") == 1


# ---- The practice zone ----
def test_a_removed_question_leaves_at_once_while_another_is_checked(people):
    page = people(STUDENT, hebrew=True)
    page.route("**/api/practice/1/answer", lambda route: None)
    page.route("**/api/practice/2", lambda route: route.fulfill(json={"message": "Removed"}))
    answer = {"text": None, "option": 0, "result": "right", "feedback": None, "correct_option": 0, "has_picture": False}
    practice(page, [CODE, {**CHOICE, "answer": answer}])
    page.fill(".pr-answer textarea", "push")
    page.click(".pr-answer button[type=submit]")
    page.click(".pr-step >> nth=1")
    page.click(".pr-card .row-remove")
    page.click("#sure-yes")
    expect(page.locator(".pr-step")).to_have_count(1)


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


def test_the_other_change_is_seen_after_opening_the_window_again(people, api, server):
    page = people("lecturer@example.com")
    assignment = publish(page, api, "2099-01-01")
    page.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    page.wait_for_function("() => currentAssignmentDetails")
    page.evaluate("openEditAssignment()")
    page.fill("#edit-assignment-title", "Mine")
    change(server, "UPDATE assignments SET description='Changed elsewhere'")
    page.click("#edit-assignment-save")
    expect(page.locator("#edit-assignment-error")).to_contain_text("another window")
    page.evaluate("closeDialog('edit-assignment-overlay'); openEditAssignment()")
    expect(page.locator("#edit-assignment-description")).to_have_value("Changed elsewhere")


def test_publishing_an_old_course_page_shows_the_new_one(people, api):
    page = people("lecturer@example.com")
    body = {"sections": [{"title": "Plan", "items": [{"name": "Week 1", "detail": ""}]}], "published": False}
    api(page, "PUT", f"/api/courses/{COURSE}/page", body)
    open_tab(page, "page")
    page.get_by_role("button", name="Publish to students").wait_for()
    api(page, "PUT", f"/api/courses/{COURSE}/page", {**body, "sections": [{**body["sections"][0], "title": "The new plan"}]})
    page.get_by_role("button", name="Publish to students").click()
    expect(page.locator(TOAST)).to_contain_text("press again")
    expect(page.locator(".cp-part h3")).to_have_text("The new plan")
    page.get_by_role("button", name="Publish to students").click()
    expect(page.locator(".cp-state.published")).to_be_visible()


def test_a_summary_written_by_hand_is_not_called_a_failure(classroom, api):
    page = classroom.lecturer
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page.route("**/summary-job", lambda route: route.fulfill(json={
        "state": "error", "stage": None, "error": "The video could not be read", "stage_elapsed": 0, "elapsed": 9}))
    open_lecture(page, classroom.id)
    page.evaluate("async () => { savedSummaryText = ''; loadSessionSummary = () => new Promise(done => setTimeout(() => { savedSummaryText = 'By hand'; done(); }, 300)); }")
    page.evaluate("id => openLecture(id)", classroom.id)
    page.wait_for_timeout(700)
    assert "hidden" in page.get_attribute("#video-summary-progress", "class")


def test_a_late_answer_of_the_last_opening_says_nothing(classroom, api):
    page, waiting = classroom.lecturer, []
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page.route("**/summary-job", lambda route: waiting.append(route))
    open_lecture(page, classroom.id)
    page.wait_for_timeout(500)
    page.evaluate("async id => { await loadSessionSummary(); resetSummaryPanel(); }", classroom.id)  # the same lecture is opened again
    waiting[0].fulfill(json={"state": "error", "stage": None, "error": "The video could not be read", "stage_elapsed": 0, "elapsed": 9})
    page.wait_for_timeout(300)
    assert "hidden" in page.get_attribute("#video-summary-progress", "class")


def test_the_unclear_share_is_there_again_after_coming_back(api, classroom):
    page = classroom.lecturer
    api(page, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    open_lecture(page, classroom.id)
    page.wait_for_timeout(500)
    page.evaluate("() => { window.marked = 0; const real = SCAfter.marked; SCAfter.marked = (...all) => { window.marked += 1; return real(...all); }; }")
    page.evaluate("id => openCourseView(id)", COURSE)
    open_lecture(page, classroom.id)
    page.wait_for_function("() => window.marked > 0")


def test_the_files_and_the_grade_speak_hebrew(people, api, server):
    lecturer, student = people("lecturer@example.com", hebrew=True), people(STUDENT)
    assignment = publish(lecturer, api, "2099-01-01")
    hand_in(student, api, server, assignment)
    change(server, "UPDATE submissions SET filename='2 files: a.py, b.py'")
    lecturer.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    expect(lecturer.locator(".sub-who .file-name")).to_have_text("\u2068a.py\u2069, \u2068b.py\u2069")
    lecturer.evaluate("updateGrade({id: 1}, '77.5', {value: () => null}, document.createElement('button'))")
    expect(lecturer.locator(TOAST)).to_contain_text("מספר שלם")


def test_the_way_back_from_an_assignment_leads_to_the_assignments_after_a_reload(people, api):
    page = people("lecturer@example.com")
    assignment = publish(page, api, "2099-01-01")
    course_of(page)
    page.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    page.reload()
    page.wait_for_selector("#assignment-view-section:not(.hidden)")
    page.locator("#assignment-view-section button", has_text="Back").first.click()
    expect(page.locator("#course-tabs [aria-current]")).to_have_attribute("data-go", "work")


def test_no_window_of_the_last_person_stays_over_the_sign_in_page(people):
    page = people("lecturer@example.com")
    open_tab(page, "students")
    page.evaluate("addStudents()")
    page.fill("#ask-lines", "someone@example.com")
    page.evaluate("showSignIn()")
    expect(page.locator("#ask-overlay")).to_be_hidden()
    expect(page.locator("#sure-yes")).to_be_hidden()


def test_a_revision_without_a_date_is_not_called_late(people):
    page = people(STUDENT)
    words = page.evaluate("""() => assignmentTile({id: 1, title: 'A', due_date: '2020-01-01', my_submission: {revision: true, revision_due: null}}).textContent""")
    assert "Original due date" in words and "has passed" not in words


def review(words, **more):
    return json.dumps({"score": 75, "review": "Good", "improvements": [words], **more})


def test_what_the_lecturer_typed_stays_when_the_review_arrives(people, api, server):
    lecturer, student = people("lecturer@example.com"), people(STUDENT)
    assignment = publish(lecturer, api, "2099-01-01")
    hand_in(student, api, server, assignment)
    change(server, "UPDATE submissions SET llm_review = ?, llm_grade = '75', ai_status = 'reviewed'", review("Old item"))
    lecturer.evaluate("document.body.classList.remove('no-ai')")
    lecturer.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    lecturer.fill(".grade-input", "88")
    lecturer.click(".revision-toggle input")
    lecturer.evaluate("document.activeElement.blur()")  # the cards are not drawn again under somebody who types
    change(server, "UPDATE submissions SET ai_status = 'pending'")
    lecturer.evaluate("loadAssignmentSubmissions()")
    expect(lecturer.get_by_role("button", name="Gemini is reviewing")).to_be_disabled()
    change(server, "UPDATE submissions SET llm_review = ?, llm_grade = '60', ai_status = 'reviewed'", review("- New item:\n```python\nx = 1\n```"))
    lecturer.evaluate("loadAssignmentSubmissions()")
    expect(lecturer.get_by_role("button", name="Re-run AI review")).to_be_enabled()
    expect(lecturer.locator(".grade-input")).to_have_value("88")
    expect(lecturer.locator(".revision-toggle input")).to_be_checked()
    expect(lecturer.locator("[id^=revision-items]")).to_have_value("New item:")  # of the new review, because nobody changed it
    expect(lecturer.locator(".sub-lists .to-improve pre")).to_have_text("x = 1")


def test_each_course_keeps_its_own_tab(people, api):
    page = people("lecturer@example.com")
    assignment = publish(page, api, "2099-01-01")
    open_tab(page, "students")
    page.evaluate("id => { currentCourseId = 'another'; openAssignmentView(id, 'Build a stack'); goHome(); }", assignment)
    course_of(page)
    expect(page.locator("#course-tabs [aria-current]")).to_have_attribute("data-go", "students")
    page.reload()
    expect(page.locator("#course-tabs [aria-current]")).to_have_attribute("data-go", "students")


def test_the_next_person_does_not_get_the_tab_of_the_last_one(people):
    page = people("lecturer@example.com")
    open_tab(page, "students")
    page.evaluate("showSignIn()")
    assert page.evaluate("tabOfCourse.size") == 0


def test_a_title_of_the_lecturer_is_not_translated(people, api):
    lecturer, page = people("lecturer@example.com"), people(STUDENT, hebrew=True)
    assignment = publish(lecturer, api, "2099-01-01")
    page.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    page.wait_for_function("() => currentAssignmentDetails")
    page.click("#open-submit-popup")
    page.wait_for_timeout(200)
    expect(page.locator("#submit-popup-title")).to_have_text("Build a stack")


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


# ---- Polls, the keyboard and words ----
def test_the_correct_answer_stays_when_its_words_are_fixed(classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.click("#tab-polls")
    page.click("#btn-create-poll")
    page.fill("#poll-question", "What leaves first?")
    page.fill(".poll-option-input >> nth=0", "The frist")
    page.fill(".poll-option-input >> nth=1", "The last")
    page.check("#poll-concept")
    page.select_option("#poll-correct", "The frist")
    page.fill(".poll-option-input >> nth=0", "The first")
    expect(page.locator("#poll-correct")).to_have_value("The first")
    page.reload()  # the words that were kept bring the choice back
    page.click("#tab-polls")
    expect(page.locator("#poll-correct")).to_have_value("The first")
    page.fill(".poll-option-input >> nth=0", "The very first")
    expect(page.locator("#poll-correct")).to_have_value("The very first")
    page.click("#poll-options-list button >> nth=0")
    expect(page.locator("#poll-correct")).to_have_value("")


def test_the_correct_answer_of_a_prepared_poll_stays_too(people):
    page = people("lecturer@example.com")
    prepare(page)
    write_poll(page, "What is on top?", ["A", "B"], "concept", "B")
    page.click(".draft-poll .row-edit")
    page.fill(".draft-poll-form .poll-option-row input >> nth=1", "The last one")
    expect(page.locator("#draft-poll-correct")).to_have_value("The last one")
    page.click(".draft-poll-form .poll-option-row button >> nth=1")
    expect(page.locator("#draft-poll-correct")).to_have_value("")


def test_the_keyboard_stays_near_a_poll_that_was_dropped_or_closed(classroom, api):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.click("#tab-polls")
    page.click("#btn-create-poll")
    page.focus("[data-click=dropPollDraft]")
    page.keyboard.press("Enter")
    expect(page.locator("#btn-create-poll")).to_be_focused()
    api(page, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Clear?", "options": ["Yes", "No"]})
    page.focus("button:has-text('Close voting')")
    page.keyboard.press("Enter")
    expect(page.locator("button:has-text('Close voting')")).to_have_count(0)
    page.wait_for_function("() => document.activeElement.textContent.includes('Clear?')")


def test_a_closed_poll_does_not_say_until_when(people):
    page = people("lecturer@example.com")
    poll = {"total_votes": 2, "expires_at": "2099-01-01T10:00:00Z", "is_active": True}
    assert "Until" in page.evaluate("poll => pollStatusText(poll)", poll)
    assert "Until" not in page.evaluate("poll => pollStatusText(poll)", {**poll, "is_active": False})


def test_declining_a_student_is_asked_in_whole_words(people):
    page = people("lecturer@example.com", hebrew=True)
    assert page.evaluate("SC_I18N.t('Decline the request of Noa?')") == "לדחות את הבקשה של Noa?"
    assert page.evaluate("SC_I18N.t('✕ Cancelled')") == "✕ בוטל"  # dialogs.js puts the word together
