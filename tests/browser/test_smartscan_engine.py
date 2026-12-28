"""The engine of the smart scan (measure.js and guide.js) in a real browser, on frames that are drawn here: a large classroom seen through a moving window.
Drawn frames and invented times: this checks the rules, not how well they fit a real phone in a real classroom."""
import pytest

from .conftest import ROOT

WORLD = """
// A drawn classroom, larger than any view: walls, a board, windows, rows of desks and people. The same picture on every run.
function drawRoom() {
  const canvas = document.createElement('canvas'), pen = canvas.getContext('2d');
  canvas.width = 2400; canvas.height = 1600;
  let seed = 7;
  const random = (low, high) => { seed = (seed * 16807) % 2147483647; return low + (high - low) * seed / 2147483647; };
  const box = (x, y, w, h, grey) => { pen.fillStyle = `rgb(${grey},${grey},${grey})`; pen.fillRect(x, y, w, h); };
  const wall = pen.createLinearGradient(0, 0, 2400, 1600);
  wall.addColorStop(0, 'rgb(190,190,190)'); wall.addColorStop(1, 'rgb(120,120,120)');
  pen.fillStyle = wall; pen.fillRect(0, 0, 2400, 1600);
  for (let i = 0; i < 14; i++) box(random(0, 2300), random(20, 380), random(60, 220), random(50, 200), random(40, 235) | 0);
  for (let row = 0; row < 8; row++) {
    const y = 460 + row * 145;
    for (let x = random(0, 60); x < 2400; x += random(95, 150)) {
      const skin = random(110, 215) | 0, shirt = random(20, 235) | 0, hair = random(15, 90) | 0, size = random(20, 28);
      box(x - size * 1.4, y + size, size * 2.8, 75, shirt);
      pen.fillStyle = `rgb(${skin},${skin},${skin})`; pen.beginPath(); pen.arc(x, y, size, 0, 7); pen.fill();
      pen.fillStyle = `rgb(${hair},${hair},${hair})`; pen.beginPath(); pen.arc(x, y - 5, size, 3.2, 6.2); pen.fill();
    }
    box(0, y + 88, 2400, 14, 70 + row * 12);
  }
  return canvas;
}
const room = drawRoom();

// What a camera sees: a window of the room at (x, y), `wide` room pixels across, with optional blur (px at 160), light (1 = as drawn), glare and noise.
function picture({x = 700, y = 420, wide = 1000, w = 160, h = 120, blur = 0, smear = 0, light = 1, glare = 0, noise = 3, wall = false, tick = 1} = {}) {
  const canvas = document.createElement('canvas'), pen = canvas.getContext('2d', {willReadFrequently: true});
  canvas.width = w; canvas.height = h;
  const tall = wide * h / w;
  if (blur) pen.filter = `blur(${blur}px)`;
  pen.imageSmoothingQuality = 'high';
  if (wall) { pen.fillStyle = 'rgb(200,200,196)'; pen.fillRect(0, 0, w, h); }
  else for (let i = 0, steps = smear ? 8 : 1; i < steps; i++) {
    pen.globalAlpha = 1 / (i + 1);
    pen.drawImage(room, x + smear * wide * i / steps, y, wide, tall, 0, 0, w, h);
  }
  pen.globalAlpha = 1;
  if (glare) { pen.filter = 'none'; pen.fillStyle = '#fff'; pen.fillRect(0, 0, w, h * glare); }
  const data = pen.getImageData(0, 0, w, h).data;
  let seed = tick * 7919 + 13;
  for (let i = 0; i < data.length; i += 4) {
    seed = (seed * 16807) % 2147483647;
    const value = data[i] * light + (seed / 2147483647 - .5) * 2 * noise;
    data[i] = data[i + 1] = data[i + 2] = value;
  }
  return {luma: ScanMeasure.luma(data, w, h), w, h};
}

// A drawn room with depth, in metres: eight rows of people from 3 to 10 m away, a back wall at 12 m, a lens of 65 degrees.
// `turn` (radians) is a pan in place, `walk` a step to the side: near rows then move more than far ones, as in a real room.
const seats = (() => {
  let seed = 11; const random = (low, high) => { seed = seed * 16807 % 2147483647; return low + (high - low) * seed / 2147483647; }, things = [];
  for (let i = 0; i < 16; i++) things.push({x: random(-9, 9), z: 12, y: random(.2, 1.6), w: random(.3, 1.4), h: random(.3, .9), grey: random(40, 235)});
  for (let z = 10; z >= 3; z--) {
    for (let x = -6 + random(0, .4); x < 6; x += random(.65, 1)) things.push({x, z, y: random(-.6, -.4), person: true, shirt: random(20, 235), skin: random(110, 215), hair: random(15, 90)});
    things.push({x: 0, z: z - .3, y: -.95, w: 12.4, h: .08, grey: 60 + z * 10});
  }
  return things;
})();
function depth({turn = 0, walk = 0, ahead = 0, w = 160, h = 120, light = 1, noise = 3, blur = 0, tick = 1, shake = 0, fidget = 0} = {}) {
  const canvas = document.createElement('canvas'), pen = canvas.getContext('2d', {willReadFrequently: true}), big = 4, W = w * big, H = h * big, f = .785 * Math.max(W, H * .9);
  canvas.width = W; canvas.height = H; pen.fillStyle = 'rgb(165,165,165)'; pen.fillRect(0, 0, W, H);
  let seed = tick * 7919 + 13; const random = () => (seed = seed * 16807 % 2147483647) / 2147483647 - .5;
  const at = (x, y, z) => {
    const X = x - walk, Z = z - ahead, far = X * Math.sin(turn) + Z * Math.cos(turn), k = f / far;
    return {x: W / 2 + (X * Math.cos(turn) - Z * Math.sin(turn)) * k + shake * W, y: H * .4 - y * k, k: far > .5 ? k : 0};
  };
  const paint = grey => { const v = grey | 0; pen.fillStyle = `rgb(${v},${v},${v})`; };
  for (const thing of seats) {
    if (!thing.person) {
      const a = at(thing.x - thing.w / 2, thing.y, thing.z), b = at(thing.x + thing.w / 2, thing.y, thing.z);
      paint(thing.grey); pen.beginPath(); pen.moveTo(a.x, a.y - thing.h * a.k); pen.lineTo(b.x, b.y - thing.h * b.k); pen.lineTo(b.x, b.y); pen.lineTo(a.x, a.y); pen.fill(); continue;
    }
    const {x, y, k} = at(thing.x + fidget * random(), thing.y, thing.z);
    paint(thing.shirt); pen.fillRect(x - .24 * k, y + .1 * k, .48 * k, .6 * k);
    paint(thing.skin); pen.beginPath(); pen.arc(x, y, .12 * k, 0, 7); pen.fill();
    paint(thing.hair); pen.beginPath(); pen.arc(x, y - .02 * k, .12 * k, 3.2, 6.2); pen.fill();
  }
  const small = document.createElement('canvas'), out = small.getContext('2d', {willReadFrequently: true});
  small.width = w; small.height = h; out.imageSmoothingQuality = 'high'; if (blur) out.filter = `blur(${blur}px)`; out.drawImage(canvas, 0, 0, w, h);
  const data = out.getImageData(0, 0, w, h).data;
  for (let i = 0; i < data.length; i += 4) data[i] = data[i + 1] = data[i + 2] = data[i] * light + random() * 2 * noise;
  return {luma: ScanMeasure.luma(data, w, h), w, h, canvas};
}
const centred = walk => ({room: true, walk, turn: -Math.atan(walk / 6.5)}), HERE = {room: true};

const FULL = {x: 400, y: 300, wide: 1600};          // the whole class in this story
const box = (x, y, w, h, score = .8) => ({x, y, w, h, score});
const CLASS = [box(.2, .4, .08, .15), box(.45, .4, .08, .15), box(.7, .45, .08, .15)];
const CUT = {left: box(0, .4, .08, .2), right: box(.93, .4, .07, .2), top: box(.4, 0, .1, .2), bottom: box(.4, .9, .1, .1)};

// One lecturer with a phone, four frames a second. `view` and `people` may be functions of the share of the time that has passed.
class Scan {
  constructor(options) { Object.assign(this, {guide: createScanGuide(options), time: 1000, tick: 1, shots: [], views: [], taken: [], auto: true, pausedUntil: 0, detecting: true, zoomable: true}); }
  frame(view = FULL, people = null, zoomed = false) {
    const seen = this.last = this.guide.see({time: this.time, ...(view.room ? depth : picture)({...view, tick: ++this.tick}), people, zoomed, detecting: this.detecting, zoomable: this.zoomable, paused: this.time < this.pausedUntil});
    this.views.push({time: this.time, ...seen});
    if (seen.capture) { this.shots.push({view, time: this.time}); if (this.auto) { this.taken.push(this.guide.took()); this.pausedUntil = this.time + 1250; } }  // the page shows the photo for a second
    this.time += 250;
    return seen;
  }
  watch(ms, view = FULL, people = null, zoomed = false) {
    const from = this.views.length, frames = Math.round(ms / 250);
    for (let i = 0; i < frames; i++) this.frame(typeof view === 'function' ? view(i / frames) : view, typeof people === 'function' ? people(i) : people, zoomed);
    return this.views.slice(from);
  }
  // The way of the lecturer: the middle, one step to the left, two to the right, and the back rows through the zoom.
  sides() {
    this.watch(3500, HERE, CLASS);
    this.watch(1000, share => centred(-1.2 * share), CLASS); this.watch(3000, centred(-1.2), CLASS);
    this.watch(1500, share => centred(-1.2 + 2.4 * share), CLASS); this.watch(3000, centred(1.2), CLASS);
  }
  walk() { this.sides(); this.watch(7000, {...FULL, wide: 800}, CLASS, true); }
}
// The cues in the order they appeared, without repeats.
const cues = views => views.map(view => view.cue && view.cue.code + (view.cue.direction ? ':' + view.cue.direction : '')).filter((code, i, all) => code && code !== all[i - 1]);
"""


