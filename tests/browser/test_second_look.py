"""What two people who used the whole site as a student and as a lecturer found (1 January 2027). Each test failed before its fix."""
from playwright.sync_api import expect

from .conftest import COURSE, open_lecture
from .test_course_tools import open_tab
from .test_import_and_quotes import change
from .test_polish import STUDENT, hand_in, publish

TOAST = "#app-toast.show"


def course_of(page):
    page.evaluate("id => openCourseView(id)", COURSE)


# ---- The student ----
def test_a_vote_that_was_lost_says_so(people, api, classroom):
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Which one?", "options": ["Stack", "Queue"]})
    page = people(STUDENT, phone=True, hebrew=True)
    open_lecture(page, classroom.id)
    page.click("#tab-polls")
    page.route("**/api/polls/*/vote", lambda route: route.abort())
    page.locator("button.sc-poll-option").first.click()
    expect(page.locator(TOAST)).to_contain_text("אין חיבור")
    page.wait_for_timeout(500)
    expect(page.locator(TOAST)).to_contain_text("אין חיבור")


def test_the_window_that_hands_in_shows_the_date_of_now(people, api, server):
    lecturer, page = people("lecturer@example.com"), people(STUDENT, phone=True)
    assignment = publish(lecturer, api, "2020-01-01")
    page.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    page.wait_for_function("() => currentAssignmentDetails")
    page.click("#open-submit-popup")
    expect(page.locator("#submit-popup-meta")).to_contain_text("marked as late")
    page.keyboard.press("Escape")
    change(server, "UPDATE assignments SET due_date='2099-05-05'")
    page.evaluate("loadAssignmentDetails()")
    page.click("#open-submit-popup")
    expect(page.locator("#submit-popup-meta")).to_contain_text("2099-05-05")
    expect(page.locator("#submit-popup-meta")).not_to_contain_text("marked as late")


def test_the_replace_note_comes_also_after_a_slow_answer(people, api, server):
    lecturer, page = people("lecturer@example.com"), people(STUDENT, phone=True)
    assignment, waiting = publish(lecturer, api, "2099-01-01"), []
    hand_in(page, api, server, assignment)
    page.route("**/my-submission", lambda route: waiting.append(route))
    page.evaluate("id => { openAssignmentView(id, 'Build a stack'); }", assignment)
    page.click("#open-submit-popup")
    expect(page.locator("#submit-replace-note")).to_be_hidden()
    waiting[0].continue_()
    expect(page.locator("#submit-replace-note")).to_be_visible()


def test_a_refused_file_says_why_in_sight_and_in_order(people, api):
    lecturer, page = people("lecturer@example.com"), people(STUDENT, phone=True, hebrew=True)
    assignment = publish(lecturer, api, "2099-01-01")
    page.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
    page.click("#open-submit-popup")
    names = [f"קובץ ארוך מאוד עם שם בעברית ובאנגלית long_name_{n}.py" for n in range(6)]
    page.set_input_files("#student-file-upload", files=[{"name": name, "mimeType": "text/plain", "buffer": b"x = 1"} for name in names])
    assert page.evaluate("() => [...document.querySelectorAll('.pending-files .file-name')].every(name => name.scrollWidth <= name.clientWidth + 1)")
    page.set_input_files("#student-file-upload", files=[{"name": "IMG_1.heic", "mimeType": "image/heic", "buffer": b"x"}])
    page.wait_for_function("() => { const r = document.querySelector('#submit-progress').getBoundingClientRect(); return r.height > 10 && r.top >= 0 && r.bottom <= innerHeight + 1; }")
    assert page.evaluate("SC_I18N.t('✕ empty.py is empty')") == "✕ הקובץ empty.py ריק"
    assert page.evaluate("SC_I18N.t('✓ 3 students added')") == "✓ 3 סטודנטים נוספו"


def test_whoever_writes_a_reply_stays_there_when_the_lecture_ends(people, api, classroom):
    page = people(STUDENT, phone=True, hebrew=True)
    api(page, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "למה ArrayList<Integer> ולא int[] או C++?"})
    open_lecture(page, classroom.id)
    assert page.text_content(".forum-post p").count("\u2066") == 3  # the signs stay on their side of the word
    page.click(".forum-post > .sc-text-btn")
    page.keyboard.type("The answer is")
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    page.wait_for_function("() => !currentSessionIsActive")
    expect(page.locator("#tab-forum")).to_have_attribute("aria-selected", "true")
    expect(page.locator(".sc-inline-reply textarea")).to_be_focused()
    page.reload()
    page.click("#tab-forum")
    expect(page.locator(".sc-inline-reply textarea")).to_have_value("The answer is")


# ---- The lecturer ----
def test_a_long_list_of_students_is_not_cut(people, api):
    page = people("lecturer@example.com", hebrew=True)
    open_tab(page, "students")
    page.evaluate("addStudents()")
    page.fill("#ask-lines", "one@uni.ac.il")
    page.keyboard.press("Escape")
    expect(page.locator("#sure-title")).to_contain_text("לסגור בלי להוסיף?")
    page.click("#sure-no")
    page.fill("#ask-lines", "")
    page.evaluate("""() => { const field = document.querySelector('#ask-lines'); field.focus();
        document.execCommand('insertText', false, Array.from({length: 150}, (_, n) => `student.number${String(n).padStart(3, '0')}@post.university.ac.il`).join('\\n')); }""")
    page.click("#ask-submit")
    expect(page.locator(TOAST)).to_contain_text("150")
    assert sum(row["email"].startswith("student.number") for row in api(page, "GET", f"/api/courses/{COURSE}/students")) == 150


