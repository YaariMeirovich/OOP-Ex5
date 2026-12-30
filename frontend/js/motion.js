/* Answers to a press: the tab of a menu travels, an answer fills from the finger, a slide is laid on the pile.
   A motion never holds an action back: the page changes first, and the motion shows what changed. It starts only from a
   press (or from one of the four calls at the end), so a list that is drawn again every few seconds plays nothing. */
window.SCMotion = (() => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  const OUT = 'cubic-bezier(.2, .75, .25, 1)', BOTH = 'cubic-bezier(.45, .05, .2, 1)';
  const rtl = () => document.documentElement.dir === 'rtl';
  const seen = node => Boolean(node?.isConnected && node.getClientRects().length);
  const still = () => calm.matches || document.hidden || !Element.prototype.animate;
  // background and colour as they are now, not in the middle of a transition
  function look(node, ...names) {
    const before = node.style.transition;
    node.style.transition = 'none';
    const style = getComputedStyle(node), values = names.map(name => style[name]);
    node.style.transition = before;
    return values;
  }

  /* ---- 1, 2. A menu: the lit tab travels to the pressed item, and the icon of that item does its work ---- */
  const MENUS = '#course-tabs, .session-tabs';
  const chosen = menu => menu.querySelector('[aria-current], [aria-selected="true"]');
  let travel = null;  // ends the one that runs

  function go(menu, from, to) {
    travel?.();
    if (menu.closest('.after-class') || !seen(from) || !seen(to)) return;
    const style = getComputedStyle(menu), box = menu.getBoundingClientRect(), a = from.getBoundingClientRect(), b = to.getBoundingClientRect();
    const fixed = style.position === 'fixed', [paper, ...corners] = look(to, 'backgroundColor', 'borderTopLeftRadius', 'borderTopRightRadius', 'borderBottomRightRadius', 'borderBottomLeftRadius');
    const [unlit] = look(from, 'color');

    const lit = menu.cloneNode(true);
    lit.removeAttribute('id');
    lit.classList.add('mo-lit');
    lit.classList.toggle('is-fixed', fixed);
    lit.inert = true;
    for (const [name, value] of [['aria-hidden', 'true'], ['data-no-translate', '']]) lit.setAttribute(name, value);
    [...menu.children].forEach((real, at) => {
      const copy = lit.children[at];
      copy.style.setProperty('--sign', getComputedStyle(real).getPropertyValue('--sign'));
      ['id', 'data-click', 'data-go', 'data-tab', 'role', 'aria-controls'].forEach(name => copy.removeAttribute(name));
      if (menu.id) copy.setAttribute('aria-current', 'true'); else copy.classList.add('active');
    });
    Object.assign(lit.style, {width: `${box.width}px`, height: `${box.height}px`, backgroundColor: paper},
      fixed ? {left: `${box.left}px`, top: `${box.top}px`, bottom: 'auto', right: 'auto'} : {left: `${menu.offsetLeft}px`, top: `${menu.offsetTop}px`});
    menu.style.setProperty('--mo-unlit', unlit);
    menu.classList.add('mo-going');
    menu.after(lit);
    lit.scrollLeft = menu.scrollLeft;

    // The side that leads arrives first and the other follows, so the paper stretches a little on its way.
    const sides = r => [r.top - box.top, box.right - r.right, box.bottom - r.bottom, r.left - box.left];
    const window_ = s => `inset(${s.map(n => `${Math.max(0, n).toFixed(1)}px`).join(' ')} round ${corners.join(' ')})`;
    const [start, end] = [sides(a), sides(b)], middle = start.map((n, i) => n + (end[i] - n) * (end[i] < n ? .86 : .34));
    const move = lit.animate([{clipPath: window_(start), easing: 'cubic-bezier(.4, 0, .7, .6)'}, {clipPath: window_(middle), offset: .42, easing: OUT}, {clipPath: window_(end)}],
      {duration: 300, fill: 'forwards'});
    const acts = act(lit.children[[...menu.children].indexOf(to)], to.dataset.go || to.dataset.tab);
    if (menu.id && !fixed) openPlace();

    const stop = travel = () => {
      if (travel === stop) travel = null;
      menu.classList.remove('mo-going');
      menu.style.removeProperty('--mo-unlit');
      lit.remove();
    };
    Promise.all([move, ...acts].map(one => one.finished)).then(stop, stop);
  }

  // The band of the place is pulled out from under the tab.
  function openPlace() {
    const band = [...document.querySelectorAll('.course-place:not([hidden]) > .panel > .panel-top')].find(seen);
    band?.animate([{clipPath: rtl() ? 'inset(0 0 0 55%)' : 'inset(0 55% 0 0)', opacity: .4}, {clipPath: 'inset(0)', opacity: 1}], {duration: 340, easing: OUT});
  }

  /* The icons of css/studio/icons.css, cut into the parts that move. At rest each one is the same drawing. */
  const FOLD = -50.19;  // the crease of the page, from (14, 21) to (19, 15)
  const flip = k => `rotate(${FOLD}deg) scale(1, ${k}) rotate(${-FOLD}deg)`;
  const drop = (y, delay, turn = 0) => [[{transform: `translateY(${-y}px) rotate(${turn}deg)`, opacity: 0}, {transform: `translateY(-${y * .6}px) rotate(${turn}deg)`, opacity: 1, offset: .25, easing: 'cubic-bezier(.5, 0, .9, .6)'},
    {transform: 'translateY(1px) rotate(0)', offset: .78}, {transform: 'none'}], {duration: 270, delay}];
  const write = (delay, duration = 170) => [[{transform: 'scaleX(0)'}, {transform: 'none'}], {duration, delay, easing: BOTH}];
  const grow = delay => [[{transform: 'scaleY(.15)'}, {transform: 'scaleY(1.1)', offset: .7}, {transform: 'none'}], {duration: 250, delay, easing: OUT}];
  const rise = delay => [[{transform: 'translateY(7px)', opacity: 0}, {transform: 'translateY(-1px)', opacity: 1, offset: .7}, {transform: 'none'}], {duration: 260, delay, easing: OUT}];
  const part = (draw, motion, origin = '12px 12px') => ({draw, motion, origin});
  const side = () => (rtl() ? '15px 12px' : '9px 12px');
  const ICONS = {
    // the screen lights up from its middle line, and the picture comes on
    lectures: () => [part('<path d="M12 16v5"/>'),
      part('<path class="mo-lamp" fill="var(--mo-lamp)" stroke="none" d="M3 4h18v12H3z"/>', [[{transform: 'scaleY(.04)', opacity: 1}, {transform: 'none', opacity: 1, offset: .45}, {transform: 'none', opacity: 1, offset: .7}, {transform: 'none', opacity: 0}], {duration: 400, delay: 50, easing: OUT}], '12px 10px'),
      part('<path d="M3 4h18v12H3z"/>'),
      part('<path fill="currentColor" stroke="none" d="M10 7.5v5l4.6-2.5z"/>', [[{transform: 'scale(0)'}, {transform: 'scale(1.25)', offset: .7}, {transform: 'none'}], {duration: 220, delay: 180, easing: OUT}], '12px 10px')],
    // the books land one on the other, and the last one leans
    practice: () => [part('<path d="M4 20h16"/>'), part('<path fill="currentColor" stroke="none" d="M6 15h12v3.4H6z"/>', drop(6, 0)),
      part('<path fill="currentColor" stroke="none" d="M6 10h12v3.4H6z"/>', drop(8, 70)), part('<path d="m7 7 10-2.4"/>', drop(8, 150, 13), '7px 7px')],
    // the lines of the work are written
    work: () => [part('<path d="M6 3h8l4 4v14H6zM14 3v4h4"/>'), part('<path d="M9 12h6"/>', write(70), side()), part('<path d="M9 16h4"/>', write(220, 140), side())],
    // the corner of the page folds over its crease
    page: () => [part('<path d="M14 21H5V3h14v12z"/>'), part('<path fill="var(--mo-lamp)" fill-opacity="0" d="M14 21v-6h5"/>', [[{transform: flip(-1), fillOpacity: 1}, {transform: flip(-1), fillOpacity: 1, offset: .15}, {transform: flip(1), fillOpacity: 1, offset: .75}, {transform: flip(1), fillOpacity: 0}], {duration: 420, easing: BOTH}], '16.5px 18px')],
    // they take their seats
    students: () => [part('<circle fill="currentColor" stroke="none" cx="8" cy="8" r="3.5"/><path fill="currentColor" stroke="none" d="M2 20c0-5 2.5-7 6-7s6 2 6 7z"/>', rise(30)),
      part('<circle fill="currentColor" stroke="none" cx="17" cy="9.5" r="2.7"/><path fill="currentColor" stroke="none" d="M15.5 20c0-3-.6-5-1.8-6.3 4-1.4 8.3.3 8.3 6.3z"/>', rise(130))],
    forum: () => [part('<path d="M4 4h16v12h-8l-5 4v-4H4z"/>'), part('<path d="M8 8.5h8"/>', write(60), rtl() ? '16px 12px' : '8px 12px'), part('<path d="M8 12h5"/>', write(190, 140), rtl() ? '13px 12px' : '8px 12px')],
    polls: () => ['M4 12h4v8H4z', 'M10 5h4v15h-4z', 'M16 9h4v11h-4z'].map((d, at) => part(`<path fill="currentColor" stroke="none" d="${d}"/>`, grow(30 + at * 60), '12px 20px'))
  };

  function act(copy, name) {
    const before = copy && getComputedStyle(copy, '::before');
    if (!ICONS[name] || !before || !/url\(/.test(before.maskImage || before.webkitMaskImage || '')) return [];  // the older looks have no icon here
    const size = before.width, holder = document.createElement('template'), parts = ICONS[name]();
    holder.innerHTML = `<svg class="mo-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="width:${size};height:${size}">${parts.map(one => `<g>${one.draw}</g>`).join('')}</svg>`;
    const svg = holder.content.firstChild;
    copy.classList.add('mo-own');
    copy.prepend(svg);
    svg.style.setProperty('--mo-lamp', getComputedStyle(copy).getPropertyValue('--apricot') || 'currentColor');
    return parts.flatMap((one, at) => {
      if (!one.motion) return [];
      const node = name === 'page' ? svg.children[at].firstChild : svg.children[at];
      node.style.transformOrigin = one.origin;
      return [node.animate(one.motion[0], {fill: 'backwards', ...one.motion[1]})];
    });
  }

  /* ---- 3, 4. The new colour of a button spreads from the finger ---- */
  function spread(node, old, point, at = 0) {
    const [background, color] = look(node, 'backgroundColor', 'color'), box = node.getBoundingClientRect();
    if (background === old.background || node.classList.contains('mo-spread')) return;
    const x = Math.min(Math.max(point ? point.x - box.left : rtl() ? box.width - 28 : 28, 0), box.width), y = Math.min(Math.max(point ? point.y - box.top : box.height / 2, 0), box.height);
    const far = Math.hypot(Math.max(x, box.width - x), Math.max(y, box.height - y));
    node.style.setProperty('--mo-new', background);
    node.classList.add('mo-spread');
    const time = {duration: 360, easing: OUT};
    const runs = [node.animate([{clipPath: `circle(8px at ${x}px ${y}px)`}, {clipPath: `circle(${far + 2}px at ${x}px ${y}px)`}], {...time, pseudoElement: '::after'}),
      node.animate([{backgroundColor: old.background, color: old.color}, {backgroundColor: old.background, color, offset: .16}, {backgroundColor: old.background, color}], {duration: time.duration})];
    const mark = node.querySelector('.pv-mark.on');
    if (mark) runs.push(mark.animate([{scale: .4}, {scale: 1.18, offset: .6}, {scale: 1}], {duration: 300, easing: OUT}));
    if (at) runs.forEach(run => { run.currentTime = at; });
    const done = () => { node.classList.remove('mo-spread'); node.style.removeProperty('--mo-new'); };
    runs[0].finished.then(done, done);
  }

  /* The answer to a press may come from the server, on a node that was drawn again meanwhile. A press leaves a ticket:
     where to look, and what to play when the change is there. A ticket is used once and is thrown away after a while.
     My vote is drawn twice within a moment (my answer, then the new totals of the class). With `hold` the motion goes on
     from the same point on the node that took the place of the first one. */
  let ticket = null, watcher = null, ticketEnd = 0;
  function expect(find, play, root, {wait = 4000, hold = 0} = {}) {
    forget();
    if (!root) return;  // the slides were drawn again since the press
    let started = 0, playing = null;
    ticket = () => {
      const node = find(), now = performance.now();
      if (!node || node === playing) return;
      if (!started) { started = now; if (hold) { clearTimeout(ticketEnd); ticketEnd = setTimeout(forget, hold); } else forget(); }
      playing = node;
      play(node, now - started);
    };
    watcher = new MutationObserver(() => ticket?.());
    watcher.observe(root, {childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'src', 'aria-pressed']});
    ticketEnd = setTimeout(forget, wait);
    ticket();
  }
  function forget() { watcher?.disconnect(); clearTimeout(ticketEnd); ticket = watcher = null; }

  function answerPress(button, point) {
    const [background, color] = look(button, 'backgroundColor', 'color'), old = {background, color};
    if (button.matches('.ls-pulse')) {
      const was = button.classList.contains('on');
      return () => expect(() => button.isConnected && button.classList.contains('on') !== was && button, node => spread(node, old, point), byId('live-stage'));
    }
    const list = byId('session-polls-list'), card = button.closest('#session-polls-list > *');
    if (!card || button.classList.contains('selected')) return null;
    const at = [...card.querySelectorAll('.sc-poll-option')].indexOf(button);
    return () => expect(() => { const now = card.querySelectorAll('.sc-poll-option')[at]; return now?.matches('.selected') && now; }, (node, time) => spread(node, old, point, time), list, {hold: 340});
  }

  /* ---- 5. Slides are sheets on a pile: the next one is laid on top, going back lifts the top one off ---- */
  let sheets = null;
  function turnSlide(forward) {
    const image = document.querySelector('#live-stage .ls-board img');
    if (!seen(image) || !image.complete || !image.naturalWidth) return;
    sheets?.();
    const board = image.parentElement, source = image.src, ghost = image.cloneNode();
    ghost.alt = '';
    ghost.className = 'mo-ghost';
    ghost.setAttribute('aria-hidden', 'true');
    expect(() => image.isConnected && image.src !== source && image, () => {
      const off = `inset(0 ${rtl() ? '100%' : '0'} 0 ${rtl() ? '0' : '100%'})`;  // "Next" comes from its own side
      Object.assign(ghost.style, {left: `${image.offsetLeft}px`, top: `${image.offsetTop}px`, width: `${image.offsetWidth}px`, height: `${image.offsetHeight}px`, maxHeight: 'none'});
      const edge = document.createElement('i'), wide = image.offsetWidth, side = rtl() ? 0 : wide;
      edge.className = 'mo-ghost mo-edge';
      Object.assign(edge.style, {left: `${image.offsetLeft - 2}px`, top: ghost.style.top, height: ghost.style.height});
      if (forward) board.prepend(ghost); else board.append(ghost);
      board.append(edge);
      const time = {duration: 300, easing: BOTH, fill: 'forwards'}, turn = frames => (forward ? frames : frames.reverse());
      image.style.position = 'relative';
      const run = (forward ? image : ghost).animate(turn([{clipPath: off}, {clipPath: 'inset(0)'}]), time);
      edge.animate(turn([{translate: `${side}px`}, {translate: `${wide - side}px`}]), time);
      const done = sheets = () => { if (sheets === done) sheets = null; sizes.disconnect(); ghost.remove(); edge.remove(); run.cancel(); image.style.removeProperty('position'); };
      // the notes of the class can change the height of the slide in the middle: then the motion ends at once
      const {offsetWidth: w, offsetHeight: h} = image, sizes = new ResizeObserver(() => { if (image.offsetWidth !== w || image.offsetHeight !== h) done(); });
      sizes.observe(image);
      run.finished.then(done, done);
    }, board);
  }
  const nudge = (button, forward) => button.querySelector('svg')?.animate([{translate: '0'}, {translate: `${(forward !== rtl() ? 1 : -1) * 6}px`, offset: .4}, {translate: '0'}], {duration: 240, easing: OUT});

  /* ---- 6. A course is a book: its cover opens at the side of the page ---- */
  function openBook() {
    const head = document.querySelector('#course-view-section > .page-head'), tabs = byId('course-tabs');
    // On a phone the menu stands fixed inside this head, and a turned parent would carry it away.
    if (!seen(head) || !document.documentElement.classList.contains('studio') || getComputedStyle(tabs).position === 'fixed') return;
    const hinge = rtl() ? '100% 40%' : '0 40%', from = `perspective(1100px) rotateY(${rtl() ? '-' : ''}72deg)`;
    head.animate([{transform: from, transformOrigin: hinge}, {transform: 'perspective(1100px) rotateY(0)', transformOrigin: hinge}], {duration: 400, easing: OUT});
  }

  /* ---- 7. The bell, the account and the refresh key ---- */
  function ring(button) {
    if (button.getAttribute('aria-expanded') !== 'true') return;
    const bell = button.querySelector('svg');
    bell.style.transformOrigin = '50% 12%';
    bell.animate([0, 15, -11, 6, -3, 0].map(turn => ({rotate: `${turn}deg`})), {duration: 440, easing: 'ease-out'});
  }
  // The card of the account is pulled out from under its key.
  function unfold(button) {
    if (button.getAttribute('aria-expanded') !== 'true') return;
    byId('account-card').animate([{clipPath: 'inset(0 -60px 100% -60px)', translate: '0 -10px'}, {clipPath: 'inset(0 -60px -70px -60px)', translate: '0 0'}], {duration: 260, easing: OUT});
  }
  const turn = button => button.querySelector('span')?.animate([{rotate: '0deg'}, {rotate: '360deg'}], {duration: 450, easing: BOTH});

  /* ---- One place listens. The first listener sees the page before the press, the second one after it ---- */
  let after = null;
  function before(event) {
    after = null;
    if (still() || !event.target.closest) return;
    const press = event.type === 'click', target = event.target;
    const menu = target.closest(MENUS);
    if (menu && (press || /^Arrow/.test(event.key))) {
      const from = chosen(menu);
      after = () => { const to = chosen(menu); if (from && to && to !== from) go(menu, from, to); };
      return;
    }
    if (!press) {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') after = () => { if (event.defaultPrevented) turnSlide((event.key === 'ArrowRight') !== rtl()); };
      return;
    }
    const button = target.closest('button, a.btn, .course-card');
    if (!button || button.disabled || button.getAttribute('aria-disabled') === 'true') return;
    const point = event.detail ? {x: event.clientX, y: event.clientY} : null;  // a key has no place on the button
    if (!point && button.matches('.btn, .primary-btn, .sc-poll-option')) button.animate([{scale: 1}, {scale: .97, offset: .35}, {scale: 1}], {duration: 200, easing: OUT});
    if (button.matches('.ls-pulse, button.sc-poll-option')) answerPress(button, point)?.();  // waits for the server
    else if (button.matches('.ls-nav .btn:not(.ls-full)')) { const forward = button.lastElementChild.matches('svg'); nudge(button, forward); turnSlide(forward); }
    else if (button.matches('#notification-button')) after = () => ring(button);
    else if (button.matches('#account-button')) after = () => unfold(button);
    else if (button.matches('#refresh-btn')) turn(button);
    else if (target.closest('#courses-list .course-card') && !target.closest('.course-card-tools')) after = openBook;
  }
  for (const name of ['click', 'keydown']) {
    window.addEventListener(name, before, true);
    window.addEventListener(name, () => { const play = after; after = null; play?.(); });
  }

  /* ---- Called by the page, when the server has said yes ---- */
  const soon = play => (...given) => { if (!still()) requestAnimationFrame(() => play(...given)); };
  return {
    openBook,  // also used by the prototype
    // The lecture started: the screen comes down in the room.
    raise: soon(() => {
      const show = node => node.animate([{clipPath: 'inset(0 0 100% 0)'}, {clipPath: 'inset(0)'}], {duration: 440, easing: OUT});
      expect(() => { const image = document.querySelector('#live-stage .ls-board img'); return seen(image) && image.getAttribute('src') && image; },
        image => (image.complete ? show(image) : image.addEventListener('load', () => show(image), {once: true})), byId('live-stage'));
    }),
    // The student is on the list: the card is laid open from the side where reading starts.
    checkedIn: soon(() => {
      const card = [...document.querySelectorAll('.checkin-card-msg.ok')].find(seen);
      card?.animate([{clipPath: rtl() ? 'inset(0 0 0 100%)' : 'inset(0 100% 0 0)'}, {clipPath: 'inset(0)'}], {duration: 420, easing: OUT});
    }),
    // The work was handed in: it slides down into its folder.
    filed: soon(() => {
      const work = byId('student-feedback-box');
      if (seen(work)) work.animate([{translate: '0 -28px', clipPath: 'inset(28px 0 0 0)', opacity: .2}, {translate: '0 0', clipPath: 'inset(0)', opacity: 1}], {duration: 380, easing: OUT});
    }),
    // What was copied is marked, as if somebody selected it. A link always reads from the left.
    copied: node => {
      if (still() || !seen(node)) return;
      const box = node.getBoundingClientRect(), mark = document.createElement('div');
      mark.className = 'mo-mark';
      Object.assign(mark.style, {left: `${box.left}px`, top: `${box.top + 4}px`, width: `${box.width}px`, height: `${box.height - 8}px`});
      document.body.append(mark);
      const run = mark.animate([{clipPath: 'inset(0 100% 0 0)', opacity: .5}, {clipPath: 'inset(0)', opacity: .5, offset: .5}, {clipPath: 'inset(0)', opacity: .5, offset: .75}, {clipPath: 'inset(0)', opacity: 0}], {duration: 450, easing: OUT});
      const done = () => mark.remove();
      run.finished.then(done, done);
    }
  };
})();