@pytest.fixture(scope="module")
def page(chromium):
    page = chromium.new_page()
    page.goto("about:blank")
    for name in ("measure", "guide"):
        page.add_script_tag(path=ROOT / "frontend/js/smartscan" / f"{name}.js")
    page.add_script_tag(content=WORLD)
    yield page
    page.close()


@pytest.fixture
def run(page):
    """run(js) gives the value of the last `return`."""
    return lambda script, value=None: page.evaluate("value => {" + script + "}", value)


# --- measure.js ---

@pytest.mark.parametrize("view, problem", [
    ({}, None), ({"wide": 1600, "x": 400, "y": 300}, None), ({"wide": 400}, None), ({"w": 160, "h": 284, "wide": 700, "y": 200}, None),
    ({"light": .6}, None), ({"glare": .15}, None), ({"noise": 8}, None),
    ({"blur": 1.5}, "blur"), ({"blur": 4}, "blur"), ({"smear": .04}, "blur"), ({"wide": 400, "blur": 2}, "blur"),
    ({"light": .15}, "dark"), ({"light": .05}, "dark"), ({"glare": .4}, "bright"), ({"light": 2.5}, "bright"),
    ({"wall": True}, "plain"), ({"wall": True, "noise": 8}, "plain")])
def test_the_quality_of_a_picture(run, view, problem):
    assert run("const p = picture(value); return ScanMeasure.problem(ScanMeasure.stats(p.luma, p.w, p.h))", view) == problem


