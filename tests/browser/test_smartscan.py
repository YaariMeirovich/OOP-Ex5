"""The smart scan on the two pages: real server, real screens, real measuring and guiding.

The camera is a film of a drawn classroom (nobody real), and the answer of Gemini is written here: no photo leaves the computer.
"""
import contextlib
import json
import re

import pytest
from playwright.sync_api import Error

from .conftest import Server, open_lecture, sideways

# window.cam moves the drawn classroom: x and y as shares of the picture, near = parallax of the first rows, mode = how it opens.
CAMERA = """(() => {
  const cam = window.cam = Object.assign({x: 0, y: 0, near: 0, w: 1280, h: 720, mode: 'ok', zoom: null, zoomFails: false, facing: 'environment', opened: 0, asked: [], tracks: []}, window.camStart || {});
  const film = document.createElement('canvas'), c = film.getContext('2d'), HAIR = ['#3a2417', '#1d1d24', '#8a5a2b', '#5b3a29', '#c08a4b', '#2f2f3d'],
    SHIRT = ['#4f7cac', '#c8553d', '#588157', '#e0a458', '#7d5ba6', '#3d8c8c', '#b56576'], SKIN = ['#f1c9a5', '#d9a47a', '#a9714b', '#7c4f35'];
  const noise = n => { const v = Math.sin(n * 91.7) * 43758.5; return v - Math.floor(v); };
  function draw() {
    if (film.width !== cam.w || film.height !== cam.h) { film.width = cam.w; film.height = cam.h; }
    const {w, h} = cam, zoom = cam.zoom ? cam.zoom.now / cam.zoom.min : 1;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.fillStyle = '#e8e0d2'; c.fillRect(0, 0, w, h);
    c.setTransform(zoom, 0, 0, zoom, w / 2 - w / 2 * zoom - cam.x * w, h / 2 - h / 2 * zoom - cam.y * h);
    c.fillStyle = '#d6cbb7'; c.fillRect(-w, h * .3, 3 * w, h * .9);
    for (let i = -3; i < 6; i++) { c.fillStyle = '#b9d7e8'; c.fillRect(w * (i * .24 + .04), h * .05, w * .15, h * .17); c.fillStyle = '#8c7b66'; c.fillRect(w * (i * .24 + .112), h * .05, w * .008, h * .17); }
    for (let row = 0; row < 4; row++) {
      const size = h * (.045 + row * .02), y = h * (.34 + row * .165), n = 9 - row, shift = cam.near * w * row * .02;
      for (let i = 0; i < n; i++) {
        const seat = row * 20 + i, x = w * (.5 + (i - (n - 1) / 2) * (.082 + row * .012)) + (noise(seat) - .5) * w * .02 - shift, up = (noise(seat + 5) - .5) * h * .02;
        if (noise(seat + 9) < .12) continue;  // an empty chair
        c.fillStyle = SHIRT[seat % 7]; c.beginPath(); c.ellipse(x, y + size * 1.75 + up, size * 1.15, size * 1.1, 0, 0, 7); c.fill();
        c.fillStyle = SKIN[seat % 4]; c.beginPath(); c.arc(x, y + up, size * .72, 0, 7); c.fill();
        c.fillStyle = HAIR[seat % 6]; c.beginPath(); c.arc(x, y + up - size * .16, size * .76, Math.PI, 0); c.fill();
        c.fillStyle = '#222'; for (const eye of [-.25, .25]) { c.beginPath(); c.arc(x + eye * size, y + up + size * .12, size * .07, 0, 7); c.fill(); }
      }
      c.fillStyle = ['#a47148', '#9c6644', '#8a5a3c', '#7a4e33'][row]; c.fillRect(w * (.09 - row * .02) - shift, y + size * 1.7, w * (.82 + row * .04), h * .035);
      for (let i = 0; i < n; i += 2) { c.fillStyle = '#f7f4ec'; c.fillRect(w * (.5 + (i - (n - 1) / 2) * (.082 + row * .012)) - shift, y + size * 1.62, size * .9, size * .3); }
    }
  }
  draw();
  setInterval(draw, 50);
  // One step to the side takes a second, as it does for people.
  cam.walk = (x, near) => { const from = {x: cam.x, near: cam.near}, start = performance.now(), move = setInterval(() => {
    const part = Math.min(1, (performance.now() - start) / 1000);
    cam.x = from.x + (x - from.x) * part; cam.near = from.near + (near - from.near) * part;
    if (part === 1) clearInterval(move); }, 50); };
  const media = navigator.mediaDevices || {};
  if (!navigator.mediaDevices) Object.defineProperty(navigator, 'mediaDevices', {value: media});
  media.getUserMedia = async wanted => {
    cam.opened += 1; cam.asked.push(wanted);
    if (cam.mode === 'wait') await new Promise(resolve => { cam.allow = resolve; });
    else if (cam.mode !== 'ok') throw new DOMException('no', cam.mode);
    const stream = film.captureStream(20), track = stream.getVideoTracks()[0];
    track.getSettings = () => ({width: film.width, height: film.height, ...(cam.facing && {facingMode: cam.facing}), ...(cam.zoom && {zoom: cam.zoom.now})});
    track.getCapabilities = () => (cam.zoom ? {zoom: {min: cam.zoom.min, max: cam.zoom.max, step: cam.zoom.step}} : {});
    track.applyConstraints = async ({advanced}) => { if (cam.zoomFails) throw new DOMException('no', 'OverconstrainedError'); cam.zoom.now = advanced[0].zoom; };
    cam.tracks.push(track);
    return stream;
  };
  // Every address of a photo that is still held.
  const made = window.madeUrls = new Set(), make = URL.createObjectURL, drop = URL.revokeObjectURL;
  URL.createObjectURL = blob => { const url = make.call(URL, blob); made.add(url); return url; };
  URL.revokeObjectURL = url => { made.delete(url); return drop.call(URL, url); };
})();"""
# A detector for the tests of what the page does with its answers. window.seenPeople is what it "sees".
DETECTOR = """function createPersonDetector() {
  let state = 'idle';
  return {get state() { return state; }, reason: null, async load() { state = 'ready'; return true; },
          async detect(bitmap) { bitmap.close(); return {people: window.seenPeople || [], ms: 5}; }, close() { state = 'idle'; window.detectorClosed = true; }};
}"""
ANSWER = {"counts": [31], "median": 31, "min": 31, "max": 31, "disagree": None}
SCAN = "#smartscan"
ALLOWED_LATIN = re.compile(r"SmartClass|Gemini|HTTPS|\bQR\b")


