"""The chat of the practice zone in a real page. Google is replaced: the first model is busy, and its backup answers."""
import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

from tests.browser.conftest import COURSE, Server, agree, sideways

STUDENT, STUDENT2 = "student@example.com", "student2@example.com"


@pytest.fixture
def server():
    class WithGoogle(Server):
        app = "tests.browser.ai_app:app"
    running = WithGoogle(GEMINI_API_KEY="test-key", DEMO_USE_SERVICES="1")
    yield running
    running.stop()


def open_chat(page):
    page.evaluate("id => openCourseView(id)", COURSE)
    page.click("#course-tabs [data-go=practice]")
    page.click(".pr-part[data-part=chat]")
    page.wait_for_selector(".chat-form")


def asked(server):
    return [json.loads(line) for line in Path(server.data, "asked.jsonl").read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_student_asks_and_the_backup_model_answers(people, server, phone):
    page = people(STUDENT, phone=phone, hebrew=True)
    open_chat(page)
    expect(page.locator(".chat-welcome h3")).to_have_text("מה לא ברור?")
    assert not page.is_visible(".pr-body")  # one part at a time
    page.fill(".chat-form textarea", "מה זה stack?")
    if phone:
        page.click(".chat-form button")
    else:
        page.press(".chat-form textarea", "Enter")
    answer = page.locator(".by-ai:not(.is-thinking) .chat-words")
    expect(answer.locator("strong")).to_have_text("האחרון שנכנס יוצא ראשון")
    expect(answer.locator("pre")).to_contain_text("stack.pop()")
    assert answer.locator("p").first.evaluate("p => getComputedStyle(p).direction") == "rtl"
    assert "`" not in answer.inner_text() and "**" not in answer.inner_text()
    assert page.input_value(".chat-form textarea") == "" and sideways(page) <= 0
    assert [call["model"] for call in asked(server)] == ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
    # A ready question continues the same chat, in the language of the page.
    page.click(".chat-idea:has-text('אפשר דוגמה?')")
    expect(page.locator(".by-ai:not(.is-thinking)")).to_have_count(2)
    last = asked(server)[-1]
    assert [row["role"] for row in last["contents"]] == ["user", "model", "user"]
    assert last["contents"][-1]["parts"] == [{"text": "אפשר דוגמה?"}]
    # It is still there after a reload, and a new chat empties it.
    page.reload()
    page.wait_for_selector("#dashboard-section:not(.hidden), #course-view-section:not(.hidden)")
    open_chat(page)
    expect(page.locator(".by-me")).to_have_count(2)
    page.click("button:has-text('צ\\'אט חדש')")
    assert "יימחקו" in agree(page)
    expect(page.locator(".chat-welcome")).to_be_visible()
    # The questions wait in their own part.
    page.click(".pr-part[data-part=questions]")
    assert not page.is_visible(".pr-chat") and page.is_visible(".pr-body")


def test_a_question_is_not_lost(people, server):
    page = people(STUDENT)
    open_chat(page)
    Path(server.data, "down.txt").touch()
    page.fill(".chat-form textarea", "What is a queue?")
    page.click(".chat-form button")
    expect(page.locator(".pr-chat [role=alert]")).to_have_text("Gemini did not answer. Try again in a minute")
    assert page.input_value(".chat-form textarea") == "What is a queue?" and page.locator(".by-me").count() == 0
    Path(server.data, "down.txt").unlink()
    # While the AI writes, the question is on the screen, and a second one cannot be sent.
    slow = Path(server.data, "slow.txt")
    slow.touch()
    page.click(".chat-form button")
    expect(page.locator(".is-thinking")).to_be_visible()
    expect(page.locator(".by-me")).to_have_text("YouWhat is a queue?")
    expect(page.locator(".chat-form button")).to_be_disabled()
    page.fill(".chat-form textarea", "And a list?")
    slow.unlink()
    expect(page.locator(".by-ai:not(.is-thinking)")).to_have_count(1)
    assert page.input_value(".chat-form textarea") == "And a list?"  # typed meanwhile
    page.reload()
    page.wait_for_selector("#dashboard-section:not(.hidden), #course-view-section:not(.hidden)")
    open_chat(page)
    assert page.input_value(".chat-form textarea") == "And a list?"


def test_another_student_on_the_same_computer_sees_nothing(people, server):
    page = people(STUDENT)
    open_chat(page)
    page.click(".chat-idea >> nth=0")
    expect(page.locator(".by-ai:not(.is-thinking)")).to_have_count(1)
    other = people(STUDENT2)
    open_chat(other)
    expect(other.locator(".chat-welcome")).to_be_visible()
    page.evaluate("logout()")
    page.wait_for_selector("#login-section:not(.hidden), #email-input:visible")
    assert "stack.pop" not in page.locator("#practice").text_content()
