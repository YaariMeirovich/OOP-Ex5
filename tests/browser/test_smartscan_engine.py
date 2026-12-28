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
const CLASS = [box(.2, .4, .08, .2), box(.45, .4, .08, .2), box(.7, .45, .08, .2)];
const CUT = {left: box(0, .4, .08, .2), right: box(.93, .4, .07, .2), top: box(.4, 0, .1, .2), bottom: box(.4, .9, .1, .1)};

// One lecturer with a phone, four frames a second. `view` and `people` may be functions of the share of the time that has passed.
class Scan {
  constructor(options) { this.guide = createScanGuide(options); this.time = 1000; this.tick = 1; this.shots = []; this.views = []; this.auto = true; }
  frame(view = FULL, people = null, zoomed = false) {
    const seen = this.last = this.guide.see({time: this.time, ...(view.room ? depth : picture)({...view, tick: ++this.tick}), people, zoomed});
    this.views.push({time: this.time, ...seen});
    if (seen.capture) { this.shots.push({view, time: this.time}); if (this.auto) this.guide.took(); }
    this.time += 250;
    return seen;
  }
  watch(ms, view = FULL, people = null, zoomed = false) {
    const from = this.views.length, frames = Math.round(ms / 250);
    for (let i = 0; i < frames; i++) this.frame(typeof view === 'function' ? view(i / frames) : view, typeof people === 'function' ? people(i) : people, zoomed);
    return this.views.slice(from);
  }
  confirm(force) { return this.guide.confirmWhole(force); }
}
// The cues in the order they appeared, without repeats.
const cues = views => views.map(view => view.cue && view.cue.code + (view.cue.direction ? ':' + view.cue.direction : '')).filter((code, i, all) => code && code !== all[i - 1]);
const changes = views => views.filter((view, i) => i && view.cue?.code !== views[i - 1].cue?.code).length;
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


# --- guide.js: when a photo is taken ---

def test_nothing_before_the_lecturer_confirms_then_one_photo(run):
    before, answer, shots, wait, view = run("""const scan = new Scan(); scan.watch(8000, FULL, CLASS);
      const before = [scan.shots.length, cues(scan.views)], answer = scan.confirm(), at = scan.time; scan.watch(3000, FULL, CLASS);
      return [before, answer, scan.shots.length, scan.shots[0]?.time - at, scan.last]""")
    assert before == [0, ["confirm"]] and answer["ok"]
    assert shots == 1 and 600 <= wait <= 1500
    assert not view["confirmed"] and view["stable"] and view["taken"] == 1 and view["quality"] == {"ok": True, "problem": None}


@pytest.mark.parametrize("view, cue", [({"blur": 2}, "focus"), ({"light": .1}, "more_light"), ({"glare": .5}, "less_light"), ({"wall": True}, "texture")])
def test_a_bad_picture_is_not_taken_and_is_explained(run, view, cue):
    bad, said, good = run("""const scan = new Scan(); scan.watch(1500); scan.confirm();
      const seen = scan.watch(5000, {...FULL, ...value}); const bad = scan.shots.length;
      scan.watch(1500); if (!scan.last.confirmed) scan.confirm(); scan.watch(2500); return [bad, cues(seen), scan.shots.length]""", view)
    assert bad == 0 and cue in said and good == 1


def test_rapid_movement(run):
    shots, said = run("""const scan = new Scan(); scan.watch(1500); scan.confirm();
      scan.watch(4000, share => ({y: 400, wide: 1000, x: 700 + 600 * Math.sin(share * 25)})); return [scan.shots.length, cues(scan.views)]""")
    assert shots == 0 and "slower" in said


def test_a_slow_pan_is_not_a_still_moment(run):
    assert run("""const scan = new Scan(); scan.watch(1500);
      return scan.watch(6000, share => ({y: 400, wide: 1000, x: 100 + 600 * share})).slice(3).filter(view => view.stable).length""") == 0