def in_state(page, *names, timeout=20_000):
    try:
        page.wait_for_function("names => names.includes(SmartScan.state)", arg=list(names), timeout=timeout)
    except Error as error:
        raise AssertionError(f"{page.evaluate('SmartScan.state')} and not {names}: {page.inner_text(SCAN) if page.locator(SCAN).count() else 'closed'}") from error


def key(page, text):
    return page.locator(f"{SCAN} button:visible", has_text=text)


def prepare(page, detector=None, **start):
    """The drawn camera for this page and for every page it opens later."""
    page.add_init_script(f"window.camStart = {json.dumps(start)};" + CAMERA)
    if detector:
        page.route("**/smartscan/detector.js*", lambda route: route.fulfill(body=detector, content_type="text/javascript"))
    else:  # the real file, on a device where its worker cannot start: the picture guidance must be enough
        page.route("**/detector-worker.js*", lambda route: route.abort())


class Gemini:
    """Stands in the way of the one request with photos, and remembers what was in it."""

    def __init__(self, page):
        self.page, self.sent, self.answers, self.others = page, [], [], []
        page.route("**/api/sessions/*/photos", self.answer)
        page.on("request", lambda request: self.others.append(request.url) if request.method not in ("GET", "HEAD") else None)

    def answer(self, route):
        self.sent.append(route.request)
        reply = self.answers.pop(0) if self.answers else ANSWER
        if callable(reply):
            reply(route)
        elif reply == "offline":
            route.abort("internetdisconnected")
        else:
            status, body = reply if isinstance(reply, tuple) else (200, reply)
            route.fulfill(status=status, json=body)

    def parts(self, index=-1):
        """(name, kind, size) of every part of the form."""
        body = self.sent[index].post_data_buffer
        boundary = self.sent[index].headers["content-type"].split("boundary=")[1].encode()
        found = []
        for part in body.split(b"--" + boundary)[1:-1]:
            head, _, content = part.partition(b"\r\n\r\n")
            kind = re.search(rb"Content-Type: (\S+)", head)
            found.append((re.search(rb'name="(\w+)"', head)[1].decode(), kind and kind[1].decode(), len(content) - 2))
        return found


def refusal(status, code, message):
    return status, {"detail": {"code": code, "message": message}}


@pytest.fixture
def board(people, api, classroom):
    """The lecturer in the step of counting, with the photo part open."""
    def make(phone=False, hebrew=False, detector=None, **start):
        page = people("lecturer@example.com", phone=phone, hebrew=hebrew)
        prepare(page, detector, **start)
        page.reload()
        page.wait_for_selector("#dashboard-section:not(.hidden), #session-view-section:not(.hidden)")
        api(page, "POST", f"/api/sessions/{classroom.id}/qr-control", {"enabled": False})
        # Another page of the app comes first in the history, as it does for people.
        page.evaluate("() => goHome()")
        open_lecture(page, classroom.id)
        page.wait_for_selector("#lecturer-active-tools[data-stage=verify]")
        page.click("#photo-estimate summary")
        page.gemini = Gemini(page)
        return page
    return make


@pytest.fixture
def phone(people, api, server, classroom):
    """The page behind the phone link, for somebody who is not signed in."""
    def make(hebrew=False, detector=None, link=None, **start):
        path = link or api(classroom.lecturer, "GET", f"/api/sessions/{classroom.id}/photo-link")["path"]
        page = people(phone=True)
        prepare(page, detector, **start)
        page.goto(server.url + path)
        if hebrew:
            page.evaluate("SC_I18N.toggle()")
        page.wait_for_selector("#smartscan-open:visible")
        page.gemini = Gemini(page)
        return page
    return make


def begin(page):
    page.click("#smartscan-open")
    in_state(page, "intro")
    page.locator(f"{SCAN} .ss-row button").last.click()  # "Start camera", or this computer's camera
    in_state(page, "overview", "holding")


def shoot(page, wanted=1):
    """Confirm the view and wait for so many photos. The class is seen from another place for each one."""
    for number in range(1, wanted + 1):
        if number > 1:
            page.evaluate("n => cam.walk([0, .05, .08][n - 1], [0, 3, 6][n - 1])", number)
        page.wait_for_timeout(1400 if number > 1 else 500)  # the step takes a second
        page.locator(f"{SCAN} .ss-actions button").first.click()
        try:
            page.wait_for_function("n => document.querySelector('#smartscan .ss-taken b')?.textContent === `${n}/3`", arg=number, timeout=20_000)
        except Error as error:
            raise AssertionError(f"No photo {number}: {page.inner_text(SCAN)}") from error


def review(page):
    if page.evaluate("SmartScan.state") != "review":
        in_state(page, "overview", "holding", "review")
        if page.evaluate("SmartScan.state") != "review":
            page.locator(f"{SCAN} .ss-actions button:nth-child(4)").click()
    in_state(page, "review")


def agree_to_send(page):
    for box in page.locator(f"{SCAN} .ss-page > .ss-check input").all():
        box.check()


def scan_and_review(page, wanted=1):
    begin(page)
    shoot(page, wanted)
    review(page)
    agree_to_send(page)


def everything_off(page):
    """No camera, no window, no address of a photo of the scan, and a page that can be used again."""
    assert page.evaluate("cam.tracks.every(track => track.readyState === 'ended')")
    assert page.locator(SCAN).count() == 0
    assert page.evaluate("document.querySelectorAll('[inert]').length") == 0
    assert not page.evaluate("document.documentElement.classList.contains('ss-open')")
    assert page.evaluate("madeUrls.size - (typeof steps === 'undefined' ? roomPhotos : steps).chosen().length") == 0  # the page keeps its own


