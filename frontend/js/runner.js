/* The class plan that runs the lecture (runner.py). One box at the top of the lecture page for both roles:
   the lecturer starts the parts and sees what is next; a student sees the task that is running and its clock.
   Also the editor of the parts on the course page. Text of people is only ever set with textContent. */
window.SCRun = (() => {
  let lecture = null;  // {id, courseId, staff, active, parts, part, signals, mine, rev}
  let form = null;     // what the lecturer is typing: {id, target, kind, title, minutes, options, correct}
  let listOpen = false, outlineOpen = null, outlineOf = null, saidFor = null, stage = null, moreTime = false, wanted = null;
  let changedAt = -1e4, pressed = false, late = false, drawn = '';
  let at = {x: 0, y: 0}, pressedAt = null;  // where the last press was, and the last one that started or ended a part; the keyboard is always 0, 0
  document.addEventListener('click', event => { at = {x: event.clientX, y: event.clientY}; if (event.detail === 0) at = {x: 0, y: 0}; forgetPress(event.target.closest('[data-key]')?.dataset.key); }, true);
  // A press on another place or button in between: the next "Start" is meant, however quick it is.
  const FOLLOWS = ['start', 'end', 'taught', 'later'];  // what can stand where the pressed button was
  function forgetPress(key) { if (pressedAt && ((key && !FOLLOWS.includes(key)) || Math.hypot(at.x - pressedAt.x, at.y - pressedAt.y) >= 24)) pressedAt = null; }
  // The second half of a double click lands on empty ground after the box changed. It must not take the focus away.
  document.addEventListener('mousedown', event => { if (performance.now() - changedAt < 700 && !event.target.closest('button, a, input, textarea, select, summary, [tabindex]')) event.preventDefault(); });
  const clock = partClock();
  const box = () => byId('class-run');
  const el = makeNode;
  const button = (look, label, key, onClick) => { const node = makeButton(look, label, onClick); node.dataset.key = key; return node; };
  const minutesText = n => (n === 1 ? '1 minute' : `${n} minutes`);

  const pressedTwice = () => performance.now() - changedAt < 700 && pressedAt && Math.hypot(at.x - pressedAt.x, at.y - pressedAt.y) < 24;
  async function act(node, path, json, method = 'POST') {
    // Busy, not disabled: a disabled button would lose the focus of the keyboard.
    if (node.getAttribute('aria-disabled') === 'true') return false;
    // A double click on "Start" must not also press the button that takes its place.
    // A quick press somewhere else is meant, so it counts.
    if (/\/(start|end)$/.test(path)) {
      if (pressedTwice()) return false;
      pressedAt = {...at};
    }
    node.setAttribute('aria-disabled', 'true');
    try { await api(path, {method, ...(json ? {json} : {})}); return true; }
    catch (error) { showToast(error.message, true); return false; }
    finally { node.removeAttribute('aria-disabled'); }
  }

  /* ---- State ---- */
  let loads = 0;
  async function loadParts() {
    const asked = lecture, turn = ++loads;
    if (!asked) return;
    try {
      const answer = await api(`/api/sessions/${asked.id}/parts`);
      if (asked !== lecture || turn !== loads) return;  // an older answer that came late never replaces a newer one
      asked.parts = answer.parts;
      asked.mine = answer.my_signal;
      draw();
    } catch (error) { console.warn('Could not load the class plan:', error); }
  }
  document.addEventListener('sc:lecture', ({detail}) => {
    lecture = {id: detail.sessionId, courseId: detail.courseId, staff: detail.role === 'lecturer', active: detail.isActive, parts: [], part: null};
    form = null; listOpen = false; drawn = ''; saidFor = wanted = null;
    if (outlineOf !== detail.sessionId) { outlineOf = detail.sessionId; outlineOpen = null; }  // the page opens again when the lecture ends
    draw();
    loadParts();
  });
  document.addEventListener('sc:state', ({detail: {state, prev}}) => {
    if (!lecture || state.session_id !== lecture.id) return;
    moreTime = hasClock(lecture.part) && lecture.part.id === state.part?.id && state.part.seconds_left > clock.left() + 5;
    const changed = lecture.part?.id !== state.part?.id || lecture.rev !== state.parts_rev || lecture.active !== state.is_active || moreTime;  // more time: a student may ask again
    if (lecture.part?.id !== state.part?.id) changedAt = performance.now();
    Object.assign(lecture, {part: state.part, signals: state.signals, votes: state.part?.poll_id ? `${state.polls.find(poll => poll.poll_id === state.part.poll_id)?.total_votes ?? 0} voted · ${state.online} online` : '', rev: state.parts_rev, active: state.is_active});
    clock.set(state.part);
    byId('task-bar').querySelector('span').textContent = state.part?.kind === 'break' ? 'Break' : 'A task is running';
    byId('task-bar').querySelector('button').textContent = state.part?.kind === 'break' ? 'See the break' : 'See the task';
    draw();
    if (prev && changed) loadParts();
  });
  document.addEventListener('sc:leave', () => { lecture = form = null; box().className = 'hidden'; byId('task-bar').classList.add('hidden'); });
  setInterval(tick, 500);
  // Between pressing and letting go, by hand or with the space bar, the button must stay the same one.
  box().addEventListener('pointerdown', event => { if (event.button === 0) pressed = true; });
  box().addEventListener('keydown', event => { if (event.key === ' ' && event.target.closest('button')) pressed = true; });
  const letGo = () => { if (pressed) setTimeout(() => { pressed = false; if (late) { late = false; draw(); } }, 0); };
  ['pointerup', 'pointercancel', 'keyup'].forEach(name => document.addEventListener(name, letGo));
  window.addEventListener('blur', letGo);
  function tick() {
    byId('task-bar').classList.toggle('hidden', !(lecture?.part && !lecture.staff && lecture.active && hasClock(lecture.part)) || inSight);
    if (!lecture?.part) { if (saidFor) { saidFor = null; byId('class-run-said').textContent = ''; } return; }
    const {part} = lecture, left = clock.left();
    document.querySelectorAll('#class-run .rn-clock, #task-bar .rn-clock').forEach(node => { const text = clock.text(); if (node.textContent !== text) node.textContent = text; node.classList.toggle('rn-over', left <= 0); });
    box().querySelectorAll('.rn-votes').forEach(node => { if (node.dataset.text !== lecture.votes) node.textContent = node.dataset.text = lecture.votes; });
    box().querySelectorAll('.rn-up').forEach(node => node.classList.toggle('hidden', left > 0));
    box().querySelectorAll('.rn-in').forEach(node => { const text = `${clock.minutesIn()} of ${minutesText(Number(node.dataset.minutes))}`; if (node.dataset.text !== text) { node.dataset.text = text; node.textContent = text; } });
    const before = saidFor === part.id ? stage : null, now = clockStage(part, left);
    if (before !== now || moreTime) byId('class-run-said').textContent = clockWords(part, left, before, moreTime && before);
    [stage, saidFor, moreTime] = [now, part.id, false];
  }

  /* A student who scrolled down to the slide still sees that a task runs, and how long. */
  let inSight = true;
  new IntersectionObserver(entries => { inSight = entries.at(-1).isIntersecting; tick(); }, {rootMargin: '-60px 0px -60px'}).observe(box());
  byId('task-bar').querySelector('button').addEventListener('click', () => {
    bringIntoView(box);
    const title = box().querySelector('.rn-what strong');
    if (title) { title.tabIndex = -1; title.focus({preventScroll: true}); }
  });

  /* ---- Drawing ---- */
  const still = part => ({...part, seconds_left: 0, seconds_in: 0});  // the clock moves by itself, without drawing everything again
  function draw() {
    if (!lecture) return;
    const root = box(), active = document.activeElement;
    // A press that is not finished yet keeps its button; the page is drawn right after it.
    if (pressed) { late = true; return; }
    const now = JSON.stringify([lecture.id, lecture.active, lecture.parts.map(still), lecture.part && still(lecture.part), lecture.signals, lecture.mine, topicAsked()?.id, listOpen, Boolean(form)]);
    if (now === drawn && root.childElementCount) { tick(); return; }
    drawn = now;
    const nodes = lecture.active ? (lecture.staff ? lecturerNodes() : studentNodes()) : outline();
    const inside = active !== root && root.contains(active), key = inside && active.dataset.key;
    root.className = nodes.length ? `rn${lecture.staff ? ' rn-staff' : ''}` : 'hidden';
    // Somebody may be writing in the form, so that one stays and everything around it is new.
    const writing = form && root.querySelector(':scope > .rn-form'), at = nodes.findIndex(node => node.matches('.rn-form'));
    if (writing && at >= 0) {
      [...root.children].forEach(node => { if (node !== writing) node.remove(); });
      writing.before(...nodes.slice(0, at));
      writing.after(...nodes.slice(at + 1));
    } else root.replaceChildren(...nodes);
    if (inside && !(writing && at >= 0 && writing.contains(document.activeElement))) {
      const place = (key && root.querySelector(`[data-key="${CSS.escape(key)}"]`)) || root.querySelector('.rn-what strong') || byId('lecture-title');
      if (!place.matches('button, input, textarea, summary')) place.tabIndex = -1;
      place.focus({preventScroll: true});
    }
    tick();
    if (wanted) { root.querySelector(`[data-key="${wanted}"]`)?.focus(); wanted = null; }
  }
  function clockNode(part) {
    const node = el('div', 'rn-time');
    node.append(numberText('span', 'rn-clock', clock.text()), el('span', 'rn-up hidden', 'Time is up'));
    node.firstChild.setAttribute('data-no-translate', '');
    return node;
  }
  function heading(part, label) {
    const node = el('div', 'rn-what');
    node.append(el('span', 'rn-label', label), part.kind === 'break' ? el('strong', '', 'Break') : userText('strong', '', part.title));
    if (part.kind === 'break' && part.title !== 'Break') node.append(userText('span', 'rn-more', part.title));
    return node;
  }

  /* ---- Student ---- */
  const SIGNALS = [['done', "I'm done"], ['more', 'Need more time'], ['stuck', "I'm stuck"]];
  function studentNodes() {
    const {part} = lecture;
    if (!part || part.kind === 'question') return [];  // the poll has its own place and its own bar
    if (part.kind === 'talk') { const line = el('p', 'rn-line'); line.append(el('span', '', 'Now:'), ' ', userText('strong', '', part.title)); return [line]; }
    const card = el('div', 'rn-task');
    card.append(heading(part, part.kind === 'break' ? '' : 'Task'), clockNode(part));
    if (part.kind === 'task') {
      const row = el('div', 'rn-signals');
      row.setAttribute('role', 'group');
      row.setAttribute('aria-label', 'How is it going?');
      SIGNALS.forEach(([state, label]) => {
        const node = button('btn btn-quiet', label, state, async () => {
          const wanted = lecture.mine === state ? null : state, before = lecture.mine;
          lecture.mine = wanted; draw();
          if (!await act(node, `/api/parts/${part.id}/signal`, {state: wanted}) && lecture) { lecture.mine = before; draw(); }
        });
        node.setAttribute('aria-pressed', String(lecture.mine === state));
        row.append(node);
      });
      card.append(row, el('p', 'sc-hint', 'Your lecturer sees only totals, and only from 3 students. Tap again to take it back.'));
    }
    return [card];
  }

  /* ---- Lecturer, in class ---- */
  const START = {talk: 'Start this part', task: 'Start the task', question: 'Open the question', break: 'Start the break'};
  const WHERE = {talk: 'Students see its title.', task: 'It goes to every phone and to the projector, with one clock.', question: 'The vote opens on every phone.', break: 'Every screen shows when the class goes on.'};
  function lecturerNodes() {
    const {part, parts} = lecture, waiting = parts.filter(item => item.status === 'planned' && item.id !== part?.id);  // the list can be a moment behind the clock
    const nodes = [];
    if (part) {
      const planned = parts.find(item => item.id === part.id)?.minutes, now = el('div', 'rn-now'), actions = el('div', 'rn-actions');
      now.append(heading(part, 'Now'));
      if (hasClock(part)) now.append(clockNode(part));
      else if (planned) { const line = el('span', 'rn-in'); line.dataset.minutes = planned; now.append(line); }
      if (part.kind === 'task') now.append(el('p', 'rn-totals', totals(lecture.signals)));
      if (part.kind === 'question') now.append(el('p', 'rn-totals rn-votes'));
      if (hasClock(part)) { const more = button('btn btn-quiet', '+2 minutes', 'more', () => act(more, `/api/parts/${part.id}/extend`)); actions.append(more); }
      if (part.kind === 'question') actions.append(button('btn btn-quiet', 'Show the votes', 'votes', () => showPoll(part.poll_id)));
      const end = button(waiting.length ? 'btn btn-quiet' : 'btn btn-ink', hasClock(part) ? 'Back to class' : part.kind === 'question' ? 'Close the question' : 'Finish this part', 'end', () => act(end, `/api/parts/${part.id}/end`));
      actions.append(end);
      now.append(actions);
      nodes.push(now);
    }
    const topic = topicAsked();
    if (topic) nodes.push(taughtCard(topic));
    if (waiting.length) {
      const next = waiting[0], row = el('div', 'rn-next'), actions = el('div', 'rn-actions');
      const what = heading(next, 'Next'), about = el('span', 'rn-more');
      about.append(el('span', '', PART_NAMES[next.kind]), ' · ', el('span', '', minutesText(next.minutes)), ' · ', el('span', '', WHERE[next.kind]));
      what.append(about);
      const start = button('btn btn-ink', START[next.kind], 'start', () => act(start, `/api/parts/${next.id}/start`));
      actions.append(start);
      row.append(what, actions);
      nodes.push(row);
    }
    const foot = el('div', 'rn-foot');
    if (waiting.length) {
      const left = waiting.reduce((sum, item) => sum + item.minutes, 0);
      foot.append(el('span', '', `${waiting.length === 1 ? '1 part' : `${waiting.length} parts`} left, ${minutesText(left)}`));
    } else if (parts.length) foot.append(el('span', '', part ? 'This is the last part of the plan.' : 'All planned parts are done.'));
    else foot.append(el('span', '', 'No parts were planned for this lecture.'));
    if (parts.length) {
      const all = button('link-btn', listOpen ? 'Hide all parts' : 'All parts', 'all', () => { listOpen = !listOpen; draw(); });
      all.setAttribute('aria-expanded', String(listOpen));
      foot.append(all);
    }
    if (!form) foot.append(button('link-btn', 'Give a task now', 'now', () => { form = {target: 'now', kind: 'task', title: '', minutes: 5, options: ['', ''], correct: ''}; wanted = 'part-title'; draw(); }));
    nodes.push(foot);
    if (form) nodes.push(editor(lecture.courseId, () => { form = null; loadParts(); draw(); }));
    if (listOpen) nodes.push(liveList(parts));
    return nodes;
  }
  /* The part that just ended was made from a topic of the plan: one press says if the topic is behind the class. */
  const ANSWERED = 'smartclass-topic-answered';  // the parts that were answered in this browser, so a reload does not ask again
  function answered() { try { return JSON.parse(localStorage.getItem(ANSWERED)) || []; } catch (error) { return []; } }
  function answer(id) { try { localStorage.setItem(ANSWERED, JSON.stringify([...answered(), id].slice(-100))); } catch (error) {} }
  function topicAsked() {
    if (!lecture?.staff) return null;
    const ended = lecture.parts.filter(part => part.status === 'done' && part.id !== lecture.part?.id && part.kind !== 'break').sort((a, b) => a.started_at.localeCompare(b.started_at)).at(-1);
    const topic = ended && !answered().includes(ended.id) && SCPlan.openTopic(ended);
    return topic ? {id: ended.id, topic: topic.id, title: ended.plan_item_id ? SCPlan.shownLabel(topic.label) : ended.title} : null;
  }
  function taughtCard({id, topic, title}) {
    const card = el('div', 'rn-taught'), what = el('div', 'rn-what'), actions = el('div', 'rn-actions');
    what.append(el('span', 'rn-label', 'Was this topic covered?'), userText('strong', '', title));
    const yes = button('btn btn-quiet', 'Yes, covered', 'taught', async () => {
      if (pressedTwice() || !await act(yes, `/api/plan/${topic}`, {done: true}, 'PATCH')) return;
      answer(id);
      SCPlan.covered(topic);
      showToast('✓ Marked as covered');
    });
    const later = button('btn btn-quiet', 'Return to it next class', 'later', () => { if (pressedTwice()) return; answer(id); draw(); showToast('✓ The topic stays for the next class'); });
    actions.append(yes, later);
    card.append(what, actions);
    return card;
  }
  document.addEventListener('sc:plan', () => { if (lecture?.staff) draw(); });
  function totals(signals) {
    if (!signals || (signals.few && !signals.any)) return 'Nobody has answered yet';
    if (signals.few) return 'Fewer than 3 answers now, so the totals are hidden';
    return `Done: ${signals.done} · Need more time: ${signals.more} · Stuck: ${signals.stuck}`;
  }
  const LEFT_OUT = {moved: 'Not reached. Moved to the next class', dropped: 'Left out'};
  function liveList(parts) {
    const list = el('ol', 'rn-list');
    parts.forEach(part => {
      const row = el('li', `rn-${part.status}`), text = partText(part), actions = el('div', 'rn-actions');
      if (part.status === 'planned') {
        const next = button('link-btn', 'Move to the next class', `next${part.id}`, () => act(next, `/api/parts/${part.id}/leave`, {to: 'next'}));
        const drop = button('link-btn', 'Leave out', `drop${part.id}`, () => { if (confirm('Leave this part out? Students see that it was left out.')) act(drop, `/api/parts/${part.id}/leave`, {to: 'drop'}); });
        actions.append(next, drop);
      }
      row.append(text, actions);
      list.append(row);
    });
    return list;
  }
  function partText(part) {
    const text = el('div', 'rn-what'), about = el('span', 'rn-more');
    text.append(part.title === 'Break' && part.kind === 'break' ? el('strong', '', 'Break') : userText('strong', '', part.title));
    about.append(el('span', '', PART_NAMES[part.kind]));
    if (part.status === 'current') about.append(' · ', el('span', '', 'Now'));
    if (LEFT_OUT[part.status]) about.append(' · ', el('span', '', LEFT_OUT[part.status]));
    else if (part.took && part.minutes) about.append(' · ', el('span', '', part.minutes === part.took ? `Took ${minutesText(part.took)}, as planned` : `Planned ${minutesText(part.minutes)}, took ${part.took}`));
    else if (part.took || part.minutes) about.append(' · ', el('span', '', minutesText(part.took || part.minutes)));
    if (part.moved_from) about.append(' · ', el('span', '', 'From the last class'));
    text.append(about);
    return text;
  }

  /* ---- After the lecture: what the class did, with a way to each part. For whoever missed it, too ---- */
  function outline() {
    const parts = lecture.parts.filter(part => part.status !== 'planned'), topic = topicAsked();  // the last part often ends with the lecture
    if (!parts.length) return [];
    const list = el('ol', 'rn-list');
    parts.forEach(part => {
      const row = el('li', `rn-${part.status}`), actions = el('div', 'rn-actions');
      if (part.slide && part.kind !== 'break') actions.append(button('link-btn', `Slide ${part.slide}`, `slide${part.id}`, () => { SCLive.show(part.slide); bringIntoView(() => byId('live-stage')); }));
      if (part.poll_id) actions.append(button('link-btn', 'See the question', `poll${part.id}`, () => showPoll(part.poll_id)));
      row.append(partText(part), actions);
      list.append(row);
    });
    // Open on a computer. On a phone the slides come first, so it is one line until it is wanted.
    const box = el('details'), summary = el('summary');
    box.open = outlineOpen ?? window.innerWidth > 800;
    box.addEventListener('toggle', () => { outlineOpen = box.open; });
    summary.dataset.key = 'outline';
    summary.append(el('h2', '', lecture.staff ? 'How the lecture went' : 'What the class did'), numberText('span', 'count-chip', parts.length));
    box.append(summary, list);
    return topic ? [taughtCard(topic), box] : [box];
  }

  /* ---- One form for a part, on the course page and in class ---- */
  const TITLES = {talk: 'What is it about?', task: 'What should the class do?', question: 'The question', break: 'Break'};
  function editor(courseId, done) {
    const node = el('form', 'rn-form'), now = form.target === 'now';
    const field = (label, control, id) => { const wrap = el('div', 'rn-field'), text = el('label', 'field-label', label); text.htmlFor = control.id = id; control.dataset.key = id; wrap.append(text, control); return wrap; };
    const kind = el('select', 'field-control');
    ['talk', 'task', 'question', 'break'].forEach(name => { const option = el('option', '', PART_NAMES[name]); option.value = name; kind.append(option); });
    kind.value = form.kind;
    const redraw = () => { const fresh = editor(courseId, done); node.replaceWith(fresh); return fresh; };
    kind.addEventListener('change', () => { form.kind = kind.value; redraw().querySelector('#part-kind')?.focus(); });
    const minutes = el('input', 'field-control');
    Object.assign(minutes, {type: 'number', min: 1, max: 120, step: 1, value: form.minutes, inputMode: 'numeric', dir: 'ltr'});
    minutes.addEventListener('input', () => { form.minutes = minutes.value; });
    const top = el('div', 'rn-row');
    if (!now) top.append(field('Kind', kind, 'part-kind'));
    top.append(field('Minutes', minutes, 'part-minutes'));
    const title = el('textarea', 'field-control');
    Object.assign(title, {rows: 2, maxLength: 300, dir: 'auto', value: form.title});
    title.addEventListener('input', () => { form.title = title.value; });
    if (form.kind !== 'break') node.append(field(TITLES[form.kind], title, 'part-title'));
    node.append(top);
    if (form.kind === 'question') {
      const set = el('fieldset', 'rn-options');
      set.append(el('legend', 'field-label', 'Answers. Mark the correct one, if there is one.'));
      form.options.forEach((text, index) => {
        const row = el('div', 'rn-option'), mark = el('input'), input = el('input', 'field-control');
        Object.assign(mark, {type: 'radio', name: 'part-correct', checked: form.correct === index});
        mark.setAttribute('aria-label', `Answer ${index + 1} is correct`);
        mark.addEventListener('change', () => { form.correct = index; });
        Object.assign(input, {type: 'text', maxLength: 100, dir: 'auto', value: text});
        input.setAttribute('aria-label', `Answer ${index + 1}`);
        input.dataset.key = `answer${index}`;
        input.addEventListener('input', () => { form.options[index] = input.value; });
        row.append(mark, input);
        set.append(row);
      });
      if (form.options.length < 6) set.append(button('link-btn', 'Add an answer', 'more-answers', () => { form.options.push(''); redraw().querySelector(`[data-key="answer${form.options.length - 1}"]`).focus(); }));
      node.append(set);
    }
    const problem = el('p', 'pl-error'), actions = el('div', 'pl-actions');
    problem.setAttribute('role', 'alert');
    const save = el('button', 'btn btn-ink', now ? 'Start the task' : 'Save'); save.type = 'submit'; save.dataset.key = 'save';
    actions.append(save, button('link-btn', 'Cancel', 'cancel', () => { form = null; done(); }));
    node.append(problem, actions);
    node.addEventListener('submit', async event => {
      event.preventDefault();
      problem.textContent = '';
      const filled = form.options.map((text, index) => [text.trim(), index]).filter(([text]) => text);
      const text = form.kind === 'break' ? 'Break' : form.title.trim(), long = Number(form.minutes);
      if (!text) { problem.textContent = form.kind === 'talk' ? 'Write what this part is about.' : form.kind === 'question' ? 'Write the question.' : 'Write what the class will do.'; title.focus(); return; }
      if (!Number.isInteger(long) || long < 1 || long > 120) { problem.textContent = 'Choose between 1 and 120 minutes.'; minutes.focus(); return; }
      if (form.kind === 'question' && (filled.length < 2 || new Set(filled.map(([value]) => value)).size < filled.length)) { problem.textContent = 'Write at least two different answers.'; return; }
      const json = {kind: form.kind, title: text, minutes: long};
      if (form.kind === 'question') {
        json.options = filled.map(([value]) => value);
        const correct = filled.findIndex(([, index]) => index === form.correct);
        if (correct >= 0) json.correct_option = correct;
      }
      if (now) Object.assign(json, {session_id: lecture.id, start: true});  // one request, so it never waits in the plan by mistake
      save.disabled = true;
      try {
        await api(form.id ? `/api/parts/${form.id}` : `/api/courses/${encodeURIComponent(courseId)}/parts`, {method: form.id ? 'PATCH' : 'POST', json});
        form = null;
        document.activeElement?.blur();
        done();
      } catch (error) { problem.textContent = error.message; save.disabled = false; }
    });
    return node;
  }

  /* ---- The course page: written the evening before ---- */
  function courseSection(parts, courseId, reload) {
    const section = el('section', 'rn-plan'), total = parts.reduce((sum, part) => sum + part.minutes, 0);
    const again = onlyDraw => reload(onlyDraw === true);
    section.append(el('h3', '', 'The parts of the class'));
    if (parts.length) {
      section.append(el('p', 'pl-note', `${minutesText(total)} in total. In class, one button starts the next part.`));
      const list = el('ol', 'rn-list'), ids = parts.map(part => part.id);
      const move = async (node, from, to) => { const wanted = [...ids]; wanted.splice(to, 0, wanted.splice(from, 1)[0]); if (await act(node, `/api/courses/${encodeURIComponent(courseId)}/parts/order`, {ids: wanted})) again(); };
      parts.forEach((part, index) => {
        if (form?.id === part.id) { const row = el('li', 'editing'); row.append(editor(courseId, again)); list.append(row); return; }
        const row = el('li'), actions = el('div', 'rn-actions');
        const arrow = (label, sign, to) => { const node = button('btn btn-quiet btn-sm rn-arrow', sign, `${label}${part.id}`, () => move(node, index, to)); node.setAttribute('aria-label', label); node.disabled = to < 0 || to >= parts.length; return node; };
        actions.append(arrow('Move up', '↑', index - 1), arrow('Move down', '↓', index + 1),
          button('sc-text-btn', 'Edit', `edit-part${part.id}`, () => { form = {id: part.id, target: 'plan', kind: part.kind, title: part.kind === 'break' ? '' : part.title, minutes: part.minutes, options: part.options ? [...part.options] : ['', ''], correct: part.correct_option ?? ''}; again(true); byId('part-title')?.focus(); }));
        const remove = button('sc-text-btn', 'Remove', `remove-part${part.id}`, async () => { if (confirm('Remove this part from the plan?') && await act(remove, `/api/parts/${part.id}`, null, 'DELETE')) again(); });
        actions.append(remove);
        row.append(partText(part), actions);
        list.append(row);
      });
      section.append(list);
    } else section.append(el('p', 'pl-empty', 'Write the talks, tasks, questions and breaks of the next class. In class, one button starts the next one on every screen.'));
    if (form && !form.id && form.target === 'plan') section.append(editor(courseId, again));
    else if (!form && parts.length < 8) section.append(button('btn btn-quiet', 'Add a part', 'add-part', () => { form = {target: 'plan', kind: 'talk', title: '', minutes: 10, options: ['', ''], correct: ''}; again(true); byId('part-title')?.focus(); }));
    return section;
  }

  function forget() { form = null; }
  return {courseSection, forget, get editing() { return Boolean(form); },
          notReached: () => (lecture?.staff ? lecture.parts.filter(part => part.status === 'planned').length : 0)};
})();
