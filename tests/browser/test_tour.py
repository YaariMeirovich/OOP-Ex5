"""The quick tour for students: a sample course in the memory of one page, on the real screens."""
import re

import pytest
from playwright.sync_api import expect

from .conftest import COURSE

STUDENT, OTHER, LECTURER = "student@example.com", "student2@example.com", "lecturer@example.com"
STOPS = 6
NEXT, BACK, SKIP = ".tour-buttons .btn-ink", ".tour-buttons .btn-quiet", ".tour-skip"
# Where the card and the light are, and whether they fit: nothing outside the window, the card is not on the thing it explains, and no bar
# of the page lies over it (unless that bar is what the light shows).
PLACES = """() => {
  const box = node => { const {left, top, right, bottom} = node.getBoundingClientRect(); return {left, top, right, bottom}; };
  const card = box(document.querySelector('.tour-card')), light = box(document.querySelector('.tour-light'));
  const over = Math.min(card.right, light.right) - Math.max(card.left, light.left) > 1 && Math.min(card.bottom, light.bottom) - Math.max(card.top, light.top) > 1;
  const [button] = document.querySelectorAll('.tour-buttons .btn-ink'), {left, top, width, height} = button.getBoundingClientRect();
  const crosses = node => { const its = box(node); return getComputedStyle(node).position !== 'static' && its.top < light.bottom - 7 && its.bottom > light.top + 7 && its.left < light.right - 7 && its.right > light.left + 7; };
  const hidden = [...document.querySelectorAll('.topbar, .session-tabs, .ls-vote-bar')].some(bar => bar.checkVisibility() && crosses(bar) && !(Math.abs(box(bar).top - light.top) < 8 && Math.abs(box(bar).bottom - light.bottom) < 8));
  return {hidden, inside: card.left >= 0 && card.top >= 0 && card.right <= innerWidth + .5 && card.bottom <= innerHeight + .5,
    lit: light.right - light.left > 20 && light.left >= 0 && light.right <= innerWidth && light.top >= 0 && light.bottom <= innerHeight, over,
    reachable: button.contains(document.elementFromPoint(left + width / 2, top + height / 2))};
}"""
GOOD = {"hidden": False, "inside": True, "lit": True, "over": False, "reachable": True}


@pytest.fixture
def traffic():
    """Everything the page asks the server for, from the moment it is switched on."""
    def watch(page):
        asked = []
        page.on("request", lambda request: asked.append(f"{request.method} {request.url}"))
        page.on("websocket", lambda socket: asked.append(f"SOCKET {socket.url}"))
        return asked
    return watch


def private(asked):
    return [line for line in asked if "/api/" in line or "SOCKET" in line or not line.startswith("GET")]


def begin(page):
    page.click("#tour-start")
    return inside(page)


def inside(page):
    page.wait_for_selector(".tour-room.is-ready")
    frame = page.frame(url=re.compile("/tour"))
    at_stop(frame, 1)
    return frame


def at_stop(frame, number):
    expect(frame.locator(".tour-count")).to_have_text(re.compile(rf"\D{number}\D+{STOPS}$"))
    frame.wait_for_function("!document.querySelector('.tour-card').matches('.changing, .moving')")


def closed(page):
    expect(page.locator("#tour-room")).to_be_hidden()
    assert len(page.frames) == 1 and page.locator("iframe, [inert]").count() == 0


def kept(page, who):
    return page.evaluate("who => localStorage.getItem(`smartclass-tour:${who}`)", who)


@pytest.mark.parametrize("who", [STUDENT, LECTURER])
@pytest.mark.parametrize("hebrew, width, height", [(True, 360, 740), (True, 320, 640), (False, 1366, 850), (False, 390, 844), (True, 1024, 700), (False, 740, 360)])
def test_the_whole_tour_fits_the_window_and_touches_nothing(people, api, traffic, who, hebrew, width, height):
    page = people(who, tour=True)
    page.set_viewport_size({"width": width, "height": height})
    if hebrew:
        page.evaluate("SC_I18N.toggle()")
    expect(page.locator("#tour-welcome")).to_be_visible()
    before = [api(page, "GET", path) for path in ("/api/courses", "/api/notifications", "/api/assignments", f"/api/courses/{COURSE}/sessions")]
    asked = traffic(page)
    frame = begin(page)
    assert frame.evaluate("document.documentElement.dir") == ("rtl" if hebrew else "ltr")
    expect(page.locator(".tour-ribbon strong")).to_have_text("קורס לדוגמה" if hebrew else "Sample course")
    said = []
    for number in range(1, STOPS + 1):
        at_stop(frame, number)
        assert frame.evaluate(PLACES) == GOOD, (number, width, height)
        said.append(frame.inner_text(".tour-card"))
        assert frame.evaluate("document.activeElement.id") == "tour-title"
        assert private(asked) == []
        frame.click(NEXT)
    if hebrew:
        assert not re.search("[A-Za-z]{2}", " ".join(said)), said
    closed(page)
    assert not [line for line in asked if not line.startswith("GET")] and kept(page, who) == "finished"
    expect(page.locator("#dashboard-section")).to_be_visible()
    assert before == [api(page, "GET", path) for path in ("/api/courses", "/api/notifications", "/api/assignments", f"/api/courses/{COURSE}/sessions")]
    page.reload()
    page.wait_for_selector("#courses-list .course-card")
    expect(page.locator("#tour-welcome")).to_be_hidden()