# ---- the whole way

def test_lecturer_from_the_button_to_the_estimate(board, api, classroom):
    page = board()
    before = api(page, "GET", f"/api/sessions/{classroom.id}/live-state")
    page.gemini.answers = [{"counts": [31, 28, 30], "median": 30, "min": 28, "max": 31, "disagree": False}]
    begin(page)
    asked = page.evaluate("cam.asked[0]")
    assert asked["audio"] is False and asked["video"]["facingMode"] == {"ideal": "environment"}
    page.wait_for_timeout(2500)
    assert page.inner_text(f"{SCAN} .ss-taken b") == "0/3"  # nothing is taken before the lecturer says that everybody is in view
    shoot(page, 3)
    in_state(page, "review")  # three are enough, and the camera is off
    assert page.evaluate("cam.tracks.every(track => track.readyState === 'ended')")
    assert page.gemini.sent == [] and page.gemini.others == []
    send = key(page, "Send 3 photos")
    boxes = page.locator(f"{SCAN} .ss-page > .ss-check input")
    assert send.is_disabled()
    boxes.nth(0).check()
    assert send.is_disabled()
    boxes.nth(1).check()
    for box in page.locator(f"{SCAN} .ss-photos input").all():
        box.uncheck()
    assert page.locator(f"{SCAN} .ss-row .ss-main").is_disabled()
    for box in page.locator(f"{SCAN} .ss-photos input").all():
        box.check()
    assert not boxes.nth(0).is_checked() and send.is_disabled()  # it was said about other photos
    boxes.nth(0).check()
    send.click()
    in_state(page, "result")
    words = page.inner_text(f"{SCAN} .ss-page")
    assert "Photo 1: 31 · Photo 2: 28 · Photo 3: 30" in words and "28-31" in words and "Checked in" in words and "Scan: " in words and "Count: " in words
    assert page.inner_text(f"{SCAN} .ss-number strong") == "30"
    parts = page.gemini.parts()
    assert [part[:2] for part in parts] == [("files", "image/jpeg")] * 3 + [("consent", None), ("round", None)]
    assert all(size > 20_000 for name, _, size in parts if name == "files")
    key(page, "Finish").click()
    page.wait_for_selector(SCAN, state="detached")
    assert page.evaluate("document.activeElement.id") == "manual-people-count" and page.input_value("#manual-people-count") == ""
    assert page.locator("#room-photos strong").all_inner_texts() == ["Photo 1", "Photo 2", "Photo 3"]  # not "Front" or "Left side"
    after = api(page, "GET", f"/api/sessions/{classroom.id}/live-state")
    assert [after[name] for name in ("headcount", "attendance_approved", "checked_in_count", "crosscheck")] == [before[name] for name in ("headcount", "attendance_approved", "checked_in_count", "crosscheck")]
    assert len(page.gemini.sent) == 1 and len(page.gemini.others) == 1
    everything_off(page)


def test_phone_link_from_the_button_to_the_estimate(phone):
    page = phone()
    page.gemini.answers = [{"counts": [20, 40], "median": 30, "min": 20, "max": 40, "disagree": True}]
    scan_and_review(page, 2)
    key(page, "Send 2 photos").click()
    in_state(page, "result")
    words = page.inner_text(f"{SCAN} .ss-page")
    assert "The photos disagree" in words and "on the lecturer's screen" in words and "Checked in" not in words
    assert page.gemini.sent[0].headers["x-photo-token"]
    assert [part[:2] for part in page.gemini.parts()] == [("files", "image/jpeg")] * 2 + [("consent", None)]
    key(page, "Finish").click()
    page.wait_for_selector(SCAN, state="detached")
    assert "disagree" in page.inner_text("#phone-message")
    everything_off(page)
    page.click("#smartscan-open")  # and it opens again
    in_state(page, "intro")


def test_details_are_only_for_looking(board):
    page = board(zoom={"min": 1, "max": 4, "step": 0.1, "now": 1})
    begin(page)
    shoot(page)
    in_state(page, "overview", "holding")
    key(page, "Look closer").click()
    in_state(page, "inspection")
    assert page.locator(f"{SCAN} .ss-tag").inner_text() == "Not counted: only for looking"
    assert page.locator(f"{SCAN} .ss-zoom:visible").all_inner_texts() == ["1×", "1.5×", "2×"]
    key(page, "2×").click()
    page.wait_for_selector(f"{SCAN} .ss-zoom[aria-pressed=true]:has-text('2×')")
    key(page, "Left").click()
    assert "Checked" in key(page, "Left").inner_text()
    for number in (1, 2):
        page.wait_for_selector(f"{SCAN} button:has-text('looking only'):not(:disabled)")
        page.wait_for_timeout(300)
        key(page, "looking only").click()
        page.wait_for_timeout(500)
    assert page.inner_text(f"{SCAN} .ss-taken b") == "1/3"
    key(page, "Back to the wide view").click()
    in_state(page, "overview", "holding")
    assert page.evaluate("cam.zoom.now") == 1
    review(page)
    assert page.locator(f"{SCAN} .ss-details img").count() == 2 and page.locator(f"{SCAN} .ss-details input").count() == 0
    agree_to_send(page)
    key(page, "Send 1 photo").click()
    in_state(page, "result")
    assert [part[0] for part in page.gemini.parts()] == ["files", "consent", "round"]


# ---- the camera

@pytest.mark.parametrize("mode,title", [("NotAllowedError", "The camera is blocked"), ("NotFoundError", "No camera was found"),
                                        ("NotReadableError", "The camera did not start")])
