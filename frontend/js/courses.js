/* The home page and the page of a course: courses, students, requests to join and the list of lectures. */

// Coming back to the home page shows at once which lecture is live.
window.addEventListener('focus', () => { if (currentUser && !SCTour.running && !byId('dashboard-section').classList.contains('hidden')) loadCourses(); });

function goHome(comesBack = false) {
  if (!currentUser) return;
  currentCourseId = null;
  currentSessionId = null;
  currentAssignmentId = null;
  hideAllSections();
  if (comesBack !== true) rememberPage({home: true});
  byId('dashboard-section').classList.remove('hidden');
  byId('btn-enroll').classList.toggle('hidden', currentUser.role !== 'student');
  byId('btn-new-course').classList.toggle('hidden', currentUser.role !== 'lecturer');
  loadCourses();
}

async function openCourseView(courseId, title, description = '') {
  prepareCourseLists(courseId);
  currentCourseId = courseId;
  currentSessionId = null;
  currentAssignmentId = null;
  lastCoursePayload = '';
  byId('course-guide').classList.add('hidden');
  hideAllSections();
  rememberPage({course: courseId, title: title || currentCourseTitle || '', about: description});
  byId('course-view-section').classList.remove('hidden');
  returnNewAssignment();
  showCourseDetails(title || currentCourseTitle || '', description);
  showTrial(sideCourses.some(course => course.course_id === courseId && course.trial));
  byId('course-code-value').textContent = courseId;
  const isLecturer = currentUser.role === 'lecturer';
  byId('course-view-section').dataset.role = currentUser.role;
  byId('course-code').classList.toggle('hidden', !isLecturer);
  document.querySelector('#course-tabs [data-go="students"]').classList.toggle('hidden', !isLecturer);
  document.querySelector('#course-tabs [data-go="practice"]').classList.toggle('hidden', isLecturer);
  showCourseTab(tabOfCourse.get(courseId) || 'lectures');
  showLiveLecture(null);
  ['btn-rename-course', 'btn-delete-course'].forEach(id => byId(id).classList.toggle('hidden', !isLecturer));
  byId('btn-create-assignment').classList.toggle('hidden', !isLecturer);
  announceCourse();
  await Promise.all([loadRealSessionsForCourse(), loadAssignmentsForCourse(), loadCourseStudents(), loadJoinRequests(), verifyCurrentCourseAccess()]);
  await markCourseNotificationsRead(courseId);
}

// Empties the lists when another course comes to the screen.
function prepareCourseLists(courseId) {
  if (byId('assignments-list').dataset.courseId === courseId) return;
  ['live-sessions-list', 'past-sessions-list', 'assignments-list'].forEach(id => byId(id).replaceChildren());
  byId('assignments-list').dataset.courseId = courseId;
  delete byId('assignments-list').dataset.signature;
}

// One part of the course at a time. Coming back to the same course opens the part that was on the screen.
const tabOfCourse = new Map();
function showCourseTab(name) {
  tabOfCourse.set(currentCourseId, name);
  document.querySelectorAll('.course-place').forEach(place => { place.hidden = place.dataset.place !== name; });
  document.querySelectorAll('#course-tabs button').forEach(button => {
    if (button.dataset.go === name) button.setAttribute('aria-current', 'true'); else button.removeAttribute('aria-current');
  });
  keepTabInSight(document.querySelector('#course-tabs [aria-current]'));
  byId('course-view-section').dataset.place = name;
  const page = history.state?.page;  // a reload returns to this part
  if (page?.course && page.course === currentCourseId && page.tab !== name) history.replaceState({...history.state, page: {...page, tab: name}}, '');
  announcePage('sc:course-tab', {name});
}

