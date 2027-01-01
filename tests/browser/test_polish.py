"""What two reviews of the screens found: a page that was cut, a message that was wrong, a button that was covered."""
import os

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, make_pdf, open_checkin, open_lecture, sideways
from .test_course_tools import open_tab, questions  # noqa: F401  (questions is a fixture)
from .test_drafts import prepare
from .test_import_and_quotes import change

STUDENT = "student@example.com"
STUDIO = os.getenv("TEST_THEME", "light") == "light"
LONG_LINE = "def is_empty(stack): return len(stack) == 0  # an ordinary long line of code"


def picture(page, name):
    """With POLISH_PICTURES=folder every test also keeps a picture for the eye."""
    if folder := os.getenv("POLISH_PICTURES"):
        page.wait_for_timeout(500)
        page.screenshot(path=f"{folder}/{name}.png")


def publish(lecturer, api, due):
    lecturer.request.post(lecturer.url.split("/#")[0].rstrip("/") + f"/api/courses/{COURSE}/assignments",
                          multipart={"title": "Build a stack", "description": "Write it in Python", "due_date": due})
    return api(lecturer, "GET", f"/api/courses/{COURSE}/assignments")[0]["id"]


def hand_in(page, api, server, assignment, name="stack.py"):
    answer = page.request.post(f"{server.url}/api/assignments/{assignment}/submissions", multipart={
        "files": {"name": name, "mimeType": "text/plain", "buffer": b"class Stack: pass"}})
    assert answer.ok, answer.text()


# ---- Slides that are on their way ----
def test_a_new_name_during_the_upload_does_not_lose_the_slides(people):
    lecturer = people("lecturer@example.com", hebrew=True)
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click("#btn-new-lecture")
    waiting = []
    lecturer.route("**/api/drafts/*/slides", lambda route: waiting.append(route))
    lecturer.set_input_files("#draft-slides-file", files=[{"name": "s.pdf", "mimeType": "application/pdf", "buffer": make_pdf(3)}])
    expect(lecturer.locator(".draft-deck .sc-feedback")).not_to_be_empty()
    lecturer.click("#btn-rename-draft")
    lecturer.fill("#draft-view-section .title-edit input", "Stacks")
    lecturer.keyboard.press("Enter")
    expect(lecturer.locator("#draft-title")).to_have_text("Stacks")
    expect(lecturer.locator(".draft-choose")).to_be_disabled()  # the new page knows that a file is on its way
    lecturer.click("#btn-start-draft")
    expect(lecturer.locator("#app-toast")).to_have_text("המצגת עדיין בהכנה. אפשר להתחיל כשהיא מוכנה.")
    assert not lecturer.is_visible("#sure-overlay")
    waiting[0].continue_()
    expect(lecturer.locator(".draft-slides img")).to_have_count(3)


def test_slides_that_were_refused_can_be_chosen_again(people):
    lecturer = people("lecturer@example.com")
    prepare(lecturer)
    lecturer.set_input_files("#draft-slides-file", files=[{"name": "s.pdf", "mimeType": "application/pdf", "buffer": b"not a pdf"}])
    expect(lecturer.locator(".draft-deck .ls-error")).not_to_be_empty()
    expect(lecturer.locator(".draft-choose")).to_be_enabled()
    expect(lecturer.locator(".draft-slides img")).to_have_count(3)


# ---- The phone of a student ----
def test_a_long_line_of_code_scrolls_inside_its_box(people, questions):  # noqa: F811
    phone = people(STUDENT, phone=True, hebrew=True)
    open_tab(phone, "practice")
    phone.locator(".pr-step").nth(1).click()
    phone.fill(".pr-code", LONG_LINE)
    phone.click(".pr-answer button[type=submit]")
    phone.wait_for_selector(".pr-result pre")
    picture(phone, "code-result")
    assert sideways(phone) <= 0


def test_an_answer_stays_on_its_side_after_the_choice(people, questions):  # noqa: F811
    phone = people(STUDENT, phone=True, hebrew=True)
    open_tab(phone, "practice")

    def sides(options):
        return phone.locator(options).evaluate_all("all => all.map(one => getComputedStyle(one).direction)")
    before = sides(".pr-option")
    phone.locator(".pr-option").first.click()
    phone.wait_for_selector(".pr-options li")
    assert sides(".pr-options li") == before == ["rtl", "rtl"]