def parts(*titles):
    return [{"title": title, "items": [{"name": f"Text of {title}", "detail": ""}]} for title in titles]


def test_two_windows_never_save_over_another_part_of_the_course_page(people, api):
    page = people("lecturer@example.com")
    path = f"/api/courses/{COURSE}/page"
    api(page, "PUT", path, {"published": True, "sections": parts("About", "Weeks", "Grades")})
    open_tab(page, "page")
    page.click("[aria-label='Edit Weeks']")
    page.fill(".cp-edit textarea", "New weeks")
    api(page, "PUT", path, {"published": True, "sections": parts("Weeks", "Grades")})  # the other window removed a part
    page.evaluate("announceCourse()")
    page.wait_for_timeout(300)
    page.click(".cp-edit button[type=submit]")
    expect(page.locator(TOAST)).to_contain_text("changed in another window")
    expect(page.locator(".cp-edit textarea")).to_have_value("New weeks")
    page.click(".cp-edit >> text=Cancel")
    expect(page.locator("[aria-label='Edit About']")).to_have_count(0)
    page.click("[aria-label='Edit Weeks']")
    page.fill(".cp-edit textarea", "New weeks")
    page.reload()  # what was typed outlives a reload
    expect(page.locator(".cp-edit textarea")).to_have_value("New weeks")
    page.click(".cp-edit button[type=submit]")
    expect(page.locator(".cp-edit")).to_have_count(0)
    assert [(part["title"], part["items"][0]["name"]) for part in api(page, "GET", path)["sections"]] == [("Weeks", "New weeks"), ("Grades", "Text of Grades")]


def test_two_windows_that_edit_one_assignment(people, api):
    page, other = people("lecturer@example.com"), people("lecturer@example.com")
    assignment = publish(page, api, "2099-01-01")
    for window in (page, other):
        window.evaluate("id => openAssignmentView(id, 'Build a stack')", assignment)
        window.wait_for_function("() => currentAssignmentDetails")
        window.evaluate("openEditAssignment()")
    other.fill("#edit-assignment-title", "Build a queue")
    other.click("#edit-assignment-save")
    expect(other.locator(TOAST)).to_contain_text("Assignment updated")
    page.fill("#edit-assignment-description", "Write it in Java")
    page.reload()
    page.wait_for_function("() => currentAssignmentDetails")
    page.evaluate("openEditAssignment()")
    expect(page.locator("#edit-assignment-title")).to_have_value("Build a queue")  # the words belonged to an older version
    page.fill("#edit-assignment-description", "Write it in C")
    other.evaluate("openEditAssignment()")
    other.fill("#edit-assignment-title", "Build a tree")
    other.click("#edit-assignment-save")
    expect(other.locator(TOAST)).to_contain_text("Assignment updated")
    page.click("#edit-assignment-save")
    expect(page.locator("#edit-assignment-error")).to_contain_text("changed in another window")
    assert api(page, "GET", f"/api/assignments/{assignment}")["title"] == "Build a tree"
    page.wait_for_timeout(300)
    page.click("#edit-assignment-save")  # now knowingly
    expect(page.locator("#edit-assignment-overlay")).to_be_hidden()
    assert api(page, "GET", f"/api/assignments/{assignment}")["description"] == "Write it in C"


def test_a_trial_course_never_says_that_students_were_told(people, api):
    page = people("lecturer@example.com")
    course = api(page, "POST", "/api/courses", {"title": "Trial", "trial": True})["course_id"]
    page.request.post(page.url.split("/#")[0].rstrip("/") + f"/api/courses/{course}/assignments",
                      multipart={"title": "First", "description": "Write it", "due_date": "2099-01-01"})
    page.evaluate("id => openAssignmentView(id, 'First')", api(page, "GET", f"/api/courses/{course}/assignments")[0]["id"])
    page.wait_for_function("() => currentAssignmentDetails")
    page.evaluate("openEditAssignment()")
    expect(page.locator("#edit-assignment-tells")).to_be_hidden()
    page.fill("#edit-assignment-title", "Second")
    page.click("#edit-assignment-save")
    expect(page.locator(TOAST)).to_have_text("✓ Assignment updated")


def test_back_from_a_lecture_that_was_prepared_goes_to_the_course(people, api, classroom):
    title = "Java: מחלקות, ירושה ו-Generics"
    page = people("lecturer@example.com", hebrew=True)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    draft = api(page, "POST", f"/api/courses/{COURSE}/drafts", {"title": title})["id"]
    course_of(page)
    page.evaluate("id => SCDrafts.open(id)", draft)
    expect(page.locator("#draft-title")).to_have_text("\u200f" + title)  # the mark keeps the order of the words
    page.click("#btn-start-draft")
    page.click("#sure-yes")
    page.wait_for_selector("#session-view-section:not(.hidden)")
    expect(page.locator("#lecture-title-custom")).to_have_text("\u200f" + title)
    page.evaluate("saveSessionSummary()")
    expect(page.locator(TOAST)).to_contain_text("הסיכום הוסר")
    page.go_back()
    page.wait_for_selector("#course-view-section:not(.hidden)")
    page.wait_for_timeout(400)
    expect(page.locator("#app-toast.show.error")).to_have_count(0)
    page.evaluate("renameCurrentCourse()")
    expect(page.locator("#course-view-section .title-edit input")).to_have_attribute("maxlength", "100")
