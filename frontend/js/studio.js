/* The rooms of the light look (css/studio): the first block of the dashboard, the covers of the courses, the places of the
   course page and the keys of the lecture. It draws only what the server already sends, and moves nothing in the other looks. */
(function () {
  if (!document.documentElement.classList.contains('studio')) return;
  const el = makeNode;

  /* ---- Every course has one drawing, chosen from its code, so it is the same book everywhere ---- */
  const COVERS = ['stack', 'plane', 'tree', 'wave', 'arch', 'orbit'];
  const coverOf = code => {
    const number = Number(/\d+/.exec(code || '')?.[0]) || [...String(code)].reduce((sum, letter) => sum + letter.charCodeAt(0), 0);
    return COVERS[(number + 1) % COVERS.length];
  };
  const lastCourse = {
    get: () => { try { return localStorage.getItem('smartclass-studio-course'); } catch (e) { return null; } },
    set: id => { try { localStorage.setItem('smartclass-studio-course', id); } catch (e) { /* a private window */ } }
  };

  /* ---- Dashboard: one thing to do now, and what comes after it ---- */
  const hero = el('section', 'hero hidden');
  hero.setAttribute('aria-labelledby', 'hero-title');
  document.querySelector('#dashboard-section .page-head').after(hero);
  let asked = 0;

  document.addEventListener('sc:courses', ({detail: {courses}}) => {
    document.querySelectorAll('#courses-list .course-card').forEach(card => { card.dataset.cover = coverOf(card.dataset.courseId); });
    drawHero(courses);
  });
  async function drawHero(courses) {
    const turn = ++asked, staff = currentUser.role === 'lecturer';
    const course = courses.find(item => item.live) || courses.find(item => item.course_id === lastCourse.get()) || courses[0];
    if (!course) { hero.classList.add('hidden'); return; }
    let data = null;
    try { data = await api(`/api/courses/${encodeURIComponent(course.course_id)}/${staff ? 'next-class' : 'my-steps'}`); }
    catch (error) { console.warn('Could not load the next step:', error); }
    if (turn !== asked) return;
    const open = () => openCourseView(course.course_id, course.title, course.description);
    const {now, then} = (staff ? forLecturer : forStudent)(course, data, open);
    const key = JSON.stringify([course, data]);
    if (hero.dataset.key === key) return;
    hero.dataset.key = key;
    const main = el('div', 'hero-now');
    main.dataset.cover = coverOf(course.course_id);
    const kicker = el('p', 'hero-kicker');
    if (course.live) kicker.append(el('span', 'live-dot'), el('span', '', 'Live now'), ' ');
    kicker.append(userText('span', '', course.title));
    const title = now.name ? (ours(now.name) ? el : userText)('h2', '', now.name) : el('h2', '', now.title);
    title.id = 'hero-title';
    main.append(kicker, title);
    if (now.name) main.append(el('p', '', now.title));
    if (now.text) main.append(el('p', '', now.text));
    main.append(makeButton('btn btn-lg', now.button, guard(now.go)));
    hero.replaceChildren(main);
    if (then.rows.length) {
      const side = el('div', 'hero-then'), list = el('ul');
      side.append(el('h2', '', then.title));
      then.rows.slice(0, 3).forEach(row => {
        const item = el('li'), button = makeButton(`hero-row k-${row.kind}`, null, guard(row.go)), text = el('span');
        text.append(row.own ? el('strong', '', row.label) : userText('strong', '', row.label), el('small', '', row.about));
        button.append(text);
        item.append(button);
        list.append(item);
      });
      side.append(list);
      const more = then.rows.length - 3;
      if (more > 0) side.append(el('p', 'hero-more', more === 1 ? 'and 1 more in the course' : `and ${more} more in the course`));
      hero.append(side);
    }
    hero.classList.remove('hidden');
  }
  const guard = work => async () => { try { await work(); } catch (error) { showToast(error.message, true); } };
  const minutes = n => (n === 1 ? '1 minute' : `${n} minutes`);
  const ours = text => /^(Lecture #\d+|Practice questions|Prepare for the next class|Break)$/.test(text);

  function forLecturer(course, data, open) {
    const planned = data?.parts || [], parts = planned.some(part => part.kind !== 'break') ? planned : [],  // a break alone is not a plan
       waiting = (data?.plan || []).filter(item => !item.done);
    const rows = [
      ...parts.map(part => ({kind: part.kind, label: part.title, own: ours(part.title), about: minutes(part.minutes), go: open})),
      ...waiting.map(item => ({kind: 'topic', label: SCPlan.shownLabel(item.label), own: ours(item.label), about: 'Waits for the next class', go: open}))];
    const then = {title: parts.length ? 'The parts of the class' : 'Topics for the next class', rows};
    if (course.live) return {then, now: {...lectureName(course.live), title: 'Your lecture is running', button: 'Return to the lecture', go: () => openLiveLecture(course.live)}};
    if (!parts.length) return {then, now: {title: 'The next class is empty', text: 'Write its parts now, and one button runs them in class.', button: 'Plan the next class', go: open}};
    const total = parts.reduce((sum, part) => sum + part.minutes, 0);
    return {then, now: {title: 'The next class is planned', text: `${parts.length === 1 ? '1 part' : `${parts.length} parts`}, ${minutes(total)}`, button: 'Open the plan', go: open}};
  }
  function forStudent(course, data, open) {
    const steps = data?.steps || [], resume = (data?.resume || []).find(item => item.next_slide);
    const go = step => step.target_type === 'assignment'
      ? async () => { open(); openAssignmentView(step.target_id, step.title); }
      : async () => { await open(); if (step.target_type === 'practice') announcePage('sc:open-practice'); };
    const rows = steps.filter(step => step.kind !== 'live').map(step => ({kind: step.kind, label: step.title, own: ours(step.title), about: step.detail, go: go(step)}));
    const then = {title: 'Then', rows};
    if (course.live) return {then, now: {...lectureName(course.live), title: 'The lecture has started', button: 'Join the lecture', go: () => openLiveLecture(course.live)}};
    if (resume) return {then, now: {...lectureName(resume), title: resume.skipped ? 'You have not opened every slide' : 'Continue where you stopped', text: `You opened ${resume.opened} of ${resume.slides} slides`, button: `${resume.skipped ? 'Open' : 'Continue from'} slide ${resume.next_slide}`,
      go: async () => { await openLecture(resume.session_id); SCLive.show(resume.next_slide); }}};
    if (steps.length) return {then: {...then, rows: rows.slice(1)}, now: {name: ours(steps[0].title) ? '' : steps[0].title, title: ours(steps[0].title) ? steps[0].title : 'Your next step', text: steps[0].detail, button: 'Open the course', go: go(steps[0])}};
    return {then, now: {title: 'You are up to date', text: 'Nothing waits for you in this course now.', button: 'Open the course', go: open}};
  }
  const lectureName = ({title, session_id}) => ({name: title || `Lecture #${session_id}`});

  /* ---- Course: the header is the cover of the book, and its places are the chapters ---- */
  const page = byId('course-view-section'), head = page.querySelector('.page-head'), strip = page.querySelector('.stat-strip');
  const places = el('nav', 'places'), art = el('div', 'cover-art');
  places.setAttribute('aria-label', 'Places in this course');
  const PLACES = {
    overview: ['Overview', null], timeline: ['Timeline', 'lecturer'], practice: ['Practice', 'student'],
    lectures: 0, work: 1, students: 2  // the three buttons that the page already has
  };
  const keys = {};
  Object.entries(PLACES).forEach(([name, about]) => {
    const key = typeof about === 'number' ? strip.children[about] : makeButton('', about[0]);
    key.dataset.go = name;
    keys[name] = key;
    key.addEventListener('click', () => { show(name); if (typeof about !== 'number') window.scrollTo({top: 0, behavior: 'instant'}); }, true);
    if (typeof about !== 'number') { places.append(key); key.dataset.role = about[1] || ''; }
  });
  head.append(places, strip, art);
  function show(name) {
    page.dataset.place = name;
    Object.entries(keys).forEach(([key, node]) => { if (key === name) node.setAttribute('aria-current', 'true'); else node.removeAttribute('aria-current'); });
  }
  let shown = null;
  document.addEventListener('sc:course', ({detail}) => {
    if (shown !== detail.courseId) show('overview');
    shown = detail.courseId;
    page.dataset.role = detail.role;
    page.dataset.cover = coverOf(detail.courseId);
    lastCourse.set(detail.courseId);
  });
  ['sc:open-practice', 'sc:open-again'].forEach(name => document.addEventListener(name, () => {
    if (!['overview', 'practice'].includes(page.dataset.place)) show('practice');
  }, true));

  /* ---- Lecture: keys that bring a part of the page to the eye ---- */
  const tabs = document.querySelector('.session-tabs'), room = el('nav', 'room-keys'), control = byId('session-view-section');
  room.setAttribute('aria-label', 'Parts of the control room');
  const bring = (name, label, find) => { const key = makeButton('', label, () => bringIntoView(find)); key.dataset.key = name; room.append(key); };
  bring('plan', 'Plan', () => byId('class-run'));
  bring('attendance', 'Attendance', () => [byId('lecturer-active-tools'), byId('session-attendance-summary')].find(node => node.offsetParent));
  const lesson = makeButton('', 'Lesson', () => window.scrollTo({top: 0, behavior: 'smooth'}));
  lesson.dataset.key = 'lesson';
  room.append(lesson);
  tabs.before(room);
  tabs.addEventListener('click', event => { if (event.target.closest('[role="tab"]')) bringIntoView(() => document.querySelector('.session-extras-grid')); });
  document.addEventListener('sc:lecture', ({detail}) => { control.dataset.role = detail.role; });
  /* The key that is lit is the part in front of the eye: the questions are often open under the plan, not instead of it */
  byId('class-run').addEventListener('click', event => { if (event.target.closest('[data-key="start"]')) bringIntoView(() => byId('class-run')); });
  let marking = 0;
  const mark = () => {
    marking = 0;
    if (!control.offsetParent) return;
    const line = innerHeight * .4, atEnd = scrollY > 40 && innerHeight + scrollY >= document.documentElement.scrollHeight - 4;
    const parts = [['plan', byId('class-run')], ['attendance', byId('lecturer-active-tools')], ['attendance', byId('session-attendance-summary')], ['talk', document.querySelector('.session-extras-grid')]]
      .filter(([, node]) => node?.offsetParent && node.offsetHeight > 0).map(([name, node]) => [name, node.getBoundingClientRect().top]).sort((a, b) => a[1] - b[1]);
    const past = parts.filter(([, top]) => top <= line || atEnd);
    const staff = control.dataset.role === 'lecturer';
    let at = (past.length ? past[past.length - 1] : (staff && parts[0]) || ['lesson'])[0];
    if (!staff && at !== 'talk') at = 'lesson';
    if (control.dataset.at === at) return;
    control.dataset.at = at;
    room.querySelectorAll('button').forEach(key => { if (key.dataset.key === at) key.setAttribute('aria-current', 'true'); else key.removeAttribute('aria-current'); });
  };
  const markSoon = () => { marking ||= requestAnimationFrame(mark); };
  addEventListener('scroll', markSoon, {passive: true});
  addEventListener('resize', markSoon);
  new ResizeObserver(markSoon).observe(control);

  /* How many of those online are lost, as a length and not only as a number */
  document.addEventListener('sc:state', ({detail: {state}}) => {
    const box = document.querySelector('.ls-readouts');
    if (!box) return;
    box.classList.toggle('has-lost', state.lost_count > 0);
    box.style.setProperty('--lost', `${Math.min(100, Math.round(100 * state.lost_count / Math.max(1, state.online)))}%`);
  });
})();