def test_the_camera_gets_time_to_focus(run):
    shots = run("""const scan = new Scan(); scan.watch(1500); scan.confirm(); const at = scan.time;
      for (const blur of [3, 2, 1.5, 0, 3, 1.5, 0]) scan.frame({...FULL, blur});
      const early = scan.shots.length; scan.watch(2000); return [early, scan.shots.length]""")
    assert shots == [0, 1]


def test_every_photo_needs_its_own_confirmation(run):
    """A step to the side is a new view, but nobody has said yet that it still shows the whole class."""
    still, codes, waiting, asked, answer, shots = run("""const scan = new Scan(); scan.watch(1500, HERE); scan.confirm(); scan.watch(4000, HERE);
      const still = scan.shots.length, codes = cues(scan.views);
      scan.watch(1000, share => centred(1.2 * share)); const seen = scan.watch(4000, centred(1.2)), waiting = scan.shots.length;
      const answer = scan.confirm(); scan.watch(2000, centred(1.2)); return [still, codes, waiting, cues(seen), answer, scan.shots.length]""")
    assert still == 1 and codes[-2:] == ["hold", "step"]
    assert waiting == 1 and asked[-1] == "confirm"
    assert answer["ok"] and shots == 2


@pytest.mark.parametrize("view, same", [
    ("{}", True), ("{light: .75}", True), ("{shake: .015}", True), ("{fidget: .1}", True), ("{turn: .063}", True), ("{turn: -.13}", True), ("{turn: .21}", True), ("{turn: -.21}", True),
    ("centred(1)", False), ("centred(-1)", False), ("centred(1.25)", False), ("centred(1.5)", False), ("centred(-1.5)", False)])
@pytest.mark.parametrize("h", [120, 284])
def test_turning_in_place_is_the_same_view_and_walking_is_a_new_one(run, view, same, h):
    """A drawn room with rows from 3 to 10 m: a pan of 5 to 17% of the picture (more in the tall one), or a walk that keeps the class in the middle."""
    answer, shots = run(f"""const h = {h}, first = {{...HERE, h}}, second = {{...HERE, ...{view}, h}}, scan = new Scan(); scan.watch(1500, first); scan.confirm(); scan.watch(2000, first);
      scan.watch(2000, second); const answer = scan.confirm(); scan.watch(2000, second); return [answer, scan.shots.length]""")
    assert (answer["ok"], answer["reason"], shots) == ((False, "same", 1) if same else (True, None, 2))


def test_a_confirmation_on_a_smeared_frame_of_the_same_view_gives_no_second_photo(run):
    assert run("""const scan = new Scan(); scan.watch(1500, HERE); scan.confirm(); scan.watch(2000, HERE);
      scan.watch(250, {wall: true}); const ok = scan.confirm().ok; scan.watch(4000, HERE); return [ok, scan.shots.length, scan.last.confirmed]""") == [True, 1, False]


def test_three_photos_are_the_most_and_forgetting_one_frees_its_place(run):
    assert run("""const scan = new Scan(), stay = walk => { scan.watch(1500, centred(walk)); const {reason} = scan.confirm(); scan.watch(2000, centred(walk)); return [reason, scan.last.taken, scan.last.done]; };
      return [stay(0), stay(1.2), stay(.02), stay(-1.2), scan.guide.forget(7), scan.guide.forget(1), stay(0), stay(1.2)]""") == [
        [None, 1, None], [None, 2, None], ["same", 2, None], [None, 3, "full"], False, True, ["same", 2, None], [None, 3, "full"]]


def test_one_photo_and_nothing_new_is_enough(run):
    taken, first = run("""const scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(14000);
      return [scan.shots.length, scan.views.find(view => view.done).time - scan.shots[0].time]""")
    assert taken == 1 and 9000 <= first <= 12500


def test_a_failed_photo_is_tried_again(run):
    assert run("""const scan = new Scan(); scan.auto = false; scan.watch(1500); scan.confirm(); scan.watch(2000);
      const once = scan.shots.length; scan.guide.missed(); scan.watch(3000);
      return [once, scan.shots.length, scan.last.taken, scan.guide.took(), scan.guide.took(), scan.frame().taken]""") == [1, 2, 0, True, False, 1]


