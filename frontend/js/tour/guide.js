/* The quick tour: what it shows and says. It runs inside /tour, on the real pages with the sample course of sample.js.
   One stop at a time: a light on the real button, and a card beside it. Trying is optional, and Next always works. */
(() => {
  const {COURSE, LECTURE, set, tell} = SCSample, shown = selector => [...document.querySelectorAll(selector)].find(node => node.checkVisibility()) || null;
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const inLecture = async tab => {
    set({live: true, checkedIn: true});
    if (currentSessionId !== LECTURE || !currentSessionIsActive || byId('session-view-section').classList.contains('hidden')) await openLecture(LECTURE);
    else await refreshSessionStatus();
    showCheckinDone();
    setSessionTab(tab);
    tell();
  };
  let teaching = null;  // the lecturer of the sample moves the slides while their stop is on the screen

  /* text: one short sentence. targets: what the light stands on, the best first. A smaller part of it follows for a small window, where the card
     would cover the whole. They are looked for again all the time, because the page changes when somebody tries it. */
  const STOPS = [
    {title: 'Your lecture', text: 'Press your course to enter today’s lecture.',
      open: () => { set({live: true, checkedIn: false, slide: 1}); goHome(); },
      targets: ['#courses-list .course-card', '#courses-list .course-card-footer']},
    {title: 'Check in', text: 'In class you scan the code on the board. Here one press is enough.',
      open: async () => {
        set({live: true, checkedIn: false, slide: 1});
        checkedInAt = 0; skippedFor = null;
        clearTimeout(doneTimer); clearCheckinCard();
        await openLecture(LECTURE);
      },
      targets: ['#student-checkin-controls .btn-live', '#checkin-result .checkin-card-msg', '#student-attendance-closed']},
    {title: 'The slides', text: 'The lecturer’s slide moves on your screen by itself.',
      open: async () => {
        set({slide: 1});
        await inLecture('forum');
        teaching = setInterval(() => { const {slide} = SCLive.view(); if (slide >= SCSample.slides) return clearInterval(teaching); set({slide: slide + 1}); tell(); }, 2600);
      },
      targets: ['#live-stage .ls-board', '#live-stage .ls-nav']},
    {title: 'Something is not clear?', text: 'Press “I’m lost” and only the lecturer knows, or ask a question.',
      open: () => { set({slide: 2}); return inLecture('forum'); },
      targets: ['#live-stage .ls-side', '#live-stage .ls-two-buttons', '#live-stage .ls-pulse']},
    {title: 'Polls', text: 'Choose an answer, and then you see what the class thinks.',
      open: () => { set({slide: 2}); return inLecture('polls'); },
      targets: ['#session-polls-list .poll-card', '#session-polls-list .pv-options', '#session-polls-list .sc-poll-option']},
    {title: 'After class', text: 'The slides stay here, and practice and homework are beside them.',
      open: async () => { set({live: false, checkedIn: true}); await openLecture(LECTURE); setSessionTab('practice'); SCLive.show(1); },
      targets: ['.session-tabs']}
  ];

  /* ---- The light and the card ---- */
  const light = makeNode('div', 'tour-light'), card = makeNode('section', 'tour-card'), arrow = makeNode('i', 'tour-arrow');
  const count = makeNode('p', 'tour-count'), title = makeNode('h2'), text = makeNode('p', 'tour-text'), dots = makeNode('div', 'tour-dots');
  const skip = makeButton('tour-skip', 'Skip', () => leave('skipped'));
  const back = makeButton('btn btn-quiet', 'Back', () => go(at - 1)), next = makeButton('btn btn-ink', 'Next', () => (at === STOPS.length - 1 ? leave('finished') : go(at + 1)));
  const top = makeNode('div', 'tour-top'), buttons = makeNode('div', 'tour-buttons');
  Object.assign(title, {id: 'tour-title', tabIndex: -1});
  text.id = 'tour-text';
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-labelledby', 'tour-title');
  card.setAttribute('aria-describedby', 'tour-text');
  [light, arrow, dots].forEach(node => { node.ariaHidden = 'true'; });
  dots.append(...STOPS.map(() => makeNode('i')));
  top.append(count, skip);
  buttons.append(back, dots, next);
  card.append(top, title, text, buttons, arrow);

  let at = -1, busy = false, target = null, before = '', scrolled = false;  // scrolled: the person moved the page, and it is not pulled back
  const leave = how => parent.SCTour.finish(how);

  async function go(index) {
    if (busy || index < 0 || index >= STOPS.length) return;
    busy = true;
    clearInterval(teaching);
    at = index;
    card.classList.add('changing');
    try { await STOPS[at].open(); } finally { busy = false; }
    scrollTo({top: 0, behavior: 'instant'});
    say();
  }
  function say() {
    count.textContent = `Step ${at + 1} of ${STOPS.length}`;
    title.textContent = STOPS[at].title;
    text.textContent = STOPS[at].text;
    back.classList.toggle('is-off', at === 0);
    back.disabled = at === 0;
    next.textContent = at === STOPS.length - 1 ? 'Finish' : 'Next';
    [...dots.children].forEach((dot, index) => dot.classList.toggle('on', index === at));
    target = null;
    requestAnimationFrame(() => {
      look();
      card.classList.remove('changing');
      title.focus({preventScroll: true});  // the new stop is read aloud, and Tab goes on from here
    });
  }

  /* Only the thing in the light and the card can be used. Everything on the way to it stays, and what stands beside the way is switched off. */
  function closeTheRest() {
    document.querySelectorAll('[data-tour-off]').forEach(node => { node.inert = false; delete node.dataset.tourOff; });
    for (let node = target; node && node !== document.body; node = node.parentElement) {
      for (const other of node.parentElement.children) {
        if (other === node || other === card || other === light || other.inert || other.tagName === 'SCRIPT') continue;
        other.inert = true;
        other.dataset.tourOff = '';
      }
    }
    if (!target) [...document.body.children].forEach(other => { if (other !== card && other !== light && other.tagName !== 'SCRIPT' && !other.inert) { other.inert = true; other.dataset.tourOff = ''; } });
  }
  // A part that was drawn again after that is caught here.
  for (const name of ['click', 'submit', 'pointerdown', 'dragstart']) {
    addEventListener(name, event => { if (event.isTrusted && !card.contains(event.target) && !target?.contains(event.target)) { event.preventDefault(); event.stopImmediatePropagation(); } }, true);
  }

  const GAP = 18, EDGE = 12, PAD = 6, START = 10;  // card to light, card to window, light around the target, target to the bar on top
  // What covers the top of the page: the bar, and over the parts of a lecture also its tabs, where they stay on the screen.
  function covered(part) {
    const bar = document.querySelector('.topbar'), {width, bottom} = bar.getBoundingClientRect(), tabs = document.querySelector('.session-tabs'), style = getComputedStyle(tabs);
    if (part.closest('.session-extras-grid') && style.position === 'sticky' && tabs.offsetHeight) return parseFloat(style.top) + tabs.offsetHeight;
    return width > innerWidth / 2 && getComputedStyle(bar).position !== 'static' ? Math.max(0, bottom) : 0;
  }
  // On a phone the tabs of a lecture are a bar at the bottom. The card may lie over it, the target may not be under it.
  function foot(part) {
    const tabs = document.querySelector('.session-tabs');
    return part !== tabs && tabs.offsetHeight && getComputedStyle(tabs).position === 'fixed' ? tabs.offsetHeight : 0;
  }
  // The box of the light, and how much is free for the card on every side of it.
  function around(part) {
    const box = part.getBoundingClientRect(), left = Math.max(4, box.left - PAD), upper = Math.max(4, box.top - PAD), right = Math.min(innerWidth - 4, box.right + PAD), lower = Math.min(innerHeight - 4, box.bottom + PAD);
    const wide = card.offsetWidth, high = card.offsetHeight, room = {below: innerHeight - lower - high, above: upper - high, right: innerWidth - right - wide, left: left - wide};
    return {left, upper, right, lower, room, free: Object.keys(room).find(side => room[side] >= GAP + EDGE)};
  }
  function choose(selectors) {
    const parts = selectors.map(shown).filter(Boolean);
    return parts.find(part => {
      const {left, right, height} = part.getBoundingClientRect(), beside = Math.max(left, innerWidth - right), high = innerHeight - covered(part) - START - PAD - EDGE;
      return height <= high - foot(part) && (height + GAP + card.offsetHeight <= high || beside >= card.offsetWidth + GAP + PAD + EDGE);
    }) || parts.pop() || null;
  }
  // The page moves only when the target is not all in sight, or when the card has no place beside it.
  function inSight() {
    if (getComputedStyle(target).position === 'fixed') return true;
    const {top, bottom} = target.getBoundingClientRect();
    return top >= covered(target) + PAD && bottom <= innerHeight - foot(target) - PAD && Boolean(around(target).free);
  }
  function bringTarget() {
    if (inSight()) return;
    const box = target.getBoundingClientRect(), start = covered(target) + START, end = innerHeight - PAD - EDGE;
    const wanted = box.height + start <= end - GAP - card.offsetHeight ? start : Math.max(start, end - foot(target) - box.height);
    scrollTo({top: scrollY + box.top - wanted, behavior: 'instant'});
  }
  function look() {
    const now = choose(STOPS[at].targets);
    if (now !== target) {
      target = now;
      closeTheRest();
      scrolled = false;
      if (target) bringTarget();
      light.classList.add('moving');
      card.classList.add('moving');
      clearTimeout(look.timer);
      look.timer = setTimeout(() => { light.classList.remove('moving'); card.classList.remove('moving'); }, 420);
    }
    place();
  }
  function place() {
    const box = target?.getBoundingClientRect(), wide = card.offsetWidth, high = card.offsetHeight;
    const signature = JSON.stringify([box, wide, high, innerWidth, innerHeight]);
    if (signature === before) return;
    before = signature;
    const put = (node, left, top) => { node.style.left = `${Math.round(left)}px`; node.style.top = `${Math.round(top)}px`; };
    const inside = (value, size, whole) => Math.max(EDGE, Math.min(value, whole - size - EDGE));
    light.classList.toggle('nothing', !box);
    if (!box) { card.dataset.side = 'none'; return put(card, (innerWidth - wide) / 2, (innerHeight - high) / 2); }
    const {left, upper, right, lower, room, free} = around(target);
    put(light, left, upper);
    light.style.width = `${Math.round(right - left)}px`;
    light.style.height = `${Math.round(lower - upper)}px`;
    if (!scrolled && !inSight()) setTimeout(() => { if (target && !scrolled) bringTarget(); });  // something above it has grown
    const side = free || Object.keys(room).reduce((best, name) => (room[name] > room[best] ? name : best));
    const x = (left + right) / 2, y = (upper + lower) / 2;
    const spot = {below: [inside(x - wide / 2, wide, innerWidth), lower + GAP], above: [inside(x - wide / 2, wide, innerWidth), upper - GAP - high],
      right: [right + GAP, inside(y - high / 2, high, innerHeight)], left: [left - GAP - wide, inside(y - high / 2, high, innerHeight)]}[side];
    const [cardLeft, cardTop] = [inside(spot[0], wide, innerWidth), inside(spot[1], high, innerHeight)];
    put(card, cardLeft, cardTop);
    card.dataset.side = side;
    const along = side === 'below' || side === 'above';
    arrow.style.left = along ? `${Math.max(28, Math.min(x - cardLeft, wide - 28))}px` : '';
    arrow.style.top = along ? '' : `${Math.max(28, Math.min(y - cardTop, high - 28))}px`;
  }
  // The page under the card scrolls, turns, and changes by itself, so the place is checked with every picture of the screen.
  function follow() { if (at >= 0 && !busy) look(); requestAnimationFrame(follow); }

  addEventListener('keydown', event => { if (event.key === 'Escape') { event.preventDefault(); event.stopImmediatePropagation(); leave('skipped'); } }, true);
  for (const name of ['wheel', 'touchmove']) addEventListener(name, () => { scrolled = true; }, {passive: true});
  addEventListener('resize', () => { if (target) bringTarget(); });
  // Whoever opens the lecture alone is already at the next stop.
  document.addEventListener('sc:lecture', () => { if (at === 0 && !busy) { at = 1; setTimeout(say); } });

  addEventListener('load', async () => {
    document.body.classList.add('touring');
    if (calm.matches) document.documentElement.classList.add('calm');
    document.body.append(light, card);
    for (let tries = 0; !currentUser && tries < 100; tries++) await new Promise(done => setTimeout(done, 50));
    await loadCourses();
    await go(0);
    follow();
    parent.SCTour.ready();
  });
})();