function showCourseDetails(title, description) {
  const renamed = currentCourseTitle !== title;
  currentCourseTitle = title;
  currentCourseDescription = description || '';
  byId('current-course-title').textContent = readingOrder(title);
  byId('current-course-title').title = title;
  withLongWords(byId('current-course-title'));
  if (renamed) {  // also by the lecturer on another page
    byId('session-course-name').textContent = title;
    withLongWords(byId('session-course-name'));
    showPageTitle();
    updateSideNav();
  }
  byId('course-description-text').textContent = currentCourseDescription;
  byId('course-description-text').classList.toggle('hidden', !currentCourseDescription);
}

// A course that only the lecturer sees: nothing on the page invites students or says that they are told.
let trialCourse = false;
function showTrial(trial) {
  trialCourse = Boolean(trial);
  byId('course-trial').classList.toggle('hidden', !trialCourse);
  byId('course-view-section').classList.toggle('is-trial', trialCourse);
}

async function copyCurrentCourseId(button = document.querySelector('.course-code-copy')) {
  if (!currentCourseId) return;
  try {
    await navigator.clipboard.writeText(currentCourseId);
    SCMotion.copied(byId('course-code-value'));
    const label = button.querySelector('span');  // the code itself stays: another course can open meanwhile
    label.textContent = '✓ Copied';
    setTimeout(() => { label.textContent = 'Course code:'; }, 1400);
  } catch (error) { copyByHand('Copy course code:', currentCourseId); }
}

async function loadCourseStudents() {
  const container = byId('course-students-list');
  if (!currentUser || currentUser.role !== 'lecturer') { container.replaceChildren(); delete container.dataset.signature; return; }
  const courseId = currentCourseId;
  // A different course is now open: clear the previous course's students right away.
  if (container.dataset.courseId !== courseId) { container.replaceChildren(); delete container.dataset.signature; container.dataset.courseId = courseId; }
  try {
    const students = await api(`/api/courses/${encodeURIComponent(courseId)}/students`);
    if (currentCourseId !== courseId) return;
    // Auto-sync runs every 5 s: redraw only when the list really changed, so names never blink.
    const signature = JSON.stringify(students);
    if (container.dataset.signature === signature) return;
    container.dataset.signature = signature;
    container.replaceChildren();
    if (!students.length) { container.innerHTML = `<div class="course-empty">${trialCourse ? 'No students yet. Paste the list with “Add by email”.' : 'No students yet. Invite them with the link, or add them by email.'}</div>`; return; }
    students.forEach(student => {
      const row = document.createElement('div');
      row.className = 'roster-row';
      row.innerHTML = '<span style="display:flex;align-items:center;gap:9px;min-width:0;"><span class="roster-avatar"></span><span style="min-width:0;" data-no-translate><strong class="roster-name" dir="auto"></strong><small class="roster-email"></small></span></span><button type="button" class="roster-remove row-remove">Remove</button>';
      row.querySelector('.roster-avatar').textContent = (student.name || student.email || 'S').slice(0,1).toUpperCase();
      row.querySelector('.roster-name').textContent = student.name || student.email;
      row.querySelector('.roster-email').textContent = student.email;
      if (student.waiting) row.querySelector('.roster-remove').before(makeNode('span', 'count-chip roster-waiting', 'Has not signed in yet'));
      row.querySelector('.roster-remove').setAttribute('aria-label', `Remove ${student.name || student.email}`);
      row.querySelector('.roster-remove').addEventListener('click', () => removeCourseStudent(student.email));
      container.appendChild(row);
    });
  } catch (error) {
    if (!container.childElementCount) container.innerHTML = '<div class="course-empty">Unable to load students.</div>';
  }
}

