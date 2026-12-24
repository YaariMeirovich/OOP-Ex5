/* Answers still coming (promises.py): what the lecturer promised, on the course page and in the live class plan.
   Text of people is only ever set with textContent. */
window.SCPromises = (() => {
  let writing = null;  // {id, cannot, text} the answer being written, so a redraw does not lose it

  const button = (look, label, key, onClick) => { const node = makeButton(look, label, onClick); node.dataset.key = key; return node; };
  async function act(node, path, options, done, reload) {
    if (node.getAttribute('aria-disabled') === 'true') return;
    node.setAttribute('aria-disabled', 'true');  // not disabled: the keyboard keeps its place
    try { await api(path, options); if (done) showToast(done); await reload(); }
    catch (error) { showToast(error.message, true); }
    finally { node.removeAttribute('aria-disabled'); }
  }
  // The question itself, on its slide, and not only the lecture.
  async function openQuestion(sessionId, postId, slide) {
    await openLecture(sessionId);
    setSessionTab('forum');
    if (slide) SCLive.show(slide);
    showQuestion(postId);
  }
  function where(item) {
    const line = makeNode('small');
    if (item.lecture_title) line.append(/^Lecture #\d+$/.test(item.lecture_title) ? makeNode('span', '', item.lecture_title) : userText('span', '', item.lecture_title));
    if (item.slide) line.append(' · ', makeNode('span', '', `Slide ${item.slide}`));
    if (item.waiting) line.append(line.childNodes.length ? ' · ' : '', makeNode('span', '', `${item.waiting} are waiting for this`));
    return line;
  }
  function row(item, staff, reload) {
    const node = makeNode('li', `po-${item.status}`), text = makeNode('div', 'po-text'), actions = makeNode('div', 'pl-actions');
    text.append(userText('strong', '', item.text), where(item));
    node.append(text);
    if (!staff && item.status !== 'open') {
      text.append(makeNode('span', 'po-said', item.status === 'answered' ? 'Answered' : 'Your lecturer could not answer'), userText('p', '', item.answer));
    } else if (!staff && !item.mine) {
      const wait = button('fq-filter', "I'm waiting too", `wait${item.id}`, () => act(wait, `/api/promises/${item.id}/wait`, {method: 'POST', json: {on: !item.waiting_mine}}, '', reload));
      wait.setAttribute('aria-pressed', String(item.waiting_mine));
      actions.append(wait);
    }
    if (item.post_id) actions.append(button('link-btn', 'Open the question', `question${item.id}`, () => openQuestion(item.session_id, item.post_id, item.slide).catch(error => showToast(error.message, true))));
    if (staff && writing?.id === item.id) node.append(answerForm(item, reload));
    else if (staff) {
      const write = cannot => () => { writing = {id: item.id, cannot, text: ''}; reload(true); byId('promise-answer')?.focus(); };
      actions.prepend(button('btn btn-quiet btn-sm', 'Write the answer', `answer${item.id}`, write(false)),
        button('link-btn', "I can't answer this", `cannot${item.id}`, write(true)));
      const remove = button('link-btn', 'Remove', `remove${item.id}`, () => {
        if (confirm('Remove this question? Students will no longer see it.')) act(remove, `/api/promises/${item.id}`, {method: 'DELETE'}, '', reload);
      });
      actions.append(remove);
    }
    if (actions.childElementCount && writing?.id !== item.id) node.append(actions);
    return node;
  }
  function answerForm(item, reload) {
    const form = makeNode('form', 'po-form'), label = makeNode('label', 'field-label', writing.cannot ? "I can't answer this, because…" : 'The answer'), input = makeNode('textarea', 'field-control');
    Object.assign(input, {id: 'promise-answer', rows: 2, maxLength: 3000, dir: 'auto', value: writing.text});
    label.htmlFor = input.id;
    input.dataset.key = `text${item.id}`;
    input.addEventListener('input', () => { writing.text = input.value; });
    const send = makeNode('button', 'btn btn-ink btn-sm', 'Send to the class'), actions = makeNode('div', 'pl-actions');
    send.type = 'submit';
    actions.append(send, button('link-btn', 'Cancel', 'cancel-answer', () => { writing = null; reload(true); }));
    form.append(label, input, makeNode('small', 'sc-hint', item.post_id ? 'It appears as your reply under the question.' : 'Everybody in the course can read it.'), actions);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!input.value.trim()) { input.focus(); return; }
      const json = {text: input.value, can_answer: !writing.cannot};
      act(send, `/api/promises/${item.id}/answer`, {method: 'POST', json}, '✓ Sent to the class', () => { writing = null; return reload(); });
    });
    return form;
  }
  /* reload(true) only draws again; reload() asks the server first. */
  function list(items, staff, reload) {
    const node = makeNode('ul', 'po-list');
    node.append(...items.map(item => row(item, staff, reload)));
    return node;
  }
  function aloudForm(courseId, reload) {
    const form = makeNode('form', 'pl-own'), input = makeNode('input', 'field-control'), add = makeNode('button', 'btn btn-quiet', 'Save');
    Object.assign(input, {type: 'text', maxLength: 300, dir: 'auto', placeholder: 'Which question is still open?'});
    input.dataset.key = 'aloud';
    input.setAttribute('aria-label', 'A question for follow-up');
    add.type = 'submit';
    form.append(input, add);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!input.value.trim()) { input.focus(); return; }
      const text = input.value;
      act(add, `/api/courses/${encodeURIComponent(courseId)}/promises`, {method: 'POST', json: {text}}, '✓ Saved. Students see it under "Still to come"', () => { input.value = ''; return reload(); });
    });
    return form;
  }
  return {list, aloudForm, openQuestion, forget: () => { writing = null; }, get writing() { return writing; }};
})();
