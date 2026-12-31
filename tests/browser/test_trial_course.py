"""A trial course on the real page: it is chosen when the course is created, and names and emails are pasted from Excel."""
import pytest

from .conftest import sideways

LINES = "שם פרטי\tשם משפחה\tת.ז.\tמייל\nנועה\tלוי\t123456789\tnoa.levi@school.ac.il\nDan\tBar\t\tdan.bar@school.ac.il"


@pytest.mark.parametrize("hebrew, phone", [(True, False), (True, True), (False, False)])
def test_create_paste_and_see_the_names(people, hebrew, phone):
    page = people("lecturer@example.com", hebrew=hebrew, phone=phone)
    page.locator("#btn-new-course").click()
    page.locator("#ask-input").fill("OOP")
    page.locator("#ask-tick").click()
    assert page.locator("#ask-tick-box").is_checked()
    page.locator("#ask-submit").click()
    page.wait_for_selector("#course-trial:visible")
    assert ("קורס ניסיון" if hebrew else "Trial course") in page.locator("#course-trial").inner_text()
    assert page.locator("#past-sessions-list .course-empty").is_visible()  # not an empty page
    page.locator('#course-tabs [data-go="students"]').click()
    assert not page.locator("#course-link").is_visible() and not page.locator("#course-code").is_visible()
    page.locator("#btn-add-student").click()
    assert not page.locator("#ask-tick").is_visible()
    page.locator("#ask-lines").fill(LINES.split("\n", 1)[1])
    page.locator("#ask-submit").click()
    page.wait_for_function("() => document.querySelectorAll('#course-students-list .roster-name').length === 2")
    assert set(page.locator(".roster-name").all_inner_texts()) == {"נועה לוי", "Dan Bar"}
    assert "123456789" not in page.content() and not page.locator(".roster-waiting").count()
    assert not sideways(page)
    page.reload()
    page.wait_for_selector("#course-trial:visible")
