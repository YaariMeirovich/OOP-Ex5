"""Ask to go over it in class, in real browsers: the student's list, the lecturer's suggestion, the plan, and back."""
import pytest

from tests.browser.conftest import COURSE, sideways
from tests.browser.test_another_look import course, end, FOCUSED, PANEL, ROW, said

STUDENTS = ("student@example.com", "student2@example.com", "student3@example.com")
ASK, HE = ".al-ask .btn", {
    "ask": "לבקש לחזור על זה בשיעור", "note": "המרצה רואה רק כמה סטודנטים ביקשו, בלי שמות, ורק אם ביקשו לפחות 3.",
    "asked": "ביקשתם לחזור על זה בשיעור", "back": "ביטול הבקשה", "planned": "מתוכנן לשיעור הבא"}


def open_list(page):
    course(page)
    if page.get_attribute(PANEL, "aria-expanded") == "false":
        page.click(PANEL)
    page.wait_for_selector(ROW)


def not_yet(page):
    page.click(ROW)
    page.locator(".al-choice .btn").nth(1).click()
    page.wait_for_selector(".al-body", state="detached")
    page.wait_for_selector(ASK)


def test_from_the_third_request_to_the_plan_and_back(people, api, classroom):
    classroom.slides(3)
    phone = people(STUDENTS[0], phone=True, hebrew=True)
    phone.set_viewport_size({"width": 360, "height": 740})
    api(phone, "PUT", f"/api/sessions/{classroom.id}/notes/2", {"text": "", "bookmark": True, "version": 0})
    end(api, classroom)
    path = f"/api/sessions/{classroom.id}/another-look/2/ask"
    api(people(STUDENTS[1]), "PUT", path)
    sent = []
    phone.on("request", lambda request: sent.append(request.url) if request.url.endswith("/ask") else None)
    open_list(phone)
    assert phone.locator(".al-ask").count() == 0
    not_yet(phone)
    assert phone.inner_text(ASK) == HE["ask"] and HE["note"] in phone.inner_text(".al-ask") and sent == []
    assert phone.locator(ASK).bounding_box()["height"] >= 44 and sideways(phone) == 0
    phone.keyboard.press("Tab")  # the focus was on the row
    assert phone.evaluate(FOCUSED).startswith("ask:")
    phone.keyboard.press("Enter")
    phone.wait_for_selector(f".al-ask:has-text('{HE['asked']}')")
    said(phone, HE["asked"])
    assert len(sent) == 1 and phone.inner_text(".al-ask button") == HE["back"] and phone.evaluate(FOCUSED).startswith("ask:")
    assert not any(digit in phone.inner_text(".al-ask") for digit in "0123456789")  # nothing about the others

    lecturer = classroom.lecturer
    lecturer.evaluate("SC_I18N.toggle()")
    course(lecturer)
    assert lecturer.locator(".pl-suggestions").count() == 0  # two students: not even a hint
    api(people(STUDENTS[2]), "PUT", path)
    course(lecturer)
    row = lecturer.locator(".pl-suggestions li")
    row.wait_for()
    asked = lecturer.inner_text(".pl-asked")
    assert "3 סטודנטים ביקשו לחזור על זה" in asked and "שקופית 2" in asked  # one topic is named at the top of the page
    lecturer.click(".pl-asked button")
    assert lecturer.evaluate("Boolean(document.activeElement.closest('.pl-suggestions'))")
    assert "3 סטודנטים ביקשו לחזור על זה" in row.inner_text() and "בקשות של סטודנטים" in row.inner_text()
    row.locator("button").click()
    lecturer.wait_for_selector(".pl-plan li")
    assert lecturer.locator(".pl-asked").count() == 0
    parts = lecturer.locator(".rn-plan .rn-list > li").count()
    lecturer.click(".pl-plan [data-key^=part]")  # one press puts the topic into the parts of the class
    lecturer.wait_for_selector(".pl-plan .pl-note:has-text('נמצא בחלקי השיעור')")
    assert lecturer.locator(".rn-plan .rn-list > li").count() == parts + 1
    open_list(phone)
    assert HE["planned"] not in phone.inner_text("#course-view-section")  # the plan is private until it is shared
    lecturer.click(".pl-class .btn-marker")
    lecturer.click(".pl-form button[type=submit]")
    lecturer.wait_for_selector(".pl-totals")
    open_list(phone)
    assert HE["planned"] in phone.inner_text(".al-ask") and HE["planned"] in phone.inner_text("[data-key=practiceagain]")
    assert sideways(phone) == 0


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_a_request_is_taken_back_by_its_button_and_by_clear_now(people, api, classroom, hebrew):
    classroom.slides(3)
    phone = people(STUDENTS[0], phone=True, hebrew=hebrew)
    end(api, classroom)
    data = f"/api/courses/{COURSE}/another-look"
    requests = lambda: api(phone, "GET", data)["lectures"][0]["requests"]  # noqa: E731
    phone.evaluate("([session, course]) => SCAgain.remember({session, course, title: '', slide: 2})", [classroom.id, COURSE])
    open_list(phone)
    not_yet(phone)
    phone.click(ASK)
    phone.wait_for_selector(".al-ask .al-mark")
    assert requests() == [2]
    phone.click(".al-ask .sc-text-btn")
    phone.wait_for_selector(ASK)
    said(phone, "הבקשה בוטלה" if hebrew else "Your request was taken back")
    assert requests() == []
    phone.click(ASK)
    phone.wait_for_selector(".al-ask .al-mark")
    phone.click(ROW)
    phone.locator(".al-choice .btn").first.click()
    phone.wait_for_selector(".al-cleared")
    assert ("הבקשה בוטלה" if hebrew else "Your request was taken back") in phone.inner_text(".al-cleared")
    assert requests() == []
    phone.locator(".al-cleared .btn").click()
    phone.wait_for_selector(ROW)
    assert requests() == []  # Undo never asks by itself


