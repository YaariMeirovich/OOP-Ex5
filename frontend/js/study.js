/* Studying alone: a private note under each slide, and on the course page my notes and practice questions.
   Text of people is only ever set with textContent. Uses the helpers of discussion.js. */
window.SCStudy = (() => {
  const MAX_NOTE = 4000, SAVE_DELAY = 800, REFRESH_EVERY = 30000;
  const DRAFT = 'sc-note:';
  const TAB = Math.random().toString(36).slice(2);  // two tabs never share one draft
  const BOOKMARK = '<svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M6 4h12v16l-6-4.5L6 20z"/></svg>';
  const me = () => currentUser?.email;

  /* ---- Notes: one entry per slide. Every change is first kept on this device, then sent ---- */
  const entries = new Map();

  function entryOf(session, slide) {
    const key = `${session}:${slide}`;
    if (!entries.has(key)) entries.set(key, {email: me(), session, slide, text: '', bookmark: false, version: 0,
      base: null,       // the text on the server as far as this page knows
      dirty: false, busy: false, timer: null, wait: 0, stored: false, theirs: null, state: '', message: ''});
    return entries.get(key);
  }
  const path = (session, slide) => `/api/sessions/${session}/notes${slide === undefined ? '' : `/${slide}`}`;
  const draftKey = entry => `${DRAFT}${entry.email}:${entry.session}:${entry.slide}:${TAB}`;

  function keepDraft(entry) {
    const {email, session, slide, text, bookmark, version} = entry;
    try {
      localStorage.setItem(draftKey(entry), JSON.stringify({email, session, slide, text, bookmark, version, tab: TAB}));
      entry.stored = true;
    } catch (error) { entry.stored = false; }
  }
  function dropDraft(entry) { try { localStorage.removeItem(draftKey(entry)); } catch (error) {} }
  function drafts() {
    const found = [];
    try {
      for (const key of Object.keys(localStorage)) {
        if (!key.startsWith(DRAFT)) continue;
        try { found.push({key, ...JSON.parse(localStorage.getItem(key))}); } catch (error) { localStorage.removeItem(key); }
      }
    } catch (error) {}  // storage is blocked: notes still save while the page is open
    return found;
  }
  function forgetDrafts(keep = () => false) {
    drafts().forEach(draft => { if (!keep(draft)) localStorage.removeItem(draft.key); });
  }

  // Two texts of one note. Neither is dropped unless the other already contains it.
  function joined(mine, theirs) {
    if (mine.includes(theirs)) return mine;
    return theirs.includes(mine) ? theirs : `${mine}\n\n${theirs}`;
  }

  // Text that never reached the server: written offline, or in a page that was closed too early.
  function takeDrafts() {
    forgetDrafts(draft => draft.email === me());
    for (const draft of drafts()) {
      if (draft.tab === TAB) continue;
      const entry = entryOf(draft.session, draft.slide);
      if (entry.dirty) entry.text = joined(entry.text, draft.text);
      else Object.assign(entry, {text: draft.text, bookmark: draft.bookmark, version: draft.version, dirty: true});
      keepDraft(entry);
      if (entry.stored) localStorage.removeItem(draft.key);
    }
    return saveAll();
  }

  function change(entry, values) {
    Object.assign(entry, values, {dirty: true, state: 'waiting'});
    keepDraft(entry);
    clearTimeout(entry.timer);
    if (!entry.theirs) entry.timer = setTimeout(save, SAVE_DELAY, entry);
    drawNote();
  }

  async function save(entry) {
    clearTimeout(entry.timer);
    if (!entry.dirty || entry.busy || entry.theirs || entry.email !== me()) return;
    if (entry.text.length > MAX_NOTE) { entry.state = 'long'; return drawNote(); }
    const {text, bookmark, version} = entry;
    entry.busy = true;
    if (entry.state !== 'offline') entry.state = 'saving';
    drawNote();
    let again = null;
    try {
      const saved = await api(path(entry.session, entry.slide), {method: 'PUT', json: {text, bookmark, version}});
      Object.assign(entry, {version: saved.version, base: text, wait: 0, state: 'saved'});
      entry.dirty = entry.text !== text || entry.bookmark !== bookmark;
      if (entry.dirty) { keepDraft(entry); again = SAVE_DELAY; } else dropDraft(entry);
    } catch (error) {
      try {
        if (error.code !== 'NOTE_CHANGED') throw error;
        if (await mergeTheirs(entry)) again = 0;
      } catch (problem) {
        if (problem.status && problem.status < 500 && problem.status !== 429) {
          Object.assign(entry, {state: 'refused', message: problem.message});
        } else {
          entry.state = 'offline';
          again = entry.wait = Math.min(20000, (entry.wait || 1000) * 2);
        }
      }
    }
    entry.busy = false;
    if (again !== null && entry.email === me()) entry.timer = setTimeout(save, again, entry);
    drawNote();
  }

  // The note changed on another screen. Asks only when both sides have words the other one does not have.
  async function mergeTheirs(entry) {
    const all = await api(path(entry.session));
    const theirs = all.find(note => note.slide === entry.slide) || {text: '', bookmark: false, version: 0};
    if (entry.text === entry.base) entry.text = theirs.text;  // only the bookmark was changed here
    const both = joined(entry.text, theirs.text);
    if (both !== entry.text && both !== theirs.text) {
      Object.assign(entry, {theirs, state: 'conflict'});  // the draft keeps the old version until a choice is made
      return false;
    }
    Object.assign(entry, {text: both, version: theirs.version, base: theirs.text});
    keepDraft(entry);
    return true;
  }
  function settle(entry, text) {
    entry.version = entry.theirs.version;
    entry.theirs = null;
    change(entry, {text});
    save(entry);
  }

  const saveAll = () => Promise.all([...entries.values()].filter(entry => entry.dirty).map(save));

  /* Signing out clears the drafts on this device, so unsaved text is sent first, or the student decides. */
  async function readyToSignOut() {
    await Promise.race([saveAll(), new Promise(resolve => setTimeout(resolve, 3000))]);
    if (![...entries.values()].some(entry => entry.dirty) && !drafts().some(draft => draft.email === me())) return true;
    return confirm('Some of your notes are not saved yet. Sign out and lose them?');
  }

  /* ---- The note under the slide ---- */
  let lecture = null;       // {session, open, whole, loaded, failed}
  let last = null;          // the same lecture opens again when it ends; the note then stays open
  let next = {};            // what the coming lecture page should show: {open, whole, back}
  let back = null;          // {course, session, poll}: a practice question waits for me; {.., again}: a row of the list "Worth another look"
  let ui = null;            // elements of the note

  const shownSlide = () => lecture.whole ? 0 : SCLive.view().slide;
  const shownEntry = () => entryOf(lecture.session, shownSlide());

  async function openNotes(session) {
    const again = last?.session === session ? last : {};
    lecture = {session, open: next.open ?? again.open ?? false, whole: next.whole ?? again.whole ?? false, loaded: false, failed: false};
    last = lecture;
    next = {};
    if (back?.session !== session) back = null;
    buildNote();
    await loadNotes();
    await takeDrafts();
  }

  async function loadNotes() {
    const here = lecture;
    if (!here) return;
    try {
      const notes = await api(path(here.session));
      const found = new Map(notes.map(note => [note.slide, note]));
      for (const slide of found.keys()) entryOf(here.session, slide);
      for (const entry of entries.values()) {
        if (entry.session !== here.session || entry.dirty || entry.busy) continue;
        const {text, bookmark, version} = found.get(entry.slide) || {text: '', bookmark: false, version: 0};
        Object.assign(entry, {text, bookmark, version, base: text});
      }
      Object.assign(here, {loaded: true, failed: false});
    } catch (error) { here.failed = !here.loaded; }
    drawNote();
  }

  function buildNote() {
    const root = makeNode('section', 'sn');
    root.setAttribute('aria-label', 'My note');
    const own = ui = {};  // leaving the page clears ui, and only then does the text box lose focus
    if (back) {
      const bar = ui.back = makeNode('div', 'sn-back');
      const {course: id, poll, again} = back;
      bar.append(makeNode('span', '', again ? 'You came here from your list.' : 'You came here from a practice question.'),
        makeButton('btn btn-marker btn-sm', again ? 'Back to the list' : 'Back to the question', () => (again ? openAgain(id) : openPractice(poll, id))));
      root.appendChild(bar);
    }
    const line = makeNode('div', 'sn-line');
    ui.toggle = makeButton('sn-toggle', '', () => {
      lecture.open = !lecture.open;
      drawNote();
      if (lecture.open) ui.text.focus({preventScroll: false});
    });
    ui.toggle.setAttribute('aria-controls', 'slide-note-body');
    ui.title = makeNode('strong');
    ui.preview = userText('span', 'sn-preview', '');
    ui.hint = makeNode('span', 'sn-preview sn-hint');
    ui.toggle.append(ui.title, ui.preview, ui.hint, chevron());
    ui.bookmark = makeButton('sn-bookmark', '', () => { const entry = shownEntry(); change(entry, {bookmark: !entry.bookmark}); save(entry); });
    ui.bookmark.innerHTML = BOOKMARK;
    line.append(ui.toggle, ui.bookmark);

    ui.body = makeNode('div', 'sn-body');
    ui.body.id = 'slide-note-body';
    ui.text = makeNode('textarea', 'field-control');
    Object.assign(ui.text, {dir: 'auto', maxLength: MAX_NOTE, rows: 4, placeholder: 'Write what you want to remember'});
    ui.text.addEventListener('input', () => change(own.entry, {text: own.text.value}));
    ui.text.addEventListener('blur', () => save(own.entry));
    ui.conflict = makeNode('div', 'sn-conflict');
    ui.whole = makeButton('sc-text-btn', '', () => { lecture.whole = !lecture.whole; drawNote(); });
    const foot = makeNode('div', 'sn-foot');
    foot.append(makeNode('span', 'sc-hint', 'Only you can see this.'), ui.whole);
    ui.body.append(ui.text, ui.conflict, foot);

    ui.state = makeNode('p', 'sn-state');  // outside the body: a problem is visible also when the note is closed
    ui.state.setAttribute('role', 'status');
    root.append(line, ui.body, ui.state);
    byId('slide-notes').replaceChildren(root);
    drawNote();
  }

  // A finished lecture says that some of its slides wait in the list "Worth another look".
  async function pointToList(id, session) {
    const amount = await SCAgain.amountIn(id, session).catch(() => null);
    if (!amount || back || lecture?.session !== session || !ui?.toggle?.isConnected) return;
    const bar = ui.back = makeNode('div', 'sn-back');
    const text = makeNode('span');
    text.append(makeNode('span', '', 'From this lecture:'), ' ', makeNode('strong', '', `${amount} to revisit`));
    bar.append(text, makeButton('btn btn-marker btn-sm', 'See them', () => openAgain(id)));
    ui.toggle.closest('.sn').prepend(bar);
    drawNote();
  }

  // The way back stands directly under the slide. Without slides it stays above the note.
  function placeBack() {
    const board = document.querySelector('#live-stage .ls-board');
    if (ui.back && board && board.nextElementSibling !== ui.back) board.after(ui.back);
  }

  function chevron() {
    const icon = makeNode('span', 'st-chevron');
    icon.setAttribute('aria-hidden', 'true');
    return icon;
  }

  const STATES = {waiting: 'Saving…', saving: 'Saving…', saved: 'Saved', conflict: '',
    long: 'Not saved. A note can have up to 4,000 characters.'};
  function stateText(entry) {
    if (lecture.failed && !entry.state) return 'Could not load your notes. Trying again.';
    if (entry.state === 'offline') return entry.stored ? 'Not saved yet. Kept on this device, trying again.'
      : 'Not saved yet. Keep this page open, trying again.';
    if (entry.state === 'refused') return `Not saved: ${SC_I18N.t(entry.message)}`;
    return STATES[entry.state] || '';
  }

  function drawNote() {
    if (!lecture || !ui) return;
    placeBack();
    const {slide, slideCount} = SCLive.view();
    const entry = ui.entry = shownEntry();
    const place = entry.slide ? `My note on slide ${entry.slide}` : 'My note on the whole lecture';
    ui.title.textContent = place;
    ui.text.setAttribute('aria-label', place);
    ui.toggle.setAttribute('aria-expanded', String(lecture.open));
    ui.preview.textContent = lecture.open ? '' : entry.text.trim().slice(0, 160);
    ui.hint.textContent = lecture.open || entry.text.trim() ? '' : 'Add a note';
    ui.body.classList.toggle('hidden', !lecture.open);
    if (ui.text.value !== entry.text) ui.text.value = entry.text;
    ui.bookmark.setAttribute('aria-pressed', String(entry.bookmark));
    ui.bookmark.setAttribute('aria-label', entry.slide ? 'Bookmark this slide' : 'Bookmark this lecture');
    ui.whole.classList.toggle('hidden', !slideCount);
    ui.whole.textContent = lecture.whole ? `Note on slide ${slide}` : 'Note on the whole lecture';
    const text = stateText(entry);
    if (ui.state.textContent !== text) ui.state.textContent = text;
    ui.state.classList.toggle('sn-problem', ['offline', 'refused', 'long'].includes(entry.state) || (lecture.failed && !entry.state));
    if (ui.theirs !== entry.theirs) { ui.theirs = entry.theirs; drawConflict(entry); }
  }

  function drawConflict(entry) {
    ui.conflict.replaceChildren();
    if (!entry.theirs) return;
    if (!lecture.open) { lecture.open = true; drawNote(); }
    const buttons = makeNode('div', 'sn-buttons');
    buttons.append(
      makeButton('btn btn-marker btn-sm', 'Keep both texts', () => settle(entry, joined(entry.text, entry.theirs.text))),
      makeButton('btn btn-quiet btn-sm', 'Keep only my text above', () => settle(entry, entry.text)));
    ui.conflict.append(makeNode('strong', '', 'This note was also changed on another screen'),
      userText('p', 'sn-theirs', entry.theirs.text), buttons);
  }

  /* ---- The course page ---- */
  let course = null;             // {id, role, notes, cards, at} while the page is open
  let panels = null;             // elements of the page
  const memory = new Map();      // course id -> what was open, so coming back from a slide continues there

  function remembered(id) {
    if (!memory.has(id)) memory.set(id, {again: false, notes: false, practice: false, query: '', marked: false, poll: null, picks: new Map()});
    return memory.get(id);
  }

  async function openCourse(id, role) {
    if (course?.id === id && Date.now() - course.at < REFRESH_EVERY) return;
    if (course?.id !== id) { course = {id, role, notes: null, cards: null, at: 0}; buildCourse(); }
    const here = course;
    here.at = Date.now();
    const base = `/api/courses/${encodeURIComponent(id)}`;
    if (role === 'student') await takeDrafts();
    const load = async (name, url, draw) => {
      try {
        const data = await api(url);
        if (course !== here || JSON.stringify(here[name]) === JSON.stringify(data)) return;
        here[name] = data;
        draw();
      } catch (error) { if (course === here && !here[name]) here.at = 0; }  // the next sync tries again
    };
    await Promise.all([load('cards', `${base}/practice`, drawPractice),
      role === 'student' ? load('notes', `${base}/notebook`, drawNotebook) : null,
      role === 'student' ? SCAgain.load().then(ok => { if (!ok && course === here) here.at = 0; }) : null]);
  }

  function panel(name, title) {
    const root = makeNode('section', 'st-panel hidden'), heading = makeNode('h2');
    const made = {root, count: makeNode('span', 'st-count'), body: makeNode('div', 'st-body')};
    made.body.id = `study-${name}`;
    made.toggle = makeButton('st-toggle', '', () => { const seen = remembered(course.id); seen[name] = !seen[name]; made.sync(); });
    made.toggle.setAttribute('aria-controls', made.body.id);
    made.toggle.append(makeNode('span', '', title), made.count, chevron());
    made.sync = () => {
      const open = remembered(course.id)[name];
      made.toggle.setAttribute('aria-expanded', String(open));
      made.body.classList.toggle('hidden', !open);
    };
    heading.appendChild(made.toggle);
    root.append(heading, made.body);
    made.sync();
    return made;
  }

  function buildCourse() {
    panels = {practice: panel('practice', 'Practice questions'), notes: panel('notes', 'My notes')};
    if (course.role === 'student') panels = {again: panel('again', 'Worth another look'), ...panels};
    byId('course-study').replaceChildren(...Object.values(panels).map(({root}) => root));
    if (panels.again) SCAgain.open(course.id, panels.again);
    const seen = remembered(course.id), box = panels.notes;
    box.tools = makeNode('div', 'nb-tools');
    const search = makeNode('input', 'field-control');
    Object.assign(search, {type: 'search', value: seen.query, placeholder: 'Search my notes', maxLength: 200, dir: 'auto'});
    search.setAttribute('aria-label', 'Search my notes');
    search.addEventListener('input', () => { seen.query = search.value; drawNoteList(); });
    const marked = makeNode('label', 'nb-marked'), check = makeNode('input');
    Object.assign(check, {type: 'checkbox', checked: seen.marked});
    check.addEventListener('change', () => { seen.marked = check.checked; drawNoteList(); });
    marked.append(check, makeNode('span', '', 'Bookmarks only'));
    const download = makeNode('a', 'nb-export', 'Download as Markdown');
    Object.assign(download, {href: `/api/courses/${encodeURIComponent(course.id)}/notebook.md?language=${document.documentElement.lang}`, download: ''});
    box.tools.append(search, marked, download);
    box.list = makeNode('div', 'nb-list');
    box.body.append(box.tools, box.list);
  }

  // Lecture names are words of the lecturer; "Lecture #4" is ours and can be translated.
  const lectureName = (tag, className, title) => /^Lecture #\d+$/.test(title) ? makeNode(tag, className, title) : userText(tag, className, title);

  function drawNotebook() {
    const count = course.notes.length;
    panels.notes.root.classList.remove('hidden');
    panels.notes.count.textContent = count === 0 ? 'No notes yet' : count === 1 ? '1 note' : `${count} notes`;
    panels.notes.tools.classList.toggle('hidden', !count);
    drawNoteList();
  }

  // Filtered on this page, so the words a student searches for never travel in an address.
  function drawNoteList() {
    const {query, marked} = remembered(course.id), list = panels.notes.list;
    const wanted = query.trim().toLowerCase();
    const found = course.notes.filter(note => (!marked || note.bookmark)
      && (note.text.toLowerCase().includes(wanted) || note.lecture_title.toLowerCase().includes(wanted)));
    list.replaceChildren();
    if (!found.length) {
      list.appendChild(makeNode('p', 'st-empty', course.notes.length ? 'No note matches.'
        : 'Open a lecture and write under a slide. Your notes from every lecture are collected here.'));
      return;
    }
    let session = null;
    for (const note of found) {
      if (note.session_id !== session) { session = note.session_id; list.appendChild(lectureName('h3', '', note.lecture_title)); }
      const item = makeNode('article', 'nb-note'), head = makeNode('div', 'nb-head');
      head.appendChild(makeButton('nb-open', note.slide ? `Open slide ${note.slide}` : 'Open the lecture',
        () => openAt(note.session_id, note.slide, {open: true, whole: !note.slide})));
      if (note.bookmark) {
        const mark = makeNode('span', 'nb-mark');
        mark.innerHTML = BOOKMARK;
        mark.appendChild(makeNode('span', '', 'Bookmarked'));
        head.appendChild(mark);
      }
      item.appendChild(head);
      if (note.text.trim()) item.appendChild(userText('p', '', note.text));
      list.appendChild(item);
    }
  }

  async function openAt(session, slide, {open, whole, poll, again, show} = {}) {
    next = {open, whole};
    back = poll || again ? {course: course.id, session, poll, again} : null;
    try {
      const opening = openLecture(session);
      // The slide area is empty until the first state arrives; then it is brought into view once.
      if (!show) document.addEventListener('sc:view', () => bringIntoView(() => byId('live-stage')), {once: true});
      await opening;
      if (slide) SCLive.show(slide);
      if (show) showPoll(show);  // a question of a lecture without slides
    } catch (error) { next = {}; back = null; showToast(error.message, true); }
  }

  /* ---- Practice: one question at a time. The answer is on the page only once the server has sent it ---- */
  function drawPractice() {
    const {root, count, body} = panels.practice, cards = course.cards, student = course.role === 'student';
    root.classList.toggle('hidden', !cards.length);
    if (!cards.length) return;
    if (!student) {
      count.textContent = cards.length === 1 ? '1 question' : `${cards.length} questions`;
      body.replaceChildren(makeNode('p', 'sc-hint', 'Students see these after class. You see class totals only, without names.'),
        ...cards.map(lecturerCard));
      return;
    }
    const seen = remembered(course.id), left = cards.filter(card => !card.solved), solved = cards.filter(card => card.solved);
    count.textContent = left.length ? `${left.length} left to solve` : 'All solved';
    const current = cards.find(card => card.poll_id === seen.poll) || left[0];
    seen.poll = current ? current.poll_id : null;
    const shown = [];
    if (current) shown.push(questionCard(current, left));
    else shown.push(makeNode('p', 'pr-done', 'You solved every question. You can read the explanations again below.'));
    const done = solved.filter(card => card !== current);
    if (done.length) {
      const box = makeNode('details', 'pr-solved');
      box.open = !current;
      box.append(makeNode('summary', '', `Solved (${done.length})`), ...done.map(card => {
        const item = makeNode('div', 'pr-old');
        item.append(userText('strong', '', card.question), ...explanation(card), sourceButton(card));
        return item;
      }));
      shown.push(box);
    }
    body.replaceChildren(...shown);
  }

  function explanation(card) {
    const nodes = [makeNode('span', 'pr-label', 'Correct answer'), userText('p', 'pr-answer', card.options[card.correct_option])];
    if (card.explanation) nodes.push(makeNode('span', 'pr-label', 'Why'), userText('p', 'pr-why', card.explanation));
    return nodes;
  }

  function sourceButton(card, className = 'link-btn') {
    return makeButton(className, card.slide ? `Look at slide ${card.slide}` : 'Open the lecture',
      () => openAt(card.session_id, card.slide, {poll: card.poll_id}));
  }

  // The answers of a question, here and in "Worth another look".
  function optionGroup(card, name, picked, onPick) {
    const known = card.correct_option !== null, wrong = card.tries > 0 && !card.solved;
    const group = makeNode('div', 'pr-options');
    group.setAttribute('role', 'radiogroup');
    group.setAttribute('aria-label', 'Answers');
    card.options.forEach((text, index) => {
      const row = makeNode('label', 'pr-option'), input = makeNode('input');
      Object.assign(input, {type: 'radio', name, value: index, disabled: card.solved,
        checked: card.solved ? index === card.correct_option : picked === index});
      input.dataset.key = `${name}-${index}`;
      input.addEventListener('change', () => onPick(index));
      row.append(input, userText('span', '', text));
      if (known && index === card.correct_option) { row.classList.add('right'); row.appendChild(makeNode('small', '', 'Correct')); }
      else if (wrong && index === card.last_option) { row.classList.add('wrong'); row.appendChild(makeNode('small', '', 'Not this one')); }
      group.appendChild(row);
    });
    return group;
  }

  function questionCard(card, left) {
    const seen = remembered(course.id), form = makeNode('form', 'pr-card');
    const known = card.correct_option !== null, wrong = card.tries > 0 && !card.solved;
    form.dataset.poll = card.poll_id;
    form.append(lectureName('span', 'pr-from', card.lecture_title), userText('h3', '', card.question));
    form.querySelector('h3').tabIndex = -1;
    const check = makeNode('button', 'btn btn-marker', wrong ? 'Try again' : 'Check my answer');
    check.type = 'submit';
    check.disabled = !seen.picks.has(card.poll_id);
    form.appendChild(optionGroup(card, `practice-${card.poll_id}`, seen.picks.get(card.poll_id),
      index => { seen.picks.set(card.poll_id, index); check.disabled = false; }));

    const status = makeNode('div', 'pr-status');
    if (card.solved) status.append(makeNode('strong', 'pr-right', 'Correct'), ...explanation(card));
    else if (known) status.append(...explanation(card));
    else if (wrong) status.append(makeNode('strong', '', 'Not yet'), makeNode('p', '', card.slide
      ? 'Look at the slide it comes from, then try again.' : 'Look at the lecture it comes from, then try again.'));
    form.appendChild(status);

    const buttons = makeNode('div', 'pr-buttons');
    if (wrong) buttons.appendChild(sourceButton(card, 'btn btn-ink'));
    if (!card.solved) buttons.appendChild(check);
    if (wrong && !known) buttons.appendChild(makeButton('sc-text-btn', 'Show the explanation', () => send(card, 'reveal')));
    const others = left.filter(item => item !== card);
    if (others.length || card.solved) buttons.appendChild(makeButton(card.solved ? 'btn btn-marker' : 'sc-text-btn',
      others.length ? 'Next question' : 'Finish', () => {
        const at = course.cards.indexOf(card);
        seen.poll = (others.find(item => course.cards.indexOf(item) > at) || others[0])?.poll_id ?? null;
        drawPractice();
        focusQuestion();
      }));
    form.appendChild(buttons);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (seen.picks.has(card.poll_id)) send(card, 'answer', {option: seen.picks.get(card.poll_id)});
    });
    return form;
  }

  async function send(card, action, json) {
    const here = course, form = panels.practice.body.querySelector('.pr-card');
    if (form.dataset.busy) return;
    form.dataset.busy = '1';
    form.setAttribute('aria-busy', 'true');
    try {
      const {solved, tries, last_option, correct_option, explanation: why} = await api(`/api/practice/${card.poll_id}/${action}`, {method: 'POST', json});
      Object.assign(card, {solved, tries, last_option, correct_option, explanation: why});
      remembered(here.id).picks.delete(card.poll_id);
      if (course !== here) return;
      // A refresh may have replaced the list while the answer was on its way.
      const now = here.cards.find(item => item.poll_id === card.poll_id);
      if (now) Object.assign(now, card);
      drawPractice();
      announcePage('sc:practice-changed');  // the next steps show a missed question until it is solved
      const status = panels.practice.body.querySelector('.pr-status');
      status.tabIndex = -1;
      status.focus({preventScroll: true});  // a screen reader reads the result
      status.scrollIntoView({block: 'nearest'});
    } catch (error) {
      delete form.dataset.busy;
      form.removeAttribute('aria-busy');
      showToast(error.message, true);
      if (error.status === 409 && course === here) { here.at = 0; openCourse(here.id, here.role); }  // no longer in practice
    }
  }

  function lecturerCard(card) {
    const item = makeNode('div', 'pr-old'), from = makeNode('p', 'pr-from');
    from.appendChild(lectureName('span', '', card.lecture_title));
    if (card.slide) from.appendChild(makeNode('span', '', `Slide ${card.slide}`));
    item.append(from, userText('strong', '', card.question),
      makeNode('p', 'pr-total', card.few ? 'Fewer than 3 students have tried it'
        : `${card.first_correct} of ${card.students} correct on the first try`),
      makeButton('link-btn row-remove', 'Remove from practice', async event => {
        event.target.disabled = true;
        try {
          await api(`/api/polls/${card.poll_id}/practice`, {method: 'PATCH', json: {in_practice: false}});
          course.at = 0;
          await openCourse(course.id, course.role);
        } catch (error) { event.target.disabled = false; showToast(error.message, true); }
      }));
    return item;
  }

  function focusQuestion() {
    const root = panels.practice.root;
    (root.querySelector('.pr-card h3') || panels.practice.toggle).focus({preventScroll: true});
    bringIntoView(() => root);
  }

  /* ---- Direct links from other parts of the page ---- */
  async function showPanel(name, id) {
    remembered(id)[name] = true;
    back = null;
    if (course?.id !== id) {
      if (currentCourseId === id) goBackToCourse(); else openCourseView(id);
    }
    course.at = 0;
    await openCourse(id, currentUser.role);
    if (course?.id !== id) return false;
    panels[name].sync();
    return true;
  }
  async function openPractice(poll, id = currentCourseId) {
    if (poll) remembered(id).poll = poll;
    if (!await showPanel('practice', id)) return;
    if (!course.cards?.length) return showToast('There are no practice questions now.');
    drawPractice();
    focusQuestion();
  }

  // Only when the student asks for it: the list opens, and the keyboard goes to its title or to the row it left.
  async function openAgain(id = currentCourseId) {
    if (!await showPanel('again', id) || panels.again.root.contains(document.activeElement)) return;
    panels.again.toggle.focus({preventScroll: true});
    bringIntoView(() => panels?.again?.root);
  }

  /* ---- Page events ---- */
  document.addEventListener('sc:leave', () => {
    saveAll();
    SCAgain.close();
    lecture = ui = course = panels = null;
    byId('slide-notes').replaceChildren();
    byId('course-study').replaceChildren();
    if (currentUser) return;
    entries.forEach(entry => clearTimeout(entry.timer));  // nothing of this student stays for the next one
    entries.clear();
    memory.clear();
    last = back = null;
    next = {};
  });
  document.addEventListener('sc:lecture', ({detail}) => { 
    if (detail.role !== 'student') return;
    openNotes(detail.sessionId);
    if (!detail.isActive && back?.session !== detail.sessionId) pointToList(detail.courseId, detail.sessionId);
  });
  document.addEventListener('sc:course', ({detail}) => { back = null; openCourse(detail.courseId, detail.role); });
  document.addEventListener('sc:open-practice', ({detail}) => openPractice(detail?.pollId));
  document.addEventListener('sc:open-again', () => openAgain());
  document.addEventListener('sc:practice-changed', ({detail}) => {  // answered in the list above: the same question is here too
    if (detail?.inList && course) { course.at = 0; openCourse(course.id, course.role); }
  });
  document.addEventListener('sc:open-source', ({detail}) => openAt(detail.sessionId, detail.slide, {poll: detail.pollId}));
  document.addEventListener('sc:view', drawNote);
  document.addEventListener('sc:state', drawNote);
  function online() { if (me()) { saveAll(); if (lecture?.failed) loadNotes(); } }
  window.addEventListener('online', online);
  document.addEventListener('sc:connection', ({detail}) => { if (detail.connected) online(); });
  window.addEventListener('pagehide', saveAll);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) saveAll(); else loadNotes();  // the note may have changed on the phone meanwhile
  });

  return {openPractice, openAt, optionGroup, explanation, readyToSignOut, forgetDrafts: () => forgetDrafts()};
})();
