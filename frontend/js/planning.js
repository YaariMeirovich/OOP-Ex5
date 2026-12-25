/* The learning loop around a class: the student's next steps, class preparation and the lecturer's next-class plan.
   Text of students and lecturers is only ever set with textContent. */
(function () {
  const PRACTICE_TITLE = 'Practice questions', PREP_TITLE = 'Prepare for the next class';
  const REVISIT = /^\d+ (slide|topic)s? to revisit$/;
  const STEPS_SHOWN = 3, SUGGESTIONS_SHOWN = 3;
  const STEP_NAMES = {live: 'Live now', revision: 'Revise', overdue: 'Late', prep: 'Prepare', due: 'Homework',
    confirm: 'Answered', waiting: 'Waiting', missed: 'Try again', practice: 'Practice'};
  const STATUS_NAMES = {unanswered: 'Unanswered', promised: 'Answer still coming', unclear: 'Still unclear', not_confirmed: 'Not confirmed', got_it: 'Clear to the student'};

  // What is on the page now. Reset when the course changes.
  let course = null;     // {courseId, role}
  let data = null;       // last answer of my-steps or next-class
  let showAll = false, moreEvidence = false;
  let prepForm = null;   // {goal, resource_url, topics:[4 texts], locked} while the lecturer writes
  let editing = null;    // id of the plan topic being renamed
  let answer = null;     // {prepId, needs:Set, open} the student's choice before sending
  let lecture = null;    // {sessionId, plan, prep} in the live lecture
  let held = [];         // the lectures of the course, oldest first

  /* ---- Small DOM helpers ---- */
  const el = makeNode;
  const isDefault = text => /^(Lecture #|Slide )\d+$/.test(text) || text === PRACTICE_TITLE || text === PREP_TITLE || REVISIT.test(text);
  /* "Slide 3: What if the stack is empty?" is half ours: only "Slide 3:" is translated. It is always stored in English,
     so students and lecturers in both languages read the same topic. */
  const SLIDE_TOPIC = /^(Slide \d+(?::| of)) (.+)$/s;
  function title(tag, className, text) {
    const slide = SLIDE_TOPIC.exec(text);
    if (!slide) return (isDefault(text) ? el : userText)(tag, className, text);
    const node = el(tag, className);
    node.append(el('span', '', slide[1]), ' ', title('bdi', '', slide[2]));
    return node;
  }
  // The same label inside a text field, and back.
  function shownLabel(text) {
    const slide = SLIDE_TOPIC.exec(text);
    if (slide) return `${SC_I18N.t(slide[1])} ${shownLabel(slide[2])}`;
    return isDefault(text) ? SC_I18N.t(text) : text;
  }
  function storedLabel(text) {
    const slide = /^שקופית (\d+)(:| מתוך) (.+)$/s.exec(text.trim());
    if (slide) return `Slide ${slide[1]}${slide[2] === ':' ? ':' : ' of'} ${slide[3].replace(/^הרצאה #?(\d+)$/, 'Lecture #$1')}`;
    return text.trim();
  }
  function button(className, text, key, onClick) {
    const node = el('button', className, text);
    node.type = 'button'; node.dataset.key = key;  // the key brings focus back after drawing again
    node.addEventListener('click', onClick);
    return node;
  }
  /* Runs a change once, with the button disabled, and shows the server's reason when it fails. */
  async function run(node, work) {
    if (node.disabled) return;
    node.disabled = true;
    try { await work(); }
    catch (error) { if (currentUser) showToast(error.message, true); }
    finally { node.disabled = false; }
  }
  function redraw(root, build) {
    const key = root.contains(document.activeElement) && document.activeElement.dataset.key;
    root.replaceChildren(...build());
    if (key) (root.querySelector(`[data-key="${CSS.escape(key)}"]`) || root.querySelector('h2, summary') || root.querySelector('button'))?.focus({preventScroll: true});
  }
  function heading(text) { const node = el('h2', '', text); node.tabIndex = -1; return node; }
  function link(url) {
    const node = el('a', 'pl-link', 'Open the material');
    node.href = url; node.target = '_blank'; node.rel = 'noopener noreferrer';
    return node;
  }
  const coursePath = name => `/api/courses/${encodeURIComponent(course.courseId)}/${name}`;

  /* ---- Course page ---- */
  async function load() {
    if (!course) return;
    const asked = course;
    try {
      const fresh = await api(coursePath(course.role === 'lecturer' ? 'next-class' : 'my-steps'));
      if (asked !== course) return;
      const changed = JSON.stringify(fresh) !== JSON.stringify(data);
      data = fresh;
      if (changed && !typing()) draw();
    } catch (error) {
      if (asked !== course || data) return;  // keep what is on the page during a short network problem
      byId('course-next').replaceChildren(el('p', 'pl-empty', 'This part could not load. It tries again by itself.'));
      byId('course-next').classList.remove('hidden');
    }
  }
  // Never replace a field while somebody writes in it.
  function typing() {
    const active = document.activeElement;
    return Boolean(prepForm || editing || SCRun.editing || SCPromises.writing || (byId('course-next').contains(active) && active.matches('input[type="text"]') && active.value));
  }
  function draw() {
    if (!course || !data) return;  // the page was left while a request was running
    const root = byId('course-next');
    root.className = course.role === 'lecturer' ? 'panel pl-class' : 'pl-steps';
    redraw(root, course.role === 'lecturer' ? lecturerCard : studentCard);
    showMainCourseAction();
    markLectures();
  }

  /* ---- Student: next steps ---- */
  // "3 slides to revisit" says more than "Practice questions" and takes its place. During a live lecture the class comes first.
  let revisit = null;  // the words of this row on the page now
  const revisitWords = () => (course ? [SCAgain.step(course.courseId), SCAgain.planned(course.courseId)].join('|') : '');
  function withRevisit(steps) {
    const text = steps.some(step => step.kind === 'live') ? null : SCAgain.step(course.courseId);
    revisit = revisitWords();
    if (!text) return steps;
    const row = {kind: 'practice', title: text, detail: SCAgain.planned(course.courseId) || 'Worth another look', target_type: 'again', target_id: 'again'};
    const at = steps.findIndex(step => step.kind === 'practice'), last = steps.findIndex(step => step.kind === 'waiting');
    const place = at >= 0 ? at : last >= 0 ? last : steps.length;
    return [...steps.slice(0, place), row, ...steps.slice(at >= 0 ? place + 1 : place)];
  }
  function studentCard() {
    const {prep} = data, steps = withRevisit(data.steps);
    const nodes = [heading('Your next steps')];
    if (!steps.length && !prep && !data.promises.length && !data.resume.length) {
      nodes.push(el('p', 'pl-empty', 'Nothing to do. Your next class will appear here.'));
      return [...nodes, ...explainedList()];
    }
    // The preparation and the slides to revisit always stay in sight, also when more urgent steps fill the first places.
    const visible = steps.filter((step, index) => showAll || index < STEPS_SHOWN || step.kind === 'prep' || step.target_type === 'again');
    if (steps.length) {
      const list = el('ol', 'pl-list');
      visible.forEach(step => { const row = el('li'); row.append(step.kind === 'prep' ? prepBox(prep) : stepRow(step)); list.append(row); });
      nodes.push(list);
    } else nodes.push(el('p', 'pl-empty', 'Nothing else to do.'));
    if (visible.length < steps.length || showAll) nodes.push(button('sc-text-btn', showAll ? 'Show fewer' : `Show all ${steps.length} steps`, 'all', () => { showAll = !showAll; draw(); }));
    if (prep && prep.my_needs) nodes.push(prepBox(prep));
    return [...nodes, ...SCResume.courseSection(data.resume, reloadCourse), ...promisedList(), ...explainedList()];
  }
  // After a change nothing is being written any more, so the page is always drawn.
  const reloadCourse = async onlyDraw => { if (onlyDraw !== true) await load(); draw(); };
  function promisedList() {
    // An answer that is already shown above, as a next step or under "Where to continue", is not said twice.
    const shown = new Set([...data.steps.map(step => step.post_id), ...data.resume.flatMap(item => item.answers.map(row => row.post_id))].filter(Boolean));
    const open = data.promises.filter(item => item.status === 'open'), closed = data.promises.filter(item => item.status !== 'open' && !shown.has(item.post_id));
    const part = (text, items) => items.length ? [el('h3', '', text), SCPromises.list(items, false, reloadCourse)] : [];
    return [...part('Still to come from your lecturer', open), ...part('Answers that arrived', closed)];
  }
  // The answer to "I need help": the topic came back in class.
  function explainedList() {
    if (!data.explained.length) return [];
    const list = el('ul', 'pl-explained');
    data.explained.forEach(({topic, session_id, lecture_title}, index) => {
      const row = el('li'), text = el('span', 'pl-step-text'), open = button('sc-text-btn', 'Open the lecture', `explained${index}`, () => run(open, () => openLecture(session_id)));
      text.append(title('strong', '', topic), el('small', '', `Explained in ${lecture_title}`));
      row.append(text, open);
      list.append(row);
    });
    return [el('h3', '', 'Topics your class came back to'), list];
  }
  function stepRow(step) {
    const row = button(`pl-step pl-${step.kind}`, null, `${step.kind}${step.target_id}`, () => run(row, () => openStep(step)));
    const text = el('span', 'pl-step-text');
    text.append(title('strong', '', step.title), el('small', '', step.detail));
    row.append(el('span', 'pl-kind', STEP_NAMES[step.kind]), text, el('span', 'lecture-chevron', '›'));
    row.lastChild.setAttribute('aria-hidden', 'true');
    return row;
  }
  async function openStep(step) {
    if (step.target_type === 'assignment') return openAssignmentView(step.target_id, step.title);
    if (step.target_type === 'practice') return announcePage('sc:open-practice');  // study.js shows it
    if (step.target_type === 'again') return announcePage('sc:open-again');
    // The slide it comes from, with a way back to this question.
    if (step.target_type === 'practice_question') return announcePage('sc:open-source', {pollId: step.poll_id, sessionId: step.session_id, slide: step.slide});
    await openLecture(step.target_id);
    if (step.target_type === 'question') {
      setSessionTab('forum');
      if (step.slide) SCLive.show(step.slide);
      showQuestion(step.post_id);
    }
  }

  function prepBox(prep) {
    if (!answer || answer.prepId !== prep.id) answer = {prepId: prep.id, needs: new Set(prep.my_needs || []), open: false};
    const box = el('div', 'pl-prep');
    const head = el('div', 'pl-prep-head');
    head.append(el('span', 'pl-kind', STEP_NAMES.prep), title('strong', '', prep.goal || PREP_TITLE));
    box.append(head);
    if (prep.resource_url) box.append(link(prep.resource_url));
    if (prep.my_needs && !answer.open) {
      const done = el('p', 'pl-done', prep.my_needs.length ? 'You asked for help with:' : 'You said you are ready.');
      box.append(done);
      if (prep.my_needs.length) {
        const chosen = el('ul', 'pl-chosen');
        prep.my_needs.forEach(index => chosen.append(title('li', '', prep.topics[index])));
        box.append(chosen);
      }
      if (prep.topics.length) box.append(button('sc-text-btn', 'Change my answer', 'change', () => { answer.open = true; draw(); }));
      return box;
    }
    const send = button('btn btn-marker', '', 'send', () => run(send, async () => {
      try { await api(coursePath('prep/answer'), {method: 'POST', json: {prep_id: prep.id, needs: [...answer.needs]}}); }
      catch (error) { if (error.code === 'PREP_CLOSED') await load(); throw error; }
      answer = null;
      showToast('✓ Sent');
      await load();
    }));
    const label = () => { send.textContent = !answer.needs.size ? "I'm ready" : 'Send: I need help'; };
    if (prep.topics.length) {
      const group = el('fieldset', 'pl-topics');
      group.append(el('legend', '', 'Do you need help with any of these?'));
      prep.topics.forEach((topic, index) => {
        const row = el('label', 'pl-check'), box = el('input');
        box.type = 'checkbox'; box.checked = answer.needs.has(index); box.dataset.key = `topic${index}`;
        box.addEventListener('change', () => { answer.needs[box.checked ? 'add' : 'delete'](index); label(); });
        row.append(box, title('span', '', topic));
        group.append(row);
      });
      box.append(group);
    }
    label();
    box.append(send, el('small', 'pl-note', 'Your lecturer sees only how many students need help. Names are not shown.'));
    return box;
  }

  /* Small marks on the lecture history: checked in, my notes, my practice. */
  function markLectures() {
    if (!data || !data.lectures) return;
    document.querySelectorAll('#past-sessions-list .lecture-row').forEach(row => {
      const mine = data.lectures[row.dataset.sessionId];
      const marks = [];
      if (mine && mine.checked_in) marks.push('Checked in');
      if (mine && mine.exception && mine.exception.status === 'accepted') marks.push({home: 'From home', late: 'Arrived late', no_phone: 'No working phone'}[mine.exception.kind]);
      if (mine && mine.notes) marks.push(mine.notes === 1 ? '1 note' : `${mine.notes} notes`);
      if (mine && mine.practice_total) marks.push(`${mine.practice_done} of ${mine.practice_total} solved`);
      let node = row.querySelector('.pl-marks');
      if (!marks.length) return void (node && node.remove());
      if (!node) { node = el('small', 'pl-marks'); row.querySelector('.lecture-tile-text').append(node); }
      if (node.dataset.text !== marks.join()) { node.dataset.text = marks.join(); node.textContent = marks.join(' · '); }
    });
  }

  /* ---- Lecturer: next class ---- */
  function lecturerCard() {
    const head = el('div', 'pl-head');
    head.append(heading('Next class'));
    const wanted = data.suggestions.filter(item => item.evidence?.asked).length;
    if (wanted) {  // the topics are further down, so the page says at the top that students wait for an answer
      const note = el('p', 'pl-asked');
      const only = wanted === 1 && data.suggestions.find(item => item.evidence?.asked);
      if (only) note.append(userText('strong', '', shownLabel(only.label)), ' ', el('span', '', `${only.evidence.asked} students asked to go over it again`), ' ');
      else note.append(el('span', '', `Students asked to go over ${wanted} topics again`), ' ');
      note.append(
        button('btn btn-quiet btn-sm', 'See the topics', 'asked', () => {
          const first = byId('course-next').querySelector('.pl-suggestions .btn');
          first.focus({preventScroll: true});
          bringIntoView(() => first.closest('.pl-suggestions'));
        }));
      head.append(note);
    }
    const line = planLine();
    const partTitle = text => { const title = el('h3', '', text); title.setAttribute('aria-level', '2'); return title; };  // also alone on the page, right under the name of the course
    const columns = el('div', 'pl-columns'), prep = el('section'), plan = el('section');
    prep.append(partTitle('Students prepare'), ...(prepForm ? [prepEditor()] : prepSummary(data.prep)));
    plan.append(partTitle('Topics to go back to'), ...planList());
    columns.append(plan, prep);
    const owed = el('section', 'po-owed');
    owed.append(partTitle('Follow-up questions'), data.promises.length ? SCPromises.list(data.promises, true, reloadCourse)
      : el('p', 'pl-empty', 'Save questions from class here and come back to them later.'),
      SCPromises.aloudForm(course.courseId, load));
    const parts = SCRun.courseSection(data.parts, course.courseId, reloadCourse);
    return data.promises.length ? [head, owed, parts, ...line, columns] : [head, parts, ...line, columns, owed];  // somebody waits for these
  }
  // The topics of the plan along the semester. A topic the lecturer only wrote down has no lecture to start from yet.
  function planLine() {
    const known = data.plan.filter(item => item.session_id || item.returned_in), waiting = known.filter(item => !item.done);
    // At most 6 lanes: the newest open topics, then the ones covered last. The list below has them all.
    const drawn = [...waiting.slice(-6), ...known.filter(item => item.done)].slice(0, 6);
    const topics = drawn.map(item => ({
      label: title('strong', '', item.label), from: item.session_id || item.returned_in, back: item.returned_in, done: item.done}));
    if (!topics.length || !held.length) return [];
    const box = el('div', 'sm-scroll');
    box.tabIndex = 0;
    box.setAttribute('role', 'region');
    box.setAttribute('aria-label', 'Hard topics along the semester');
    box.append(semesterLine({lectures: held, topics, open: session => openSessionView(session.id, session.is_active)}));
    requestAnimationFrame(() => { box.scrollLeft = (document.documentElement.dir === 'rtl' ? -1 : 1) * box.scrollWidth; });  // the next class is the end that matters
    if (drawn.length === known.length) return [box];
    return [box, el('p', 'pl-note', 'Only the latest topics are drawn here. The whole plan is below.')];
  }
  const planTopics = () => data.plan.filter(item => !item.done).slice(0, 4).map(item => item.label);
  const shortTopic = text => text.length > 120 ? `${text.slice(0, 119).replace(/\s+\S*$/, '')}…` : text;  // the longest topic of a preparation
  function openPrepForm(topics) {
    const prep = data.prep || {goal: '', resource_url: '', topics: []};
    const {goal, resource_url} = prepForm || prep;  // what is already typed stays
    const texts = topics || prep.topics.map(topic => topic.text);
    prepForm = {goal, resource_url: resource_url || '', topics: [0, 1, 2, 3].map(i => shortTopic(shownLabel(texts[i] || ''))),
      locked: Boolean(prep.topics_locked)};
    draw();
    byId('pl-goal').focus();
  }
  function prepSummary(prep) {
    if (!prep) return [
      el('p', 'pl-empty', currentUser.public ? 'Share a goal or up to 4 topics. Students say what they need help with before class.'
        : 'Share a goal, a link or up to 4 topics. Students say what they need help with before class.'),
      button('btn btn-marker', 'Prepare the class', 'prep', () => openPrepForm(planTopics()))];
    const nodes = [];
    if (prep.goal) nodes.push(userText('p', 'pl-goal', prep.goal));
    if (prep.resource_url) nodes.push(link(prep.resource_url));
    nodes.push(...prepTotals(prep));
    const actions = el('div', 'pl-actions');
    const close = button('sc-text-btn', 'Close preparation', 'close-prep', () => {
      if (!confirm('Close this preparation? Students will no longer see it.')) return;
      run(close, async () => { await api(coursePath('prep'), {method: 'DELETE'}); await load(); });
    });
    actions.append(button('btn btn-quiet btn-sm row-edit', 'Edit', 'prep', () => openPrepForm()), close);
    nodes.push(actions);
    return nodes;
  }
  function answeredText(prep) {
    if (prep.few) return 'Fewer than 3 students answered. Numbers appear from 3 answers.';
    return prep.answered === 0 ? 'No answers yet' : `${prep.answered} students answered`;
  }
  function prepTotals(prep) {
    const nodes = [];
    if (prep.topics.length) {
      const list = el('ul', 'pl-totals');
      prep.topics.forEach(topic => {
        const row = el('li');
        row.append(title('span', '', topic.text));
        if (topic.needs !== null) {
          row.append(el('strong', '', `${topic.needs} of ${prep.answered} need help`));
          row.style.setProperty('--share', `${100 * topic.needs / prep.answered}%`);
        }
        list.append(row);
      });
      nodes.push(list);
    }
    nodes.push(el('p', 'pl-note', answeredText(prep)));
    return nodes;
  }
  function field(id, labelText, value, maxLength, onInput) {
    const label = el('label', 'field-label', labelText), input = el('input', 'field-control');
    label.htmlFor = input.id = input.dataset.key = id;
    input.type = 'text'; input.value = value; input.maxLength = maxLength; input.dir = 'auto';
    input.addEventListener('input', () => onInput(input.value));
    return [label, input];
  }
  function prepEditor() {
    const form = el('form', 'pl-form');
    form.append(...field('pl-goal', 'Goal for the class', prepForm.goal, 300, v => { prepForm.goal = v; }));
    if (!currentUser.public) {
      form.append(...field('pl-link', 'Link to read or watch (optional)', prepForm.resource_url, 500, v => { prepForm.resource_url = v; }));
      Object.assign(form.lastChild, {dir: 'ltr', placeholder: 'https://', inputMode: 'url'});
    }
    const topics = el('fieldset', 'pl-topic-fields');
    topics.append(el('legend', 'field-label', 'Topics to ask about (optional)'));
    prepForm.topics.forEach((topic, index) => {
      const [, input] = field(`pl-topic${index}`, '', topic, 120, v => { prepForm.topics[index] = v; });
      input.setAttribute('aria-label', `Topic ${index + 1}`);
      input.disabled = prepForm.locked;
      topics.append(input);
    });
    if (prepForm.locked) topics.append(el('p', 'pl-note', 'Students already answered, so the topics stay as they are.'));
    const error = el('p', 'pl-error'); error.setAttribute('role', 'alert');
    const save = el('button', 'btn btn-marker', data.prep ? 'Save' : 'Share with students'); save.type = 'submit';
    const actions = el('div', 'pl-actions');
    actions.append(save, button('sc-text-btn', 'Cancel', 'cancel', () => { prepForm = null; draw(); }));
    form.append(topics, error, actions);
    form.addEventListener('submit', event => {
      event.preventDefault();
      error.textContent = '';
      run(save, async () => {
        const topicTexts = prepForm.topics.map(storedLabel).filter(Boolean);
        try { await api(coursePath('prep'), {method: 'PUT', json: {goal: prepForm.goal, resource_url: prepForm.resource_url, topics: topicTexts}}); }
        catch (problem) {
          error.textContent = problem.message;
          if (problem.code !== 'PREP_ANSWERED') return;
          // Somebody answered while the form was open: show the shared topics again and lock them.
          const saved = {goal: prepForm.goal, resource_url: prepForm.resource_url};
          prepForm = null; await load(); openPrepForm(); Object.assign(prepForm, saved); draw();
          return showToast(problem.message, true);
        }
        prepForm = null;
        await load(); draw();
      });
    });
    return form;
  }

  // Sent on purpose after class, from 3 students up. A row that is named after a question says that the whole slide is meant.
  function askedText({type, asked}) {
    if (!asked) return '';
    return type === 'poll' || type === 'practice' ? `${asked} students asked to go over the slide again` : `${asked} students asked to go over it again`;
  }
  /* Every number with its base. Kinds of evidence are not mixed into one score. */
  function evidenceText(evidence) {
    if (!evidence) return '';
    const asked = askedText(evidence);
    if (evidence.few) return asked || 'Fewer than 3 students, so numbers are hidden';
    const parts = asked ? [asked] : [];
    if (evidence.type === 'question') {
      parts.push(STATUS_NAMES[evidence.status]);
      if (evidence.me_too) parts.push(evidence.me_too === 1 ? '1 more student asked this' : `${evidence.me_too} more students asked this`);
    }
    if (evidence.type === 'poll') {
      parts.push(`${evidence.correct} of ${evidence.voters} correct in class`);
      if (evidence.both && !evidence.both.few) parts.push(`${evidence.both.voters} voted twice: ${evidence.both.before} correct, then ${evidence.both.after}`);
    }
    if (evidence.type === 'lost') parts.push(`At the peak, ${evidence.peak} students were lost`);
    if (evidence.check) parts.push(...SCCheck.story(evidence.check, evidence.type === 'lost'));
    if (evidence.type === 'prep') parts.push(`${evidence.needs} of ${evidence.answered} need help`);
    if (evidence.type === 'practice') parts.push(`${evidence.correct} of ${evidence.students} correct on the first try`);
    return parts.join(' · ');
  }
  // Why the topic came into the plan, above the new result. Kinds of evidence keep their own words.
  function beforeText(evidence) {
    if (!evidence) return '';
    if (evidence.type === 'asked') return evidenceText(evidence);
    if (evidence.few) return 'fewer than 3 students';
    if (evidence.type === 'question') return evidence.me_too ? `${evidence.me_too + 1} students asked this` : 'a student asked this';
    if (evidence.type === 'lost') return `${evidence.peak} students lost at the peak`;
    if (evidence.type === 'poll') return `${evidence.correct} of ${evidence.voters} correct in class`;
    return evidenceText(evidence);
  }
  const KIND_NAMES = {question: 'Question', poll: 'Concept question', lost: 'Lost students', asked: 'Requests from students', prep: 'Preparation', practice: 'Practice', own: 'My topic'};
  function topicText(item) {
    const text = el('div', 'pl-topic-text');
    const meta = el('small');
    meta.append(el('span', '', KIND_NAMES[item.kind]));
    // The separators stay outside the titles, because a title in the other direction would move them.
    if (item.lecture_title) meta.append(' · ', title('bdi', '', item.lecture_title));
    if (item.slide && !new RegExp(`^Slide ${item.slide}(:| of |$)`).test(item.label)) meta.append(' · ', el('span', '', `Slide ${item.slide}`));
    text.append(title('strong', '', item.label), meta);
    const evidence = evidenceText(item.evidence);
    if (evidence && !item.now) text.append(el('small', 'pl-evidence', evidence));
    if (item.now) {
      const trend = el('div', 'pl-trend');
      if (beforeText(item.evidence)) trend.append(el('span', '', `Earlier: ${beforeText(item.evidence)}`));
      if (item.last_time) trend.append(el('span', '', `Last time: ${compared(item.last_time)}`));
      trend.append(el('span', '', `${item.last_time ? `Now: ${compared(item.now)}` : `Concept question: ${resultText(item.now)}`}`));
      text.append(trend);
      if (item.last_time) text.append(el('small', 'pl-note', 'The same question, and possibly different voters.'));
      else if (item.before) text.append(el('small', 'pl-note', 'Different questions and possibly different voters.'));
    }
    return text;
  }
  // Two classes with the same question: the first vote stands beside the first vote.
  function compared({first, both}) {
    if (first.few) return 'fewer than 3 voters';
    const start = `first vote ${first.correct} of ${first.voters} correct`;
    if (!both) return start;
    // Only some of the class voted again: their two answers are told apart from the vote of everybody.
    return both.voters === first.voters ? `${start}, second vote ${both.after} of ${both.voters}`
      : `${start}. ${both.voters} voted twice: ${both.before} correct, then ${both.after}`;
  }
  function resultText({few, correct, voters, both}) {
    if (both) return `${both.before} of ${both.voters} correct, then ${both.after} of ${both.voters} after the discussion`;
    return few ? 'fewer than 3 voters' : `${correct} of ${voters} correct`;
  }
  function planList() {
    const nodes = [];
    if (data.plan.length) {
      const list = el('ul', 'pl-plan');
      data.plan.forEach(item => list.append(editing === item.id ? renameRow(item) : planRow(item)));
      nodes.push(list);
    } else nodes.push(el('p', 'pl-empty', 'Add what the class should come back to. Suggestions from class appear once 3 students take part.'));

    const own = el('form', 'pl-own'), input = el('input', 'field-control');
    input.type = 'text'; input.maxLength = 200; input.dir = 'auto'; input.placeholder = 'Add your own topic'; input.dataset.key = 'own';
    input.setAttribute('aria-label', input.placeholder);
    const add = el('button', 'btn btn-quiet', 'Add'); add.type = 'submit';
    own.append(input, add);
    own.addEventListener('submit', event => {
      event.preventDefault();
      if (!input.value.trim()) return input.focus();
      run(add, async () => { await api(coursePath('plan'), {method: 'POST', json: {kind: 'own', label: input.value}}); input.value = ''; await load(); });
    });
    nodes.push(own);
    if (planTopics().length) nodes.push(button('sc-text-btn', 'Ask students about these topics before class', 'use', () => {
      if (data.prep && data.prep.topics_locked) return showToast('Students already answered, so the topics stay as they are.');
      openPrepForm(planTopics());
    }));
    if (data.suggestions.length) nodes.push(...suggestionList());
    return nodes;
  }
  function planRow(item) {
    const row = el('li', item.done ? 'done' : ''), [check, covered] = coveredBox(item);
    covered.addEventListener('change', () => run(covered, async () => {
      try { await api(`/api/plan/${item.id}`, {method: 'PATCH', json: {done: covered.checked}}); }
      catch (error) { covered.checked = item.done; throw error; }
      await load();
    }));
    const actions = el('div', 'pl-actions');
    const words = shownLabel(item.label).trim(), inParts = data.parts.some(part => part.plan_item_id === item.id || [words, item.label.trim()].includes(part.title.trim()));
    if (!item.done && !inParts && data.parts.length < 8) {
      const plan = button('btn btn-quiet btn-sm', 'Add to the class parts', `part${item.id}`, () => run(plan, async () => {
        await api(coursePath('parts'), {method: 'POST', json: {kind: 'talk', title: words, minutes: 10, plan_item_id: item.id}});
        await load();
      }));
      actions.append(plan);
    } else if (!item.done && inParts) actions.append(el('small', 'pl-note', 'In the class parts'));
    const {question} = item;
    if (!item.done && question && data.parts.length < 8 && !data.parts.some(part => part.title.trim() === question.question.trim() || (part.plan_item_id === item.id && part.kind === 'question'))) {
      const again = button('btn btn-quiet btn-sm', 'Add its question to the class', `again${item.id}`, () => run(again, async () => {
        await api(coursePath('parts'), {method: 'POST', json: {kind: 'question', title: question.question, options: question.options, correct_option: question.correct_option, minutes: 5, plan_item_id: item.id}});
        await load();
      }));
      actions.append(again);
    }
    actions.append(check, button('sc-text-btn', 'Edit', `edit${item.id}`, () => {
      editing = item.id; draw(); byId('pl-rename').select();
    }));
    row.append(topicText(item), actions);
    return row;
  }
  function coveredBox(item) {
    const label = el('label', 'pl-covered'), box = el('input');
    box.type = 'checkbox'; box.checked = item.done; box.dataset.key = `done${item.id}`;
    label.append(box, el('span', '', 'Covered'));
    return [label, box];
  }
  function renameRow(item) {
    const row = el('li', 'editing'), form = el('form', 'pl-rename');
    let label = shownLabel(item.label);
    const [, input] = field('pl-rename', '', label, 200, v => { label = v; });
    input.setAttribute('aria-label', 'Topic');
    const finish = async () => { editing = null; await load(); draw(); };
    const save = el('button', 'btn btn-marker btn-sm', 'Save'); save.type = 'submit';
    const remove = button('sc-text-btn pl-remove', 'Remove from plan', 'remove', () => run(remove, async () => {
      await api(`/api/plan/${item.id}`, {method: 'DELETE'}); await finish();
    }));
    const actions = el('div', 'pl-actions');
    actions.append(save, button('sc-text-btn', 'Cancel', 'cancel-rename', () => { editing = null; draw(); }), remove);
    form.append(input, actions);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!label.trim()) return input.focus();
      run(save, async () => { await api(`/api/plan/${item.id}`, {method: 'PATCH', json: {label: storedLabel(label)}}); await finish(); });
    });
    form.addEventListener('keydown', event => { if (event.key === 'Escape') { event.stopPropagation(); editing = null; draw(); } });
    row.append(form);
    return row;
  }
  function suggestionList() {
    const list = el('ul', 'pl-suggestions');
    data.suggestions.slice(0, moreEvidence ? undefined : SUGGESTIONS_SHOWN).forEach(item => {
      const row = el('li');
      const add = button('btn btn-quiet btn-sm', 'Add', `add${item.kind}${item.source_id}`, () => run(add, async () => {
        await api(coursePath('plan'), {method: 'POST', json: {kind: item.kind, source_id: item.source_id, label: item.label}});
        await load();
      }));
      row.append(topicText(item), add);
      list.append(row);
    });
    const nodes = [el('h4', '', 'From your last lectures'), list];
    if (data.suggestions.length > SUGGESTIONS_SHOWN)
      nodes.push(button('sc-text-btn', moreEvidence ? 'Show less' : 'More evidence', 'more', () => { moreEvidence = !moreEvidence; draw(); }));
    return nodes;
  }

  /* ---- In the live lecture ---- */
  async function loadLecturePlan() {
    const asked = lecture, request = asked.request = (asked.request || 0) + 1;
    try {
      const {plan, prep, promises} = await api(`/api/sessions/${asked.sessionId}/plan`);
      if (asked !== lecture || request !== asked.request) return;
      // The server sends open topics only. Those covered in this class stay on the card, in their place.
      const fresh = new Map(plan.map(item => [item.id, item]));
      const known = (asked.plan || []).filter(item => item.done || fresh.has(item.id)).map(item => fresh.get(item.id) || item);
      const next = {plan: [...known, ...plan.filter(item => !known.includes(item))], prep, promises};
      if (!asked.changed && JSON.stringify(next) === JSON.stringify({plan: asked.plan, prep: asked.prep, promises: asked.promises})) return;
      Object.assign(asked, next, {changed: false});
      drawLecturePlan();
      announcePage('sc:plan');
    } catch (error) { console.warn('Could not load the class plan:', error); }
  }
  // Never replace a field while somebody writes in it: the next update draws it.
  function drawLecturePlan(force) {
    const active = document.activeElement, box = byId('lecture-plan');
    if (!force && box.contains(active) && active.matches('input[type="text"], textarea') && active.value) return;
    redraw(box, lecturePlanCard);
  }
  const reloadLecture = onlyDraw => { if (onlyDraw === true) { drawLecturePlan(true); return null; } lecture.changed = true; return loadLecturePlan(); };
  function promisedPart() {
    const old = lecture.promises.filter(item => item.session_id !== lecture.sessionId), today = lecture.promises.filter(item => item.session_id === lecture.sessionId);
    const box = el('div', 'po-owed'), part = (text, items) => { if (items.length) box.append(el('h3', '', text), SCPromises.list(items, true, reloadLecture)); };
    part('Open from last time', old);
    part('From today', today);
    if (!lecture.promises.length) box.append(el('h3', '', 'Follow-up questions'));
    box.append(SCPromises.aloudForm(lecture.courseId, reloadLecture));
    return box;
  }
  // After class: what is left to do from this lecture, and the way to the next one.
  function afterClassCard() {
    const mine = lecture.promises.filter(item => item.session_id === lecture.sessionId), card = el('section', 'pl-after');
    if (mine.length) card.append(heading('Follow-up questions'), SCPromises.list(mine, true, reloadLecture));
    card.append(button('btn btn-quiet', 'Plan the next class', 'next-class', goBackToCourse));
    return [card];
  }
  function lecturePlanCard() {
    if (lecture.ended) return afterClassCard();
    const {plan, prep, promises} = lecture;
    const card = el('details', 'pl-live'), summary = el('summary');
    card.open = Boolean(lecture.open); summary.dataset.key = 'plan';
    card.addEventListener('toggle', () => { if (lecture) lecture.open = card.open; });
    summary.append(el('span', 'pl-live-title', 'Topics to go back to'), el('span', 'count-chip', ''));
    const count = () => { summary.lastChild.textContent = `${plan.filter(item => item.done).length} of ${plan.length} covered`; };
    if (plan.length) count(); else summary.lastChild.remove();
    if (promises.length) summary.append(el('span', 'count-chip', promises.length === 1 ? '1 follow-up question' : `${promises.length} follow-up questions`));
    card.append(summary, promisedPart());
    if (prep) {
      const box = el('div', 'pl-live-prep');
      box.append(el('h3', '', 'What students prepared'));
      if (prep.goal) box.append(userText('p', 'pl-goal', prep.goal));
      box.append(...prepTotals(prep));
      card.append(box);
    }
    const list = el('ul', 'pl-plan');
    plan.forEach(item => {
      const row = el('li', item.done ? 'done' : ''), [check, covered] = coveredBox(item);
      covered.addEventListener('change', () => run(covered, async () => {
        try { await api(`/api/plan/${item.id}`, {method: 'PATCH', json: {done: covered.checked}}); }
        catch (error) { covered.checked = item.done; throw error; }
        item.done = covered.checked;
        announcePage('sc:plan');
        row.classList.toggle('done', item.done);
        count();
      }));
      const actions = el('div', 'pl-actions');
      actions.append(check);
      if (item.question && !item.now) actions.append(button('btn btn-quiet btn-sm', 'Ask the same question again', `again${item.id}`, () =>
        announcePage('sc:ask-concept', {planItemId: item.id, label: shownLabel(item.label), ...item.question})));
      actions.append(button('btn btn-quiet btn-sm', 'Ask a concept question', `ask${item.id}`, () =>
        announcePage('sc:ask-concept', {planItemId: item.id, label: shownLabel(item.label)})));
      row.dataset.item = item.id;
      row.append(topicText(item), actions);
      list.append(row);
    });
    if (plan.length) card.append(list);
    return [card];
  }

  // From the result of a question back to the topic it was asked for.
  document.addEventListener('sc:show-topic', ({detail: {planItemId}}) => {
    const card = byId('lecture-plan').querySelector('details');
    const row = card && card.querySelector(`li[data-item="${Number(planItemId)}"]`);
    if (!row) return showToast('This topic is already covered');  // covered topics leave the plan when the page loads again
    card.open = true;
    row.scrollIntoView({block: 'center'});
    row.querySelector('input').focus({preventScroll: true});
  });

  /* ---- Page events (sent by app.js) ---- */
  function clear() {
    course = data = prepForm = editing = answer = lecture = null;
    held = [];
    SCRun.forget();
    SCPromises.forget();
    showAll = moreEvidence = false;
    byId('course-next').replaceChildren();
    byId('course-next').className = 'hidden';
    byId('lecture-plan').replaceChildren();
  }
  document.addEventListener('sc:course', ({detail}) => {
    if (!course || course.courseId !== detail.courseId || course.role !== detail.role) { clear(); course = {...detail}; }
    load();
  });
  document.addEventListener('sc:leave', clear);
  document.addEventListener('sc:lectures', ({detail}) => {
    held = [...detail.lectures].sort((a, b) => a.id - b.id);
    if (course?.role === 'lecturer' && !typing()) draw();
  });
  document.addEventListener('sc:lecture', ({detail}) => {
    if (detail.role !== 'lecturer') return;
    lecture = {sessionId: detail.sessionId, courseId: detail.courseId, promises: null, ended: !detail.isActive};
    loadLecturePlan();
  });
  document.addEventListener('sc:polls-changed', () => { if (lecture) loadLecturePlan(); });  // a closed vote is a new result
  document.addEventListener('sc:state', ({detail: {state, prev}}) => { if (lecture && prev && prev.forum_rev !== state.forum_rev) loadLecturePlan(); });
  document.addEventListener('sc:practice-changed', load);
  document.addEventListener('sc:again-changed', () => {
    if (course?.role === 'student' && data && revisit !== revisitWords()) draw();
  });
  // Said once at the end of the lecture, while the class is still there.
  // The one open topic that a part of the class was made from. Two with the same words: nobody can say which one.
  function openTopic({title, plan_item_id: id}) {
    if (id) return (lecture?.plan || []).find(item => item.id === id && !item.done) || null;
    const same = (lecture?.plan || []).filter(item => !item.done && [title.trim(), storedLabel(title)].some(words => [item.label.trim(), shownLabel(item.label).trim()].includes(words)));
    return same.length === 1 ? same[0] : null;
  }
  function covered(id) {
    const item = lecture?.plan?.find(topic => topic.id === id);
    if (item) { item.done = true; drawLecturePlan(); announcePage('sc:plan'); }
  }
  window.SCPlan = {openTopic, shownLabel, covered, promisedToday: () => (lecture?.promises || []).filter(item => item.session_id === lecture.sessionId).length};
  window.addEventListener('focus', load);
  window.addEventListener('focus', () => { if (lecture) loadLecturePlan(); });  // another tab may have covered a topic
  // The history list is drawn separately and may arrive after the marks.
  new MutationObserver(markLectures).observe(byId('past-sessions-list'), {childList: true});
})();