@pytest.mark.skipif(not STUDIO, reason="The other looks have no bar at the bottom")
def test_a_phone_held_sideways_shows_the_slide(people, classroom):
    classroom.slides()
    phone = people(STUDENT, phone=True, hebrew=True)
    phone.set_viewport_size({"width": 844, "height": 390})
    open_lecture(phone, classroom.id)
    slide = phone.locator(".ls-board img")
    slide.wait_for()
    assert slide.bounding_box()["height"] > 250
    slide.evaluate("node => scrollBy({top: node.getBoundingClientRect().top - 5, behavior: 'instant'})")
    picture(phone, "sideways-lecture")
    assert slide.evaluate("""node => { const {left, top, width, height} = node.getBoundingClientRect();
        return [top + 5, top + height - 5].every(y => document.elementFromPoint(left + width / 2, y) === node); }""")
    assert phone.evaluate("getComputedStyle(document.querySelector('.session-tabs')).position") == "static" and sideways(phone) <= 0


def test_the_opening_page_sideways_starts_with_words(people):
    phone = people(phone=True, hebrew=True)
    phone.set_viewport_size({"width": 844, "height": 390})
    picture(phone, "sideways-opening")
    title = phone.locator(".login-board h1").bounding_box()
    assert title["y"] + title["height"] < 390


def test_without_checking_in_the_slide_stays_high(people, classroom):
    classroom.slides()
    phone = people(STUDENT, phone=True, hebrew=True)
    open_checkin(phone, classroom.id)
    phone.click(".ax-open")
    phone.click(".ax-ask button[type=submit]")
    expect(phone.locator(".ax-problem")).not_to_be_empty()
    phone.click("#checkin-later")
    expect(phone.locator(".ax-ask")).to_have_count(0)  # the form and its red words do not follow into the lecture
    picture(phone, "without-check-in")
    if STUDIO:
        back, home = phone.locator("#checkin-return").bounding_box(), phone.locator(".ax-open").bounding_box()
        assert abs(back["y"] - home["y"]) < 6
    assert sideways(phone) <= 0


def test_late_work_is_not_promised_a_date_that_passed(people, api, server):
    lecturer, student = people("lecturer@example.com"), people(STUDENT, phone=True, hebrew=True)
    assignment = publish(lecturer, api, "2020-01-01")
    hand_in(student, api, server, assignment)
    student.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    expect(student.locator(".my-waiting p")).to_have_text("הציון והמשוב יופיעו כאן אחרי שהמרצה יאשר אותם.")


def test_an_empty_list_of_news_has_nothing_to_delete(people):
    student = people(STUDENT, phone=True, hebrew=True)
    student.request.delete(student.url.split("/#")[0].rstrip("/") + "/api/notifications")
    student.click(".notice-button")
    student.wait_for_selector(".notice-empty")
    picture(student, "no-news")
    if STUDIO:
        assert not student.is_visible(".notice-delete")


# ---- The desk of the lecturer ----
def test_the_work_comes_before_the_comparison_and_names_are_names(people, api, server):
    lecturer = people("lecturer@example.com", hebrew=True)
    assignment = publish(lecturer, api, "2030-01-01")
    for email in (STUDENT, "student2@example.com"):
        page = people(email)
        for _ in range(2 if email == STUDENT else 1):
            hand_in(page, api, server, assignment)
    lecturer.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    lecturer.wait_for_selector(".comparison-panel")
    picture(lecturer, "homework")
    order = lecturer.locator("#lecturer-submissions-container > *").evaluate_all("all => all.map(one => one.className.split(' ')[0])")
    assert order == ["student-submission-card", "student-submission-card", "comparison-panel"]
    names = lecturer.locator(".student-submission-card .sub-who strong").all_inner_texts()
    assert all(name in lecturer.inner_text(".cmp-pair") for name in names)