def test_sharpness_does_not_depend_on_the_scene_or_the_light(run):
    sharp, blurred = run("""const of = view => { const p = picture(view); return ScanMeasure.stats(p.luma, p.w, p.h).sharpness; };
      const scenes = [{}, {wide: 1600, x: 300, y: 300}, {wide: 300}, {x: 0, y: 0}, {light: .5}];
      return [scenes.map(of), scenes.map(view => of({...view, blur: 1.5}))]""")
    assert min(sharp) > 1.4 * max(blurred)


@pytest.mark.parametrize("size", [(160, 120), (160, 90), (160, 284)])
def test_the_direction_and_the_size_of_a_move(run, size):
    """The view that moves to the right of the picture has dx > 0, and down has dy > 0."""
    for dx, dy in ((.03, 0), (.1, 0), (-.1, 0), (0, .1), (0, -.1), (.2, .15), (.45, 0), (-.45, 0)):
        found = run("""const [[w, h], dx, dy] = value, wide = 700, at = {x: 800, y: 300, w, h, wide};
          const a = picture(at), b = picture({...at, x: at.x + dx * wide, y: at.y + dy * wide * h / w, tick: 9});
          return ScanMeasure.shift(a.luma, b.luma, w, h)""", [size, dx, dy])
        assert found["reliable"], (dx, dy, found)
        assert found["dx"] == pytest.approx(dx, abs=.012) and found["dy"] == pytest.approx(dy, abs=.012)
        assert found["overlap"] == pytest.approx((1 - abs(dx)) * (1 - abs(dy)), abs=.03)


def test_views_without_a_common_part_do_not_match(run):
    wrong = run("""let wrong = 0;
      for (let i = 0; i < 100; i++) {
        const a = picture({x: i * 37 % 300, y: i * 53 % 200, tick: i + 1}), b = picture({x: 1100 + i * 71 % 300, y: i * 91 % 800, tick: i + 200});
        if (ScanMeasure.shift(a.luma, b.luma, a.w, a.h).reliable) wrong++;
      }
      const wall = picture({wall: true}), room = picture();
      if (ScanMeasure.shift(wall.luma, picture({wall: true, tick: 3}).luma, 160, 120).reliable) wrong += 1000;
      if (ScanMeasure.shift(room.luma, wall.luma, 160, 120).reliable) wrong += 1000;
      return wrong""")
    assert wrong <= 1


