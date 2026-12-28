/* Smart scan: a guided camera that picks up to three sharp photos of the WHOLE class, for the estimate the site already has.
   Everything here is only a better way to take the same photos: the page gives `send`, the lecturer looks at the photos and
   presses Send, and the lecturer's own headcount still decides. Nothing here writes a headcount or approves anything.
   The live picture is analysed on this device (measure.js, guide.js, detector.js). */
const SmartScan = (() => {
  const MAX_DETAILS = 6, SAVED_MS = 1000, SPEAK_EVERY_MS = 3000, NO_PICTURE_MS = 8000, MAX_BLURRED = 3, ANSWER_AFTER_MS = 700;
  // What may follow each state. Every other step is ignored, so a second tap or a late answer cannot do anything.
  const NEXT = {
    idle: ['intro'],
    intro: ['permission', 'cancelled'],
    permission: ['warming', 'recovery', 'cancelled'],
    warming: ['overview', 'recovery', 'cancelled'],
    overview: ['holding', 'captured', 'inspection', 'review', 'recovery', 'cancelled'],
    holding: ['overview', 'captured', 'inspection', 'review', 'recovery', 'cancelled'],
    captured: ['overview', 'inspection', 'review', 'recovery', 'cancelled'],
    inspection: ['overview', 'review', 'recovery', 'cancelled'],
    review: ['permission', 'submitting', 'cancelled'],
    submitting: ['result', 'recovery', 'cancelled'],
    result: ['permission', 'cancelled'],
    recovery: ['permission', 'submitting', 'review', 'cancelled'],
    cancelled: ['idle']
  };
  const LIVE = ['overview', 'holding', 'captured', 'inspection'], CAMERA = ['permission', 'warming', ...LIVE];

  // One short instruction for each code of the guide. Left and right are those of the person who holds the camera.
  const CUES = {
    steady: 'Hold steady', slower: 'Move more slowly', fit: 'Fit the whole class in view',
    'pan left': 'Pan slightly left', 'pan right': 'Pan slightly right', 'tilt up': 'Tilt up slightly', 'tilt down': 'Tilt down slightly',
    zoom_back_rows: 'Zoom in to check the back rows', return_wide: 'Return to a wide view for counting',
    other_angle: 'Try another angle to see behind the front row', more_light: 'The picture is dark. Turn on more light',
    less_light: 'The picture is too bright. Turn away from the window', focus: 'Wait until the picture is sharp',
    texture: 'Point the camera at the class', confirm: 'Is the whole class in the picture?', hold: 'Good. Hold still',
    step: 'Take one step to the side, with the whole class in view',
    'step left': 'Take one step to the left, with the whole class in view', 'step right': 'Take one step to the right, with the whole class in view'
  };
  const EDGES = {left: 'Someone may be cut off on the left', right: 'Someone may be cut off on the right',
    top: 'Someone may be cut off at the top', bottom: 'Someone may be cut off at the bottom'};
  // Why the scan stopped: title, text, and whether the camera can be tried again.
  const CAMERA_PROBLEMS = {
    paused: ['The scan is paused', 'The camera was turned off while you were away. Your photos are still here.', 'Continue scanning'],
    ended: ['The camera stopped', 'Another app may be using it. Your photos are still here.', 'Try again'],
    blocked: ['The camera is blocked', 'Allow the camera for this site in the browser settings, then try again.', 'Try again'],
    busy: ['The camera did not start', 'Another app may be using it. Close it and try again.', 'Try again'],
    failed: ['The camera did not start', 'Try again, or take the photos with the other buttons on the page.', 'Try again'],
    missing: ['No camera was found', 'Take the photos with a phone, or choose photo files on the page.', null],
    insecure: ['The camera cannot open on this page', 'Browsers allow it only on HTTPS. Choose photo files on the page instead.', null]
  };
  const NO_RETRY = ['AI_NOT_CONFIGURED', 'PHOTO_LINK_INVALID', 'ENDED', 'APPROVED', 'RESTARTED', 'REPLACED', 'PHOTO_INVALID', 'PHOTO_SIZE', 'CONSENT_REQUIRED'];

  let state = 'idle', run = 0, options = {}, ui = null;
  let camera = null, guide = null, detector = null, analysis = null;
  let photos = [], details = [];      // photos: {file, url, included, known, blurred} that may be sent (known = the guide has it). details: {file, url}, only for looking
  let replacing = null, blurred = 0;  // the photo that is being taken again stays until there is a new one
  let hint = null, askedAt = 0, early = false;       // hint: {words, until}, said before the instruction of the guide
  let agreed = {}, view = null, refused = null, trouble = null, answer = null, watching = false;
  let scanStarted = 0, scanMs = 0, sendMs = 0, stopSending = null;
  let grabbing = false, detecting = false, zooming = false, people = null, failures = 0, lastPicture = 0;
  let loopTimer = 0, savedTimer = 0, watchTimer = 0, sayTimer = 0, said = '', saidAt = 0, toSay = '', note = '';
  let speaking = false, leavingPage = false;

  const isOpen = () => !['idle', 'cancelled'].includes(state);
  const url = blob => URL.createObjectURL(blob);
  const icon = path => { const box = makeNode('span', 'ss-icon'); box.setAttribute('aria-hidden', 'true');
    box.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`; return box; };
  function key(className, text, action) {
    const button = makeNode('button', `ss-btn ${className}`, text);
    button.type = 'button';
    button.addEventListener('click', event => { if (event.detail < 2) action(event); });  // the second press of a double press lands on whatever came instead
    return button;
  }
  const toggle = (node, shown) => { if (node.hidden === shown) node.hidden = !shown; };
  const write = (node, text) => { if (node.dataset.text !== text) { node.dataset.text = text; node.textContent = text; } };

  function go(next) {
    if (!NEXT[state].includes(next)) return false;
    state = next;
    if (ui) ui.root.dataset.state = next;
    return true;
  }

  /* ---- The window ---- */
  function build() {
    const root = makeNode('div', 'ss'), video = makeNode('video'), live = makeNode('p', 'ss-sr');
    root.id = 'smartscan';
    root.tabIndex = -1;
    Object.entries({role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'ss-name'}).forEach(([name, value]) => root.setAttribute(name, value));
    video.muted = true; video.autoplay = true;
    ['muted', 'playsinline', 'disablepictureinpicture'].forEach(name => video.setAttribute(name, ''));
    video.setAttribute('aria-label', 'Live picture of the camera');
    live.setAttribute('role', 'status'); live.setAttribute('aria-live', 'polite');

    const top = makeNode('header', 'ss-top'), name = makeNode('h2', '', 'Smart scan'), close = key('ss-round', '', () => SmartScan.close('closed'));
    name.id = 'ss-name';
    close.setAttribute('aria-label', 'Close the scan');
    close.append(icon('<path d="M6 6l12 12M18 6 6 18"/>'));
    const taken = makeNode('div', 'ss-taken'), number = numberText('b', '', '0/3'), slots = makeNode('span', 'ss-slots');
    slots.setAttribute('aria-hidden', 'true');
    slots.append(...[0, 1, 2].map(() => makeNode('i')));
    taken.setAttribute('role', 'img');
    taken.append(slots, number);
    const voice = key('ss-round', '', switchVoice);
    voice.setAttribute('aria-label', 'Read the instructions aloud'); voice.setAttribute('aria-pressed', 'false'); voice.hidden = true;
    voice.append(icon('<path d="M4 10v4h4l5 4V6L8 10zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>'));
    top.append(close, name, taken, voice);

    const cam = makeNode('div', 'ss-camera'), stage = makeNode('div', 'ss-stage'), panel = makeNode('div', 'ss-panel');
    stage.append(video);
    const cue = makeNode('div', 'ss-cue'), arrow = icon('<path d="M4 12h15M13 5.5 19.5 12 13 18.5"/>'), words = makeNode('p');
    arrow.classList.add('ss-arrow');
    cue.append(arrow, words);
    const looking = makeNode('p', 'ss-tag', 'Not counted: only for looking'), small = makeNode('p', 'ss-note');
    const strip = makeNode('div', 'ss-strip'), sides = {};
    strip.dir = 'ltr';  // left on the screen is left in the room, in every language
    strip.setAttribute('role', 'group'); strip.setAttribute('aria-label', 'Parts of the class you looked at');
    Object.entries({left: 'Left', center: 'Center', right: 'Right'}).forEach(([side, text]) => {
      sides[side] = key('ss-side', '', () => { guide?.confirmSide(side); looked[side] = true; paintStrip(); });
      sides[side].append(makeNode('b', '', text), makeNode('span', '', 'Not checked'));
      strip.append(sides[side]);
    });
    const zooms = makeNode('div', 'ss-zooms');
    zooms.dir = 'ltr';
    zooms.setAttribute('role', 'group'); zooms.setAttribute('aria-label', 'Zoom');
    const keys = {
      whole: key('ss-main', 'The whole class is in view', () => confirmWhole(false)),
      edge: key('ss-main', 'Yes, that is the edge', () => { if (performance.now() - askedAt > ANSWER_AFTER_MS) confirmWhole(true); }),  // not the second half of the last press
      adjust: key('ss-quiet', 'Keep adjusting', () => { refused = null; paint(); }),
      review: key('ss-main', 'Review', openReview),
      keep: key('ss-main', 'Keep this photo for looking only', keepDetail),
      wide: key('ss-quiet', 'Back to the wide view', backToWide),
      closer: key('ss-quiet', 'Look closer', lookCloser),
      hand: key('ss-quiet', 'Count by hand', byHand)
    };
    const actions = makeNode('div', 'ss-actions');
    actions.append(...Object.values(keys));
    panel.append(looking, cue, small, strip, zooms, actions);
    cam.append(stage, panel);
    const sheet = makeNode('div', 'ss-sheet'), page = makeNode('div', 'ss-page');
    sheet.append(page);
    root.append(top, cam, sheet, live);
    return {root, video, live, close, taken, number, slots, voice, cam, stage, cue, arrow, words, looking, small, strip, sides, zooms, keys, sheet, page, large: null};
  }

  // A page inside the window: intro, review, sending, result, and what went wrong.
  function showPage(title, ...parts) {
    const heading = makeNode('h3', '', title);
    heading.tabIndex = -1;
    ui.page.replaceChildren(heading, ...parts.filter(Boolean));
    ui.sheet.scrollTop = 0;
    heading.focus({preventScroll: true});
    say(title);
  }
  function row(...keys) { const box = makeNode('div', 'ss-row'); box.append(...keys.filter(Boolean)); return box; }
  const text = (words, className = '') => makeNode('p', className, words);

  /* ---- Opening and closing ---- */
  function open(given) {
    if (isOpen() || typeof createScanGuide === 'undefined' || typeof ScanMeasure === 'undefined') return false;
    if (state === 'cancelled') go('idle');
    options = {canSend: () => true, checkedIn: () => null, ...given};
    ui = build();
    guide = null; view = refused = trouble = answer = replacing = null;
    photos = []; details = []; agreed = {}; looked = {}; scanMs = sendMs = scanStarted = 0; said = toSay = note = '';
    go('intro');
    document.body.append(ui.root);
    document.documentElement.classList.add('ss-open');
    // Everything behind the window rests. A question of the page can still stand on top of it.
    [...document.body.children].filter(node => node !== ui.root && !node.matches('script, style, .join-overlay, #app-toast') && !node.inert)
      .forEach(node => { node.inert = true; node.dataset.ssInert = ''; });
    listen(true);
    enterHistory();
    showIntro();
    offerVoice();
    return true;
  }

  function showIntro() {
    const facts = makeNode('ul', 'ss-facts');
    facts.append(...['The live picture stays on this device.', 'Only photos that you choose and send go to Gemini. SmartClass does not store them.',
      'No face recognition.', 'Sending the photos also closes check-in.'].map(line => makeNode('li', '', line)));
    const start = (className, words) => key(className, words, () => startCamera());
    const desk = options.handoff && !matchMedia('(pointer: coarse)').matches;
    showPage('Photos of the whole class, with a little help',
      text('Point the camera at the class. The scan says what to fix and takes up to three sharp photos.', 'ss-lead'), facts,
      desk ? row(key('ss-main', 'Use my phone', handOff), start('ss-quiet', "Use this computer's camera")) : row(start('ss-main', 'Start camera')));
  }

  function close(reason = 'closed') {
    if (!isOpen()) return;
    const old = ui, {opener} = options;
    go('cancelled');
    run += 1;
    stopSending?.abort();
    stopSending = null;
    stopCamera();
    detector?.close();
    [savedTimer, sayTimer].forEach(clearTimeout);
    savedTimer = sayTimer = 0;
    silence();
    listen(false);
    [...photos, ...details].forEach(({url: address}) => URL.revokeObjectURL(address));
    if (analysis) analysis.canvas.width = analysis.canvas.height = 0;
    photos = []; details = []; guide = detector = camera = analysis = view = answer = replacing = null; options = {}; ui = null;
    old.root.remove();
    document.documentElement.classList.remove('ss-open');
    document.querySelectorAll('[data-ss-inert]').forEach(node => { node.inert = false; delete node.dataset.ssInert; });
    leaveHistory(reason);
    if (opener?.isConnected) opener.focus({preventScroll: true});
  }

  // The page decides what comes after the scan, once the window is gone.
  function closeThen(reason, action) { close(reason); action?.(); }
  function handOff() { closeThen('phone', options.handoff); }
  function byHand() { closeThen('by hand', options.byHand); }

  /* ---- The camera ---- */
  async function startCamera() {
    if (!go('permission')) return;
    const mine = run += 1;
    refused = null; view = null; hint = null; note = ''; blurred = 0; early = false;
    people = null; failures = 0; grabbing = detecting = zooming = false;
    camera ||= createScanCamera(ui.video, {ended: () => lost('ended')});
    ui.root.focus({preventScroll: true});
    paint();
    try { await camera.start(); }
    catch (error) {
      if (mine === run) lost(CAMERA_PROBLEMS[error.code] ? error.code : 'failed');
      return;
    }
    if (mine !== run || !go('warming')) return;
    ui.root.classList.toggle('is-mirrored', camera.mirrored);
    if (guide) guide.interrupted();  // the photos that were taken stay, the views are new
    else { guide = createScanGuide({mirrored: camera.mirrored}); scanStarted = performance.now(); }
    guide.setMode('overview');
    loadDetector(mine);
    drawZooms();
    lastPicture = performance.now();
    watchTimer = setInterval(watch, 2000);
    go('overview');
    paint();
    nextPicture();
  }

  function stopCamera() {
    clearTimeout(loopTimer); clearTimeout(savedTimer); clearInterval(watchTimer);
    camera?.stop();
    ui?.zooms.replaceChildren();
  }

  // The camera is gone: hidden page, unplugged, or never opened. It opens again only when the person asks.
  function lost(why) {
    if (!CAMERA.includes(state)) return;
    run += 1;
    stopCamera();
    keepTime();
    trouble = {camera: true, why};
    if (go('recovery')) showTrouble();
  }
  function keepTime() { if (scanStarted) { scanMs += performance.now() - scanStarted; scanStarted = 0; } }
  function watch() { if (LIVE.includes(state) && !document.hidden && performance.now() - lastPicture > NO_PICTURE_MS) lost('ended'); }

  async function loadDetector(mine) {
    if (typeof createPersonDetector === 'undefined') { note = 'detector'; return; }
    detector ||= createPersonDetector();
    const ready = await detector.load().catch(() => false);
    if (mine === run) { if (!ready) note = 'detector'; paint(); }
  }

  /* ---- Looking at the picture a few times in a second ---- */
  function nextPicture(cost = 0) {
    const mine = run, pause = Math.min(400, Math.max(220, cost * 4));  // a slow device gets more rest between the pictures
    clearTimeout(loopTimer);
    loopTimer = setTimeout(() => {
      const go = () => { if (mine === run) look(); };
      if (ui.video.requestVideoFrameCallback) ui.video.requestVideoFrameCallback(go);
      else requestAnimationFrame(go);
    }, pause);
  }

  function look() {
    if (!LIVE.includes(state)) return;
    const started = performance.now(), {videoWidth, videoHeight} = ui.video;
    lastPicture = started;
    if (!grabbing && state !== 'captured' && videoWidth) {
      try {
        const w = ScanMeasure.WIDTH, h = Math.max(1, Math.round(w * videoHeight / videoWidth));
        analysis ||= document.createElement('canvas').getContext('2d', {willReadFrequently: true});
        if (analysis.canvas.width !== w || analysis.canvas.height !== h) Object.assign(analysis.canvas, {width: w, height: h});
        analysis.drawImage(ui.video, 0, 0, w, h);
        const seen = guide.see({time: started, luma: ScanMeasure.luma(analysis.getImageData(0, 0, w, h).data, w, h), w, h, people, zoomed: camera.zoomed});
        people = null;  // one answer of the detector belongs to one moment
        failures = 0;
        use(seen);
      } catch (error) {
        console.warn('Smart scan could not read a picture:', error);
        if ((failures += 1) > 10) return lost('ended');
      }
      findPeople();
    }
    if (LIVE.includes(state)) nextPicture(performance.now() - started);
  }

  function use(seen) {
    view = seen;
    if (early) return confirmWhole(false);
    // The question leaves with its reason. (There is no sign for "too close", so that one waits for an answer or for the photo.)
    if (refused && (seen.mode === 'inspection' || seen.cue?.code === 'hold' || !refused.includes('close') && !refused.some(edge => seen.clipped[edge]))) refused = null;
    if (seen.capture && state !== 'inspection') takePhoto();
    else if (seen.done && state !== 'inspection' && photos.length) return openReview();
    else if (state !== 'inspection') go(seen.cue?.code === 'hold' ? 'holding' : 'overview');
    paint();
  }

  // Only to guide the framing. It never says how many people there are.
  async function findPeople() {
    if (detecting || zooming || detector?.state !== 'ready') { if (detector?.state === 'off') note = 'detector'; return; }
    const mine = run, scene = () => `${state === 'inspection'} ${zooming} ${camera?.level}`, before = scene();
    detecting = true;
    try {
      const found = await detector.detect(await createImageBitmap(ui.video));
      if (mine === run) people = found && before === scene() ? found.people : null;  // what a zoomed picture cuts says nothing about the wide one
    } catch (error) { console.warn('Smart scan could not look for people:', error); }
    if (mine === run) detecting = false;
  }

  const asFile = (blob, name) => new File([blob], name, {type: 'image/jpeg'});

  const kept = () => photos.filter(photo => photo !== replacing);
  // The small pictures of the guide cannot show a slight blur, so the full one is looked at too. After a few tries the lecturer decides.
  function isSharp(canvas) {
    try { return ScanMeasure.stillIsSharp?.(canvas, canvas.width, canvas.height) !== false; } catch (error) { return true; }
  }

  async function takePhoto() {
    if (grabbing || kept().length >= 3) return;
    const mine = run;
    grabbing = true;
    let file = null, sharp = true, blob = null;
    try {
      blob = await camera.still(canvas => { sharp = isSharp(canvas); return sharp || blurred >= MAX_BLURRED; });
      if (blob) file = asFile(blob, `class-${kept().length + 1}.jpg`);
    } catch (error) { console.warn('Smart scan could not take a photo:', error); }
    if (mine !== run) return;
    grabbing = false;
    // The person may have moved on to "Look closer" while the picture was made: then it is not a photo of the confirmed view.
    if (!file || !go('captured')) {
      if (!sharp) { blurred += 1; hint = {words: CUES.steady, until: performance.now() + 1800}; }
      guide.missed();
      return;
    }
    if (replacing) drop(replacing);
    photos.push({file, url: url(file), included: true, known: true, blurred: !sharp});
    blurred = 0; hint = null; refused = null;
    unsure();
    guide.took();
    navigator.vibrate?.(60);
    paint();
    savedTimer = setTimeout(() => { if (mine === run && state === 'captured') { if (photos.length >= 3) openReview(); else { go('overview'); paint(); } } }, SAVED_MS);
  }

  function confirmWhole(force) {
    if (!['overview', 'holding'].includes(state)) return;
    const reply = force ? guide.confirmWhole(true, refused) : guide.confirmWhole(false);
    // Only a doubt about the people is asked about. A zoomed or a missing picture is no whole class, whatever is pressed.
    refused = reply.reason === 'close' ? ['close'] : reply.reason === 'clipped' ? ['left', 'right', 'top', 'bottom'].filter(edge => reply.clipped?.[edge]) : null;
    if (refused) askedAt = performance.now();
    early = reply.reason === 'early';  // pressed before the first picture: it is asked again with it
    hint = reply.reason === 'same' ? {words: 'This is the same view as a photo you have. Take one step to the side.', until: performance.now() + 5000} : null;
    if (reply.ok && view) view = {...view, confirmed: true, cue: null};
    paint();
    focusShown();
  }

  /* ---- Looking closer: zoom and sides. These pictures are never counted. ---- */
  let looked = {};
  function lookCloser() {
    if (grabbing || !go('inspection')) return;
    refused = hint = people = null;
    guide.setMode('inspection');
    view = null;
    paint();
    focusShown();
  }
  async function backToWide() {
    if (zooming || state !== 'inspection') return;
    const mine = run;
    if (camera.zoomed && !await setZoom(camera.zooms[0].value)) { if (mine === run) paint(); return; }
    if (mine !== run || !go('overview')) return;
    guide.setMode('overview');
    view = people = null; note = note === 'zoom' ? '' : note;
    paint();
    focusShown();
  }
  async function setZoom(value) {
    if (zooming) return false;
    const mine = run;
    zooming = true;
    people = null;
    const worked = await camera.zoomTo(value);
    if (mine !== run) return false;
    zooming = false;
    note = worked ? (note === 'zoom' ? '' : note) : 'zoom';
    paintZooms();
    paint();
    return worked;
  }
  async function keepDetail() {
    if (grabbing || state !== 'inspection' || details.length >= MAX_DETAILS) return;
    const mine = run;
    grabbing = true;
    let file = null;
    try { file = asFile(await camera.still(), 'detail.jpg'); } catch (error) { console.warn('Smart scan could not keep a photo:', error); }
    if (mine !== run) return;
    grabbing = false;
    if (file) { details.push({file, url: url(file)}); note = 'kept'; say('Kept for looking only'); }
    paint();
  }
  function drawZooms() {
    ui.zooms.replaceChildren(...camera.zooms.map(({label, value}) => {
      const button = key('ss-zoom', `${label}×`, () => setZoom(value));
      button.dataset.value = value;
      button.setAttribute('aria-label', `Zoom ${label}`);
      return button;
    }));
    paintZooms();
  }
  function paintZooms() {
    const near = [...ui.zooms.children].sort((a, b) => Math.abs(a.dataset.value - camera.level) - Math.abs(b.dataset.value - camera.level))[0];
    [...ui.zooms.children].forEach(button => button.setAttribute('aria-pressed', String(button === near)));
  }
  function paintStrip() {
    const words = {unchecked: 'Not checked', observed: 'Checked', uncertain: 'Not sure'};
    Object.entries(ui.sides).forEach(([side, button]) => {
      const seen = looked[side] ? 'observed' : view?.strip?.[side] || button.dataset.seen || 'unchecked';
      button.dataset.seen = seen;
      write(button.lastChild, words[seen]);
    });
  }

  /* ---- Drawing the camera screen. It only changes what is different, so the focus and the taps stay. ---- */
  function instruction() {
    if (state === 'permission') return ['Allow the camera when the browser asks', null];
    if (state === 'warming') return ['Opening the camera…', null];
    if (state === 'captured') return [`✓ Photo ${kept().length} is ready`, null];
    if (hint && performance.now() < hint.until) return [hint.words, null];
    if (refused?.includes('close')) return ['People are very close, so others may be hidden or missing', null];
    if (refused) return refused.length === 1 ? [EDGES[refused[0]], refused[0]] : ['People may be cut off at more than one edge', null];
    const cue = view?.cue;
    if (cue) {
      const directed = CUES[`${cue.code} ${cue.direction}`];  // an arrow is drawn only beside words that say the same side
      if (directed) return [directed, cue.direction];
      if (CUES[cue.code]) return [CUES[cue.code], null];
    }
    if (state === 'inspection') return ['Move slowly along the rows', null];
    return [view?.confirmed ? 'Keep the whole class in view' : CUES.confirm, null];
  }

  function paint() {
    if (!ui || !CAMERA.includes(state)) return;
    const [words, direction] = instruction(), inspecting = state === 'inspection', live = LIVE.includes(state);
    const asking = Boolean(refused) && live && !inspecting && state !== 'captured', doubt = ['confirm', 'pan', 'tilt', 'fit'].includes(view?.cue?.code);
    const deciding = live && !inspecting && state !== 'captured' && (!view?.confirmed || doubt);
    write(ui.words, words);
    toggle(ui.arrow, Boolean(direction));
    if (direction) ui.cue.dataset.direction = direction; else delete ui.cue.dataset.direction;
    ui.cue.dataset.kind = state === 'captured' || state === 'holding' ? 'good' : asking ? 'ask' : '';
    toggle(ui.looking, inspecting);
    toggle(ui.strip, inspecting);
    toggle(ui.zooms, inspecting && camera.zooms.length > 0);
    write(ui.small, note === 'zoom' ? 'The zoom did not change. The scan goes on.' : note === 'kept' && inspecting ? 'Kept for looking only'
      : note === 'detector' ? 'Person detection is not available on this device. Picture quality guidance still works.' : '');
    const {whole, edge, adjust, review, keep, wide, closer} = ui.keys;
    toggle(whole, deciding && !asking);
    toggle(edge, asking);
    write(edge, asking && refused.includes('close') ? 'Yes, everyone is in view' : 'Yes, that is the edge');
    toggle(adjust, asking);
    toggle(review, live && !inspecting && !asking && photos.length > 0);
    review.className = `ss-btn ${deciding ? 'ss-quiet' : 'ss-main'}`;
    toggle(keep, inspecting);
    keep.disabled = details.length >= MAX_DETAILS || guide?.canKeepDetail?.() === false;
    toggle(wide, inspecting);
    toggle(closer, live && !inspecting && !asking);
    paintTaken();
    paintStrip();
    say(words);
  }

  function paintTaken() {
    const now = kept();
    write(ui.number, `${now.length}/3`);
    ui.taken.setAttribute('aria-label', `Photos: ${now.length} of 3`);
    [...ui.slots.children].forEach((slot, i) => {
      const address = now[i]?.url || '';
      if (slot.dataset.url === address) return;
      slot.dataset.url = address;
      slot.style.backgroundImage = address ? `url("${address}")` : '';
    });
  }

  // The pressed button may be gone now: the focus moves to the first one that stands in its place.
  function focusShown() {
    if (document.activeElement && ui.root.contains(document.activeElement) && document.activeElement.checkVisibility?.()) return;
    (Object.values(ui.keys).find(button => !button.hidden && !button.disabled) || ui.root).focus({preventScroll: true});
  }

  /* ---- Looking at the photos before they are sent ---- */
  function openReview() {
    if (LIVE.includes(state) ? !photos.length || grabbing : state !== 'recovery') return;
    if (!go('review')) return;
    run += 1;
    if (replacing) { guide?.putBack(); replacing.known = true; replacing = null; }  // no new one was taken, so the old one stays
    stopCamera();
    keepTime();
    drawReview();
  }

  function check(words, name, box, changed = () => {}) {
    const label = makeNode('label', 'ss-check'), input = makeNode('input');
    input.type = 'checkbox';
    input.checked = Boolean(box[name]);
    input.addEventListener('change', () => { box[name] = input.checked; changed(); updateSend(); });
    label.append(input, makeNode('span', '', words));
    return label;
  }

  function picture(photo, title) {
    const button = key('ss-picture', '', () => showLarge(photo, title, button)), image = makeNode('img');
    button.setAttribute('aria-label', `${title}, show larger`);
    image.src = photo.url; image.alt = '';
    button.append(image);
    return button;
  }

  function drawReview() {
    const list = makeNode('ol', 'ss-photos');
    list.append(...photos.map((photo, i) => {
      const item = makeNode('li'), title = `Photo ${i + 1}`;
      item.append(picture(photo, title), check(title, 'included', photo, unsure), photo.blurred ? text('This photo may be a little blurred', 'ss-warn') : '',
        row(key('ss-quiet ss-small', 'Take again', () => takeAgain(photo)), key('ss-quiet ss-small', 'Remove', () => { drop(photo); drawReview(); })));
      return item;
    }));
    const seen = details.length && makeNode('section', 'ss-details');
    if (seen) {
      const strip = makeNode('div', 'ss-detail-list');
      strip.append(...details.map((photo, i) => picture(photo, `Close picture ${i + 1}`)));
      seen.append(makeNode('h4', '', 'For looking only, not counted'), strip);
    }
    ui.send = key('ss-main', 'Send', submit);
    const whole = check('Every chosen photo shows the whole class.', 'whole', agreed);
    ui.whole = whole.firstChild;
    ui.oneNote = text('With one photo there is nothing to compare the number with.', 'ss-soft');
    showPage(photos.length ? 'Look at the photos' : 'No photos left', list,
      photos.length > 0 && whole,
      photos.length > 0 && check('The class was told about the photo and agreed to it.', 'consent', agreed),
      ui.oneNote,
      !options.canSend() && text('This starts to work when the site has a Gemini key. Until then, count by hand.', 'ss-warn'),
      row(photos.length > 0 && ui.send, photos.length < 3 && key('ss-quiet', 'Add a photo', startCamera), key('ss-quiet', 'Scan again', scanAgain),
        key('ss-quiet', 'Cancel', () => close('cancelled'))), seen);
    updateSend();
    paintTaken();
  }

  const chosen = () => photos.filter(photo => photo.included);
  const mayBeSent = () => chosen().length > 0 && chosen().length <= 3 && Boolean(agreed.whole && agreed.consent && options.canSend());
  function updateSend() {
    if (!ui?.send) return;
    const count = chosen().length;
    ui.send.disabled = !mayBeSent();
    write(ui.send, count > 1 ? `Send ${count} photos` : 'Send 1 photo');
    toggle(ui.oneNote, count === 1);
  }

  // "Every chosen photo shows the whole class" was said about other photos: it has to be said again.
  function unsure() { agreed.whole = false; if (ui.whole) ui.whole.checked = false; }
  // The guide keeps its own list of the views, in the same order.
  function forgetView(photo) {
    if (!photo.known) return;
    guide?.forget(photos.filter(one => one.known).indexOf(photo));
    photo.known = false;
  }
  function drop(photo) {
    forgetView(photo);
    photos = photos.filter(one => one !== photo);
    if (replacing === photo) replacing = null;
    URL.revokeObjectURL(photo.url);
    unsure();
  }
  function takeAgain(photo) {
    if (state !== 'review') return;
    replacing = photo;
    if (photo.known) guide?.setAside(photos.filter(one => one.known).indexOf(photo));  // the same place is right for it now
    photo.known = false;
    startCamera();
  }

  function scanAgain() {
    if (!NEXT[state].includes('permission')) return;
    [...photos, ...details].forEach(({url: address}) => URL.revokeObjectURL(address));
    photos = []; details = []; agreed = {}; looked = {}; answer = null; guide = null; replacing = null; scanMs = 0;
    Object.values(ui.sides).forEach(button => { delete button.dataset.seen; });
    startCamera();
  }

  function showLarge(photo, title, opener) {
    const box = makeNode('div', 'ss-large'), image = makeNode('img'), shut = key('ss-round', '', closeLarge);
    image.src = photo.url; image.alt = title;
    shut.setAttribute('aria-label', 'Close the large picture');
    shut.append(icon('<path d="M6 6l12 12M18 6 6 18"/>'));
    box.append(image, shut);
    ui.large = {box, opener};
    ui.root.append(box);
    shut.focus();
  }
  function closeLarge() {
    const {box, opener} = ui.large;
    ui.large = null;
    box.remove();
    if (opener.isConnected) opener.focus();
  }

  /* ---- Sending: one request, whatever is tapped ---- */
  async function submit() {
    if (!mayBeSent() || !go('submitting')) return;
    const mine = run += 1, started = performance.now(), files = chosen().map(({file}, i) => asFile(file, `class-${i + 1}.jpg`));
    const wheel = makeNode('div', 'ss-wheel');
    wheel.setAttribute('aria-hidden', 'true');
    showPage('Counting…', wheel, text(files.length === 1 ? 'The photo is on its way. It can take a minute.' : 'The photos are on their way. It can take a minute.', 'ss-lead'),
      row(key('ss-quiet', 'Cancel', () => { if (performance.now() - started > 600) close('cancelled'); })), text('After you cancel, photos that have already arrived may still be counted.', 'ss-soft'));
    stopSending = new AbortController();
    let reply;
    try { reply = await options.send(files, {signal: stopSending.signal}); }
    catch (error) { reply = {ok: false, status: 0, data: {detail: error.message}}; }
    if (mine !== run) return;  // closed meanwhile
    stopSending = null;
    sendMs = performance.now() - started;
    if (reply.ok && Array.isArray(reply.data?.counts) && go('result')) { answer = reply.data; return showResult(); }
    trouble = {camera: false, reply};
    if (go('recovery')) showTrouble();
  }

  function showResult() {
    const box = makeNode('div', 'ss-number'), one = answer.counts.length === 1, here = options.checkedIn();
    box.append(makeNode('strong', '', String(answer.median)), makeNode('span', '', 'people, by estimate'));
    const facts = makeNode('dl', 'ss-numbers'), fact = (name, value) => { const cell = makeNode('div'); cell.append(makeNode('dt', '', name), numberText('dd', '', value)); facts.append(cell); };
    if (!one) fact('Range', `${answer.min}-${answer.max}`);
    if (here !== null) fact('Checked in', String(here));
    showPage('The estimate is ready', box, facts.children.length > 0 && facts, !one && text(photoCountsText(answer.counts)),
      text(photoVerdict(answer), answer.disagree ? 'ss-warn' : 'ss-strong'),
      text('Sharp photos do not make the number exact. Your own headcount decides.'),
      options.phone && text("The estimate is on the lecturer's screen."),
      row(key('ss-main', options.phone ? 'Finish' : 'Finish and type my headcount', () => closeThen('done', options.phone ? null : options.byHand)), key('ss-quiet', 'Scan again', scanAgain)),
      text(`Scan: ${seconds(scanMs)} sec · Count: ${seconds(sendMs)} sec`, 'ss-soft'));
    say(`Estimate: ${answer.median}`);
  }
  const seconds = ms => Math.max(1, Math.round(ms / 1000));

  /* ---- When something goes wrong: what happened, what is kept, and what can be done ---- */
  function showTrouble() {
    const hand = key('ss-quiet', 'Count by hand', byHand), shut = key('ss-quiet', 'Close', () => close('closed'));
    if (trouble.camera) {
      const [title, words, again] = CAMERA_PROBLEMS[trouble.why], kept = photos.length > 0;
      const back = kept && key(again ? 'ss-quiet' : 'ss-main', 'Look at the photos', openReview);
      return showPage(title, text(kept ? words : words.replace(' Your photos are still here.', ''), 'ss-lead'), row(again && key('ss-main', again, startCamera), back, hand, shut));
    }
    const {status = 0, data = {}} = trouble.reply, late = data.code === 'TIMEOUT' || /took too long/.test(data.detail || '');
    const again = !NO_RETRY.includes(data.code) && ![401, 403, 404, 409, 413, 422].includes(status) && options.canSend();
    const title = data.code === 'BUSY' ? 'The photos were not sent' : late ? 'No answer yet' : status === 0 ? 'No connection to SmartClass' : 'The photos were not counted';
    const words = status === 0 && !late && data.code !== 'BUSY' ? 'Check your internet connection and try again.' : data.detail || 'Try again, or count by hand.';
    showPage(title, text(words, 'ss-lead'), again && text('Your photos are still here.'),
      row(again && key('ss-main', 'Send again', submit), again && key('ss-quiet', 'Look at the photos', openReview), hand, shut));
  }

  /* ---- Words for a screen reader, and aloud for whoever asked for it ---- */
  function say(words) {
    if (!words || words === said && !toSay) return;
    toSay = words;
    if (sayTimer) return;
    sayTimer = setTimeout(() => {
      sayTimer = 0;
      if (!ui || !toSay || toSay === said) { toSay = ''; return; }
      said = toSay; toSay = ''; saidAt = performance.now();
      ui.live.textContent = said;
      if (speaking && CAMERA.includes(state)) speak(said);
    }, saidAt ? Math.max(150, saidAt + SPEAK_EVERY_MS - performance.now()) : 150);
  }
  // Only a voice of the device itself: some voices send the text to another company.
  const voiceOf = () => window.speechSynthesis?.getVoices().find(voice => voice.localService && voice.lang.toLowerCase().replace('_', '-').replace(/^iw/, 'he').startsWith(SC_I18N.lang));
  function offerVoice() { if (ui) toggle(ui.voice, Boolean(voiceOf())); }
  function speak(words) {
    const voice = voiceOf();
    if (!voice) return;
    const line = new SpeechSynthesisUtterance(SC_I18N.t(words));
    line.voice = voice; line.lang = voice.lang;
    speechSynthesis.cancel();
    speechSynthesis.speak(line);
  }
  function silence() { if (speaking) speechSynthesis.cancel(); speaking = false; }
  function switchVoice() {
    if (speaking) silence(); else { speaking = true; speak(ui.words.dataset.text || 'Smart scan'); }
    ui.voice.setAttribute('aria-pressed', String(speaking));
  }

  /* ---- Keys, Back, and leaving the page ---- */
  const above = () => document.querySelector('.join-overlay:not(.hidden)');  // a question of the page stands on top
  function onKey(event) {
    if (above()) return;
    if (event.key === 'Escape') {
      event.preventDefault(); event.stopImmediatePropagation();
      if (!event.repeat) { if (ui.large) closeLarge(); else close('escape'); }
    } else if (event.key === 'Tab') {
      const box = ui.large?.box || ui.root, items = [...box.querySelectorAll('button, input')].filter(node => !node.disabled && node.offsetParent);
      const at = items.indexOf(document.activeElement), next = event.shiftKey ? (at <= 0 ? items.length - 1 : null) : (at < 0 && document.activeElement !== ui.root && !ui.page.contains(document.activeElement) || at === items.length - 1 ? 0 : null);
      event.stopImmediatePropagation();
      if (next !== null && items.length) { event.preventDefault(); items[next].focus(); }
    }
  }
  function onFocus(event) { if (ui && !ui.root.contains(event.target) && !above()) (ui.large?.box.querySelector('button') || ui.close).focus({preventScroll: true}); }
  function onHidden() { if (document.hidden) { silence(); ui.voice.setAttribute('aria-pressed', 'false'); lost('paused'); } }
  const onGone = () => close('page hidden'), onLeave = () => close('left the lecture');
  function listen(on) {
    if (watching === on) return;
    watching = on;
    const change = on ? 'addEventListener' : 'removeEventListener';
    document[change]('keydown', onKey, true);
    document[change]('focusin', onFocus);
    document[change]('visibilitychange', onHidden);
    window[change]('pagehide', onGone);
    ['sc:leave', 'sc:lecture'].forEach(name => document[change](name, onLeave));
    window.speechSynthesis?.[change]?.('voiceschanged', offerVoice);
  }

  /* Back closes the scan and the page stays. The lecturer page is one of many pages in the history, so its entry is put back
     (as app.js does for its own windows). The phone page may be the only one, so the scan gets an entry of its own. */
  let ownEntry = false;
  const pageEntry = () => (typeof lastState === 'undefined' ? null : lastState);
  function enterHistory() {
    if (!options.phone || ownEntry) return;
    ownEntry = true;
    if (!leavingPage) history.pushState({smartscan: true}, '');
  }
  function leaveHistory(reason) {
    if (!ownEntry) return;
    ownEntry = false;
    if (reason !== 'back' && reason !== 'page hidden' && !leavingPage) { leavingPage = true; history.back(); }
  }
  window.addEventListener('popstate', event => {
    if (leavingPage) {  // our own step back after closing
      leavingPage = false;
      event.stopImmediatePropagation();
      if (ownEntry) history.pushState({smartscan: true}, '');  // opened again before it arrived
      return;
    }
    if (!isOpen() || above()) return;
    event.stopImmediatePropagation();
    if (!options.phone) history.pushState(pageEntry(), '');
    else if (ui.large) history.pushState({smartscan: true}, '');
    if (ui.large) closeLarge(); else close('back');
  });

  return {open, close, isOpen, sending: () => state === 'submitting',
    // The server said a last no: nothing can be sent from here, and the reason stays on the screen.
    refused: () => state === 'recovery' && !trouble?.camera && NO_RETRY.includes(trouble?.reply.data?.code), get state() { return state; }, NEXT};
})();
