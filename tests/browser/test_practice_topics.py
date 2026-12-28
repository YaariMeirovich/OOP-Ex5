"""The practice zone in a real page with the AI: topics that become clear, new questions on their way, and hints. Google is replaced."""
from pathlib import Path

import pytest
from playwright.sync_api import expect

from backend.core.example_texts import EN
from tests.browser.conftest import COURSE, open_lecture, sideways
from tests.browser.test_practice_chat import server  # noqa: F401  (the server with a stand-in for Google)

STUDENT = "student@example.com"


@pytest.fixture
def marked(people, api, classroom, server):  # noqa: F811
    """A lecture that ended. The student marked slides 2 and 3."""
    deck = EN.slides.read_bytes()  # three real slides about stacks, because the questions are made from their words
    assert classroom.lecturer.request.post(f"{server.url}/api/sessions/{classroom.id}/slides", multipart={
        "file": {"name": "stacks.pdf", "mimeType": "application/pdf", "buffer": deck}}).ok
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    student = people(STUDENT, phone=True, hebrew=True)
    for slide in (2, 3):
        api(student, "POST", f"/api/sessions/{classroom.id}/lost", {"lost": True, "slide": slide})
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    return student


def open_practice(page):
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#course-tabs [data-go=practice]")
    page.wait_for_selector(".pr-questions")


def test_a_topic_is_practiced_and_becomes_clear(marked, server):  # noqa: F811
    page, slow = marked, Path(server.data, "slow.txt")
    open_practice(page)
    expect(page.locator(".pr-stuck h3")).to_have_text("מה עוד לא הבנתי")
    expect(page.locator(".pr-stuck .topic")).to_have_count(2)
    slow.touch()
    page.click(".topic >> nth=0 >> button:has-text('תרגול')")
    # The page says at once that something happens, and the other topic can still be marked.
    expect(page.locator(".pr-writing[role=status]")).to_contain_text("ה-AI כותב 3 שאלות חדשות")
    page.click(".topic >> nth=1 >> .pr-clear")
    expect(page.locator(".pr-stuck .pr-count")).to_have_text("הבנתם 1 מתוך 2")
    expect(page.locator(".pr-writing")).to_be_visible()
    slow.unlink()
    expect(page.locator(".pr-arrived")).to_contain_text("3 שאלות חדשות מוכנות")
    expect(page.locator(".pr-step.is-new")).to_have_count(3)
    expect(page.locator(".pr-card h3")).to_have_text("New question 1")
    # A right answer about slide 2 closes the topic too.
    page.click(".pr-option:has-text('yes')")
    expect(page.locator(".pr-stuck h3")).to_have_text("✓ הבנתם את כל הנושאים שסימנתם")
    expect(page.locator(".pr-step[aria-current]")).to_have_text("✓")
    expect(page.locator(".pr-questions .pr-count")).to_have_text("פתרתם 1 מתוך 3")
    assert sideways(page) <= 0


def test_the_form_opens_beside_its_button_and_a_failure_can_be_tried_again(marked, server):  # noqa: F811
    page, down = marked, Path(server.data, "down.txt")
    open_practice(page)
    page.click("button:has-text('כתבו לי שאלות')")
    expect(page.locator("#practice-source")).to_be_focused()
    down.touch()
    page.click(".pr-new button[type=submit]")
    expect(page.locator(".pr-writing.failed")).to_contain_text("Gemini לא ענה", timeout=20_000)
    down.unlink()
    page.click(".pr-writing.failed button")
    expect(page.locator(".pr-step")).to_have_count(3)
    page.click(".pr-add")
    expect(page.locator(".pr-add")).to_have_attribute("aria-expanded", "true")
    page.click(".pr-add")
    expect(page.locator(".pr-new")).to_have_count(0)


def test_a_hint_helps_without_the_answer(marked, server):  # noqa: F811
    page = marked
    open_practice(page)
    page.click(".topic >> nth=0 >> button:has-text('תרגול')")
    page.wait_for_selector(".pr-option")
    page.click("button:has-text('נתקעתי, אפשר רמז?')")
    expect(page.locator(".pr-hint")).to_have_text("רמז 1נסו לחשוב איזה פריט נמצא למעלה.")
    page.click("button:has-text('עוד רמז')")
    expect(page.locator(".pr-hint")).to_have_count(2)
    page.click("button:has-text('עוד רמז')")
    expect(page.locator(".pr-hint")).to_have_count(3)
    expect(page.locator(".pr-ask-hint")).to_have_count(0)
    assert page.locator(".pr-solution").count() == 0 and sideways(page) <= 0


def test_the_marked_slides_of_a_lecture_lead_to_the_practice(marked, classroom):
    page = marked
    open_lecture(page, classroom.id)
    page.click("#my-marks .btn-ink")
    expect(page.locator("#course-view-section #practice")).to_be_visible()
    expect(page.locator(".pr-arrived")).to_be_visible(timeout=20_000)