def test_the_number_of_people_does_not_choose_the_photo(run):
    few, many, none = run("""const crowd = Array.from({length: 40}, (_, i) => box(.05 + i % 10 * .09, .2 + (i / 10 | 0) * .15, .06, .1));
      return [CLASS, crowd, null].map(people => { const scan = new Scan(); scan.watch(1500, HERE, people); scan.confirm();
        scan.watch(2500, HERE, people); scan.watch(2500, centred(1.2), people); scan.confirm(); scan.watch(2500, centred(1.2), people);
        return scan.shots.map(shot => [shot.time, shot.view.walk ?? 0]); })""")
    assert few == many == none and len(few) == 2


# --- guide.js: only the whole class ---

PARTS = """const parts = [{x: 0, y: 400, wide: 800}, {x: 800, y: 400, wide: 800}, {x: 1600, y: 400, wide: 800}, {x: 900, y: 700, wide: 300}];
"""


@pytest.mark.parametrize("people", ["null", "CLASS", "[CUT.left, ...CLASS]", "[CUT.right, ...CLASS]", "[]"])
def test_parts_of_the_class_are_never_taken(run, people):
    assert run(PARTS + f"""const scan = new Scan(), people = {people}; for (const part of parts) scan.watch(4000, part, people);
      return scan.shots.length""") == 0


def test_a_confirmation_does_not_follow_the_camera_to_a_part_of_the_class(run):
    """The bug that must never come back: three parts and a close-up sent as three photos of the whole class."""
    shots, confirmed = run(PARTS + """const scan = new Scan(); scan.watch(1500); scan.confirm();
      for (const part of parts) scan.watch(4000, part);
      scan.guide.reset(); const wide = {x: 700, y: 400, wide: 1000}; scan.watch(1500, wide); scan.confirm();
      for (const [from, to] of [[700, 100], [100, 1300]]) { scan.watch(5000, share => ({...wide, x: from + (to - from) * share})); scan.watch(3000, {...wide, x: to}); }
      return [scan.shots.map(shot => shot.view), scan.last.confirmed]""")
    assert shots == [] and not confirmed


@pytest.mark.parametrize("moved, kept", [(.02, True), (.04, True), (-.04, True), (.08, False), (.12, False), (-.17, False), (.22, False), (.4, False)])
def test_how_far_a_confirmation_reaches(run, moved, kept):
    assert run("""const wide = 1000, at = x => ({x, y: 400, wide}), scan = new Scan(); scan.watch(1500, at(700)); scan.confirm();
      scan.watch(750, share => at(700 + value * wide * share)); scan.watch(3000, at(700 + value * wide));
      return scan.shots.length""", moved) == int(kept)


@pytest.mark.parametrize("edge", ["left", "right", "top", "bottom"])
def test_parts_with_people_cut_at_the_edge_are_refused(run, edge):
    answers, shots = run(PARTS + """const scan = new Scan(), answers = [];
      for (const part of parts) { scan.watch(3000, part, [...CLASS, CUT[value]]); answers.push(scan.confirm()); scan.watch(3000, part, [...CLASS, CUT[value]]); }
      return [answers, scan.shots.length]""", edge)
    assert shots == 0
    assert all(not answer["ok"] and [side for side, cut in answer["clipped"].items() if cut] == [edge] for answer in answers)


def test_one_overview_and_two_inspections_give_one_photo(run):
    assert run(PARTS + """const scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(2500);
      for (const zoomed of [false, true]) {
        scan.guide.setMode('inspection'); for (const part of parts) scan.watch(3000, part, CLASS, zoomed);
        const refused = scan.confirm(true); if (refused.ok) return 'confirmed a detail';
        scan.guide.setMode('overview'); scan.watch(3000); if (scan.confirm().reason !== 'same') return 'the same view again';
      }
      return scan.shots.length""") == 1


