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

const FULL = {x: 400, y: 300, wide: 1600};          // the whole class in this story
const box = (x, y, w, h, score = .8) => ({x, y, w, h, score});
const CLASS = [box(.2, .4, .08, .2), box(.45, .4, .08, .2), box(.7, .45, .08, .2)];
const CUT = {left: box(0, .4, .08, .2), right: box(.93, .4, .07, .2), top: box(.4, 0, .1, .2), bottom: box(.4, .9, .1, .1)};

// One lecturer with a phone, four frames a second. `view` and `people` may be functions of the share of the time that has passed.
class Scan {
  constructor(options) { this.guide = createScanGuide(options); this.time = 1000; this.tick = 1; this.shots = []; this.views = []; this.auto = true; }
  frame(view = FULL, people = null, zoomed = false) {
    const seen = this.last = this.guide.see({time: this.time, ...picture({...view, tick: ++this.tick}), people, zoomed});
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


# --- guide.js: when a photo is taken ---

def test_nothing_before_the_lecturer_confirms_then_one_photo(run):
    before, answer, shots, wait, view = run("""const scan = new Scan(); scan.watch(8000, FULL, CLASS);
      const before = [scan.shots.length, cues(scan.views)], answer = scan.confirm(), at = scan.time; scan.watch(3000, FULL, CLASS);
      return [before, answer, scan.shots.length, scan.shots[0]?.time - at, scan.last]""")
    assert before == [0, ["confirm"]] and answer["ok"]
    assert shots == 1 and 600 <= wait <= 1500
    assert view["confirmed"] and view["stable"] and view["taken"] == 1 and view["quality"] == {"ok": True, "problem": None}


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


def test_a_small_step_is_a_second_photo_and_the_same_view_is_not(run):
    still, codes, shots, view = run("""const scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(7000);
      const still = scan.shots.length, codes = cues(scan.views);
      scan.watch(1000, share => ({...FULL, x: 400 + 130 * share})); scan.watch(2500, {...FULL, x: 530});
      return [still, codes, scan.shots.length, scan.last]""")
    assert still == 1 and codes.count("step") == 1
    assert shots == 2 and view["confirmed"] and view["done"] is None


def test_three_photos_are_the_most_and_forgetting_one_frees_its_place(run):
    assert run("""const scan = new Scan(), stay = x => { scan.watch(750, {...FULL, x: x - 60}); scan.watch(2250, {...FULL, x}); };
      scan.watch(1500); scan.confirm();
      const out = [];
      for (const x of [400, 520, 280, 640]) { stay(x); out.push([scan.shots.length, scan.last.done]); }
      out.push(scan.guide.forget(7), scan.guide.forget(1));
      stay(400); out.push([scan.shots.length, scan.last.taken]);
      stay(520); out.push([scan.shots.length, scan.last.taken, scan.last.done]);
      return out""") == [[1, None], [2, None], [3, "full"], [3, "full"], False, True, [3, 2], [4, 3, "full"]]


def test_one_photo_and_nothing_new_is_enough(run):
    taken, first = run("""const scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(14000);
      return [scan.shots.length, scan.views.find(view => view.done).time - scan.shots[0].time]""")
    assert taken == 1 and 9000 <= first <= 10000


def test_a_failed_photo_is_tried_again(run):
    assert run("""const scan = new Scan(); scan.auto = false; scan.watch(1500); scan.confirm(); scan.watch(2000);
      const once = scan.shots.length; scan.guide.missed(); scan.watch(3000);
      return [once, scan.shots.length, scan.last.taken, scan.guide.took(), scan.guide.took(), scan.frame().taken]""") == [1, 2, 0, True, False, 1]


def test_the_number_of_people_does_not_choose_the_photo(run):
    few, many, none = run("""const crowd = Array.from({length: 40}, (_, i) => box(.05 + i % 10 * .09, .2 + (i / 10 | 0) * .15, .06, .1));
      return [CLASS, crowd, null].map(people => { const scan = new Scan(); scan.watch(1500, FULL, people); scan.confirm();
        scan.watch(2500, FULL, people); scan.watch(2500, {...FULL, x: 530}, people); return scan.shots.map(shot => [shot.time, shot.view.x]); })""")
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


@pytest.mark.parametrize("moved, kept", [(.05, True), (.15, True), (-.15, True), (.22, False), (-.22, False), (.4, False)])
def test_how_far_a_confirmation_reaches(run, moved, kept):
    assert run("""const wide = 1000, at = x => ({x, y: 400, wide}), scan = new Scan(); scan.watch(1500, at(700)); scan.confirm();
      scan.watch(750, share => at(700 + value * wide * share)); scan.watch(3000, at(700 + value * wide));
      return [scan.last.confirmed, scan.shots.length === 1]""", moved) == [kept, kept]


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
        scan.guide.setMode('overview'); scan.watch(3000);
      }
      return [scan.shots.length, scan.last.confirmed]""") == [1, True]


def test_coming_back_restores_the_confirmation_only_for_the_same_view(run):
    assert run("""const other = {x: 100, y: 0, wide: 1000}, scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(500);
      const out = []; scan.watch(3000, other); out.push(scan.last.confirmed, scan.shots.length); scan.watch(3000); out.push(scan.last.confirmed, scan.shots.length);
      scan.guide.setMode('inspection'); scan.watch(2000); scan.guide.setMode('overview'); scan.watch(3000, other); out.push(scan.last.confirmed);
      scan.confirm(); scan.watch(2500, other); out.push(scan.last.confirmed, scan.shots.length); return out""") == [False, 0, True, 1, False, True, 2]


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
      scan.watch(3000, tall); const out = [scan.last.confirmed, scan.shots.length]; scan.watch(3000); return [...out, scan.last.confirmed, scan.shots.length]""") == [False, 0, True, 1]