def test_everything_can_be_tried(people, traffic):
    page = people(STUDENT, tour=True)
    asked = traffic(page)
    frame = begin(page)
    frame.click("#courses-list .course-card .course-title")  # a course with a live lecture opens it, and that is the next stop
    at_stop(frame, 2)
    frame.click("#student-checkin-controls .btn-live")
    expect(frame.locator(".checkin-card-msg.ok")).to_be_visible()
    assert frame.is_hidden("#camera-container")
    frame.click(NEXT)
    at_stop(frame, 3)
    expect(frame.locator(".ls-position")).to_have_text("Slide 2 of 3")  # the lecturer of the sample moves it
    frame.click(NEXT)
    at_stop(frame, 4)
    frame.click(".ls-pulse")
    expect(frame.locator(".ls-pulse")).to_have_text("I understand now")
    frame.fill(".ls-note input", "Why does C leave first?")
    frame.click(".ls-note button")
    expect(frame.locator(".ls-pulse-note")).to_contain_text("sees your note")
    frame.click(NEXT)
    at_stop(frame, 5)
    frame.click("button.sc-poll-option >> nth=1")
    expect(frame.locator(".sc-poll-votes").first).to_be_visible()
    frame.click(NEXT)
    at_stop(frame, 6)
    expect(frame.locator("#practice .pr-card")).to_be_visible()
    frame.click("#course-tabs [data-go=work]")
    expect(frame.locator("#assignments-list .course-assignment-tile")).to_be_visible()
    # Back works from every stop, and the lecture is live again.
    for number in range(5, 0, -1):
        frame.click(BACK)
        at_stop(frame, number)
        assert frame.evaluate(PLACES) == GOOD, number
    expect(frame.locator(BACK)).to_be_disabled()
    assert private(asked) == []


def test_a_lecturer_can_try_everything(people, traffic):
    page = people(LECTURER, tour=True)
    expect(page.locator("#tour-hello-text")).to_contain_text("start a lecture")
    asked = traffic(page)
    frame = begin(page)
    frame.click("#courses-list .course-card .course-title")
    at_stop(frame, 2)
    frame.click("#btn-new-lecture")
    frame.wait_for_function(f"({PLACES})().lit && !({PLACES})().over")
    frame.click("#btn-start-draft")
    at_stop(frame, 3)
    expect(frame.locator("#live-qr-img")).to_be_visible()
    frame.wait_for_function("Number(document.querySelector('#live-checkin-count').textContent) >= 5")  # the class of the sample comes in
    # The three steps of the attendance: close, count, approve. The light goes with them.
    frame.click("#qr-toggle-button")
    frame.fill("#manual-people-count", frame.inner_text("#live-checkin-count"))
    frame.click(".headcount-form button")
    frame.click("#attendance-crosscheck .success-btn")
    expect(frame.locator("#session-attendance-summary")).to_contain_text("Attendance approved")
    frame.wait_for_function(f"({PLACES})().lit && !({PLACES})().over")
    frame.click(NEXT)
    at_stop(frame, 4)
    frame.click("#live-stage .ls-nav button >> nth=1")
    expect(frame.locator(".ls-position")).to_have_text("Slide 2 of 3")
    expect(frame.locator(".ls-lost")).to_contain_text("25%")
    frame.click(NEXT)
    at_stop(frame, 5)
    expect(frame.locator(".poll-card")).to_contain_text("18 votes")
    frame.click(".pv-actions button")
    expect(frame.locator(".pv-actions")).to_be_hidden()
    frame.click(NEXT)
    at_stop(frame, 6)
    expect(frame.locator(".un-topics li")).to_contain_text("5 of 20")
    for number in range(5, 0, -1):
        frame.click(BACK)
        at_stop(frame, number)
        assert frame.evaluate(PLACES) == GOOD, number
    assert private(asked) == []