def test_a_window_is_never_covered_by_an_older_message(people, api):
    lecturer = people("lecturer@example.com")
    assignment = publish(lecturer, api, "2030-01-01")
    lecturer.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    lecturer.wait_for_function("currentAssignmentDetails !== null")
    lecturer.evaluate("showToast('Something went wrong', true); openEditAssignment()")
    picture(lecturer, "edit-homework")
    assert "show" not in lecturer.get_attribute("#app-toast", "class").split()
    lecturer.set_input_files("#edit-assignment-file", files=[{"name": "rules.txt", "mimeType": "text/plain", "buffer": b"Rules"}])
    expect(lecturer.locator("#edit-assignment-file-name")).to_have_text("rules.txt")
    lecturer.click("#edit-assignment-save")
    expect(lecturer.locator("#edit-assignment-overlay")).to_be_hidden()
    assert api(lecturer, "GET", f"/api/assignments/{assignment}")["reference_name"] == "rules.txt"


def test_a_corrected_headcount_takes_the_error_away(classroom):
    lecturer = classroom.lecturer
    open_lecture(lecturer, classroom.id)
    lecturer.click("#qr-toggle-button")
    lecturer.fill("#manual-people-count", "")
    lecturer.click(".sc-correct-row button")
    expect(lecturer.locator("#app-toast.show.error")).to_have_count(1)
    lecturer.fill("#manual-people-count", "3")
    lecturer.click(".sc-correct-row button")
    expect(lecturer.locator("#live-headcount")).to_have_text("3")
    expect(lecturer.locator("#app-toast.show.error")).to_have_count(0)


def test_the_slide_stands_in_the_middle_in_every_look(classroom):
    lecturer = classroom.lecturer
    classroom.slides()
    open_lecture(lecturer, classroom.id)
    lecturer.wait_for_function("document.querySelector('.ls-board img')?.naturalWidth > 0")
    picture(lecturer, "slide")
    left, right = lecturer.evaluate("""() => { const [stage, slide] = ['#live-stage', '.ls-board img'].map(name => document.querySelector(name).getBoundingClientRect());
        return [slide.left - stage.left, stage.right - slide.right]; }""")
    assert abs(left - right) < 3


def test_a_very_long_word_does_not_widen_the_screen(people, server, api, classroom):
    word = "https://example.com/" + "address" * 11
    change(server, "UPDATE courses SET title=?", word)
    change(server, "UPDATE sessions SET title=?", word)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": word, "options": [word, "b"]})
    page = people("lecturer@example.com", phone=True)
    page.set_viewport_size({"width": 320, "height": 640})
    api(page, "POST", f"/api/sessions/{classroom.id}/forum", {"message": word})
    wide = "() => Math.max(...[...document.querySelectorAll('main, main *, .pj-foot *')].filter(e => e.checkVisibility()).map(e => Math.max(e.getBoundingClientRect().right - innerWidth, -e.getBoundingClientRect().left)))"
    assert page.evaluate(wide) <= 1
    open_lecture(page, classroom.id)
    for tab in ("polls", "forum"):
        page.evaluate("tab => setSessionTab(tab)", tab)
        page.get_by_text(word).filter(visible=True).last.wait_for()
        assert page.evaluate(wide) <= 1, tab
    page.goto(f"{server.url}/projector#{classroom.id}")
    page.locator(".pj-course", has_text="https").wait_for()
    assert page.evaluate(wide) <= 1


@pytest.mark.parametrize("hebrew", [False, True])
def test_a_phone_shows_the_whole_open_tab_and_a_wide_field_for_a_question(people, classroom, hebrew):
    teacher = people("lecturer@example.com", phone=True, hebrew=hebrew)
    teacher.set_viewport_size({"width": 360, "height": 740})
    classroom.slides()  # then a question can be about a slide
    in_sight = """tab => { const row = tab.parentElement.getBoundingClientRect(), box = tab.getBoundingClientRect();
        return box.left >= row.left - 1 && box.right <= row.right + 1; }"""
    open_lecture(teacher, classroom.id)
    for name in ("attendance", "forum", "polls", "attendance"):
        teacher.evaluate("name => setSessionTab(name)", name)
        teacher.wait_for_timeout(50)
        assert teacher.locator(f"#tab-{name}").evaluate(in_sight), name
    teacher.evaluate("setSessionTab('forum')")
    expect(teacher.locator("#forum-about")).to_be_visible()
    field, form = (teacher.locator(name).bounding_box()["width"] for name in ("#session-forum-input", ".forum-composer"))
    assert field > form * .8
    teacher.evaluate("id => openCourseView(id, 'Introduction to Computer Science')", COURSE)
    for name in ("students", "lectures"):
        teacher.evaluate("name => showCourseTab(name)", name)
        teacher.wait_for_timeout(50)
        assert teacher.locator("#course-tabs [aria-current]").evaluate(in_sight), name