def test_coming_back_restores_the_confirmation_only_for_the_same_view(run):
    assert run("""const other = {x: 100, y: 0, wide: 1000}, scan = new Scan(), out = []; scan.watch(1500); scan.confirm(); scan.watch(500);
      scan.watch(3000, other); out.push(scan.last.confirmed, scan.shots.length); scan.frame(); out.push(scan.last.confirmed); scan.watch(2000); out.push(scan.shots.length);
      scan.guide.reset(); scan.watch(1500); scan.confirm(); scan.guide.setMode('inspection'); scan.watch(2000); scan.guide.setMode('overview'); scan.watch(3000, other);
      out.push(scan.last.confirmed, scan.shots.length); scan.confirm(); scan.watch(2500, other); out.push(scan.shots.length); return out""") == [False, 0, True, 1, False, 1, 2]


def test_a_zoomed_picture_is_never_the_overview(run):
    shots, answer, said, after = run("""const scan = new Scan(); scan.watch(1500); scan.confirm(); const seen = scan.watch(4000, FULL, CLASS, true);
      const shots = scan.shots.length, answer = scan.confirm(true); scan.watch(2500); return [shots, answer.ok, cues(seen), scan.shots.length]""")
    assert shots == 0 and not answer and said == ["return_wide"] and after == 1


def test_a_close_up_needs_the_authority_of_the_lecturer(run):
    assert run("""const near = [box(.2, .2, .6, .7)], scan = new Scan(); scan.watch(4000, FULL, near); const said = cues(scan.views);
      const first = scan.confirm(); scan.watch(2500, FULL, near); const before = scan.shots.length, second = scan.confirm(true); scan.watch(2500, FULL, near);
      const late = new Scan(); late.auto = true; late.watch(1500); late.confirm(); late.watch(500, FULL, near); late.watch(250, {...FULL, blur: 3}, near); late.watch(4000, FULL, near);
      return [said.includes('fit'), first.ok, before, second.ok, scan.shots.length, late.shots.length]""") == [True, False, 0, True, 1, 0]


def test_turning_the_phone_suspends_the_confirmation(run):
    assert run("""const scan = new Scan(), tall = {x: 700, y: 200, wide: 700, h: 284}; scan.watch(1500); scan.confirm(); scan.watch(250);
      scan.watch(3000, tall); const out = [scan.last.confirmed, scan.shots.length]; scan.watch(3000); return [...out, scan.shots.length]""") == [False, 0, 1]


def test_an_interruption_keeps_the_photos_and_asks_again(run):
    assert run("""const scan = new Scan(); scan.watch(1500, HERE); scan.confirm(); scan.watch(2500, HERE); scan.guide.interrupted(); scan.time += 60000;
      const first = scan.frame(HERE); scan.watch(3000, HERE); const out = [first.done, scan.last.confirmed, scan.last.taken, scan.confirm().reason];
      scan.watch(2500, centred(1.2)); scan.confirm(); scan.watch(2500, centred(1.2)); out.push(scan.shots.length);
      scan.guide.reset(); out.push(scan.frame().taken); return out""") == [None, False, 1, "same", 2, 0]


# --- guide.js: what it says ---

@pytest.mark.parametrize("edge, cue", [("left", "pan:left"), ("right", "pan:right"), ("top", "tilt:up"), ("bottom", "tilt:down")])
def test_people_cut_at_one_edge(run, edge, cue):
    said, mirrored, clipped = run("""const say = options => { const scan = new Scan(options); scan.watch(5000, FULL, [...CLASS, CUT[value]]); return scan; };
      return [cues(say().views), cues(say({mirrored: true}).views), say({mirrored: true}).last.clipped]""", edge)
    flipped = {"pan:left": "pan:right", "pan:right": "pan:left"}
    assert said[-1] == cue and mirrored[-1] == flipped.get(cue, cue)
    assert clipped[{"left": "right", "right": "left"}.get(edge, edge)] and sum(clipped.values()) == 1