// A course ID alone enrolls nobody: requests wait here until the lecturer answers.
async function loadJoinRequests() {
  const box = byId('join-requests');
  if (!currentUser || currentUser.role !== 'lecturer') { box.classList.add('hidden'); return; }
  const courseId = currentCourseId;
  if (box.dataset.courseId !== courseId) { box.classList.add('hidden'); box.dataset.courseId = courseId; delete box.dataset.signature; }
  try {
    const requests = await api(`/api/courses/${encodeURIComponent(courseId)}/join-requests`);
    if (currentCourseId !== courseId) return;
    const signature = JSON.stringify(requests);
    if (box.dataset.signature === signature) return;
    box.dataset.signature = signature;
    box.classList.toggle('hidden', !requests.length);
    byId('join-requests-title').textContent = `Waiting for approval (${requests.length})`;
    const list = byId('join-requests-list');
    list.replaceChildren();
    requests.forEach(request => {
      const row = document.createElement('li');
      row.className = 'join-request';
      row.innerHTML = `<span class="join-request-who" data-no-translate><strong class="roster-name">${escapeHtml(request.name)}</strong><small class="roster-email">${escapeHtml(request.email)}</small></span>`;
      const answer = (label, style, approve) => {
        const button = document.createElement('button');
        button.type = 'button'; button.className = `btn btn-sm ${style}`; button.textContent = label;
        button.setAttribute('aria-label', `${label} ${request.name}`);
        button.onclick = () => answerJoinRequest(request, approve, row);
        row.appendChild(button);
      };
      answer('Approve', 'btn-live', true);
      answer('Decline', 'btn-quiet', false);
      list.appendChild(row);
    });
  } catch (error) { console.warn('Could not load join requests:', error); }
}

async function answerJoinRequest(request, approve, row) {
  if (!approve && !await sure(`Decline the request of ${request.name}?`, 'Decline', {danger: true})) return;
  row.querySelectorAll('button').forEach(button => { button.disabled = true; });
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/join-requests`, {method: 'POST', json: {email: request.email, approve}});
    showToast(approve ? 'Student added successfully' : 'Request declined');
  } catch (error) { showToast(error.message, true); }  // for example: already answered in another tab
  delete byId('join-requests').dataset.signature;
  await Promise.all([loadJoinRequests(), loadCourseStudents()]);
}

// Many addresses at once, in any form they are pasted. Whoever has no account yet joins when they first sign in.
const EMAILS = /[^\s,;<>()"]+@[^\s,;<>()"]+/g;
// What was meant as an email and is not one: a line without any, half an address like "dana@", and one without the @
// ("noa.example.com"). A name beside a good address is not a mistake.
const NO_AT = /^[\w+-]+(\.[\w-]+)*\.([a-z]{2}|com|net|org|edu|gov)$/;
const notEmails = text => text.split('\n').flatMap(line => (line.match(EMAILS)
  ? line.replace(EMAILS, ' ').split(/[\s,;]+/).filter(word => word.includes('@') || NO_AT.test(word)) : [line.trim()])).filter(Boolean);
// Why an email was not added, by the reason that the server gives.
const NOT_ADDED = {
  not_an_email: 'this is not a full email address',
  real_person: 'only test accounts can be added to a course of a test account',
  test_account: 'a test account cannot be added to a real course',
  no_such_test_account: 'there is no test account with this email',
  lecturer: 'this is the account of a lecturer',
  blocked: 'the institution switched this account off',
  not_listed: 'the administrator has to add this person first',
  other_institution: 'this person belongs to another institution'
};
// The names beside the emails, for a trial course: "Noa Levi <noa@...>", or a line that was copied from Excel. Numbers (an ID, a
// phone, a group) are left out, and so is a line with two emails, because nobody knows whose name it is.
function namesBeside(text) {
  const names = {};
  text.split('\n').forEach(line => {
    const emails = line.match(EMAILS) || [];
    const name = line.replace(EMAILS, ' ').split(/[\s,;<>()"]+/).filter(word => /\p{L}/u.test(word) && !/\d/.test(word) && !word.includes('/')).join(' ');
    if (emails.length === 1 && name) names[emails[0].toLowerCase()] = name.slice(0, 100);
  });
  return names;
}
function addStudents() {
  const courseId = currentCourseId, trial = trialCourse;
  ask({title: 'Add students by email', label: trial ? 'Paste names and emails, a line for each student' : 'Paste one email or many', submit: 'Add students', many: true, maxLength: 100000,
    note: trial ? 'You can copy the lines from Excel. Nobody is told, and nobody can open this course.'
      : 'Whoever has no account yet joins the course by signing in with this email. No message is sent.',
    choices: currentUser.public ? [1, 2, 3, 4, 5].map(n => [`Test Learner ${n}`, `learner${n}@${currentUser.email.split('@')[1]}`]) : [],
    save: async text => {
      const emails = [...new Set((text.match(EMAILS) || []).map(email => email.toLowerCase()))];
      if (!emails.length) throw new Error('No email address was found in this text.');
      if (emails.length > 200) throw new Error('Up to 200 emails at a time.');
      const wrong = notEmails(text).map(email => ({email, reason: 'not_an_email'}));
      const {added, already, waiting, refused: byServer} = await api(`/api/courses/${encodeURIComponent(courseId)}/students`, {method: 'POST', json: trial ? {emails, names: namesBeside(text)} : {emails}});
      await Promise.all([loadCourseStudents(), loadJoinRequests()]);
      const done = added.length + waiting.length, refused = [...wrong, ...byServer];
      if (refused.length) {  // the window stays open, with only the emails that need a correction
        byId('ask-lines').value = refused.map(({email}) => email).join('\n');
        byId('ask-done').textContent = !done ? '' : done === 1 ? '✓ 1 student was added.' : `✓ ${done} students were added.`;
        throw new Error(refused.map(({email, reason}) => `\u2066${email}\u2069: ${SC_I18N.t(NOT_ADDED[reason])}`).join('\n'));
      }
      showToast(!done ? 'They are already in the course' : done === 1 ? '✓ 1 student added' : `✓ ${done} students added`);
      if (already.length) console.info('Already in the course:', already.length);
    }});
}

async function removeCourseStudent(email) {
  if (!await sure(`Remove ${email} from this course?`, 'Remove', {danger: true})) return;
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/students/${encodeURIComponent(email)}`, {method: 'DELETE'});
    await loadCourseStudents();
    focusIfLost(byId('course-students-heading'));
    showToast('Student removed successfully');
  } catch (error) { showToast(error.message, true); }
}

