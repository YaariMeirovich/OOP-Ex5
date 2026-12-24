"""A student who lost the connection, stopped early or missed the lecture finds the place to continue."""
import pytest

from tests.browser.conftest import COURSE, open_lecture, sideways


@pytest.mark.parametrize("hebrew", [False, True])
def test_continue_from_the_first_slide_that_was_not_opened(people, api, classroom, hebrew):
    lecturer, phone, other = classroom.lecturer, people("student@example.com", phone=True, hebrew=hebrew), people("student2@example.com", phone=True)
    classroom.slides()
    open_lecture(phone, classroom.id)
    phone.wait_for_selector("#live-stage img")
    phone.context.set_offline(True)
    for slide in (2, 3, 4):
        api(lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": slide})
    phone.context.set_offline(False)
    phone.reload()
    phone.wait_for_selector("#lecture-resume .rs-numbers")
    assert phone.inner_text("#lecture-resume .rs-numbers") .endswith("2–3")
    phone.click("#lecture-resume [data-key=go]")
    phone.wait_for_selector("#live-return")
    phone.wait_for_function("document.querySelector('#lecture-resume .rs-numbers').textContent.endsWith(' 3')")
    assert sideways(phone) == 0

    question = api(other, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Why is it empty?", "slide": 4})["id"]
    api(lecturer, "POST", f"/api/forum/{question}/replies", {"message": "Nothing was added yet"})
    api(lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    absent = people("student3@example.com", phone=True, hebrew=hebrew)
    absent.evaluate("id => openCourseView(id)", COURSE)
    absent.click(f"[data-key=go{classroom.id}]")  # from slide 1
    absent.wait_for_selector("#lecture-resume [data-key=go]")
    absent.click(f"#lecture-resume [data-key=answer{question}]")
    absent.wait_for_function("document.activeElement.innerText.includes('Why is it empty?')")
    absent.click("#lecture-resume [data-key=go]")
    absent.wait_for_function("document.querySelector('#lecture-resume [data-key=go]')?.textContent.includes('3')")
    absent.wait_for_timeout(2500)  # the opened slides are saved
    absent.evaluate("id => openCourseView(id)", COURSE)
    absent.wait_for_selector(f"[data-key=go{classroom.id}]")
    assert "3" in absent.inner_text(f"[data-key=go{classroom.id}]")
    assert sideways(absent) == 0
    absent.click(f"[data-key=done{classroom.id}]")
    absent.wait_for_selector(f"[data-key=go{classroom.id}]", state="detached")


def test_a_half_written_question_survives_a_reload(people, classroom):
    phone = people("student@example.com", phone=True)
    open_lecture(phone, classroom.id)
    phone.fill("#session-forum-input", "Why does the")
    phone.reload()
    phone.wait_for_function("document.querySelector('#session-forum-input').value === 'Why does the'")
    phone.click(".forum-composer button[type=submit]")
    phone.wait_for_selector(".fq-item, .forum-post, #session-forum-posts article")
    phone.reload()
    phone.wait_for_selector("#session-view-section:not(.hidden)")
    phone.wait_for_timeout(500)
    assert phone.input_value("#session-forum-input") == ""