def test_both_sides_cut_means_go_back(run):
    together, swing = run("""const both = new Scan(); both.watch(4000, FULL, [CUT.left, CUT.right]);
      const swing = new Scan(); swing.watch(3500, FULL, [CUT.left]); swing.watch(3500, FULL, [CUT.right]);
      return [cues(both.views), cues(swing.views)]""")
    assert together[-1] == "fit" and swing[-1] == "fit"


def test_the_first_row_behind_its_desks_is_not_cut(run):
    assert run("""const scan = new Scan(); scan.watch(4000, FULL, [box(.3, .6, .2, .4), ...CLASS]); return [scan.last.clipped.bottom, cues(scan.views)]""") == [False, ["confirm"]]


def test_detections_that_come_and_go_do_not_flicker(run):
    """Seen in every second detection: never a sign. Once it is a sign, a missed detection does not remove it."""
    calm, after = run("""const calm = new Scan(); calm.watch(12000, FULL, i => i % 2 ? [CUT.left] : CLASS);
      const cut = new Scan(); cut.watch(3000, FULL, [CUT.left]); const seen = cut.watch(3000, FULL, i => i % 2 ? [CUT.left] : CLASS);
      return [cues(calm.views), [changes(seen), cues(seen)]]""")
    assert calm == ["confirm"] and after == [0, ["pan:left"]]


def test_every_cue_can_be_read(run):
    """Whatever happens in front of the camera, a cue about a problem stays for a second or more."""
    shortest = run("""const scan = new Scan(); let seed = 5; const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
      scan.watch(40000, () => ({...FULL, x: 400 + 200 * random(), blur: random() < .3 ? 2 : 0, light: random() < .2 ? .1 : 1}), () => random() < .5 ? null : [CLASS[0], CUT.left, CUT.top].filter(() => random() < .7));
      let shortest = 1e9, from = scan.views[0];
      for (const view of scan.views) if (view.cue?.code !== from.cue?.code || view.cue?.direction !== from.cue?.direction) {
        if (from.cue && !['confirm', 'hold', 'step'].includes(from.cue.code)) shortest = Math.min(shortest, view.time - from.time);
        from = view;
      }
      return shortest""")
    assert 1000 <= shortest < 1e9


def test_no_detections_say_nothing_about_the_room(run):
    empty, basic = run("""return [[], null].map(people => { const scan = new Scan(); scan.watch(4000, FULL, people); const said = cues(scan.views);
      const answer = scan.confirm(); scan.watch(2500, FULL, people); return [said, answer.ok, scan.shots.length]; })""")
    assert empty == basic == [["confirm"], True, 1]


def test_old_detections_expire(run):
    assert run("""const scan = new Scan(); scan.watch(2000, FULL, [CUT.left]); const before = scan.last.clipped.left; scan.watch(4000); return [before, scan.last.clipped.left]""") == [True, False]


def test_tips_are_said_once_and_block_nothing(run):
    """The back rows: for everybody, once, after a photo, also without a detector. Another angle: when people hide each other."""
    before, codes, basic, shots = run("""const pile = [0, 1, 2, 3].map(i => box(.4 + i * .01, .5, .1, .2)), tell = people => {
        const scan = new Scan(); scan.watch(20000, HERE, people); const before = cues(scan.views); scan.confirm(); scan.watch(9500, HERE, people);
        scan.watch(1500, centred(1.2), people); scan.confirm(); scan.watch(9500, centred(1.2), people); return [before, cues(scan.views), scan.shots.length]; };
      const crowded = tell(pile), basic = tell(null); return [crowded[0], crowded[1], basic[1], [crowded[2], basic[2]]]""")
    assert before == ["other_angle", "confirm"]
    assert codes.count("zoom_back_rows") == basic.count("zoom_back_rows") == 1 and codes.count("other_angle") == 1 and "other_angle" not in basic
    assert shots == [2, 2]


