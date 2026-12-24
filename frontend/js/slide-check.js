/* "Check this slide": when 3 students are lost, the lecturer asks a short question about the slide, explains, and the
   class votes again. One step at a time, in the place under the tabs; the slide stays in sight (slide_check.py).
   Text of people is only ever set with textContent. */
window.SCCheck = (() => {
  const SAVED = 'smartclass-check', RANK = ['first', 'explain', 'second', 'result', 'decided'], MOST_ANSWERS = 6;
  const el = makeNode, panel = byId('slide-check'), page = byId('session-view-section');
  let lecture = null;   // {id, key} of the lecturer's live lecture
  let state = null, open = false, draft = null, plan = [], finished = 0;
  let mine = null;      // the last answer of the server: a state that was read before it never takes the screen back
  let step = '', drawn = '', changedAt = -1e4, working = false;
  const offered = new Set();

  /* ---- Where we are ---- */
  const rank = check => RANK.indexOf(check.decision ? 'decided' : check.stage);
  function newest() {
    const check = state?.checks?.[0] || null;
    if (!mine || (check && (check.poll_id > mine.poll_id || (check.poll_id === mine.poll_id && rank(check) >= rank(mine))))) return check;
    return mine;
  }
  const openPoll = () => state?.polls.find(poll => poll.is_active);
  const untouched = () => !draft.part && !draft.question.trim() && !draft.options.some(text => text.trim());
  /* What the button beside the number offers: "new", "form" (half written), "check" (not decided yet) or nothing. */
  function offer() {
    if (!state?.is_active) return '';
    const check = newest(), waits = check && !check.decision;
    if (waits && check.stage !== 'result') return 'check';
    if (draft) return 'form';
    if (state.can_check && (!waits || check.slide !== state.slide)) return 'new';
    return waits ? 'check' : '';
  }
  function stepNow() {
    if (!open) return '';
    const check = newest();
    if (finished && check?.poll_id === finished && check.decision) return 'done';
    const what = offer();
    if (what === 'check') return check.stage;
    return what === 'form' ? (untouched() && openPoll() ? 'busy' : 'form') : '';
  }

  /* A reload comes back to the same step, and to the half-written question. Only this tab, and only this lecture. */
  function save() {
    try { sessionStorage.setItem(SAVED, JSON.stringify({key: lecture.key, open, draft: draft && !untouched() ? {...draft, problem: null} : null})); } catch { /* private mode */ }
  }
  function saved() {
    try { const old = JSON.parse(sessionStorage.getItem(SAVED)); return old?.key === lecture.key ? old : null; } catch { return null; }
  }

  document.addEventListener('sc:lecture', ({detail}) => {
    reset();
    if (detail.role === 'lecturer' && detail.isActive) lecture = {id: detail.sessionId, key: lectureKey()};
  });
  document.addEventListener('sc:leave', reset);
  function reset() {
    lecture = state = draft = mine = null;
    open = false; finished = 0; plan = [];
    offered.clear();
    draw();
  }
  document.addEventListener('sc:state', ({detail}) => {
    if (!lecture || detail.state.session_id !== lecture.id) return;
    const first = !state, moved = state && state.slide !== detail.state.slide;
    state = detail.state;
    if (first) {
      const old = saved();
      draft = old?.draft || null;
      if (draft) loadPlan();
      open = Boolean(draft || offer() === 'check') && old?.open !== false;
    }
    if (moved && draft && untouched()) { draft = null; if (offer() !== 'check') open = false; }
    if (draft && untouched() && offer() === 'check') draft = null;  // the check was opened on another screen
    if (moved && finished) { finished = 0; open = false; }
    if (state.can_check && !offered.has(state.slide)) { offered.add(state.slide); if (offer() === 'new') say(`You can check slide ${state.slide} now`); }
    draw();
  });

  /* ---- Opening and leaving ---- */
  function press() {
    if (!open) {
      if (offer() === 'new') { draft = {slide: state.slide, question: '', options: ['', ''], correct: null, part: null, problem: null}; loadPlan(); }
      finished = 0;
      open = true;
      save();
      draw();
    }
    toHeading();
  }
  function leave(back) {
    if (!open) return;
    open = false; finished = 0;
    if (draft && untouched()) draft = null;
    save();
    draw();
    if (back) { const button = document.querySelector('.ls-check button'); if (button) button.focus(); else { byId('live-stage').tabIndex = -1; byId('live-stage').focus({preventScroll: true}); } }
  }
  function toHeading() {
    const title = byId('ck-title');
    if (!title) return;
    const {top, bottom} = panel.getBoundingClientRect();
    if (top < 60 || bottom > innerHeight) bringIntoView(() => panel);  // beside the slide it is always in sight
    title.focus({preventScroll: true});
  }
  // Another place of the desk was chosen: the check waits behind the button. First in line, so the place is there to go to.
  page.addEventListener('click', event => {
    if (event.target.closest('.session-tabs [role="tab"], .room-keys button:not([data-key="lesson"])')) leave(false);
  }, true);
  page.addEventListener('keydown', event => {
    if (event.target.closest('.session-tabs') && event.key.startsWith('Arrow')) leave(false);
  }, true);
  // While the question is written, an arrow key on a button must not move the class to another slide.
  panel.addEventListener('keydown', event => { if (step === 'form' && event.key.startsWith('Arrow')) event.stopPropagation(); });

  async function loadPlan() {
    const asked = lecture;
    try {
      const {parts} = await api(`/api/sessions/${asked.id}/parts`);
      if (asked !== lecture) return;
      plan = parts.filter(part => part.kind === 'question' && part.status === 'planned');
      const list = panel.querySelector('.ck-plan');
      if (list) list.replaceWith(planList());
    } catch (error) { console.warn('Could not load the questions of the plan:', error); }
  }

  /* ---- Doing ---- */
  async function act(node, work) {
    // Right after a step changed, the second click of a double click must not press the button that took its place.
    if (working || performance.now() - changedAt < 700) return;
    working = true;
    node.setAttribute('aria-disabled', 'true');
    problem(null);
    try { mine = await work() || mine; working = false; draw(); }
    catch (error) { problem({text: error.message}); }
    finally { working = false; node.removeAttribute('aria-disabled'); }
  }
  const post = (path, json) => api(path, {method: 'POST', json});
  const closeFirst = check => post(`/api/checks/${check.poll_id}/explain`);
  const closeAll = check => post(`/api/polls/${check.poll_id}/close`).then(() => null);
  const again = check => post(`/api/polls/${check.poll_id}/revote`).then(() => ({...check, stage: 'second', round: 2, voted: 0}));
  const decide = (check, decision) => { finished = check.poll_id; return post(`/api/checks/${check.poll_id}/decide`, {decision}).catch(error => { finished = 0; throw error; }); };

  async function send(event) {
    event.preventDefault();
    if (working || !draft) return;
    const answers = draft.options.map((text, index) => [text.trim(), index]).filter(([text]) => text);
    const correct = answers.findIndex(([, index]) => index === draft.correct);
    const texts = answers.map(([text]) => text);
    const missing = !draft.question.trim() ? '#ck-question' : answers.length < 2 ? `[data-answer="${draft.options.findIndex(text => !text.trim())}"]` : correct < 0 ? 'input[type="radio"]' : '';
    if (missing) { problem({text: 'Write a question and two answers, and mark the correct one.'}); panel.querySelector(missing)?.focus(); return; }
    if (new Set(texts).size < texts.length) { problem({text: 'Each option must be different.'}); return; }
    const button = event.submitter || panel.querySelector('[type="submit"]'), slide = draft.slide, asked = lecture;
    working = true;
    button.setAttribute('aria-disabled', 'true');
    problem(null);
    try {
      const answer = await post(`/api/sessions/${lecture.id}/check`, {slide, question: draft.question.trim(), options: texts, correct_option: correct, ...(draft.part ? {part_id: draft.part} : {})});
      if (asked !== lecture) return;
      mine = {...answer, question: draft.question.trim()};
      draft = null;
      save();
      draw();
    } catch (error) {
      if (asked !== lecture) return;
      if (error.code === 'POLL_OPEN') problem({text: 'A vote is already open.', button: ['Go to the open vote', goToVote]});
      else if (error.code === 'SLIDE_CHANGED') problem({text: error.message, button: [`Go back to slide ${slide}`, () => backToSlide(slide)]});
      else if (error.code || (error.status >= 400 && error.status < 500)) {
        if (error.code === 'PART_STARTED') { draft.part = null; loadPlan(); }  // the text stays and can be asked as a new question
        problem({text: error.message});
      } else problem({text: 'Voting did not open. Your text is still here. Try again.'});
    } finally { working = false; button.removeAttribute('aria-disabled'); }
  }
  function goToVote() {
    const poll = openPoll();
    leave(false);
    if (poll) showPoll(poll.poll_id); else setSessionTab('polls');
  }
  async function backToSlide(slide) {
    try { await post(`/api/sessions/${lecture.id}/slide`, {slide}); problem(null); toHeading(); }
    catch (error) { problem({text: error.message}); }
  }
  function problem(what) {
    if (draft) draft.problem = what;
    const box = panel.querySelector('.ck-problem');
    if (!box) return;
    box.replaceChildren();
    if (!what) return;
    box.append(el('p', '', what.text));
    if (what.button) box.append(makeButton('btn btn-quiet', ...what.button));
  }

  /* ---- Drawing ---- */
  function say(...texts) { byId('slide-check-said').replaceChildren(...texts.flatMap(text => [el('span', '', text), ' '])); }

  function drawButton() {
    const slot = document.querySelector('.ls-check');
    if (!slot) return;
    const what = lecture ? offer() : '', label = !what ? '' : what === 'new' ? 'Check this slide' : 'Back to the check';
    const key = JSON.stringify([label, open]);
    if (slot.dataset.key === key) return;
    slot.dataset.key = key;
    if (!label) { slot.replaceChildren(); return; }
    const button = slot.querySelector('button') || slot.appendChild(makeButton('btn', '', press));
    button.textContent = label;
    button.setAttribute('aria-expanded', String(open));
    button.setAttribute('aria-controls', 'slide-check');
  }

  function draw() {
    const before = step, last = drawn, check = newest();
    step = stepNow();
    if (!step && open && state) { open = false; save(); }
    drawButton();
    page.classList.toggle('checking', Boolean(step));
    panel.classList.toggle('hidden', !step);
    if (!step) { if (before) panel.replaceChildren(); drawn = ''; return; }
    const place = JSON.stringify([step, step === 'form' ? draft.slide : check?.poll_id]);
    if (place !== last) {
      const inside = panel.contains(document.activeElement);
      drawn = place;
      changedAt = performance.now();
      panel.dataset.step = step;
      panel.replaceChildren(build(check));
      if (inside) toHeading();
      if (before && ['first', 'second'].includes(step)) say('Voting is open');
      if (before && ['explain', 'result'].includes(step)) say('Voting is closed', ...results(check));
      if (step === 'done') say(DECISIONS[check.decision]);
    }
    const count = panel.querySelector('.ck-count');
    const text = check && `Voting is open · ${check.voted} voted`;
    if (count && count.dataset.text !== text) { count.dataset.text = text; count.textContent = text; }
  }

  function build(check) {
    const root = el(step === 'form' ? 'form' : 'div', 'ck-step'), head = el('div', 'ck-head'), body = el('div', 'ck-body'), foot = el('div', 'ck-foot');
    const slide = step === 'form' || step === 'busy' ? draft.slide : check.slide;
    const title = el('h2', '', (step === 'result' || step === 'done') && check.round === 2 ? `What changed on slide ${slide}` : `Check slide ${slide}`);
    title.id = 'ck-title';
    title.tabIndex = -1;
    const close = makeButton('ck-close', '×', () => leave(true));
    close.setAttribute('aria-label', 'Close');
    head.append(title, close);
    const alert = el('div', 'ck-problem');
    alert.setAttribute('role', 'alert');
    foot.append(alert);
    const main = (label, work, look = 'btn btn-ink') => { const node = makeButton(`${look} btn-lg`, label, work && (() => act(node, work))); foot.append(node); return node; };
    ({
      form() {
        root.noValidate = true;
        root.addEventListener('submit', send);
        root.addEventListener('input', () => { if (draft?.problem) problem(null); });  // it is being corrected
        body.append(el('p', 'ck-lead', 'A short question shows what is unclear.'), planList(), ...fields());
        main('Open voting').type = 'submit';
      },
      busy() {
        body.append(el('p', 'ck-big', 'A vote is already open.'), userText('p', 'ck-question', openPoll().question));
        foot.append(makeButton('btn btn-ink btn-lg', 'Go to the open vote', goToVote));
      },
      first() {
        body.append(el('p', 'ck-big ck-count'), questionOf(check));
        main('Close voting', () => closeFirst(newest()));
      },
      explain() {
        body.append(el('p', 'ck-big', 'Explain again, then open a second vote.'), ...facts(results(check)), questionOf(check),
          el('p', 'sc-hint', 'The projector shows the slide again. The answer stays hidden.'));
        main('Vote again', () => again(check));
        main('Finish without a second vote', () => closeAll(check), 'btn btn-quiet');
      },
      second() {
        body.append(el('p', 'ck-big ck-count'), questionOf(check));
        main('Close voting', () => closeAll(check));
      },
      result() {
        body.append(...change(check), questionOf(check));
        main('Clear now', () => decide(check, 'clear'));
        main('Bring back next class', () => decide(check, 'next'), 'btn btn-quiet');
      },
      done() {
        const text = el('p', `ck-big ck-decided ck-${check.decision}`);
        text.append('✓ ', el('span', '', DECISIONS[check.decision]));
        body.append(text, ...change(check));
        foot.append(makeButton('btn btn-ink btn-lg', 'Close', () => leave(true)));
      }
    })[step]();
    root.append(head, body, foot);
    return root;
  }
  const questionOf = check => userText('p', 'ck-question', state.polls.find(poll => poll.poll_id === check.poll_id)?.question || check.question || '');
  const facts = texts => texts.map(text => el('p', 'ck-fact', text));

  function planList() {
    const box = el('div', 'ck-plan');
    if (!plan.length) return box;
    const list = el('ul');
    plan.forEach(part => {
      const row = el('li'), button = makeButton('ck-planned', '', () => {
        if (!untouched() && draft.part !== part.id && !confirm('Replace what you wrote with this question?')) return;
        Object.assign(draft, {question: part.title, options: [...part.options], correct: part.correct_option, part: part.id, problem: null});
        save();
        panel.replaceChildren(build());
        (draft.correct === null ? panel.querySelector('input[type="radio"]') : panel.querySelector('[type="submit"]')).focus();
      });
      button.setAttribute('aria-pressed', String(draft?.part === part.id));
      button.append(userText('span', '', part.title));
      row.append(button);
      list.append(row);
    });
    const title = el('h3', '', 'Use a question from the plan');
    title.id = 'ck-plan-title';
    list.setAttribute('aria-labelledby', title.id);
    box.append(title, list);
    return box;
  }

  function fields() {
    const label = el('label', 'field-label', 'The question'), question = el('textarea', 'field-control');
    label.htmlFor = 'ck-question';
    Object.assign(question, {id: 'ck-question', rows: 2, maxLength: 300, dir: 'auto', value: draft.question});
    question.addEventListener('input', () => { draft.question = question.value; save(); });
    const set = el('fieldset', 'ck-answers');
    set.append(el('legend', 'field-label', 'Mark the correct answer'));
    const add = makeButton('link-btn', 'Add an answer', () => {
      draft.options.push('');
      add.before(row('', draft.options.length - 1));
      add.classList.toggle('hidden', draft.options.length >= MOST_ANSWERS);
      set.querySelector(`[data-answer="${draft.options.length - 1}"]`).focus();
    });
    const row = (text, index) => {
      const line = el('div', 'ck-answer'), mark = el('label', 'ck-mark'), radio = el('input'), input = el('input', 'field-control');
      Object.assign(radio, {type: 'radio', name: 'ck-correct', checked: draft.correct === index});
      radio.setAttribute('aria-label', `Answer ${index + 1} is correct`);
      radio.addEventListener('change', () => { draft.correct = index; save(); });
      Object.assign(input, {type: 'text', maxLength: 100, dir: 'auto', value: text, placeholder: `Answer ${index + 1}`, autocomplete: 'off'});
      input.setAttribute('aria-label', `Answer ${index + 1}`);
      input.dataset.answer = index;
      input.addEventListener('input', () => { draft.options[index] = input.value; save(); });
      mark.append(radio);
      line.append(mark, input);
      return line;
    };
    set.append(...draft.options.map(row), add);
    add.classList.toggle('hidden', draft.options.length >= MOST_ANSWERS);
    return [label, question, set];
  }

  /* ---- The result in words. The lost and the voters are two groups, so they are never one number. ---- */
  const DECISIONS = {clear: 'Marked as clear', next: 'Added to next class'};
  const lostText = check => (check.lost ? `Lost when you asked: ${check.lost}` : 'Lost when you asked: fewer than 3');
  function results(check) {
    if (check.both) return [`Correct in both votes compared: first ${check.both.before_correct} of ${check.both.students}, now ${check.both.after_correct} of ${check.both.students}`];
    const first = check.first ? [`Correct in the first vote: ${check.first.correct} of ${check.first.voters}`] : [];
    return check.round === 2 || !check.first ? ['Too few to compare', ...first] : first;
  }
  function change(check) {
    const nodes = [];
    if (check.both) {
      const {students, before_correct, after_correct} = check.both, bars = el('div', 'ck-bars');
      bars.setAttribute('aria-hidden', 'true');  // the sentence below says the same
      [['First vote', before_correct], ['Second vote', after_correct]].forEach(([name, count], index) => {
        const {track} = resultBar(count, students, index ? 'pv-second' : 'pv-first');
        bars.append(el('span', '', name), track, numberText('b', '', `${count}/${students}`));
      });
      nodes.push(bars);
    }
    return [...nodes, ...facts(results(check)), el('p', 'ck-lost', lostText(check))];
  }
  // For the slide map after class and for the suggestions of the next class.
  const story = check => [lostText(check), ...results(check), DECISIONS[check.decision] || 'Not decided yet'];

  return {story};
})();
