/* Preparing a lecture before class, for the lecturer only: the list in the course, the page of one lecture in preparation,
   and its polls on the screen of the live lecture, where each one waits until it is opened. */
const SCDrafts = (function () {
  const body = byId('draft-body'), list = byId('drafts-list');
  // A poll that is being written stays in this tab until it is saved or cancelled, whatever page is opened meanwhile.
  const typed = {
    name: (id, poll) => `smartclass-poll:${id}:${poll}`,
    get(id, poll) { try { return JSON.parse(sessionStorage.getItem(this.name(id, poll))); } catch (e) { return null; } },
    set(id, poll, words) { try { if (words) sessionStorage.setItem(this.name(id, poll), JSON.stringify(words)); else sessionStorage.removeItem(this.name(id, poll)); } catch (e) {} },
    all: polls => ['new', ...polls.map(poll => poll.id)],
    first: ({id, polls}) => typed.all(polls).find(poll => typed.get(id, poll)) ?? null
  };
  const uploading = new Set();  // lectures whose slides are on their way, whatever is drawn again meanwhile
  let draft = null, course = null, editing = null;  // editing: the number of a poll, 'new' or null
  const staff = () => currentUser?.role === 'lecturer';
  const onScreen = id => draft?.id === id && !byId('draft-view-section').classList.contains('hidden');

  // ---- In the course: what is in preparation ----
  async function loadList({courseId, role}) {
    if (role !== 'lecturer') return byId('drafts').classList.add('hidden');
    if (course !== courseId) { course = courseId; showList([]); }
    try {
      const rows = await api(`/api/courses/${encodeURIComponent(courseId)}/drafts`);
      if (courseId === currentCourseId) showList(rows);
    } catch (error) { console.warn('Could not load the lectures in preparation:', error); }
  }
  function showList(rows) {
    const signature = JSON.stringify([course, rows]);
    if (list.dataset.signature === signature) return;
    list.dataset.signature = signature;
    byId('drafts').classList.toggle('hidden', !rows.length);
    list.replaceChildren(...rows.map(row => {
      const tile = makeButton('course-assignment-tile', '', () => open(row.id)), words = makeNode('span', 'tile-words');
      words.append(name(row, 'strong', 'course-assignment-title'), makeNode('span', 'assignment-chip todo', 'In preparation'),
        makeNode('small', 'tile-course', row.slide_count === 1 ? '1 slide' : `${row.slide_count} slides`),
        makeNode('small', 'tile-course', row.poll_count === 1 ? '1 poll' : `${row.poll_count} polls`));
      tile.append(words, Object.assign(makeNode('span', 'tile-chevron', '›'), {ariaHidden: 'true'}));
      return tile;
    }));
  }
  const name = (row, tag, className) => (row.title ? userText(tag, className, row.title) : makeNode(tag, className, 'Lecture without a name'));

  // "New lecture" always comes here first. One that was opened and left empty is used again, so the list does not fill with them.
  async function create() {
    const path = `/api/courses/${encodeURIComponent(currentCourseId)}/drafts`, button = byId('btn-new-lecture'), turn = ++turns;
    button.disabled = true;
    try {
      const empty = (await api(path)).find(row => !row.title && !row.slide_count && !row.poll_count);
      const made = empty ? await api(`/api/drafts/${empty.id}`) : await api(path, {method: 'POST', json: {}});
      if (turn === turns) show(made);
    } catch (error) { showToast(error.message, true); }
    finally { button.disabled = false; }
  }

  // ---- The page of one lecture in preparation ----
  async function open(id) {
    const turn = ++turns;
    const fresh = await api(`/api/drafts/${id}`).catch(error => { showToast(error.message, true); return null; });
    if (turn !== turns) return;
    if (fresh) show(fresh); else if (currentCourseId) goBackToCourse(); else goHome();
  }
  function show(fresh) {
    hideAllSections();
    draft = fresh;
    editing = typed.first(draft);
    currentCourseId = draft.course_id;
    currentCourseTitle = draft.course_title;
    currentSessionId = currentAssignmentId = null;
    rememberPage({draft: draft.id});
    byId('draft-view-section').classList.remove('hidden');
    body.replaceChildren();
    draw();
  }
  function draw() {
    const title = byId('draft-title');
    title.textContent = readingOrder(draft.title) || 'Lecture without a name';
    withLongWords(title);
    title.toggleAttribute('data-no-translate', Boolean(draft.title));
    showPageTitle();
    body.replaceChildren(slidesPanel(), pollsPanel());
  }
  function panel(heading, ...tools) {
    const box = makeNode('section', 'panel'), top = makeNode('div', 'panel-top');
    top.append(makeNode('h2', '', heading), ...tools);
    box.append(top);
    return box;
  }

  function rename() {
    const {id} = draft;
    editTitleInPlace(byId('draft-title'), draft.title || '', 'Lecture name', async title => {
      const saved = await api(`/api/drafts/${id}`, {method: 'PATCH', json: {title}});
      if (!onScreen(id)) return;
      draft.title = saved.title;
      draw();
    });
  }
  async function remove() {
    const {id, polls} = draft;
    if (!await sure('Delete this lecture? Its slides and polls will be deleted. Students never saw it.', 'Delete', {danger: true})) return;
    try {
      await api(`/api/drafts/${id}`, {method: 'DELETE'});
      typed.all(polls).forEach(poll => typed.set(id, poll, null));
      showToast('Lecture deleted');
      if (onScreen(id)) goBackToCourse();
    } catch (error) { showToast(error.message, true); }
  }
  async function start() {
    const {id} = draft, button = byId('btn-start-draft'), unsaved = typed.first(draft);
    if (unsaved !== null) {  // the page of the preparation closes for good, so the poll is finished first
      editing = unsaved;
      redrawPolls('.draft-poll-form input');
      return showToast('A poll is not saved yet. Save it or cancel it, and then start the lecture.', true);
    }
    if (uploading.has(id)) return showToast('The slides are still being prepared. Start when they are ready.', true);
    if (!await sure('Start the lecture now? It opens on the screens of the students, and check-in begins.', 'Start the lecture')) return;
    button.disabled = true;
    try {
      const {session_id} = await api(`/api/drafts/${id}/start`, {method: 'POST'});
      // The preparation is over, so Back from the lecture goes to the course.
      history.replaceState({...history.state, page: {course: draft.course_id, title: draft.course_title}}, '');
      await openLecture(session_id);
      SCMotion.raise();
    } catch (error) { showToast(error.message, true); }
    finally { button.disabled = false; }
  }

  // ---- Slides ----
  function slidesPanel() {
    const {id, slide_count: count, slides_rev: revision} = draft;
    const input = Object.assign(makeNode('input', 'sr-file'), {type: 'file', accept: '.pdf,.pptx', id: 'draft-slides-file', tabIndex: -1});
    input.setAttribute('aria-label', 'Choose slides');
    const button = makeButton(count ? 'btn btn-quiet btn-sm' : 'btn btn-ink', count ? 'Replace the slides' : 'Choose slides', () => input.click());
    button.classList.add('draft-choose');
    const status = makeNode('p', 'sc-feedback');
    status.setAttribute('aria-live', 'polite');
    const showWork = () => {
      button.disabled = true;
      status.classList.remove('ls-error');
      status.textContent = 'Preparing the slides. This can take a minute.';
    };
    const upload = async file => {
      if (!file || uploading.has(id)) return;
      uploading.add(id);
      showWork();
      const form = new FormData();
      form.append('file', file);
      try {
        const fresh = await api(`/api/drafts/${id}/slides`, {method: 'POST', form});
        uploading.delete(id);
        if (!onScreen(id)) return;
        Object.assign(draft, {slide_count: fresh.slide_count, slides_rev: fresh.slides_rev});
        // The panel of this moment: a new name draws the page again. The polls stay, because somebody may be writing one.
        body.querySelector('.draft-deck').replaceWith(slidesPanel());
        showToast('✓ Slides are ready');
      } catch (error) {
        uploading.delete(id);
        if (!onScreen(id)) return showToast(error.message, true);
        const deck = body.querySelector('.draft-deck'), said = deck.querySelector('.sc-feedback');
        said.classList.add('ls-error');
        said.textContent = error.message;
        deck.querySelector('.draft-choose').disabled = false;
      }
    };
    input.addEventListener('change', () => { const file = input.files[0]; input.value = ''; upload(file); });
    const box = panel('Slides', ...(count ? [button] : []));
    box.classList.add('draft-deck');
    if (uploading.has(id)) showWork();
    if (count) {
      const slides = makeNode('ol', 'draft-slides');
      slides.append(...Array.from({length: count}, (_, index) => {
        const item = makeNode('li'), image = makeNode('img');
        Object.assign(image, {loading: 'lazy', src: `/api/drafts/${id}/slides/${index + 1}?r=${revision}`, alt: SC_I18N.t(`Slide ${index + 1}`)});
        item.append(image, numberText('span', '', index + 1));
        return item;
      }));
      box.append(slides, status);
    } else {
      const drop = makeNode('div', 'ls-upload');
      drop.addEventListener('dragover', event => { event.preventDefault(); drop.classList.add('dragging'); });
      drop.addEventListener('dragleave', () => drop.classList.remove('dragging'));
      drop.addEventListener('drop', event => { event.preventDefault(); drop.classList.remove('dragging'); upload(event.dataTransfer.files[0]); });
      drop.append(makeNode('strong', '', 'Add the slides of this lecture'), makeNode('span', '', 'PDF or PowerPoint, up to 20 MB.'), button, status);
      box.append(drop);
    }
    box.append(input);
    return box;
  }

  // ---- Polls ----
  const KINDS = [['one', 'One answer'], ['many', 'Several answers'], ['concept', 'Vote, talk about it, vote again']];
  const kindOf = poll => (poll.is_concept ? 'concept' : poll.allow_multiple ? 'many' : 'one');

  function redrawPolls(focus) {
    const panel = pollsPanel();
    body.querySelector('.draft-polls').replaceWith(panel);
    if (focus) panel.querySelector(focus)?.focus();
  }
  function pollsPanel() {
    const add = makeButton('btn btn-quiet btn-sm', '＋ New poll', () => { editing = 'new'; redrawPolls('.draft-poll-form input'); });
    const box = panel('Polls', ...(editing === null ? [add] : []));
    box.classList.add('draft-polls');
    if (editing === 'new') box.append(pollForm());
    else if (!draft.polls.length) box.append(makeNode('p', 'course-empty', 'Write polls now. In class each one opens with a press.'));
    box.append(...draft.polls.map(poll => (editing === poll.id ? pollForm(poll) : pollCard(poll))));
    return box;
  }
  function pollCard(poll) {
    const card = makeNode('article', 'draft-poll'), options = makeNode('ul'), buttons = makeNode('div', 'pr-actions');
    options.append(...poll.options.map((text, index) => userText('li', index === poll.correct_option ? 'right' : '', text)));
    buttons.append(makeButton('btn btn-quiet btn-sm row-edit', 'Edit', () => { editing = poll.id; redrawPolls('.draft-poll-form input'); }),
      makeButton('btn btn-danger-quiet btn-sm row-remove', 'Remove', () => removePoll(poll)));
    card.append(userText('h3', '', poll.question), makeNode('p', 'tile-course', KINDS.find(([kind]) => kind === kindOf(poll))[1]), options, buttons);
    return card;
  }
  async function removePoll(poll) {
    const {id} = draft;
    if (!await sure('Remove this poll?', 'Remove', {danger: true})) return;
    try {
      await api(`/api/draft-polls/${poll.id}`, {method: 'DELETE'});
      typed.set(id, poll.id, null);
      if (!onScreen(id)) return;
      draft.polls = draft.polls.filter(other => other.id !== poll.id);
      redrawPolls('.panel-top button');
    } catch (error) { showToast(error.message, true); }
  }

  function pollForm(poll = null) {
    const {id} = draft, key = poll?.id ?? 'new', kept = typed.get(id, key), form = makeNode('form', 'sc-compose-card draft-poll-form'), options = makeNode('div', 'poll-options-list');
    const label = (text, field, key) => { const node = makeNode('label', 'field-label', text); field.id = node.htmlFor = `draft-poll-${key}`; return node; };
    const before = {question: poll?.question || '', kind: poll ? kindOf(poll) : 'one', options: poll?.options || [], correct: poll?.options[poll.correct_option] || ''};
    const words = kept || before;
    const question = Object.assign(makeNode('input', 'field-control'), {dir: 'auto', maxLength: 300, required: true, value: words.question});
    const kind = makeNode('select', 'field-control'), correct = makeNode('select', 'field-control'), correctBox = makeNode('div');
    const choice = (value, text) => Object.assign(makeNode('option', '', text), {value});
    const fields = () => [...options.querySelectorAll('input')], values = () => fields().map(input => input.value.trim()).filter(Boolean);
    const refresh = () => {
      fillCorrect(correct, fields());
      correctBox.classList.toggle('hidden', kind.value !== 'concept');
      [...options.children].forEach(({firstChild: input, lastChild: drop}, index) => {
        input.placeholder = `Option ${index + 1}`;
        input.setAttribute('aria-label', `Option ${index + 1}`);
        drop.setAttribute('aria-label', `Remove option ${index + 1}`);
      });
    };
    const addOption = (value = '') => {
      if (options.children.length >= MAX_POLL_OPTIONS) return;
      const row = makeNode('div', 'poll-option-row'), input = Object.assign(makeNode('input', 'field-control'), {maxLength: 100, dir: 'auto', value});
      const drop = makeButton('', '×', () => { forgetCorrect(correct, input); const at = [...options.children].indexOf(row); if (options.children.length > 2) row.remove(); else input.value = ''; refresh(); keep(); focusIfLost(options.children[Math.max(at - 1, 0)].querySelector('button')); });
      drop.title = 'Remove option';
      input.addEventListener('input', () => { if (input.value.trim() && row === options.lastElementChild) addOption(); refresh(); });  // always one empty field at the end
      row.append(input, drop);
      options.append(row);
      refresh();
    };
    kind.append(...KINDS.map(([value, text]) => choice(value, text)));
    kind.value = words.kind;
    kind.addEventListener('change', refresh);
    [...words.options, ...(words.options.length ? [''] : ['', ''])].forEach(addOption);
    chooseCorrect(correct, fields(), words.correct);
    correctBox.append(label('Correct answer (optional)', correct, 'correct'), correct);

    const save = Object.assign(makeNode('button', 'btn btn-ink', 'Save the poll'), {type: 'submit'}), feedback = makeNode('p', 'sc-feedback ls-error');
    feedback.setAttribute('aria-live', 'polite');
    const row = makeNode('div', 'session-form-row');
    row.append(save, makeButton('btn btn-quiet', 'Cancel', () => { typed.set(id, key, null); editing = null; redrawPolls('.panel-top button'); }));
    form.append(label('Poll question', question, 'question'), question, makeNode('p', 'field-label', 'Options'), options, label('How do they answer?', kind, 'kind'), kind, correctBox, row, feedback);
    const keep = () => {
      const now = {question: question.value, kind: kind.value, options: values(), correct: correct.value};
      typed.set(id, key, JSON.stringify(now) === JSON.stringify(before) ? null : now);
    };
    form.addEventListener('input', keep);
    form.addEventListener('change', keep);
    if (kept) feedback.textContent = 'This poll is not saved yet.';
    form.addEventListener('submit', async event => {
      event.preventDefault();
      const texts = values(), concept = kind.value === 'concept';
      if (!question.value.trim() || texts.length < 2) { feedback.textContent = 'Enter a question and at least 2 options.'; return; }
      if (new Set(texts).size !== texts.length) { feedback.textContent = 'Each option must be different.'; return; }
      const json = {question: question.value.trim(), options: texts, allow_multiple: kind.value === 'many', is_concept: concept,
        correct_option: concept && correct.value ? texts.indexOf(correct.value) : null};
      save.disabled = true;
      try {
        const saved = await api(poll ? `/api/draft-polls/${poll.id}` : `/api/drafts/${id}/polls`, {method: poll ? 'PUT' : 'POST', json});
        typed.set(id, key, null);
        if (!onScreen(id)) return;
        draft.polls = poll ? draft.polls.map(other => (other.id === poll.id ? saved : other)) : [...draft.polls, saved];
        editing = null;
        redrawPolls('.panel-top button');
      } catch (error) { feedback.textContent = error.message; save.disabled = false; }
    });
    return form;
  }

  // ---- In class: the polls that wait ----
  const waiting = byId('prepared-polls');
  async function loadWaiting(sessionId) {
    try {
      const polls = await api(`/api/sessions/${sessionId}/prepared-polls`);
      if (sessionId === currentSessionId && currentSessionIsActive) showWaiting(polls);
    } catch (error) { console.warn('Could not load the prepared polls:', error); }
  }
  function showWaiting(polls) {
    waiting.classList.toggle('hidden', !polls.length);
    waiting.replaceChildren(makeNode('h4', '', 'Polls you prepared'), ...polls.map(poll => {
      const row = makeNode('div', 'prepared-poll'), button = makeButton('btn btn-ink btn-sm', 'Open the poll', async () => {
        button.disabled = true;
        const session = currentSessionId;
        try {
          const {poll_id} = await api(`/api/draft-polls/${poll.id}/open`, {method: 'POST'});
          if (session !== currentSessionId) return;
          await Promise.all([loadSessionPolls(), loadWaiting(session)]);
          goToNewPoll(poll_id);
          showToast('✓ Poll published to students');
        } catch (error) { showToast(error.message, true); button.disabled = false; loadWaiting(session); }  // maybe opened on another screen
      });
      row.append(userText('span', '', poll.question), button);
      return row;
    }));
  }

  document.addEventListener('sc:course', ({detail}) => loadList(detail));
  document.addEventListener('sc:state', ({detail: {state, prev}}) => {
    if (staff() && prev && state.session_id === currentSessionId && state.polls.length !== prev.polls.length && !waiting.classList.contains('hidden')) loadWaiting(currentSessionId);
  });
  document.addEventListener('sc:leave', () => waiting.classList.add('hidden'));
  document.addEventListener('sc:lecture', ({detail}) => { if (staff() && detail.isActive) loadWaiting(detail.sessionId); });
  return {create, open, rename, remove, start};
}());
