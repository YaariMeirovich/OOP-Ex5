/* The live lecture: WebSocket with reconnect, synchronized slides, and "I'm lost" on a slide, with a note.
   After class the same slides stay on the page. Uses the helpers in discussion.js. */

const STOP_CODES = [4401, 4403, 4404];  // signed out, no access, lecture deleted: trying again cannot help

/* Keeps one WebSocket open. The server sends a full state on every connection, so nothing is replayed.
   The random wait (1 to 10 s) keeps a whole class from reconnecting in the same second. */
function liveSocket(path, {onMessage, onConnection, onStop}) {
  let socket = null, timer = null, attempts = 0, stopped = false, hiddenSince = 0;
  const address = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}${path}`;

  function connect() {
    clearTimeout(timer);
    const current = socket = new WebSocket(address);
    current.onmessage = event => {
      if (stopped || current !== socket) return;
      const message = JSON.parse(event.data);
      if (message.type === 'state') { attempts = 0; onConnection(true); }
      onMessage(message);
    };
    current.onclose = event => {
      if (stopped || current !== socket) return;
      onConnection(false);
      if (STOP_CODES.includes(event.code)) { stop(); onStop(event.code); return; }
      const longest = Math.min(10000, 2000 * 2 ** attempts++);
      timer = setTimeout(connect, 1000 + Math.random() * (longest - 1000));
    };
  }
  function reconnect() {
    if (stopped) return;
    const old = socket;
    socket = null;
    old.close();
    connect();
  }
  function onOnline() { reconnect(); }
  // A dead connection can look open for minutes. Trying again shows at once whether the server is still there.
  function onOffline() { if (!stopped) { onConnection(false); reconnect(); } }
  function onVisibility() {
    // A phone that slept can hold a dead connection that still looks open.
    if (document.hidden) hiddenSince = Date.now();
    else if (Date.now() - hiddenSince > 30000 || socket.readyState > WebSocket.OPEN) reconnect();
  }
  function stop() {
    stopped = true;
    clearTimeout(timer);
    window.removeEventListener('online', onOnline);
    window.removeEventListener('offline', onOffline);
    document.removeEventListener('visibilitychange', onVisibility);
    if (socket) socket.close();
  }
  window.addEventListener('online', onOnline);
  window.addEventListener('offline', onOffline);
  document.addEventListener('visibilitychange', onVisibility);
  connect();
  return {stop};
}

/* Which way a key moves the slides: 1 next, -1 previous, 0 not ours. "Next" is on the left in Hebrew,
   so the left arrow means next there: an arrow key always does what the button on its side does.
   A clicker sends Page Down and Page Up. They move the slides only where a lecturer presents, and scroll everywhere else. */
function slideStep(event, clicker = false) {
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return 0;
  if (event.target.closest?.('input, textarea, select, [contenteditable]')) return 0;
  if (clicker && (event.key === 'PageDown' || event.key === 'PageUp')) return event.key === 'PageDown' ? 1 : -1;
  const forward = document.documentElement.dir === 'rtl' ? 'ArrowLeft' : 'ArrowRight';
  if (event.key === forward) return 1;
  return event.key === 'ArrowLeft' || event.key === 'ArrowRight' ? -1 : 0;
}

/* Moves the class to a slide. Fast presses show at once and are sent one at a time; only the last one matters. */
function slideMover(sessionId, send, onChange) {
  let wanted = null, sent = null, sending = false;
  async function flush() {
    if (sending) return;
    sending = true;
    sent = null;
    try {
      while (wanted !== null && wanted !== sent) { sent = wanted; await send(`/api/sessions/${sessionId}/slide`, {slide: sent}); }
      // Another window may have moved the class meanwhile: then the server's slide is the right one.
      setTimeout(() => { if (!sending && wanted === sent) { wanted = null; onChange(); } }, 1500);
    } catch (error) { wanted = null; onChange(error); }
    sending = false;
  }
  return {
    get wanted() { return wanted; },
    go(slide) { wanted = slide; onChange(); flush(); },
    // An old message can carry the same number: next, back, next. The last press still has to be sent then.
    confirmed(slide) { if (slide === wanted && slide === sent) wanted = null; }
  };
}

// revision changes when the lecturer replaces the slides, so an old picture is never shown.
function slideUrl(sessionId, number, revision = '') { return `/api/sessions/${sessionId}/slides/${number}?r=${revision}`; }

// Shows the new slide only when it has loaded, so the screen never flashes empty.
function showSlideImage(image, url, label) {
  if (image.dataset.url === url) return;
  image.dataset.url = url;
  const next = new Image();
  next.onload = () => {
    if (image.dataset.url !== url) return;
    image.src = url;
    image.alt = SC_I18N.t(label);
  };
  next.onerror = () => {  // never leave another slide under this number; try again soon
    if (image.dataset.url !== url) return;
    delete image.dataset.url;
    image.removeAttribute('src');
    image.alt = SC_I18N.t('The slide could not be loaded');
    image.dataset.failed = url;
    setTimeout(() => { if (image.isConnected && !image.dataset.url && image.dataset.failed === url) showSlideImage(image, url, label); }, 3000);
  };
  next.src = url;
}

const LIVE_ICONS = {
  back: '<path d="M15 6l-6 6 6 6"/>', next: '<path d="M9 6l6 6-6 6"/>'
};
function iconButton(className, icon, text, onClick, iconLast = false) {
  const button = makeButton(className, '', onClick);
  const holder = document.createElement('template');
  holder.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${LIVE_ICONS[icon]}</svg>`;
  const label = makeNode('span', '', text);
  button.append(...(iconLast ? [label, holder.content] : [holder.content, label]));
  return button;
}