def test_no_camera_says_why_and_the_rest_works(board, mode, title):
    page = board(mode=mode)
    page.click("#smartscan-open")
    key(page, "Use this computer's camera").click()
    in_state(page, "recovery")
    assert page.inner_text(f"{SCAN} h3") == title
    assert key(page, "Try again").count() == (0 if mode == "NotFoundError" else 1)
    if mode == "NotAllowedError":
        page.evaluate("cam.mode = 'ok'")
        key(page, "Try again").click()
        in_state(page, "overview", "holding")
    key(page, "Count by hand").click()
    assert page.evaluate("document.activeElement.id") == "manual-people-count"
    assert page.locator("#room-photos button:visible").count() == 6 and page.gemini.others == []
    everything_off(page)


def test_a_page_without_https_offers_files(phone):
    page = phone()
    page.evaluate("Object.defineProperty(window, 'isSecureContext', {value: false})")
    page.click("#smartscan-open")
    key(page, "Start camera").click()
    in_state(page, "recovery")
    assert "HTTPS" in page.inner_text(f"{SCAN} .ss-page") and page.evaluate("cam.opened") == 0
    key(page, "Close").click()
    everything_off(page)
    assert page.locator("#phone-photos button:visible").count() == 3


def test_closed_while_the_browser_asks(board):
    """The permission arrives after the window is gone: the camera is turned off at once."""
    page = board(mode="wait")
    page.click("#smartscan-open")
    key(page, "Use this computer's camera").click()
    page.wait_for_function("Boolean(cam.allow)")
    page.keyboard.press("Escape")
    page.evaluate("cam.allow()")
    page.wait_for_function("cam.tracks.length === 1 && cam.tracks[0].readyState === 'ended'")
    everything_off(page)


@pytest.mark.parametrize("zoom,shown", [(None, []), ({"min": 1, "max": 1, "step": 0, "now": 1}, []),
                                        ({"min": 1, "max": 1.6, "step": 0.5, "now": 1}, ["1×", "1.5×"]),
                                        ({"min": 0.5, "max": 8, "step": 0.1, "now": 1}, ["1×", "1.5×", "2×"])])
def test_zoom_is_offered_only_where_it_is_real(phone, zoom, shown):
    page = phone(zoom=zoom)
    begin(page)
    key(page, "Look closer").click()
    in_state(page, "inspection")
    assert page.locator(f"{SCAN} .ss-zoom:visible").all_inner_texts() == shown
    if zoom and zoom["min"] == 0.5:
        assert page.evaluate("cam.zoom.now") == 0.5  # it starts at the widest view


def test_a_failed_zoom_does_not_stop_the_scan(phone):
    page = phone(zoom={"min": 1, "max": 4, "step": 0.1, "now": 1})
    begin(page)
    key(page, "Look closer").click()
    page.evaluate("cam.zoomFails = true")
    key(page, "2×").click()
    page.wait_for_selector(f"{SCAN} .ss-note:has-text('The zoom did not change')")
    assert page.locator(f"{SCAN} .ss-zoom[aria-pressed=true]").inner_text() == "1×"
    key(page, "Back to the wide view").click()
    in_state(page, "overview", "holding")
    shoot(page)


def test_the_preview_is_a_mirror_only_for_a_front_camera(board):
    page = board(facing="user")
    begin(page)
    assert "matrix(-1" in page.evaluate("getComputedStyle(document.querySelector('#smartscan video')).transform")
    page.keyboard.press("Escape")
    page.evaluate("cam.facing = 'environment'")
    begin(page)
    assert page.evaluate("getComputedStyle(document.querySelector('#smartscan video')).transform") == "none"
    assert page.evaluate("getComputedStyle(document.querySelector('#smartscan video')).objectFit") == "contain"