async function loadCourses() {
  try {
    const [courses, waiting, work] = await Promise.all([api('/api/courses'), currentUser?.role === 'student' ? api('/api/join-requests').catch(() => []) : [],
      api('/api/assignments').catch(() => null)]);  // null: keep the list that is on the screen
    showWaitingRequests(waiting);
    if (currentUser) { renderCoursesList(courses); showLiveAtHome(courses); announcePage('sc:courses', {courses}); if (work) showWorkAtHome(work); }
  }
  catch (error) {
    if (!currentUser || byId('courses-list').childElementCount) return;  // a short network problem keeps the cards
    byId('courses-list').innerHTML = '<div class="empty-state" role="alert"><div class="empty-state-icon">!</div><h3>Could not load courses</h3><p>Please refresh the page and try again.</p></div>';
  }
}

let lastDashboardPayload = '';
function showWaitingRequests(courseIds) {
  const box = byId('waiting-requests');
  box.classList.toggle('hidden', !courseIds.length);
  byId('waiting-list').replaceChildren(...courseIds.map(id => Object.assign(document.createElement('bdi'), {textContent: id})));
}
// The first thing on the home page, only while a lecture is running.
function showLiveAtHome(courses) {
  const box = byId('home-live'), course = courses.find(item => item.live);
  box.classList.toggle('hidden', !course);
  const signature = JSON.stringify(course ? [course.course_id, course.title, course.live] : null);
  if (box.dataset.signature === signature) return;
  box.dataset.signature = signature;
  box.replaceChildren();
  if (!course) return;
  const text = makeNode('div'), title = course.live.title ? userText('h2', '', course.live.title) : makeNode('h2', '', `Lecture #${course.live.number}`);
  title.id = 'home-live-title';
  text.append(makeNode('p', 'live-word', 'Live now'), title, userText('p', '', course.title));
  box.append(text, makeButton('btn btn-marker btn-lg', 'Enter the lecture', () => openLiveLecture(course.live)));
}
async function openLiveLecture(live) {
  try { await openLecture(live.session_id); }
  catch (error) { showToast(error.message, true); loadCourses(); }  // it was deleted a moment ago
}
function renderCoursesList(courses) {
  renderSideCourses(courses);
  const signature = JSON.stringify(courses);
  if (signature === lastDashboardPayload && byId('courses-list').childElementCount) { updateCourseUnreadBadges(); return; }
  lastDashboardPayload = signature;
  const container = byId('courses-list');
  container.replaceChildren();
  const total = Array.isArray(courses) ? courses.length : 0;

  if (!total) {
    const isLecturer = currentUser.role === 'lecturer';
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m3 9 9-5 9 5-9 5-9-5Z"/><path d="M7 11.3v5.1c2.9 2.2 7.1 2.2 10 0v-5.1"/></svg></div>
        <h3>${isLecturer ? 'You have no courses yet' : 'You are not in a course yet'}</h3>
        <p>${isLecturer ? 'Create the first one with the button “New course”.' : 'Open the link that your lecturer sent, or paste it in “Join a course”.'}</p>
      </div>`;
    return;
  }

  // The lecture that is running now is the reason most people open this page.
  [...courses].sort((a, b) => Boolean(b.live) - Boolean(a.live)).forEach(course => {
    const card = document.createElement('article');
    card.className = 'course-card';
    const isLecturer = currentUser.role === 'lecturer';
    card.innerHTML = `
      <div class="course-card-top">
        <span class="course-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m3 9 9-5 9 5-9 5-9-5Z"/><path d="M7 11.3v5.1c2.9 2.2 7.1 2.2 10 0v-5.1M21 9v6"/></svg></span>
        <span class="course-notice-count hidden" title="Unread notifications"></span>
        ${isLecturer ? `<div class="course-card-tools"><button class="course-menu-btn" type="button" aria-label="Course options" aria-expanded="false">⋯</button><div class="course-menu hidden"><button type="button" class="rename-course-action">Rename course</button><button type="button" class="delete-course-action">Delete course</button></div></div>` : ''}
      </div>
      <button type="button" class="course-title" data-no-translate dir="auto"></button>
      <div class="course-card-footer"><span>Open course</span><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></div>`;
    if (course.trial) card.querySelector('.course-title').after(makeNode('span', 'chip trial-chip', 'Trial course'));
    card.dataset.courseId = course.course_id || '';
    card.querySelector('.course-title').textContent = readingOrder(course.title) || 'Untitled course';
    withLongWords(card.querySelector('.course-title'));
    if (course.live) {
      const footer = card.querySelector('.course-card-footer'), name = document.createElement('bdi');
      const lecture = document.createElement('span');
      card.classList.add('is-live');
      name.textContent = readingOrder(course.live.title) || `Lecture #${course.live.number}`;
      if (course.live.title) name.setAttribute('data-no-translate', '');
      name.dir = 'auto';
      withLongWords(name);
      lecture.append('Live now');
      footer.firstElementChild.replaceChildren(lecture, ' · ', name);
      [card.querySelector('.course-title'), footer].forEach(node => node.addEventListener('click', event => {
        event.stopPropagation();
        openLiveLecture(course.live);
      }));
    }
    card.addEventListener('click', () => openCourseView(course.course_id, course.title, course.description));
    if (isLecturer) {
      const menuButton = card.querySelector('.course-menu-btn');
      const menu = card.querySelector('.course-menu');
      menuButton.addEventListener('click', (event) => {
        event.stopPropagation();
        const willOpen = menu.classList.contains('hidden');
        document.querySelectorAll('.course-menu').forEach(item => item.classList.add('hidden'));
        document.querySelectorAll('.course-menu-btn').forEach(item => item.setAttribute('aria-expanded', 'false'));
        menu.classList.toggle('hidden', !willOpen);
        menuButton.setAttribute('aria-expanded', String(willOpen));
      });
      card.querySelector('.rename-course-action').addEventListener('click', (event) => { event.stopPropagation(); closeCourseMenu(); renameCourse(course); });
      card.querySelector('.delete-course-action').addEventListener('click', (event) => { event.stopPropagation(); closeCourseMenu(); deleteCourse(course); });
    }
    container.appendChild(card);
  });
  updateCourseUnreadBadges();
}