def test_a_request_stays_in_the_list_after_the_mark_of_the_phone_is_gone(people, api, classroom):
    classroom.slides(3)
    phone = people(STUDENTS[0], phone=True)
    end(api, classroom)
    api(phone, "PUT", f"/api/sessions/{classroom.id}/another-look/3/ask")
    open_list(phone)
    assert "You asked to go over it in class" in phone.inner_text(".al-item") and "lost" not in phone.inner_text(".al-item")
    phone.click(".al-ask .sc-text-btn")
    phone.wait_for_selector(".al-done")
    assert phone.evaluate(FOCUSED) == "study-again"


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_after_the_class_went_back_to_it_the_student_says_if_it_is_clear(people, api, classroom, hebrew):
    """The circle closes on the phone: asked, taught again, clear. "Not yet" opens the way to ask again."""
    classroom.slides(3)
    phone = people(STUDENTS[0], phone=True, hebrew=hebrew)
    others = [people(email) for email in STUDENTS[1:]]
    end(api, classroom)
    phone.evaluate("([session, course]) => SCAgain.remember({session, course, title: '', slide: 2})", [classroom.id, COURSE])
    for page in (phone, *others):
        api(page, "PUT", f"/api/sessions/{classroom.id}/another-look/2/ask")
    lecturer = classroom.lecturer
    topic = next(item for item in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["suggestions"] if item["kind"] == "asked")
    item = api(lecturer, "POST", f"/api/courses/{COURSE}/plan", {"kind": topic["kind"], "source_id": topic["source_id"], "label": topic["label"]})
    course(phone)
    assert phone.locator(".al-clear-now").count() == 0
    api(lecturer, "PATCH", f"/api/plan/{item['id']}", {"done": True})

    open_list(phone)
    assert ("חזרנו בכיתה על שקופית אחת. עכשיו זה ברור?" if hebrew else "The class went back to 1 slide. Clear now?") in phone.inner_text("[data-key=practiceagain]")
    phone.click("[data-key^='no:']")
    phone.wait_for_selector(ASK)
    assert phone.evaluate(FOCUSED).startswith("ask:")
    phone.reload()  # the answer is kept: the page does not ask the same question again
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    open_list(phone)
    assert phone.locator(".al-clear-now").count() == 0 and phone.locator(ROW).count() == 1
    phone.click(ROW)
    phone.locator(".al-choice .btn").first.click()
    phone.wait_for_selector(".al-cleared")
    assert phone.locator("[data-key=practiceagain]").count() == 0
    assert sideways(phone) == 0


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_the_question_of_a_hard_slide_is_asked_again_and_compared(people, api, classroom, hebrew):
    """The class got a question about slide 2, most were wrong, and the slide returns. One press fills the same question in."""
    classroom.slides(3)
    lecturer, students = classroom.lecturer, [people(email, phone=True) for email in STUDENTS]
    question = {"question": "Which item leaves first?", "options": ["The first one in", "The last one in"], "correct_option": 1}
    lecture = f"/api/sessions/{classroom.id}"
    api(lecturer, "POST", f"{lecture}/slide", {"slide": 2})
    for page in students:
        api(page, "POST", f"{lecture}/lost", {"lost": True})
    check = api(lecturer, "POST", f"{lecture}/check", {"slide": 2, **question})["poll_id"]
    for page, option in zip(students, (0, 0, 1)):
        api(page, "POST", f"/api/polls/{check}/vote", {"option": option})
    api(lecturer, "POST", f"/api/polls/{check}/close")
    api(lecturer, "POST", f"/api/checks/{check}/decide", {"decision": "next"})
    end(api, classroom)
    if hebrew:
        lecturer.evaluate("SC_I18N.toggle()")
    course(lecturer)
    lecturer.click(".pl-plan [data-key^=again]")  # the evening before: a part of the class
    lecturer.wait_for_selector(".rn-plan .rn-list >> text=Which item leaves first?")
    assert lecturer.locator(".pl-plan [data-key^=again]").count() == 0

    new = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    lecturer.evaluate("id => openLecture(id)", new)
    lecturer.click("#lecture-plan summary")
    lecturer.click("#lecture-plan [data-key^=again]")  # or in class, without a part
    assert lecturer.input_value("#poll-question") == question["question"] and lecturer.input_value("#poll-correct") == "The last one in"
    lecturer.click("#poll-compose-form button[type=submit]")
    lecturer.wait_for_selector("#session-polls-list >> text=Which item leaves first?")
    poll = api(lecturer, "GET", f"/api/sessions/{new}/polls")[0]["poll_id"]
    for page in students:
        api(page, "POST", f"/api/polls/{poll}/vote", {"option": 1})
    api(lecturer, "POST", f"/api/polls/{poll}/close")
    last, now = (("בפעם הקודמת, תשובות נכונות: 1 מתוך 3 בהצבעה הראשונה", "עכשיו, תשובות נכונות: 3 מתוך 3 בהצבעה הראשונה") if hebrew
                 else ("Last time: first vote 1 of 3 correct", "Now: first vote 3 of 3 correct"))
    lecturer.wait_for_function("words => document.querySelector('#lecture-plan .pl-trend')?.textContent.includes(words)", arg=now)
    assert last in lecturer.inner_text("#lecture-plan .pl-trend") and lecturer.locator("#lecture-plan [data-key^=again]").count() == 0
    assert sideways(lecturer) == 0


