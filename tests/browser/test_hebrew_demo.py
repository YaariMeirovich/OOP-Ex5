"""A demo that was started in Hebrew opens in Hebrew, and the visitor's own choice wins."""
import pytest
from tests.browser.conftest import Server, open_lecture, sideways


@pytest.fixture
def server():
    running = Server(DEMO_LANGUAGE="he")
    yield running
    running.stop()


def test_the_page_starts_in_hebrew_and_remembers_another_choice(people, server):
    visitor = people()  # an English browser
    assert visitor.get_attribute("html", "dir") == "rtl"
    visitor.get_by_text("כניסה כמרצה").first.wait_for()
    assert visitor.evaluate("localStorage.getItem('smartclass-lang')") is None  # nobody chose yet
    visitor.locator(".login-lang").click()
    for path in ("/", "/projector"):
        visitor.goto(server.url + path)
        assert visitor.get_attribute("html", "dir") == "ltr", path
    visitor.goto(server.url)
    visitor.locator(".login-lang").click()
    visitor.reload()
    assert visitor.get_attribute("html", "dir") == "rtl"


def test_the_people_and_the_course_are_hebrew(people):
    student = people("student@example.com", phone=True)
    student.locator("#courses-list").get_by_text("מבוא למדעי המחשב").wait_for()
    assert student.inner_text("#dashboard-user-name") == "נועם אלון"
    assert sideways(student) == 0


def test_a_lecture_without_a_name_keeps_the_space_before_its_number(people, api):
    lecturer = people("lecturer@example.com")
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": "CRS-101"})["session_id"]
    open_lecture(lecturer, lecture)
    lecturer.wait_for_function("id => document.querySelector('#lecture-title').innerText.replace('\\u00a0', ' ').includes(`הרצאה ${id}`)", arg=lecture)