function createCourse() {
  ask({title: 'New course', label: 'Course name', submit: 'Create course', maxLength: 100,
    tick: ['Trial course', 'Only you see it. Students get no email, no notification and no grade. This cannot be changed later.'], save: async (title, trial) => {
    const course = await api('/api/courses', {method: 'POST', json: {title, trial}});
    await loadCourses();
    if (course.course_id) openCourseView(course.course_id, title);
  }});
}

async function renameCourse(course) {
  ask({title: 'Rename course', label: 'Course title', submit: 'Save', value: course.title || '', maxLength: 100, save: async title => {
    await api(`/api/courses/${encodeURIComponent(course.course_id)}`, {method: 'PATCH', json: {title}});
    await loadCourses();
  }});
}

async function deleteCourse(course) {
  if (!await sure(`Delete "${course.title}" (${course.course_id})?\nThis will also delete its lectures, assignments, and related course data. This action cannot be undone.`, 'Delete course', {danger: true})) return;
  try {
    await api(`/api/courses/${encodeURIComponent(course.course_id)}`, {method: 'DELETE'});
    showToast('Course deleted');
    if (currentCourseId === course.course_id) goHome(); else await loadCourses();
  } catch (error) { showToast(error.message, true); }
}

function deleteCurrentCourse() { deleteCourse({course_id: currentCourseId, title: currentCourseTitle}); }

