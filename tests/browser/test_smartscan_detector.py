"""Smart scan: the person detector, in real Chromium. A few tests run the real model; the others put a small script in the place
of the worker. The pictures are made from one public domain portrait (fixtures/smartscan/ATTRIBUTION.md)."""
import base64
import gzip
import io
import re
from pathlib import Path

import pytest
from PIL import Image

from .conftest import ROOT, Server

PORTRAIT = Image.open(Path(__file__).parent / "fixtures" / "smartscan" / "astronaut.jpg")
PERSON = (0.04, 0.03, 0.69, 0.97)  # where the person is in the portrait, marked by hand: x, y, width, height
WALL = (200, 200, 195)
WORKER, VENDOR = re.compile("detector-worker"), re.compile("/vendor/")

READY = "async options => { window.detector = createPersonDetector(options || {}); return await detector.load(); }"
STATE = "[detector.state, detector.reason]"
BITMAP = "const bitmap = () => createImageBitmap(new ImageData(64, 48));"
DETECT = """async data => {
  const bytes = Uint8Array.from(atob(data), letter => letter.charCodeAt(0));
  return (await detector.detect(await createImageBitmap(new Blob([bytes])))).people;
}"""


@pytest.fixture(scope="module")
def site():
    server = Server()
    yield server
    server.stop()


@pytest.fixture
def visit(chromium, site):
    """visit(worker) opens a page of the site with the detector. `worker` takes the place of the real worker."""
    contexts, problems = [], []

    def make(worker=None):
        context = chromium.new_context()
        contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.requested = []
        page.on("request", lambda request: page.requested.append(request.url))
        if worker:
            page.route(WORKER, lambda route: route.fulfill(content_type="text/javascript", body=worker))
        page.goto(site.url + "/projector")
        page.add_script_tag(url="/static/js/smartscan/detector.js?v=13")
        page.wait_for_load_state("networkidle")
        page.requested.clear()
        return page
    yield make
    for context in contexts:
        context.close()
    assert not problems, problems


def scene(*places, size=(1280, 720)):
    """A plain wall with the portrait at each (x, y, side). Returns the picture, and where the people are as fractions."""
    picture, truth = Image.new("RGB", size, WALL), []
    for x, y, side in places:
        picture.paste(PORTRAIT.resize((side, side)), (x, y))
        left, top = max(0, x + PERSON[0] * side), max(0, y + PERSON[1] * side)
        right, bottom = min(size[0], x + (PERSON[0] + PERSON[2]) * side), min(size[1], y + (PERSON[1] + PERSON[3]) * side)
        truth.append((left / size[0], top / size[1], (right - left) / size[0], (bottom - top) / size[1]))
    return picture, truth


def find(page, picture):
    file = io.BytesIO()
    picture.save(file, "JPEG", quality=90)
    return page.evaluate(DETECT, base64.b64encode(file.getvalue()).decode())


def iou(box, truth):
    x, y, w, h = truth
    wide = min(box["x"] + box["w"], x + w) - max(box["x"], x)
    high = min(box["y"] + box["h"], y + h) - max(box["y"], y)
    both = max(0, wide) * max(0, high)
    return both / (box["w"] * box["h"] + w * h - both)


def assert_found(people, truth):
    """One box for every person, and in the right place."""
    assert len(people) == len(truth), people
    for place in truth:
        assert max(iou(box, place) for box in people) > 0.7, (place, people)


def test_real_model_finds_people_and_stays_on_this_server(visit, site):
    page = visit()
    page.evaluate("window.detector = createPersonDetector()")
    page.wait_for_timeout(200)
    assert page.requested == [] and page.evaluate(STATE) == ["idle", None]  # nothing is downloaded before load()

    assert page.evaluate("detector.load()") is True
    assert page.evaluate(STATE) == ["ready", None]
    assert len([url for url in page.requested if "/vendor/" in url]) == 4

    assert_found(find(page, PORTRAIT), [PERSON])
    assert find(page, scene()[0]) == []
    group, places = scene((60, 300, 360), (520, 60, 260), (880, 330, 330))
    assert_found(find(page, group), places)
    # A tall picture, as a phone held upright gives: the padding is on the other side.
    tall, places = scene((40, 100, 400), (260, 700, 400), size=(720, 1280))
    assert_found(find(page, tall), places)

    left, right = find(page, scene((-180, 200, 400))[0]), find(page, scene((1050, 200, 400))[0])
    assert len(left) == 1 and left[0]["x"] < 0.01
    assert len(right) == 1 and right[0]["x"] + right[0]["w"] > 0.99

    assert all(url.startswith((site.url + "/", "blob:" + site.url)) for url in page.requested), page.requested


