/* Smart scan, the guide: it sees a few small grey frames a second and says one thing at a time, and when a photo may be taken.
   No DOM, camera, timer or network: the same frames always give the same answers. It returns codes, the page has the words.
   Every photo has to show the same whole class, and only the lecturer can say that it does: each photo needs its own
   confirmWhole(), and moving away from the confirmed view, zooming or inspecting suspends it. The number of people never decides anything here. */

const createScanGuide = (() => {
  // Milliseconds, shares of the picture, or shares of the picture per second. Chosen on synthetic frames, not in real classrooms.
  const MAX_PHOTOS = 3;
  const WARM_UP = 800, HOLD = 700, HOLD_FRAMES = 3, SHARPEN_WAIT = 1200, SHARP_ENOUGH = .92, FRAME_GAP = 1500, GRAB_LIMIT = 6000;
  const ENOUGH_MS = 9000, ENOUGH_EXTRA = 3000;
  const STEADY_SPEED = .15, SLOW_SPEED = .4, ABRUPT_SPEED = 1.5, DRIFT = .06;
  const NEAR = .06, NEAR_JUMP = .12, SURE_MATCH = .75, LOST_MS = 500;  // still the confirmed view
  // A photo from the same place: after sliding one over the other the shapes still agree. A step to the side moves near rows more than far ones, so they do not.
  // On a drawn room with depth: turning in place by 5-17% of the picture gave .59 to .92, walking 1 to 1.5 m and aiming back at the middle gave .41 or less,
  // a step of 0.3 m about .6. No real room was measured. Once confirmed, a view is dropped only when it is clearly the same (SURELY_SAME).
  const SAME_PLACE = .55, SURELY_SAME = .65;
  const KEY_OVERLAP = .7, SIDE = .35;                                                   // inspection
  // People boxes. A sign has to be seen for SIGN_MS of fresh detections before it counts, and be gone as long before it stops.
  const SCORE = .35, SIGN_MS = 700, SIGN_STEP = 600, PEOPLE_FRESH = 3000, EDGE = .015, HEAD_TOP = .8, SWING_MS = 6000;
  const CLOSE_ONE = .35, CLOSE_FEW = .55, COVERED = .6, COVERED_COUNT = 3;
  // Cues: how long a reason lasts before it is said, the least and the longest time on screen, and the silence after that.
  const CUE_GAP = 500, CUE_SHOW = 1500, CUE_LIMIT = 6000, CUE_REST = 25000, CUE_FORGET = 3000;
  const CUE_WAIT = {steady: 1200, slower: 400, focus: 900, confirm: 600, hold: 0, step: 500};
  const CUE_WAIT_DEFAULT = 500;
  const CUE_ONCE = ['step', 'zoom_back_rows', 'other_angle'];
  const CUE_YIELDS = ['confirm', 'hold', 'step'];     // they describe this moment, so they leave with it
  const CUE_ENDLESS = ['confirm', 'hold'];            // the first is the way out of every problem, the second lasts a second
  const PROBLEM_CUES = {dark: 'more_light', bright: 'less_light', plain: 'texture', blur: 'focus'};
  const EDGES = ['left', 'right', 'top', 'bottom'], SIGNS = [...EDGES, 'close'];

  return function createScanGuide({mirrored = false, now = () => performance.now()} = {}) {
    let mode, taken, aside, confirmed, accepted, forced, strip, sides, time, frame, startedAt, viewsSince;
    let motion, good, grabbing, retryAt, signs, peopleAt, cue, cues, key;

    function reset() {
      mode = 'overview'; taken = []; aside = null; sides = {};
      strip = {left: 'unchecked', center: 'unchecked', right: 'unchecked'};
      time = null; cues = {};
      resume();
    }

    // Nothing seen before is comparable any more, but the photos stay.
    function resume() {
      dropConfirmed(); forgetPeople(); frame = null; startedAt = null; grabbing = null; retryAt = 0; cue = null; key = null;
      motion = {speed: null, dx: 0, dy: 0}; good = null; viewsSince = null;
      for (const name in cues) if (!CUE_ONCE.includes(name)) delete cues[name];
    }

    function dropConfirmed() { confirmed = null; accepted = {}; forced = 0; }
    function forgetPeople() { signs = {}; peopleAt = null; }

    function interrupted() {
      resume();
      if (mode === 'inspection') lose();
    }

    function see(input) {
      const at = input.time ?? now(), {w, h} = input;
      const gap = frame ? at - time : 0;
      if (frame && (frame.w !== w || frame.h !== h)) { frame = null; startedAt = at; good = null; forgetPeople(); if (key) lose(); }  // turned
      if (frame && frame.zoomed !== Boolean(input.zoomed)) forgetPeople();  // a zoomed picture cuts people that the wide one does not
      if (gap < 0 || gap > FRAME_GAP) { frame = null; good = null; cue = null; viewsSince = at; }  // nobody was looking
      time = at;
      startedAt ??= at; viewsSince ??= at;
      const stats = ScanMeasure.stats(input.luma, w, h), problem = ScanMeasure.problem(stats);
      const next = {w, h, shapes: ScanMeasure.reduce(input.luma, w, h), zoomed: Boolean(input.zoomed), problem, sharpness: stats.sharpness};
      move(next, gap);
      frame = next;
      watchPeople(input.people);
      const warm = time - startedAt >= WARM_UP;
      if (grabbing && time - grabbing.since > GRAB_LIMIT) missed();
      if (mode === 'inspection') inspect(); else follow();
      settle(warm);

      const stable = Boolean(good) && good.frames >= HOLD_FRAMES && time - good.since >= HOLD;
      if (confirmed && stable && !grabbing && isWhole() && isTaken(SURELY_SAME)) dropConfirmed();  // the confirmation came on a smeared frame
      const whole = isWhole(), fresh = Boolean(good) && (whole || (!confirmed && !isTaken()));
      const done = finished(fresh);
      const capture = whole && confirmed.near && stable && !done && !grabbing && time >= retryAt && !blocked()
        && (frame.sharpness >= good.best * SHARP_ENOUGH || time - good.since >= HOLD + SHARPEN_WAIT);
      if (capture) grabbing = {since: time, w, h, shapes: frame.shapes};
      say(done || !warm ? null : reasons(whole, fresh), gap);
      return {mode, cue: cue && {code: cue.code, direction: cue.direction}, stable, confirmed: whole, capture, strip: {...strip},
        quality: {ok: !problem, problem}, clipped: clipped(), taken: taken.length, done};
    }

    // --- Movement ---
    const compare = (a, b, reach) => a.w === b.w && a.h === b.h ? ScanMeasure.shift(a.shapes, b.shapes, a.w, a.h, reach) : {reliable: false, dx: 0, dy: 0, score: 0};

    function move(next, gap) {
      if (!frame) { motion = {speed: null, dx: 0, dy: 0}; return; }
      const step = compare(frame, next);
      motion = {dx: step.dx, dy: step.dy, speed: step.reliable ? Math.hypot(step.dx, step.dy) * 1000 / Math.max(gap, 50) : Infinity};
    }

    // A good moment: sharp, well lit and still. It starts again after any trouble, so the camera has time to focus.
    function settle(warm) {
      if (!warm || frame.problem || motion.speed === null || motion.speed > STEADY_SPEED) { good = null; return; }
      if (!good) { good = {since: time, frames: 1, dx: 0, dy: 0, best: frame.sharpness}; return; }
      good.frames++; good.dx += motion.dx; good.dy += motion.dy; good.best = Math.max(good.best, frame.sharpness);
      if (Math.hypot(good.dx, good.dy) > DRIFT) good = {since: time, frames: 1, dx: 0, dy: 0, best: frame.sharpness};  // a slow pan is not still
    }

    // --- The confirmed view ---
    function follow() {
      if (!confirmed) return;
      const match = frame.zoomed ? {reliable: false} : compare(confirmed, frame, .3);
      // Where the small moves lead has to agree with the picture. Without them (after a gap) only a very good match counts: rows of desks look alike.
      if (confirmed.offset) {
        confirmed.offset = Number.isFinite(motion.speed) ? {dx: confirmed.offset.dx + motion.dx, dy: confirmed.offset.dy + motion.dy} : null;
      }
      const {offset} = confirmed;
      const agrees = match.reliable && (offset ? Math.hypot(match.dx - offset.dx, match.dy - offset.dy) <= NEAR_JUMP : match.score >= SURE_MATCH);
      if (agrees) confirmed.offset = {dx: match.dx, dy: match.dy};
      confirmed.near = agrees && Math.abs(match.dx) <= NEAR && Math.abs(match.dy) <= NEAR;
      confirmed.lost = !agrees;
      if (confirmed.near) confirmed.seen = time;
      else if (agrees || frame.zoomed) confirmed.seen = -Infinity;  // surely somewhere else: no benefit of the doubt
    }

    // One smeared frame does not take the confirmation off the screen, but no photo is taken on it (see `capture`).
    const isWhole = () => Boolean(confirmed) && mode === 'overview' && !frame.zoomed && time - confirmed.seen <= LOST_MS;

    // `shown` = the signs the lecturer was asked about ('left', 'right', 'top', 'bottom', 'close'): only those are accepted. Without it, all that are on now.
    function confirmWhole(force = false, shown = null) {
      const refuse = reason => ({ok: false, clipped: clipped(), reason});
      viewsSince = time;  // somebody is at work here
      if (!frame) return refuse('early');
      if (mode === 'inspection' || frame.zoomed) return refuse('zoomed');  // a detail is never the whole class
      if (isTaken()) return refuse('same');
      if (!isWhole()) dropConfirmed();  // another framing: what was accepted before says nothing about it
      if (force) {
        forced++;
        for (const sign of shown ? shown.map(physical) : SIGNS.filter(name => signs[name]?.on)) accepted[sign] = true;
      }
      else if (open('close')) return refuse('close');
      else if (blocked()) return refuse('clipped');
      confirmed = {w: frame.w, h: frame.h, shapes: frame.shapes, seen: time, near: true, lost: false, offset: {dx: 0, dy: 0}};
      good = null;  // the tap itself shakes the phone
      return {ok: true, clipped: clipped(), reason: null};
    }

    // --- Photos ---
    const isTaken = (limit = SAME_PLACE) => taken.some(photo => {
      const match = compare(photo, frame);
      return match.reliable && match.score >= limit;
    });

    function finished(fresh) {
      if (taken.length >= MAX_PHOTOS) return 'full';
      if (!taken.length || grabbing || mode !== 'overview') return null;
      return time - viewsSince > ENOUGH_MS + (fresh ? ENOUGH_EXTRA : 0) ? 'enough' : null;  // a new view that is just settling gets its chance
    }

    function took() {
      if (!grabbing) return false;
      const {w, h, shapes} = grabbing;
      taken.push({w, h, shapes});
      dropConfirmed();  // the next photo is another view, so it is another question
      againStep();
      grabbing = null; good = null; viewsSince = time;
      aside = null;
      return true;
    }

    function againStep() { if (cue?.code === 'step') cue = null; delete cues.step; }

    function missed() { grabbing = null; good = null; retryAt = time + WARM_UP; }

    function forget(index) {
      if (!taken[index]) return false;
      taken.splice(index, 1);
      againStep();
      viewsSince = time;
      return true;
    }

    // A photo that is being taken again: its own view is allowed now. The next photo takes its place, or it comes back as it was.
    function setAside(index) {
      const photo = taken[index];
      if (!forget(index)) return false;
      aside = {photo, index};
      return true;
    }
    function putBack() {
      if (aside) taken.splice(aside.index, 0, aside.photo);
      aside = null;
    }

    // --- People: only the edges, very near people and people behind others, never how many there are ---
    function watchPeople(people) {
      if (peopleAt !== null && time - peopleAt > PEOPLE_FRESH) { signs = {}; peopleAt = null; }  // too old to say anything
      if (!people) return;
      const passed = peopleAt === null ? 0 : Math.min(time - peopleAt, SIGN_STEP);
      peopleAt = time;
      const boxes = people.filter(box => !(box.score < SCORE));
      const areas = boxes.map(box => box.w * box.h).sort((a, b) => b - a);
      const covered = boxes.filter((box, i) => boxes.some((other, j) => i !== j && common(box, other) > COVERED * box.w * box.h));
      const seen = {
        left: boxes.some(box => box.x <= EDGE), right: boxes.some(box => box.x + box.w >= 1 - EDGE), top: boxes.some(box => box.y <= EDGE),
        bottom: boxes.some(box => box.y + box.h >= 1 - EDGE && box.y >= HEAD_TOP),  // desks cut the first row anyway, a bare head is a missing row
        close: areas[0] >= CLOSE_ONE || areas.slice(0, 3).reduce((sum, area) => sum + area, 0) >= CLOSE_FEW,
        crowded: covered.length >= COVERED_COUNT
      };
      for (const name in seen) {
        const sign = signs[name] ??= {level: 0, on: false, last: -Infinity};
        sign.level = Math.max(0, Math.min(SIGN_MS, sign.level + (seen[name] ? passed : -passed)));
        if (sign.level === SIGN_MS) sign.on = true; else if (sign.level === 0) sign.on = false;
        if (sign.on) sign.last = time;
      }
    }

    function common(a, b) {
      return Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
    }

    // What the lecturer accepted holds for the confirmed framing. The second time they insist on it, the boxes are wrong and are not asked again.
    const accepts = name => isWhole() && (forced > 1 || Boolean(accepted[name]));
    const open = name => Boolean(signs[name]?.on) && !accepts(name);
    const blocked = () => SIGNS.some(open);
    // Every left and right that leaves the guide is the side of the person who holds the device.
    const physical = side => mirrored && side === 'left' ? 'right' : mirrored && side === 'right' ? 'left' : side;
    const clipped = () => Object.fromEntries(EDGES.map(edge => [edge, Boolean(signs[physical(edge)]?.on)]));

    // --- Inspection: which parts of the room were looked at. Never a photo. ---
    function inspect() {
      if (key?.shapes && key.zoomed !== frame.zoomed) {
        if (Math.abs(key.x) < .1 && !key.lost) key = null; else lose();  // zooming before the sweep only starts it again
      }
      const anchor = {w: frame.w, h: frame.h, shapes: frame.shapes, zoomed: frame.zoomed, seen: time};
      if (!key?.shapes) {
        if (!frame.problem) key = {x: 0, base: 0, lost: false, ...key, ...anchor};
      } else {
        const step = compare(key, frame), jumped = Number.isFinite(motion.speed) && motion.speed > ABRUPT_SPEED;
        if (step.reliable && !jumped) {
          key.seen = time;
          key.x = key.base + step.dx;
          if (step.overlap < KEY_OVERLAP && !frame.problem) Object.assign(key, anchor, {base: key.x});
        } else if (jumped || time - key.seen > LOST_MS) lose();
      }
      if (!key?.shapes || key.seen !== time || frame.problem || motion.speed > SLOW_SPEED) return;
      const part = physical(key.x <= -SIDE ? 'left' : key.x >= SIDE ? 'right' : 'center');
      if (!sides[part] && strip[part] !== 'observed') strip[part] = key.lost ? 'uncertain' : 'observed';
    }

    // We no longer know where the camera points: what was only measured becomes a guess, what the lecturer confirmed stays.
    function lose() {
      for (const part in strip) if (strip[part] === 'observed' && !sides[part]) strip[part] = 'uncertain';
      key = {x: key?.x ?? 0, base: key?.x ?? 0, lost: true, shapes: null};
    }

    function confirmSide(part) {
      if (!(part in strip)) return false;
      sides[part] = true; strip[part] = 'observed';
      return true;
    }

    function setMode(name) {
      if (name === mode || !['overview', 'inspection'].includes(name)) return;
      mode = name;
      if (cue) end();
      good = null; key = null; viewsSince = time;
      forgetPeople();
      if (confirmed) Object.assign(confirmed, {offset: null, near: false, seen: -Infinity});
      if (mode === 'inspection') for (const part in strip) if (!sides[part]) strip[part] = 'unchecked';
    }

    const canKeepDetail = () => mode === 'inspection' && Boolean(frame) && !frame.problem && motion.speed !== null && motion.speed <= STEADY_SPEED;

    // --- What to say ---
    // Everything there is a reason for now, the most important first.
    function reasons(whole, fresh) {
      const list = [], add = (code, direction = null) => list.push({code, direction, id: direction ? `${code}:${direction}` : code});
      const overview = mode === 'overview', fast = motion.speed > SLOW_SPEED && frame.problem !== 'plain' && frame.problem !== 'dark';
      if (overview && frame.zoomed) add('return_wide');
      if (fast) add('slower');
      if (frame.problem && !(fast && frame.problem === 'blur')) add(PROBLEM_CUES[frame.problem]);
      if (overview && !frame.zoomed) {
        const recent = edge => signs[edge] && !accepts(edge) && time - signs[edge].last < SWING_MS;
        const opposite = (a, b) => (open(a) || open(b)) && recent(a) && recent(b);  // also when one replaces the other: they will not fit from here
        if (open('close') || opposite('left', 'right') || opposite('top', 'bottom')) add('fit');
        else if (open('left') || open('right')) add('pan', physical(open('left') ? 'left' : 'right'));
        else if (open('top') || open('bottom')) add('tilt', open('top') ? 'up' : 'down');
        if (confirmed?.lost && !whole) add('return_wide');
        if (whole && !blocked() && (good || grabbing)) add('hold');
        const next = taken.length && !confirmed && !fresh;  // still at the place of the last photo, or on the way
        if (next) add('step');
        if (motion.speed > STEADY_SPEED) add('steady');
        if (next) add('zoom_back_rows');  // a tip for everybody: the model does not find distant people, so no box can ask for it
        if (signs.crowded?.on) add('other_angle');
        if (!whole || blocked()) add('confirm');  // always possible, so no other cue is a dead end
      }
      return list;
    }

    // null = silence now.
    function say(list, gap) {
      if (!list) { cue = null; return; }
      for (const {id, code} of list) {
        const once = CUE_ONCE.includes(code), known = cues[id];
        if (!known || (time - known.seen > CUE_FORGET && !once)) cues[id] = {since: time, spent: 0, restUntil: 0};
        else if (time - known.seen > Math.max(gap, CUE_GAP)) known.since = time;
        cues[id].seen = time;
      }
      const placeOf = one => list.findIndex(other => other.id === one.id);
      if (cue) {
        const known = cues[cue.id], shown = time - cue.since;
        known.spent += gap;
        const tired = !CUE_ENDLESS.includes(cue.code) && known.spent >= CUE_LIMIT;
        const gone = placeOf(cue) < 0 && (cue.code === 'confirm' || (time - known.seen > CUE_GAP && (shown >= CUE_SHOW || CUE_YIELDS.includes(cue.code))));
        if (tired) Object.assign(known, {spent: 0, restUntil: time + CUE_REST});
        if (tired || gone) end();
      }
      const ready = list.find(({id, code}) => time >= cues[id].restUntil && time - cues[id].since >= (CUE_WAIT[code] ?? CUE_WAIT_DEFAULT));
      if (!ready || ready.id === cue?.id) return;
      // A cue stays long enough to be read, and gives way only to a more important one or when its reason has really gone.
      if (cue && !CUE_YIELDS.includes(cue.code) && (time - cue.since < CUE_SHOW || placeOf(cue) < placeOf(ready))) return;
      if (cue) end();
      cue = {...ready, since: time};
    }

    function end() {
      if (CUE_ONCE.includes(cue.code) && time - cue.since >= CUE_SHOW) cues[cue.id].restUntil = Infinity;
      cue = null;
    }

    reset();
    return {see, confirmWhole, setMode, confirmSide, reset, interrupted, forget, setAside, putBack, canKeepDetail, took, missed};
  };
})();