@pytest.mark.parametrize("way", ["yes", "not yet, asked again, then clear"])
def test_a_student_who_only_asked_also_says_if_it_is_clear(people, api, classroom, way):
    """No mark on this phone (another browser, or after signing out): the request itself brings the question."""
    classroom.slides(3)
    phone, others = people(STUDENTS[0], phone=True), [people(email) for email in STUDENTS[1:]]
    end(api, classroom)
    for page in (phone, *others):
        api(page, "PUT", f"/api/sessions/{classroom.id}/another-look/2/ask")
    lecturer = classroom.lecturer
    topic = next(item for item in api(lecturer, "GET", f"/api/courses/{COURSE}/next-class")["suggestions"] if item["kind"] == "asked")
    item = api(lecturer, "POST", f"/api/courses/{COURSE}/plan", {"kind": topic["kind"], "source_id": topic["source_id"], "label": topic["label"]})
    api(lecturer, "PATCH", f"/api/plan/{item['id']}", {"done": True})
    open_list(phone)
    assert "Is it clear now?" in phone.inner_text(".al-ask")
    if way == "yes":
        phone.click("[data-key^='yes:']")
    else:
        phone.click("[data-key^='no:']")
        phone.click(ASK)
        phone.wait_for_selector(".al-ask .al-mark")
        phone.locator(".al-choice .btn").first.click()
    phone.wait_for_selector(".al-done")  # before any reload
    phone.reload()
    phone.wait_for_selector("#course-view-section:not(.hidden)")
    course(phone)
    assert phone.locator(ROW).count() == 0  # the answer is kept


def test_the_menu_stays_readable_after_leaving_a_live_lecture(classroom):
    lecturer = classroom.lecturer
    lecturer.set_viewport_size({"width": 1366, "height": 768})
    lecturer.evaluate("id => openLecture(id)", classroom.id)
    lecturer.wait_for_selector("#session-header.live")
    course(lecturer)
    colour = lambda: lecturer.evaluate("getComputedStyle(document.querySelector('.topbar')).color")  # noqa: E731
    there = colour()
    lecturer.reload()
    lecturer.wait_for_selector("#course-view-section:not(.hidden)")
    assert there == colour()