def test_similarity_forgives_light_and_not_a_move(run):
    same, darker, moved, other = run("""const a = picture(), to = view => { const b = picture({tick: 4, ...view}); return ScanMeasure.similarity(a.luma, b.luma, a.w, a.h); };
      return [to({}), to({light: .7}), to({x: 780}), to({x: 1300})]""")
    assert same > .95 and darker > .95 and moved < .7 and other < .5


def test_one_frame_is_cheap(run):
    """The aim is under 8 ms on a computer. The limit is wide because the test computer is shared."""
    spent = run("""const a = picture({w: 160, h: 120}), b = picture({x: 800, w: 160, h: 120});
      const once = () => { const t = performance.now(); ScanMeasure.stats(b.luma, 160, 120); ScanMeasure.shift(a.luma, b.luma, 160, 120); return performance.now() - t; };
      return Array.from({length: 60}, once).sort((x, y) => x - y)[30]""")
    assert spent < 25


STILL = """const [w, h, blur, noise, plain] = value, canvas = document.createElement('canvas'), pen = canvas.getContext('2d', {willReadFrequently: true});
  canvas.width = w; canvas.height = h; const small = depth({w: 480, h: Math.round(480 * h / w)}).canvas;
  if (plain) { pen.fillStyle = '#bbb'; pen.fillRect(0, 0, w, h); } else { if (blur) pen.filter = `blur(${blur}px)`; pen.drawImage(small, 0, 0, w, h); }
  if (noise) { const data = pen.getImageData(0, 0, w, h); let seed = 17; const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    for (let i = 0; i < data.data.length; i += 4) { const v = (random() + random() + random() - 1.5) * 2 * noise; for (const c of [0, 1, 2]) data.data[i + c] += v; } pen.putImageData(data, 0, 0); }
"""


@pytest.mark.parametrize("w, h, blur, noise, plain, sharp", [
    (1280, 720, 0, 0, False, True), (1280, 960, 0, 6, False, True), (1920, 1080, 0, 6, False, True), (1080, 1920, 0, 3, False, True), (1920, 1080, 1.2, 3, False, True),
    (1280, 720, 6, 0, False, False), (1280, 720, 6, 6, False, False), (1920, 1080, 10, 0, False, False), (1920, 1080, 10, 6, False, False), (1280, 960, 4, 3, False, False),
    (1920, 1080, 0, 4, True, True)])
def test_a_blurred_full_photo_is_refused(run, w, h, blur, noise, plain, sharp):
    assert run(STILL + "return ScanMeasure.stillIsSharp(canvas, w, h)", [w, h, blur, noise, plain]) is sharp


def test_looking_at_a_full_photo_is_cheap(run):
    """The aim is about 30 ms. The limit is wide because the test computer is shared."""
    assert run(STILL + "return Array.from({length: 9}, () => { const t = performance.now(); ScanMeasure.stillIsSharp(canvas, w, h); return performance.now() - t; }).sort((a, b) => a - b)[4]",
               [1920, 1080, 0, 3, False]) < 100


# --- guide.js: the four stops ---

STOPS = ["middle", "left", "right", "back"]


def test_the_whole_scan_without_one_press(run):
    """The middle, a step to each side, and the back rows with the zoom of the camera."""
    stops, plan, places, said, seconds, end = run("""const scan = new Scan(); scan.walk(); return [scan.taken.map(photo => photo.stop), scan.last.plan, scan.shots.map(shot => shot.view.walk ?? 0), cues(scan.views), (scan.time - 1000) / 1000, scan.last]""")
    assert stops == STOPS and plan == dict.fromkeys(STOPS, "done")
    assert places == [0, -1.2, 1.2, 0]  # each photo at the place it belongs to, and never on the way
    assert list(dict.fromkeys(code for code in said if code not in ("hold", "steady", "slower", "look"))) == ["step:left", "step:right", "aim_back"]
    assert end["done"] and end["stop"] is None and end["cue"] is None and end["taken"] == 4
    assert seconds < 25


def test_the_first_photo_waits_for_a_still_moment(run):
    first, progress = run("""const scan = new Scan(); scan.watch(4000, HERE, CLASS); const shot = scan.views.findIndex(view => view.capture);
      return [scan.shots[0].time - 1000, scan.views.slice(0, shot + 1).map(view => view.progress)]""")
    assert 1800 <= first <= 3500
    assert progress[0] == 0 and progress[-1] == 1 and progress == sorted(progress)  # the bar on the screen only fills


@pytest.mark.parametrize("view, cue", [({"blur": 2}, "focus"), ({"light": .1}, "more_light"), ({"glare": .5}, "less_light"), ({"wall": True}, "texture")])
def test_a_bad_picture_is_not_taken_and_is_explained(run, view, cue):
    bad, said, silent, good = run("""const scan = new Scan(); const seen = scan.watch(14000, {...FULL, ...value}, CLASS), bad = scan.shots.length;
      const silent = seen.filter((view, i) => i > 3 && !view.cue).length; scan.watch(4000, FULL, CLASS); return [bad, cues(seen), silent, scan.shots.length]""", view)
    assert bad == 0 and said[-1] == cue and silent == 0 and good == 1  # it is said for as long as it is true


