/* Smart scan, the measurements: how sharp and how well lit a small grey picture is, and how far the view moved between two of them.
   Pure functions on plain arrays: no DOM, no camera, no network. The decisions are in guide.js. */

const ScanMeasure = (() => {
  // Calibrated on synthetic pictures only (tests/browser/test_smartscan_engine.py), not on real classrooms or real phones.
  const LIMITS = {
    blackPixel: 16, whitePixel: 250,      // grey values that hold no detail
    darkMean: .16, darkShare: .6,         // too dark: the average, or the share of black pixels
    brightMean: .9, brightShare: .22,     // glare: a projector screen may be white, a quarter of the picture may not
    cell: 8, edge: 20,                    // a cell of 8x8 pixels has an edge when its grey values spread more than this
    texture: .1,                          // fewer cells with edges than this: a wall, not a class
    sharpness: .4,                        // how much of an edge is crossed in one pixel
    match: .55, margin: .08, detail: 2,   // shift: the lowest correlation, its lead over the next place, the least detail to match
    still: {side: 1600, w: 320, h: 180, cell: 12, edge: 40, sharpness: .27,  // the full photo, looked at in the size the server uses
      places: [[.2, .3], [.5, .3], [.8, .3], [.33, .55], [.67, .55]]},     // the middle and the upper rows
    reach: .5, minOverlap: .4             // shift: the furthest move that is searched, the least common part
  };

  function luma(rgba, width, height) {
    const grey = new Uint8ClampedArray(width * height);
    for (let i = 0, p = 0; i < grey.length; i++, p += 4) grey[i] = (rgba[p] * 77 + rgba[p + 1] * 150 + rgba[p + 2] * 29) >> 8;
    return grey;
  }

  function stats(grey, w, h) {
    let sum = 0, squares = 0, dark = 0, bright = 0;
    for (let i = 0; i < grey.length; i++) {
      const value = grey[i];
      sum += value; squares += value * value;
      if (value <= LIMITS.blackPixel) dark++; else if (value >= LIMITS.whitePixel) bright++;
    }
    const mean = sum / grey.length;
    return {brightness: mean / 255, contrast: Math.sqrt(Math.max(0, squares / grey.length - mean * mean)) / 255,
      dark: dark / grey.length, bright: bright / grey.length, ...edges(grey, w, h, LIMITS.cell, LIMITS.edge)};
  }

  function edges(grey, w, h, cell, least) {
    const across = {step: 0, spread: 0, cells: 0}, along = {step: 0, spread: 0, cells: 0};
    let cells = 0, textured = 0;
    for (let y = 0; y + cell < h; y += cell) {
      for (let x = 0; x + cell < w; x += cell) {
        const a = edge(grey, y * w + x, 1, w, across, cell, least), b = edge(grey, y * w + x, w, 1, along, cell, least);
        cells++;
        if (a || b) textured++;
      }
    }
    // The two directions are measured apart: a hand that moves sideways smears only the upright edges.
    const usable = [across, along].filter(way => way.cells >= cells * .04).map(way => way.step / way.spread);
    return {texture: cells ? textured / cells : 0, sharpness: usable.length ? Math.min(...usable) : 0};
  }

  // The steepest step in one cell next to its whole spread. A sharp edge is crossed in a pixel or two, a blurred one in many, in any scene.
  function edge(grey, start, step, lineStep, total, cell, least) {
    let steepest = 0, spread = 0;
    for (let line = 0; line < cell; line++) {
      let at = start + line * lineStep, before = grey[at], low = before, high = before;
      for (let i = 0; i < cell; i++) {
        at += step;
        const value = grey[at], change = value > before ? value - before : before - value;
        if (change > steepest) steepest = change;
        if (value < low) low = value; else if (value > high) high = value;
        before = value;
      }
      if (high - low > spread) spread = high - low;
    }
    if (spread < least) return false;
    total.step += steepest; total.spread += spread; total.cells++;
    return true;
  }

  // What stops this picture from being useful, or null.
  function problem(s) {
    if (s.brightness < LIMITS.darkMean || s.dark > LIMITS.darkShare) return 'dark';
    if (s.brightness > LIMITS.brightMean || s.bright > LIMITS.brightShare) return 'bright';
    if (s.texture < LIMITS.texture) return 'plain';
    return s.sharpness < LIMITS.sharpness ? 'blur' : null;
  }

  // A full photo can be blurred in a way that the small live picture does not show. A few parts of it are looked at, in the size that the server uses.
  // Parts without edges say nothing, and a photo with only such parts passes: the live picture was already checked. `source` = anything a canvas can draw.
  function stillIsSharp(source, width, height) {
    const {side, w, h, cell, edge: least, sharpness, places} = LIMITS.still, scale = Math.min(1, side / Math.max(width, height));
    const canvas = document.createElement('canvas'), pen = canvas.getContext('2d', {willReadFrequently: true});
    canvas.width = w; canvas.height = h;
    pen.imageSmoothingQuality = 'high';
    const cw = Math.min(width, w / scale), ch = Math.min(height, h / scale), found = [];
    for (const [x, y] of places) {
      pen.drawImage(source, Math.max(0, Math.min(width - cw, x * width - cw / 2)), Math.max(0, Math.min(height - ch, y * height - ch / 2)), cw, ch, 0, 0, w, h);
      const half = shrink(luma(pen.getImageData(0, 0, w, h).data, w, h), w, h);  // the mean of four pixels calms the noise of the sensor
      const part = edges(half.data, half.w, half.h, cell, least);
      if (part.texture >= LIMITS.texture) found.push(part.sharpness);
    }
    found.sort((a, b) => b - a);
    return !found.length || found[found.length >> 1] >= sharpness;
  }

  // Half and quarter size, without the slow changes of light: only the shapes are compared. shift() and similarity() also take this in place of a picture.
  function reduce(grey, w, h) {
    if (!(grey instanceof Uint8ClampedArray)) return grey;
    const half = shrink(grey, w, h), quarter = shrink(half.data, half.w, half.h);
    return {w, h, half: shapes(half, 4), quarter: shapes(quarter, 2)};
  }

  function shrink(data, w, h) {
    const sw = w >> 1, sh = h >> 1, small = new Float32Array(sw * sh);
    for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
      const p = 2 * (y * w + x);
      small[y * sw + x] = (data[p] + data[p + 1] + data[p + w] + data[p + w + 1]) / 4;
    }
    return {data: small, w: sw, h: sh};
  }

  function shapes({data, w, h}, radius) {
    const wide = w + 1, sums = new Float64Array(wide * (h + 1)), out = new Float32Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0, row = 0; x < w; x++) {
      row += data[y * w + x];
      sums[(y + 1) * wide + x + 1] = sums[y * wide + x + 1] + row;
    }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const x0 = Math.max(0, x - radius), x1 = Math.min(w, x + radius + 1), y0 = Math.max(0, y - radius), y1 = Math.min(h, y + radius + 1);
      out[y * w + x] = data[y * w + x] - (sums[y1 * wide + x1] - sums[y0 * wide + x1] - sums[y1 * wide + x0] + sums[y0 * wide + x0]) / ((x1 - x0) * (y1 - y0));
    }
    return {data: out, w, h};
  }

  // Only the rows between two heights of a reduced picture (0 = top, 1 = bottom), ready for shift().
  function band(reduced, from, to) {
    const cut = ({data, w, h}) => { const first = Math.round(h * from), last = Math.round(h * to); return {data: data.subarray(first * w, last * w), w, h: last - first}; };
    return {half: cut(reduced.half), quarter: cut(reduced.quarter)};
  }

  // How much further the near rows (below) moved than the far ones (above) between two pictures. Turning in place moves both alike and gives 0.
  // A step to the right gives more than 0 and a step to the left less, wherever the camera points. null = cannot tell.
  function parallax(first, second, w, h) {
    const far = shift(band(first, 0, .4), band(second, 0, .4), w, h), near = shift(band(first, .6, 1), band(second, .6, 1), w, h);
    return far.reliable && near.reliable ? near.dx - far.dx : null;
  }

  // Correlation of A at (x + dx, y + dy) with B at (x, y) over their common part: 1 = the same shapes. detail = how strong the shapes are.
  function correlate(a, b, dx, dy, skip) {
    const {w, h} = a, x0 = Math.max(0, -dx), x1 = Math.min(w, w - dx), y0 = Math.max(0, -dy), y1 = Math.min(h, h - dy);
    let ab = 0, aa = 0, bb = 0, n = 0;
    for (let y = y0; y < y1; y += skip) {
      let p = y * w + x0, q = (y + dy) * w + x0 + dx;
      for (let x = x0; x < x1; x += skip, p += skip, q += skip) {
        const u = a.data[q], v = b.data[p];
        ab += u * v; aa += u * u; bb += v * v; n++;
      }
    }
    return {score: ab / (Math.sqrt(aa * bb) || 1), detail: n ? Math.sqrt(Math.min(aa, bb) / n) : 0};
  }

  // `reach` smaller than half the picture makes it cheaper, for a view that should still be near.
  function shift(first, second, w, h, reach = LIMITS.reach) {
    const a = reduce(first, w, h), b = reduce(second, w, h);
    const {w: qw, h: qh} = a.quarter, reachX = Math.floor(qw * reach), reachY = Math.floor(qh * reach);
    // Every place at quarter size, then the best three separate places again at half size.
    const places = [];
    for (let dy = -reachY; dy <= reachY; dy++) for (let dx = -reachX; dx <= reachX; dx++) {
      const overlap = (1 - Math.abs(dx) / qw) * (1 - Math.abs(dy) / qh);
      if (overlap < LIMITS.minOverlap) continue;
      const score = correlate(a.quarter, b.quarter, dx, dy, 2).score * (.85 + .15 * overlap);  // a small common part matches by luck more easily
      if (score > .1) places.push({dx, dy, score});
    }
    places.sort((one, two) => two.score - one.score);
    const peaks = [];
    for (const place of places) {
      if (peaks.length === 3) break;
      if (peaks.every(peak => Math.abs(peak.dx - place.dx) > 2 || Math.abs(peak.dy - place.dy) > 2)) peaks.push(place);
    }
    const found = peaks.map(peak => refine(a, b, peak)).sort((one, two) => two.score - one.score);
    if (!found.length) return {dx: 0, dy: 0, overlap: 0, reliable: false, score: 0};
    const best = found[0], {w: hw, h: hh} = a.half;
    const rival = found.find(other => Math.abs(other.dx - best.dx) > 4 || Math.abs(other.dy - best.dy) > 4);
    // The place between the pixels: a slow move is less than a pixel in one frame.
    const at = (dx, dy) => correlate(a.half, b.half, best.dx + dx, best.dy + dy, 1).score;
    const dx = (best.dx + between(at(-1, 0), at(0, 0), at(1, 0))) / hw, dy = (best.dy + between(at(0, -1), at(0, 0), at(0, 1))) / hh;
    const reliable = best.detail >= LIMITS.detail && best.score >= LIMITS.match && best.score - (rival ? rival.score : 0) >= LIMITS.margin;
    return {dx, dy, overlap: reliable ? (1 - Math.abs(dx)) * (1 - Math.abs(dy)) : 0, reliable, score: best.score};
  }

  // The score is the better of the two sizes: a small step forward changes the scale, and only the quarter size forgives that.
  function refine(a, b, peak) {
    let best = {score: -1, dx: 0, dy: 0};
    for (let dy = peak.dy * 2 - 2; dy <= peak.dy * 2 + 2; dy++) for (let dx = peak.dx * 2 - 2; dx <= peak.dx * 2 + 2; dx++) {
      const {score} = correlate(a.half, b.half, dx, dy, 2);
      if (score > best.score) best = {score, dx, dy};
    }
    const fine = correlate(a.half, b.half, best.dx, best.dy, 1), rough = correlate(a.quarter, b.quarter, peak.dx, peak.dy, 1);
    return {...best, detail: fine.detail, score: Math.max(fine.score, rough.score)};
  }

  function between(before, top, after) {
    const bend = before - 2 * top + after;
    return bend < 0 ? Math.max(-.5, Math.min(.5, (before - after) / (2 * bend))) : 0;
  }

  // The shapes only, so brighter or darker is still the same picture. One step at quarter size (2.5% of the width) forgives a shaking hand.
  function similarity(first, second, w, h) {
    const a = reduce(first, w, h).quarter, b = reduce(second, w, h).quarter;
    let best = 0;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) best = Math.max(best, correlate(a, b, dx, dy, 1).score);
    return Math.min(1, best);
  }

  return {WIDTH: 160, LIMITS, luma, stats, problem, stillIsSharp, reduce, shift, parallax, similarity};
})();