def test_an_interruption_keeps_the_photos_and_asks_again(run):
    assert run("""const scan = new Scan(); scan.watch(1500); scan.confirm(); scan.watch(2500); scan.guide.interrupted(); scan.time += 60000;
      const first = scan.frame(); scan.watch(3000); const out = [first.done, scan.last.confirmed, scan.last.taken, scan.last.cue.code];
      scan.confirm(); scan.watch(3000); out.push(scan.shots.length); scan.watch(2500, {...FULL, x: 530}); out.push(scan.shots.length);
      scan.guide.reset(); out.push(scan.frame().taken); return out""") == [None, False, 1, "confirm", 1, 2, 0]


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
    codes, shots = run("""const far = [0, 1, 2, 3].map(i => box(.2 + i * .1, .3, .03, .05)), pile = [0, 1, 2, 3].map(i => box(.4 + i * .01, .5, .1, .2));
      const scan = new Scan(); scan.watch(30000, FULL, [...far, ...pile]); scan.confirm(); scan.watch(2500, FULL, [...far, ...pile]); scan.watch(8000, FULL, [...far, ...pile]);
      return [cues(scan.views), scan.shots.length]""")
    assert codes.count("zoom_back_rows") == 1 and codes.count("other_angle") == 1 and shots == 1


@pytest.mark.parametrize("trouble", [
    "[{...FULL, light: .1}, null]", "[{...FULL, glare: .5}, null]", "[{...FULL, blur: 3}, null]", "[{wall: true}, null]",
    "[FULL, [CUT.left]]", "[FULL, [CUT.top]]", "[FULL, [CUT.left, CUT.right]]", "[FULL, [box(0, 0, 1, 1)]]", "[FULL, [CUT.left, CUT.top], true]",
    "[{...FULL, blur: 3}, [CUT.left, CUT.bottom]]"])
def test_a_minute_of_trouble_does_not_lock_the_lecturer(run, trouble):
    codes, longest, blocked, answer, shots = run(f"""const [view, people, zoomed] = {trouble}, scan = new Scan(); scan.watch(60000, view, people, zoomed);
      let longest = 0, from = scan.views[0];
      for (const seen of scan.views) {{ if (seen.cue?.code !== from.cue?.code) from = seen; if (seen.cue && seen.cue.code !== 'confirm') longest = Math.max(longest, seen.time - from.time); }}
      const codes = cues(scan.views), blocked = scan.shots.length; scan.watch(500, FULL, people); const answer = scan.confirm(true); scan.watch(3500, FULL, people);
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
      scan.watch(1500); scan.confirm(); for (const x of [400, 520, 280]) scan.watch(2500, {...FULL, x}); scan.watch(20000); ScanMeasure.reduce = real; scan.views = [];
      window.held = {scan, refs, made}; return refs.length""")
    assert alive > 80
    session = page.context.new_cdp_session(page)
    page.wait_for_timeout(50)  # the references may be released after this task ends
    session.send("HeapProfiler.collectGarbage")
    small, frames = run("return [held.refs, held.made].map(all => all.filter(ref => ref.deref()).length)")
    session.detach()
    assert small <= 6 and frames <= 1