def test_close_while_the_real_model_loads_and_runs(visit):
    page = visit()
    assert page.evaluate("""async () => {
      window.detector = createPersonDetector();
      const loading = detector.load();
      setTimeout(() => detector.close(), 100);
      return [await loading, detector.state];
    }""") == [False, "idle"]
    assert page.evaluate("""async () => {
      %s
      const again = await detector.load(), running = detector.detect(await bitmap());
      detector.close();
      detector.close();
      return [again, await running, await detector.detect(await bitmap()), detector.state];
    }""" % BITMAP) == [True, None, None, "idle"]


def test_a_browser_without_offscreen_canvas_gives_the_same_places(visit):
    page = visit()
    page.evaluate("delete window.OffscreenCanvas")
    assert page.evaluate(READY) is True
    assert_found(find(page, PORTRAIT), [PERSON])


def test_a_server_that_unzips_the_runtime_is_fine(visit):
    page = visit()
    packed = (ROOT / "frontend/vendor/onnxruntime/ort-wasm-simd-threaded.wasm.gz").read_bytes()
    page.route(re.compile("wasm.gz"), lambda route: route.fulfill(content_type="application/wasm", body=gzip.decompress(packed)))
    assert page.evaluate(READY) is True


@pytest.mark.parametrize("file", ["yolox_nano.onnx", "ort-wasm-simd-threaded.wasm.gz", "ort.wasm.min.js", "ort-wasm-simd-threaded.js"])
def test_a_failed_download_turns_it_off(visit, file):
    page = visit()
    page.route(re.compile(f"/vendor/.*{re.escape(file)}"), lambda route: route.fulfill(status=404))
    assert page.evaluate(READY) is False
    assert page.evaluate(STATE) == ["off", "failed"]
    assert page.evaluate("detector.load()") is False  # and it does not try again


def test_a_missing_worker_file_and_a_load_that_never_ends(visit):
    page = visit("onmessage = () => {};")
    assert page.evaluate(READY, {"timeout": 100}) is False
    assert page.evaluate(STATE) == ["off", "failed"]
    page.unroute(WORKER)
    page.route(WORKER, lambda route: route.fulfill(status=404))
    assert page.evaluate(READY) is False
    assert page.evaluate(STATE) == ["off", "failed"]


@pytest.mark.parametrize("missing", ["Worker", "WebAssembly", "DecompressionStream", "createImageBitmap"])
def test_an_old_browser_downloads_nothing(visit, missing):
    page = visit()
    page.evaluate("name => { window[name] = undefined; }", missing)
    assert page.evaluate(READY) is False
    assert page.evaluate(STATE) == ["off", "unsupported"]
    assert page.requested == []


def test_never_two_at_once_and_every_bitmap_is_closed(visit):
    page = visit("""onmessage = ({ data }) => data.base ? postMessage({ ok: true })
      : setTimeout(() => postMessage({ ok: true, result: { people: [], ms: 5 } }), 150);""")
    assert page.evaluate(READY) is True
    assert page.evaluate("""async () => {
      %s
      const one = await bitmap(), two = await bitmap(), three = await bitmap();
      const first = detector.detect(one), start = performance.now();
      const second = await detector.detect(two), waited = performance.now() - start;
      const answers = [await first, second, waited < 100, await detector.detect(three)];
      detector.close();
      const late = await bitmap();
      return [...answers, await detector.detect(late), [one, two, three, late].map(each => each.width)];
    }""" % BITMAP) == [{"people": [], "ms": 5}, None, True, {"people": [], "ms": 5}, None, [0, 0, 0, 0]]


def test_a_slow_device_goes_on_without_it(visit):
    page = visit("""const times = [2000, 2000, 100, 2000, 2000, 2000];
      onmessage = ({ data }) => postMessage(data.base ? { ok: true } : { ok: true, result: { people: [], ms: times.shift() } });""")
    page.evaluate(READY)
    states = page.evaluate("""async () => {
      %s
      const states = [];
      for (let run = 0; run < 6; run++) { await detector.detect(await bitmap()); states.push(detector.state); }
      return states;
    }""" % BITMAP)
    assert states == ["ready"] * 5 + ["off"]  # three in a row; one quick answer starts the count again
    assert page.evaluate(STATE) == ["off", "slow"]
    page.evaluate("detector.close()")
    assert page.evaluate("detector.load()") is False  # this device was measured already


def test_an_error_while_it_runs_turns_it_off(visit):
    page = visit("onmessage = ({ data }) => postMessage({ ok: Boolean(data.base), error: 'out of memory' });")
    page.evaluate(READY)
    assert page.evaluate("async () => { %s return await detector.detect(await bitmap()); }" % BITMAP) is None
    assert page.evaluate(STATE) == ["off", "failed"]