def test_boxes_of_a_zoomed_picture_do_not_refuse_the_wide_one(run):
    assert run("""const zoom = new Scan(); zoom.watch(1500); zoom.watch(3000, FULL, [CUT.left], true); zoom.frame(FULL, null); const first = zoom.confirm().ok;
      const mode = new Scan(); mode.guide.setMode('inspection'); mode.watch(3000, FULL, [CUT.left]); mode.guide.setMode('overview'); mode.frame(); return [first, mode.confirm().ok, mode.last.clipped.left]""") == [True, True, False]


def test_insisting_twice_on_one_view_is_enough(run):
    """False boxes that jump from edge to edge used to block every photo, however often the lecturer pressed."""
    presses, shots, after = run("""const scan = new Scan(), names = Object.keys(CUT), people = () => [CUT[names[(scan.time / 1500 | 0) % 4]]]; scan.watch(3000, FULL, people);
      let presses = 0; while (!scan.shots.length && presses < 10) { presses++; scan.confirm(true); scan.watch(3000, FULL, people); }
      scan.watch(1500, {x: 100, y: 0, wide: 1000}, [CUT.left]); return [presses, scan.shots.length, scan.confirm().reason]""")
    assert presses <= 2 and shots == 1
    assert after == "clipped"  # the next view is asked about again


def test_only_the_signs_that_were_shown_are_accepted(run):
    assert run("""const out = []; for (const mirrored of [false, true]) {
        const scan = new Scan({mirrored}), people = [CUT.left, CUT.top], left = mirrored ? 'right' : 'left'; scan.watch(3000, FULL, people);
        scan.guide.confirmWhole(true, [left]); scan.watch(3000, FULL, people); out.push(scan.shots.length);
        scan.guide.reset(); scan.watch(3000, FULL, people); scan.guide.confirmWhole(true, [left, 'top']); scan.watch(3000, FULL, people); out.push(scan.shots.length);
      } return out""") == [0, 1, 0, 1]


def test_what_was_accepted_is_forgotten_with_the_framing(run):
    assert run("""const other = {x: 100, y: 0, wide: 1000}, scan = new Scan(), people = [CUT.left]; scan.watch(1500, FULL, people); scan.confirm(true); scan.watch(250, FULL, people);
      scan.watch(2500, other, people); return [scan.confirm().reason, scan.shots.length]""") == ["clipped", 0]


def test_a_failed_photo_keeps_the_confirmation(run):
    assert run("""const scan = new Scan(), people = [CUT.left]; scan.auto = false; scan.watch(1500, FULL, people); scan.confirm(true); scan.watch(1500, FULL, people);
      scan.guide.missed(); const kept = scan.frame(FULL, people).confirmed; scan.watch(3000, FULL, people); return [kept, scan.shots.length]""") == [True, 2]


@pytest.mark.parametrize("trouble", [
    "[{...FULL, light: .1}, null]", "[{...FULL, glare: .5}, null]", "[{...FULL, blur: 3}, null]", "[{wall: true}, null]",
    "[FULL, [CUT.left]]", "[FULL, [CUT.top]]", "[FULL, [CUT.left, CUT.right]]", "[FULL, [box(0, 0, 1, 1)]]", "[FULL, [CUT.left, CUT.top], true]",
    "[{...FULL, blur: 3}, [CUT.left, CUT.bottom]]"])
def test_a_minute_of_trouble_does_not_lock_the_lecturer(run, trouble):
    codes, longest, blocked, answer, shots = run(f"""const [view, people, zoomed] = {trouble}, scan = new Scan(); scan.watch(60000, view, people, zoomed);
      let longest = 0, from = scan.views[0];
      for (const seen of scan.views) {{ if (seen.cue?.code !== from.cue?.code) from = seen; if (seen.cue && seen.cue.code !== 'confirm') longest = Math.max(longest, seen.time - from.time); }}
      const codes = cues(scan.views), blocked = scan.shots.length; scan.watch(1500, FULL, people); const answer = scan.confirm(true); scan.watch(3500, FULL, people);
      return [codes, longest, blocked, answer.ok, scan.shots.length]""")
    assert longest <= 6500 and blocked == 0 and answer and shots == 1
    assert "confirm" in codes or "true" in trouble  # while zoomed there is nothing to confirm


