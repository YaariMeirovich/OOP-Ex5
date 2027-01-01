"""Signing in, courses, attendance and live updates as people see them."""
import io
import re
import subprocess
import sys
import time

import pytest
from PIL import Image
from playwright.sync_api import TimeoutError, expect

from .conftest import COURSE, ROOT, agree, open_checkin, open_lecture, read_qr, sideways


@pytest.mark.parametrize("phone", [False, True], ids=["desktop", "phone"])
@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_sign_in_with_code(people, phone, hebrew):
    page = people(phone=phone, hebrew=hebrew)
    page.fill("#email-input", "student@example.com")
    page.keyboard.press("Enter")
    page.wait_for_selector("#otp-box:not(.hidden)")
    code = re.search(r"\b\d{8}\b", page.inner_text("#demo-code")).group()
    page.fill("#otp-input", "00000000" if code != "00000000" else "11111111")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('#login-msg').textContent.trim().length > 5")
    assert page.is_hidden("#dashboard-section")
    assert code in page.inner_text("#demo-code")  # the demo code and the error are both on the screen
    for part in ("#demo-code", "#otp-input", "#login-msg"):
        box = page.locator(part).bounding_box()
        assert 0 <= box["y"] and box["y"] + box["height"] <= page.viewport_size["height"], part
    page.fill("#otp-input", code)
    page.keyboard.press("Enter")
    page.wait_for_selector("#dashboard-section:not(.hidden)")
    page.wait_for_selector(".course-card")  # the courses arrive after the page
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
    lecturer.click("#course-tabs [data-go=students]")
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
    assert "student2@example.com" not in str(api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/live-state")["students"])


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


def test_look_switches_while_the_lecture_runs(people, api, server, classroom):
    """python manage.py theme light|future|classic changes only the look: same server, same sign-in, same data."""
    page = classroom.lecturer

    def switch(name):
        subprocess.run([sys.executable, "manage.py", "theme", name], cwd=ROOT, env=server.env, check=True, capture_output=True)
        page.reload()
        page.wait_for_selector("#dashboard-section:not(.hidden), #session-view-section:not(.hidden)")
        open_lecture(page, classroom.id)
        assert "#checkin=" in read_qr(page, "#live-qr-img")
        return page.evaluate("getComputedStyle(document.body).backgroundColor + getComputedStyle(document.body).fontFamily")
    classic, future, light = switch("classic"), switch("future"), switch("light")
    assert len({classic, future, light}) == 3 and switch("classic") == classic
    assert api(page, "GET", f"/api/sessions/{classroom.id}/status")["session_id"] == classroom.id


def test_lecturer_page_hides_names_and_ends_once(people, api, classroom):
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    link = read_qr(board, "#live-qr-img")
    assert board.locator("button:visible", has_text="Project").count() == 1
    student = people("student@example.com", phone=True, path="/" + link.split("/", 3)[3])
    student.wait_for_selector(".ok")
    board.wait_for_function("document.querySelector('#live-checkin-count').textContent === '1'")
    assert "Noa Student" not in board.inner_text("body")
    board.click("#checkin-names-button")
    assert "Noa Student" in board.inner_text("#live-checkin-list")
    board.click("#qr-toggle-button")  # ending attendance closes the list again
    board.wait_for_selector("#lecturer-active-tools[data-stage=verify]")
    assert "Noa Student" not in board.inner_text("body")
    with board.context.expect_page() as window:
        board.click("#btn-project")
    assert window.value.url.endswith(f"/projector#{classroom.id}")
    board.click("#btn-end-lecture")
    question = agree(board)
    board.wait_for_selector("#btn-delete-lecture:not(.hidden)")
    assert "cannot be reopened" in question and "headcount" in question and board.is_hidden("#sure-overlay")
    window.value.wait_for_selector("text=The lecture has ended")


def to_the_top(page):
    """The site scrolls smoothly, so a scroll that still runs would carry the page away again."""
    before = None
    while before != (before := page.evaluate("scrollY")):
        page.wait_for_timeout(250)
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_open_poll_calls_for_a_vote(people, api, classroom, hebrew):
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls",
        {"question": "Which end does pop use?", "options": ["Top", "Bottom"], "is_concept": True})
    classroom.slides()  # the slide comes first, so the poll is further down
    poll_id = api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/polls")[0]["poll_id"]
    student = people("student@example.com", phone=True, hebrew=hebrew)
    open_lecture(student, classroom.id)
    bar, option = student.locator("#vote-bar"), student.locator("#session-polls-list button.sc-poll-option").first
    student.wait_for_function("""() => {  // until the slide has arrived the answers may still be on the screen, and then there is no bar
        const box = document.querySelector('#vote-bar:not(.hidden)')?.getBoundingClientRect();
        return box && box.height > 0 && box.top >= 0 && box.bottom <= 780;
    }""")
    assert sideways(student) <= 0
    student.click("#tab-forum")
    bar.locator("button").click()
    student.wait_for_function("""() => {  // the page scrolls smoothly until the first answer is above the bar
        const answer = document.querySelector('#session-polls-list button.sc-poll-option').getBoundingClientRect();
        return answer.top > 60 && answer.bottom < innerHeight - 80;
    }""")
    student.wait_for_selector("#vote-bar.hidden", state="attached")  # the answers themselves are on the screen
    to_the_top(student)
    student.wait_for_selector("#vote-bar:not(.hidden)")
    student.click("#tab-forum")
    student.focus("#session-forum-input")
    assert bar.is_visible()  # nothing was written yet, so a new vote is still announced
    student.fill("#session-forum-input", "Why")
    assert not bar.is_visible()  # the keyboard leaves little room
    student.fill("#session-forum-input", "")
    student.evaluate("document.activeElement.blur()")
    assert bar.is_visible()
    student.click("#tab-polls")
    # Nobody can give the answer away while the class votes.
    assert student.locator(".sc-poll-comments").is_hidden()
    option.click()
    student.wait_for_selector("#session-polls-list button.sc-poll-option[aria-pressed=true]")
    to_the_top(student)
    student.wait_for_timeout(300)
    assert not bar.is_visible()  # the vote is done
    api(classroom.lecturer, "POST", f"/api/polls/{poll_id}/revote")
    student.wait_for_selector("#vote-bar:not(.hidden)")
    api(classroom.lecturer, "POST", f"/api/polls/{poll_id}/close")
    student.wait_for_selector("#vote-bar.hidden", state="attached")
    student.click(".sc-poll-comments summary")
    assert student.locator(".sc-comment-compose").is_visible()


