/* Smart scan: the lecturer only points the camera. It takes the whole class from the middle and from a step to each side, moves closer to
   the back rows, and shows all the time what is missing (guide.js decides). Then the lecturer looks at the photos and presses Send once.
   The number is an estimate and the lecturer's own headcount decides: nothing here writes a headcount or approves anything.
   The live picture is analysed on this device (measure.js, guide.js, detector.js). */
const SmartScan = (() => {
  const SAVED_MS = 1000, SPEAK_EVERY_MS = 3000, NO_PICTURE_MS = 8000, CAMERA_MS = 6000, MAX_BLURRED = 3, MAX_FAILED = 3;
  // What may follow each state. Every other step is ignored, so a second tap or a late answer cannot do anything.
  const NEXT = {
    idle: ['intro'],
    intro: ['permission', 'cancelled'],
    permission: ['warming', 'recovery', 'cancelled'],
    warming: ['scanning', 'recovery', 'cancelled'],
    scanning: ['captured', 'review', 'recovery', 'cancelled'],
    captured: ['scanning', 'review', 'recovery', 'cancelled'],
    review: ['permission', 'submitting', 'cancelled'],
    submitting: ['result', 'recovery', 'cancelled'],
    result: ['permission', 'cancelled'],
    recovery: ['permission', 'submitting', 'review', 'cancelled'],
    cancelled: ['idle']
  };
  const LIVE = ['scanning', 'captured'], CAMERA = ['permission', 'warming', ...LIVE];

  // One short instruction for each code of the guide. Left and right are those of the person who holds the camera.
  const CUES = {
    steady: 'Hold steady', slower: 'Move more slowly', fit: 'Not everyone fits. Step back a little',
    'pan left': 'Turn slightly left. Someone is cut off there', 'pan right': 'Turn slightly right. Someone is cut off there',
    'tilt up': 'Tilt up slightly. Someone is cut off there', 'tilt down': 'Tilt down slightly. Someone is cut off there',
    more_light: 'The picture is dark. Turn on more light', less_light: 'The picture is too bright. Turn away from the window',
    focus: 'Wait until the picture is sharp', texture: 'Point the camera at the class', look: 'Point the camera at the class',
    rotate: 'Turn the phone back, the way it was in the first photo', hold: 'Good. Hold still, taking the photo',
    'step left': 'Take one step to the left, and point at the whole class', 'step right': 'Take one step to the right, and point at the whole class',
    far_right: 'Take two steps to the right, and point at the whole class',
    aim_back: 'The camera moved closer. Point it at the last rows', walk_back: 'Walk a few steps closer and point at the last rows'
  };
  const STEPS = {middle: 'the whole class from the middle', left: 'from the left', right: 'from the right', back: 'the back rows'};
  const TITLES = {middle: 'The whole class', left: 'From the left', right: 'From the right', back: 'The back rows'};
  const VIEWS = {middle: 'middle', left: 'side', right: 'side', back: 'back'};  // what the server is told about each photo
  const MARKS = {left: 'Someone may be cut off on the left', right: 'Someone may be cut off on the right',
    top: 'Someone may be cut off at the top', bottom: 'Someone may be cut off at the bottom',
    close: 'Not everyone may be in the picture', dark: 'The picture is dark, so people may be missed', bright: 'The picture is too bright, so people may be missed'};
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
  let photos = [];                    // {file, url, stop, marks, blurred}, in the order of the stops
  let blurred = 0, failed = 0, hint = null;  // hint: {words, until}, said before the instruction of the guide
  let view = null, trouble = null, answer = null, watching = false;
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

  // The class from above: the last row on top, and the three places of the phone below. Left on the screen is left in the room, in every language.
  const MAP = (() => {
    const row = (y, seats, stop = '') => `<g ${stop && `data-stop="${stop}"`}>${seats.map(x => `<circle cx="${x}" cy="${y}" r="4"/>`).join('')}</g>`;
    const phone = (x, stop) => `<g data-stop="${stop}"><rect x="${x - 6}" y="60" width="12" height="19" rx="3"/></g>`;
    return `<svg viewBox="0 0 120 84">${row(8, [15, 33, 51, 69, 87, 105], 'back')}${row(24, [24, 42, 60, 78, 96])}${row(40, [33, 51, 69, 87])}${phone(22, 'left')}${phone(60, 'middle')}${phone(98, 'right')}</svg>`;
  })();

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
    const taken = makeNode('div', 'ss-taken');
    taken.setAttribute('role', 'img');
    taken.append(...Object.keys(STEPS).map(() => makeNode('i')));
    const voice = key('ss-round', '', switchVoice);
    voice.setAttribute('aria-label', 'Read the instructions aloud'); voice.setAttribute('aria-pressed', 'false'); voice.hidden = true;
    voice.append(icon('<path d="M4 10v4h4l5 4V6L8 10zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>'));
    top.append(close, name, taken, voice);

    const cam = makeNode('div', 'ss-camera'), stage = makeNode('div', 'ss-stage'), panel = makeNode('div', 'ss-panel');
    const frame = makeNode('div', 'ss-frame'), bar = makeNode('i');
    frame.append(bar);
    stage.append(video, frame);
    const cue = makeNode('div', 'ss-cue'), arrow = icon('<path d="M4 12h15M13 5.5 19.5 12 13 18.5"/>'), words = makeNode('p');
    arrow.classList.add('ss-arrow');
    cue.append(arrow, words);
    const where = makeNode('div', 'ss-where'), map = makeNode('div', 'ss-map'), step = makeNode('p', 'ss-step'), small = makeNode('p', 'ss-note');
    map.innerHTML = MAP;
    map.setAttribute('aria-hidden', 'true');  // the line beside it says the same
    where.append(map, step);
    const keys = {skip: key('ss-quiet', 'Skip this step', () => { if (state === 'scanning' && !grabbing && guide.skip()) { hint = null; look(); } }), hand: key('ss-quiet', 'Count by hand', byHand)};
    const actions = makeNode('div', 'ss-actions');
    actions.append(...Object.values(keys));
    panel.append(cue, where, small, actions);
    cam.append(stage, panel);
    const sheet = makeNode('div', 'ss-sheet'), page = makeNode('div', 'ss-page');
    sheet.append(page);
    root.append(top, cam, sheet, live);
    return {root, video, live, close, taken, voice, stage, frame, bar, cue, arrow, words, map, step, small, keys, sheet, page, large: null};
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
    guide = null; view = trouble = answer = null;
    photos = []; scanMs = sendMs = scanStarted = 0; said = toSay = note = '';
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
    facts.append(...['The live picture stays on this device.', 'The photos go to Gemini only after you press Send. SmartClass does not store them.',
      'No face recognition.', 'Sending the photos also closes check-in.'].map(line => makeNode('li', '', line)));
    const start = (className, words) => key(className, words, () => startCamera());
    const desk = options.handoff && !matchMedia('(pointer: coarse)').matches;
    showPage('Point the camera, and the rest happens by itself',
      text('Stand in the middle, where you see everyone. The screen says where to point, and the photos are taken without a button.', 'ss-lead'), facts,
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
    photos.forEach(({url: address}) => URL.revokeObjectURL(address));
    if (analysis) analysis.canvas.width = analysis.canvas.height = 0;
    photos = []; guide = detector = camera = analysis = view = answer = null; options = {}; ui = null;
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
    view = view && {...view, cue: null, progress: 0};  // the same step goes on after a pause
    hint = null; note = ''; blurred = failed = 0;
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
    scanStarted = performance.now();
    if (guide) guide.interrupted();  // the photos that were taken stay, the views are new
    else guide = createScanGuide({mirrored: camera.mirrored});
    loadDetector(mine);
    lastPicture = performance.now();
    watchTimer = setInterval(watch, 2000);
    go('scanning');
    paint();
    nextPicture();
  }

  function stopCamera() {
    clearTimeout(loopTimer); clearTimeout(savedTimer); clearInterval(watchTimer);
    camera?.stop();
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
    if (!grabbing && !zooming && videoWidth) {
      try {
        const w = ScanMeasure.WIDTH, h = Math.max(1, Math.round(w * videoHeight / videoWidth));
        analysis ||= document.createElement('canvas').getContext('2d', {willReadFrequently: true});
        if (analysis.canvas.width !== w || analysis.canvas.height !== h) Object.assign(analysis.canvas, {width: w, height: h});
        analysis.drawImage(ui.video, 0, 0, w, h);
        const seen = guide.see({time: started, luma: ScanMeasure.luma(analysis.getImageData(0, 0, w, h).data, w, h), w, h, people,
          detecting: ['idle', 'loading', 'ready'].includes(detector?.state), zoomed: camera.zoomed, zoomable: camera.canZoom, paused: state === 'captured'});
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
    if (seen.stop !== view?.stop) blurred = 0;
    view = seen;
    if (state === 'captured') return;  // the last photo is still on the screen
    if (seen.done) return openReview();
    if (seen.capture) takePhoto();
    else if (seen.closer && !camera.zoomed) moveCloser();
    paint();
  }

  // A camera that never answers must not hold the scan.
  const soon = work => Promise.race([work, new Promise((_, stop) => setTimeout(stop, CAMERA_MS, new Error('no answer from the camera')))]);

  async function moveCloser() {
    const mine = run;
    zooming = true;
    people = null;
    await soon(camera.zoomIn()).catch(() => camera.giveUpZoom());
    if (mine === run) zooming = false;
  }

  // Only to guide the framing. It never says how many people there are.
  async function findPeople() {
    if (detecting || zooming || detector?.state !== 'ready') { if (detector?.state === 'off') note = 'detector'; return; }
    const mine = run, scene = () => `${zooming} ${camera?.zoomed}`, before = scene();
    detecting = true;
    try {
      const found = await detector.detect(await createImageBitmap(ui.video));
      if (mine === run) people = found && before === scene() ? found.people : null;  // what a zoomed picture cuts says nothing about the wide one
    } catch (error) { console.warn('Smart scan could not look for people:', error); }
    if (mine === run) detecting = false;
  }

  const asFile = (blob, name) => new File([blob], name, {type: 'image/jpeg'});

  // The small pictures of the guide cannot show a slight blur, so the full one is looked at too. After a few tries the lecturer decides.
  function isSharp(canvas) {
    try { return ScanMeasure.stillIsSharp?.(canvas, canvas.width, canvas.height) !== false; } catch (error) { return true; }
  }

  async function takePhoto() {
    if (grabbing) return;
    const mine = run;
    grabbing = true;
    let file = null, sharp = true, blob = null;
    try {
      blob = await soon(camera.still(canvas => { sharp = isSharp(canvas); return sharp || blurred >= MAX_BLURRED; }));
      if (blob) file = asFile(blob, `class-${photos.length + 1}.jpg`);
    } catch (error) { console.warn('Smart scan could not take a photo:', error); }
    if (mine !== run) return;
    grabbing = false;
    if (!file) {
      if (!sharp) { blurred += 1; hint = {words: CUES.steady, until: performance.now() + 1800}; }
      else if ((failed += 1) >= MAX_FAILED) return lost('failed');
      guide.missed();
      return;
    }
    const taken = guide.took();
    if (!taken || !go('captured')) return;
    photos.push({file, url: url(file), ...taken, blurred: !sharp});
    blurred = failed = 0; hint = null;
    navigator.vibrate?.(60);
    paint();
    savedTimer = setTimeout(() => { if (mine === run && state === 'captured' && go('scanning')) look(); }, SAVED_MS);  // the next step at once, and not the old words
  }

  /* ---- Drawing the camera screen. It only changes what is different, so the focus and the taps stay. ---- */
  function instruction() {
    if (state === 'permission') return ['Allow the camera when the browser asks', null];
    if (state === 'warming') return ['Opening the camera…', null];
    if (state === 'captured') return [`✓ Photo ${photos.length} is ready`, null];
    if (zooming) return ['The camera is moving closer', null];
    if (hint && performance.now() < hint.until) return [hint.words, null];
    const {cue, plan} = view || {};
    if (!cue) return [CUES.look, null];
    if (cue.code === 'step' && cue.direction === 'right' && plan.left === 'done') return [CUES.far_right, 'right'];  // from the left side to the right one
    const directed = CUES[`${cue.code} ${cue.direction}`];  // an arrow is drawn only beside words that say the same side
    return directed ? [directed, cue.direction] : [CUES[cue.code], null];
  }

  function paint() {
    if (!ui || !CAMERA.includes(state)) return;
    const [words, direction] = instruction(), stop = view?.stop || 'middle', code = view?.cue?.code;
    const good = state === 'captured' || state === 'scanning' && !zooming && view?.progress > 0;
    write(ui.words, words);
    toggle(ui.arrow, Boolean(direction));
    if (direction) ui.cue.dataset.direction = direction; else delete ui.cue.dataset.direction;
    ui.cue.dataset.kind = good ? 'good' : '';
    ui.frame.dataset.kind = good ? 'good' : state === 'scanning' && ['pan', 'tilt', 'fit', 'more_light', 'less_light', 'focus', 'slower', 'rotate'].includes(code) ? 'fix' : '';
    ui.bar.style.transform = `scaleX(${state === 'captured' ? 1 : good ? view.progress : 0})`;
    paintMap(stop);
    write(ui.small, note === 'detector' ? 'Person detection is not available on this device. Check by yourself that everyone is in the picture.' : '');
    toggle(ui.keys.skip, state === 'scanning' && stop !== 'middle');
    toggle(ui.keys.hand, !(state === 'scanning' && stop !== 'middle'));
    [...ui.taken.children].forEach((slot, i) => {
      const address = photos[i]?.url || '';
      if (slot.dataset.url === address) return;
      slot.dataset.url = address;
      slot.style.backgroundImage = address ? `url("${address}")` : '';
    });
    ui.taken.setAttribute('aria-label', `Photos: ${photos.length} of 4`);
    say(words);
  }

  function paintMap(stop) {
    const names = Object.keys(STEPS), plan = view?.plan || {};
    // A photo that was just taken is done on the map at once, before the guide sees the next picture.
    const done = name => photos.some(photo => photo.stop === name);
    ui.map.querySelectorAll('[data-stop]').forEach(({dataset}) => {
      const name = dataset.stop, now = done(name) ? 'done' : plan[name] === 'skipped' ? 'skipped' : name === stop && state !== 'captured' ? 'now' : 'todo';
      if (dataset.now !== now) dataset.now = now;
    });
    if (state !== 'captured') write(ui.step, `Step ${names.indexOf(stop) + 1} of 4: ${STEPS[stop]}`);
  }

  /* ---- Looking at the photos before they are sent ---- */
  function openReview() {
    if (LIVE.includes(state) ? !photos.length || grabbing : state !== 'recovery') return;
    if (!go('review')) return;
    run += 1;
    clearTimeout(savedTimer);
    stopCamera();
    keepTime();
    drawReview();
  }

  function picture(photo, title) {
    const button = key('ss-picture', '', () => showLarge(photo, title, button)), image = makeNode('img');
    button.setAttribute('aria-label', `${title}, show larger`);
    image.src = photo.url; image.alt = '';
    button.append(image);
    return button;
  }

  const hasBase = () => photos.some(({stop}) => stop === 'middle');
  const mayBeSent = () => hasBase() && options.canSend();

  function drawReview() {
    const list = makeNode('ol', 'ss-photos');
    list.append(...photos.map(photo => {
      const item = makeNode('li'), title = TITLES[photo.stop], base = photo.stop === 'middle';
      item.append(makeNode('h4', '', title), picture(photo, title),
        ...photo.marks.map(mark => text(MARKS[mark], 'ss-warn')), photo.blurred ? text('This photo may be a little blurred', 'ss-warn') : '',
        base ? '' : row(key('ss-quiet ss-small', 'Remove', () => { drop(photo); drawReview(); })));  // without the first photo there is nothing to count
      return item;
    }));
    const send = key('ss-main', 'Everyone is in the first photo. Send', submit);
    send.disabled = !mayBeSent();
    showPage('Is everyone in the first photo?',
      text('The first photo is counted. The others help to see who was hidden.', 'ss-lead'), list,
      text('By sending you confirm that the class was told about the photos and agreed.', 'ss-soft'),
      !options.canSend() && text('This starts to work when the site has a Gemini key. Until then, count by hand.', 'ss-warn'),
      row(send, key('ss-quiet', 'Scan again', scanAgain), key('ss-quiet', 'Count by hand', byHand)));
  }

  function drop(photo) {
    photos = photos.filter(one => one !== photo);
    URL.revokeObjectURL(photo.url);
  }

  function scanAgain() {
    if (!NEXT[state].includes('permission')) return;
    photos.forEach(({url: address}) => URL.revokeObjectURL(address));
    photos = []; answer = view = null; guide = null; scanMs = 0;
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
    const mine = run += 1, started = performance.now(), files = photos.map(({file}) => file), views = photos.map(({stop}) => VIEWS[stop]);
    const wheel = makeNode('div', 'ss-wheel');
    wheel.setAttribute('aria-hidden', 'true');
    showPage('Counting…', wheel, text(files.length === 1 ? 'The photo is on its way. It can take a minute.' : 'The photos are on their way. It can take a minute.', 'ss-lead'),
      row(key('ss-quiet', 'Cancel', () => { if (performance.now() - started > 600) close('cancelled'); })), text('After you cancel, photos that have already arrived may still be counted.', 'ss-soft'));
    stopSending = new AbortController();
    let reply;
    try { reply = await options.send(files, {signal: stopSending.signal, views}); }
    catch (error) { reply = {ok: false, status: 0, data: {detail: error.message}}; }
    if (mine !== run) return;  // closed meanwhile
    stopSending = null;
    sendMs = performance.now() - started;
    if (reply.ok && Array.isArray(reply.data?.counts) && go('result')) { answer = reply.data; return showResult(); }
    trouble = {camera: false, reply};
    if (go('recovery')) showTrouble();
  }

  function showResult() {
    const box = makeNode('div', 'ss-number'), here = options.checkedIn();
    box.append(makeNode('strong', '', String(answer.median)), makeNode('span', '', 'people, by estimate'));
    const facts = makeNode('dl', 'ss-numbers'), cell = makeNode('div');
    cell.append(makeNode('dt', '', 'Checked in'), numberText('dd', '', String(here)));
    facts.append(cell);
    showPage('The estimate is ready', box, here !== null && facts,
      text(photos.length === 1 ? 'One number, from one photo.' : `One number, from ${photos.length} photos together. The numbers were not added.`),
      text('It can still miss people. Your own headcount decides.', 'ss-strong'),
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
      const back = hasBase() && key(again ? 'ss-quiet' : 'ss-main', 'Look at the photos', openReview);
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
