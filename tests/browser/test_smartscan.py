"""The smart scan on the two pages: real server, real screens, real measuring and guiding.

The camera is a film of a drawn classroom (nobody real), and the answer of Gemini is written here: no photo leaves the computer.
"""
import contextlib
import json
import re

import pytest
from playwright.sync_api import Error, expect

from .conftest import Server, open_lecture, sideways

# window.cam moves the drawn classroom: x and y as shares of the picture, near = parallax of the first rows, mode = how it opens.
CAMERA = """(() => {
  const cam = window.cam = Object.assign({x: 0, y: 0, near: 0, w: 1280, h: 720, mode: 'ok', zoom: null, zoomFails: false, facing: 'environment', devices: [['one', 'Built-in camera']], opened: 0, asked: [], tracks: []}, window.camStart || {});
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
    const id = wanted.video.deviceId?.exact ?? cam.devices[0][0];
    if (!cam.devices.some(device => device[0] === id)) throw new DOMException('no', 'OverconstrainedError');
    if (cam.busy === id) throw new DOMException('no', 'NotReadableError');
    const stream = film.captureStream(20), track = stream.getVideoTracks()[0];
    track.getSettings = () => ({deviceId: id, width: film.width, height: film.height, ...(cam.facing && {facingMode: cam.facing}), ...(cam.zoom && {zoom: cam.zoom.now})});
    track.getCapabilities = () => (cam.zoom ? {zoom: {min: cam.zoom.min, max: cam.zoom.max, step: cam.zoom.step}} : {});
    track.applyConstraints = async ({advanced}) => { if (cam.zoomFails) throw new DOMException('no', 'OverconstrainedError'); cam.zoom.now = advanced[0].zoom; };
    cam.tracks.push(track);
    return stream;
  };
  media.enumerateDevices = async () => [...cam.devices.map(([deviceId, label]) => ({kind: 'videoinput', deviceId, label})), {kind: 'audioinput', deviceId: 'mic', label: 'Microphone'}];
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
ANSWER = {"people": 31, "points": [[30 * n + 20, 400 + 10 * (n % 7)] for n in range(31)]}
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
        page.add_init_script("""{ const real = window.matchMedia.bind(window);  // a finger, and not a mouse
            window.matchMedia = query => (query === '(pointer: coarse)' ? {matches: true} : real(query)); }""")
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
    in_state(page, "scanning", "captured")


def photos(page):
    """How many photos were taken: the one that waits for the review, or that is already there."""
    return int(page.evaluate("SmartScan.state") in ("captured", "review"))


def shoot(page):
    """Wait for the photo without pressing anything."""
    in_state(page, "review", timeout=25_000)


def scan_and_review(page):
    begin(page)
    shoot(page)


ZOOM = {"min": 1, "max": 4, "step": 0.1, "now": 1}
SEND = "Everyone is in the photo. Send"


def everything_off(page):
    """No camera, no window, no address of a photo of the scan, and a page that can be used again."""
    assert page.evaluate("cam.tracks.every(track => track.readyState === 'ended')")
    assert page.locator(SCAN).count() == 0
    assert page.evaluate("document.querySelectorAll('[inert]').length") == 0
    assert not page.evaluate("document.documentElement.classList.contains('ss-open')")
    assert page.evaluate("madeUrls.size - Number(Boolean(classPhoto.file))") == 0  # the page keeps its own


# ---- the whole way

def test_lecturer_from_the_button_to_the_estimate(board, api, classroom):
    """One photo without a press, one look, and one press to send."""
    page = board(detector=DETECTOR, zoom=ZOOM)
    page.evaluate("window.seenPeople = [{x: .3, y: .4, w: .06, h: .1, score: .9}]")
    before = api(page, "GET", f"/api/sessions/{classroom.id}/live-state")
    begin(page)
    asked = page.evaluate("cam.asked[0]")
    assert asked["audio"] is False and asked["video"]["facingMode"] == {"ideal": "environment"}
    shoot(page)
    assert page.evaluate("cam.tracks.every(track => track.readyState === 'ended')")
    assert page.gemini.sent == [] and page.gemini.others == []
    assert page.locator(f"{SCAN} .ss-picture img").count() == 1
    key(page, SEND).click()
    in_state(page, "result")
    words = page.inner_text(f"{SCAN} .ss-page")
    assert "Checked in" in words and "Photo: " in words and "Count: " in words and "without a dot" in words
    assert page.inner_text(f"{SCAN} .ss-number strong") == "31"
    parts = page.gemini.parts()
    assert [part[:2] for part in parts] == [("files", "image/jpeg"), ("consent", None), ("round", None)] and parts[0][2] > 20_000
    key(page, "Finish").click()
    page.wait_for_selector(SCAN, state="detached")
    assert page.evaluate("document.activeElement.id") == "manual-people-count" and page.input_value("#manual-people-count") == ""
    after = api(page, "GET", f"/api/sessions/{classroom.id}/live-state")
    assert [after[name] for name in ("headcount", "attendance_approved", "checked_in_count", "crosscheck")] == [before[name] for name in ("headcount", "attendance_approved", "checked_in_count", "crosscheck")]
    assert len(page.gemini.sent) == 1 and len(page.gemini.others) == 1
    everything_off(page)


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
def test_every_counted_person_has_a_dot_in_the_right_place(phone, hebrew):
    """The dots are places in the picture, so Hebrew does not turn them to the other side."""
    page = phone(hebrew=hebrew)
    page.gemini.answers = [{"people": 2, "points": [[100, 250], [900, 750]]}]
    scan_and_review(page)
    page.locator(f"{SCAN} .ss-row .ss-main").first.click()
    in_state(page, "result")
    page.wait_for_function("document.querySelector('#smartscan .counted img').complete")
    picture = page.locator(f"{SCAN} .counted img").bounding_box()
    places = [dot.bounding_box() for dot in page.locator(f"{SCAN} .counted i").all()]
    found = [((dot["x"] + dot["width"] / 2 - picture["x"]) / picture["width"], (dot["y"] + dot["height"] / 2 - picture["y"]) / picture["height"]) for dot in places]
    assert found == [pytest.approx((.1, .25), abs=.01), pytest.approx((.9, .75), abs=.01)]


def test_phone_link_from_the_button_to_the_estimate(phone):
    page = phone()
    scan_and_review(page)
    key(page, SEND).click()
    in_state(page, "result")
    words = page.inner_text(f"{SCAN} .ss-page")
    assert "on the lecturer's screen" in words and "Checked in" not in words
    assert page.gemini.sent[0].headers["x-photo-token"]
    assert [part[:2] for part in page.gemini.parts()] == [("files", "image/jpeg"), ("consent", None)]
    key(page, "Finish").click()
    page.wait_for_selector(SCAN, state="detached")
    assert "Sent to the lecturer" in page.inner_text("#phone-message")
    everything_off(page)
    page.click("#smartscan-open")  # and it opens again
    in_state(page, "intro")


def test_the_frame_is_red_with_a_reason_and_then_green(phone):
    """Never green while something is wrong, and the words always say what."""
    page = phone(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    frame = page.locator(f"{SCAN} .ss-frame")
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('Not the whole class is in the picture')")
    page.wait_for_function("getComputedStyle(document.querySelector('#smartscan .ss-frame')).borderTopColor === 'rgb(255, 90, 82)'")
    assert frame.evaluate("node => getComputedStyle(node).borderTopWidth") == "3px"
    page.wait_for_timeout(2500)
    assert photos(page) == 0 and page.locator(f"{SCAN} .ss-frame[data-kind=good]").count() == 0
    page.evaluate("window.seenPeople = [{x: .4, y: .4, w: .08, h: .1, score: .9}]")
    page.wait_for_selector(f"{SCAN} .ss-frame[data-kind=good]")
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('The picture is good')")
    shoot(page)


def test_a_blurred_picture_is_said(phone):
    page = phone()
    page.evaluate("ScanMeasure.problem = () => 'blur'")
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('The picture is blurred')")
    assert page.locator(f"{SCAN} .ss-frame[data-kind=fix]").count() == 1 and photos(page) == 0


def test_the_lecturer_can_take_it_anyway(phone):
    """A red frame is advice: the lecturer may know better."""
    page = phone(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('Not the whole class is in the picture')")
    key(page, "Take the photo anyway").click()
    in_state(page, "review", timeout=5000)
    assert "cut off on the left" in page.inner_text(f"{SCAN} .ss-page")


def test_a_blurred_photo_is_taken_when_the_lecturer_asks(phone):
    page = phone(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; ScanMeasure.stillIsSharp = () => false; }", PERSON)
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('Not the whole class is in the picture')")
    page.evaluate("() => { window.stills = 0; const real = ScanMeasure.stillIsSharp; ScanMeasure.stillIsSharp = (...all) => { stills += 1; return real(...all); }; }")
    key(page, "Take the photo anyway").click()
    in_state(page, "review", timeout=5000)
    assert page.evaluate("stills") == 1  # the first one was good enough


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
        in_state(page, "scanning", "captured")
    key(page, "Count by hand").click()
    assert page.evaluate("document.activeElement.id") == "manual-people-count"
    assert page.locator("#class-photo button:visible").count() == 1 and page.gemini.others == []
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
    assert page.locator("#phone-photo button:visible").count() == 1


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


def test_the_scan_starts_at_the_widest_view(phone):
    page = phone(zoom={"min": 0.5, "max": 8, "step": 0.1, "now": 1})
    begin(page)
    assert page.evaluate("cam.zoom.now") == 0.5


def test_a_camera_that_refuses_the_widest_view_still_works(phone):
    page = phone(zoom={"min": 0.5, "max": 8, "step": 0.1, "now": 1}, zoomFails=True)
    scan_and_review(page)


MIRROR = "getComputedStyle(document.querySelector('#smartscan video')).transform"


@pytest.mark.parametrize("facing", ["user", None, "environment"])
def test_a_camera_of_a_computer_is_never_a_mirror(board, facing):
    """It points at the class, also when the browser does not know where it looks. A mirror would turn the instructions around."""
    page = board(facing=facing, detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)  # cut off on the left of the picture
    begin(page)
    assert page.evaluate(MIRROR) == "none"
    page.wait_for_selector(f"{SCAN} .ss-cue[data-direction=left]")
    assert page.evaluate("getComputedStyle(document.querySelector('#smartscan video')).objectFit") == "contain"


def test_the_front_camera_of_a_phone_is_a_mirror(phone):
    page = phone(facing="user")
    begin(page)
    assert "matrix(-1" in page.evaluate(MIRROR)


# ---- more than one camera

TWO = [["one", "Built-in camera"], ["two", "USB camera (046d:0825)"]]
CHOSEN = "[cam.asked.at(-1).video.deviceId?.exact ?? null, document.querySelector('#smartscan select').value, cam.tracks.filter(track => track.readyState === 'live').length]"


def picker(page):
    return page.locator(f"{SCAN} .ss-picker")


def test_the_lecturer_chooses_a_camera_and_it_is_remembered(board):
    page = board(devices=TWO, detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    picker(page).wait_for()
    assert picker(page).locator("option").all_inner_texts() == ["Built-in camera", "USB camera"]
    assert page.evaluate(CHOSEN) == [None, "one", 1]
    page.select_option(f"{SCAN} select", "two")
    page.wait_for_function("cam.opened === 2 && SmartScan.state === 'scanning'")
    assert page.evaluate(CHOSEN) == ["two", "two", 1]  # the first camera is off
    page.keyboard.press("Escape")
    begin(page)
    picker(page).wait_for()
    assert page.evaluate(CHOSEN) == ["two", "two", 1]
    page.evaluate("window.seenPeople = [{x: .4, y: .4, w: .08, h: .1, score: .9}]")
    shoot(page)
    assert page.evaluate("cam.tracks.every(track => track.readyState === 'ended')")


def test_the_choice_of_a_camera_does_not_cut_the_way_of_the_keyboard(board):
    page = board(devices=TWO, detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    picker(page).wait_for()
    reached = set()
    for _ in range(12):
        page.keyboard.press("Tab")
        reached.add(page.evaluate("[...document.querySelectorAll('#smartscan :is(button, input, select)')].filter(node => !node.disabled && node.offsetParent).indexOf(document.activeElement)"))
    assert reached == set(range(len(reached))) and len(reached) == page.evaluate(
        "[...document.querySelectorAll('#smartscan :is(button, input, select)')].filter(node => !node.disabled && node.offsetParent).length")


def test_one_camera_needs_no_choice_until_another_is_connected(board):
    page = board(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    page.wait_for_timeout(500)
    assert picker(page).is_hidden()
    page.evaluate("two => { cam.devices = two; navigator.mediaDevices.dispatchEvent(new Event('devicechange')); }", TWO)
    picker(page).wait_for()
    page.evaluate("cam.devices = cam.devices.slice(0, 1); navigator.mediaDevices.dispatchEvent(new Event('devicechange'))")
    picker(page).wait_for(state="hidden")


def test_a_phone_does_not_ask_which_camera(phone):
    page = phone(devices=[["one", "back"], ["two", "front"], ["three", "wide"]])
    begin(page)
    page.wait_for_timeout(500)
    assert picker(page).is_hidden()


def test_a_chosen_camera_that_is_gone_or_busy(board):
    """Gone: another one opens by itself. Busy: the page says so, and Try again opens another one."""
    page = board(devices=TWO, detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; localStorage.setItem('smartclass-class-camera', 'unplugged'); }", PERSON)
    begin(page)
    picker(page).wait_for()
    assert page.evaluate(CHOSEN) == [None, "one", 1]
    page.evaluate("cam.busy = 'two'")
    page.select_option(f"{SCAN} select", "two")
    in_state(page, "recovery")
    key(page, "Try again").click()
    in_state(page, "scanning")
    picker(page).wait_for()
    assert page.evaluate(CHOSEN) == [None, "one", 1]


def hide(page):
    page.evaluate("""Object.defineProperty(document, 'hidden', {configurable: true, get: () => true});
                     document.dispatchEvent(new Event('visibilitychange'))""")


def test_background_and_resume(phone):
    page = phone()
    begin(page)
    hide(page)
    in_state(page, "recovery")
    assert page.evaluate("cam.tracks[0].readyState") == "ended"
    page.evaluate("Object.defineProperty(document, 'hidden', {configurable: true, get: () => false}); document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(600)
    assert page.evaluate("[SmartScan.state, cam.opened]") == ["recovery", 1]  # it never opens by itself
    assert page.inner_text(f"{SCAN} h3") == "The camera is paused"
    key(page, "Open the camera again").click()
    shoot(page)


def test_a_photo_that_was_taken_is_not_lost_when_the_page_hides(phone):
    page = phone()
    begin(page)
    in_state(page, "captured")
    hide(page)
    in_state(page, "review")
    everything = page.locator(f"{SCAN} .ss-picture img")
    assert everything.count() == 1 and page.evaluate("cam.tracks[0].readyState") == "ended"


def test_the_camera_is_taken_away(phone):
    page = phone()
    begin(page)
    page.evaluate("cam.tracks[0].stop(); cam.tracks[0].dispatchEvent(new Event('ended'))")
    in_state(page, "recovery")
    assert page.inner_text(f"{SCAN} h3") == "The camera stopped"
    key(page, "Try again").click()
    in_state(page, "scanning", "captured")


def test_turning_the_phone_keeps_every_button_on_the_screen(phone):
    page = phone(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person]; }", PERSON)
    begin(page)
    page.set_viewport_size({"width": 780, "height": 375})
    page.evaluate("Object.assign(cam, {w: 720, h: 1280})")
    page.wait_for_selector(f"{SCAN} button:has-text('Take the photo anyway'):visible")
    for button in page.locator(f"{SCAN} button:visible").all():
        box = button.bounding_box()
        assert box["x"] >= 0 and box["y"] >= 0 and box["x"] + box["width"] <= 780 and box["y"] + box["height"] <= 375.5 and box["height"] >= 44, button.inner_text()
    assert sideways(page) <= 0


# ---- people at the edge, and a device without the detector

PERSON = {"x": 0.0, "y": 0.4, "w": 0.1, "h": 0.2, "score": 0.9}


@pytest.mark.parametrize("hebrew", [False, True], ids=["en", "he"])
@pytest.mark.parametrize("facing,x,side", [("environment", 0.0, "left"), ("environment", 0.9, "right"), ("user", 0.0, "right")])
def test_somebody_cut_off_is_said_and_the_arrow_agrees(phone, hebrew, facing, x, side):
    page = phone(hebrew=hebrew, detector=DETECTOR, facing=facing)
    page.evaluate("person => { window.seenPeople = [person, {...person, x: .4}]; }", {**PERSON, "x": x})
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue[data-direction={side}]")
    words = {"left": ("left", "שמאלה"), "right": ("right", "ימינה")}[side][hebrew]
    assert words in page.inner_text(f"{SCAN} .ss-cue p")
    # The arrow is drawn to the right, and turned half a circle for the left. The language never turns it.
    turned = page.evaluate("getComputedStyle(document.querySelector('#smartscan .ss-arrow')).transform")
    assert turned.startswith("matrix(-1") if side == "left" else turned == "none"
    page.wait_for_timeout(2500)
    assert photos(page) == 0


def test_no_room_to_step_back(phone):
    """After a while the photo is taken, and the review says who may be missing."""
    page = phone(detector=DETECTOR)
    page.evaluate("person => { window.seenPeople = [person, {...person, x: .9}]; }", PERSON)
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('Step back a little')")
    shoot(page)
    assert "cut off on the left" in page.inner_text(f"{SCAN} .ss-page") and "cut off on the right" in page.inner_text(f"{SCAN} .ss-page")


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
    key(page, SEND).click()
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
    (refusal(409, "REPLACED", "A newer photo was sent, so this count was dropped"), "this count was dropped", False),
    (refusal(409, "RESTARTED", "Check-in was reopened during the count. Take a new photo after it closes"), "reopened during the count", False),
    ((429, {"detail": "The test accounts used all their AI for today. Try again tomorrow"}), "used all their AI", True),
    (refusal(503, "AI_FAILED", "Gemini could not count the photo. Try again, or count the people yourself"), "could not count", True),
    (refusal(503, "AI_NOT_CONFIGURED", "Photo estimates need a Gemini key on the server. Count the people yourself instead"), "need a Gemini key", False),
])
def test_what_the_server_refuses(phone, reply, title, again):
    page = phone()
    page.gemini.answers = [reply]
    scan_and_review(page)
    key(page, SEND).click()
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
    key(page, SEND).click()
    in_state(page, "recovery")
    assert "no longer valid" in page.inner_text(f"{SCAN} .ss-page") and key(page, "Send again").count() == 0


def test_no_answer_in_time(phone):
    page = phone()
    page.evaluate("""SmartScan.open({canSend: () => true, phone: true, byHand() {},
        send: async () => ({ok: false, status: 0, data: {code: 'TIMEOUT', detail: 'The server took too long to answer. Try again'}})})""")
    key(page, "Start camera").click()
    in_state(page, "scanning", "captured")
    shoot(page)
    key(page, SEND).click()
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
    key(page, SEND).click()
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

def test_look_and_take_again(phone):
    page = phone()
    scan_and_review(page)
    page.locator(f"{SCAN} .ss-picture").click()
    assert page.locator(f"{SCAN} .ss-large img").is_visible()
    page.keyboard.press("Escape")  # only the large picture closes
    assert page.evaluate("SmartScan.state") == "review" and page.locator(f"{SCAN} .ss-large").count() == 0
    key(page, "Take again").click()
    in_state(page, "scanning", "captured")
    assert page.gemini.others == []
    page.locator(f"{SCAN} .ss-round").first.click()
    everything_off(page)


def test_a_blurred_photo_is_taken_again_and_then_marked(phone):
    page = phone()
    page.evaluate("() => { window.asked = 0; ScanMeasure.stillIsSharp = () => { asked += 1; return false; }; }")
    begin(page)
    page.wait_for_selector(f"{SCAN} .ss-cue p:has-text('Hold steady')")
    assert photos(page) == 0
    shoot(page)
    assert page.evaluate("asked") == 4
    assert "may be a little blurred" in page.inner_text(f"{SCAN} .ss-page")


def test_a_failed_scan_leaves_the_file_empty(board, phone):
    for page in (board(), phone()):
        page.gemini.answers = [refusal(503, "AI_FAILED", "Gemini could not count the photo. Try again, or count the people yourself"), "offline", ANSWER]
        box, consent = ("#class-photo", "#photo-consent") if page.locator("#class-photo").count() else ("#phone-photo", "#phone-consent")
        scan_and_review(page)
        key(page, SEND).click()
        for _ in range(2):
            in_state(page, "recovery")
            page.wait_for_timeout(300)
            assert page.locator(f"{box}.filled").count() == 0 and not page.is_checked(consent)
            key(page, "Send again").click()
            page.wait_for_timeout(700)
        in_state(page, "result")
        key(page, "Finish").click()
        assert page.locator(f"{box}.filled").count() == 0 and not page.is_checked(consent)  # nothing of the scan stays in the page


# ---- leaving

@pytest.mark.parametrize("way", ["escape", "x", "hand", "back", "leave", "pagehide", "review"])
def test_every_way_out_of_the_lecturer_page_turns_the_camera_off(board, way):
    page = board()
    begin(page)
    if way == "review":
        shoot(page)
        page.locator(f"{SCAN} .ss-round").first.click()
    else:
        {"escape": lambda: page.keyboard.press("Escape"), "x": lambda: page.locator(f"{SCAN} .ss-round").first.click(),
         "hand": lambda: key(page, "Count by hand").click(), "back": page.go_back, "leave": lambda: page.evaluate("goHome()"),
         "pagehide": lambda: page.evaluate("dispatchEvent(new PageTransitionEvent('pagehide'))")}[way]()
    page.wait_for_selector(SCAN, state="detached")
    everything_off(page)
    assert page.is_visible("#dashboard-section") == (way == "leave")
    assert page.is_visible("#session-view-section") == (way != "leave")
    if way in ("escape", "x", "back", "review"):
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
    key(page, SEND).click()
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
    key(page, SEND).click()
    in_state(page, "submitting")
    page.wait_for_timeout(200)
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {"round": 1})
    page.wait_for_function("lastAttendanceState.attendance_round === 2")
    waiting[0].fulfill(status=409, json={"detail": {"code": "RESTARTED", "message": "Check-in was reopened during the count. Take a new photo after it closes"}})
    in_state(page, "recovery")
    page.wait_for_timeout(1500)
    assert "reopened during the count" in page.inner_text(f"{SCAN} .ss-page") and key(page, "Send again").count() == 0


def test_the_ordinary_photos_know_their_round(board, api, classroom):
    page = board()
    picture = {"name": "a.jpg", "mimeType": "image/jpeg", "buffer": b"x" * 100}
    assert page.is_hidden("#photo-consent")  # nothing to agree to before there is a photo
    page.locator("#class-photo input").set_input_files(picture)
    page.check("#photo-consent")
    page.click("#photo-estimate-button")
    page.wait_for_function("!estimateRunning && document.querySelector('#class-photo .counted i')")
    assert b'name="round"\r\n\r\n1\r\n' in page.gemini.sent[0].post_data_buffer
    api(classroom.lecturer, "POST", f"/api/sessions/{classroom.id}/reset-attendance", {"round": 1})
    page.wait_for_function("!classPhoto.file")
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
    assert page.is_hidden("#smartscan-open") and page.locator("#class-photo button:visible").count() == 2
    other = people(phone=True, path=api(page, "GET", f"/api/sessions/{classroom.id}/photo-link")["path"])
    other.wait_for_timeout(500)
    assert other.is_hidden("#smartscan-open") and other.locator("#phone-photo button:visible").count() == 1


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
    in_state(page, "scanning", "captured")
    no_english(page, "camera")
    hide(page)
    if page.evaluate("SmartScan.state") == "recovery":
        no_english(page, "paused")
        page.evaluate("Object.defineProperty(document, 'hidden', {configurable: true, get: () => false})")
        page.locator(f"{SCAN} .ss-row .ss-main").click()
    shoot(page)
    no_english(page, "review")
    page.gemini.answers = [refusal(503, "AI_FAILED", "Gemini could not count the photo. Try again, or count the people yourself")]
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
    assert len(sentences) > 60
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


def test_a_message_never_covers_the_scan(board):
    """"Check-in is closed" is still on the screen when the lecturer opens the scan. The message once grew over the whole window."""
    page = board(phone=True)
    page.evaluate("showToast('An earlier message')")
    page.click("#smartscan-open")
    page.wait_for_selector("html.ss-open")
    expect(page.locator("#app-toast")).not_to_have_class(re.compile("show"))
    page.evaluate("showToast('A new message')")
    page.wait_for_timeout(300)
    assert page.locator("#app-toast").bounding_box()["height"] < 80
