/* Smart scan, the guide: it sees a few small grey frames a second, says one thing at a time and decides alone when a photo is taken.
   The scan has four stops: the whole class from the middle, one step to the left, one step to the right, and a closer look at the back.
   No DOM, camera, timer or network: the same frames always give the same answers. It returns codes, the page has the words.
   The photo from the middle is the base of the count and the others only help to see who was hidden. How many people are found decides nothing. */

const createScanGuide = (() => {
  // Milliseconds, shares of the picture, or shares of the picture per second. Chosen on drawn frames, not in real classrooms.
  const STOPS = ['middle', 'left', 'right', 'back'], SIDES = ['left', 'right'];
  const WARM_UP = 800, HOLD = 1200, HOLD_FRAMES = 4, SHARPEN_WAIT = 1200, SHARP_ENOUGH = .92, FRAME_GAP = 3000, GRAB_LIMIT = 6000;
  const LOOK_LIMIT = 8000;     // nobody was found for so long: the model misses distant people, so the scan goes on without it
  const CUT_LIMIT = 12000;     // somebody is cut at an edge for so long: there may be no room to go back, so the photo is taken and marked
  const LIGHT_LIMIT = 15000;   // too dark or too bright for so long: this is the light of the room, so the photos are taken and marked
  const STILL = .9;            // rows of desks look alike, so a still picture can fit in two places. One that fits so well where it was did not move
  const LIMITS = {left: 20000, right: 20000, back: 20000}, LAST_CHANCE = 4000;  // a stop that does not work out is skipped by itself. The middle is not: it is the base
  const BACK_AIM = 2500;       // time to point at the last rows after the camera moved closer
  const BACK_BIG = .2, BACK_ENOUGH = 6;  // enough people were found and the smallest is already so tall: a closer look adds nothing
  const STEADY_SPEED = .15, SLOW_SPEED = .4, DRIFT = .06;
  // A photo from the same place: after sliding one over the other the shapes still agree. A step to the side moves near rows more than far ones, so they do not.
  // On a drawn room with depth: turning in place by 5-17% of the picture gave .59 to .92, walking 1 to 1.5 m and aiming back at the middle gave .41 or less,
  // a step of 0.3 m about .6. No real room was measured.
  const SAME_PLACE = .55;
  // Which side of the middle photo the phone is on, from the near rows moving more than the far ones. On the same drawn room a step of 0.6 m gave .1
  // and 1.2 m gave .2. One picture that could not be followed is forgiven when the side was clear
  // (SIDE_CLEAR). Otherwise, and after SIDE_BLIND of them, nobody knows, and then a new view is enough:
  // a second photo from one place does little harm, and a real step that is refused stops the scan.
  const SIDE_SURE = .07, SIDE_NEAR = .12, SIDE_CLEAR = .1, SIDE_BLIND = 3, SIDE_GAP = 700;
  // People boxes. A sign has to be seen for SIGN_MS of fresh detections before it counts, and be gone as long before it stops.
  const SCORE = .35, SIGN_MS = 700, SIGN_STEP = 600, PEOPLE_FRESH = 3000, EDGE = .015, HEAD_TOP = .8, SWING_MS = 6000;
  const CLOSE_ONE = .35, CLOSE_FEW = .55;
  // Cues: how long a reason lasts before it is said, and the least time on the screen, so that it can be read.
  const CUE_GAP = 500, CUE_SHOW = 1500, CUE_WAIT = {steady: 900, slower: 400, focus: 900, hold: 0, step: 0, aim_back: 0, walk_back: 0, look: 0}, CUE_WAIT_DEFAULT = 500;
  const CUE_YIELDS = ['hold', 'look', 'steady'];  // they describe this moment, so they leave with it
  const PROBLEM_CUES = {dark: 'more_light', bright: 'less_light', plain: 'texture', blur: 'focus'};
  const EDGES = ['left', 'right', 'top', 'bottom'], SIGNS = [...EDGES, 'close'];

  return function createScanGuide({mirrored = false, now = () => performance.now()} = {}) {
    let plan, at, stopAt, taken, smallest, cutFor, lightFor, zoomable;
    let time, frame, startedAt, motion, aside, good, readyAt, grabbing, retryAt, signs, peopleAt, peopleSeen, cue, cues;

    function reset() {
      plan = Object.fromEntries(STOPS.map(stop => [stop, 'todo']));
      taken = []; smallest = null; lightFor = 0; time = null; at = 0; zoomable = false;
      resume();
    }

    // Nothing seen before is comparable any more, but the photos and the plan stay.
    function resume() {
      frame = null; startedAt = null; stopAt = null; grabbing = null; retryAt = 0; good = null; readyAt = null; cutFor = 0;
      aside = {by: 0, blind: SIDE_BLIND};
      cue = null; cues = {};
      motion = {speed: null, dx: 0, dy: 0};
      forgetPeople();
    }
    function forgetPeople() { signs = {}; peopleAt = null; peopleSeen = false; }

    /* input: {time, luma, w, h, people, detecting, zoomed, zoomable}
       people = boxes of a new detection or null. detecting = answers may still come. zoomable = the camera can move closer by itself.
       paused = the last photo is still on the screen: the way is followed, but nothing is taken or skipped. */
    function see(input) {
      const moment = input.time ?? now(), {w, h} = input;
      const gap = frame ? moment - time : 0;
      if (frame && (frame.w !== w || frame.h !== h)) { frame = null; startedAt = moment; good = null; forgetPeople(); }  // turned
      if (frame && frame.zoomed !== Boolean(input.zoomed)) { frame = null; good = null; forgetPeople(); stopAt = moment; }  // another picture altogether
      if (gap < 0 || gap > FRAME_GAP) { frame = null; good = null; cue = null; stopAt = moment; }  // nobody was looking
      time = moment; zoomable = Boolean(input.zoomable);
      startedAt ??= time; stopAt ??= time;
      const stats = ScanMeasure.stats(input.luma, w, h), problem = ScanMeasure.problem(stats);
      const next = {w, h, shapes: ScanMeasure.reduce(input.luma, w, h), zoomed: Boolean(input.zoomed), problem, sharpness: stats.sharpness};
      move(next, gap);
      if (!frame || gap > SIDE_GAP || taken[0]?.w !== w || taken[0].h !== h) aside.blind = SIDE_BLIND; else if (SIDES.includes(current())) follow(next);
      frame = next;
      watchPeople(input.people);
      if (grabbing && time - grabbing.since > GRAB_LIMIT) missed();
      const warm = time - startedAt >= WARM_UP;
      if (current() === 'middle') lightFor = ['dark', 'bright'].includes(problem) ? lightFor + Math.min(gap, FRAME_GAP) : lightFor;
      settle(warm);
      if (input.paused) { stopAt = time; readyAt = null; }

      cutFor = blocked() ? cutFor + Math.min(gap, FRAME_GAP) : Math.max(0, cutFor - gap);
      let seen = judge(input.detecting);
      if (input.paused) seen.capture = false;
      if (seen.capture) grabbing = {since: time, w, h, shapes: frame.shapes, marks: [...(seen.stop === 'middle' ? marks() : []), ...(tolerated() ? [frame.problem] : [])]};
      else if (!grabbing && seen.age > (LIMITS[seen.stop] ?? Infinity) + (seen.held ? LAST_CHANCE : 0)) { skip(); seen = judge(input.detecting); }
      const {stop, held, capture} = seen;
      say(!stop || !warm ? null : reasons(seen), gap);
      return {stop, plan: {...plan}, cue: cue && {code: cue.code, direction: cue.direction}, capture, progress: grabbing ? 1 : Math.min(1, held / HOLD),
        quality: {ok: !problem, problem}, clipped: clipped(), closer: stop === 'back' && zoomable, taken: taken.length, done: !stop};
    }

    // What is still missing for a photo at this stop.
    function judge(detecting) {
      const stop = current(), age = time - stopAt, side = SIDES.includes(stop), repeated = isTaken();
      const found = peopleSeen || !detecting || age > LOOK_LIMIT;
      const cut = stop !== 'back' && blocked() && (stop !== 'middle' || cutFor < CUT_LIMIT);
      const turned = side && taken.some(photo => photo.w !== frame.w || photo.h !== frame.h);  // the phone itself: such pictures cannot be compared
      const elsewhere = side && !turned && (knowsSide() ? !onSide(stop) : repeated);  // at the place of an earlier photo, on the way, or on the other side
      const aimed = stop !== 'back' || (frame.zoomed || !zoomable && !repeated) && age >= BACK_AIM;
      const ready = found && !cut && aimed && !elsewhere && !turned;  // everything but the moment itself
      if (!ready) readyAt = null; else readyAt ??= time;
      const held = good && ready ? time - Math.max(good.since, readyAt) : 0;
      const capture = Boolean(stop) && held >= HOLD && good.frames >= HOLD_FRAMES && !grabbing && time >= retryAt
        && (frame.sharpness >= good.best * SHARP_ENOUGH || held >= HOLD + SHARPEN_WAIT);
      return {stop, age, side, found, cut, aimed, elsewhere, turned, ready, held, capture};
    }

    // --- The plan ---
    const current = () => STOPS[at] ?? null;

    function advance(result) {
      plan[current()] = result;
      at++;
      if (current() === 'back' && smallest >= BACK_BIG) { plan.back = 'skipped'; at++; }
      stopAt = time; good = null; readyAt = null; cue = null; cues = {}; cutFor = 0;
    }

    // The person, or the time, gives up on this stop. The photo from the middle cannot be left out.
    function skip() {
      if (!current() || current() === 'middle') return false;
      grabbing = null;
      advance('skipped');
      return true;
    }

    function took() {
      if (!grabbing) return null;
      const {w, h, shapes, marks} = grabbing, stop = current();
      taken.push({w, h, shapes, zoomed: frame.zoomed});
      grabbing = null;
      if (stop === 'middle') aside = {by: 0, blind: 0};
      advance('done');
      return {stop, marks};
    }

    function missed() { grabbing = null; good = null; retryAt = time + WARM_UP; }

    // --- Movement ---
    const compare = (a, b) => a.w === b.w && a.h === b.h ? ScanMeasure.shift(a.shapes, b.shapes, a.w, a.h) : {reliable: false, dx: 0, dy: 0, score: 0};

    const unmoved = (a, b) => a.w === b.w && a.h === b.h && ScanMeasure.similarity(a.shapes, b.shapes, a.w, a.h) >= STILL;

    const isTaken = () => taken.some(photo => {
      if (photo.zoomed !== frame.zoomed) return false;
      if (unmoved(photo, frame)) return true;
      const match = compare(photo, frame);
      return match.reliable && match.score >= SAME_PLACE;
    });

    // How far to the side of the middle photo. Near that photo it is read directly, so small mistakes of the way do not add up.
    function follow(next) {
      const by = ScanMeasure.parallax(frame.shapes, next.shapes, next.w, next.h), home = ScanMeasure.parallax(taken[0].shapes, next.shapes, next.w, next.h);
      if (unmoved(taken[0], next)) aside = {by: 0, blind: 0};
      else if (home !== null && Math.abs(home) < SIDE_NEAR) aside = {by: home, blind: 0};
      else if (by === null) aside.blind++; else aside.by += by;
    }
    // Turning in place moves near and far alike, so it is no step.
    const knowsSide = () => !aside.blind || aside.blind < SIDE_BLIND && Math.abs(aside.by) >= SIDE_CLEAR;
    const onSide = stop => aside.by * (physical(stop) === 'right' ? 1 : -1) >= SIDE_SURE;

    function move(next, gap) {
      if (!frame) { motion = {speed: null, dx: 0, dy: 0}; return; }
      const step = compare(frame, next);
      if (!step.reliable && unmoved(frame, next)) { motion = {speed: 0, dx: 0, dy: 0}; return; }
      motion = {dx: step.dx, dy: step.dy, speed: step.reliable ? Math.hypot(step.dx, step.dy) * 1000 / Math.max(gap, 50) : Infinity};
    }

    // A good moment: sharp, well lit and still. It starts again after any trouble, so the camera has time to focus.
    function settle(warm) {
      if (!warm || frame.problem && !tolerated() || motion.speed === null || motion.speed > STEADY_SPEED) { good = null; return; }
      if (!good) { good = {since: time, frames: 1, dx: 0, dy: 0, best: frame.sharpness}; return; }
      good.frames++; good.dx += motion.dx; good.dy += motion.dy; good.best = Math.max(good.best, frame.sharpness);
      if (Math.hypot(good.dx, good.dy) > DRIFT) good = {since: time, frames: 1, dx: 0, dy: 0, best: frame.sharpness};  // a slow pan is not still
    }

    // --- People: where they are cut, whether they are very near and how small the last ones are. Never how many there are. ---
    function watchPeople(people) {
      if (peopleAt !== null && time - peopleAt > PEOPLE_FRESH) forgetPeople();  // too old to say anything
      if (!people) return;
      const passed = peopleAt === null ? 0 : Math.min(time - peopleAt, SIGN_STEP);
      peopleAt = time;
      const boxes = people.filter(box => !(box.score < SCORE));
      peopleSeen = boxes.length > 0;
      const areas = boxes.map(box => box.w * box.h).sort((a, b) => b - a);
      if (current() === 'middle' && boxes.length) smallest = boxes.length < BACK_ENOUGH ? 0 : Math.min(...boxes.map(box => box.h));
      const seen = {
        left: boxes.some(box => box.x <= EDGE), right: boxes.some(box => box.x + box.w >= 1 - EDGE), top: boxes.some(box => box.y <= EDGE),
        bottom: boxes.some(box => box.y + box.h >= 1 - EDGE && box.y >= HEAD_TOP),  // desks cut the first row anyway, a bare head is a missing row
        close: areas[0] >= CLOSE_ONE || areas.slice(0, 3).reduce((sum, area) => sum + area, 0) >= CLOSE_FEW
      };
      for (const name in seen) {
        const sign = signs[name] ??= {level: 0, on: false, last: -Infinity};
        sign.level = Math.max(0, Math.min(SIGN_MS, sign.level + (seen[name] ? passed : -passed)));
        if (sign.level === SIGN_MS) sign.on = true; else if (sign.level === 0) sign.on = false;
        if (sign.on) sign.last = time;
      }
    }

    const on = name => Boolean(signs[name]?.on), blocked = () => SIGNS.some(on);
    // Every left and right that leaves the guide is the side of the person who holds the device.
    const physical = side => mirrored && side === 'left' ? 'right' : mirrored && side === 'right' ? 'left' : side;
    const clipped = () => Object.fromEntries(EDGES.map(edge => [edge, on(physical(edge))]));
    const marks = () => [...EDGES.filter(edge => clipped()[edge]), ...(on('close') ? ['close'] : [])];  // what the review says about a photo that had to be taken

    // --- What to say ---
    // Everything there is a reason for now, the most important first. There is always at least one, so the screen never leaves the lecturer guessing.
    const tolerated = () => lightFor >= LIGHT_LIMIT && ['dark', 'bright'].includes(frame.problem);

    function reasons({stop, side, found, cut, aimed, ready, elsewhere, turned}) {
      const list = [], add = (code, direction = null) => list.push({code, direction, id: direction ? `${code}:${direction}` : code});
      const fast = motion.speed > SLOW_SPEED && frame.problem !== 'plain' && frame.problem !== 'dark';
      if (fast && !side) add('slower');
      if (frame.problem && !tolerated() && !(fast && frame.problem === 'blur')) add(PROBLEM_CUES[frame.problem]);
      if (turned) add('rotate');
      else if (elsewhere || side && fast) add('step', stop);  // still on the way
      if (cut) {
        const recent = edge => signs[edge] && time - signs[edge].last < SWING_MS;
        const opposite = (a, b) => (on(a) || on(b)) && recent(a) && recent(b);  // also when one replaces the other: they will not fit from here
        if (on('close') || opposite('left', 'right') || opposite('top', 'bottom')) add('fit');
        else if (on('left') || on('right')) add('pan', physical(on('left') ? 'left' : 'right'));
        else if (on('top') || on('bottom')) add('tilt', on('top') ? 'up' : 'down');
      }
      if (stop === 'back' && !aimed) add(zoomable ? 'aim_back' : 'walk_back');
      if (ready && (good || grabbing)) add('hold');
      if (!found) add('look');
      add('steady');
      return list;
    }

    function say(list, gap) {
      if (!list) { cue = null; return; }
      for (const {id} of list) {
        const known = cues[id];
        if (!known || time - known.seen > Math.max(gap, CUE_GAP)) cues[id] = {since: time};
        cues[id].seen = time;
      }
      const ready = list.find(({id, code}) => time - cues[id].since >= (CUE_WAIT[code] ?? CUE_WAIT_DEFAULT)) ?? (cue ? null : list[0]);
      if (!ready || ready.id === cue?.id) return;
      if (cue && !CUE_YIELDS.includes(cue.code) && ready.code !== 'hold') {  // the green moment and the words come together
        // A cue stays long enough to be read, and then gives way to a more important one or when its reason has really gone.
        const placeOf = one => list.findIndex(other => other.id === one.id), gone = placeOf(cue) < 0 && time - cues[cue.id].seen > CUE_GAP;
        if (time - cue.since < CUE_SHOW || !gone && (placeOf(cue) < 0 || placeOf(cue) < placeOf(ready))) return;
      }
      cue = {...ready, since: time};
    }

    reset();
    return {see, reset, interrupted: resume, skip, took, missed};
  };
})();