function renameCurrentCourse() {
  editTitleInPlace(byId('current-course-title'), currentCourseTitle, 'Course name', async (title) => {
    if (!title) throw Error('Course name cannot be empty.');
    const id = currentCourseId;
    await api(`/api/courses/${encodeURIComponent(id)}`, {method: 'PATCH', json: {title}});
    if (id === currentCourseId) showCourseDetails(title, currentCourseDescription);
    lastDashboardPayload = '';
    renderSideCourses(sideCourses.map(c => c.course_id === id ? {...c, title} : c));
    showToast('✓ Course renamed');
  });
}

function goBackToCourse() {
  openCourseView(currentCourseId, currentCourseTitle, currentCourseDescription);
}

function promptEnrollCourse() {
  byId('join-course-error').textContent = '';
  byId('join-course-id').value = '';
  openDialog('join-course-overlay', 'join-course-id');
}
function closeCourseMenu() {
  const menu = document.querySelector('.course-menu:not(.hidden)');
  if (!menu) return;
  menu.classList.add('hidden');
  const button = menu.parentElement.querySelector('.course-menu-btn');
  button.setAttribute('aria-expanded', 'false');
  button.focus();
}
function closeJoinCourseDialog() { closeDialog('join-course-overlay'); }
async function submitJoinCourse(event) {
  event.preventDefault();
  const input = byId('join-course-id');
  const button = byId('join-course-submit');
  const error = byId('join-course-error');
  const courseId = input.value.trim();
  if (!courseId) return;
  button.disabled = true;
  error.textContent = '';
  try {
    const [, token] = JOIN_LINK.exec(courseId) || [];
    if (token) { await joinByLink(token); return closeJoinCourseDialog(); }
    const join = id => api('/api/courses/join', {method: 'POST', json: {course_id: id}});
    const answer = await join(courseId).catch(e => {  // "crs-101" typed on a phone keyboard
      if (e.status !== 404 || courseId === courseId.toUpperCase()) throw e;
      return join(courseId.toUpperCase());
    });
    closeJoinCourseDialog();
    await loadCourses();
    showToast(answer.status === 'enrolled' ? 'You are already enrolled'
      : 'Request sent. You can open the course after your lecturer approves it.');
  } catch (e) { error.textContent = e.message; }
  finally {button.disabled = false;}
}