def test_a_cut_edge_after_the_confirmation_leads_back_to_the_question(run):
    codes, shots, refused, accepted, after, later = run("""const people = [CUT.left], scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(250, {...FULL, blur: 2}, people);
      scan.watch(1000, {...FULL, blur: 2}, people); scan.watch(12000, FULL, people); const shots = scan.shots.length, codes = cues(scan.views), refused = scan.confirm().ok, accepted = scan.confirm(true).ok;
      const seen = scan.watch(6000, FULL, people); return [codes, shots, refused, accepted, scan.shots.length, cues(seen)]""")
    assert shots == 0 and "pan:left" in codes and codes[-1] == "confirm"
    assert not refused and accepted and after == 1 and "pan:left" not in later


# --- guide.js: inspection ---

SWEEP = """const wide = 800, at = x => ({x, y: 400, wide}), go = (scan, from, to, ms) => scan.watch(ms, share => at(from + (to - from) * share), CLASS);
"""


def test_a_slow_sweep_marks_what_was_seen(run):
    start, left, both, mirrored, shots, detail = run(SWEEP + """const sweep = options => { const scan = new Scan(options), out = []; scan.guide.setMode('inspection');
        scan.watch(1500, at(800)); out.push(scan.last.strip); go(scan, 800, 400, 4000); out.push(scan.last.strip); go(scan, 400, 1300, 8000); out.push(scan.last.strip);
        scan.watch(1000, at(1300)); out.push(scan.shots.length, scan.guide.canKeepDetail()); return out; };
      const plain = sweep(), mirrored = sweep({mirrored: true}); return [plain[0], plain[1], plain[2], mirrored[1], plain[3], plain[4]]""")
    assert start == {"left": "unchecked", "center": "observed", "right": "unchecked"}
    assert left == {"left": "observed", "center": "observed", "right": "unchecked"}
    assert set(both.values()) == {"observed"}
    assert mirrored == {"left": "unchecked", "center": "observed", "right": "observed"}
    assert shots == 0 and detail


def test_a_jump_makes_the_strip_uncertain_until_a_person_confirms(run):
    lost, confirmed, wrong = run(SWEEP + """const scan = new Scan(); scan.guide.setMode('inspection'); scan.watch(1500, at(800)); go(scan, 800, 400, 4000);
      scan.guide.confirmSide('center'); scan.watch(1500, at(1600)); const lost = scan.last.strip; scan.guide.confirmSide('left'); scan.watch(500, at(0));
      return [lost, scan.last.strip, scan.guide.confirmSide('back')]""")
    assert lost["left"] == "uncertain" and lost["center"] == "observed" and lost["right"] == "unchecked"
    assert confirmed["left"] == "observed" and wrong is False


# --- memory ---

def test_the_memory_does_not_grow(page, run):
    """A long scan holds a few reduced pictures, never the frames it was given."""
    alive = run("""const real = ScanMeasure.reduce, made = []; let kept = 0;
      const scan = new Scan(), refs = []; ScanMeasure.reduce = (grey, w, h) => { const small = real(grey, w, h); if (small !== grey) refs.push(new WeakRef(small)), made.push(new WeakRef(grey)); return small; };
      scan.watch(1500); scan.confirm(); for (const walk of [0, 1.2, -1.2]) { scan.watch(1500, centred(walk)); scan.confirm(); scan.watch(2000, centred(walk)); } if (scan.last.taken !== 3) return 0; scan.watch(20000); ScanMeasure.reduce = real; scan.views = [];
      window.held = {scan, refs, made}; return refs.length""")
    assert alive > 80
    session = page.context.new_cdp_session(page)
    page.wait_for_timeout(50)  # the references may be released after this task ends
    session.send("HeapProfiler.collectGarbage")
    small, frames = run("return [held.refs, held.made].map(all => all.filter(ref => ref.deref()).length)")
    session.detach()
    assert small <= 6 and frames <= 1
