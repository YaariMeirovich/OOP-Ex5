/* The practice area of a course: one question at a time, and each kind of question has its own way to answer it.
   choice: buttons. code: an editor. text: a text field. math: a photo of the notebook, or a text. */
(function () {
  const box = byId('practice'), body = makeNode('div', 'pr-body');
  const heading = makeNode('h2', '', 'Practice'), add = makeButton('btn btn-quiet btn-sm hidden', 'New questions', () => { creating = !creating; draw(); });
  const top = makeNode('div', 'panel-top');
  heading.id = 'practice-heading';
  top.append(heading, add);
  box.append(top, body);

  const KINDS = {any: 'Mixed', choice: 'Multiple choice', code: 'Code', text: 'Open question', math: 'Math'};
  const RESULTS = {right: '✓ Right', partly: 'Partly right', wrong: 'Not yet'};
  let data = null, course = null, current = null, creating = false, busy = false, again = null;
  const drafts = new Map();  // answers that were typed and not sent
  const staff = () => currentUser?.role === 'lecturer';
  const path = () => `/api/courses/${encodeURIComponent(course)}/practice`;

  async function load() {
    if (!currentCourseId) return;
    if (course !== currentCourseId) { course = currentCourseId; data = null; current = null; creating = false; again = null; body.replaceChildren(); }
    const wanted = course;
    try {
      const fresh = await api(path());
      if (wanted !== currentCourseId || busy) return;
      const changed = JSON.stringify(fresh) !== JSON.stringify(data);
      data = fresh;
      if (changed) draw();
    } catch (error) { if (!data && wanted === currentCourseId) body.replaceChildren(makeNode('p', 'course-empty', 'Could not load the questions.')); }
  }

  const solved = question => question.answer?.result === 'right';
  function draw() {
    if (!data) return;
    const list = data.questions;
    add.classList.toggle('hidden', !data.can_create || !data.sources.length);
    add.setAttribute('aria-expanded', String(creating));
    if (!list.some(question => question.id === current)) current = (list.find(question => !solved(question)) || list[0])?.id ?? null;
    const parts = [];
    if (creating) parts.push(newForm());
    if (!list.length && !creating) parts.push(empty());
    else if (staff()) parts.push(...list.map(lecturerRow));
    else if (list.length) parts.push(steps(list), card(list.find(question => question.id === current)));
    body.replaceChildren(...parts);
  }

  function empty() {
    const note = makeNode('div', 'pr-empty');
    if (data.can_create && data.sources.length) {
      note.append(makeNode('p', '', staff() ? 'The AI writes questions from your slides and assignments. Students practice them here.' : 'The AI writes practice questions for you, from the slides and the assignments of this course.'),
        makeButton('btn btn-ink', 'Write questions for me', () => { creating = true; draw(); }));
      if (staff()) note.lastChild.textContent = 'Write questions';
    } else note.append(makeNode('p', 'course-empty', data.can_create ? 'There are no slides or assignments in this course yet.' : 'No practice questions yet.'));
    return note;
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
    const [type, kind] = field('Type', 'practice-kind', Object.entries(KINDS).map(([value, text]) => option(value, text)));
    const make = makeNode('button', 'btn btn-ink', busy ? 'The AI is writing…' : 'Write 3 questions');
    make.type = 'submit';
    make.disabled = busy;
    form.append(from, type, make, makeButton('link-btn', 'Cancel', () => { creating = false; draw(); }));
    form.addEventListener('submit', async event => {
      event.preventDefault();
      const [where, id] = source.value.split(':'), before = new Set(data.questions.map(question => question.id));
      make.textContent = 'The AI is writing…';
      const fresh = await work(form, () => api(path(), {method: 'POST', json: {source: where, source_id: id ? Number(id) : null, kind: kind.value, count: 3}}));
      if (!fresh) { make.textContent = 'Write 3 questions'; return; }
      data = fresh;
      creating = false;
      current = data.questions.find(question => !before.has(question.id))?.id ?? current;
      draw();
      focusIfLost(body.querySelector('.pr-card h3'));
    });
    return form;
  }

  // One call at a time. The buttons wait, and an error is shown without losing what was typed.
  async function work(node, call) {
    if (busy) return null;
    const wanted = course, buttons = [...node.querySelectorAll('button')].filter(button => !button.disabled);
    busy = true;
    buttons.forEach(button => { button.disabled = true; });
    try { const answer = await call(); return wanted === currentCourseId ? answer : null; }
    catch (error) { showToast(error.message, true); return null; }
    finally { busy = false; buttons.forEach(button => { button.disabled = false; }); }
  }

  /* ---- Lecturer: the questions that every student gets ---- */
  function lecturerRow(question) {
    const row = makeNode('details', 'pr-row'), line = makeNode('summary');
    line.append(userText('strong', '', question.question), makeNode('span', 'pr-kind', KINDS[question.kind]));
    row.append(line);
    if (question.options) {
      const list = makeNode('ul');
      question.options.forEach((text, index) => list.append(userText('li', index === question.correct_option ? 'right' : '', text)));
      row.append(list);
    }
    if (question.solution) row.append(solutionOf(question));
    row.append(makeButton('btn btn-quiet btn-sm row-remove', 'Remove', () => remove(question, row)));
    return row;
  }
  async function remove(question, node) {
    if (!confirm('Remove this question?')) return;
    if (await work(node, () => api(`/api/practice/${question.id}`, {method: 'DELETE'}))) { data = null; await load(); }
  }

  /* ---- Student: one question ---- */
  function steps(list) {
    const bar = makeNode('nav', 'pr-steps');
    bar.setAttribute('aria-label', 'Practice questions');
    list.forEach((question, index) => {
      const button = makeButton(`pr-step ${question.answer?.result || ''}`, String(index + 1), () => { current = question.id; again = null; draw(); });
      button.setAttribute('aria-label', `Question ${index + 1}`);
      if (question.id === current) button.setAttribute('aria-current', 'true');
      bar.append(button);
    });
    return bar;
  }

  function solutionOf(question) {
    const part = makeNode('div', 'pr-solution');
    part.append(makeNode('h4', '', 'Solution'), question.kind === 'code' ? codeBlock(question.solution) : userText('p', '', question.solution));
    return part;
  }
  function codeBlock(text) {
    const pre = makeNode('pre', '', text);
    pre.dir = 'ltr';
    pre.tabIndex = 0;
    pre.setAttribute('data-no-translate', '');
    return pre;
  }

  function card(question) {
    const node = makeNode('article', 'pr-card'), from = makeNode('p', 'pr-from');
    from.append(makeNode('span', '', KINDS[question.kind]));
    if (question.source) from.append(userText('span', '', question.source));
    if (question.slide && question.session_id) from.append(makeButton('link-btn', `Slide ${question.slide}`, async () => {
      try { await openLecture(question.session_id); SCLive.show(question.slide); } catch (error) { showToast(error.message, true); }
    }));
    const title = userText('h3', '', question.question);
    title.tabIndex = -1;
    node.append(from, title);
    const done = Boolean(question.answer) && again !== question.id;
    node.append(done ? result(question) : answerForm(question));
    if (question.by_ai) node.append(makeNode('p', 'sc-hint', 'Written by AI. If something looks wrong, ask your lecturer.'));
    return node;
  }
  function show(fresh) {
    if (!fresh) return;
    data.questions = data.questions.map(question => (question.id === fresh.id ? fresh : question));
    again = null;
    drafts.delete(fresh.id);
    draw();
    focusIfLost(body.querySelector('.pr-result'));
  }
  const send = (node, question, where, options) => work(node, () => api(`/api/practice/${question.id}/${where}`, {method: 'POST', ...options})).then(show);

  function answerForm(question) {
    const form = makeNode('form', 'pr-answer');
    if (question.kind === 'choice') {
      question.options.forEach((text, index) => form.append(makeButton('pr-option', null, () => send(form, question, 'answer', {json: {option: index}}))));
      form.querySelectorAll('.pr-option').forEach((button, index) => button.replaceChildren(userText('span', '', question.options[index])));
      return form;
    }
    const field = makeNode('textarea', question.kind === 'code' ? 'pr-code' : 'field-control');
    Object.assign(field, {maxLength: 8000, rows: question.kind === 'code' ? 10 : 5, value: drafts.get(question.id) ?? question.answer?.text ?? ''});
    field.setAttribute('aria-label', 'Your answer');
    field.addEventListener('input', () => drafts.set(question.id, field.value));
    const check = makeNode('button', 'btn btn-ink', data.can_create ? 'Check my answer' : 'Compare with the solution');
    check.type = 'submit';
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (field.value.trim()) send(form, question, 'answer', {json: {text: field.value}});
      else field.focus();
    });
    if (question.kind === 'code') form.append(codeEditor(field));
    else if (question.kind === 'math' && data.can_create) {
      form.append(photoButton(question, form), makeNode('p', 'or-line', ''), field);
      form.children[1].append(makeNode('span', '', 'or type the answer'));
      field.dir = 'auto';
    } else {
      if (question.kind === 'math') form.append(makeNode('p', 'sc-hint', 'Solve it in your notebook. Then type your final answer.'));
      field.dir = 'auto';
      form.append(field);
    }
    form.append(check);
    return form;
  }

  // Line numbers, a fixed-width font, Tab for an indent, and Enter keeps the indent of the line.
  function codeEditor(field) {
    const editor = makeNode('div', 'pr-editor'), numbers = makeNode('div', 'pr-lines');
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
    editor.append(numbers, field);
    count();
    return editor;
  }

  function photoButton(question, form) {
    const holder = makeNode('div', 'pr-photo'), input = makeNode('input', 'sr-file');
    Object.assign(input, {type: 'file', accept: 'image/jpeg,image/png,image/webp', tabIndex: -1});
    input.setAttribute('aria-label', 'Photo of your notebook');
    input.addEventListener('change', () => {
      if (!input.files[0]) return;
      const photo = new FormData();
      photo.append('file', input.files[0]);
      send(form, question, 'photo', {form: photo});
      input.value = '';
    });
    holder.append(makeButton('btn btn-marker', 'Photograph your notebook', () => input.click()), input,
      makeNode('p', 'sc-hint', 'The photo is sent to Gemini for checking and is not saved.'));
    return holder;
  }

  function result(question) {
    const {answer} = question, node = makeNode('div', `pr-result ${answer.result || ''}`);
    node.tabIndex = -1;
    if (answer.result) node.append(makeNode('strong', 'pr-verdict', RESULTS[answer.result]));
    if (question.kind === 'choice') {
      const list = makeNode('ul', 'pr-options');
      question.options.forEach((text, index) => list.append(userText('li', index === question.correct_option ? 'right' : index === answer.option ? 'wrong' : '', text)));
      node.append(list);
    } else if (answer.text) {
      const mine = makeNode('div', 'pr-mine');
      mine.append(makeNode('h4', '', 'Your answer'), question.kind === 'code' ? codeBlock(answer.text) : userText('p', '', answer.text));
      node.append(mine);
    }
    if (answer.feedback) node.append(userText('p', 'pr-feedback', answer.feedback));
    if (question.solution) node.append(solutionOf(question));
    const actions = makeNode('div', 'pr-actions'), left = data.questions.filter(item => !solved(item) && item.id !== question.id);
    // Without a check by the AI the student compares, and says how it went.
    if (!answer.result && question.kind !== 'choice') {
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
    if (question.mine) actions.append(makeButton('btn btn-quiet row-remove', 'Remove', () => remove(question, node)));
    node.append(actions);
    return node;
  }

  document.addEventListener('sc:course', load);
  document.addEventListener('sc:course-tab', ({detail}) => { if (detail.name === 'practice' && data) load(); });
}());