def test_background_and_resume_keep_the_photos(phone):
    page = phone()
    begin(page)
    shoot(page)
    page.evaluate("""Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                     document.dispatchEvent(new Event('visibilitychange'))""")
    in_state(page, "recovery")
    assert page.evaluate("cam.tracks[0].readyState") == "ended"
    page.evaluate("Object.defineProperty(document, 'hidden', {configurable: true, get: () => false}); document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(600)
    assert page.evaluate("[SmartScan.state, cam.opened]") == ["recovery", 1]  # it never opens by itself
    assert page.inner_text(f"{SCAN} h3") == "The scan is paused"
    key(page, "Continue scanning").click()
    in_state(page, "overview", "holding")
    assert page.inner_text(f"{SCAN} .ss-taken b") == "1/3" and key(page, "The whole class is in view").is_visible()


def test_the_camera_is_taken_away(phone):
    page = phone()
    begin(page)
    page.evaluate("cam.tracks[0].stop(); cam.tracks[0].dispatchEvent(new Event('ended'))")
    in_state(page, "recovery")
    assert page.inner_text(f"{SCAN} h3") == "The camera stopped"
    key(page, "Try again").click()
    in_state(page, "overview", "holding")


def test_turning_the_phone_asks_again(phone):
    page = phone()
    begin(page)
    shoot(page)
    page.set_viewport_size({"width": 780, "height": 375})
    page.evaluate("Object.assign(cam, {w: 720, h: 1280})")
    page.wait_for_selector(f"{SCAN} button:has-text('The whole class is in view'):visible")
    for button in page.locator(f"{SCAN} button:visible").all():
        box = button.bounding_box()
        assert box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= 780 and box["y"] + box["height"] <= 375.5 and box["height"] >= 44, button.inner_text()
    assert page.inner_text(f"{SCAN} .ss-taken b") == "1/3" and sideways(page) <= 0


# ---- people at the edge, and a device without the detector

PERSON = {"x": 0.0, "y": 0.4, "w": 0.1, "h": 0.2, "score": 0.9}


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
@pytest.mark.parametrize("facing,x,side", [("environment", 0.0, "left"), ("environment", 0.9, "right"), ("user", 0.0, "right")])
def test_somebody_cut_off_is_asked_about_and_the_arrow_agrees(phone, hebrew, facing, x, side):
    page = phone(hebrew=hebrew, detector=DETECTOR, facing=facing)
    page.evaluate("person => { window.seenPeople = [person, {...person, x: .4}]; }", {**PERSON, "x": x})
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue[data-direction={side}]")
    words = {"left": ("left", "שמאלה"), "right": ("right", "ימינה")}[side][hebrew]
    assert words in page.inner_text(f"{SCAN} .ss-cue p")
    # The arrow is drawn to the right, and turned half a circle for the left. The language never turns it.
    turned = page.evaluate("getComputedStyle(document.querySelector('#smartscan .ss-arrow')).transform")
    assert turned.startswith("matrix(-1") if side == "left" else turned == "none"
    whole = page.locator(f"{SCAN} .ss-actions button").nth(0)
    whole.click()
    page.wait_for_selector(f"{SCAN} .ss-cue[data-kind=ask][data-direction={side}]")
    page.wait_for_timeout(1500)
    assert page.inner_text(f"{SCAN} .ss-taken b") == "0/3"
    page.locator(f"{SCAN} .ss-actions button").nth(1).click()  # yes, that is the edge
    page.wait_for_function("document.querySelector('#smartscan .ss-taken b').textContent === '1/3'", timeout=20_000)


def test_without_the_detector_the_scan_still_works(phone):
    page = phone()  # its worker is refused
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-note:has-text('Person detection is not available')")
    shoot(page)


# ---- sending

def test_offline_then_one_more_try(phone):
    page = phone()
    page.gemini.answers = ["offline"]
    scan_and_review(page)
    key(page, "Send 1 photo").click()
    in_state(page, "recovery")
    assert page.inner_text(f"{SCAN} h3") == "No connection to SmartClass" and key(page, "Count by hand").is_visible()
    key(page, "Send again").dblclick()
    in_state(page, "result")
    assert len(page.gemini.sent) == 2 and page.gemini.parts(0)[0][0] == "files"
    assert page.gemini.parts(1) == page.gemini.parts(0)  # the same photo


@pytest.mark.parametrize("reply,title,again", [
    (refusal(403, "PHOTO_LINK_INVALID", "This photo link is no longer valid. Scan the new link"), "no longer valid", False),
    (refusal(409, "ENDED", "This lecture has ended"), "This lecture has ended", False),
    (refusal(409, "APPROVED", "Attendance is already approved"), "already approved", False),
    (refusal(409, "REPLACED", "Newer photos were sent, so this count was dropped"), "this count was dropped", False),
    (refusal(409, "RESTARTED", "Check-in was reopened during the count. Take new photos after it closes"), "reopened during the count", False),
    ((429, {"detail": "The test accounts used all their AI for today. Try again tomorrow"}), "used all their AI", True),
    (refusal(503, "AI_FAILED", "Gemini could not count the photos. Try again, or count the people yourself"), "could not count", True),
    (refusal(503, "AI_NOT_CONFIGURED", "Photo estimates need a Gemini key on the server. Count the people yourself instead"), "need a Gemini key", False),
])
def test_what_the_server_refuses(phone, reply, title, again):
    page = phone()
    page.gemini.answers = [reply]
    scan_and_review(page)
    key(page, "Send 1 photo").click()
    in_state(page, "recovery")
    assert title in page.inner_text(f"{SCAN} .ss-page")
    assert key(page, "Send again").count() == int(again) and key(page, "Count by hand").is_visible()
    key(page, "Count by hand").click()
    everything_off(page)
    assert "lecturer's screen" in page.inner_text("#phone-message") and len(page.gemini.sent) == 1


@pytest.mark.parametrize("change", ["approve", "end"])
def test_the_real_server_refuses_an_old_link(phone, api, classroom, change):
    page = phone()
    scan_and_review(page)
    page.unroute("**/api/sessions/*/photos")  # refused before Gemini is asked, and this server has no key
    if change == "end":
        api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/close", {"approve_mismatch": True})
    else:
        api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/headcount", {"people": 0})
        api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/approve", {"approve_mismatch": False})
    key(page, "Send 1 photo").click()
    in_state(page, "recovery")
    assert "no longer valid" in page.inner_text(f"{SCAN} .ss-page") and key(page, "Send again").count() == 0


def test_no_answer_in_time(phone):
    page = phone()
    page.evaluate("""SmartScan.open({canSend: () => true, phone: true, byHand() {},
        send: async () => ({ok: false, status: 0, data: {code: 'TIMEOUT', detail: 'The server took too long to answer. Try again'}})})""")
    key(page, "Start camera").click()
    in_state(page, "overview", "holding")
    shoot(page)
    review(page)
    agree_to_send(page)
    key(page, "Send 1 photo").click()
    in_state(page, "recovery")
    assert page.inner_text(f"{SCAN} h3") == "No answer yet" and key(page, "Send again").is_visible()


def test_many_taps_are_one_request(board):
    page = board()
    waiting = []
    page.gemini.answers = [waiting.append]
    scan_and_review(page)
    page.evaluate("""() => { const send = document.querySelector('#smartscan .ss-row .ss-main'); for (let i = 0; i < 5; i++) send.click(); }""")
    in_state(page, "submitting")
    page.wait_for_timeout(300)
    assert len(page.gemini.sent) == 1 and page.is_disabled("#photo-estimate-button")
    waiting[0].fulfill(json=ANSWER)
    in_state(page, "result")
    page.evaluate("() => { for (let i = 0; i < 3; i++) document.querySelector('#smartscan .ss-row .ss-main')?.click(); }")
    everything_off(page)
    assert len(page.gemini.sent) == 1


def test_an_answer_after_closing_changes_nothing(phone):
    page = phone()
    waiting = []
    page.gemini.answers = [waiting.append]
    scan_and_review(page)
    key(page, "Send 1 photo").click()
    in_state(page, "submitting")
    page.wait_for_timeout(800)  # an earlier press is taken for the second half of a double press on Send
    key(page, "Cancel").click()
    everything_off(page)
    page.click("#smartscan-open")
    with contextlib.suppress(Exception):  # the page has already let go of this request
        waiting[0].fulfill(json=ANSWER)
    page.wait_for_timeout(500)
    assert page.evaluate("SmartScan.state") == "intro" and page.inner_text("#phone-message") == ""


# ---- choosing the photos

def test_remove_retake_and_new_scan(phone):
    page = phone()
    begin(page)
    shoot(page, 2)
    review(page)
    agree_to_send(page)
    page.locator(f"{SCAN} .ss-picture").first.click()
    assert page.locator(f"{SCAN} .ss-large img").is_visible()
    page.keyboard.press("Escape")  # only the large picture closes
    assert page.evaluate("SmartScan.state") == "review" and page.locator(f"{SCAN} .ss-large").count() == 0
    key(page, "Remove").first.click()
    assert page.locator(f"{SCAN} .ss-photos li").count() == 1
    assert key(page, "Send 1 photo").is_disabled()  # the photos changed, so it has to be said again
    assert "nothing to compare" in page.inner_text(f"{SCAN} .ss-page")
    key(page, "Take again").click()
    in_state(page, "overview", "holding")
    assert page.inner_text(f"{SCAN} .ss-taken b") == "0/3"
    shoot(page)
    review(page)
    key(page, "Scan again").click()
    in_state(page, "overview", "holding")
    assert page.inner_text(f"{SCAN} .ss-taken b") == "0/3" and page.gemini.others == []
    page.locator(f"{SCAN} .ss-round").first.click()
    everything_off(page)


def boxes_of(page):
    return page.locator(f"{SCAN} .ss-page > .ss-check input")


@pytest.mark.parametrize("change", ["included again", "one more photo"])
def test_the_whole_class_is_said_again_for_other_photos(phone, change):
    page = phone()
    scan_and_review(page, 1 if change == "one more photo" else 2)
    if change == "included again":
        first = page.locator(f"{SCAN} .ss-photos input").first
        first.uncheck()
        assert not boxes_of(page).nth(0).is_checked()
        boxes_of(page).nth(0).check()
        first.check()
    else:
        key(page, "Add a photo").click()
        in_state(page, "overview", "holding")
        page.evaluate("cam.walk(.05, 3)")
        page.wait_for_timeout(1500)
        key(page, "The whole class is in view").click()
        page.wait_for_function("document.querySelector('#smartscan .ss-taken b').textContent === '2/3'", timeout=20_000)
        review(page)
    assert not boxes_of(page).nth(0).is_checked() and boxes_of(page).nth(1).is_checked()
    assert key(page, "Send 2 photos").is_disabled()


def test_a_photo_that_was_not_taken_again_still_guards_its_view(phone):
    """Otherwise two photos from one place would look like two views that agree."""
    page = phone()
    scan_and_review(page)
    key(page, "Take again").click()
    in_state(page, "overview", "holding")
    review(page)
    key(page, "Add a photo").click()
    in_state(page, "overview", "holding")
    page.wait_for_timeout(1200)
    page.locator(f"{SCAN} .ss-actions button").first.click()
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('This is the same view')")
    page.wait_for_timeout(2500)
    assert page.inner_text(f"{SCAN} .ss-taken b") == "1/3"


def test_a_photo_stays_until_the_new_one_is_taken(phone):
    page = phone()
    begin(page)
    shoot(page)
    review(page)
    old = page.locator(f"{SCAN} .ss-photos img").get_attribute("src")
    key(page, "Take again").click()
    in_state(page, "overview", "holding")
    key(page, "Review").click()  # changed their mind
    in_state(page, "review")
    assert page.locator(f"{SCAN} .ss-photos img").get_attribute("src") == old
    key(page, "Take again").click()
    in_state(page, "overview", "holding")
    shoot(page)
    review(page)
    assert page.locator(f"{SCAN} .ss-photos img").count() == 1 and page.locator(f"{SCAN} .ss-photos img").get_attribute("src") != old


def test_a_blurred_photo_is_taken_again_and_then_marked(phone):
    page = phone()
    page.evaluate("() => { window.asked = 0; ScanMeasure.stillIsSharp = () => { asked += 1; return false; }; }")
    begin(page)
    key(page, "The whole class is in view").click()
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('Hold steady')")
    assert page.inner_text(f"{SCAN} .ss-taken b") == "0/3"
    page.wait_for_function("document.querySelector('#smartscan .ss-taken b').textContent === '1/3'", timeout=30_000)
    assert page.evaluate("asked") == 4
    review(page)
    assert "may be a little blurred" in page.inner_text(f"{SCAN} .ss-photos")


def test_the_same_view_twice_asks_for_a_step(phone):
    page = phone()
    begin(page)
    shoot(page)
    in_state(page, "overview", "holding")
    key(page, "The whole class is in view").click()
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('This is the same view')")
    assert key(page, "Review").is_visible() and page.inner_text(f"{SCAN} .ss-taken b") == "1/3"


def test_the_question_leaves_with_the_person_at_the_edge(phone):
    page = phone(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue[data-direction=left]")
    # A double press: the second half lands on the answer that took the place of the button.
    page.evaluate("() => { const keys = document.querySelectorAll('#smartscan .ss-actions button'); keys[0].click(); keys[1].click(); }")
    page.wait_for_timeout(300)
    assert key(page, "Yes, that is the edge").is_visible() and page.evaluate("SmartScan.state") == "overview"
    page.evaluate("window.seenPeople = []")
    key(page, "The whole class is in view").wait_for()
    assert key(page, "Yes, that is the edge").count() == 0 and key(page, "Look closer").is_visible()


def test_a_failed_scan_leaves_the_ordinary_steps_empty(board, phone):
    for page in (board(), phone()):
        page.gemini.answers = [refusal(503, "AI_FAILED", "Gemini could not count the photos. Try again, or count the people yourself"), "offline", ANSWER]
        lists, consent = ("#room-photos", "#photo-consent") if page.locator("#room-photos").count() else ("#phone-photos", "#phone-consent")
        scan_and_review(page)
        key(page, "Send 1 photo").click()
        for _ in range(2):
            in_state(page, "recovery")
            page.wait_for_timeout(300)
            assert page.locator(f"{lists} .filled").count() == 0 and not page.is_checked(consent)
            assert page.locator(f"{lists} strong").first.inner_text() == "Front"
            key(page, "Send again").click()
            page.wait_for_timeout(700)
        in_state(page, "result")
        assert page.locator(f"{lists} .filled").count() == 1 and page.locator(f"{lists} strong").first.inner_text() == "Photo 1"
        key(page, "Finish").click()
        page.locator(f"{lists} .row-remove").click()
        assert page.locator(f"{lists} strong").first.inner_text() == "Front"


# ---- leaving

@pytest.mark.parametrize("way", ["escape", "x", "hand", "back", "leave", "pagehide", "cancel"])
def test_every_way_out_of_the_lecturer_page_turns_the_camera_off(board, way):
    page = board()
    begin(page)
    if way == "cancel":
        shoot(page)
        review(page)
        key(page, "Cancel").click()
    else:
        {"escape": lambda: page.keyboard.press("Escape"), "x": lambda: page.locator(f"{SCAN} .ss-round").first.click(),
         "hand": lambda: key(page, "Count by hand").click(), "back": page.go_back, "leave": lambda: page.evaluate("goHome()"),
         "pagehide": lambda: page.evaluate("dispatchEvent(new PageTransitionEvent('pagehide'))")}[way]()
    page.wait_for_selector(SCAN, state="detached")
    everything_off(page)
    assert page.is_visible("#dashboard-section") == (way == "leave")
    assert page.is_visible("#session-view-section") == (way != "leave")
    if way in ("escape", "x", "back", "cancel"):
        assert page.evaluate("document.activeElement.id") == "smartscan-open"
    if way == "back":  # the page under it is still in the history
        page.go_back()
        page.wait_for_selector("#dashboard-section:not(.hidden)")
    assert page.gemini.others == []


def test_back_on_the_phone_closes_the_scan_and_stays(phone):
    page = phone()
    address = page.url
    begin(page)
    page.go_back()
    page.wait_for_selector(SCAN, state="detached")
    assert page.url == address and page.is_visible("#phone-form")
    everything_off(page)
    for _ in range(3):  # opened again before the browser has finished going back
        page.evaluate("document.getElementById('smartscan-open').click()")
        page.keyboard.press("Escape")
    page.click("#smartscan-open")
    page.wait_for_timeout(300)
    assert page.evaluate("[SmartScan.state, history.state?.smartscan]") == ["intro", True]
    page.keyboard.press("Escape")
    page.wait_for_function("history.state === null")
    assert page.url == address


def test_the_keyboard_stays_in_the_window(board):
    page = board()
    begin(page)
    for _ in range(12):
        page.keyboard.press("Tab")
        assert page.evaluate("document.querySelector('#smartscan').contains(document.activeElement)")
    page.keyboard.press("Shift+Tab")
    page.evaluate("document.getElementById('manual-people-count').focus()")
    assert page.evaluate("document.querySelector('#smartscan').contains(document.activeElement)")
    assert page.locator(f"{SCAN} [aria-live]").count() == 1


def test_a_new_round_closes_an_old_scan(board, api, classroom):
    page = board()
    begin(page)
    shoot(page)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {"round": 1})
    page.wait_for_selector(SCAN, state="detached")
    page.wait_for_selector("#app-toast:has-text('The attendance changed')")
    everything_off(page)


def test_photos_never_reach_another_round(board, api, classroom):
    """No connection, and meanwhile the attendance starts again on another screen: the old photos cannot be sent."""
    page = board()
    round_now = api(page, "GET", f"/api/sessions/{classroom.id}/live-state")["attendance_round"]
    page.gemini.answers = ["offline"]
    scan_and_review(page)
    key(page, "Send 1 photo").click()
    in_state(page, "recovery")
    assert f'name="round"\r\n\r\n{round_now}\r\n'.encode() in page.gemini.sent[0].post_data_buffer
    link = page.get_attribute("#mobile-photo-link", "href")
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {"round": round_now})
    page.wait_for_selector(SCAN, state="detached")
    everything_off(page)
    assert len(page.gemini.sent) == 1
    page.wait_for_function("old => document.querySelector('#mobile-photo-link').href !== old", arg=link)  # the old link ended too