def test_only_the_lit_part_can_be_used(people):
    page = people(STUDENT, tour=True)
    frame = begin(page)
    for selector in ("#logout-btn" if frame.is_visible("#logout-btn") else "#account-button", "#btn-enroll", "#help-btn", "#notification-button"):
        box = frame.locator(selector).bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    at_stop(frame, 1)
    assert frame.is_hidden("#join-course-overlay") and frame.is_hidden("#help-overlay")
    # The keyboard goes around the card and the course only, and the page under the tour is switched off.
    places = set()
    for _ in range(12):
        page.keyboard.press("Tab")
        places.add(frame.evaluate("document.activeElement.closest('.tour-card, .course-card, body')?.className.split(' ')[0]"))
    assert places <= {"tour-card", "course-card", "touring"} and "tour-card" in places
    assert page.evaluate("document.querySelector('.topbar').inert && document.querySelector('#dashboard-section').inert")


def test_next_back_and_next_again_stay_in_the_tour(people):
    page = people(STUDENT, tour=True)
    frame = begin(page)
    for selector in (NEXT, BACK, NEXT, BACK):
        frame.click(selector)
    at_stop(frame, 1)
    # A press on any part of the course is the next stop too, and not the page of the course.
    box = frame.locator("#courses-list .course-card").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * .6)
    at_stop(frame, 2)
    expect(frame.locator("#session-view-section")).to_be_visible()
    # Another page in the middle: the tour returns to its stop.
    frame.evaluate("openCourseView('SAMPLE-1')")
    expect(frame.locator("#student-checkin-controls .btn-live")).to_be_visible()
    frame.wait_for_function(f"({PLACES})().lit")
    at_stop(frame, 2)
    assert frame.evaluate(PLACES) == GOOD


@pytest.mark.parametrize("way", ["skip", "escape", "ribbon", "back"])
def test_leaving_in_the_middle_returns_to_the_same_place(people, way):
    page = people(STUDENT, tour=True)
    frame = begin(page)
    frame.click(NEXT)
    at_stop(frame, 2)
    if way == "skip":
        frame.click(SKIP)
    elif way == "escape":
        page.keyboard.press("Escape")
    elif way == "ribbon":
        page.click("#tour-close")
    else:
        page.evaluate("history.pushState(history.state, '')")
        page.go_back()
    closed(page)
    expect(page.locator("#dashboard-section")).to_be_visible()
    assert kept(page, STUDENT) == "skipped"
    assert page.evaluate("document.activeElement.tagName") == "H1"
    assert page.evaluate("Object.keys(sessionStorage).length + Object.keys(localStorage).filter(key => /sample/i.test(key + localStorage[key])).length") == 0
    page.wait_for_timeout(300)
    expect(page.locator("#courses-list .course-card")).to_have_count(1)
    assert "Data Structures" not in page.inner_text("#courses-list")


def test_the_welcome_can_be_skipped_and_the_tour_is_in_help(people):
    page = people(STUDENT, tour=True)
    expect(page.locator("#tour-start")).to_be_focused()
    page.click("#tour-welcome .join-cancel")
    expect(page.locator("#tour-welcome")).to_be_hidden()
    assert kept(page, STUDENT) == "skipped" and len(page.frames) == 1
    page.evaluate("id => openCourseView(id)", COURSE)
    page.evaluate("showCourseTab('work')")
    page.click("#help-btn")
    page.click("#help-tour")
    frame = inside(page)
    frame.click(SKIP)
    closed(page)
    # The same page and the same part of it, and the keyboard is back on Help.
    expect(page.locator("#course-assignments")).to_be_visible()
    expect(page.locator("#help-btn")).to_be_focused()


def test_a_reload_in_the_middle_leaves_nothing_behind(people):
    page = people(STUDENT, tour=True)
    begin(page).click(NEXT)
    page.reload()
    expect(page.locator("#tour-welcome")).to_be_visible()  # nothing was decided yet
    assert len(page.frames) == 1 and page.evaluate("sessionStorage.getItem('smartclass-lecture')") is None


