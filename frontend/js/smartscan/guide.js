/* The guide of the class photo: it sees a few small grey frames a second, says the one thing that is wrong, and decides when the photo is good.
   One photo of the whole class. The frame on the screen is red while something is wrong and green when the picture is approved, and then the photo is taken.
   No DOM, camera, timer or network: the same frames always give the same answers. It returns codes, the page has the words.
   How many people are found decides nothing. */

const createScanGuide = (() => {
  // Milliseconds, shares of the picture, or shares of the picture per second. Chosen on drawn frames, not in real classrooms.
  const WARM_UP = 800, HOLD = 1200, HOLD_FRAMES = 4, SHARPEN_WAIT = 1200, SHARP_ENOUGH = .92, FRAME_GAP = 3000, GRAB_LIMIT = 6000;
  const LOOK_LIMIT = 8000;     // nobody was found for so long: the model misses distant people, so the scan goes on without it
  const CUT_LIMIT = 12000;     // somebody is cut at an edge for so long: there may be no room to go back, so the photo is taken and marked
  const LIGHT_LIMIT = 15000;   // too dark or too bright for so long: this is the light of the room, so the photo is taken and marked
  const STILL = .9;            // rows of desks look alike, so a still picture can fit in two places. One that fits so well where it was did not move
  const STEADY_SPEED = .15, SLOW_SPEED = .4, DRIFT = .06;
  // People boxes. A sign has to be seen for SIGN_MS of fresh detections before it counts, and be gone as long before it stops.
  const SCORE = .35, SIGN_MS = 700, SIGN_STEP = 600, PEOPLE_FRESH = 3000, EDGE = .015, HEAD_TOP = .8, SWING_MS = 6000;
  const CLOSE_ONE = .35, CLOSE_FEW = .55;
  // Cues: how long a reason lasts before it is said, and the least time on the screen, so that it can be read.
  const CUE_GAP = 500, CUE_SHOW = 1500, CUE_WAIT = {steady: 900, slower: 400, focus: 900, hold: 0, look: 0}, CUE_WAIT_DEFAULT = 500;
  const CUE_YIELDS = ['hold', 'look', 'steady'];  // they describe this moment, so they leave with it
  const PROBLEM_CUES = {dark: 'more_light', bright: 'less_light', plain: 'texture', blur: 'focus'};
  const EDGES = ['left', 'right', 'top', 'bottom'], SIGNS = [...EDGES, 'close'];

  return function createScanGuide({mirrored = false, now = () => performance.now()} = {}) {
    let done, forced, cutFor, lightFor;
    let time, frame, startedAt, motion, good, readyAt, grabbing, retryAt, signs, peopleAt, peopleSeen, cue, cues;

    function reset() { done = false; lightFor = 0; time = null; resume(); }

    // Nothing seen before is comparable any more.
    function resume() {
      frame = null; startedAt = null; grabbing = null; retryAt = 0; good = null; readyAt = null; cutFor = 0; forced = false;
      cue = null; cues = {};
      motion = {speed: null, dx: 0, dy: 0};
      forgetPeople();
    }
    function forgetPeople() { signs = {}; peopleAt = null; peopleSeen = false; }

    /* input: {time, luma, w, h, people, detecting}
       people = boxes of a new detection or null. detecting = answers may still come. */
    function see(input) {
      const moment = input.time ?? now(), {w, h} = input;
      const gap = frame ? moment - time : 0;
      if (frame && (frame.w !== w || frame.h !== h)) { frame = null; startedAt = moment; good = null; forgetPeople(); }  // turned
      if (gap < 0 || gap > FRAME_GAP) { frame = null; good = null; cue = null; startedAt = moment; }  // nobody was looking
      time = moment;
      startedAt ??= time;
      const stats = ScanMeasure.stats(input.luma, w, h), problem = ScanMeasure.problem(stats);
      const next = {w, h, shapes: ScanMeasure.reduce(input.luma, w, h), problem, sharpness: stats.sharpness};
      move(next, gap);
      frame = next;
      watchPeople(input.people);
      if (grabbing && time - grabbing.since > GRAB_LIMIT) missed();
      const warm = time - startedAt >= WARM_UP;
      lightFor = ['dark', 'bright'].includes(problem) ? lightFor + Math.min(gap, FRAME_GAP) : lightFor;
      settle(warm);
      cutFor = blocked() ? cutFor + Math.min(gap, FRAME_GAP) : Math.max(0, cutFor - gap);

      const seen = judge(input.detecting);
      if (seen.capture) grabbing = {since: time, marks: [...marks(), ...(['dark', 'bright'].includes(problem) ? [problem] : [])]};
      say(done || !warm ? null : reasons(seen), gap);
      return {cue: cue && {code: cue.code, direction: cue.direction}, capture: seen.capture, forced, progress: grabbing ? 1 : Math.min(1, seen.held / HOLD),
        quality: {ok: !problem, problem}, clipped: clipped(), done};
    }

    // What is still missing for the photo.
    function judge(detecting) {
      const found = peopleSeen || !detecting || time - startedAt > LOOK_LIMIT;
      const cut = blocked() && cutFor < CUT_LIMIT;
      const ready = found && !cut;  // everything but the moment itself
      if (!ready) readyAt = null; else readyAt ??= time;
      const held = good && ready ? time - Math.max(good.since, readyAt) : 0;
      const approved = held >= HOLD && good.frames >= HOLD_FRAMES && time >= retryAt
        && (frame.sharpness >= good.best * SHARP_ENOUGH || held >= HOLD + SHARPEN_WAIT);
      return {found, cut, ready, held, capture: !done && !grabbing && (forced || approved)};
    }

    // The lecturer decides that this picture is good enough. The review still says what was wrong with it.
    function force() { forced = true; }

    function took() {
      if (!grabbing) return null;
      const {marks} = grabbing;
      grabbing = null; done = true;
      return {marks};
    }

    function missed() { grabbing = null; good = null; forced = false; retryAt = time + WARM_UP; }

    // --- Movement ---
    const compare = (a, b) => a.w === b.w && a.h === b.h ? ScanMeasure.shift(a.shapes, b.shapes, a.w, a.h) : {reliable: false, dx: 0, dy: 0, score: 0};
    const unmoved = (a, b) => a.w === b.w && a.h === b.h && ScanMeasure.similarity(a.shapes, b.shapes, a.w, a.h) >= STILL;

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

    // --- People: where they are cut, and whether they are very near. Never how many there are. ---
    function watchPeople(people) {
      if (peopleAt !== null && time - peopleAt > PEOPLE_FRESH) forgetPeople();  // too old to say anything
      if (!people) return;
      const passed = peopleAt === null ? 0 : Math.min(time - peopleAt, SIGN_STEP);
      peopleAt = time;
      const boxes = people.filter(box => !(box.score < SCORE));
      peopleSeen = boxes.length > 0;
      const areas = boxes.map(box => box.w * box.h).sort((a, b) => b - a);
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

    function reasons({found, cut, ready}) {
      const list = [], add = (code, direction = null) => list.push({code, direction, id: direction ? `${code}:${direction}` : code});
      const fast = motion.speed > SLOW_SPEED && frame.problem !== 'plain' && frame.problem !== 'dark';
      if (fast) add('slower');
      if (frame.problem && !tolerated() && !(fast && frame.problem === 'blur')) add(PROBLEM_CUES[frame.problem]);
      if (cut) {
        const recent = edge => signs[edge] && time - signs[edge].last < SWING_MS;
        const opposite = (a, b) => (on(a) || on(b)) && recent(a) && recent(b);  // also when one replaces the other: they will not fit from here
        if (on('close') || opposite('left', 'right') || opposite('top', 'bottom')) add('fit');
        else if (on('left') || on('right')) add('pan', physical(on('left') ? 'left' : 'right'));
        else if (on('top') || on('bottom')) add('tilt', on('top') ? 'up' : 'down');
      }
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
    return {see, reset, interrupted: resume, force, took, missed};
  };
})();