def test_the_way_firefox_gets_its_hebrew_translates_the_whole_page_too(people):
    """Firefox draws a changed text backwards, so there every translated text is put in a new node (write() in i18n.js)."""
    page = people("student@example.com", hebrew=True)
    page.evaluate("id => openCourseView(id, 'Introduction to Computer Science')", COURSE)
    expect(page.locator("#course-tabs [data-go=practice]")).to_have_text("אימונים")
    words = "[...document.querySelectorAll('button, h1, h2, h3, label')].map(node => node.textContent).join('|')"
    hebrew = page.evaluate(words)
    firefox = """window.supports = CSS.supports; CSS.supports = (name, ...rest) => name === '-moz-orient' || supports.call(CSS, name, ...rest)"""
    page.add_init_script(firefox)
    page.reload()
    expect(page.locator("#course-tabs [data-go=practice]")).to_have_text("אימונים")
    page.wait_for_function(f"text => {words} === text", arg=hebrew)
    page.evaluate("SC_I18N.toggle()")
    expect(page.locator("#course-tabs [data-go=practice]")).to_have_text("Practice")
    page.evaluate("SC_I18N.toggle()")
    page.wait_for_function(f"text => {words} === text", arg=hebrew)


def test_high_contrast_of_windows_keeps_edges_the_open_tab_and_icons(people, classroom):
    """The browser removes every background there. Buttons looked like plain words, and nothing showed which tab was open."""
    page = classroom.lecturer
    page.emulate_media(forced_colors="active")
    open_lecture(page, classroom.id)
    page.wait_for_selector(".session-tabs [aria-current], .session-tabs [aria-selected=true], .session-tabs [aria-pressed=true]")
    look = page.evaluate("""() => { const width = node => parseFloat(getComputedStyle(node).outlineWidth) || 0;
        const tabs = [...document.querySelectorAll('.session-tabs button')].filter(tab => tab.offsetParent).map(width);
        const plain = [...document.querySelectorAll('button.btn')].filter(button => button.offsetParent && button !== document.activeElement).map(width);
        return {tabs, plain}; }""")
    assert sorted(look["tabs"])[-1] == 3 and sorted(look["tabs"])[0] == 1
    assert look["plain"] and min(look["plain"]) >= 1
    assert page.is_visible(".topbar .brand-mark svg")  # the white picture of the logo could not be seen on the white page
    page.evaluate("showToast('Saved')")
    assert page.evaluate("parseFloat(getComputedStyle(document.getElementById('app-toast')).outlineWidth)") >= 1


def test_on_paper_only_the_open_part_without_the_bars(people):
    """A student prints the page of the course or saves it as a PDF. The fixed bars once covered the text."""
    page = people("student@example.com")
    open_tab(page, "page")
    page.emulate_media(media="print")
    for bar in (".topbar", "#course-tabs", ".course-place .area-help"):
        assert page.locator(f"{bar}:visible").count() == 0, bar
    assert page.locator(".course-place:visible").count() == 1 and page.is_visible("#course-page")


