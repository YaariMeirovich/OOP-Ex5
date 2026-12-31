/* The guided photo of the class: one photo of everyone. A thin frame around the live picture is red while something is wrong, with the reason
   beside it, and green when the picture is approved (guide.js decides). Then the photo is taken, the lecturer looks at it and presses Send once.
   The number is an estimate and the lecturer's own headcount decides: nothing here writes a headcount or approves anything.
   The live picture is analysed on this device (measure.js, guide.js, detector.js). */
const SmartScan = (() => {
  const SAVED_MS = 700, SPEAK_EVERY_MS = 3000, NO_PICTURE_MS = 8000, CAMERA_MS = 6000, MAX_BLURRED = 3, MAX_FAILED = 3;
  // What may follow each state. Every other step is ignored, so a second tap or a late answer cannot do anything.
  const NEXT = {
    idle: ['intro'],
    intro: ['permission', 'cancelled'],
    permission: ['warming', 'recovery', 'cancelled'],
    warming: ['scanning', 'recovery', 'cancelled'],
    scanning: ['captured', 'permission', 'recovery', 'cancelled'],
    captured: ['review', 'cancelled'],
    review: ['permission', 'submitting', 'cancelled'],
    submitting: ['result', 'recovery', 'cancelled'],
    result: ['permission', 'cancelled'],
    recovery: ['permission', 'submitting', 'review', 'cancelled'],
    cancelled: ['idle']
  };
  const LIVE = ['scanning', 'captured'], CAMERA = ['permission', 'warming', ...LIVE];

  // One short instruction for each code of the guide. Left and right are those of the person who holds the camera.
  const CUES = {
    steady: 'Hold steady', slower: 'Move more slowly', fit: 'Not the whole class is in the picture. Step back a little',
    'pan left': 'Not the whole class is in the picture. Turn slightly left', 'pan right': 'Not the whole class is in the picture. Turn slightly right',
    'tilt up': 'Not the whole class is in the picture. Tilt up slightly', 'tilt down': 'Not the whole class is in the picture. Tilt down slightly',
    more_light: 'The picture is dark. Turn on more light', less_light: 'The picture is too bright. Turn away from the window',
    focus: 'The picture is blurred. Hold the camera still', texture: 'Point the camera at the class', look: 'Point the camera at the class',
    hold: 'The picture is good. Hold still, taking the photo'
  };
  const MARKS = {left: 'Someone may be cut off on the left', right: 'Someone may be cut off on the right',
    top: 'Someone may be cut off at the top', bottom: 'Someone may be cut off at the bottom',
    close: 'Not everyone may be in the picture', dark: 'The picture is dark, so people may be missed', bright: 'The picture is too bright, so people may be missed'};
  // Why the scan stopped: title, text, and whether the camera can be tried again.
  const CAMERA_PROBLEMS = {
    paused: ['The camera is paused', 'The camera was turned off while you were away.', 'Open the camera again'],
    ended: ['The camera stopped', 'Another app may be using it.', 'Try again'],
    blocked: ['The camera is blocked', 'Allow the camera for this site in the browser settings, then try again.', 'Try again'],
    busy: ['The camera did not start', 'Another app may be using it. Close it and try again.', 'Try again'],
    failed: ['The camera did not start', 'Try again, or choose a photo file on the page.', 'Try again'],
    missing: ['No camera was found', 'Take the photo with a phone, or choose a photo file on the page.', null],
    insecure: ['The camera cannot open on this page', 'Browsers allow it only on HTTPS. Choose a photo file on the page instead.', null]
  };
  const NO_RETRY = ['AI_NOT_CONFIGURED', 'PHOTO_LINK_INVALID', 'ENDED', 'APPROVED', 'RESTARTED', 'REPLACED', 'PHOTO_INVALID', 'PHOTO_SIZE', 'CONSENT_REQUIRED'];

  let state = 'idle', run = 0, options = {}, ui = null;
  let camera = null, guide = null, detector = null, analysis = null;
  let photo = null;                   // {file, url, marks, blurred}
  let blurred = 0, failed = 0, hint = null;  // hint: {words, until}, said before the instruction of the guide
  let view = null, trouble = null, answer = null, watching = false;
  let scanStarted = 0, scanMs = 0, sendMs = 0, stopSending = null;
  let grabbing = false, detecting = false, people = null, failures = 0, lastPicture = 0;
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

    const top = makeNode('header', 'ss-top'), name = makeNode('h2', '', 'Photo of the class'), close = key('ss-round', '', () => SmartScan.close('closed'));
    name.id = 'ss-name';
    close.setAttribute('aria-label', 'Close the camera window');
    close.append(icon('<path d="M6 6l12 12M18 6 6 18"/>'));
    const voice = key('ss-round', '', switchVoice);
    voice.setAttribute('aria-label', 'Read the instructions aloud'); voice.setAttribute('aria-pressed', 'false'); voice.hidden = true;
    voice.append(icon('<path d="M4 10v4h4l5 4V6L8 10zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>'));
    top.append(close, name, voice);

    const cam = makeNode('div', 'ss-camera'), stage = makeNode('div', 'ss-stage'), panel = makeNode('div', 'ss-panel');
    const frame = makeNode('div', 'ss-frame'), bar = makeNode('i');
    frame.append(bar);
    stage.append(video, frame);
    const cue = makeNode('div', 'ss-cue'), arrow = icon('<path d="M4 12h15M13 5.5 19.5 12 13 18.5"/>'), words = makeNode('p');
    arrow.classList.add('ss-arrow');
    cue.append(arrow, words);
    const small = makeNode('p', 'ss-note');
    const keys = {now: key('ss-quiet', 'Take the photo anyway', () => { if (state === 'scanning' && !grabbing) { guide.force(); hint = null; look(); } }), hand: key('ss-quiet', 'Count by hand', byHand)};
    const actions = makeNode('div', 'ss-actions');
    actions.append(...Object.values(keys));
    const picker = makeNode('label', 'ss-picker'), cameras = makeNode('select');
    picker.hidden = true;
    cameras.addEventListener('change', () => switchCamera(cameras.value));
    picker.append(makeNode('span', '', 'Camera'), cameras);
    panel.append(cue, small, picker, actions);
    cam.append(stage, panel);
    const sheet = makeNode('div', 'ss-sheet'), page = makeNode('div', 'ss-page');
    sheet.append(page);
    root.append(top, cam, sheet, live);
    return {root, video, live, close, voice, stage, frame, bar, cue, arrow, words, small, picker, cameras, keys, sheet, page, large: null};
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
    photo = null; scanMs = sendMs = scanStarted = 0; said = toSay = note = '';
    go('intro');
    document.getElementById('app-toast')?.classList.remove('show');  // an earlier message is about the page behind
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
    facts.append(...['The photo goes to Gemini only after you press Send. SmartClass does not store it.',
      'No face recognition.', 'Sending the photo also closes check-in.'].map(line => makeNode('li', '', line)));
    const start = (className, words) => key(className, words, () => startCamera());
    const desk = options.handoff && !matchMedia('(pointer: coarse)').matches;
    showPage('One photo of the whole class',
      text('Stand where you see everyone. The frame is red while something is wrong, and says what. When it turns green, the photo is taken by itself.', 'ss-lead'), facts,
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
    drop();
    if (analysis) analysis.canvas.width = analysis.canvas.height = 0;
    guide = detector = camera = analysis = view = answer = null; options = {}; ui = null;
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
    view = null;
    hint = null; note = ''; blurred = failed = 0;
    people = null; failures = 0; grabbing = detecting = false;
    camera ||= createScanCamera(ui.video, {ended: () => lost('ended')});
    ui.root.focus({preventScroll: true});
    paint();
    try { await camera.start(chosenCamera()); }
    catch (error) {
      if (mine === run && error.code !== 'blocked') rememberCamera(null);  // so that Try again is not stuck on a camera that does not work
      if (mine === run) lost(CAMERA_PROBLEMS[error.code] ? error.code : 'failed');
      return;
    }
    if (mine !== run || !go('warming')) return;
    ui.root.classList.toggle('is-mirrored', camera.mirrored);
    scanStarted = performance.now();
    if (guide) guide.interrupted();
    else guide = createScanGuide({mirrored: camera.mirrored});
    loadDetector(mine);
    lastPicture = performance.now();
    watchTimer = setInterval(watch, 2000);
    go('scanning');
    listCameras();
    paint();
    nextPicture();
  }

  /* A computer can have more than one camera, such as its own and one on a cable. A phone always opens the rear one. */
  const CAMERA_KEY = 'smartclass-class-camera';
  function chosenCamera() { try { return localStorage.getItem(CAMERA_KEY); } catch (error) { return null; } }
  function rememberCamera(id) { try { if (id) localStorage.setItem(CAMERA_KEY, id); else localStorage.removeItem(CAMERA_KEY); } catch (error) { /* only a convenience */ } }

  async function listCameras() {
    if (!ui || !camera || !LIVE.includes(state) || matchMedia('(pointer: coarse)').matches) return;
    const mine = run, found = await camera.list().catch(() => []);
    if (mine !== run) return;
    toggle(ui.picker, found.length > 1);
    ui.cameras.replaceChildren(...found.map(({id, label}, index) => {
      const option = makeNode('option', '', label.replace(/ \([0-9a-f]{4}:[0-9a-f]{4}\)$/i, '') || `Camera ${index + 1}`);  // Chrome adds the number of the model
      if (label) option.dataset.noTranslate = '';
      option.value = id;
      return option;
    }));
    ui.cameras.value = camera.id;
  }

  function switchCamera(id) {
    if (state !== 'scanning' || grabbing || id === camera.id) { ui.cameras.value = camera.id; return; }
    rememberCamera(id);
    keepTime();
    stopCamera();
    guide = null;  // another camera sees another picture
    startCamera();
  }

  function stopCamera() {
    clearTimeout(loopTimer); clearTimeout(savedTimer); clearInterval(watchTimer);
    camera?.stop();
  }

  // The camera is gone: hidden page, unplugged, or never opened. It opens again only when the person asks.
  function lost(why) {
    if (!CAMERA.includes(state)) return;
    if (state === 'captured') return openReview();  // the photo is already here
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
    if (state === 'scanning' && !grabbing && videoWidth) {
      try {
        const w = ScanMeasure.WIDTH, h = Math.max(1, Math.round(w * videoHeight / videoWidth));
        analysis ||= document.createElement('canvas').getContext('2d', {willReadFrequently: true});
        if (analysis.canvas.width !== w || analysis.canvas.height !== h) Object.assign(analysis.canvas, {width: w, height: h});
        analysis.drawImage(ui.video, 0, 0, w, h);
        const seen = guide.see({time: started, luma: ScanMeasure.luma(analysis.getImageData(0, 0, w, h).data, w, h), w, h, people,
          detecting: ['idle', 'loading', 'ready'].includes(detector?.state)});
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
    if (seen.capture) takePhoto();
    paint();
  }

  // A camera that never answers must not hold the scan.
  const soon = work => Promise.race([work, new Promise((_, stop) => setTimeout(stop, CAMERA_MS, new Error('no answer from the camera')))]);

  // Only to guide the framing. It never says how many people there are.
  async function findPeople() {
    if (detecting || detector?.state !== 'ready') { if (detector?.state === 'off') note = 'detector'; return; }
    const mine = run;
    detecting = true;
    try {
      const found = await detector.detect(await createImageBitmap(ui.video));
      if (mine === run) people = found?.people ?? null;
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
    const mine = run, wanted = view.progress < 1;  // the lecturer asked for it, so it is not refused
    grabbing = true;
    let file = null, sharp = true, blob = null;
    try {
      blob = await soon(camera.still(canvas => { sharp = isSharp(canvas); return sharp || wanted || blurred >= MAX_BLURRED; }));
      if (blob) file = asFile(blob, 'class.jpg');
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
    photo = {file, url: url(file), ...taken, blurred: !sharp};
    hint = null;
    navigator.vibrate?.(60);
    paint();
    savedTimer = setTimeout(() => { if (mine === run) openReview(); }, SAVED_MS);
  }

  /* ---- Drawing the camera screen. It only changes what is different, so the focus and the taps stay. ---- */
  function instruction() {
    if (state === 'permission') return ['Allow the camera when the browser asks', null];
    if (state === 'warming') return ['Opening the camera…', null];
    if (state === 'captured') return ['✓ The photo is ready', null];
    if (hint && performance.now() < hint.until) return [hint.words, null];
    const {cue} = view || {};
    if (!cue) return [CUES.look, null];
    const directed = CUES[`${cue.code} ${cue.direction}`];  // an arrow is drawn only beside words that say the same side
    return directed ? [directed, cue.direction] : [CUES[cue.code], null];
  }

  function paint() {
    if (!ui || !CAMERA.includes(state)) return;
    const [words, direction] = instruction();
    const good = state === 'captured' || state === 'scanning' && view?.progress > 0;
    write(ui.words, words);
    toggle(ui.arrow, Boolean(direction));
    if (direction) ui.cue.dataset.direction = direction; else delete ui.cue.dataset.direction;
    ui.cue.dataset.kind = good ? 'good' : '';
    ui.frame.dataset.kind = good ? 'good' : state === 'scanning' ? 'fix' : '';
    ui.bar.style.transform = `scaleX(${state === 'captured' ? 1 : good ? view.progress : 0})`;
    write(ui.small, note === 'detector' ? 'Person detection is not available on this device. Check by yourself that everyone is in the picture.' : '');
    toggle(ui.keys.now, state === 'scanning');
    say(words);
  }

  /* ---- Looking at the photo before it is sent ---- */
  function openReview() {
    if (!photo || !go('review')) return;
    run += 1;
    clearTimeout(savedTimer);
    stopCamera();
    keepTime();
    drawReview();
  }

  function picture() {
    const button = key('ss-picture', '', () => showLarge(button)), image = makeNode('img');
    button.setAttribute('aria-label', 'Show the photo larger');
    image.src = photo.url; image.alt = '';
    button.append(image);
    return button;
  }

  const mayBeSent = () => Boolean(photo) && options.canSend();

  function drawReview() {
    const send = key('ss-main', 'Everyone is in the photo. Send', submit);
    send.disabled = !mayBeSent();
    showPage('Is everyone in the photo?', picture(),
      ...photo.marks.map(mark => text(MARKS[mark], 'ss-warn')), photo.blurred && text('This photo may be a little blurred', 'ss-warn'),
      text('By sending you confirm that the class was told about the photo and agreed.', 'ss-soft'),
      !options.canSend() && text('This starts to work when the site has a Gemini key. Until then, count by hand.', 'ss-warn'),
      row(send, key('ss-quiet', 'Take again', scanAgain), key('ss-quiet', 'Count by hand', byHand)));
  }

  function drop() {
    if (photo) URL.revokeObjectURL(photo.url);
    photo = null;
  }

  function scanAgain() {
    if (!NEXT[state].includes('permission')) return;
    drop();
    answer = view = null; guide = null; scanMs = 0;
    startCamera();
  }

  function showLarge(opener) {
    const box = makeNode('div', 'ss-large'), image = makeNode('img'), shut = key('ss-round', '', closeLarge);
    image.src = photo.url; image.alt = 'Photo of the class';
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
    const mine = run += 1, started = performance.now();
    const wheel = makeNode('div', 'ss-wheel');
    wheel.setAttribute('aria-hidden', 'true');
    showPage('Counting…', wheel, text('The photo is on its way. It can take a minute.', 'ss-lead'),
      row(key('ss-quiet', 'Cancel', () => { if (performance.now() - started > 600) close('cancelled'); })), text('After you cancel, a photo that has already arrived may still be counted.', 'ss-soft'));
    stopSending = new AbortController();
    let reply;
    try { reply = await options.send(photo.file, {signal: stopSending.signal}); }
    catch (error) { reply = {ok: false, status: 0, data: {detail: error.message}}; }
    if (mine !== run) return;  // closed meanwhile
    stopSending = null;
    sendMs = performance.now() - started;
    if (reply.ok && Number.isInteger(reply.data?.people) && go('result')) { answer = reply.data; return showResult(); }
    trouble = {camera: false, reply};
    if (go('recovery')) showTrouble();
  }

  function showResult() {
    const box = makeNode('div', 'ss-number'), here = options.checkedIn();
    box.append(makeNode('strong', '', String(answer.people)), makeNode('span', '', 'people, by estimate'));
    const facts = makeNode('dl', 'ss-numbers'), cell = makeNode('div');
    cell.append(makeNode('dt', '', 'Checked in'), numberText('dd', '', String(here)));
    facts.append(cell);
    showPage('The estimate is ready', box, here !== null && facts, ...countedPicture(photo.url, answer.points),
      text('It can still miss people. Your own headcount decides.', 'ss-strong'),
      options.phone && text("The estimate is on the lecturer's screen."),
      row(key('ss-main', options.phone ? 'Finish' : 'Finish and type my headcount', () => closeThen('done', options.phone ? null : options.byHand)), key('ss-quiet', 'Take again', scanAgain)),
      text(`Photo: ${seconds(scanMs)} sec · Count: ${seconds(sendMs)} sec`, 'ss-soft'));
    say(`Estimate: ${answer.people}`);
  }
  const seconds = ms => Math.max(1, Math.round(ms / 1000));

  /* ---- When something goes wrong: what happened, what is kept, and what can be done ---- */
  function showTrouble() {
    const hand = key('ss-quiet', 'Count by hand', byHand), shut = key('ss-quiet', 'Close', () => close('closed'));
    if (trouble.camera) {
      const [title, words, again] = CAMERA_PROBLEMS[trouble.why];
      return showPage(title, text(words, 'ss-lead'), row(again && key('ss-main', again, startCamera), hand, shut));
    }
    const {status = 0, data = {}} = trouble.reply, late = data.code === 'TIMEOUT' || /took too long/.test(data.detail || '');
    const again = !NO_RETRY.includes(data.code) && ![401, 403, 404, 409, 413, 422].includes(status) && options.canSend();
    const title = data.code === 'BUSY' ? 'The photo was not sent' : late ? 'No answer yet' : status === 0 ? 'No connection to SmartClass' : 'The photo was not counted';
    const words = status === 0 && !late && data.code !== 'BUSY' ? 'Check your internet connection and try again.' : data.detail || 'Try again, or count by hand.';
    showPage(title, text(words, 'ss-lead'), again && text('Your photo is still here.'),
      row(again && key('ss-main', 'Send again', submit), again && key('ss-quiet', 'Look at the photo', openReview), hand, shut));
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
    if (speaking) silence(); else { speaking = true; speak(ui.words.dataset.text || 'Photo of the class'); }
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
      const box = ui.large?.box || ui.root, items = [...box.querySelectorAll('button, input, select')].filter(node => !node.disabled && node.offsetParent);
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
    navigator.mediaDevices?.[change]?.('devicechange', listCameras);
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
