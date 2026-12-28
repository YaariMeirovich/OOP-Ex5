"""The "?" beside the title of every area: a window that explains the place, with a made-up example. It never asks the server."""
import re

import pytest
from playwright.sync_api import expect

from .conftest import COURSE, open_checkin, open_lecture, sideways

STUDENT, LECTURER = "student@example.com", "lecturer@example.com"


def read(page, area):
    """Open the help of an area, go through its whole example, and close it."""
    asked = []
    page.on("request", lambda request: asked.append(request.url) if request.method != "GET" else None)
    button = page.locator(f'.area-help[data-area="{area}"]:visible')
    expect(button).to_have_count(1)
    button.click()
    expect(page.locator("#area-help")).to_be_visible()
    assert page.locator("#area-help-can li").count() >= 2
    presses = page.locator("#area-help-example button")
    for _ in range(4):
        if not presses.count() or presses.first.inner_text() in ("Show it again", "שוב מההתחלה"):
            break
        presses.first.click()
    else:
        raise AssertionError(f"The example of {area} does not end")
    assert sideways(page) <= 0
    page.keyboard.press("Escape")
    expect(page.locator("#area-help")).to_be_hidden()
    expect(button).to_be_focused()
    assert not asked


@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_every_place_of_a_course_explains_itself(people, phone):
    for who, places in ((STUDENT, "lectures practice work page"), (LECTURER, "lectures work page students")):
        page = people(who, phone=phone, hebrew=True)
        read(page, "home")
        page.evaluate("id => openCourseView(id)", COURSE)
        for place in places.split():
            page.click(f'#course-tabs [data-go="{place}"]')
            read(page, place)


@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_every_part_of_a_lecture_explains_itself(people, api, classroom, phone):
    classroom.slides(3)
    lecturer, student = classroom.lecturer, people(STUDENT, phone=phone)
    open_checkin(student, classroom.id)
    read(student, "checkin")
    open_lecture(student, classroom.id)
    open_lecture(lecturer, classroom.id)
    for page, tabs in ((student, "forum polls"), (lecturer, "attendance forum polls")):
        read(page, "slides")
        for tab in tabs.split():
            page.click(f"#tab-{tab}")
            read(page, tab)
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    for page, tabs in ((student, "summary forum polls practice work"), (lecturer, "unclear summary forum polls attendance")):
        expect(page.locator("#tab-summary")).to_be_visible()
        for tab in tabs.split():
            page.click(f"#tab-{tab}")
            read(page, tab)
        # After class the same button speaks about slides that stay.
        page.click('.area-help[data-area="slides"]')
        expect(page.locator("#area-help-can")).to_contain_text("Go over them")
        page.click("#area-help-close")


def test_a_lecture_in_preparation_and_an_assignment(people, api):
    lecturer = people(LECTURER)
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.click("#btn-new-lecture")
    expect(lecturer.locator("#draft-body .panel").first).to_be_visible()
    read(lecturer, "draft")
    made = lecturer.request.post(lecturer.url.split("/#")[0].rstrip("/") + f"/api/courses/{COURSE}/assignments",
                                 multipart={"title": "Stack", "due_date": "2099-01-05", "description": "Build it"})
    assert made.ok, made.text()
    student = people(STUDENT)
    for page in (lecturer, student):
        page.evaluate("([course, id]) => { currentCourseId = course; openAssignmentView(id, 'Stack'); }", [COURSE, made.json()["assignment_id"]])
        read(page, "assignment")


def test_the_example_answers_a_right_and_a_wrong_choice(people):
    page = people(STUDENT)
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click('#course-tabs [data-go="practice"]')
    page.click('.area-help[data-area="practice"]')
    page.click("button.ah-option:has-text('5')")
    expect(page.locator(".ah-option.wrong")).to_have_text("5")
    expect(page.locator(".ah-option.right")).to_have_text("7")
    page.click("text=Show it again")
    page.click("button.ah-option:has-text('7')")
    expect(page.locator(".ah-option.right")).to_have_text("7")
    expect(page.locator(".ah-option.wrong")).to_have_count(0)
    # Back closes the window, and the page under it stays.
    page.go_back()
    expect(page.locator("#area-help")).to_be_hidden()
    expect(page.locator("#practice")).to_be_visible()


def test_every_text_has_hebrew(people):
    page = people(STUDENT, hebrew=True)
    texts = page.evaluate("""() => {
      const found = new Set(), kinds = new Set(['tile', 'words', 'note', 'code', 'slide', 'options', 'bars', 'good', 'wait']);
      const walk = value => { if (typeof value === 'string') { if (!kinds.has(value)) found.add(value); } else if (value && typeof value === 'object') Object.values(value).forEach(walk); };
      walk(AREA_HELP);
      return [...found].map(text => [text, SC_I18N.t(text)]);
    }""")
    assert len(texts) > 150
    missing = [text for text, hebrew in texts if re.search("[a-zA-Z]{2}", text) and "@" not in text and not re.search("[\u0590-\u05ff]", hebrew)]
    assert not missing