@pytest.mark.parametrize("view, mark", [({"light": .15}, "dark"), ({"glare": .3}, "bright")])
def test_the_light_of_the_room_does_not_stop_the_scan(run, view, mark):
    """A hall with a projector stays dark. The photo is taken late and the review says so, and the other stops do not wait again."""
    first, taken = run("""const scan = new Scan(), at = walk => ({...centred(walk), ...value, glare: 0, light: .2}); scan.watch(20000, {...HERE, light: .15}, CLASS);
      if (value.glare) { const other = new Scan(); other.watch(20000, {...FULL, ...value}, CLASS); return [other.shots[0].time - 1000, other.taken]; }
      return [scan.shots[0].time - 1000, scan.taken]""", view)
    assert 15000 <= first <= 18000 and taken == [{"stop": "middle", "marks": [mark]}]


def test_a_room_of_equal_rows_is_still_when_it_is_still(run):
    """Every place of a grid looks like the next one. A picture that did not change must not read as a fast move."""
    assert run("""const canvas = document.createElement('canvas'), pen = canvas.getContext('2d'); canvas.width = 160; canvas.height = 120;
      pen.fillStyle = '#bbb'; pen.fillRect(0, 0, 160, 120); pen.fillStyle = '#333'; for (let y = 6; y < 120; y += 16) for (let x = 6; x < 160; x += 16) pen.fillRect(x, y, 8, 8);
      const luma = ScanMeasure.luma(pen.getImageData(0, 0, 160, 120).data, 160, 120), guide = createScanGuide(); let shots = 0;
      for (let time = 0; time < 5000; time += 250) if (guide.see({time, luma, w: 160, h: 120, people: CLASS}).capture) { shots++; guide.took(); } return shots""") == 1


@pytest.mark.parametrize("ms", [1000, 1600])
def test_a_slow_phone_still_scans(run, ms):
    assert run("""const guide = createScanGuide(); let shots = 0; for (let time = 0, i = 0; time < 20000 && !shots; time += value, i++) if (guide.see({time, ...depth({...HERE, tick: i}), people: CLASS}).capture) shots++; return shots""", ms) == 1


def test_rapid_movement(run):
    shots, said = run("""const scan = new Scan(); scan.watch(6000, share => ({y: 400, wide: 1000, x: 700 + 600 * Math.sin(share * 40)}), CLASS); return [scan.shots.length, cues(scan.views)]""")
    assert shots == 0 and "slower" in said


def test_a_slow_pan_is_not_a_still_moment(run):
    assert run("""const scan = new Scan(); scan.watch(8000, share => ({y: 400, wide: 1000, x: 100 + 800 * share}), CLASS); return scan.shots.length""") == 0


def test_the_camera_gets_time_to_focus(run):
    assert run("""const scan = new Scan(); for (const blur of [3, 3, 3, 3, 3, 2, 1.5, 0, 3, 1.5, 0, 0]) scan.frame({...FULL, blur}, CLASS);
      const early = scan.shots.length; scan.watch(2500, FULL, CLASS); return [early, scan.shots.length]""") == [0, 1]


@pytest.mark.parametrize("view, same", [
    ("{}", True), ("{light: .75}", True), ("{shake: .015}", True), ("{fidget: .1}", True), ("{turn: .063}", True), ("{turn: -.13}", True), ("{turn: .21}", True), ("{turn: -.21}", True),
    ("centred(1)", False), ("centred(-1)", False), ("centred(1.25)", False), ("centred(1.5)", False), ("centred(-1.5)", False)])
@pytest.mark.parametrize("h", [120, 284])
def test_turning_in_place_is_the_same_view_and_walking_is_a_new_one(run, view, same, h):
    """A drawn room with rows from 3 to 10 m: a pan of 5 to 17% of the picture (more in the tall one), or a walk that keeps the class in the middle."""
    shots, cue = run(f"""const h = {h}, first = {{...HERE, h}}, second = {{...HERE, ...{view}, h}}, scan = new Scan(); scan.watch(3500, first, CLASS);
      scan.watch(6000, second, CLASS); return [scan.shots.length, scan.last.cue]""")
    assert shots == (1 if same else 2)
    assert cue == {"code": "step", "direction": "left" if same else "right"}


