/* The practice zone of a course, for students. It has two parts, and the student chooses between them at the top:
   ready questions (here), and a chat with the AI (practice-chat.js).
   Questions come one at a time, and each kind of question has its own way to answer it.
   A kind is one class below, like the classes of the server (core/models/practice.py). The rest of the file treats them all the same. */
const PRACTICE_DRAFTS = 'smartclass-practice';
(function () {
  const box = byId('practice'), body = makeNode('div', 'pr-body'), heading = makeNode('h2', '', 'Practice zone');
  const newChat = makeButton('btn btn-quiet btn-sm hidden', 'New chat', () => chat.startAgain());
  const top = makeNode('div', 'panel-top');
  heading.id = 'practice-heading';
  top.append(heading, newChat);

  const RESULTS = {right: '✓ Right', partly: 'Partly right', wrong: 'Not yet'};
  let data = null, course = null, current = null, creating = false, again = null, working = new Set();
  let writing = null, arrived = new Set(), allTopics = false;  // what the AI writes now, the questions that just came, and whether every topic is shown
  const drafts = new Map(), pictures = new Map();  // answers that were typed or chosen, and not sent
  let owner = null;                                // whose answers these are

  /* ---- The two parts ---- */
  const chatDraft = () => `chat ${course}`;
  const chat = new PracticeChat({get: () => drafts.get(chatDraft()) || '', set: text => { drafts.set(chatDraft(), text); keepDrafts(); }}, showParts);
  const PARTS = {questions: ['Practice questions', 'Choose a topic and answer'], chat: ['Chat with the AI', 'Ask anything that is not clear']};
  const choice = makeNode('div', 'pr-parts');
  choice.setAttribute('role', 'group');
  choice.setAttribute('aria-label', 'Ways to practice');
  choice.append(...Object.entries(PARTS).map(([name, [title, about]]) => {
    const button = makeButton('pr-part', '', () => openPart(name));
    button.dataset.part = name;
    button.append(makeNode('strong', '', title), makeNode('span', '', about));
    return button;
  }));
  let part = 'questions';
  box.append(top, choice, body, chat.node);
  function openPart(name) {
    part = name;
    showParts();
    if (part === 'chat' && data) chat.open(course, data);
  }
  function showParts() {
    const asking = part === 'chat';
    choice.querySelectorAll('button').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.part === part)));
    body.classList.toggle('hidden', asking);
    chat.node.classList.toggle('hidden', !asking);
    newChat.classList.toggle('hidden', !asking || !chat.started);
  }
  showParts();

  // Typed answers survive a reload of this tab, like the question in discussion.js.
  function openDrafts() {
    if (owner === currentUser.email) return;
    owner = currentUser.email;
    course = null;
    part = 'questions';
    chat.forget();
    drafts.clear(); pictures.clear();
    try {
      const saved = JSON.parse(sessionStorage.getItem(PRACTICE_DRAFTS));
      if (saved?.who === owner) saved.answers.forEach(([id, text]) => drafts.set(id, text));
    } catch { /* private mode */ }
    keepDrafts();
  }
  function keepDrafts() {
    const answers = [...drafts].filter(([, text]) => text.trim());
    try { if (answers.length) sessionStorage.setItem(PRACTICE_DRAFTS, JSON.stringify({who: owner, answers})); else sessionStorage.removeItem(PRACTICE_DRAFTS); } catch { /* private mode */ }
  }
  const path = () => `/api/courses/${encodeURIComponent(course)}/practice`;

  async function load() {
    if (!currentCourseId || currentUser?.role !== 'student') return;
    openDrafts();
    if (course !== currentCourseId) { course = currentCourseId; data = null; current = null; creating = false; again = null; writing = null; arrived = new Set(); allTopics = false; working = new Set(); body.replaceChildren(); chat.forget(); }
    const wanted = course;
    try {
      const fresh = await api(path());
      if (wanted !== currentCourseId || working.size) return;
      const changed = JSON.stringify(fresh) !== JSON.stringify(data);
      data = fresh;
      if (changed) draw();
      if (part === 'chat') await chat.open(course, data);
    } catch (error) { if (!data && wanted === currentCourseId) body.replaceChildren(makeNode('p', 'course-empty', 'Could not load the questions.')); }
  }

  const solved = question => question.answer?.result === 'right';
  function draw() {
    if (!data) return;
    const list = data.questions;
    showParts();
    if (!list.some(question => question.id === current)) {
      const started = list.find(question => drafts.get(question.id)?.trim());
      current = (started || list.find(question => !solved(question)) || list[0])?.id ?? null;
      if (started?.answer) again = current;
    }
    const field = document.activeElement?.closest?.('.pr-answer textarea'), at = field && [field.selectionStart, field.selectionEnd];
    const parts = topics();
    const questions = makeNode('section', 'pr-questions');
    questions.append(questionsHead(list));
    if (creating) questions.append(newForm());
    if (writing) questions.append(writingNote());
    if (list.length) questions.append(...arrivedNote(list), steps(list), card(list.find(question => question.id === current)));
    else if (!creating && !writing) questions.append(empty());
    body.replaceChildren(...parts, questions);
    // New questions can come while somebody writes an answer: the cursor stays where it was.
    const same = field && body.querySelector('.pr-answer textarea');
    if (same && same.value === field.value) { same.focus({preventScroll: true}); same.setSelectionRange(...at); }
  }

  function questionsHead(list) {
    const head = makeNode('div', 'pr-head'), done = list.filter(solved).length, words = makeNode('div');
    words.append(makeNode('h3', '', 'Practice questions'));
    if (list.length) words.append(makeNode('p', 'pr-count', `Solved ${done} of ${list.length}`));
    head.append(words);
    // The button stands right above the place where the form opens, and it shows that the form is open.
    if (data.can_create && data.sources.length && list.length) {
      const add = makeButton(`btn pr-add ${creating ? 'btn-quiet' : 'btn-ink'}`, creating ? 'Close' : 'New questions', () => openForm(!creating));
      add.setAttribute('aria-expanded', String(creating));
      add.disabled = Boolean(writing);
      head.append(add);
    }
    return head;
  }
  function openForm(open) {
    creating = open;
    draw();
    if (!open) return focusIfLost(body.querySelector('.pr-add'));
    body.querySelector('.pr-new').scrollIntoView({block: 'nearest', behavior: 'instant'});
    byId('practice-source').focus({preventScroll: true});
  }

  function empty() {
    const note = makeNode('div', 'pr-empty');
    if (data.can_create && data.sources.length) {
      note.append(makeNode('p', '', 'The AI writes practice questions for you, from the slides and the assignments of this course.'),
        makeButton('btn btn-ink', 'Write questions for me', () => openForm(true)));
    } else note.append(makeNode('p', 'course-empty', data.can_create ? 'After the lecturer publishes slides or an assignment, you can create practice questions here.'
      : 'Practice questions are written by AI, which is not available right now.'));
    return note;
  }

  /* ---- Where I got stuck ---- */
  // One card for each slide that I marked: practice it, or say that it is clear by now. What I understood waits closed below.
  const slidesOf = lectures => lectures.flatMap(({slides, ...lecture}) => slides.map(slide => ({...slide, session_id: lecture.session_id, lecture: lecture.title})));
  const FIRST = 3;
  function topics() {
    const open = slidesOf(data.stuck), clear = slidesOf(data.understood);
    if (!open.length && !clear.length) return [];
    const box = makeNode('section', `pr-stuck${open.length ? '' : ' all-clear'}`), head = makeNode('div');
    head.append(makeNode('h3', '', open.length ? 'What I still do not understand' : '✓ You understood every topic you marked'));
    if (clear.length && open.length) head.append(makeNode('p', 'pr-count', `Understood ${clear.length} of ${open.length + clear.length}`));
    box.append(head);
    if (open.length) {
      const list = makeNode('ul', 'topic-list');
      list.append(...(allTopics ? open : open.slice(0, FIRST)).map(topic => topicCard(topic, false)));
      box.append(list);
      if (open.length > FIRST && !allTopics) box.append(makeButton('btn btn-quiet', `Show ${open.length - FIRST} more`, () => { allTopics = true; draw(); }));
    }
    if (clear.length) {
      const done = makeNode('details', 'topic-done'), list = makeNode('ul', 'topic-list');
      done.open = showClear;
      done.addEventListener('toggle', () => { showClear = done.open; });
      list.append(...clear.map(topic => topicCard(topic, true)));
      done.append(makeNode('summary', '', `Topics I understood (${clear.length})`), list);
      box.append(done);
    }
    return [box];
  }
  let showClear = false;
  function topicCard(topic, clear) {
    const {slide, title, note, lecture, session_id} = topic, item = makeNode('li', 'topic'), words = makeNode('div', 'topic-words'), from = makeNode('p', 'pr-from');
    words.append(title ? userText('h4', '', title) : makeNode('h4', '', `Slide ${slide}`));
    from.append((/^Lecture #\d+$/.test(lecture) ? makeNode : userText)('span', '', lecture), slideLink(session_id, slide));
    words.append(from);
    if (note && !clear) words.append(userText('p', 'topic-note', note));
    const actions = makeNode('div', 'topic-actions');
    if (clear) actions.append(makeButton('btn btn-quiet btn-sm', 'Not clear yet', () => mark(item, topic, false)));
    else {
      if (data.can_create) {
        const practice = makeButton('btn btn-ink', 'Practice this slide', () => write({source: 'stuck', source_id: session_id, slide}));
        practice.disabled = Boolean(writing);
        actions.append(practice);
      }
      actions.append(understoodButton(item, topic));
    }
    item.append(words, actions);
    return item;
  }
  const understoodButton = (node, topic) => makeButton('btn pr-clear', '✓ I understand it', () => mark(node, topic, true));
  async function mark(node, {session_id, slide}, understood) {
    const fresh = await work(node, () => api(`${path()}/topics`, {method: 'PUT', json: {session_id, slide, understood}}));
    if (!fresh) return;
    data = fresh;
    draw();
    showToast(understood ? '✓ Marked as understood' : 'The topic is back in the list');
    focusIfLost(body.querySelector('.pr-stuck h3'));
  }
  const slideLink = (session, slide) => makeButton('link-btn', `Slide ${slide}`, async () => {
    try { await openLecture(session); SCLive.show(slide); } catch (error) { showToast(error.message, true); }
  });

  /* ---- The AI writes new questions ---- */
  // It takes a while, so the page says what happens now, what came, and what went wrong. Meanwhile the other questions can be answered.
  async function write(wanted) {
    if (writing && !writing.problem) return;
    const from = course, job = writing = {wanted};
    creating = false;
    draw();
    body.querySelector('.pr-writing').scrollIntoView({block: 'nearest', behavior: 'instant'});
    let fresh = null, problem = '';
    try { fresh = await api(path(), {method: 'POST', json: {kind: 'any', count: 3, ...wanted}}); } catch (error) {
      problem = error.message;
      if (error.status === 409 && problem === 'Already in progress') fresh = await theOnesOnTheWay(job);
    }
    if (!fresh) job.problem = problem;
    if (from !== course || writing !== job || !data) return;  // another course, or another person
    if (fresh) {
      const before = new Set(data.questions.map(question => question.id)), answering = drafts.get(current)?.trim() || pictures.has(current);
      writing = null;
      data = fresh;
      arrived = new Set(data.questions.filter(question => !before.has(question.id)).map(question => question.id));
      if (!answering) { current = [...arrived][0] ?? current; again = null; }
    }
    draw();
    if (!body.checkVisibility()) showToast(fresh ? '✓ New questions are ready' : job.problem, !fresh);
    else if (fresh) { body.querySelector('.pr-arrived')?.scrollIntoView({block: 'nearest', behavior: 'instant'}); focusIfLost(body.querySelector('.pr-card h3')); }
  }
  // The page was reloaded while the AI was writing, so the questions of that request are coming.
  async function theOnesOnTheWay(job) {
    const known = new Set(data.questions.map(question => question.id));
    for (let tries = 0; tries < 30; tries++) {
      await new Promise(done => setTimeout(done, 4000));
      if (writing !== job) return null;
      const now = await api(path()).catch(() => null);
      if (now?.questions.some(question => !known.has(question.id))) return now;
    }
    return null;
  }
  function writingNote() {
    const note = makeNode('div', `pr-writing${writing.problem ? ' failed' : ''}`), words = makeNode('div');
    note.setAttribute('role', writing.problem ? 'alert' : 'status');
    if (writing.problem) {
      words.append(makeNode('strong', '', 'The new questions were not written'), makeNode('p', '', writing.problem));
      note.append(words, makeButton('btn btn-ink', 'Try again', () => write(writing.wanted)));
      return note;
    }
    const dots = makeNode('span', 'chat-dots');
    dots.setAttribute('aria-hidden', 'true');
    dots.append(makeNode('i'), makeNode('i'), makeNode('i'));
    words.append(makeNode('strong', '', 'The AI is writing 3 new questions'), makeNode('p', '', 'It can take up to a minute. They will appear here.'));
    note.append(dots, words);
    return note;
  }
  function arrivedNote(list) {
    const waiting = list.filter(question => arrived.has(question.id) && !question.answer);
    if (!waiting.length) return [];
    const note = makeNode('div', 'pr-arrived');
    note.setAttribute('role', 'status');
    note.append(makeNode('strong', '', waiting.length === 1 ? '✓ A new question is ready' : `✓ ${waiting.length} new questions are ready`));
    if (!arrived.has(current)) note.append(makeButton('btn btn-ink btn-sm', 'Go to the new questions', () => { current = waiting[0].id; again = null; draw(); body.querySelector('.pr-card h3').focus(); }));
    return [note];
  }

  /* ---- New questions ---- */
  function newForm() {
    const form = makeNode('form', 'pr-new');
    const field = (label, id, options) => {
      const holder = makeNode('div'), name = makeNode('label', 'field-label', label), select = makeNode('select', 'field-control');
      name.htmlFor = select.id = id;
      select.append(...options);
      holder.append(name, select);
      return [holder, select];
    };
    const option = (value, text, own) => { const node = own ? userText('option', '', text) : makeNode('option', '', text); node.value = value; return node; };
    const [from, source] = field('From', 'practice-source', [option('course:', 'The whole course'), ...data.sources.map(item => option(`${item.kind}:${item.id}`, item.title, true))]);
    const [type, kind] = field('Type', 'practice-kind', [option('any', 'Mixed'), ...Object.entries(KINDS).map(([value, {name}]) => option(value, name))]);
    const make = makeNode('button', 'btn btn-ink', 'Write 3 questions');
    make.type = 'submit';
    form.append(makeNode('h4', '', 'What should the new questions be about?'), from, type, make);
    form.addEventListener('submit', event => {
      event.preventDefault();
      const [where, id] = source.value.split(':');
      write({source: where, source_id: id ? Number(id) : null, kind: kind.value});
    });
    return form;
  }

  // One call at a time for each question: while one is checked, the others can be answered. An error loses nothing of what was typed.
  async function work(node, call, key = 'topics') {
    if (working.has(key)) return null;
    const wanted = course, mine = working, buttons = [...node.querySelectorAll('button')].filter(button => !button.disabled);
    mine.add(key);
    buttons.forEach(button => { button.disabled = true; });
    try { const answer = await call(); return wanted === currentCourseId ? answer : null; }
    catch (error) { showToast(error.message, true); return null; }
    finally {
      mine.delete(key);
      buttons.forEach(button => { button.disabled = false; });
      if (key === current && mine === working && !node.isConnected) draw();  // the question was left and opened again meanwhile
    }
  }

  async function remove(question, node) {
    if (!await sure('Remove this question?', 'Remove', {danger: true})) return;
    if (await work(node, () => api(`/api/practice/${question.id}`, {method: 'DELETE'}), question.id)) {
      data.questions = data.questions.filter(({id}) => id !== question.id);
      draw();
      await load();
    }
  }

  /* ---- One question ---- */
  function steps(list) {
    const bar = makeNode('nav', 'pr-steps');
    bar.setAttribute('aria-label', 'Practice questions');
    list.forEach((question, index) => {
      const right = solved(question), fresh = arrived.has(question.id) && !question.answer;
      const button = makeButton(`pr-step ${question.answer?.result || ''}${fresh ? ' is-new' : ''}`, right ? '✓' : String(index + 1), () => { current = question.id; again = null; draw(); focusIfLost(body.querySelector('.pr-card h3')); });
      button.setAttribute('aria-label', `Question ${index + 1}${right ? ', solved' : question.answer?.result ? ', not solved yet' : fresh ? ', new' : ''}`);
      if (question.id === current) button.setAttribute('aria-current', 'true');
      bar.append(button);
    });
    return bar;
  }

  function solutionOf(question) {
    const part = makeNode('div', 'pr-solution');
    part.append(makeNode('h4', '', 'Solution'), KINDS[question.kind].text(question.solution, wordsOf(question)));
    return part;
  }
  const wordsOf = question => (question.by_ai ? aiLine : userText);  // what a person wrote stays as it is
  function card(question) {
    const node = makeNode('article', 'pr-card'), from = makeNode('p', 'pr-from');
    from.append(makeNode('span', '', KINDS[question.kind].name));
    if (question.source) from.append(userText('span', '', question.source));
    if (question.slide && question.session_id) from.append(slideLink(question.session_id, question.slide));
    const title = saidText('h3', '', question.question, wordsOf(question));
    title.tabIndex = -1;
    node.append(from, title);
    const done = Boolean(question.answer) && again !== question.id;
    if (!done) node.append(...hintBox(question));
    node.append(done ? result(question) : KINDS[question.kind].form(question));
    if (working.has(question.id)) node.querySelectorAll('button').forEach(button => { button.disabled = true; });
    if (question.by_ai) node.append(makeNode('p', 'sc-hint', 'Written by AI. If something looks wrong, ask your lecturer.'));
    return node;
  }
  function show(fresh) {
    if (!fresh) return;
    data.questions = data.questions.map(question => (question.id === fresh.id ? fresh : question));
    if (again === fresh.id) again = null;
    drafts.delete(fresh.id);
    keepDrafts();
    pictures.delete(fresh.id);
    draw();
    focusIfLost(body.querySelector('.pr-result'));
    if (fresh.slide && solved(fresh)) load().then(() => focusIfLost(body.querySelector('.pr-result')));  // its topic is understood now
  }
  /* ---- A hint for whoever is stuck ---- */
  const MAX_HINTS = 3, hinting = new Set();
  function hintBox(question) {
    const {id, hints} = question, waits = hinting.has(id);
    if (!hints.length && !data.can_create) return [];
    const box = makeNode('div', 'pr-hints');
    hints.forEach((text, index) => {
      const hint = makeNode('div', 'pr-hint');
      hint.append(makeNode('strong', '', `Hint ${index + 1}`), saidText('p', '', text, aiLine));
      box.append(hint);
    });
    if (data.can_create && hints.length < MAX_HINTS) {
      const ask = makeButton('btn pr-ask-hint', waits ? 'The AI is thinking of a hint…' : hints.length ? 'Another hint' : 'I am stuck, give me a hint', () => askHint(question));
      ask.disabled = waits;
      box.append(ask);
    }
    return [box];
  }
  async function askHint({id}) {
    const from = course;
    hinting.add(id);
    draw();
    let fresh = null;
    try { fresh = await api(`/api/practice/${id}/hint`, {method: 'POST', json: {text: drafts.get(id) || ''}}); } catch (error) { showToast(error.message, true); }
    hinting.delete(id);
    if (from !== course || !data) return;
    if (fresh) data.questions = data.questions.map(question => (question.id === id ? {...question, hints: fresh.hints} : question));
    draw();
    if (id === current && fresh) focusIfLost(body.querySelector('.pr-hint:last-of-type'));
  }
  const send = (node, question, where, options) => work(node, () => api(`/api/practice/${question.id}/${where}`, {method: 'POST', ...options}), question.id).then(show);

  /* ---- The kinds of questions ---- */
  class OpenQuestion {
    name = 'Open question';
    rows = 5;
    takesPicture = true;
    compares = true;          // without a check by the AI, the student compares with the solution
    text(words, show = userText) { return saidText('p', '', words, show); }        // the answer or the solution, as it is shown
    fieldClass = 'field-control';
    tools(field) { field.dir = 'auto'; field.placeholder = 'Write your answer here'; return [field]; }

    form(question) {
      const form = makeNode('form', 'pr-answer'), field = makeNode('textarea', this.fieldClass);
      Object.assign(field, {maxLength: 8000, rows: this.rows, value: drafts.get(question.id) ?? question.answer?.text ?? ''});
      field.setAttribute('aria-label', 'Your answer');
      field.addEventListener('input', () => { drafts.set(question.id, field.value); keepDrafts(); missing.textContent = ''; });
      const missing = makeNode('p', 'pr-missing'), check = makeNode('button', 'btn btn-ink', data.can_create ? 'Check my answer' : 'Compare with the solution');
      missing.setAttribute('role', 'alert');
      check.type = 'submit';
      form.addEventListener('submit', event => {
        event.preventDefault();
        const picture = pictures.get(question.id);
        if (picture) {
          const photo = new FormData();
          photo.append('file', picture);
          photo.append('text', field.value);
          send(form, question, 'photo', {form: photo});
        } else if (field.value.trim()) send(form, question, 'answer', {json: {text: field.value}});
        else { missing.textContent = 'Write an answer first'; field.focus(); }
      });
      form.append(...this.tools(field));
      if (this.takesPicture && data.can_create) form.append(pictureBox(question, form));
      form.append(missing, check);
      return form;
    }
    answered({answer}) {
      if (!answer.text) return [];
      const mine = makeNode('div', 'pr-mine');
      mine.append(makeNode('h4', '', 'Your answer'), this.text(answer.text));
      return [mine];
    }
  }

  class MathQuestion extends OpenQuestion {
    name = 'Math';
    tools(field) { return [mathKeys(field), ...super.tools(field)]; }
  }

  class CodeQuestion extends OpenQuestion {
    name = 'Code';
    rows = 10;
    takesPicture = false;
    fieldClass = 'pr-code';
    text(words, show) { return show && words.includes('```') ? super.text(words, show) : codeBlock(words); }  // a solution may also explain
    tools(field) { return [codeEditor(field)]; }
  }

  class ChoiceQuestion extends OpenQuestion {
    name = 'Multiple choice';
    compares = false;
    form(question) {
      const form = makeNode('form', 'pr-answer');
      question.options.forEach((text, index) => {
        const button = makeButton('pr-option', '', () => send(form, question, 'answer', {json: {option: index}}));
        button.append(saidText('span', '', text, wordsOf(question)));
        button.querySelectorAll('.said-code').forEach(code => code.removeAttribute('tabindex'));  // the button itself is the stop of the keyboard
        form.append(button);
      });
      return form;
    }
    answered(question) {
      const {options, answer, correct_option} = question;
      const list = makeNode('ul', 'pr-options');
      options.forEach((text, index) => {
        const item = makeNode('li', index === correct_option ? 'right' : index === answer.option ? 'wrong' : '');
        item.append(saidText('span', '', text, wordsOf(question)));
        list.append(item);
      });
      return [list];
    }
  }

  const KINDS = {choice: new ChoiceQuestion(), code: new CodeQuestion(), text: new OpenQuestion(), math: new MathQuestion()};

  /* ---- The tools of an answer ---- */
  // Line numbers, a fixed-width font, Tab for an indent, and Enter keeps the indent of the line.
  function codeEditor(field) {
    const editor = makeNode('div', 'pr-editor'), numbers = makeNode('div', 'pr-lines'), bar = makeNode('div', 'pr-window');
    bar.append(makeNode('span', '', 'Code window'), makeButton('pr-wide', 'Larger window', () => {
      const wide = editor.classList.toggle('is-large');
      bar.lastChild.textContent = wide ? 'Smaller window' : 'Larger window';
      field.focus();
    }));
    Object.assign(field, {dir: 'ltr', spellcheck: false, autocapitalize: 'off', wrap: 'off'});
    editor.dir = 'ltr';
    numbers.setAttribute('aria-hidden', 'true');
    numbers.setAttribute('data-no-translate', '');
    const count = () => { numbers.textContent = field.value.split('\n').map((_, index) => index + 1).join('\n'); };
    const insert = text => { field.setRangeText(text, field.selectionStart, field.selectionEnd, 'end'); field.dispatchEvent(new Event('input')); };
    field.addEventListener('input', count);
    field.addEventListener('scroll', () => { numbers.scrollTop = field.scrollTop; });
    let leave = false;  // Escape and then Tab moves on to the button, for whoever works with the keyboard only
    field.addEventListener('keydown', event => {
      if (event.key === 'Escape') { leave = true; return; }
      if (event.key === 'Tab' && !event.shiftKey && !leave) { event.preventDefault(); insert('    '); }
      if (event.key === 'Enter' && !event.isComposing) {
        const line = field.value.slice(0, field.selectionStart).split('\n').pop();
        event.preventDefault();
        insert(`\n${/^\s*/.exec(line)[0]}${/[:{]\s*$/.test(line) ? '    ' : ''}`);
      }
      if (event.key !== 'Tab') leave = false;
    });
    editor.append(bar, numbers, field);
    count();
    return editor;
  }

  // A picture of the notebook or a screenshot: chosen, dropped on the answer, or pasted. It waits beside the text until it is sent.
  function pictureBox(question, form) {
    const holder = makeNode('div', 'pr-photo'), input = makeNode('input', 'sr-file'), shown = makeNode('div', 'pr-picture hidden'), image = makeNode('img');
    Object.assign(input, {type: 'file', accept: 'image/jpeg,image/png,image/webp', tabIndex: -1});
    input.setAttribute('aria-label', 'A picture of your answer');
    image.alt = SC_I18N.t('Your picture');
    const pick = file => {
      if (file && !/^image\/(jpeg|png|webp)$/.test(file.type)) return showToast('Choose a JPG, PNG or WebP picture.', true);
      if (file) pictures.set(question.id, file); else pictures.delete(question.id);
      URL.revokeObjectURL(image.src);
      image.src = file ? URL.createObjectURL(file) : '';
      shown.classList.toggle('hidden', !file);
      choose.classList.toggle('hidden', Boolean(file));
    };
    const choose = makeButton('btn btn-quiet', 'Add a photo of your notebook or a screenshot', () => input.click());
    shown.append(image, makeButton('btn btn-quiet btn-sm row-remove', 'Remove the picture', () => { pick(null); choose.focus(); }));
    input.addEventListener('change', () => { if (input.files[0]) pick(input.files[0]); input.value = ''; });
    form.addEventListener('paste', event => { const file = event.clipboardData.files[0]; if (file) { event.preventDefault(); pick(file); } });
    form.addEventListener('dragover', event => event.preventDefault());
    form.addEventListener('drop', event => { const file = event.dataTransfer.files[0]; if (file) { event.preventDefault(); pick(file); } });
    holder.append(choose, input, shown, makeNode('p', 'sc-hint', 'You can also paste a screenshot here. The picture is sent to Gemini for checking and is not saved.'));
    if (pictures.has(question.id)) pick(pictures.get(question.id));
    return holder;
  }

  // Signs that are hard to find on a keyboard.
  function mathKeys(field) {
    const bar = makeNode('div', 'pr-signs');
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', 'Math signs');
    bar.dir = 'ltr';
    for (const sign of ['√', 'x²', '·', '÷', '≤', '≥', '≠', '±', 'π', '∞', '∑', '∫', '→']) {
      const button = makeButton('pr-sign', sign, () => {
        field.setRangeText(sign === 'x²' ? '²' : sign, field.selectionStart, field.selectionEnd, 'end');
        field.dispatchEvent(new Event('input'));
        field.focus();
      });
      button.setAttribute('data-no-translate', '');
      bar.append(button);
    }
    return bar;
  }

  /* ---- After the answer ---- */
  function result(question) {
    const {answer} = question, node = makeNode('div', `pr-result ${answer.result || ''}`);
    node.tabIndex = -1;
    if (answer.result) node.append(makeNode('strong', 'pr-verdict', RESULTS[answer.result]));
    node.append(...KINDS[question.kind].answered(question));
    if (answer.feedback) node.append(saidText('p', 'pr-feedback', answer.feedback, aiLine));
    if (question.solution) node.append(solutionOf(question));
    const actions = makeNode('div', 'pr-actions'), left = data.questions.filter(item => !solved(item) && item.id !== question.id);
    // Without a check by the AI the student compares, and says how it went.
    if (!answer.result && KINDS[question.kind].compares) {
      node.append(makeNode('p', 'pr-ask', 'Compare your answer with the solution. Did you get it?'));
      actions.append(makeButton('btn btn-ink', 'Yes, I got it', () => send(node, question, 'self', {json: {right: true}})),
        makeButton('btn btn-quiet', 'Not completely', () => send(node, question, 'self', {json: {right: false}})));
    } else {
      if (left.length) actions.append(makeButton('btn btn-ink', 'Next question', () => { current = left[0].id; draw(); body.querySelector('.pr-card h3').focus(); }));
      if (answer.result !== 'right') {
        actions.append(makeButton('btn btn-quiet', 'Try again', () => { again = question.id; draw(); body.querySelector('.pr-answer :is(textarea, button)').focus(); }));
        if (!question.solution) actions.append(makeButton('btn btn-quiet', 'Show the solution', () => send(node, question, 'solution', {})));
      } else if (!left.length) node.append(makeNode('p', 'pr-ask', 'You solved all the questions.'));
    }
    // The topic of this question is still in my list: I can say here that it is clear.
    const topic = answer.result && slidesOf(data.stuck).find(({session_id, slide}) => session_id === question.session_id && slide === question.slide);
    if (topic) actions.append(understoodButton(node, topic));
    if (question.mine) actions.append(makeButton('btn btn-quiet row-remove', 'Remove', () => remove(question, node)));
    node.append(actions);
    return node;
  }

  // After class: "Practice these topics" beside the slides I marked (unclear.js) opens the practice and writes the questions.
  document.addEventListener('sc:practice-stuck', async ({detail}) => {
    openPart('questions');
    await openCourseView(currentCourseId, currentCourseTitle, currentCourseDescription);
    showCourseTab('practice');
    await load();
    if (data?.can_create && data.stuck.some(lecture => lecture.session_id === detail.sessionId)) write({source: 'stuck', source_id: detail.sessionId});
  });
  // After signing out nothing of this student stays in the page.
  document.addEventListener('sc:leave', () => { if (!currentUser) { course = data = null; body.replaceChildren(); chat.forget(); } });
  document.addEventListener('sc:course', load);
  document.addEventListener('sc:course-tab', ({detail}) => { if (detail.name === 'practice' && data) load(); });
}());