def test_everybody_decides_alone_and_sees_their_own_tour(people, server):
    page = people(STUDENT, tour=True)
    page.click("#tour-welcome .join-cancel")

    def sign_in(who):
        page.evaluate("logout()")
        page.wait_for_selector("#login-section:not(.hidden)")
        code = page.request.post(f"{server.url}/api/auth/request-otp", data={"email": who}).json()["demo_code"]
        page.evaluate("async ([email, code]) => enterApp(await api('/api/auth/verify-otp', {method: 'POST', json: {email, code}}))", [who, code])
        page.wait_for_function("who => currentUser?.email === who && document.querySelector('#courses-list').childElementCount", arg=who)
    sign_in(LECTURER)
    expect(page.locator("#tour-hello-text")).to_contain_text("start a lecture")
    begin(page).click(SKIP)
    closed(page)
    page.wait_for_function("document.querySelector('#courses-list').childElementCount")
    assert kept(page, LECTURER) == "skipped"
    sign_in(OTHER)
    expect(page.locator("#tour-hello-text")).to_contain_text("follow the slides")
    expect(page.locator("#tour-welcome")).to_be_visible()
    begin(page)
    page.evaluate("sessionExpired()")  # the session ends in the middle: nothing is decided here
    closed(page)
    assert kept(page, OTHER) is None and kept(page, STUDENT) == "skipped"


def test_a_live_lecture_and_a_scanned_code_come_first(people, api):
    lecturer = people(LECTURER)
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    page = people(STUDENT, tour=True, path=f"/#checkin={lecture}.12345678")
    page.wait_for_selector("#session-view-section:not(.hidden)")
    expect(page.locator("#checkin-result .checkin-card-msg")).to_be_visible()
    assert page.is_hidden("#tour-welcome")
    page.click("#help-btn")
    expect(page.locator("#help-tour")).to_be_disabled()
    page.click("#help-close")
    page.evaluate("goHome()")
    page.wait_for_selector("#courses-list .course-card.is-live")
    assert page.is_hidden("#tour-welcome")
    api(lecturer, "POST", f"/api/sessions/{lecture}/close", {"approve_mismatch": True})
    page.evaluate("loadCourses()")
    expect(page.locator("#tour-welcome")).to_be_visible()
    # A code that is scanned while the tour is open wins too.
    lecture = api(lecturer, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    begin(page)
    page.evaluate("lecture => { location.hash = `#checkin=${lecture}.12345678`; }", lecture)
    page.wait_for_selector("#session-view-section:not(.hidden)")
    closed(page)
    assert kept(page, STUDENT) is None


def test_a_lecturer_who_teaches_now_is_not_stopped(people, api):
    page = people(LECTURER, tour=True)
    expect(page.locator("#tour-welcome")).to_be_visible()
    page.keyboard.press("Escape")
    assert kept(page, LECTURER) == "skipped"
    lecture = api(page, "POST", "/api/sessions/start", {"course_id": COURSE})["session_id"]
    page.evaluate("who => localStorage.removeItem(`smartclass-tour:${who}`)", LECTURER)
    page.reload()
    page.wait_for_function("document.querySelector('#courses-list').childElementCount || !document.querySelector('#session-view-section').classList.contains('hidden')")
    page.evaluate("goHome()")
    page.wait_for_selector("#courses-list .course-card.is-live")
    assert page.is_hidden("#tour-welcome") and kept(page, LECTURER) is None
    api(page, "POST", f"/api/sessions/{lecture}/close", {"approve_mismatch": True})


def test_little_motion_and_a_window_that_changes(people):
    page = people(STUDENT, tour=True)
    page.emulate_media(reduced_motion="reduce")
    frame = begin(page)
    assert frame.evaluate("getComputedStyle(document.querySelector('.tour-light'), '::after').animationName") == "none"
    for _ in range(3):
        frame.click(NEXT)
    at_stop(frame, 4)
    for width, height in ((360, 640), (844, 390), (700, 1000), (1300, 850)):
        page.set_viewport_size({"width": width, "height": height})
        frame.wait_for_function(f"Object.entries(({PLACES})()).every(([name, value]) => value === !['hidden', 'over'].includes(name))")  # the page finds its place again
        assert frame.evaluate(PLACES) == GOOD, (width, height)
    page.mouse.wheel(0, 300)
    page.wait_for_timeout(200)
    assert frame.evaluate(PLACES)["inside"]


def test_the_browser_keeps_the_tour_from_the_server(people):
    page = people(STUDENT, tour=True)
    frame = begin(page)
    # Even code that goes around the sample is stopped by the rule of the page.
    answer = frame.evaluate("""() => new Promise(done => { const call = new XMLHttpRequest(); call.onerror = () => done('blocked'); call.onload = () => done('sent');
        call.open('POST', '/api/auth/logout'); call.send(); })""")
    assert answer == "blocked" and page.request.get(page.url.split("#")[0] + "api/auth/me").ok