def test_the_right_side_is_not_the_middle_again(run):
    """From the left the lecturer walks back past the middle. Stopping there gives no photo."""
    assert run("""const scan = new Scan(); scan.watch(3500, HERE, CLASS); scan.watch(4000, centred(-1.2), CLASS); scan.watch(6000, centred(.02), CLASS);
      const there = scan.shots.length; scan.watch(4000, centred(1.2), CLASS); return [there, scan.shots.length, scan.last.stop]""") == [2, 3, "back"]


@pytest.mark.parametrize("h", [90, 120, 284])
@pytest.mark.parametrize("ms", [750, 1500, 3000])
def test_the_wrong_side_gives_no_photo(run, h, ms):
    """Near rows move more than far ones, so the guide knows on which side of the first photo the phone is. A long tall picture may be lost on a fast walk."""
    right_first, further_left = run("""const [h, ms] = value, at = walk => ({...centred(walk), h}), go = (scan, from, to) => { scan.watch(ms, share => at(from + (to - from) * share), CLASS); scan.watch(5000, at(to), CLASS); };
      const one = new Scan(); one.watch(3500, at(0), CLASS); go(one, 0, 1.2); const two = new Scan(); two.watch(3500, at(0), CLASS); go(two, 0, -.9); go(two, -.9, -1.8);
      return [one.shots.length, two.shots.length]""", [h, ms])
    assert further_left == 2 or (h == 284 and ms < 3000)
    assert right_first == 1 or (h == 284 and ms < 3000)


@pytest.mark.parametrize("h, turns", [(90, [.1, .2, .3, -.3, -.2]), (120, [.1, .2, .3, -.3, -.2]), (284, [.1, .2, .3, -.3])])
def test_turning_in_place_is_not_a_step(run, h, turns):
    assert run("""const [h, turns] = value; return turns.map(turn => { const scan = new Scan(), at = share => ({...HERE, h, turn: turn * share}); scan.watch(3000, at(0), CLASS);
      scan.watch(1500, at, CLASS); scan.watch(5000, at(1), CLASS); return scan.shots.length; })""", [h, turns]) == [1] * len(turns)


def test_a_turned_phone_is_not_a_step(run):
    assert run("""const scan = new Scan(); scan.watch(3500, HERE, CLASS); scan.watch(6000, {...HERE, h: 284}, CLASS); return [scan.shots.length, scan.last.cue.code]""") == [1, "rotate"]


def test_a_front_camera_knows_its_sides(run):
    assert run("""return [-1.2, 1.2].map(walk => { const scan = new Scan({mirrored: true}); scan.watch(3500, HERE, CLASS); scan.watch(1000, share => centred(walk * share), CLASS); scan.watch(4000, centred(walk), CLASS); return scan.shots.length; })""") == [1, 2]


def test_a_side_that_does_not_work_out_is_skipped(run):
    plan, seconds, done = run("""const scan = new Scan(); scan.watch(3500, HERE, CLASS); const from = scan.time; scan.zoomable = false; scan.watch(70000, HERE, CLASS);
      return [scan.last.plan, (scan.views.find(view => view.done).time - from) / 1000, scan.last.done]""")
    assert plan == {"middle": "done", "left": "skipped", "right": "skipped", "back": "skipped"} and done
    assert 55 < seconds < 65


def test_skipping_by_hand(run):
    assert run("""const scan = new Scan(), out = [scan.guide.skip()]; scan.watch(500, HERE, CLASS); out.push(scan.guide.skip()); scan.watch(3000, HERE, CLASS);
      out.push(scan.guide.skip(), scan.frame(HERE, CLASS).stop, scan.guide.skip(), scan.guide.skip(), scan.guide.skip(), scan.frame(HERE, CLASS).done); return out""") == [
        False, False, True, "right", True, True, False, True]  # the middle cannot be left out


def test_a_failed_photo_is_tried_again(run):
    assert run("""const scan = new Scan(); scan.auto = false; scan.watch(3000, HERE, CLASS);
      const once = scan.shots.length; scan.guide.missed(); scan.watch(4000, HERE, CLASS);
      return [once, scan.shots.length, scan.last.taken, scan.guide.took(), scan.guide.took(), scan.frame().taken]""") == [1, 2, 0, {"stop": "middle", "marks": []}, None, 1]


def test_the_number_of_people_does_not_choose_the_photo(run):
    few, many = run("""const crowd = Array.from({length: 40}, (_, i) => box(.05 + i % 10 * .09, .2 + (i / 10 | 0) * .15, .06, .1));
      return [CLASS, crowd].map(people => { const scan = new Scan(); scan.watch(4000, HERE, people); scan.watch(4000, centred(-1.2), people);
        return scan.shots.map(shot => [shot.time, shot.view.walk ?? 0]); })""")
    assert few == many and len(few) == 2


# --- guide.js: the back rows ---