def test_the_qr_keeps_its_white_edge_beside_an_open_poll(people, api, classroom):
    """A scanner needs 4 white squares around the code. The poll must not take that room, in any look."""
    board = classroom.lecturer
    api(board, "POST", f"/api/sessions/{classroom.id}/polls", {
        "question": "Which end of the stack does pop use, and why is it the only one that is needed here?",
        "options": [f"Answer {n} with a few more words" for n in range(1, 6)]})
    open_lecture(board, classroom.id)
    screen = board.context.new_page()
    screen.goto(board.url.split("/#")[0].rstrip("/") + f"/projector#{classroom.id}")
    screen.wait_for_selector("#pj-poll:not(.hidden)")
    for page, code in ((board, "#live-qr-img"), (screen, "#pj-qr")):
        for size in ((1366, 768), (1920, 1080)):
            page.set_viewport_size({"width": size[0], "height": size[1]})
            page.bring_to_front()
            assert "/#" in read_qr(page, code)
            page.locator(code).scroll_into_view_if_needed()
            picture = Image.open(io.BytesIO(page.locator(code).screenshot(style=f"{code} {{ border-radius: 0 !important; }}"))).convert("L").point(lambda v: 255 * (v < 128))
            picture = picture.crop((2, 2, picture.width - 2, picture.height - 2))  # the page may show in a half pixel
            left, top, right, bottom = picture.getbbox()
            # The finder pattern in the corner is 7 squares wide and dark all along its first row.
            row = [picture.getpixel((x, top + 1)) for x in range(left, right)]
            square = row.index(0) / 7
            edges = (left, top, picture.width - right, picture.height - bottom)
            assert min(edges) >= 3.5 * square, (code, size, edges, square)


