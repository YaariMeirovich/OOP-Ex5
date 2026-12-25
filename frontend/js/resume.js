/* Where a student continues: on the course page, and at the top of the lecture itself (backend/learning/resume.py).
   "Opened" is a fact about the screen, so the page never says that a slide was read or understood. */
window.SCResume = (() => {
  const el = makeNode, WAIT = 1500;
  let lecture = null;  // {id, live, visit, opened: Set, unsent: Set, last, count, furthest, hidden}
  let timer = null;
  const button = (look, label, key, onClick) => { const node = makeButton(look, label, onClick); node.dataset.key = key; return node; };

  /* ---- Links to the exact place ---- */
  async function openAnswer(sessionId, answer) {
    if (currentSessionId !== sessionId) await openLecture(sessionId);
    setSessionTab('forum');
    if (answer.slide) SCLive.show(answer.slide);
    showQuestion(answer.post_id);
  }
  async function openSlide(sessionId, slide) {
    // The slide area is empty until the first state arrives. The bar "Return to live" stands above the slide.
    const bring = () => {
      const stage = byId('live-stage');
      bringIntoView(() => byId('live-return') || stage);
      stage.tabIndex = -1;
      stage.focus({preventScroll: true});
    };
    if (currentSessionId !== sessionId) {
      await openLecture(sessionId);
      document.addEventListener('sc:view', bring, {once: true});
      SCLive.show(slide);
    } else { SCLive.show(slide); bring(); }
  }
  async function openSummary(sessionId) {
    if (currentSessionId !== sessionId) await openLecture(sessionId);
    setSessionTab('summary');
    bringIntoView(() => document.querySelector('.session-tabs'));
  }
  const guard = work => async () => { try { await work(); } catch (error) { showToast(error.message, true); } };

  /* What is new, as a list of links. The same list on the course page and in the lecture. */
  function news(sessionId, item) {
    const rows = item.answers.map(answer => {
      const row = button('rs-link', null, `answer${answer.post_id}`, guard(() => openAnswer(sessionId, answer)));
      row.append(el('span', 'rs-kind', answer.mine ? 'Your question was answered' : 'Answered question'), userText('span', 'rs-text', answer.text));
      return row;
    });
    const more = item.answers_total - item.answers.length;
    if (more > 0) rows.push(button('rs-link', more === 1 ? '1 more answer' : `${more} more answers`, 'more-answers',
      guard(async () => { if (currentSessionId !== sessionId) await openLecture(sessionId); setSessionTab('forum'); bringIntoView(() => document.querySelector('.session-tabs')); })));
    if (item.summary) rows.push(button('rs-link', 'The summary is ready', 'summary', guard(() => openSummary(sessionId))));
    if (item.practice) rows.push(button('rs-link', item.practice === 1 ? 'Practice: 1 question left' : `Practice: ${item.practice} questions left`, 'practice',
      () => announcePage('sc:open-practice', {pollId: item.practice_question})));
    if (!rows.length) return [];
    const list = el('ul', 'rs-news');
    rows.forEach(row => { const line = el('li'); line.append(row); list.append(line); });
    return [list];
  }

  /* ---- On the course page ---- */
  function courseSection(items, reload) {
    if (!items.length) return [];
    const list = el('ul', 'rs-list');
    items.forEach(item => {
      const row = el('li'), text = el('div', 'rs-what'), actions = el('div', 'rs-actions');
      text.append(item.title && item.title !== `Lecture #${item.session_id}` ? userText('strong', '', item.title) : el('strong', '', `Lecture #${item.session_id}`));
      const state = item.absent && !item.started ? 'You were not checked in'
        : item.next_slide ? `You opened ${item.opened} of ${item.slides} slides` : 'New since your last visit';
      text.append(el('span', 'rs-state', state));
      if (item.next_slide) actions.append(button('btn btn-ink', item.skipped ? `Open slide ${item.next_slide}` : item.started ? `Continue from slide ${item.next_slide}` : 'Start from slide 1', `go${item.session_id}`,
        guard(() => openSlide(item.session_id, item.next_slide))));
      else if (item.absent && !item.started) actions.append(button('btn btn-ink', 'Open the lecture', `go${item.session_id}`, guard(() => openLecture(item.session_id))));
      const done = button('sc-text-btn', 'Nothing more to do here', `done${item.session_id}`, guard(async () => {
        done.disabled = true;
        await api(`/api/sessions/${item.session_id}/visit`, {method: 'PUT', json: {slides: [], finished: true}});
        await reload();
        focusIfLost(document.querySelector('#course-next h2'));
      }));
      actions.append(done);
      row.append(text, actions, ...news(item.session_id, item));
      list.append(row);
    });
    return [el('h3', '', 'Where to continue'), list];
  }

  /* ---- In the lecture ---- */
  const root = () => byId('lecture-resume');
  function report(finished = false) {
    clearTimeout(timer);
    timer = null;
    const mine = lecture;
    if (!mine || mine.sending) return;
    const slides = [...mine.unsent];
    mine.unsent.clear();
    mine.sending = true;
    // keepalive: the last slide is also saved when the page closes.
    fetch(`/api/sessions/${mine.id}/visit`, {method: 'PUT', keepalive: true, cache: 'no-store', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({slides, finished, summary_shown: Boolean(mine.visit?.summary)})})
      .then(answer => { if (!answer.ok) throw new Error(String(answer.status)); return answer.json(); })
      .then(visit => {
        visit.opened.forEach(slide => mine.opened.add(slide));
        // What was new when this visit began stays in sight, and what came since is added.
        mine.visit = {...visit, summary: visit.summary || Boolean(mine.visit?.summary), returned: visit.returned || Boolean(mine.visit?.returned)};
      })
      .catch(() => slides.forEach(slide => mine.unsent.add(slide)))
      .finally(() => {
        mine.sending = false;
        if (mine !== lecture) return;
        if (mine.unsent.size && !timer) timer = setTimeout(report, 5000 + Math.random() * 5000);
        draw();
      });
  }
  document.addEventListener('sc:lecture', ({detail}) => {
    clearTimeout(timer);
    lecture = detail.role === 'student' ? {id: detail.sessionId, live: detail.isActive, opened: new Set(), unsent: new Set(), count: 0, furthest: 0} : null;
    root().className = 'hidden';
    if (lecture) report();
  });
  document.addEventListener('sc:view', ({detail}) => {
    if (!lecture || !detail.slide) return;
    if (!lecture.opened.has(detail.slide)) { lecture.opened.add(detail.slide); lecture.unsent.add(detail.slide); }
    // Every phone changes the slide at the same moment, so they do not all write at the same moment.
    if (lecture.unsent.size && !timer) timer = setTimeout(report, WAIT + (lecture.live ? Math.random() * 6000 : 0));
    draw();
  });
  document.addEventListener('sc:state', ({detail: {state}}) => {
    if (!lecture || state.session_id !== lecture.id) return;
    Object.assign(lecture, {live: state.is_active, count: state.slide_count, slide: state.slide,
      // After class: the slides the class got to, or all of them if nobody moved the slides.
      furthest: state.is_active ? Math.max(state.max_slide || 0, state.slide) : state.max_slide > 1 ? Math.min(state.max_slide, state.slide_count) : state.slide_count});
    draw();
  });
  const leaving = () => { if (lecture?.visit) report(); };
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') leaving(); });
  document.addEventListener('sc:leave', () => { leaving(); clearTimeout(timer); lecture = null; root().className = 'hidden'; });

  /* 1, 2, 3, 7 becomes "1–3, 7" */
  function ranges(slides) {
    const found = [];
    slides.forEach(slide => { const last = found.at(-1); if (last && slide === last[1] + 1) last[1] = slide; else found.push([slide, slide]); });
    return found.map(([from, to]) => (from === to ? from : `${from}–${to}`)).join(', ');
  }
  function draw() {
    if (!lecture?.visit || !lecture.count) return;
    const {visit, live} = lecture, nodes = [];
    // During class the check-in and the task come first; after it, the place to continue does.
    const below = byId(live ? 'my-attendance' : 'class-run');
    if (root().nextElementSibling !== below) below.before(root());
    const left = Array.from({length: lecture.furthest}, (_, index) => index + 1).filter(slide => !lecture.opened.has(slide) && !(live && slide === lecture.slide));
    const line = el('div', 'rs-line'), text = el('div', 'rs-what');
    const next = left[0];
    if (left.length && !lecture.hidden && !visit.finished) {
      if (live) text.append(el('strong', '', left.length === 1 ? 'You missed 1 slide' : `You missed ${left.length} slides`), el('span', 'rs-state rs-numbers', left.length === 1 ? `Slide ${left[0]}` : `Slides ${ranges(left)}`));
      else text.append(el('strong', '', `You opened ${lecture.furthest - left.length} of ${lecture.furthest} slides`));
      const go = button('btn btn-quiet', live ? `Look at slide ${next}` : next < Math.max(...lecture.opened) ? `Open slide ${next}` : `Continue from slide ${next}`, 'go', () => openSlide(lecture.id, next));
      const actions = el('div', 'rs-actions');
      actions.append(go, button('sc-text-btn', 'Hide', 'hide', () => { lecture.hidden = true; draw(); }));
      line.append(text, actions);
      nodes.push(line);
    }
    const list = live ? [] : news(lecture.id, {...visit, practice: visit.practice});
    if (list.length) nodes.push(el('h2', 'rs-title', visit.returned ? 'New since your last visit' : 'From this lecture'), ...list);
    const key = root().contains(document.activeElement) && document.activeElement.dataset.key;
    root().className = nodes.length ? 'rs' : 'hidden';
    root().replaceChildren(...nodes);
    if (key) root().querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({preventScroll: true});
  }
  return {courseSection};
})();