def test_the_zoom_waits_for_the_last_rows(run):
    """The camera moves closer by itself, and then the lecturer gets time to point it."""
    wanted, wide, first, cue = run("""const scan = new Scan(); scan.sides(); const wanted = scan.last.closer; scan.watch(5000, centred(1.2), CLASS);
      const wide = scan.shots.length, from = scan.time; scan.watch(6000, {...FULL, wide: 800}, CLASS, true);
      return [wanted, wide, scan.shots[3]?.time - from, cues(scan.views.filter(view => view.stop === 'back'))]""")
    assert wanted and wide == 3  # nothing is taken before the camera moved
    assert 2500 <= first <= 5000 and "aim_back" in cue


def test_without_zoom_the_lecturer_walks_closer(run):
    same, shots, said, closer = run("""const scan = new Scan(); scan.zoomable = false; scan.sides(); const closer = scan.last.closer; scan.watch(5000, centred(1.2), CLASS);
      const same = scan.shots.length; scan.watch(6000, {...HERE, ahead: 2.5}, CLASS); return [same, scan.shots.length, cues(scan.views), closer]""")
    assert same == 3 and shots == 4 and "walk_back" in said and "aim_back" not in said and not closer


def test_a_zoom_that_fails_asks_to_walk(run):
    assert run("""const scan = new Scan(); scan.sides(); scan.watch(1000, centred(1.2), CLASS); const before = scan.last.cue.code; scan.zoomable = false; scan.watch(3000, centred(1.2), CLASS);
      return [before, scan.last.cue.code]""") == ["aim_back", "walk_back"]


def test_one_tall_person_does_not_hide_small_back_rows(run):
    assert run("""const people = [box(.4, .1, .15, .5), ...Array.from({length: 8}, (_, i) => box(.1 + i * .1, .3, .02, .04))], scan = new Scan(); scan.watch(3500, HERE, people);
      scan.guide.skip(); scan.guide.skip(); return scan.frame(HERE, people).stop""") == "back"


def test_near_back_rows_need_no_closer_look(run):
    assert run("""const near = Array.from({length: 7}, (_, i) => box(.1 + i * .1, .2, .08, .25)), scan = new Scan(); scan.watch(3500, HERE, near); scan.watch(4000, centred(-1.2), near); scan.watch(4000, centred(1.2), near);
      return [scan.shots.length, scan.last.plan.back, scan.last.done]""") == [3, "skipped", True]


# --- guide.js: people at the edges ---

@pytest.mark.parametrize("edge, cue", [("left", "pan:left"), ("right", "pan:right"), ("top", "tilt:up"), ("bottom", "tilt:down")])
def test_people_cut_at_one_edge(run, edge, cue):
    shots, said, clipped, then = run("""const scan = new Scan(); scan.watch(6000, HERE, [...CLASS, CUT[value]]);
      const seen = [scan.shots.length, cues(scan.views), scan.last.clipped]; scan.watch(4000, HERE, CLASS); return [...seen, scan.taken]""", edge)
    assert shots == 0 and said[-1] == cue and [side for side, cut in clipped.items() if cut] == [edge]
    assert then == [{"stop": "middle", "marks": []}]


def test_a_front_camera_turns_the_words_and_not_the_picture(run):
    assert run("""const scan = new Scan({mirrored: true}); scan.watch(4000, HERE, [...CLASS, CUT.left]); return [scan.last.cue, scan.last.clipped.right]""") == [
        {"code": "pan", "direction": "right"}, True]


@pytest.mark.parametrize("people", ["() => [...CLASS, CUT.left, CUT.right]", "i => [...CLASS, i % 16 < 8 ? CUT.left : CUT.right]", "() => [box(.1, .1, .7, .8)]"])
def test_a_class_that_does_not_fit_asks_to_step_back(run, people):
    shots, said = run(f"const scan = new Scan(); scan.watch(9000, HERE, {people}); return [scan.shots.length, cues(scan.views)]")
    assert shots == 0 and said[-1] == "fit"


def test_no_room_to_step_back_gives_a_photo_that_says_so(run):
    first, taken = run("const scan = new Scan(); scan.watch(18000, HERE, [...CLASS, CUT.left, CUT.right]); return [scan.shots[0].time - 1000, scan.taken]")
    assert 12000 <= first <= 16000 and taken == [{"stop": "middle", "marks": ["left", "right"]}]


def test_very_near_people_are_marked_too(run):
    assert run("const scan = new Scan(); scan.watch(18000, HERE, [box(.1, .1, .7, .8)]); return scan.taken") == [{"stop": "middle", "marks": ["close"]}]


