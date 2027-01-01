"""Bad Wi-Fi in class: the server saved it, the answer was lost on the way, and the person presses again."""
import pytest

from .conftest import COURSE, open_lecture


def lose_one_answer(page, address):
    """The next request to this address reaches the server, and its answer never reaches the page."""
    def lose(route):
        if route.request.method != "POST" or lost:
            return route.fallback()
        lost.append(route.fetch().status)
        route.abort("connectionreset")
    lost = []
    page.route(address, lose)
    return lost


def test_a_question_sent_again_is_saved_once(people, api, classroom):
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    phone.click("#tab-forum")
    lost = lose_one_answer(phone, "**/forum")
    phone.fill("#session-forum-input", "Why a stack?")
    phone.click(".forum-composer button[type=submit]")
    phone.wait_for_selector("#app-toast.show")
    assert lost == [200]
    phone.click(".forum-composer button[type=submit]")
    phone.wait_for_function("document.querySelector('#session-forum-input').value === ''")
    assert [post["message"] for post in api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/forum")] == ["Why a stack?"]
    # The same words later are a new question, because nothing was lost this time.
    phone.fill("#session-forum-input", "Why a stack?")
    phone.click(".forum-composer button[type=submit]")
    phone.wait_for_function("document.querySelector('#session-forum-input').value === ''")
    assert len(api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/forum")) == 2


@pytest.mark.parametrize("path, body, listed", [
    ("/api/courses", {"title": "Algorithms", "trial": False}, "/api/courses"),
    (f"/api/courses/{COURSE}/drafts", {}, f"/api/courses/{COURSE}/drafts"),
])
def test_what_a_lecturer_creates_again_is_created_once(people, api, path, body, listed):
    page = people("lecturer@example.com")
    before = len(api(page, "GET", listed))
    lost = lose_one_answer(page, f"**{path}")
    send = "([path, json]) => api(path, {method: 'POST', json}).then(JSON.stringify, error => 'lost: ' + error.message)"
    assert page.evaluate(send, [path, body]).startswith("lost:") and lost == [200]
    again = page.evaluate(send, [path, body])
    assert not again.startswith("lost:"), again
    assert len(api(page, "GET", listed)) == before + 1