def test_a_file_dropped_beside_its_box_does_not_replace_the_page(people):
    page = people("lecturer@example.com")
    stopped = page.evaluate("""() => { const drop = (node, words) => { const data = new DataTransfer();
        words ? data.setData('text/plain', words) : data.items.add(new File(['x'], 'slides.pdf'));
        const event = new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: data}); node.dispatchEvent(event); return event.defaultPrevented; };
        return [drop(document.querySelector('h1, h2')), drop(document.body, 'words')]; }""")
    assert stopped == [True, False]  # dragging words into a field still works


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_window_with_changes_does_not_close_by_mistake(people, server, hebrew):
    page = people("lecturer@example.com", hebrew=hebrew)
    made = page.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2030-12-01"})
    page.evaluate("id => openAssignmentView(id)", made.json()["assignment_id"])
    page.wait_for_function("currentAssignmentDetails")
    window, question = page.locator("#edit-assignment-overlay"), page.locator("#sure-overlay")
    page.evaluate("openEditAssignment()")
    page.wait_for_timeout(700)  # a double press is over
    # The mouse marks the text of a field and is let go outside of the window.
    field = page.locator("#edit-assignment-title").bounding_box()
    page.mouse.move(field["x"] + 40, field["y"] + 10)
    page.mouse.down()
    page.mouse.move(4, 4, steps=4)
    page.mouse.up()
    expect(window).to_be_visible()
    page.keyboard.press("Escape")  # nothing was changed, so there is nothing to ask
    expect(window).to_be_hidden()
    page.evaluate("openEditAssignment()")
    page.fill("#edit-assignment-description", "Write a stack and a queue")
    page.keyboard.press("Escape")
    expect(page.locator("#sure-title")).to_have_text("לסגור בלי לשמור?" if hebrew else "Close without saving?")
    page.keyboard.press("Escape")
    expect(question).to_be_hidden()
    expect(page.locator("#edit-assignment-description")).to_have_value("Write a stack and a queue")
    page.wait_for_timeout(700)
    page.mouse.click(4, 4)  # beside the window
    page.click("#sure-yes")
    expect(window).to_be_hidden()
    page.evaluate("openEditAssignment()")
    expect(page.locator("#edit-assignment-description")).to_have_value("Write a stack")


def test_the_course_code_stays_while_it_says_copied(people, api):
    page = people("lecturer@example.com")
    other = api(page, "POST", "/api/courses", {"title": "Another course"})["course_id"]
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#course-code")
    page.click("#course-code")
    expect(page.locator("#course-code")).to_contain_text("Copied")
    page.evaluate("id => openCourseView(id)", other)  # at once
    expect(page.locator("#course-code-value")).to_have_text(other)
    expect(page.locator("#course-code")).to_contain_text("Course code:")
    expect(page.locator("#course-code-value")).to_have_text(other)


def test_a_notification_does_not_replace_a_page_that_was_opened_meanwhile(people, server):
    lecturer, student = people("lecturer@example.com"), people(STUDENT)
    lecturer.request.post(f"{server.url}/api/courses/{COURSE}/assignments", multipart={
        "title": "Stack", "description": "Write a stack", "due_date": "2030-12-01"})
    student.evaluate("loadNotifications()")
    waiting = []
    student.route("**/api/assignments/*", waiting.append)  # a slow connection
    entry = ".notice-entry:has-text('Stack')"
    student.click("#notification-button")
    student.click(entry)
    student.wait_for_selector("#course-view-section:not(.hidden)")
    for _ in range(50):
        if waiting:
            break
        student.wait_for_timeout(100)
    student.evaluate("goHome()")
    waiting[0].continue_()
    student.wait_for_timeout(600)
    assert student.is_visible("#dashboard-section") and student.is_hidden("#assignment-view-section")
    student.unroute("**/api/assignments/*")
    student.click("#notification-button")
    student.click(entry)
    student.wait_for_selector("#assignment-view-section:not(.hidden)")


def test_a_new_name_that_was_not_saved_does_not_go_to_another_course(people, api):
    page = people("lecturer@example.com")
    other = api(page, "POST", "/api/courses", {"title": "Another course"})["course_id"]
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#btn-rename-course")
    page.fill("#course-view-section .title-edit input", "A name for the first course")
    page.evaluate("id => openCourseView(id, 'Another course')", other)
    expect(page.locator(".title-edit")).to_have_count(0)
    expect(page.locator("#current-course-title")).to_be_visible()
    page.click("#btn-rename-course")
    expect(page.locator("#course-view-section .title-edit input")).to_have_value("Another course")
