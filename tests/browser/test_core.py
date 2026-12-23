"""Signing in, courses, attendance and live updates as people see them."""
import re
import time

import pytest

from .conftest import COURSE, open_lecture, read_qr, sideways


@pytest.mark.parametrize("phone", [False, True], ids=["desktop", "phone"])
@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_sign_in_with_code(people, phone, hebrew):
    page = people(phone=phone, hebrew=hebrew)
    page.fill("#email-input", "student@example.com")
    page.keyboard.press("Enter")
    page.wait_for_selector("#otp-box:not(.hidden)")
    code = re.search(r"\b\d{8}\b", page.inner_text("#login-section")).group()
    page.fill("#otp-input", "00000000" if code != "00000000" else "11111111")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('#login-msg').textContent.trim().length > 5")
    assert page.is_hidden("#dashboard-section")
    page.fill("#otp-input", code)
    page.keyboard.press("Enter")
    page.wait_for_selector("#dashboard-section:not(.hidden)")
    assert page.locator(".course-card").count() == 1
    assert ("קורס" in page.inner_text("#dashboard-section")) == hebrew
    assert sideways(page) <= 0
    page.reload()
    page.wait_for_selector("#dashboard-section:not(.hidden)")  # the cookie keeps the person signed in
    assert page.evaluate("document.cookie") == ""              # and scripts cannot read it


def test_course_id_only_asks_to_join(people, api):
    lecturer, outsider = people("lecturer@example.com"), people("outsider@example.com", phone=True)
    outsider.evaluate("openDialog('join-course-overlay', 'join-course-id')")
    outsider.fill("#join-course-id", COURSE)
    outsider.click("#join-course-submit")
    outsider.wait_for_function("!document.querySelector('#join-course-overlay').offsetParent")
    api(outsider, "GET", f"/api/courses/{COURSE}/overview", status=403)
    lecturer.evaluate("id => openCourseView(id)", COURSE)
    lecturer.wait_for_selector("#join-requests:not(.hidden)")
    assert "Not Enrolled" in lecturer.inner_text("#join-requests-list")
    lecturer.click("#join-requests-list button:has-text('Approve')")
    lecturer.wait_for_selector("#join-requests.hidden", state="attached")
    api(outsider, "GET", f"/api/courses/{COURSE}/overview")
    outsider.reload()
    outsider.wait_for_function("document.querySelectorAll('.course-card').length === 2")


def test_check_in_with_the_code_on_the_board(people, api, classroom):
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    link = read_qr(board, "#live-qr-img")
    assert "#checkin=" in link
    student = people("student@example.com", phone=True, path="/" + link.split("/", 3)[3])
    student.wait_for_selector(".checkin-card-msg.ok, .checkin-card.ok, .ok")
    people_in = lambda: api(board, "GET", f"/api/sessions/{classroom.id}/live-state")
    assert "student@example.com" in str(people_in())
    # Someone from another course with a photo of the same code is refused and told why.
    outsider = people("outsider@example.com", phone=True, path="/" + read_qr(board, "#live-qr-img").split("/", 3)[3])
    outsider.wait_for_selector("#checkin-overlay .problem")
    assert "outsider@example.com" not in str(people_in())


def test_photographed_code_expires(people, api, classroom):
    open_lecture(classroom.lecturer, classroom.id)
    link = read_qr(classroom.lecturer, "#live-qr-img")
    time.sleep(21)  # the longest time a code can live
    student = people("student2@example.com", phone=True, path="/" + link.split("/", 3)[3])
    student.wait_for_selector(".problem")
    assert "student2@example.com" not in str(api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/live-state"))


def test_slides_follow_and_catch_up_after_restart(people, api, server, classroom):
    classroom.slides(5)
    student = people("student@example.com", phone=True)
    open_lecture(student, classroom.id)
    student.wait_for_function("SCLive.view().slide === 1 && SCLive.connected")
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 3})
    student.wait_for_function("SCLive.view().slide === 3")
    server.stop()
    student.wait_for_function("!SCLive.connected")
    server.start()
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/slide", {"slide": 4})
    student.wait_for_function("SCLive.connected && SCLive.view().slide === 4", timeout=30_000)
    assert sideways(student) <= 0


def test_projector_shows_no_names(people, api, classroom):
    student = people("student@example.com", phone=True)
    api(student, "POST", f"/api/sessions/{classroom.id}/forum", {"message": "Private wording of a question"})
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    code = read_qr(board, "#live-qr-img")
    people("student2@example.com", path="/" + code.split("/", 3)[3]).wait_for_selector(".ok")
    seen = []
    screen = board.context.new_page()
    screen.on("websocket", lambda socket: socket.on("framereceived", lambda data: seen.append(str(data))))
    screen.goto(board.url.split("/#")[0].rstrip("/") + f"/projector#{classroom.id}")
    assert "#checkin=" in read_qr(screen, "#pj-qr")
    text = screen.inner_text("body") + screen.content() + "".join(seen)
    names = [person["name"] for person in api(board, "GET", f"/api/courses/{COURSE}/students") if isinstance(person, dict)]
    assert seen and names
    for secret in ["example.com", "Private wording", *names]:
        assert secret not in text, secret