async function loadRealSessionsForCourse() {
  const live = byId('live-sessions-list');
  const past = byId('past-sessions-list');
  const courseId = currentCourseId;
  if (!past.childElementCount) past.innerHTML = '<div class="course-empty">Loading lecture history…</div>';
  try {
    const sessions = await api(`/api/courses/${encodeURIComponent(courseId)}/sessions`);
    if (courseId !== currentCourseId) return;
    const signature = JSON.stringify([sessions, SC_I18N.lang]);  // the dates are written in the language of the page
    if (signature === lastCoursePayload) return;
    lastCoursePayload = signature;
    byId('course-guide').classList.toggle('hidden', currentUser.role !== 'lecturer' || sessions.length > 0);
    byId('past-lectures-heading').closest('.panel').classList.toggle('no-lectures', currentUser.role === 'lecturer' && !sessions.length);
    const active = sessions.filter(s => s.is_active);
    const finished = sessions.filter(s => !s.is_active);
    sessions.forEach(session => lectureNumbers.set(session.id, session.number));
    showLiveLecture(active[0] || null);
    byId('btn-course-attendance').classList.toggle('hidden', currentUser.role !== 'lecturer' || !finished.length);
    const render = (container, items, isLive) => {
      container.replaceChildren();
      if (!items.length) {
        if (!isLive) container.innerHTML = '<div class="course-empty">No lectures yet. They appear here when they end.</div>';
        return;
      }
      items.forEach(session => {
        const row = document.createElement('div');
        row.className = 'lecture-row';
        row.dataset.sessionId = session.id;
        const tile = document.createElement('button');
        tile.type = 'button';
        tile.className = `lecture-tile${isLive ? ' live' : ''}`;
        const mark = makeNode('span', 'lecture-mark', isLive ? '●' : String(session.number)), text = makeNode('span', 'lecture-tile-text');
        const name = session.title ? userText('strong', '', session.title) : makeNode('strong', '', `Lecture #${session.number}`);
        const line = makeNode('small', '', isLive ? 'Click to enter' : '');
        if (!isLive) {
          line.append(userText('span', '', new Date(session.started_at).toLocaleDateString(pageLocale(), {dateStyle: 'medium'})));
          if (session.has_summary) line.append(' · ', makeNode('span', '', 'With a summary'));
        }
        text.append(name, line);
        const main = makeNode('span', 'lecture-tile-main'), end = makeNode('span', 'lecture-end');
        main.append(mark, text);
        if (session.missed) end.append(makeNode('span', 'assignment-chip todo', 'Missed'));
        if (!isLive) end.append(makeNode('span', 'lecture-status', 'Finished'));
        end.append(makeNode('span', 'lecture-chevron', '›'));
        tile.append(main, end);
        tile.addEventListener('click', () => openSessionView(session.id, isLive));
        row.appendChild(tile);
        if (!isLive && currentUser.role === 'lecturer') {
          const remove = makeButton('row-remove lecture-remove', '', () => deleteLecture(session.id, session.title));
          remove.title = 'Delete lecture';
          remove.setAttribute('aria-label', `Delete ${session.title || `Lecture #${session.number}`}`);
          row.appendChild(remove);
        }
        container.appendChild(row);
      });
    };
    render(live, active, true);
    render(past, finished, false);
  } catch (error) {
    if (!currentUser || lastCoursePayload) return;  // keep the last list during a short network problem
    past.innerHTML = '<div class="course-empty">Could not load lecture history.</div>';
  }
}

// One main button: to enter the lecture that is running, or to prepare the next one (drafts.js).
function showLiveLecture(session) {
  const staff = currentUser.role === 'lecturer', open = byId('btn-open-live');
  byId('live-now').classList.toggle('hidden', !session);
  open.classList.toggle('hidden', !session);
  byId('btn-new-lecture').classList.toggle('hidden', Boolean(session) || !staff);
  open.onclick = () => openSessionView(session.id, true);
}