const NOTE_DRAFT = 'smartclass-note';  // a note about a slide that was written and not sent, for a reload

window.SCLive = (() => {
  let id = null, connection = null, connected = false, state = null, mover = null;
  let last = {}, announced = '', parts = null, shape = '', zoomReady = false;
  let marks = new Map();  // the slides this student did not understand: {slide: note}
  let marksOf = null;  // the lecture whose marks were loaded
  // The slide this person chose to look at after class. During class everybody follows the lecturer.
  let browsing = null;

  const announce = (name, detail) => document.dispatchEvent(new CustomEvent(name, {detail}));
  const staff = () => currentUser?.role === 'lecturer';
  const classSlide = () => mover.wanted || state.slide;
  const slideNow = () => !state?.slide_count ? 0
    : state.is_active ? classSlide() : Math.min(browsing || 1, state.slide_count);
  // A note that is being written, or that was written and not sent.
  function writingNote() {
    const field = parts.note.elements.note, words = field.value.trim();
    return Boolean(words) && (document.activeElement === field || words !== (marks.get(parts.noteSlide) || ''));
  }

  function keepNote() {
    const text = parts.note.elements.note.value;
    try { if (writingNote()) sessionStorage.setItem(NOTE_DRAFT, JSON.stringify({key: lectureKey(), slide: parts.noteSlide, text})); else sessionStorage.removeItem(NOTE_DRAFT); } catch (e) {}
  }
  function returnNote() {  // once, when the marks of this student are known
    parts.noteReturned = true;
    let kept = null;
    try { kept = JSON.parse(sessionStorage.getItem(NOTE_DRAFT)); } catch (e) {}
    if (kept?.key !== lectureKey() || !marks.has(kept.slide)) return;
    parts.noteSlide = kept.slide;
    parts.note.dataset.key = `${kept.slide}:true:${marks.get(kept.slide)}`;
    parts.note.elements.note.value = kept.text;
  }

  function open(sessionId) {
    close();
    id = Number(sessionId);
    const opened = id;
    mover = slideMover(id, (path, json) => api(path, {method: 'POST', json}), error => {
      if (id !== opened) return;
      if (error) showToast(error.message, true);
      draw();
    });
    connection = liveSocket(`/ws/sessions/${id}`, {onMessage, onConnection: setConnected, onStop});
    if (!staff()) loadMarks();
    if (staff()) api('/api/health').then(health => { if (id === opened) { zoomReady = health.zoom; draw(); } }).catch(() => {});
  }

  async function loadMarks() {
    const opened = id;
    try {
      const {mine} = await api(`/api/sessions/${opened}/unclear`);
      if (id !== opened) return;
      marks = new Map(mine.map(mark => [mark.slide, mark.note || '']));
      marksOf = opened;
      if (state) draw();
    } catch (error) {  // without them the button would say that nothing was marked
      console.warn('Could not load the marked slides:', error);
      setTimeout(() => { if (id === opened && marksOf !== opened) loadMarks(); }, 5000);
    }
  }

  function close() {
    if (state) last = {id, slide: slideNow()};
    connection?.stop();
    leaveFull();
    Object.assign(byId('live-stage'), {className: 'live-stage hidden'}).replaceChildren();
    id = connection = state = mover = browsing = parts = null;
    connected = zoomReady = false;
    marks = new Map();
    shape = announced = '';
  }

  function setConnected(value) {
    if (connected === value) { if (!value) announce('sc:connection', {connected}); return; }
    connected = value;
    if (state) draw();
    announce('sc:connection', {connected});
  }

  function onMessage(message) {
    if (message.type === 'lost') { setMark(message); if (state) draw(); return; }  // also from another screen of this student
    if (message.type === 'votes') { announce('sc:votes', message); return; }
    if (message.type === 'me') { announce('sc:me', message); return; }
    if (message.type !== 'state') return;
    const prev = state;
    const {type, ...next} = message;
    // When the lecture ends the page opens again: stay on the slide that was on screen.
    if (prev?.is_active && !next.is_active && prev.slide_count) browsing = prev.slide;
    if (!prev && !next.is_active && !browsing && last.id === id) browsing = last.slide;
    state = next;
    if (state.is_active) browsing = null;
    mover.confirmed(state.slide);
    draw();
    announce('sc:state', {state, prev});
  }

  function onStop(code) {
    if (code === 4401) sessionExpired();
    else if (code === 4404) leaveDeletedItem('This lecture was deleted by the lecturer.');
    else { goHome(); showToast('You no longer have access to this lecture.', true); }
  }

  function setMark({slide, lost, note}) { if (lost) marks.set(slide, note || ''); else marks.delete(slide); }

  // ---- Drawing: the stage is built once per situation, then only its numbers and image change ----
  function draw() {
    const box = byId('live-stage');
    const live = Boolean(state?.is_active), slides = Boolean(state?.slide_count);
    const useful = state && (slides || staff());  // without slides a student has nothing to follow or to mark here
    box.classList.toggle('hidden', !useful);
    if (!useful) { if (state) tellView({slide: 0, live}); return; }
    const wanted = JSON.stringify([id, staff(), live, slides]);
    if (shape !== wanted) { shape = wanted; parts = build(live, slides); box.replaceChildren(...parts.nodes); }
    const slide = slideNow();
    if (slides) {
      showSlideImage(parts.image, slideUrl(id, slide, state.slides_rev), `Slide ${slide}`);
      if (slide < (state.is_active && !staff() ? state.max_slide || 0 : state.slide_count)) new Image().src = slideUrl(id, slide + 1, state.slides_rev);
      const position = `Slide ${slide} of ${state.slide_count}`;
      if (parts.said !== position) { parts.said = position; parts.position.textContent = position; }  // read aloud only when it changes
      if (parts.back) { setEnd(parts.back, slide <= 1); setEnd(parts.next, slide >= state.slide_count); }
    }
    if (parts.lost) drawLost();
    if (parts.reached) drawReached();
    parts.offline?.classList.toggle('hidden', connected);
    if (parts.pulse) drawMark();
    drawZoom(live);
    tellView({slide, live});
  }

  function tellView(view) {
    if (announced !== JSON.stringify(view)) { announced = JSON.stringify(view); announce('sc:view', view); }
  }

  function drawLost() {
    parts.lostSide.classList.toggle('hidden', !state.lost_count);  // everybody understands: nothing to say
    parts.lost.textContent = `${state.lost_percent}%`;
    parts.lostWho.textContent = 'of the class did not understand this slide';
    parts.lostOf.textContent = `${state.lost_count} of ${state.class_size}`;
    const signature = JSON.stringify(state.lost_notes);
    if (parts.notes.dataset.signature === signature) return;
    parts.notes.dataset.signature = signature;
    parts.notes.replaceChildren(...state.lost_notes.map(note => userText('li', '', note)));
  }

  // After class: how far the class got, so everybody knows up to where to study.
  function drawReached() {
    const {max_slide: reached, slide_count: all} = state, known = reached > 1 || all === 1;  // the slides may never have been shown
    parts.reached.classList.toggle('hidden', !known);
    parts.reachedText.textContent = reached >= all ? 'In class we got through all the slides' : `In class we got up to slide ${reached} of ${all}`;
    parts.reachedGo.classList.toggle('hidden', reached >= all || slideNow() === reached);
    parts.reachedGo.textContent = `Go to slide ${reached}`;
  }

  function drawMark() {
    if (marksOf === id && !parts.noteReturned) returnNote();
    const slide = slideNow(), lost = marks.has(slide), note = marks.get(slide) || '';
    parts.pulse.classList.toggle('on', lost);  // the words of the button say it, so no second state is read aloud
    parts.pulse.textContent = lost ? 'I understand now' : "I'm lost";
    // The class moves on, and a note that was not sent stays with the slide it is about.
    const held = writingNote() ? parts.noteSlide : slide, late = held !== slide;
    parts.noteSlide = held;
    parts.note.classList.toggle('hidden', !lost && !late);
    const said = late ? `Your note is about slide ${held}.` : !lost ? '' : note ? '✓ Your lecturer sees your note, without your name.' : '✓ Your lecturer sees it, without your name.';
    if (parts.markSaid !== said) parts.pulseNote.textContent = parts.markSaid = said;
    const field = parts.note.elements.note, key = `${slide}:${lost}:${note}`;
    if (!late && parts.note.dataset.key !== key) { parts.note.dataset.key = key; field.value = note; }
  }

  // aria-disabled keeps the keyboard focus on the button at the first and last slide.
  function setEnd(button, end) { button.setAttribute('aria-disabled', String(end)); }

  function build(live, slides) {
    const made = {nodes: []};
    if (live) {
      made.offline = makeNode('p', 'ls-offline hidden', 'Connection lost. Reconnecting…');
      made.offline.setAttribute('role', 'status');
      made.nodes.push(made.offline);
    }
    const head = makeNode('div', 'ls-head');
    const actions = makeNode('div', 'ls-actions');
    head.append(makeNode('h2', '', 'Slides'), ...(slides && staff() ? [SCAreaHelp.button('slides')] : []), actions);
    if (slides && staff()) actions.append(replaceButton());
    made.zoom = makeNode('span', 'ls-zoom');
    actions.appendChild(made.zoom);
    made.nodes.push(head);

    const body = makeNode('div', 'ls-body');
    if (slides) {
      const main = makeNode('div', 'ls-main');
      const board = makeNode('div', 'ls-board');
      made.image = makeNode('img');
      board.appendChild(made.image);
      const nav = makeNode('div', 'ls-nav');
      made.position = makeNode('strong', 'ls-position');
      made.position.setAttribute('aria-live', 'polite');
      made.back = iconButton('btn btn-quiet', 'back', 'Previous', () => step(-1));
      made.next = iconButton('btn btn-quiet', 'next', 'Next', () => step(1), true);
      // During class only the lecturer moves the slides.
      if (live && !staff()) { made.back = made.next = null; nav.append(made.position); } else nav.append(made.back, made.position, made.next);
      if (!staff()) nav.append(fullButton(main), SCAreaHelp.button('slides'));  // a student has no title above the slide
      // The lecturer moves the slides all the time, so on a laptop the buttons stand above the slide, always in sight.
      main.append(...(live && staff() ? [nav, board] : [board, nav]));
      if (live && !staff()) main.append(voteStrip());
      if (!live) {
        made.reached = makeNode('p', 'ls-reached hidden');
        made.reachedText = makeNode('strong');
        made.reachedGo = makeButton('btn btn-quiet btn-sm', '', () => show(state.max_slide));
        made.reached.append(made.reachedText, made.reachedGo);
        body.appendChild(made.reached);
      }
      body.appendChild(main);
    } else if (staff()) body.appendChild(uploadBox(live));

    if (live && slides) {
      const side = makeNode('div', 'ls-side');
      if (staff()) {
        made.lostSide = side;
        made.lostBox = makeNode('div', 'ls-lost has-lost');
        made.lost = makeNode('strong');
        made.lostOf = makeNode('small');
        made.notes = makeNode('ul', 'ls-notes');
        made.lostWho = makeNode('span');
        made.lostBox.append(made.lost, made.lostWho, made.lostOf);
        side.append(made.lostBox, made.notes);
      } else {
        made.pulse = makeButton('btn btn-lg ls-pulse', '', () => sendMark(!marks.has(slideNow())));
        made.pulseNote = makeNode('p', 'ls-pulse-note');
        made.pulseNote.setAttribute('aria-live', 'polite');
        made.ask = makeButton('btn btn-lg btn-quiet ls-ask', 'Ask a question', () => { setSessionTab('forum'); byId('session-forum-input').focus(); });
        made.note = noteForm();
        const buttons = makeNode('div', 'ls-two-buttons');
        buttons.append(made.pulse, made.ask);
        side.append(buttons, made.pulseNote, made.note);
      }
      body.appendChild(side);
    }
    body.classList.toggle('ls-two', slides && live);
    body.classList.toggle('ls-student', !staff());
    if (body.childElementCount) made.nodes.push(body);
    return made;
  }

  // One optional line under "I'm lost": what exactly was not clear.
  function noteForm() {
    const form = makeNode('form', 'ls-note hidden'), field = makeNode('input', 'field-control'), send = makeNode('button', 'btn', 'Send');
    Object.assign(field, {name: 'note', type: 'text', maxLength: 300, dir: 'auto', autocomplete: 'off', placeholder: 'What was not clear? (optional)'});
    field.setAttribute('aria-label', 'What was not clear? (optional)');
    send.type = 'submit';
    form.append(field, send);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (field.value.trim()) sendMark(true, field.value.trim(), parts.noteSlide);
      else field.focus();
    });
    field.addEventListener('input', keepNote);
    field.addEventListener('blur', () => { if (state?.is_active && !field.value.trim()) draw(); });  // deleted: it does not hold its slide any more
    return form;
  }

  /* The slide on the whole screen, with its buttons after class. A phone that cannot do it for a part of the page (iPhone)
     gets the same as a layer over the page. */
  function fullButton(main) {
    const button = makeButton('btn btn-quiet btn-sm ls-full', 'Full screen', async () => {
      if (document.fullscreenElement) return document.exitFullscreen();
      if (main.classList.contains('is-full')) return over(false);
      try { await main.requestFullscreen(); } catch (error) { over(true); }
    });
    const say = full => { button.textContent = full ? 'Exit full screen' : 'Full screen'; refreshVoteBar(); };
    const over = on => {
      main.classList.toggle('is-full', on);
      main.popover = on ? 'manual' : null;  // above everything else on the page, whatever is around the slide
      if (on) main.showPopover?.();
      document.body.classList.toggle('slide-over', on);
      say(on);
    };
    main.addEventListener('fullscreenchange', () => say(Boolean(document.fullscreenElement)));
    main.leaveFull = () => over(false);
    return button;
  }
  // The bar "A poll is open" is outside the slide, so the whole screen has its own (refreshVoteBar in discussion.js).
  function voteStrip() {
    const strip = makeNode('div', 'ls-vote-bar ls-full-vote hidden'), text = makeNode('span');
    text.setAttribute('role', 'status');
    strip.append(text, makeButton('btn btn-marker btn-sm', 'Vote now', async () => {
      if (document.fullscreenElement) await document.exitFullscreen();
      leaveFull();
      goToOpenPoll();
    }));
    return strip;
  }
  const leaveFull = () => { document.querySelector('.ls-main.is-full')?.leaveFull(); document.body.classList.remove('slide-over'); };
  document.addEventListener('keydown', event => { if (event.key === 'Escape') leaveFull(); });

  async function sendSlides(file) {
    const form = new FormData();
    form.append('file', file);
    await api(`/api/sessions/${id}/slides`, {method: 'POST', form});
  }
  function slidesInput(onFile) {
    const input = makeNode('input', 'sr-file');
    Object.assign(input, {type: 'file', accept: '.pdf,.pptx', id: 'slides-file', tabIndex: -1});
    input.setAttribute('aria-label', 'Choose slides');
    input.addEventListener('change', () => { const file = input.files[0]; input.value = ''; if (file) onFile(file); });
    return input;
  }

  // Other slides instead of the ones that are here. The old ones stay until the new ones are ready.
  function replaceButton() {
    const holder = makeNode('span', 'ls-replace'), input = slidesInput(async file => {
      if (!await sure('Replace the slides? The new file takes the place of the old one at once. Marks and questions stay with the number of their slide, and marks on a slide that the new file does not have are deleted.', 'Replace the slides')) return;
      button.disabled = true;
      button.textContent = 'Preparing the slides…';
      try { await sendSlides(file); showToast('✓ The slides were replaced'); } catch (error) { showToast(error.message, true); }
      button.disabled = false;
      button.textContent = 'Replace the slides';
    });
    const button = makeButton('btn btn-quiet btn-sm', 'Replace the slides', () => input.click());
    holder.append(button, input);
    return holder;
  }

  function uploadBox(live) {
    const box = makeNode('div', 'ls-upload');
    const input = slidesInput(file => upload(file)), status = makeNode('p', 'sc-feedback');
    status.setAttribute('aria-live', 'polite');
    const button = makeButton('btn btn-ink', 'Choose slides', () => input.click());
    const upload = async file => {
      if (!file || button.disabled) return;
      button.disabled = true;
      status.classList.remove('ls-error');
      status.textContent = 'Preparing the slides. This can take a minute.';
      try {
        await sendSlides(file);
        status.textContent = '✓ Slides are ready';
      } catch (error) { status.classList.add('ls-error'); status.textContent = error.message; }
      button.disabled = false;
    };
    box.addEventListener('dragover', event => { event.preventDefault(); box.classList.add('dragging'); });
    box.addEventListener('dragleave', () => box.classList.remove('dragging'));
    box.addEventListener('drop', event => { event.preventDefault(); box.classList.remove('dragging'); upload(event.dataTransfer.files[0]); });
    box.append(makeNode('strong', '', 'Add the slides of this lecture'),
      makeNode('span', '', 'PDF or PowerPoint, up to 20 MB. Students see them on their own screen, also after class.'), button, input, status);
    return box;
  }

  // Zoom is optional: a link when a meeting exists, a button only when the server is configured for it.
  function drawZoom(live) {
    const link = /^https:\/\//.test(state.zoom_url || '') ? state.zoom_url : '';
    const kind = live && link ? link : live && staff() && zoomReady ? 'create' : '';
    if (parts.zoom.dataset.kind === kind) return;
    parts.zoom.dataset.kind = kind;
    parts.zoom.replaceChildren();
    if (kind === 'create') {
      const button = makeButton('btn btn-quiet btn-sm', 'Create Zoom meeting', async () => {
        button.disabled = true;
        try { await api(`/api/sessions/${id}/zoom`, {method: 'POST'}); } catch (error) { showToast(error.message, true); }
        button.disabled = false;
      });
      parts.zoom.appendChild(button);
    } else if (kind) {
      const join = makeNode('a', 'btn btn-quiet btn-sm', 'Join on Zoom');
      Object.assign(join, {href: link, target: '_blank', rel: 'noopener noreferrer'});
      parts.zoom.appendChild(join);
    }
  }

  // The questions about one slide, from the page of what was not understood.
  function pick(slide) {
    if (slide) browsing = slide;
    setSessionTab('forum');
    filterForumBySlide(slide);
    draw();
  }

  /* Links (practice, what was not understood) open a slide. During a live lecture the slide is the
     one the lecturer shows, so this does nothing. It may be called before the first state has arrived. */
  function show(slide) {
    if (!id || !(slide > 0) || state?.is_active) return;
    browsing = Number(slide);
    if (state) draw();
  }

  // ---- Actions ----
  function step(by) {
    const target = slideNow() + by;
    if (!state?.slide_count || target < 1 || target > state.slide_count || (state.is_active && !staff())) return;
    if (state.is_active) { mover.go(target); return; }
    browsing = target;
    if (forum.slide) filterForumBySlide(target);
    draw();
  }

  let sending = false;
  async function sendMark(lost, note, slide = slideNow()) {
    if (sending) return;
    sending = true;
    const session = id;
    try {
      const mark = await api(`/api/sessions/${session}/lost`, {method: 'POST', json: {lost, slide, ...(note === undefined ? {} : {note})}});
      if (id !== session) return;
      if (note && parts?.note) {  // sent: the box goes back to the slide on the screen, with the note of that slide
        if (slide !== slideNow()) showToast('Your note was sent.');
        parts.note.elements.note.value = '';
        delete parts.note.dataset.key;
        if (document.activeElement?.closest('.ls-note')) document.activeElement.blur();
        keepNote();
      }
      setMark(mark);
      draw();
    } catch (error) { showToast(error.message, true); }
    finally { sending = false; }
  }

  function project() {
    if (!id) return;
    const screen = window.open(`/projector#${id}`, 'smartclass-projector', 'popup,width=1280,height=720');
    if (screen) screen.focus();
    else showToast('The browser blocked the projector window. Allow pop-ups for this site.', true);
  }

  document.addEventListener('keydown', event => {
    if (!state || !parts?.back || document.querySelector('.join-overlay:not(.hidden)')) return;
    const by = slideStep(event, state.is_active);  // in class only the lecturer has these buttons
    if (by) { event.preventDefault(); step(by); }
  });

  return {open, close, show, pick, project, get connected() { return connected; },
          view: () => ({slide: slideNow(), slideCount: state?.slide_count || 0}),
          picture: number => (state?.slide_count >= number ? slideUrl(id, number, state.slides_rev) : '')};
})();
