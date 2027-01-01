/* A "?" beside the title of every area. It opens a window that says what this place is, what a person can do in it,
   and shows a made-up example that moves on with a press. The texts are in areas.js. Nothing here talks to the server.
   "Help" in the bar on top is another thing: the quick tour of the whole site (tour/welcome.js). */
const SCAreaHelp = (() => {
  // Titles that are always in the page. A title that is drawn again and again asks for its button itself: SCAreaHelp.button(area).
  const PLACES = {
    '#courses-heading': 'home', '#past-lectures-heading': 'lectures', '#course-guide-title': 'lectures', '#practice-heading': 'practice',
    '#course-assignments-heading': 'work', '#course-page-heading': 'page', '#course-students-heading': 'students',
    '#btn-rename-draft': 'draft', '#assignment-view-title': 'assignment', '#student-active-tools > h2': 'checkin',
    '#lecturer-active-tools > h3': 'attendance', '#session-attendance-summary > h3': 'attendance',
    '[data-panel="forum"] h3': 'forum', '[data-panel="polls"] h3': 'polls', '[data-panel="unclear"] h3': 'unclear', '[data-panel="summary"] h3': 'summary'
  };
  const overlay = byId('area-help'), example = byId('area-help-example');
  let steps = [], now = 0, chosen = null;

  function button(area) {
    const node = makeButton('area-help', '?', () => open(area));
    node.title = 'What can I do here?';
    node.setAttribute('aria-label', `Help: ${(AREA_HELP.student[area] || AREA_HELP.lecturer[area]).title}`);
    node.setAttribute('aria-haspopup', 'dialog');
    node.dataset.area = area;
    return node;
  }

  // Some areas are another thing after class: "slides" and "slides-after".
  function textOf(area) {
    const mine = AREA_HELP[currentUser.role === 'lecturer' ? 'lecturer' : 'student'];
    return (currentSessionId && !currentSessionIsActive && mine[`${area}-after`]) || mine[area];
  }
  function open(area) {
    const help = currentUser && textOf(area);
    if (!help) return;
    byId('area-help-title').textContent = help.title;
    byId('area-help-about').textContent = help.about;
    byId('area-help-can').replaceChildren(...help.can.map(([name, text]) => {
      const row = makeNode('li');
      row.append(makeNode('strong', '', name), makeNode('span', '', text));
      return row;
    }));
    steps = help.example;
    show(0);
    openDialog('area-help', 'area-help-close');
    overlay.firstElementChild.scrollTop = 0;
  }
  function close() { closeDialog('area-help'); }

  /* ---- The example ---- */
  const PARTS = {
    note: text => makeNode('p', 'ah-note', text),
    code: digits => { const node = numberText('p', 'ah-code', digits); node.setAttribute('data-no-translate', ''); return node; },
    words: (who, text) => part('ah-words', makeNode('b', '', who), makeNode('p', '', text)),
    slide: (title, text) => part('ah-slide', makeNode('strong', '', title), makeNode('span', '', text)),
    tile(title, note, chip, tone = '') {
      const words = part('ah-tile-words', makeNode('strong', '', title), makeNode('span', '', note)), node = part('ah-tile', words);
      if (chip) node.append(makeNode('span', `ah-chip ${tone}`, chip));
      return node;
    },
    // Before the answer these are buttons. After it, the right one and the one that was chosen are marked.
    options(question, options, right) {
      const node = part('ah-options', makeNode('strong', '', question));
      options.forEach((text, index) => {
        if (chosen === null) return node.append(makeButton('ah-option', text, () => { chosen = index; show(now + 1, true); }));
        node.append(makeNode('p', `ah-option ${index === right ? 'right' : index === chosen ? 'wrong' : ''}`, text));
      });
      return node;
    },
    bars: (question, options, percents) => part('ah-options', makeNode('strong', '', question), ...options.map((text, index) => {
      const row = part('ah-bar', makeNode('span', '', text), numberText('b', '', `${percents[index]}%`));
      row.style.setProperty('--part', `${percents[index]}%`);
      return row;
    }))
  };
  function part(className, ...children) {
    const node = makeNode('div', className);
    node.append(...children.filter(child => child.textContent));
    return node;
  }
  function show(step, focus = false) {
    if (step === 0) chosen = null;
    now = step;
    const {parts, press} = steps[step], last = step === steps.length - 1;
    example.replaceChildren(...parts.map(([kind, ...words]) => PARTS[kind](...words)));
    if (press) example.append(makeButton('btn btn-ink btn-sm', press, () => show(step + 1, true)));
    else if (last && step > 0) example.append(makeButton('btn btn-quiet btn-sm', 'Show it again', () => show(0, true)));
    if (!focus) return;
    example.querySelector('button')?.focus({preventScroll: true});  // the one that was pressed is gone
    example.scrollIntoView({block: 'nearest'});
  }

  for (const [place, area] of Object.entries(PLACES)) document.querySelectorAll(place).forEach(node => node.after(button(area)));
  document.addEventListener('sc:leave', close);
  return {button, open, close};
})();
