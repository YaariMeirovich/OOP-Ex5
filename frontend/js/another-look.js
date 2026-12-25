/* "Worth another look": the slides that were not clear to this student, on the course page above the practice questions.
   The server knows wrong votes, bookmarks and open practice (backend/learning/another_look.py). "I'm lost" is known only to
   this device: the mark is kept in localStorage, joins the list here, and is never sent or named to the server.
   "Ask to go over it in class" is a separate button. It sends the slide, never why the slide is in the list. */
window.SCAgain = (() => {
  const el = makeNode, SHOWN = 3;
  const PREFIX = 'sc-lost:', MAX_LECTURES = 40, MAX_SLIDES = 200, LONG_AGO = 6 * 60 * 60 * 1000;
  const me = () => currentUser?.email;
  const isPhone = () => matchMedia('(pointer: coarse)').matches || innerWidth <= 640;
  const here = text => (isPhone() ? text : text.replace('this phone', 'this device'));

  /* ---- "I'm lost" on this device: one entry for each account and lecture ---- */
  const keyOf = session => `${PREFIX}${me()}:${session}`;
  const hadKey = course => `${PREFIX}${me()}:had:${course}`;  // a mark was here once, so the empty list says "everything"
  function entries() {
    const found = [];
    try {
      for (const key of Object.keys(localStorage)) {
        if (!key.startsWith(PREFIX)) continue;
        try { found.push({key, ...JSON.parse(localStorage.getItem(key))}); } catch (error) { localStorage.removeItem(key); }
      }
    } catch (error) {}  // storage is blocked: the list still shows what the server knows
    return found;
  }
  const marks = course => entries().filter(entry => entry.email === me() && Array.isArray(entry.slides) && entry.course === course);
  function store(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; } catch (error) { return false; }
  }
  function drop(key) { try { localStorage.removeItem(key); } catch (error) {} }

  // Returns whether the mark is really kept. where = {session, course, title, slide}; slide 0 is a lecture without slides.
  function remember({session, course: id, title, slide}) {
    if (!me()) return false;
    const old = entries().find(entry => entry.key === keyOf(session));
    const slides = [...new Set([...(old?.slides || []), slide])].slice(-MAX_SLIDES);
    if (!store(keyOf(session), {email: me(), session, course: id, title, slides, at: Date.now(), ended: false})) return false;
    entries().filter(entry => entry.email === me() && entry.slides).sort((a, b) => b.at - a.at).slice(MAX_LECTURES).forEach(entry => drop(entry.key));
    return true;
  }
  function unmark({session, slide}) {
    const old = entries().find(entry => entry.key === keyOf(session));
    if (!old) return;
    const {key, ...entry} = old, slides = old.slides.filter(number => number !== slide);
    if (slides.length) store(key, {...entry, slides}); else drop(key);
  }
  function forget() {  // signing out
    entries().forEach(entry => drop(entry.key));
    known.clear();
    memory.clear();
    course = null;
  }
  document.addEventListener('sc:leave', () => {  // signed out here or by the server: the next student of this browser sees nothing
    if (currentUser) return;
    known.clear();
    memory.clear();
    course = null;
  });
  document.addEventListener('sc:state', ({detail: {state}}) => {
    if (state.is_active || !me()) return;
    const entry = entries().find(item => item.key === keyOf(state.session_id));
    if (entry && !entry.ended) { const {key, ...rest} = entry; store(key, {...rest, ended: true}); }
  });

  /* ---- The list: what the server knows, together with the marks of this device ---- */
  const known = new Map();   // course id -> the last answer of the server, so coming back from a slide shows the list at once
  const memory = new Map();  // course id -> what the student was doing in the list
  let course = null;         // {id, panel, loading, failed, drawn, said} while the page is open
  const REASONS = ['lost', 'vote', 'bookmark', 'practice'];

  function seen(id = course.id) {
    if (!memory.has(id)) memory.set(id, {open: null, all: false, picks: new Map(), tried: new Map(), noted: null, cleared: null, solved: null, back: null});
    return memory.get(id);
  }

  function lectures() {
    const data = known.get(course.id), mine = marks(course.id), {cleared, solved} = seen();
    const list = data ? data.lectures : mine.filter(entry => course.failed || entry.ended || Date.now() - entry.at > LONG_AGO)
      .sort((a, b) => b.session - a.session)
      .map(entry => ({session_id: entry.session, title: entry.title || `Lecture #${entry.session}`, slide_count: 0, names: [], items: [], questions: [], requests: [], planned: [], covered: [], returned: []}));
    return list.map(lecture => {
      const {session_id: session, title} = lecture, rows = new Map();
      const add = (slide, values) => {
        const old = rows.get(slide) || {key: `${session}:${slide}`, session, slide, name: lecture.names[slide - 1] || '', reasons: [], questions: [], version: null, lost: false};
        rows.set(slide, {...old, ...values, reasons: [...old.reasons, ...values.reasons]});
      };
      lecture.items.forEach(item => add(item.slide, {reasons: item.reasons, version: item.version,
        questions: lecture.questions.filter(question => item.questions.includes(question.poll_id))}));
      for (const slide of mine.find(entry => entry.session === session)?.slides || []) {
        const last = lecture.questions.filter(question => question.slide === slide).slice(-1);
        add(slide, {reasons: ['lost'], lost: true, ...(rows.has(slide) ? {} : {questions: last})});
      }
      const gone = slide => cleared?.session === session && cleared.slide === slide;
      // A request stays in sight also when nothing else lists the slide any more, so it can always be taken back.
      for (const slide of [...lecture.requests, ...lecture.returned]) if (!rows.has(slide) && !gone(slide))
        add(slide, {reasons: [], questions: lecture.questions.filter(question => question.slide === slide).slice(-1)});
      // A practice question that was just solved here leaves the server's list. The answer stays until the student goes on.
      if (solved?.session === session && !rows.has(solved.slide)) rows.set(solved.slide, {...solved, gone: true, version: null, reasons: [],
        questions: lecture.questions.filter(question => solved.questions.some(old => old.poll_id === question.poll_id))});
      if (cleared?.session === session && !rows.has(cleared.slide)) rows.set(cleared.slide, {...cleared, cleared: true});
      rows.forEach(row => Object.assign(row, {asked: lecture.requests.includes(row.slide), answered: lecture.returned.includes(row.slide),
        planned: lecture.planned.includes(row.slide), covered: lecture.covered.includes(row.slide)}));
      return {session, title, rows: [...rows.values()].sort((a, b) => a.slide - b.slide)};
    }).filter(lecture => lecture.rows.length);
  }
  const NOT_YET = () => `${PREFIX}${me()}:not-yet`;  // "Not yet" was the answer for these slides. Signing out deletes it with the marks.
  const notYet = () => entries().find(entry => entry.key === NOT_YET())?.rows || [];
  const returned = row => row.covered && !row.asked && !row.planned && !notYet().includes(row.key);  // the class went back to it, and the student did not say yet if it helped
  const waiting = () => lectures().flatMap(lecture => lecture.rows).filter(row => !row.cleared);
  const amount = rows => {
    const word = rows.some(row => !row.slide) ? 'topic' : 'slide';
    return rows.length === 1 ? `1 ${word}` : `${rows.length} ${word}s`;
  };
  const step = id => {  // the line of "Your next steps"
    const rows = course?.id === id ? waiting() : [];
    return rows.length ? `${amount(rows)} to revisit` : null;
  };

  const planned = id => {  // only what the lecturer shared in the preparation
    const rows = course?.id === id ? waiting() : [], some = rows.filter(row => row.planned), back = rows.filter(returned);
    if (back.length) return `The class went back to ${amount(back)}. Clear now?`;
    return !some.length ? null : some.length === rows.length ? 'Planned for the next class' : `${amount(some)} planned for the next class`;
  };

  async function load() {
    const asked = course, began = Date.now(), edits = asked?.edits;
    if (!asked) return true;
    try {
      const data = await api(`/api/courses/${encodeURIComponent(asked.id)}/another-look`);
      if (asked !== course) return true;
      if (edits !== asked.edits) return load();  // the student decided something meanwhile, so this answer is old
      known.set(asked.id, data);
      asked.failed = false;
      const there = new Set([...data.lectures.map(lecture => lecture.session_id), ...data.live]);
      marks(asked.id).filter(entry => !there.has(entry.session) && entry.at < began).forEach(entry => drop(entry.key));  // a deleted lecture
    } catch (error) {
      if (asked !== course) return true;
      asked.failed = true;
    }
    asked.loading = false;
    draw(true);
    return !asked.failed;
  }

  /* ---- Drawing ---- */
  const find = key => course?.panel.root.querySelector(`[data-key="${CSS.escape(key)}"]`);
  function focus(node) {
    if (!node) return;
    node.focus({preventScroll: true});
    node.scrollIntoView({block: 'nearest'});
  }
  // Read aloud, politely. The words on the page say the same.
  function say(...texts) { course?.said.replaceChildren(...texts.map(text => el('span', '', text))); }
  function button(look, text, key, onClick) { const node = makeButton(look, text, onClick); node.dataset.key = key; return node; }

  function open(id, panel) {
    entries().filter(entry => entry.email !== me()).forEach(entry => drop(entry.key));  // somebody else used this browser
    course = {id, panel, loading: true, failed: false, busy: false, edits: 0, drawn: '', said: el('p', 'sr-only')};
    course.said.setAttribute('role', 'status');
    panel.root.append(course.said);
    panel.root.classList.add('al');
    draw();
    const back = seen().back;
    if (!back) return;
    seen().back = null;
    if (!waiting().some(row => row.key === back)) return focus(panel.toggle);
    focus(find(back));
    bringIntoView(() => find(back));
  }
  function close() { course = null; }

  function draw(quiet = false) {
    if (!course) return;
    const {panel, loading, failed} = course, list = lectures(), rows = waiting(), data = known.get(course.id);
    const had = Boolean(data?.had_items || seen().cleared || entries().some(entry => entry.key === hadKey(course.id)));
    const now = JSON.stringify([data, list, had, loading, failed]);
    if (quiet && course.drawn === now) return;
    course.drawn = now;
    panel.root.classList.toggle('hidden', !rows.length && !had && !failed);
    panel.count.textContent = rows.length ? amount(rows) : failed ? 'We could not load the whole list.' : loading && !data ? 'Loading the list…' : 'No slides now';
    const key = panel.body.contains(document.activeElement) && document.activeElement.dataset.key;
    const nodes = [el('p', 'sc-hint', 'Only you can see this list.')];
    if (rows.some(row => row.lost)) nodes.push(el('p', 'sc-hint', here('The slides where you pressed "I\'m lost" are saved only on this phone. Signing out deletes them.')));
    if (failed) {
      const box = el('div', 'al-failed');
      box.append(el('p', '', 'We could not load the whole list.'), button('btn btn-quiet', 'Try again', 'reload', async () => {
        course.loading = true; course.failed = false;
        draw();
        say('Loading the list…');
        const ok = await load();
        say(ok ? '' : 'We could not load the whole list.');
        focusIfLost(ok ? panel.toggle : find('reload'));
      }));
      nodes.push(box);
    } else if (loading && !data) nodes.push(el('p', 'st-empty', 'Loading the list…'));
    nodes.push(...groups(list));
    if (rows.length > SHOWN) nodes.push(button('sc-text-btn al-all', seen().all ? 'Show fewer' : 'Show all', 'all', () => { seen().all = !seen().all; draw(); }));
    if (!rows.length && had && !failed && !(loading && !data)) nodes.push(el('p', 'pr-done al-done', DONE));
    panel.body.replaceChildren(...nodes);
    if (key) focusIfLost(find(key) || panel.toggle);
    announcePage('sc:again-changed');
  }
  const DONE = 'You have been through everything. No slides to revisit now.';

  function groups(list) {
    const nodes = [];
    let shown = 0;
    for (const {session, title, rows} of list) {
      const visible = rows.filter(row => row.cleared || seen().all || row.key === seen().open || returned(row) || shown < SHOWN ? (shown += !row.cleared, true) : false);
      if (!visible.length) continue;
      const box = el('ul', 'al-list');
      box.append(...visible.map(row => (row.cleared ? clearedRow(row) : listRow(row))));
      nodes.push(title === `Lecture #${session}` ? el('h3', 'al-lecture', title) : userText('h3', 'al-lecture', title), box);
    }
    return nodes;
  }

  function place(row) {
    const text = el('span', 'al-place');
    const question = !row.slide && row.questions.length ? row.questions[0].question : '';  // a lecture without slides
    text.append(question ? userText('strong', '', question) : el('strong', '', row.slide ? `Slide ${row.slide}` : 'The whole lecture'));
    if (row.name) text.append(userText('span', 'al-name', row.name));
    return text;
  }
  function reasonText(reason, row) {
    return {lost: 'You pressed "I\'m lost"', vote: 'Your vote was not correct', practice: 'A practice question is still open',
      bookmark: row.slide ? 'You bookmarked it' : 'You bookmarked this lecture'}[reason];
  }

  function clearedRow(row) {
    const item = el('li', 'al-item al-cleared'), text = el('span', 'al-what');
    text.append(place(row), el('span', 'al-mark', 'Marked as clear'));
    if (row.tookBack) text.append(el('span', 'al-why', 'Your request was taken back'));
    item.append(text, button('btn btn-quiet', 'Undo', `undo:${row.key}`, () => undo(row)));
    return item;
  }

  function listRow(row) {
    const item = el('li', 'al-item'), isOpen = seen().open === row.key;
    const toggle = button('al-row', null, row.key, () => {
      Object.assign(seen(), {open: isOpen ? null : row.key, noted: null});
      draw();
      if (!isOpen) find(row.key)?.closest('.al-item').scrollIntoView({block: 'nearest'});
    });
    const text = el('span', 'al-what'), why = el('span', 'al-why');
    REASONS.filter(reason => row.reasons.includes(reason)).forEach((reason, index) => why.append(...(index ? [' · '] : []), el('span', '', reasonText(reason, row))));
    if (row.gone) why.append(el('span', '', 'Correct'));
    text.append(place(row), why);
    if (seen().noted === row.key) text.append(el('span', 'al-mark', 'Kept in your list'));
    const icon = el('span', 'st-chevron');
    icon.setAttribute('aria-hidden', 'true');
    toggle.append(text, icon);
    toggle.setAttribute('aria-expanded', String(isOpen));
    item.append(toggle);
    if (isOpen) { toggle.setAttribute('aria-controls', 'al-open'); item.append(details(row)); }
    item.append(...inClass(row));
    return item;
  }

  /* ---- Ask to go over it in class: only this button sends it ---- */
  function inClass(row) {
    const box = el('div', 'al-ask');
    const state = row.planned ? 'Planned for the next class' : row.covered && !row.asked ? 'The class went back to this' : null;
    if (row.asked) box.append(el('span', 'al-mark', 'You asked to go over it in class'));
    if (state) box.append(el('span', 'al-state', state));
    if (returned(row) && seen().open !== row.key) {  // two answers in one press; the open slide has its own buttons
      box.append(el('span', 'al-clear-now', 'Is it clear now?'), button('btn btn-quiet btn-sm', 'Yes, it is clear', `yes:${row.key}`, () => decide(row, 'clear')),
        button('btn btn-quiet btn-sm', 'Not yet', `no:${row.key}`, () => {
          store(NOT_YET(), {email: me(), rows: [...notYet(), row.key].slice(-MAX_SLIDES)});
          seen().open = row.key;
          draw();
          focus(find(`ask:${row.key}`) || find(row.key));
        }));
      return [box];
    }
    if (row.asked) box.append(button('sc-text-btn', 'Take it back', `ask:${row.key}`, () => request(row, false)));
    else if ([seen().open, seen().noted].includes(row.key) && !row.planned && known.has(course.id)) {
      const ask = button('btn btn-quiet btn-sm', 'Ask to go over it in class', `ask:${row.key}`, () => request(row, true));
      const note = el('p', 'sc-hint', 'Your lecturer sees only a number, and only from 3 students. No names.');
      note.id = 'al-ask-note';
      ask.setAttribute('aria-describedby', note.id);
      box.append(ask, note);
    }
    return box.childNodes.length ? [box] : [];
  }
  const askPath = row => `/api/sessions/${row.session}/another-look/${row.slide}/ask`;
  function patchRequest(id, row, on) {
    const lecture = known.get(id)?.lectures.find(item => item.session_id === row.session);
    if (!lecture) return;
    lecture.requests = [...lecture.requests.filter(slide => slide !== row.slide), ...(on ? [row.slide] : [])];
    lecture.returned = lecture.returned.filter(slide => slide !== row.slide);  // the class went over an earlier request, not over this one
  }
  function request(row, on) {
    return busy(row, async () => {
      const asked = course;
      await api(askPath(row), {method: on ? 'PUT' : 'DELETE'});
      patchRequest(asked.id, row, on);
      if (on) store(NOT_YET(), {email: me(), rows: notYet().filter(key => key !== row.key)});  // after the next class the page may ask again
      if (!on) store(hadKey(asked.id), {email: me()});  // the list stays when this was its last slide
      if (asked !== course) return;
      seen().noted = on ? null : row.key;
      draw();
      say(on ? 'You asked to go over it in class' : 'Your request was taken back');
      focus(find(`ask:${row.key}`) || find(row.key) || course.panel.toggle);
    });
  }

  function details(row) {
    const box = el('div', 'al-body');
    box.id = 'al-open';
    box.append(button('btn btn-quiet al-slide', row.slide ? 'Open slide' : 'Open the lecture', `slide:${row.key}`, () => {
      seen().back = row.key;
      SCStudy.openAt(row.session, row.slide, {again: true, show: row.slide ? null : row.questions[0]?.poll_id});
    }));
    if (row.questions.length) box.append(...row.questions.map(question => form(row, question)));
    else if (!known.has(course.id)) box.append(el('p', '', 'The question of this slide appears once the list is loaded.'));
    else box.append(el('p', '', row.slide ? 'There is no question for this slide. Look through it and decide if it is clear.'
      : 'There is no question for this lecture. Look through it and decide if it is clear.'));
    const choice = el('div', 'al-choice');
    choice.append(button('btn btn-marker', 'Clear now', `clear:${row.key}`, () => decide(row, 'clear')));
    if (!row.gone) choice.append(button('btn btn-quiet', 'Not yet', `keep:${row.key}`, () => decide(row, 'keep')));
    box.append(choice);
    return box;
  }

  /* ---- The question again. The answer is on the page only once the server has sent it ---- */
  function form(row, asked) {
    const tried = seen().tried.get(asked.poll_id);
    const newer = tried && (tried.tries > asked.tries || (tried.tries === asked.tries && asked.correct_option === null));
    const question = newer ? {...asked, ...tried} : asked;  // what the server said a moment ago
    const picks = seen().picks, id = question.poll_id, node = el('form', 'pr-card');
    const answered = question.correct_option !== null, wrong = question.tries > 0 && !question.solved;
    node.dataset.poll = id;
    if (row.slide || row.questions.length > 1) node.append(userText('h4', '', question.question));
    const check = el('button', 'btn btn-ink', wrong ? 'Try again' : 'Check my answer');
    check.type = 'submit'; check.dataset.key = `check:${id}`;
    check.disabled = !picks.has(id);
    node.append(SCStudy.optionGroup(question, `again-${id}`, picks.get(id), index => { picks.set(id, index); check.disabled = false; }));
    const status = el('div', 'pr-status');
    if (question.solved) status.append(el('strong', 'pr-right', 'Correct'));
    else if (wrong && !answered) status.append(el('p', '', wrongText(row)));
    if (question.solved ? question.explanation : answered) status.append(...SCStudy.explanation(question));
    node.append(status);
    if (!question.solved) {
      const buttons = el('div', 'pr-buttons');
      buttons.append(check);
      if (wrong && !answered) buttons.append(button('sc-text-btn', 'Show the answer', `reveal:${id}`, () => send(row, question, 'reveal')));
      node.append(buttons);
    }
    node.addEventListener('submit', event => {
      event.preventDefault();
      if (picks.has(id)) send(row, question, 'answer', {option: picks.get(id)});
    });
    return node;
  }
  const wrongText = row => (row.slide ? 'Not this one. Look at the slide and try again.' : 'Not this one. Read the question once more and try again.');

  // One request at a time: a double tap, or "Clear now" while an answer is on its way, does nothing.
  async function busy(row, work) {
    const asked = course, box = find(row.key)?.closest('.al-item') || find(`undo:${row.key}`)?.closest('.al-item');
    if (asked.busy) return;
    asked.busy = true;
    asked.edits += 1;
    box?.setAttribute('aria-busy', 'true');
    try { await work(); asked.edits += 1; }
    catch (error) {
      if (asked !== course) return;
      showToast(error.message, true);
      if ([404, 409].includes(error.status)) { await load(); if (asked === course) focusIfLost(find(row.key) || course.panel.toggle); }
    } finally { asked.busy = false; if (asked === course) box?.removeAttribute('aria-busy'); }
  }

  // Only this device knows why the slide is in the list, so the answer is checked here and nothing is sent.
  function checkHere(question, json) {
    const solved = json?.option === question.known;
    return {solved, tries: question.tries + (json ? 1 : 0), last_option: json?.option, correct_option: !json || solved ? question.known : null, explanation: null};
  }
  function send(row, question, action, json) {
    return busy(row, async () => {
      const asked = course, mine = seen(), id = question.poll_id;
      const answer = row.version || question.practice
        ? await api(`/api/${question.practice ? 'practice' : 'retry'}/${id}/${action}`, {method: 'POST', json}) : checkHere(question, json);
      const {solved, tries, last_option, correct_option, explanation} = answer;
      const total = question.practice ? tries : Math.max(tries, question.tries + (action === 'answer'));
      const now = {solved, tries: total, last_option: last_option ?? question.last_option, correct_option, explanation};
      mine.tried.set(id, now);
      mine.picks.delete(id);
      if (question.practice && solved) mine.solved = row;
      if (asked !== course) return;
      if (question.practice) { announcePage('sc:practice-changed', {inList: true}); await load(); }  // a new reason or one less
      if (asked !== course) return;
      draw();
      const status = course.panel.body.querySelector(`.pr-card[data-poll="${id}"] .pr-status`);
      if (action === 'reveal') say('Correct answer');
      else say(solved ? 'Correct' : wrongText(row));
      const next = solved ? find(`clear:${row.key}`) : status?.closest('form').querySelector('input:not(:disabled)');
      next?.focus({preventScroll: true});
      status?.scrollIntoView({block: 'nearest'});
    });
  }

  /* ---- Clear now, not yet, undo ---- */
  const put = (row, action) => api(`/api/sessions/${row.session}/another-look/${row.slide}`, {method: 'PUT', json: {action, version: row.version}});
  function patch(row, change) {  // the answer of the server, without asking for the whole list again
    const items = known.get(course.id)?.lectures.find(lecture => lecture.session_id === row.session)?.items || [];
    const at = items.findIndex(item => item.slide === row.slide);
    if (at < 0) return;
    if (change) Object.assign(items[at], change); else items.splice(at, 1);
  }
  function decide(row, action) {
    return busy(row, async () => {
      const asked = course, mine = seen(), order = waiting().map(item => item.key);
      if (!order.includes(row.key) && !row.gone) {  // another tab already marked it as clear
        draw();
        say('This slide changed meanwhile. The list is up to date now');
        return focus(course.panel.toggle);
      }
      // A slide that only this device knows is decided here. A request would tell the server that somebody was lost on it.
      const {version} = row.version ? await put(row, action) : {version: null};
      const tookBack = action === 'clear' && row.asked;
      if (action === 'clear' && row.answered && !row.asked) {  // the request got its answer in class, so it is finished
        if (!row.version) await api(askPath(row), {method: 'DELETE'});
        const lecture = known.get(asked.id)?.lectures.find(item => item.session_id === row.session);
        if (lecture) lecture.returned = lecture.returned.filter(slide => slide !== row.slide);
        store(hadKey(asked.id), {email: me()});
      }
      if (tookBack) {  // with a version the server did it together with "Clear now"
        if (!row.version) await api(askPath(row), {method: 'DELETE'});
        patchRequest(asked.id, row, false);
        store(hadKey(asked.id), {email: me()});
      }
      if (action === 'clear' && row.lost) { unmark(row); store(hadKey(asked.id), {email: me()}); }
      if (asked !== course) return;
      Object.assign(mine, {open: null, noted: null});
      if (action === 'keep') {
        if (version) patch(row, {version});
        mine.noted = row.key;
        if (returned(row)) store(NOT_YET(), {email: me(), rows: [...notYet(), row.key].slice(-MAX_SLIDES)});
        draw();
        say('Kept in your list');
        return focus(find(row.key));
      }
      if (row.version) patch(row, null);
      mine.solved = null;
      mine.cleared = row.gone || !(row.version || row.lost) ? null : {...row, version, tookBack};
      draw();
      const left = new Set(waiting().map(item => item.key));
      say('Marked as clear', ...(tookBack ? ['. ', 'Your request was taken back'] : []), ...(left.size ? [] : [' ', DONE]));
      const next = order.slice(order.indexOf(row.key) + 1).find(key => left.has(key));
      focus((next && find(next)) || course.panel.toggle);
    });
  }
  function undo(row) {
    return busy(row, async () => {
      const asked = course;
      if (row.version) await put(row, 'undo');
      if (row.lost) remember({session: row.session, course: asked.id, slide: row.slide,
        title: known.get(asked.id)?.lectures.find(lecture => lecture.session_id === row.session)?.title});
      seen(asked.id).cleared = null;
      if (asked !== course) return;
      if (row.version) await load();
      if (asked !== course) return;
      draw();
      say('Back in your list');
      focus(find(row.key) || course.panel.toggle);
    });
  }

  document.addEventListener('sc:practice-changed', ({detail}) => { if (!detail?.inList) load(); });
  // On the page of a finished lecture: how many of its slides wait in the list. Asked for every lecture, so the request tells nothing.
  async function amountIn(id, session) {
    const who = me(), data = await api(`/api/courses/${encodeURIComponent(id)}/another-look`), lecture = data.lectures.find(item => item.session_id === session);
    if (!lecture || who !== me()) return null;
    known.set(id, data);
    const slides = new Set([...lecture.items.map(item => item.slide), ...lecture.requests, ...lecture.returned, ...(marks(id).find(entry => entry.session === session)?.slides || [])]);
    return slides.size ? amount([...slides].map(slide => ({slide}))) : null;
  }
  return {open, close, load, amountIn, step, planned, remember, unmark, forget, here};
})();