def test_the_reason_stays_when_the_round_changed_during_the_count(board, api, classroom):
    page = board()
    waiting = []
    page.gemini.answers = [waiting.append]
    scan_and_review(page)
    key(page, "Send 1 photo").click()
    in_state(page, "submitting")
    page.wait_for_timeout(200)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {"round": 1})
    page.wait_for_function("lastAttendanceState.attendance_round === 2")
    waiting[0].fulfill(status=409, json={"detail": {"code": "RESTARTED", "message": "Check-in was reopened during the count. Take new photos after it closes"}})
    in_state(page, "recovery")
    page.wait_for_timeout(1500)
    assert "reopened during the count" in page.inner_text(f"{SCAN} .ss-page") and key(page, "Send again").count() == 0


def test_the_ordinary_photos_know_their_round(board, api, classroom):
    page = board()
    picture = {"name": "a.jpg", "mimeType": "image/jpeg", "buffer": b"x" * 100}
    page.locator("#room-photos input").first.set_input_files(picture)
    page.check("#photo-consent")
    page.click("#photo-estimate-button")
    page.wait_for_function("!estimateRunning && document.querySelector('#room-photos b')")
    assert b'name="round"\r\n\r\n1\r\n' in page.gemini.sent[0].post_data_buffer
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {"round": 1})
    page.wait_for_function("roomPhotos.chosen().length === 0")
    assert not page.is_checked("#photo-consent")