def test_a_cut_side_photo_is_not_worth_it(run):
    """Only the first photo has to exist. A cut one from the side is left out."""
    assert run("""const scan = new Scan(); scan.watch(4000, HERE, CLASS); scan.watch(30000, centred(-1.2), [...CLASS, CUT.right]); return [scan.shots.length, scan.last.plan.left]""") == [1, "skipped"]


def test_the_first_row_behind_its_desks_is_not_cut(run):
    assert run("const scan = new Scan(); scan.watch(4000, HERE, [...CLASS, box(.3, .6, .2, .4)]); return scan.shots.length") == 1


def test_nobody_in_the_picture_waits_and_then_goes_on(run):
    """The model misses distant people, so an empty answer may only delay the scan."""
    at, said = run("const scan = new Scan(); scan.watch(12000, HERE, []); return [scan.shots[0].time - 1000, cues(scan.views.slice(0, 20))]")
    assert 8000 <= at <= 9500 and said[-1] == "look"


def test_a_device_without_the_detector_does_not_wait(run):
    assert run("const scan = new Scan(); scan.detecting = false; scan.watch(4000, HERE); return scan.shots.length") == 1


def test_a_detector_that_never_answers_only_delays(run):
    assert run("const scan = new Scan(); scan.watch(6000, HERE); const early = scan.shots.length; scan.watch(5000, HERE); return [early, scan.shots.length]") == [0, 1]


def test_detections_that_come_and_go_do_not_flicker(run):
    assert run("const scan = new Scan(); scan.watch(4000, HERE, i => i % 3 ? CLASS : [...CLASS, CUT.left]); return [scan.shots.length, cues(scan.views).includes('pan:left')]") == [1, False]


# --- guide.js: trouble on the way ---

def test_an_interruption_keeps_the_photos_and_the_plan(run):
    assert run("""const scan = new Scan(); scan.watch(4000, HERE, CLASS); scan.guide.interrupted(); const seen = scan.frame(HERE, CLASS); scan.watch(5000, HERE, CLASS);
      return [seen.taken, seen.stop, scan.shots.length, scan.last.cue.code]""") == [1, "left", 1, "step"]


def test_turning_the_phone_starts_the_moment_again(run):
    assert run("""const scan = new Scan(); scan.watch(1500, HERE, CLASS); scan.watch(1000, {...HERE, h: 284}, CLASS); const early = scan.shots.length; scan.watch(3000, {...HERE, h: 284}, CLASS);
      return [early, scan.shots.length]""") == [0, 1]


def test_a_long_pause_of_the_page_is_not_a_long_wait_of_the_lecturer(run):
    assert run("""const scan = new Scan(); scan.watch(4000, HERE, CLASS); scan.time += 60000; scan.watch(3000, HERE, CLASS); return scan.last.stop""") == "left"


def test_there_is_always_something_on_the_screen(run):
    """The lecturer sees all the time what the scan waits for, and every instruction stays long enough to be read."""
    silent, shortest = run("""const scan = new Scan(); scan.watch(5000, HERE, [...CLASS, CUT.left]); scan.watch(3000, {...HERE, light: .1}, CLASS); scan.walk();
      const live = scan.views.slice(5).filter(view => view.stop); let shortest = 1e9, from = 0;
      live.forEach((view, i) => { const same = i && JSON.stringify(view.cue) === JSON.stringify(live[i - 1].cue); if (!same) { if (i && !['hold', 'look', 'steady'].includes(live[i - 1].cue?.code) && view.cue?.code !== 'hold' && live[i - 1].stop === view.stop) shortest = Math.min(shortest, view.time - from); from = view.time; } });
      return [live.filter((view, i) => !view.cue && live[i - 1]?.stop === view.stop).length, shortest]""")
    assert silent == 0 and shortest >= 1500


def test_the_memory_does_not_grow(page, run):
    """A long scan holds a few reduced pictures, never the frames it was given."""
    alive = run("""const real = ScanMeasure.reduce, made = []; let kept = 0;
      const scan = new Scan(), refs = []; ScanMeasure.reduce = (grey, w, h) => { const small = real(grey, w, h); if (small !== grey) refs.push(new WeakRef(small)), made.push(new WeakRef(grey)); return small; };
      scan.walk(); if (scan.last.taken !== 4) return 0; scan.guide.reset(); scan.walk(); scan.watch(20000); ScanMeasure.reduce = real; scan.views = [];
      window.held = {scan, refs, made}; return refs.length""")
    assert alive > 80
    session = page.context.new_cdp_session(page)
    page.wait_for_timeout(50)  # the references may be released after this task ends
    session.send("HeapProfiler.collectGarbage")
    small, frames = run("return [held.refs, held.made].map(all => all.filter(ref => ref.deref()).length)")
    session.detach()
    assert small <= 7 and frames <= 1
