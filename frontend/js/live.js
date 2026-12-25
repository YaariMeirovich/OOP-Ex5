/* The live lecture: WebSocket with reconnect, synchronized slides, the anonymous "I'm lost" signal,
   and the slides with their question heatmap after class. Uses the helpers in discussion.js. */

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
   so the left arrow means next there: an arrow key always does what the button on its side does. */
function slideStep(event) {
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return 0;
  if (event.target.closest?.('input, textarea, select, [contenteditable]')) return 0;
  const forward = document.documentElement.dir === 'rtl' ? 'ArrowLeft' : 'ArrowRight';
  if (event.key === forward) return 1;
  return event.key === 'ArrowLeft' || event.key === 'ArrowRight' ? -1 : 0;
}

/* Moves the class to a slide. Fast presses show at once and are sent one at a time; only the last one matters. */
function slideMover(sessionId, send, onChange) {
  let wanted = null, sending = false;
  async function flush() {
    if (sending) return;
    sending = true;
    let sent = null;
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
    confirmed(slide) { if (slide === wanted) wanted = null; }
  };
}

function slideUrl(sessionId, number) { return `/api/sessions/${sessionId}/slides/${number}`; }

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

window.SCLive = (() => {
  let id = null, connection = null, connected = false, state = null, mover = null;
  let pressing = 0, lost = false, last = {}, announced = '', parts = null, shape = '', heatmap = null, heatmapRev = '', zoomReady = false;
  let signalRev = null;
  let note = '';       // what happened to the last press, when that is not the usual thing
  let unsent = false;  // the last press did not reach the server, and the slide is kept on this device
  // The slide this person chose to look at. null = follow the class (or slide 1 after class).
  let browsing = null;

  const announce = (name, detail) => document.dispatchEvent(new CustomEvent(name, {detail}));
  const staff = () => currentUser?.role === 'lecturer';
  const classSlide = () => mover.wanted || state.slide;
  // During class students can look back, but not at slides the class has not seen yet.
  const furthest = () => state.is_active && !staff() ? Math.max(state.max_slide || 0, state.slide) : state.slide_count;
  const lookingBack = () => Boolean(state?.is_active && state.slide_count && !staff() && browsing && browsing !== state.slide);
  const slideNow = () => !state?.slide_count ? 0
    : !state.is_active ? Math.min(browsing || 1, state.slide_count)
    : staff() || !browsing ? classSlide() : Math.min(browsing, furthest());
  // Somebody writing a question or a note keeps the slide they write about.
  const writing = () => byId('session-forum-input').value.trim() !== ''
    || Boolean(document.activeElement?.closest('#slide-notes') && document.activeElement.value?.trim());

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
    if (staff()) api('/api/health').then(health => { if (id === opened) { zoomReady = health.zoom; draw(); } }).catch(() => {});
  }

  function close() {
    if (state) last = {id, slide: slideNow()};
    byId('live-return')?.remove();
    connection?.stop();
    Object.assign(byId('live-stage'), {className: 'live-stage hidden'}).replaceChildren();
    id = connection = state = mover = browsing = parts = heatmap = null;
    connected = lost = zoomReady = unsent = false;
    note = '';
    shape = heatmapRev = announced = '';
  }

  function setConnected(value) {
    if (connected === value) { if (!value) announce('sc:connection', {connected}); return; }
    connected = value;
    if (state) draw();
    announce('sc:connection', {connected});
  }

  function onMessage(message) {
    // Pressed on another screen of the same student. While this screen sends its own press, that one counts.
    if (message.type === 'lost') { if (!pressing && state && message.slide === state.slide && lost !== message.lost) { lost = message.lost; unsent = false; note = ''; draw(); } return; }
    if (message.type === 'votes') { announce('sc:votes', message); return; }
    if (message.type === 'me') { lost = message.lost; signalRev = null; announce('sc:me', message); draw(); return; }
    if (message.type !== 'state') return;
    const prev = state;
    const {type, ...next} = message;
    // "Clear now" of the lecturer: the signals start again, also on this phone. On a new connection "me" already said it.
    if (signalRev !== null && signalRev !== next.signal_rev) lost = false;
    signalRev = next.signal_rev;
    if (prev && prev.slide !== next.slide) {
      note = '';
      lost = unsent = false;  // the signal is about one slide
      if (!staff() && next.is_active && !browsing && prev.slide_count && writing()) browsing = prev.slide;
    }
    // When the lecture ends the page opens again: stay on the slide that was on screen.
    if (prev?.is_active && !next.is_active && !browsing && prev.slide_count) browsing = prev.slide;
    if (!prev && !next.is_active && !browsing && last.id === id) browsing = last.slide;
    state = next;
    if (state.is_active && browsing === state.slide) browsing = null;  // the class is here again
    mover.confirmed(state.slide);
    draw();
    announce('sc:state', {state, prev});
  }

  function onStop(code) {
    if (code === 4401) sessionExpired();
    else if (code === 4404) leaveDeletedItem('This lecture was deleted by the lecturer.');
    else { goHome(); showToast('You no longer have access to this lecture.', true); }
  }

  // ---- Drawing: the stage is built once per situation, then only its numbers and image change ----
  function draw() {
    const box = byId('live-stage');
    const live = Boolean(state?.is_active), slides = Boolean(state?.slide_count);
    byId('checkin-later').classList.toggle('hidden', !live || !slides);  // the check-in card stands above the slide
    const useful = state && (live || slides || staff());
    box.classList.toggle('hidden', !useful);
    if (!useful) return;
    const wanted = JSON.stringify([id, staff(), live, slides]);
    if (shape !== wanted) { shape = wanted; parts = build(live, slides); box.replaceChildren(...parts.nodes); }
    const slide = slideNow();
    if (slides) {
      showSlideImage(parts.image, slideUrl(id, slide), `Slide ${slide}`);
      if (slide < furthest()) new Image().src = slideUrl(id, slide + 1);
      const position = `Slide ${slide} of ${state.slide_count}`;
      if (parts.said !== position) { parts.said = position; parts.position.textContent = position; }  // read aloud only when it changes
      if (parts.back) { setEnd(parts.back, slide <= 1); setEnd(parts.next, slide >= furthest()); }
    }
    if (parts.online) {
      parts.online.textContent = String(state.online);
      parts.lost.textContent = String(state.lost_count);
      parts.lostOf.textContent = state.online < state.lost_count ? '' : `of ${state.online} online`;  // somebody just left
    }
    parts.offline?.classList.toggle('hidden', connected);
    drawReturnBar(slide);
    if (parts.pulse) {
      parts.pulse.classList.toggle('hidden', lookingBack());  // the signal is about the slide of the class
      parts.ask.textContent = state.slide_count ? 'Ask about this slide' : 'Ask a question';
      parts.promise.classList.toggle('hidden', lookingBack());
      parts.pulse.classList.toggle('on', lost);  // the words of the button say it, so no second state is read aloud
      parts.pulse.textContent = lost ? 'I understand now' : "I'm lost";
      const words = note || (lost ? 'Sent. Tap again when it is clear.'
        : unsent ? SCAgain.here('Your lecturer did not get your mark. Press again when you are online. The slide is saved on this phone.') : '');
      if (parts.pulseNote.dataset.words !== words) {  // read aloud, so it is written only when it changes
        parts.pulseNote.dataset.words = words;
        parts.pulseNote.replaceChildren(...(words ? [makeNode('span', '', words)] : []));
        if (unsent) parts.pulseNote.append(' ', makeButton('sc-text-btn', 'Remove the mark', takeBack));
      }
    }
    drawZoom(live);
    if (parts.heatmap) drawHeatmap(slide);
    const view = {slide, live: Boolean(live && !lookingBack())};
    if (announced !== JSON.stringify(view)) { announced = JSON.stringify(view); announce('sc:view', view); }
  }

  // Sits above the whole lecture page, so it stays in sight while reading questions or notes below.
  function drawReturnBar(slide) {
    let bar = byId('live-return');
    if (!lookingBack()) {
      if (bar?.contains(document.activeElement)) parts.back?.focus();
      bar?.remove();
      return;
    }
    if (!bar) {
      bar = makeNode('div', 'ls-return');
      bar.id = 'live-return';
      const text = makeNode('p');
      text.append(makeNode('span'), makeNode('span'));
      bar.append(text, makeButton('btn btn-marker btn-sm', 'Return to live', () => { browsing = null; draw(); }));
      byId('live-stage').before(bar);
    }
    const [mine, theirs] = bar.querySelectorAll('span');
    mine.textContent = `You are on slide ${slide}.`;
    theirs.textContent = connected ? `The class is on slide ${state.slide}.` : 'Connection lost.';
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
    head.append(makeNode('h2', '', slides || staff() ? 'Slides' : 'Live lecture'), actions);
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
      nav.append(made.back, made.position, made.next);
      // The lecturer moves the slides all the time, so on a laptop the buttons stand above the slide, always in sight.
      main.append(...(live && staff() ? [nav, board] : [board, nav]), live && !staff()
        ? makeNode('p', 'sc-hint ls-nav-note', 'You can look back at earlier slides. Nobody else moves with you.')
        : makeNode('p', 'sc-hint ls-nav-note ls-keys', 'The left and right arrow keys also change the slide.'));
      body.appendChild(main);
    } else if (staff()) body.appendChild(uploadBox(live));

    if (live) {
      const side = makeNode('div', 'ls-side');
      if (staff()) {
        const readouts = makeNode('div', 'ls-readouts');
        const cell = label => {
          const node = makeNode('div', 'ls-readout'), value = makeNode('strong');
          node.append(makeNode('span', '', label), value);
          readouts.appendChild(node);
          return [node, value];
        };
        made.online = cell('Students online')[1];
        const [node, value] = cell('Lost right now');
        made.lost = value;
        made.lostOf = makeNode('small');
        node.append(made.lostOf, makeNode('span', 'ls-check'));  // "Check this slide", see slide-check.js
        side.append(readouts, makeNode('p', 'sc-hint', 'Names are not shown. The count starts again when you change the slide.'));
      } else {
        made.pulse = makeButton('btn btn-lg ls-pulse', '', toggleLost);
        made.pulseNote = makeNode('p', 'ls-pulse-note');
        made.pulseNote.setAttribute('aria-live', 'polite');
        const note = makeNode('p', 'sc-hint ls-promise',
          SCAgain.here('Your lecturer sees only a number, no names. The highest number per slide is kept. Your own mark stays only on this phone.'));
        note.id = 'pulse-promise';
        made.promise = note;
        made.pulse.setAttribute('aria-describedby', note.id);
        made.ask = makeButton('btn btn-lg btn-quiet ls-ask', 'Ask a question', () => { setSessionTab('forum'); byId('session-forum-input').focus(); });
        const buttons = makeNode('div', 'ls-two-buttons');
        buttons.append(made.pulse, made.ask);
        side.append(buttons, made.pulseNote, note);
      }
      body.appendChild(side);
    }
    body.classList.toggle('ls-two', slides && live);
    body.classList.toggle('ls-student', !staff());
    if (body.childElementCount) made.nodes.push(body);
    if (!live && slides) { made.heatmap = makeNode('div', 'ls-heat'); made.nodes.push(made.heatmap); }
    return made;
  }

  function uploadBox(live) {
    const box = makeNode('div', 'ls-upload');
    const input = makeNode('input', 'sr-file');
    input.type = 'file';
    input.accept = '.pdf,.pptx';
    input.id = 'slides-file';
    input.setAttribute('aria-label', 'Choose slides');
    const status = makeNode('p', 'sc-feedback');
    status.setAttribute('aria-live', 'polite');
    const button = makeButton('btn btn-ink', 'Choose slides', () => input.click());
    const upload = async file => {
      if (!file || button.disabled) return;
      const form = new FormData();
      form.append('file', file);
      button.disabled = true;
      status.classList.remove('ls-error');
      status.textContent = 'Preparing the slides. This can take a minute.';
      try {
        await api(`/api/sessions/${id}/slides`, {method: 'POST', form});
        status.textContent = '✓ Slides are ready';
      } catch (error) { status.classList.add('ls-error'); status.textContent = error.message; }
      button.disabled = false;
      input.value = '';
    };
    input.addEventListener('change', () => upload(input.files[0]));
    box.addEventListener('dragover', event => { event.preventDefault(); box.classList.add('dragging'); });
    box.addEventListener('dragleave', () => box.classList.remove('dragging'));
    box.addEventListener('drop', event => { event.preventDefault(); box.classList.remove('dragging'); upload(event.dataTransfer.files[0]); });
    box.append(makeNode('strong', '', live ? 'Show your slides to the class' : 'Add the slides of this lecture'),
      makeNode('span', '', live ? 'PDF or PowerPoint, up to 20 MB. Students follow the slide you are on and ask about it.'
        : 'PDF or PowerPoint, up to 20 MB. Students can read them again at home.'), button, input, status);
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

  // ---- Question heatmap after class ----
  async function drawHeatmap(slide) {
    if (heatmapRev !== state.forum_rev) {
      const session = id, rev = heatmapRev = state.forum_rev;
      try {
        const data = await api(`/api/sessions/${session}/question-heatmap`);
        if (id !== session || heatmapRev !== rev) return;
        heatmap = data;
      } catch (error) { if (id === session) heatmapRev = ''; return; }
      slide = slideNow();
    }
    if (!heatmap || !parts?.heatmap) return;
    const most = Math.max(1, ...heatmap.slides.map(item => item.questions));
    const signature = JSON.stringify([heatmap, slide, forum.slide]);
    if (parts.heatmap.dataset.signature === signature) return;
    parts.heatmap.dataset.signature = signature;
    keepFocus(parts.heatmap, () => {
      const grid = makeNode('div', 'ls-heat-grid');
      const cell = (label, count, open, value, lostPeak = null, check = null) => {
        const button = makeButton('ls-heat-cell', '', () => pick(value));
        button.style.setProperty('--heat', `${Math.round(count / most * 45)}%`);
        button.setAttribute('aria-pressed', String(forum.slide === value));
        if (value === slide) button.setAttribute('aria-current', 'true');
        button.append(makeNode('span', '', label), makeNode('strong', '', String(count)));
        if (open) button.appendChild(makeNode('small', '', `${open} open`));
        if (lostPeak) button.appendChild(makeNode('small', 'ls-heat-lost', `${lostPeak} lost at the peak`));
        if (check) SCCheck.story(check, lostPeak).forEach(text => button.appendChild(makeNode('small', 'ls-heat-check', text)));
        grid.appendChild(button);
      };
      // Only the lecturer receives lost_peak. It is a second fact, not part of the question count or its color.
      grid.classList.toggle('ls-with-lost', heatmap.slides.some(item => item.lost_peak));
      heatmap.slides.forEach(item => cell(`Slide ${item.slide}`, item.questions, item.open, item.slide, item.lost_peak, item.check));
      if (heatmap.general) cell('General', Math.min(heatmap.general, 9999), 0, GENERAL);
      parts.heatmap.replaceChildren(makeNode('h3', '', 'Questions by slide'),
        makeNode('p', 'sc-hint', 'The number is how many questions were asked. Choose a slide to see it with its questions.'), grid);
    });
  }

  function pick(slide) {
    if (slide) browsing = slide;
    setSessionTab('forum');
    filterForumBySlide(slide);
    draw();
  }

  /* Direct links (notes, practice, plan) open a slide. They never move the class: for the lecturer of a
     live lecture this does nothing. It may be called before the first state has arrived. */
  function show(slide) {
    if (!id || !(slide > 0) || (state?.is_active && staff())) return;
    browsing = Number(slide);
    if (state?.is_active && browsing === state.slide) browsing = null;
    if (state) draw();
  }

  // ---- Actions ----
  function step(by) {
    const target = slideNow() + by;
    if (!state?.slide_count || target < 1 || target > furthest()) return;
    if (state.is_active && staff()) { mover.go(target); return; }
    browsing = state.is_active && target === state.slide ? null : target;
    if (forum.slide) filterForumBySlide(target);
    draw();
  }

  function takeBack() {  // the press that never reached the server
    SCAgain.unmark({session: id, slide: state.slide_count ? state.slide : 0});
    unsent = false;
    note = SCAgain.here('The mark was removed from this phone.');
    draw();
    parts.pulse.focus();
  }

  async function toggleLost() {
    const wanted = !lost, session = id, slide = state.slide, who = currentUser.email;
    const mark = {session, course: currentCourseId, title: state.title, slide: state.slide_count ? slide : 0};
    lost = wanted;
    unsent = false; note = '';
    pressing += 1;
    draw();
    try {
      await api(`/api/sessions/${session}/lost`, {method: 'POST', json: {lost: wanted, slide}});
      if (currentUser?.email === who) { 
        if (!wanted) SCAgain.unmark(mark);
        else if (!SCAgain.remember(mark) && id === session) { note = 'Sent, but this browser did not save the slide for later.'; draw(); }
      }  // for "Worth another look"
    } catch (error) {
      // Without a connection the class is not told, now or later, but the student still finds the slide after class.
      const kept = wanted && !error.status && currentUser?.email === who && SCAgain.remember(mark);
      if (id !== session) return;
      const moved = error.code === 'SLIDE_CHANGED';  // the tap was about a slide the class already left
      if (moved) lost = false;
      else if (state.slide === slide) { lost = !wanted; unsent = kept; }
      draw();
      showToast(error.message, !moved);
    } finally { pressing -= 1; }
  }

  function project() {
    if (!id) return;
    const screen = window.open(`/projector#${id}`, 'smartclass-projector', 'popup,width=1280,height=720');
    if (screen) screen.focus();
    else showToast('The browser blocked the projector window. Allow pop-ups for this site.', true);
  }

  document.addEventListener('keydown', event => {
    if (!state || !parts?.back || document.querySelector('.join-overlay:not(.hidden)')) return;
    const by = SCCheck.writing ? 0 : slideStep(event);
    if (by) { event.preventDefault(); step(by); }
  });
  document.addEventListener('sc:forum-filter', () => { if (state) draw(); });

  return {open, close, show, project, get connected() { return connected; },
          view: () => ({slide: slideNow(), slideCount: state?.slide_count || 0})};
})();