# ---- who sees the button

def test_only_the_lecturer_has_the_button(people, classroom):
    student = people("student@example.com", phone=True)
    open_lecture(student, classroom.id)
    assert student.is_hidden("#smartscan-open")
    student.evaluate("openSmartScan()")
    assert student.evaluate("SmartScan.isOpen()") is False


def test_on_a_computer_the_phone_comes_first(board):
    page = board()
    page.click("#smartscan-open")
    keys = page.locator(f"{SCAN} .ss-row button").all_inner_texts()
    assert keys == ["Use my phone", "Use this computer's camera"]
    key(page, "Use my phone").click()
    page.wait_for_selector("#phone-qr-overlay:not(.hidden) #phone-qr-large[src]")
    assert page.evaluate("cam.opened") == 0
    everything_off(page)


@pytest.fixture
def server(request):
    running = Server(**getattr(request, "param", {"DEMO_USE_SERVICES": "1", "GEMINI_API_KEY": "not-a-key"}))
    yield running
    running.stop()


@pytest.mark.parametrize("server", [{"SMARTSCAN": "0"}], indirect=True)
def test_switched_off(people, api, server, classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.click("#qr-toggle-button")
    page.wait_for_selector("#lecturer-active-tools[data-stage=verify]")
    page.click("#photo-estimate summary")
    assert page.is_hidden("#smartscan-open") and page.locator("#room-photos button:visible").count() == 6
    other = people(phone=True, path=api(page, "GET", f"/api/sessions/{classroom.id}/photo-link")["path"])
    other.wait_for_timeout(500)
    assert other.is_hidden("#smartscan-open") and other.locator("#phone-photos button:visible").count() == 3


@pytest.mark.parametrize("server", [{}], indirect=True)
def test_without_a_gemini_key_the_button_says_what_is_missing(people, api, server, classroom):
    page = classroom.lecturer
    open_lecture(page, classroom.id)
    page.click("#qr-toggle-button")
    page.wait_for_selector("#lecturer-active-tools[data-stage=verify]")
    page.click("#photo-estimate summary")
    page.wait_for_selector("#smartscan-open:visible")
    assert page.is_disabled("#smartscan-open") and "Gemini key" in page.inner_text("#photo-estimate .photo-off")
    other = people(phone=True, path=api(page, "GET", f"/api/sessions/{classroom.id}/photo-link")["path"])
    other.wait_for_selector("#smartscan-note:has-text('Gemini key')")
    assert other.is_disabled("#smartscan-open")


# ---- Hebrew

def no_english(page, where):
    words = page.evaluate("""() => { const root = document.querySelector('#smartscan'), out = [root.innerText];
        root.querySelectorAll('[aria-label], [alt]').forEach(n => out.push(n.getAttribute('aria-label') || '', n.getAttribute('alt') || ''));
        return out.join('\\n'); }""")
    left = re.findall(r"[A-Za-z]{2,}", ALLOWED_LATIN.sub("", words))
    assert not left, (where, left)


def test_hebrew_on_every_screen(phone):
    page = phone(hebrew=True, zoom={"min": 1, "max": 4, "step": 0.1, "now": 1})
    page.click("#smartscan-open")
    no_english(page, "intro")
    page.locator(f"{SCAN} .ss-row button").last.click()
    in_state(page, "overview", "holding")
    no_english(page, "overview")
    shoot(page)
    no_english(page, "captured")
    in_state(page, "overview", "holding")
    page.locator(f"{SCAN} .ss-actions button:visible", has_text="מבט מקרוב").click()
    no_english(page, "inspection")
    strip = [page.locator(f"{SCAN} .ss-side", has_text=name).bounding_box()["x"] for name in ("שמאל", "מרכז", "ימין")]
    assert strip == sorted(strip)  # left stays on the left
    page.wait_for_selector(f"{SCAN} .ss-actions .ss-main:visible:not(:disabled)")
    page.locator(f"{SCAN} .ss-actions .ss-main:visible").click()
    page.wait_for_timeout(500)
    page.evaluate("Object.defineProperty(document, 'hidden', {configurable: true, get: () => true}); document.dispatchEvent(new Event('visibilitychange'))")
    in_state(page, "recovery")
    no_english(page, "paused")
    page.evaluate("Object.defineProperty(document, 'hidden', {configurable: true, get: () => false})")
    page.locator(f"{SCAN} .ss-row button", has_text="בדקו את התמונות").click()
    no_english(page, "review")
    agree_to_send(page)
    page.gemini.answers = [refusal(503, "AI_FAILED", "Gemini could not count the photos. Try again, or count the people yourself")]
    page.locator(f"{SCAN} .ss-row .ss-main").first.click()
    in_state(page, "recovery")
    no_english(page, "refused")
    page.locator(f"{SCAN} .ss-row .ss-main").first.click()
    in_state(page, "result")
    no_english(page, "result")


def test_every_sentence_has_hebrew(phone):
    """Also those that need a broken camera or a crowded picture to be seen."""
    page = phone()
    source = page.request.get(page.url.split("/mobile-photo")[0] + "/static/js/smartscan/smartscan.js").text()
    code = "\n".join(line.split("//")[0] if "http" not in line else line for line in source.split("*/", 1)[1].splitlines())
    lines = {re.sub(r"\\(.)", r"\1", double or single) for double, single in re.findall(r'"([^"\n]+)"|\'((?:[^\'\\\n]|\\.)+)\'', code)}
    sentences = sorted(line for line in lines if re.match(r"[A-Z][a-z]+( [a-z']+|[.…]|$)", line) and not re.search(r"Error$|^(Tab|Escape)$|^Smart scan could", line))
    assert len(sentences) > 90
    missing = page.evaluate("""lines => { SC_I18N.toggle(); return lines.filter(line => !/[\\u0590-\\u05FF]/.test(SC_I18N.t(line))); }""", sentences)
    assert missing == []


def test_with_the_real_detector(phone):
    """The real files of the detector in the real page: it loads, looks, never asks another site, and stops with the scan."""
    page = phone()
    page.unroute("**/detector-worker.js*")
    asked = []
    page.on("request", lambda request: asked.append(request.url))
    begin(page)
    shoot(page)
    page.wait_for_function("() => performance.getEntriesByType('resource').length > 0")
    page.wait_for_timeout(3000)
    assert page.locator(f"{SCAN} .ss-note").inner_text() == "", "the detector did not start"
    assert any("detector-worker.js" in url for url in asked)
    assert all(re.match(r"(blob:)?http://localhost:", url) for url in asked), asked
    page.keyboard.press("Escape")
    everything_off(page)