OVERLAPS = """() => { const shown = [...document.querySelectorAll('button, a, input, select, textarea, summary, h1, h2, h3')]
    .filter(node => node.checkVisibility({visibilityProperty: true}) && !node.closest('.ls-vote-bar, .topbar, .sr-only, .sr-file')
        && !(bar => bar && getComputedStyle(bar).position === 'fixed')(node.closest('nav, [role=tablist]')))  // the bar at the bottom of a phone, like the vote bar
    .map(node => [node, [...node.getClientRects()].filter(box => box.width > 2 && box.height > 2)]);
    const hits = [];
    shown.forEach(([a, x], i) => shown.slice(i + 1).forEach(([b, y]) => {
        if (a.contains(b) || b.contains(a)) return;
        if (x.some(p => y.some(q => Math.min(p.right, q.right) - Math.max(p.left, q.left) > 2
            && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 2))) hits.push(`${a.id || a.className || a.textContent} x ${b.id || b.className || b.textContent}`); }));
    return hits; }"""


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_small_screens_hold_the_whole_lecture(people, api, classroom, hebrew):
    """A small phone (360x740) and the usual classroom laptop (1366x768): nothing overlaps and nothing is cut."""
    classroom.slides()
    board = people("lecturer@example.com", hebrew=hebrew)
    board.set_viewport_size({"width": 1366, "height": 768})
    student = people("student@example.com", phone=True, hebrew=hebrew)
    student.set_viewport_size({"width": 360, "height": 740})
    api(board, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Which end?", "options": ["Top", "Bottom"]})
    for page in (board, student):
        assert page.evaluate(OVERLAPS) == [] and sideways(page) <= 0  # home
        page.evaluate("id => openCourseView(id)", COURSE)
        page.wait_for_selector("#live-now .lecture-tile.live")
        assert page.evaluate(OVERLAPS) == [] and sideways(page) <= 0
        open_lecture(page, classroom.id)
        page.wait_for_selector("#live-stage img")
        page.wait_for_timeout(300)
        assert page.evaluate(OVERLAPS) == [] and sideways(page) <= 0
    qr, end = board.locator("#live-qr-img").bounding_box(), board.locator("#btn-end-lecture").bounding_box()
    close = board.locator("#qr-toggle-button").bounding_box()
    assert end["y"] + end["height"] < close["y"]  # ending the lecture is not next to closing the check-in
    assert board.inner_text("#btn-end-lecture") != board.inner_text("#qr-toggle-button")
    if board.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bar').trim()"):  # the default look
        assert qr["y"] + qr["height"] <= 768  # the QR is in the first screen, beside the slide


def test_projector_fills_the_screen_and_ends(people, api, classroom):
    classroom.slides(2)
    board = classroom.lecturer
    api(board, "POST", f"/api/sessions/{classroom.id}/qr-control", {"enabled": False})
    screen = board.context.new_page()
    screen.set_viewport_size({"width": 1920, "height": 1080})
    screen.goto(board.url.split("/#")[0].rstrip("/") + f"/projector#{classroom.id}")
    screen.wait_for_function("document.querySelector('#pj-slide').naturalWidth > 0")
    assert screen.locator("#pj-slide").bounding_box()["width"] == 1920
    api(board, "POST", f"/api/sessions/{classroom.id}/polls", {"question": "Last poll", "options": ["A", "B"]})
    screen.wait_for_selector("#pj-poll:not(.hidden)")
    api(board, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    screen.wait_for_selector("text=The lecture has ended")
    assert screen.is_hidden("#pj-poll") and screen.is_hidden("#pj-slide") and screen.is_hidden("#pj-checkin")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_results_can_be_read_from_the_back_row(people, api, classroom, hebrew):
    board = classroom.lecturer
    api(board, "POST", f"/api/sessions/{classroom.id}/qr-control", {"enabled": False})
    poll = api(board, "POST", f"/api/sessions/{classroom.id}/polls", {
        "question": "Which end of the stack does the pop operation use, and why is it the only one that is needed here?",
        "options": [f"Answer number {n} with a few more words" for n in range(1, 7)], "is_concept": True, "correct_option": 1})
    student = people("student@example.com")
    api(student, "POST", f"/api/polls/{poll['poll_id']}/vote", {"option": 0})
    api(board, "POST", f"/api/polls/{poll['poll_id']}/revote")
    api(student, "POST", f"/api/polls/{poll['poll_id']}/vote", {"option": 1})
    screen = board.context.new_page()
    screen.set_viewport_size({"width": 1920, "height": 1080})
    screen.goto(board.url.split("/#")[0].rstrip("/") + f"/projector#{classroom.id}")
    if hebrew:
        screen.evaluate("SC_I18N.toggle()")
    screen.wait_for_selector("#pj-poll:not(.hidden)")
    api(board, "POST", f"/api/polls/{poll['poll_id']}/close")
    screen.wait_for_selector(".pj-poll .pv-tag")
    small = screen.evaluate("""() => [...document.querySelectorAll('#pj-poll *')]
        .filter(node => [...node.childNodes].some(child => child.nodeType === 3 && child.nodeValue.trim()))
        .map(node => [node.className, parseFloat(getComputedStyle(node).fontSize)]).filter(([, size]) => size < 28)""")
    assert not small
    assert screen.evaluate("(() => { const m = document.querySelector('#pj-main'); return m.scrollHeight - m.clientHeight; })()") <= 0
    if hebrew:
        assert "הצבעה ראשונה: מצביע אחד" in screen.inner_text("#pj-poll")


def test_lost_connection_is_shown_over_the_slides(people, classroom):
    classroom.slides(2)
    student = people("student@example.com", phone=True)
    open_lecture(student, classroom.id)
    student.wait_for_function("SCLive.connected")
    assert student.is_hidden(".ls-offline")
    student.locator(".ls-board").scroll_into_view_if_needed()
    # Playwright cannot cut an open WebSocket, so new ones are refused and the browser's own event is sent.
    student.evaluate("""() => {
        window.RealSocket = window.WebSocket;
        window.WebSocket = class extends EventTarget {
            constructor() { super(); this.readyState = 3; setTimeout(() => this.onclose({code: 1006})); }
            close() {}
        };
        window.WebSocket.OPEN = 1;
        window.dispatchEvent(new Event('offline'));
    }""")
    student.wait_for_selector(".ls-offline:not(.hidden)")
    box = student.locator(".ls-offline").bounding_box()
    assert 60 < box["y"] < 780 and sideways(student) <= 0
    student.evaluate("window.WebSocket = window.RealSocket; window.dispatchEvent(new Event('online'))")
    student.wait_for_selector(".ls-offline.hidden", state="attached", timeout=900)  # sooner than the usual wait


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_home_shows_the_live_lecture_until_it_ends(people, api, hebrew):
    lecturer = people("lecturer@example.com", hebrew=hebrew)
    other = api(lecturer, "POST", "/api/courses", {"title": "Algorithms"})["course_id"]
    api(lecturer, "POST", f"/api/courses/{other}/students", {"emails": ["student@example.com"]})
    student = people("student@example.com", phone=True, hebrew=hebrew)
    first = ".course-card:first-child"
    lecturer.evaluate("loadCourses()")
    for page in (lecturer, student):
        page.wait_for_selector(".course-card >> nth=1")
        assert page.locator(".course-card.is-live").count() == 0
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": other})["session_id"]
    api(lecturer, "PATCH", f"/api/sessions/{lecture}", {"title": "Sorting"})
    lecturer.evaluate("dispatchEvent(new Event('focus'))")  # the lecturer comes back to the tab; the student only waits
    student.wait_for_selector("#session-header.live")  # and the lecture comes to them
    student.evaluate("goHome()")
    for page in (lecturer, student):
        page.wait_for_selector(f"{first}.is-live .course-card-footer bdi:has-text('Sorting')")
        footer = page.locator(f"{first} .course-card-footer > span").first
        assert footer.inner_text() == ("מתקיימת עכשיו · Sorting" if hebrew else "Live now · Sorting")
        assert page.locator(".course-card.is-live").count() == 1 and sideways(page) <= 0
        page.locator(first).click(position={"x": 6, "y": 6})  # the rest of the card is still the course
        page.wait_for_selector("#course-view-section:not(.hidden)")
        page.evaluate("goHome()")
        page.wait_for_selector("#dashboard-section:not(.hidden)")
    lecturer.click(f"{first} .course-title")
    footer.click()
    for page in (lecturer, student):
        page.wait_for_selector("#session-view-section:not(.hidden)")
        assert page.evaluate("currentSessionId") == lecture
        page.evaluate("goHome()")
        page.wait_for_selector(".course-card.is-live")
    api(lecturer, "POST", f"/api/sessions/{lecture}/close", {"approve_mismatch": True})
    for page in (lecturer, student):
        page.wait_for_selector(".course-card.is-live", state="detached")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_check_in_card_shrinks_to_one_line(people, api, classroom, hebrew):
    student = people("student@example.com", phone=True, hebrew=hebrew)
    open_checkin(student, classroom.id)
    student.fill("#scan-qr-token", api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/qr")["qr_code"])
    student.click("#checkin-submit")
    student.wait_for_selector(".checkin-card-msg.ok")
    student.wait_for_selector("#student-active-tools.is-done")
    card = student.locator("#student-active-tools")
    assert card.bounding_box()["height"] < 60 and len(card.inner_text().strip().splitlines()) == 1
    # A new attendance round brings the whole check-in back.
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {})
    student.wait_for_selector("#checkin-submit:visible")
    assert "is-done" not in card.get_attribute("class")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_live_lecture_comes_first_and_pages_start_at_the_top(people, api, classroom, hebrew):
    student = people("student@example.com", phone=True, hebrew=hebrew)
    for page in (classroom.lecturer, student):
        page.evaluate("id => openCourseView(id)", COURSE)
        page.wait_for_selector("#live-now .lecture-tile.live")
        tile = page.locator("#live-now .lecture-tile").bounding_box()
        assert tile["y"] + tile["height"] < page.viewport_size["height"] and sideways(page) <= 0
        assert page.is_hidden("#btn-open-live")  # once is enough
    board = classroom.lecturer
    for number in range(9):
        board.request.post(board.url.split("/#")[0].rstrip("/") + f"/api/courses/{COURSE}/assignments", multipart={
            "title": f"Exercise {number}", "description": "Write a stack", "due_date": "2030-03-01"})
    board.set_viewport_size({"width": 1300, "height": 500})
    board.evaluate("id => openCourseView(id)", COURSE)
    board.click("#course-tabs [data-go=work]")  # the other parts of the course have a way in too
    assert board.locator("#course-view-section .page-actions .btn-marker:visible").inner_text() == "Enter the live lecture"
    board.wait_for_selector(".course-assignment-tile >> nth=8")
    board.evaluate("window.scrollTo({top: 400, behavior: 'instant'})")
    assert board.evaluate("scrollY") > 100
    board.evaluate("document.querySelector('#btn-open-live').click()")
    board.wait_for_selector("#session-view-section:not(.hidden)")
    assert board.evaluate("scrollY") == 0
    board.wait_for_selector("#live-stage .ls-upload")
    board.evaluate("window.scrollTo({top: 300, behavior: 'instant'})")
    board.evaluate("refreshCurrentView(true)")
    assert abs(board.evaluate("scrollY") - 300) <= 2  # stays in place; the browser itself may move a pixel when content above settles
    api(board, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    board.evaluate("id => openCourseView(id)", COURSE)
    board.click("#course-tabs [data-go=lectures]")
    board.wait_for_selector("#past-sessions-list .lecture-tile")
    assert board.is_hidden("#live-now") and board.is_hidden("#btn-open-live")
    assert "btn-marker" in board.get_attribute("#btn-new-lecture", "class")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_refresh_tells_the_truth(people, hebrew):
    page = people("lecturer@example.com", hebrew=hebrew)
    page.evaluate("showToast('🔔 ' + 'New class forum question')")
    page.wait_for_function("he => /[א-ת]/.test(document.querySelector('#app-toast').textContent) === he", arg=hebrew)
    if page.is_visible("#account-button"):  # the light look keeps it in the card of the account
        page.click("#account-button")
    page.click("#refresh-btn")
    page.wait_for_selector("#app-toast.show:not(.error)")
    page.route("**/api/**", lambda route: route.abort())
    page.wait_for_selector("#refresh-btn:not([disabled])")
    page.click("#refresh-btn")
    page.wait_for_selector("#app-toast.show.error")
    assert ("Could not update" in page.inner_text("#app-toast")) != hebrew


def test_escape_closes_the_course_menu(people):
    page = people("lecturer@example.com")
    page.click(".course-menu-btn")
    page.keyboard.press("Escape")
    assert page.locator(".course-menu").first.is_hidden()
    assert page.evaluate("document.activeElement.matches('.course-menu-btn[aria-expanded=false]')")


def test_picture_of_the_qr_checks_in(people, api, classroom):
    """The way for a phone whose camera is blocked: photograph the board and choose the picture."""
    board = classroom.lecturer
    open_lecture(board, classroom.id)
    student = people("student@example.com", phone=True)
    open_checkin(student, classroom.id)
    choose = lambda picture: student.locator("input[data-change=scanQrPicture]").set_input_files(
        {"name": "board.png", "mimeType": "image/png", "buffer": picture})
    choose(board.locator("h1:visible").first.screenshot())
    student.wait_for_selector("#checkin-result .problem >> text=No QR code found")
    read_qr(board, "#live-qr-img")
    ready = student.locator("#student-active-tools .ok, .checkin-card-msg.ok").first
    for _ in range(3):  # a slow computer may read the picture after its code has changed, and then the student takes a new one
        choose(board.locator("#live-qr-img").screenshot(style="#live-qr-img { outline: 24px solid white; }"))
        expect(student.locator("#checkin-result .problem >> text=No QR code found")).to_have_count(0)
        expect(ready.or_(student.locator("#checkin-result .problem"))).to_be_visible(timeout=20_000)
        if ready.is_visible():
            break
        assert "not valid now" in student.inner_text("#checkin-result")
    assert ready.is_visible()
    assert "student@example.com" in str(api(board, "GET", f"/api/sessions/{classroom.id}/live-state"))


def test_scanner_in_the_page_reads_the_board(people, api, classroom):
    """The scanner and the decoding are real. Only the camera is replaced, by a film of the code on the board."""
    student = people("student@example.com", phone=True)
    open_checkin(student, classroom.id)

    def on_the_board():
        code = api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/qr")
        return next(value for value in code.values() if "#checkin=" in str(value))
    student.evaluate("""link => {
        const film = document.createElement('canvas'); film.width = film.height = 640;
        const picture = window.board = new Image(); picture.src = qrImageUrl(link);
        setInterval(() => { const c = film.getContext('2d'); c.fillStyle = '#fff'; c.fillRect(0, 0, 640, 640);
                            const side = 400 + 30 * Math.sin(Date.now() / 700);  // a hand moves: about one sharp code in 40 is not read at one fixed size
                            if (picture.complete) c.drawImage(picture, 320 - side / 2, 320 - side / 2, side, side); }, 50);
        navigator.mediaDevices.getUserMedia = async () => film.captureStream(20);
    }""", on_the_board())
    student.click("button[data-click=startCameraScanner]")
    done = student.locator("#student-active-tools .ok, .checkin-card-msg.ok").first
    for _ in range(10):  # the code on the board keeps changing, also while a busy computer still starts the camera
        try:
            done.wait_for(timeout=3000)
            break
        except TimeoutError:
            student.evaluate("link => { board.src = qrImageUrl(link); }", on_the_board())
    student.wait_for_selector("#camera-container", state="hidden")  # it closes a moment after the answer
    assert "student@example.com" in str(api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/live-state"))


def test_the_scanner_loads_again_after_the_connection_was_lost(people, classroom):
    student = people("student@example.com", phone=True)
    student.route("**/html5-qrcode*", lambda route: route.abort())
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden)")
    open_checkin(student, classroom.id)
    student.click("button[data-click=startCameraScanner]")
    student.get_by_text("No connection to SmartClass").wait_for()
    assert not student.locator("#camera-container").is_visible()
    student.unroute("**/html5-qrcode*")
    student.get_by_role("button", name="Try again").click()
    student.locator("#qr-reader video").wait_for()


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_every_check_in_problem_has_one_next_step(people, classroom, hebrew):
    student = people("student@example.com", phone=True, hebrew=hebrew)
    open_checkin(student, classroom.id)
    for code in ("QR_EXPIRED", "CLOSED", "NOT_ENROLLED", "NOT_STUDENT", "OTHER_LECTURE", "BAD_CODE", "NO_QR", "CAMERA_BLOCKED",
                 "CAMERA_INSECURE", "CAMERA_MISSING", "no connection"):
        student.evaluate("code => showCheckinCard(checkinErrorCard({code}, 'camera'))", code)
        card = student.locator("#checkin-result .problem")
        assert card.count() == 1 and card.locator("button").count() == 1, code
        if hebrew:
            student.wait_for_function("() => /[\u0590-\u05ff]/.test(document.querySelector('#checkin-result .problem strong').textContent)")
            english = re.sub(r"HTTPS|QR|SmartClass|course code", "", card.inner_text())
            assert not re.search(r"[A-Za-z]{3,}", english), (code, english)
    assert sideways(student) <= 0


def test_lecturer_filters_open_questions(people, api, classroom):
    student, board = people("student@example.com"), classroom.lecturer
    asked = [api(student, "POST", f"/api/sessions/{classroom.id}/forum", {"message": text})["id"]
             for text in ("What is a stack?", "Why is pop fast?")]
    api(board, "POST", f"/api/forum/{asked[0]}/replies", {"message": "Last in, first out"})
    open_lecture(board, classroom.id)
    board.click("#tab-forum")
    board.click("#forum-filters button:has-text('Open questions (1)')")
    shown = board.locator("#session-forum-posts")
    assert "Why is pop fast?" in shown.inner_text() and "What is a stack?" not in shown.inner_text()
    api(student, "POST", f"/api/forum/{asked[0]}/status", {"status": "unclear"})
    board.wait_for_selector("#forum-filters button:has-text('Open questions (2)')")
    board.wait_for_selector("#session-forum-posts >> text=What is a stack?")


def test_reload_returns_to_the_lecture(people, classroom):
    student = people("student@example.com", phone=True)
    open_lecture(student, classroom.id)
    student.reload()
    student.wait_for_selector("#session-view-section:not(.hidden)")
    assert student.evaluate("currentSessionId") == classroom.id
    student.evaluate("goHome()")
    student.reload()
    student.wait_for_selector("#dashboard-section:not(.hidden)")
    student.wait_for_timeout(300)
    assert student.is_hidden("#session-view-section")


def test_demo_says_when_an_email_is_not_in_it(people):
    page = people()
    page.fill("#email-input", "somebody@example.com")
    page.click("#otp-request")
    page.wait_for_selector("#login-msg:has-text('This email is not in the demo')")
    assert page.is_hidden("#otp-box")


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_vote_now_shows_the_question(people, api, classroom, hebrew):
    classroom.slides()
    student = people("student@example.com", phone=True, hebrew=hebrew)
    open_lecture(student, classroom.id)
    for question in ("Which end does pop use?", "Which end does push use?"):
        api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/polls", {"question": question, "options": ["Top", "Bottom"]})
    student.wait_for_function("polls.items.length === 2")
    student.click("#vote-bar button")
    student.wait_for_selector("#vote-bar.hidden", state="attached")
    student.wait_for_timeout(700)  # the smooth scroll ends
    # Nothing lies on the question: not the top bar, and not the bar with the parts of the lecture.
    assert student.evaluate("""() => {
        const question = document.querySelector('#session-polls-list .poll-card > strong'), at = question.getBoundingClientRect();
        return [at.top + 3, at.bottom - 3].every(y => question.contains(document.elementFromPoint(at.left + at.width / 2, y)));
    }""")


def test_an_open_page_says_when_the_site_was_updated(people):
    page = people("student@example.com")
    page.route("**/api/health", lambda route: route.fulfill(json={"version": "another"}))
    page.evaluate("versionCheckedAt = 0")
    page.wait_for_selector("#new-version:not(.hidden) button")
