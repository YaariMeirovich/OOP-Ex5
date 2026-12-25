/* The shell of the site: shared state, server calls, courses, the lecture page, dialogs and refresh.
   Each other area has its own file. All files share one page, so app.js loads first. */

let currentUser = null;
let currentCourseId = null;
let currentSessionId = null;
let currentAssignmentId = null;
let currentCourseTitle = '';
let currentCourseDescription = '';
let currentSessionIsActive = false;
let qrInterval = null;
let autoSyncInterval = null;
let lastSyncRun = 0;
let refreshInProgress = false;
let mobilePhotoPath = '';
let lastCoursePayload = '';
// Unread badges on the Questions and Polls tabs. What a user has seen is kept per user and lecture
// in localStorage; anything that was on screen while its tab was open counts as read.
const tabUnread = { forum: [], polls: [] };
function tabSeenKey(kind) { return `sc-seen-${kind}:${(currentUser && currentUser.email) || ''}:${currentSessionId}`; }
function readSeen(kind) { try { return new Set(JSON.parse(localStorage.getItem(tabSeenKey(kind)) || '[]')); } catch (e) { return new Set(); } }
function saveSeen(kind, seen) { try { localStorage.setItem(tabSeenKey(kind), JSON.stringify([...seen].slice(-3000))); } catch (e) {} }
function collectUnread(kind, items) {
  const keys = [];
  (items || []).forEach(item => {
    if (kind === 'forum') {
      keys.push(`p${item.id}`);
      (item.replies || []).forEach((r, i) => keys.push(`p${item.id}r${r.id != null ? r.id : i}`));
    } else {
      keys.push(`poll${item.poll_id}`);
      (item.comments || []).forEach((c, i) => keys.push(`poll${item.poll_id}c${c.id != null ? c.id : i}`));
    }
  });
  tabUnread[kind] = keys;
  updateTabBadges();
}
// Open and really on the screen: on many pages the questions are open, but below what a person looks at.
function inFront(list) {
  const {top, bottom} = list.getBoundingClientRect();
  return top < window.innerHeight - 120 && bottom > 120;
}
function updateTabBadges() {
  const inSession = !byId('session-view-section').classList.contains('hidden') && document.visibilityState !== 'hidden';
  [['forum', 'tab-forum'], ['polls', 'tab-polls']].forEach(([kind, tabId]) => {
    const tab = byId(tabId);
    if (!tab) return;
    let count = 0;
    if (currentUser && currentSessionId && (kind === 'forum' || currentUser.role === 'student')) {
      const seen = readSeen(kind);
      const keys = tabUnread[kind] || [];
      if (inSession && tab.classList.contains('active') && inFront(byId(kind === 'forum' ? 'session-forum-posts' : 'session-polls-list'))) {
        if (keys.some(k => !seen.has(k))) { keys.forEach(k => seen.add(k)); saveSeen(kind, seen); }
      } else count = keys.filter(k => !seen.has(k)).length;
    }
    let badge = tab.querySelector('.tab-badge');
    if (!badge) {
      badge = document.createElement('span');
      badge.className = 'tab-badge';
      badge.setAttribute('data-no-translate', '');
      tab.appendChild(badge);
    }
    badge.textContent = count > 99 ? '99+' : String(count);
    badge.classList.toggle('hidden', count === 0);
  });
}
document.addEventListener('visibilitychange', () => { if (currentUser) updateTabBadges(); });
let badgeTimer = null;
window.addEventListener('scroll', () => { badgeTimer ||= setTimeout(() => { badgeTimer = null; if (currentUser && currentSessionId) updateTabBadges(); }, 200); }, {passive: true});
// Coming back to the home page shows at once which lecture is live.
window.addEventListener('focus', () => { if (currentUser && !byId('dashboard-section').classList.contains('hidden')) loadCourses(); });
let qrIsEnabled = true;
let tabToChoose = false;  // a live lecture just opened and nobody chose a tab yet

/* One entry point for server calls. The session cookie identifies the user, so no call sends an email or role.
   Errors carry .status and, when the server sends one, a stable .code (for example QR_EXPIRED). */
let failedLoads = 0;  // most loaders keep the old content after an error, so "Refresh" looks here
async function api(path, {method = 'GET', json, form} = {}) {
  const options = {method, cache: 'no-store'};
  if (json !== undefined) { options.body = JSON.stringify(json); options.headers = {'Content-Type': 'application/json'}; }
  if (form) options.body = form;
  let response;
  try { response = await fetch(path, options); }
  catch (e) { if (method === 'GET') failedLoads++; throw new Error(OFFLINE); }  // no .status: the server never answered
  const data = await response.json().catch(() => ({}));
  if (response.ok) { hideToast(OFFLINE); return data; }
  if (method === 'GET' && response.status >= 500) failedLoads++;
  throw apiError(response.status, data.detail);
}
function apiError(status, detail) {
  // detail is text, {code, message}, or (422) a list of field problems that is not meant for people.
  const text = typeof detail === 'string' ? detail : detail && detail.message;
  const error = new Error(text || (status >= 500 ? 'Something went wrong on the server. Please try again.'
    : 'Please check what you entered and try again.'));
  error.status = status;
  error.code = (detail && detail.code) || null;
  if (status === 401 && currentUser) sessionExpired();
  return error;
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[char]));
}

document.addEventListener('DOMContentLoaded', () => {
  const dropZone = byId('drop-zone');
  const fileInput = byId('student-file-upload');
  const otpInput = byId('otp-input');
  byId('email-input').addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.repeat) { event.preventDefault();
      if (byId('otp-box').classList.contains('hidden') || loginEmail() !== otpEmail) requestOtp(); else verifyOtp(); }
  });
  otpInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.repeat) { event.preventDefault(); verifyOtp(); }
  });
  otpInput.addEventListener('input', () => { otpInput.value = otpInput.value.replace(/\D/g, '').slice(0, 8); });
  dropZone.addEventListener('click', (event) => { if (event.target !== fileInput) fileInput.click(); });
  dropZone.addEventListener('dragover', (event) => { event.preventDefault(); dropZone.classList.add('dragging'); });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragging'));
  dropZone.addEventListener('drop', (event) => { event.preventDefault(); dropZone.classList.remove('dragging'); addPendingFiles(event.dataTransfer.files); });
  fileInput.addEventListener('change', () => { addPendingFiles(fileInput.files); fileInput.value = ''; });
  readCheckinLink();
  loadServerFeatures();
  restoreSession();
});

/* ---- Attendance link: the QR on the board is <site>/#checkin=<lecture>.<code>, so a phone's own camera can open it ---- */
let pendingCheckin = null;
function readCheckinLink() {
  const match = location.hash.match(/^#checkin=(\d+)\.(\d{4,12})$/);
  if (!match) return;
  pendingCheckin = {sessionId: Number(match[1]), code: `QR-${match[2]}`};
  history.replaceState(null, '', location.pathname);  // the code must not stay in the address bar or history
}
async function openCheckinLink() {
  if (!pendingCheckin || !currentUser) return;
  const {sessionId, code} = pendingCheckin;
  pendingCheckin = null;
  try {
    const status = await openLecture(sessionId);
    if (currentUser.role !== 'student') return;
    if (status.is_active) checkInFromLink(sessionId, code);
    else showToast('This lecture has already ended.', true);
  } catch (error) {
    // Not enrolled: the check-in card explains what to do next, which a toast cannot.
    if (error.status === 403 && currentUser?.role === 'student') checkInFromLink(sessionId, code);
    else showToast(error.message, true);
  }
}
window.addEventListener('hashchange', () => { readCheckinLink(); openCheckinLink(); });

/* Page events for the other files. sc:leave also comes before every new page, and on sign-out. */
function announcePage(name, detail = {}) { document.dispatchEvent(new CustomEvent(name, {detail})); }
function announceCourse() { announcePage('sc:course', {courseId: currentCourseId, role: currentUser.role}); }

// A page that is loaded again opens the lecture that was on the screen (sign-in.js).
function rememberLecture(sessionId) {
  try { if (sessionId) sessionStorage.setItem('smartclass-lecture', sessionId); else sessionStorage.removeItem('smartclass-lecture'); } catch (e) {}
}

/* Back and Forward move between the pages of the app, and a reload opens the same page again. The address stays the
   same: history.state holds the page, and the server still decides what this person may open. */
let turns = 0;  // counts the pages that were opened, so a slow answer never replaces a newer page
function rememberPage(page) {
  const before = history.state?.page;
  const which = ({home, course, lecture, assignment}) => JSON.stringify([home, course, lecture, assignment]);
  if (before && which(before) === which(page)) {  // also after Back and a reload: the browser is already there
    if (page.title) history.replaceState({...history.state, page}, '');  // the name may be known only now
    return;
  }
  history[before ? 'pushState' : 'replaceState']({page, who: currentUser.email}, '');
}
async function openPage({page, place} = {}) {
  try {
    if (page?.lecture) { await openLecture(page.lecture); returnToPlace(place); }
    else if (page?.course) openCourseView(page.course, page.title, page.about);
    else if (page?.assignment) {
      currentCourseId = page.of; currentCourseTitle = page.title; currentCourseDescription = page.about;
      openAssignmentView(page.assignment, page.name);
    } else goHome();
  } catch (error) { history.replaceState(null, ''); goHome(); showToast(error.message, true); }
}
let lastState = null;  // the history entry of the page on the screen
window.addEventListener('popstate', event => {
  if (!currentUser) return;
  toggleNotificationPanel(false);
  if (document.querySelector('.join-overlay:not(.hidden)') && lastState) {  // Back closes an open window, and the page under it stays
    history.pushState(lastState, '');
    return closeWindows();
  }
  if (event.state?.page && event.state.who === currentUser.email) openPage(event.state);
  else if (event.state?.page) { history.replaceState(null, ''); goHome(); }  // a page of somebody else who used this tab
});

/* A reload or Back in a lecture that ended also returns to its slide, tab and question. */
function rememberPlace(change) {
  const state = history.state;
  if (!state?.page?.lecture || state.page.lecture !== currentSessionId || currentSessionIsActive) return;
  const place = {...state.place, ...change};
  if (JSON.stringify(place) !== JSON.stringify(state.place)) history.replaceState(lastState = {...state, place}, '');
}
function returnToPlace(place) {
  if (!place || currentSessionIsActive) return;
  if (place.tab) setSessionTab(place.tab);
  if (place.slide > 1) SCLive.show(place.slide);
  if (place.question) showQuestion(place.question);
  else if (place.poll) showPoll(place.poll);
  else if (place.slide > 1) document.addEventListener('sc:view', () => bringIntoView(() => byId('live-stage')), {once: true});
}
document.addEventListener('sc:view', ({detail}) => { if (detail.slide) rememberPlace({slide: detail.slide}); });

function hideAllSections() {
  turns += 1;
  queueMicrotask(() => { lastState = history.state; });  // once the caller has remembered its page
  rememberLecture(null);
  announcePage('sc:leave');
  if (!byId('camera-overlay').classList.contains('hidden')) closeClassCamera();
  window.SCLive?.close();
  requestAnimationFrame(updateSideNav);
  if (qrInterval) { clearInterval(qrInterval); qrInterval = null; }
  ['dashboard-section', 'course-view-section', 'session-view-section', 'assignment-view-section'].forEach(id => byId(id).classList.add('hidden'));
  stopCameraScanner();
  queueMicrotask(startNewPageAtTop);  // once the caller has shown its section
}

/* A new page starts at its top. The same page drawn again (a lecture that just ended) keeps its place. */
let shownPage = '';
const shownSection = () => ['dashboard-section', 'course-view-section', 'session-view-section', 'assignment-view-section']
  .find(id => !byId(id).classList.contains('hidden'));
function showPageTitle() {
  const name = {'dashboard-section': 'My courses', 'course-view-section': currentCourseTitle, 'session-view-section': currentCourseTitle,
    'assignment-view-section': byId('assignment-view-title').textContent}[shownSection()];
  document.title = name ? `${SC_I18N.t(name)} · SmartClass Live` : 'SmartClass Live';
}
function startNewPageAtTop() {
  const section = shownSection();
  const page = JSON.stringify([section, currentCourseId, currentSessionId, currentAssignmentId]);
  if (page !== shownPage) {
    window.scrollTo({top: 0, behavior: 'instant'});
    const heading = section && byId(section).querySelector('h1');
    // Keyboard and screen reader users start at the title of the new page.
    if (heading && shownPage && (document.activeElement === document.body || !document.activeElement?.offsetParent)) {
      heading.tabIndex = -1;
      heading.focus({preventScroll: true});
    }
  }
  showPageTitle();
  shownPage = page;
}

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
  byId('assignment-studio').classList.add('hidden');
  showCourseDetails(title || currentCourseTitle || '', description);
  byId('course-code-value').textContent = courseId;
  const isLecturer = currentUser.role === 'lecturer';
  byId('course-view-section').dataset.role = currentUser.role;
  byId('course-code').classList.toggle('hidden', !isLecturer);
  document.querySelector('#course-tabs [data-go="students"]').classList.toggle('hidden', !isLecturer);
  document.querySelector('#course-tabs [data-go="practice"]').classList.toggle('hidden', isLecturer);
  showCourseParts(false);
  if (tabOfCourse !== courseId) showCourseTab('lectures');
  tabOfCourse = courseId;
  showLiveLecture(null);
  ['btn-rename-course', 'btn-delete-course'].forEach(id => byId(id).classList.toggle('hidden', !isLecturer));
  byId('btn-create-assignment').classList.toggle('hidden', !isLecturer);
  announceCourse();
  await Promise.all([loadRealSessionsForCourse(), loadAssignmentsForCourse(), loadCourseStudents(), loadJoinRequests(), verifyCurrentCourseAccess()]);
  await markCourseNotificationsRead(courseId);
}

// A student finds the practice and the assignments of the course also in the bar of a lecture.
function showCourseParts(inLecture) {
  for (const [id, name] of [['practice', 'practice'], ['course-assignments', 'work']]) {
    const place = document.querySelector(inLecture ? `.session-extras-grid [data-panel="${name}"]` : `.course-place[data-place="${name}"]`);
    if (byId(id).parentElement !== place) place.append(byId(id));
  }
}
// Empties the lists when another course comes to the screen.
function prepareCourseLists(courseId) {
  if (byId('assignments-list').dataset.courseId === courseId) return;
  ['live-sessions-list', 'past-sessions-list', 'assignments-list'].forEach(id => byId(id).replaceChildren());
  byId('assignments-list').dataset.courseId = courseId;
  delete byId('assignments-list').dataset.signature;
}

// One part of the course at a time. Coming back to the same course opens the part that was on the screen.
let tabOfCourse = null;
function showCourseTab(name) {
  document.querySelectorAll('.course-place').forEach(place => { place.hidden = place.dataset.place !== name; });
  document.querySelectorAll('#course-tabs button').forEach(button => {
    if (button.dataset.go === name) button.setAttribute('aria-current', 'true'); else button.removeAttribute('aria-current');
  });
  byId('course-view-section').dataset.place = name;
  announcePage('sc:course-tab', {name});
}

function showCourseDetails(title, description) {
  currentCourseTitle = title;
  currentCourseDescription = description || '';
  byId('current-course-title').textContent = byId('current-course-title').title = title;
  byId('course-description-text').textContent = currentCourseDescription;
  byId('course-description-text').classList.toggle('hidden', !currentCourseDescription);
}

async function copyCurrentCourseId(button = document.querySelector('.course-code-copy')) {
  if (!currentCourseId) return;
  try {
    await navigator.clipboard.writeText(currentCourseId);
    const before = button.innerHTML;
    button.textContent = '✓ Copied';
    setTimeout(() => { if (button) button.innerHTML = before; }, 1400);
  } catch (error) { window.prompt('Copy course code:', currentCourseId); }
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
    if (!students.length) { container.innerHTML = '<div class="course-empty">No students yet. Add them by email or share the course code.</div>'; return; }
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
  if (!approve && !confirm(`Decline the request of ${request.name}?`)) return;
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
function addStudents() {
  const courseId = currentCourseId;
  ask({title: 'Add students by email', label: 'Paste one email or many', submit: 'Add students', many: true,
    note: 'Whoever has no account yet joins the course by signing in with this email. No message is sent.',
    choices: currentUser.public ? [1, 2, 3, 4, 5].map(n => [`Test Learner ${n}`, `learner${n}@${currentUser.email.split('@')[1]}`]) : [],
    save: async text => {
      const emails = [...new Set((text.match(EMAILS) || []).map(email => email.toLowerCase()))];
      if (!emails.length) throw new Error('No email address was found in this text.');
      const {added, already, waiting, refused} = await api(`/api/courses/${encodeURIComponent(courseId)}/students`, {method: 'POST', json: {emails}});
      await Promise.all([loadCourseStudents(), loadJoinRequests()]);
      const done = added.length + waiting.length;
      if (refused.length) throw new Error(`These could not be added: ${refused.join(', ')}`);
      showToast(!done ? 'They are already in the course' : done === 1 ? '✓ 1 student added' : `✓ ${done} students added`);
      if (already.length) console.info('Already in the course:', already.length);
    }});
}

async function removeCourseStudent(email) {
  if (!confirm(`Remove ${email} from this course?`)) return;
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/students/${encodeURIComponent(email)}`, {method: 'DELETE'});
    await loadCourseStudents();
    showToast('Student removed successfully');
  } catch (error) { showToast(error.message, true); }
}

async function loadCourses() {
  try {
    const [courses, waiting] = await Promise.all([api('/api/courses'), currentUser?.role === 'student' ? api('/api/join-requests').catch(() => []) : []]);
    showWaitingRequests(waiting);
    if (currentUser) { renderCoursesList(courses); showLiveAtHome(courses); announcePage('sc:courses', {courses}); }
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
        <p>${isLecturer ? 'Create the first one with the button “New course”.' : 'Your lecturer can add you by email, or give you a course code for “Join a course”.'}</p>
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
    card.dataset.courseId = course.course_id || '';
    card.querySelector('.course-title').textContent = course.title || 'Untitled course';
    if (course.live) {
      const footer = card.querySelector('.course-card-footer'), name = document.createElement('bdi');
      const lecture = document.createElement('span');
      card.classList.add('is-live');
      name.textContent = course.live.title || `Lecture #${course.live.number}`;
      if (course.live.title) name.setAttribute('data-no-translate', '');
      name.dir = 'auto';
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
  ask({title: 'New course', label: 'Course name', submit: 'Create course', maxLength: 100, save: async title => {
    const course = await api('/api/courses', {method: 'POST', json: {title}});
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
  const confirmed = confirm(`Delete "${course.title}" (${course.course_id})?\nThis will also delete its lectures, assignments, and related course data. This action cannot be undone.`);
  if (!confirmed) return;
  try {
    await api(`/api/courses/${encodeURIComponent(course.course_id)}`, {method: 'DELETE'});
    showToast('Course deleted');
    if (currentCourseId === course.course_id) goHome(); else await loadCourses();
  } catch (error) { showToast(error.message, true); }
}

function deleteCurrentCourse() { deleteCourse({course_id: currentCourseId, title: currentCourseTitle}); }

/* ---- Dialogs: focus moves in, Tab stays inside, and closing returns to the button that opened it ---- */
let dialogOpener = null;
function openDialog(id, focusId) {
  dialogOpener = document.activeElement;
  byId(id).classList.remove('hidden');
  byId(focusId).focus();
}
function closeDialog(id) {
  if (byId(id).classList.contains('hidden')) return;
  byId(id).classList.add('hidden');
  if (dialogOpener && dialogOpener.isConnected) dialogOpener.focus();
  dialogOpener = null;
}
document.addEventListener('keydown', event => {
  const dialog = event.key === 'Tab' && document.querySelector('.join-overlay:not(.hidden)');
  if (!dialog) return;
  const items = [...dialog.querySelectorAll('button, input, textarea, select, a[href]')].filter(el => !el.disabled && el.offsetParent);
  if (!items.length) return;
  const first = items[0], last = items[items.length - 1], inside = dialog.contains(document.activeElement);
  if (event.shiftKey ? (!inside || document.activeElement === first) : (!inside || document.activeElement === last)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
});

/* One field in a window of the page. save(value) may throw: then the window stays open, with the reason beside the field. */
let askSave = null;
let askInput = 'ask-input';
function ask({title, label, submit, note = '', value = '', maxLength = 5000, many = false, choices = [], save}) {
  askInput = many ? 'ask-lines' : 'ask-input';
  const input = byId(askInput);
  ['ask-input', 'ask-lines'].forEach(id => { byId(id).hidden = byId(id).disabled = id !== askInput; });
  byId('ask-label').htmlFor = askInput;
  byId('ask-note').textContent = note;
  byId('ask-title').textContent = title;
  byId('ask-label').textContent = label;
  byId('ask-submit').textContent = submit;
  byId('ask-error').textContent = '';
  Object.assign(input, {maxLength, value});
  byId('ask-choices').classList.toggle('hidden', !choices.length);
  byId('ask-choices').replaceChildren(...choices.map(([name, email]) => {
    const button = Object.assign(document.createElement('button'), {type: 'button', className: 'btn btn-quiet btn-sm', textContent: name});
    button.addEventListener('click', () => { input.value = [input.value.trim(), email].filter(Boolean).join('\n'); byId('ask-submit').focus(); });
    return button;
  }));
  askSave = save;
  openDialog('ask-overlay', askInput);
  if (value) input.select();
}
function closeAsk() { askSave = null; closeDialog('ask-overlay'); }
byId('ask-form').addEventListener('submit', async event => {
  event.preventDefault();
  const save = askSave, value = byId(askInput).value.trim(), button = byId('ask-submit');
  if (!save || !value || button.disabled) return;
  button.disabled = true;
  byId('ask-error').textContent = '';
  try {
    await save(value);
    if (askSave === save) closeAsk();
  } catch (error) { if (askSave === save) byId('ask-error').textContent = error.message; }
  finally { button.disabled = false; }
});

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
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') closeWindows();
});
function closeWindows() {
  closeCourseMenu();
  closeAsk();
  closeJoinCourseDialog();
  closeEditAssignment();
  closeSubmitPopup();
  toggleNotificationPanel(false);
  hidePhoneQrLarge();
  if (!byId('camera-overlay').classList.contains('hidden')) closeClassCamera();
}

async function loadRealSessionsForCourse() {
  const live = byId('live-sessions-list');
  const past = byId('past-sessions-list');
  const courseId = currentCourseId;
  if (!past.childElementCount) past.innerHTML = '<div class="course-empty">Loading lecture history…</div>';
  try {
    const sessions = await api(`/api/courses/${encodeURIComponent(courseId)}/sessions`);
    if (courseId !== currentCourseId) return;
    const signature = JSON.stringify(sessions);
    if (signature === lastCoursePayload) return;
    lastCoursePayload = signature;
    byId('course-guide').classList.toggle('hidden', currentUser.role !== 'lecturer' || sessions.length > 0);
    byId('past-lectures-heading').closest('.panel').classList.toggle('hidden', currentUser.role === 'lecturer' && !sessions.length);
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
        tile.innerHTML = `<span class="lecture-tile-main"><span class="lecture-mark">${isLive ? '●' : Number(session.number)}</span><span class="lecture-tile-text"><strong dir="auto"${session.title ? ' data-no-translate' : ''}>${session.title ? escapeHtml(session.title) : (isLive ? `Lecture #${Number(session.number)} is live` : `Lecture #${Number(session.number)}`)}</strong><small>${isLive ? 'Click to enter' : `<span data-no-translate>${escapeHtml(new Date(session.started_at).toLocaleDateString(pageLocale(), {dateStyle: 'medium'}))}</span>${session.has_summary ? ' · <span>With a summary</span>' : ''}`}</small></span></span><span class="lecture-end"><span class="lecture-status">${isLive ? 'Live' : 'Finished'}</span><span class="lecture-chevron">›</span></span>`;
        tile.addEventListener('click', () => openSessionView(session.id, isLive));
        row.appendChild(tile);
        if (!isLive && currentUser.role === 'lecturer') {
          const name = session.title || `Lecture #${session.number}`, remove = makeButton('row-remove lecture-remove', '', () => deleteLecture(session.id, session.title));
          remove.title = 'Delete lecture';
          remove.setAttribute('aria-label', `Delete ${name}`);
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

// One main button: to enter the lecture that is running, or to start one.
function showLiveLecture(session) {
  const staff = currentUser.role === 'lecturer', open = byId('btn-open-live');
  byId('live-now').classList.toggle('hidden', !session);
  open.classList.toggle('hidden', !session);
  byId('btn-start-session').classList.toggle('hidden', Boolean(session) || !staff);
  open.onclick = () => openSessionView(session.id, true);
}
async function startSession() {
  if (!currentCourseId) return;
  const btn = byId('btn-start-session');
  btn.disabled = true;
  try {
    const data = await api('/api/sessions/start', {method: 'POST', json: {course_id: currentCourseId}});
    openSessionView(data.session_id, true);
    if (data.already_active) showToast('This lecture is still live. End it before you start a new one.');
  } catch (error) { showToast(error.message, true); }
  finally { btn.disabled = false; }
}

// Opens a lecture when only its number is known (notification or attendance link).
async function openLecture(sessionId) {
  const turn = ++turns;
  const status = await api(`/api/sessions/${sessionId}/status`);
  // Another page was opened while this one was loading: whoever waits for this lecture has nothing left to do.
  if (turn !== turns) return new Promise(() => {});
  currentCourseId = status.course_id;
  currentCourseTitle = status.course_title;
  currentCourseDescription = '';
  lectureNumbers.set(status.session_id, status.number);
  openSessionView(sessionId, status.is_active);
  setLectureTitle(status.title);
  if (status.is_active && currentUser.role === 'student') renderStudentAttendance(status);  // a student who checked in goes straight in
  return status;
}

function openSessionView(sessionId, isActive) {
  const again = currentSessionId === Number(sessionId), ended = again && currentSessionIsActive && !isActive;
  const question = byId('session-forum-input'), writing = ended && document.activeElement === question && question.value.trim();
  const staying = ended && ['practice', 'work'].find(name => name === activeSessionTab());
  hideAllSections();
  rememberLecture(sessionId);
  rememberPage({lecture: Number(sessionId)});
  currentSessionId = Number(sessionId);
  currentSessionIsActive = Boolean(isActive);
  tabUnread.forum = []; tabUnread.polls = [];
  byId('session-view-section').classList.remove('hidden');
  setLectureTitle(null);
  byId('btn-rename-lecture').classList.toggle('hidden', currentUser.role !== 'lecturer');
  byId('session-course-name').textContent = currentCourseTitle || '';
  if (currentUser.role === 'student') { prepareCourseLists(currentCourseId); showCourseParts(true); }
  const tabs = SESSION_TABS[currentUser.role][isActive ? 'live' : 'after'];
  showSessionTabs(tabs);
  // When the lecture ends, a student who is practicing, and whoever is writing a question, stays there.
  setSessionTab(writing ? 'forum' : staying || tabs[0]);
  byId('session-view-section').dataset.role = currentUser.role;
  letIn(!isActive || currentUser.role !== 'student');  // a student waits for the status, see scanner.js
  byId('student-active-tools').classList.remove('is-skipped');
  tabToChoose = Boolean(isActive) && currentUser.role === 'student';  // an open poll comes first, see discussion.js
  const composer = document.querySelector('.forum-composer'), staff = currentUser.role === 'lecturer';
  // A student comes here to ask, a lecturer to answer.
  if (staff) byId('session-forum-posts').after(composer, byId('forum-name-note')); else byId('forum-filters').before(composer, byId('forum-name-note'));
  if (writing) question.focus({preventScroll: true});  // hiding and moving it took the keyboard away
  byId('student-active-tools').classList.toggle('hidden', !isActive || currentUser.role !== 'student');
  byId('lecturer-active-tools').classList.toggle('hidden', !isActive || currentUser.role !== 'lecturer');
  byId('session-attendance-summary').classList.toggle('hidden', currentUser.role !== 'lecturer' || Boolean(isActive));  // during a live lecture the steps show these numbers
  byId('btn-create-poll').classList.toggle('hidden', currentUser.role !== 'lecturer');
  byId('poll-time-window').classList.toggle('hidden', isActive);
  byId('poll-compose-form').classList.add('hidden');
  byId('summary-editor-box').classList.toggle('hidden', currentUser.role !== 'lecturer');
  byId('session-header').classList.toggle('live', Boolean(isActive));
  byId('btn-delete-lecture').classList.toggle('hidden', Boolean(isActive) || currentUser.role !== 'lecturer');
  ['btn-project', 'btn-end-lecture'].forEach(id => byId(id).classList.toggle('hidden', !isActive || currentUser.role !== 'lecturer'));
  showCheckinNames(false);
  byId('lecturer-active-tools').dataset.stage = '';
  byId('session-status-text').textContent = isActive
    ? '● Live now' : 'This lecture has ended';
  showConnection(null);
  if (isActive && currentUser.role === 'lecturer') {
    qrIsEnabled = true;
    updateQrToggleUI();
    mobilePhotoPath = '';
    byId('mobile-photo-link').textContent = 'Preparing phone link…';
    refreshQrCode();
    qrInterval = setInterval(tickQrTimer, 200);
    loadMobilePhotoUrl();
  }
  loadSessionForum();
  loadSessionPolls();
  resetSummaryPanel();
  loadSessionSummary();
  resumeSummaryJobIfRunning();
  if (currentUser.role === 'lecturer') loadLecturerLiveState();
  else if (isActive) { byId('student-active-tools').classList.remove('is-done'); byId('student-checkin-controls').classList.remove('hidden'); byId('student-attendance-closed').classList.add('hidden'); }
  refreshSessionStatus();  // title, attendance state, and whether the lecture is really still live
  window.SCLive?.open(currentSessionId);
  announcePage('sc:lecture', {sessionId: currentSessionId, courseId: currentCourseId, role: currentUser.role, isActive: currentSessionIsActive});
  byId('btn-end-lecture').disabled = false;
  if (again) setTimeout(() => {  // the lecture ended, and its live tools are gone
    focusIfLost(byId('lecture-title'));
    // The desk after class is another page for the lecturer. A student keeps the place.
    if (ended && currentUser?.role === 'lecturer') window.scrollTo({top: 0, behavior: 'instant'});
  }, 0);
}

/* Live updates over the lecture's WebSocket (live.js). Asking the server every few seconds stays as a slower safety net. */
function showConnection(connected) {
  const node = byId('live-connection');
  node.classList.toggle('hidden', connected === null || !currentSessionIsActive);
  node.classList.toggle('lost', connected === false);
  node.textContent = connected ? 'Live updates' : 'Reconnecting…';
}
document.addEventListener('sc:connection', event => {
  if (event.detail.connected) hideToast(OFFLINE);  // no longer true
  if (currentSessionId) showConnection(Boolean(event.detail.connected));
});
document.addEventListener('sc:state', event => {
  const {state, prev} = event.detail;
  if (!currentUser || state.session_id !== currentSessionId) return;
  if (state.is_active !== currentSessionIsActive) return void refreshSessionStatus();
  const renumbered = lectureNumbers.get(state.session_id) !== state.number;
  lectureNumbers.set(state.session_id, state.number);
  if (renumbered || (state.title || null) !== currentLectureTitle) setLectureTitle(state.title);
  if (prev && state.summary_rev !== prev.summary_rev) loadSessionSummary();
});

/* Rename course / lecture: the title becomes an input in place (Enter saves, Esc cancels) */
let currentLectureTitle = null;
const lectureNumbers = new Map();  // the place of each lecture in its course
const lectureNumber = id => lectureNumbers.get(id) || '';
function setLectureTitle(title) {
  currentLectureTitle = title || null;
  byId('view-session-id').textContent = lectureNumber(currentSessionId);
  byId('lecture-title-custom').textContent = title || '';
  byId('lecture-title-custom').classList.toggle('hidden', !title);
  byId('lecture-title-default').classList.toggle('hidden', Boolean(title));
  updateSideNav();
}
function editTitleInPlace(heading, currentValue, placeholder, save) {
  const row = heading.parentElement;
  if (row.querySelector('.title-edit')) return;
  const form = document.createElement('form'); form.className = 'title-edit';
  const input = document.createElement('input'); input.value = currentValue; input.placeholder = placeholder; input.maxLength = 200; input.dir = 'auto'; input.setAttribute('aria-label', heading.id === 'lecture-title' ? 'Lecture name' : 'Course name');
  const ok = document.createElement('button'); ok.type = 'submit'; ok.className = 'btn btn-ink btn-sm'; ok.textContent = 'Save';
  const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'btn btn-quiet btn-sm'; cancel.textContent = 'Cancel';
  const close = () => { form.remove(); row.classList.remove('editing'); };
  cancel.onclick = close;
  input.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } });
  form.onsubmit = async (e) => {
    e.preventDefault(); ok.disabled = true;
    try { await save(input.value.trim()); close(); } catch (err) { showToast(err.message, true); ok.disabled = false; }
  };
  form.append(input, ok, cancel);
  row.classList.add('editing'); row.appendChild(form);
  input.focus(); input.select();
}
function renameCurrentCourse() {
  editTitleInPlace(byId('current-course-title'), currentCourseTitle, 'Course name', async (title) => {
    if (!title) throw Error('Course name cannot be empty.');
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}`, {method: 'PATCH', json: {title}});
    showCourseDetails(title, currentCourseDescription);
    lastDashboardPayload = '';
    renderSideCourses(sideCourses.map(c => c.course_id === currentCourseId ? {...c, title: currentCourseTitle} : c));
    showToast('✓ Course renamed');
  });
}
function renameCurrentLecture() {
  editTitleInPlace(byId('lecture-title'), currentLectureTitle || '', `Lecture #${lectureNumber(currentSessionId)}`, async (title) => {
    await api(`/api/sessions/${currentSessionId}`, {method: 'PATCH', json: {title}});
    setLectureTitle(title);
    lastCoursePayload = '';
    showToast(title ? '✓ Lecture renamed' : '✓ Lecture name cleared');
  });
}

// Delete a finished lecture with everything recorded in it (lecturer only).
async function deleteLecture(sessionId, title, fromLecturePage = false) {
  if (!currentUser || currentUser.role !== 'lecturer') return;
  if (!confirm(`${title ? `Delete the lecture "${title}"?` : `Delete lecture #${lectureNumber(sessionId)}?`}\n\nIts slides, attendance, questions, polls and summary will be removed. This cannot be undone.`)) return;
  try {
    await api(`/api/sessions/${sessionId}`, {method: 'DELETE'});
    showToast(title ? `The lecture "${title}" was deleted` : `Lecture #${lectureNumber(sessionId)} deleted`);
    lastCoursePayload = '';
    if (fromLecturePage) goBackToCourse();
    else loadRealSessionsForCourse();
  } catch (error) { showToast(error.message, true); }
}

function deleteCurrentLecture() { if (currentSessionId) deleteLecture(currentSessionId, currentLectureTitle, true); }

function goBackToCourse() {
  openCourseView(currentCourseId, currentCourseTitle, currentCourseDescription);
}

// Messages pop up at the bottom of the screen so they are visible on every screen size
// (the small header label is hidden on phones and narrow windows).
let toastTimer = null;
function showToast(message, isError = false) {
  let node = byId('app-toast');
  if (!node) {
    node = document.createElement('div');
    node.id = 'app-toast';
    node.setAttribute('role', 'status');
    node.setAttribute('aria-live', 'polite');
    node.onclick = () => node.classList.remove('show');
    document.body.appendChild(node);
  }
  node.textContent = String(message);
  node.classList.toggle('error', Boolean(isError));
  node.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('show'), isError ? 7000 : 3800);
  shownToast = String(message);
}
// Takes back a message that is no longer true, unless another one replaced it.
let shownToast = '';
const OFFLINE = 'Unable to reach SmartClass. Please try again.';
function hideToast(message) {
  if (shownToast === message && byId('app-toast')) byId('app-toast').classList.remove('show');
}

/* Progress bar: real upload % (from the browser), then an estimated % while the AI works.
   Gemini does not report its own progress, so the AI part is an estimate that slows down near
   the end and jumps to 100% when the answer arrives. */
function createProgress(holder) {
  holder.classList.remove('hidden');
  holder.innerHTML = '<div class="sc-progress"><div class="sc-progress-track" role="progressbar" aria-label="Progress" aria-valuemin="0" aria-valuemax="100"><div class="sc-progress-fill"></div></div><div class="sc-progress-label"></div></div>';
  const fill = holder.querySelector('.sc-progress-fill'), label = holder.querySelector('.sc-progress-label');
  const box = holder.firstElementChild;
  return {
    set(pct, text) { fill.style.width = `${Math.max(0, Math.min(100, pct))}%`; fill.parentElement.setAttribute('aria-valuenow', Math.round(pct)); label.textContent = text; },
    done(text) { box.classList.add('done'); this.set(100, text); },
    fail(text) { box.classList.add('failed'); label.setAttribute('role', 'alert'); label.textContent = text; }
  };
}

function requestWithProgress({url, method = 'POST', body = null, holder, expectedSeconds = 30,
                              uploadLabel = 'Uploading', aiLabel = 'Gemini is working', doneLabel = 'Done',
                              uploadOnly = false}) {
  const bar = createProgress(holder);
  const hasUpload = body instanceof FormData && [...body.values()].some(v => v instanceof File);
  const uploadShare = hasUpload ? (uploadOnly ? 35 : 30) : 0;
  let ticker = null;
  const startAiEstimate = () => {
    if (ticker) return;
    const start = Date.now();
    const tick = () => {
      const t = (Date.now() - start) / 1000;
      const pct = uploadShare + (95 - uploadShare) * (1 - Math.exp(-t / expectedSeconds));
      bar.set(pct, `${aiLabel}… ${Math.round(pct)}% (estimated)`);
    };
    tick(); ticker = setInterval(tick, 300);
  };
  return new Promise(resolve => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, url);
    xhr.timeout = (uploadOnly ? 30 : 6) * 60 * 1000;
    if (hasUpload) {
      bar.set(0, `${uploadLabel}… 0%`);
      xhr.upload.onprogress = e => {
        if (!e.lengthComputable) return;
        const p = e.loaded / e.total;
        bar.set(p * uploadShare, `${uploadLabel}… ${Math.round(p * 100)}%`);
      };
      xhr.upload.onload = () => { if (uploadOnly) bar.set(uploadShare, `${uploadLabel}… 100%`); else startAiEstimate(); };
    }
    const finish = (ok, status, data) => {
      clearInterval(ticker);
      if (!ok) {  // same rules as api(): detail may be text, {code, message} or a validation list
        const error = apiError(status, data.detail);
        data = {...data, detail: error.message, code: error.code};
        bar.fail(`✕ ${error.message}`);
      }
      else if (!uploadOnly) bar.done(`✓ ${doneLabel} · 100%`);
      resolve({ok, status, data, bar});
    };
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText || '{}'); } catch (e) { data = {detail: `Server error (${xhr.status})`}; }
      if (xhr.status === 413 && !data.detail) data.detail = 'The file is too large for the server';
      finish(xhr.status >= 200 && xhr.status < 300, xhr.status, data);
    };
    xhr.onerror = () => finish(false, 0, {detail: 'Network error — check your connection and try again'});
    xhr.ontimeout = () => finish(false, 0, {detail: 'The server took too long to answer. Try again'});
    xhr.send(body);
    if (!hasUpload && !uploadOnly) startAiEstimate();
  });
}

function startAutoSync() {
  if (autoSyncInterval) clearInterval(autoSyncInterval);
  autoSyncInterval = setInterval(() => {
    if (!currentUser || document.visibilityState === 'hidden') return;
    // Inside a lecture the WebSocket brings changes at once, so polling is only a safety net.
    const liveScreen = currentSessionId && window.SCLive?.connected;
    if (liveScreen && Date.now() - lastSyncRun < 30000) return;
    refreshCurrentView(false);
  }, 5000);
}

async function refreshCurrentView(manual = false) {
  if (!currentUser || refreshInProgress) return;
  refreshInProgress = true;
  lastSyncRun = Date.now();
  // Safety net: a request that never answers must not stop the 5-second sync for good.
  const watchdog = setTimeout(() => { refreshInProgress = false; }, 20000);
  if (manual) { byId('refresh-btn').disabled = true; byId('refresh-btn').classList.add('busy'); }
  try {
    const failedBefore = failedLoads;
    await loadNotifications();
    if (!currentUser) return;
    if (currentCourseId && !(await verifyCurrentCourseAccess())) return;
    const atDashboard = !byId('dashboard-section').classList.contains('hidden');
    const atCourse = !byId('course-view-section').classList.contains('hidden');
    const atSession = !byId('session-view-section').classList.contains('hidden');
    if (atDashboard) await loadCourses();
    else if (atCourse) announceCourse(), await Promise.all([
      loadRealSessionsForCourse(), loadAssignmentsForCourse(), loadCourseStudents(), loadJoinRequests()
    ]);
    else if (atSession) await Promise.all([
      refreshSessionStatus(), loadSessionForum(), loadSessionPolls(),
      currentUser.role === 'lecturer' ? loadLecturerLiveState() : activeSessionTab() === 'work' ? loadAssignmentsForCourse() : null
    ]);
    else if (!byId('assignment-view-section').classList.contains('hidden')) {
      if (!(await verifyCurrentAssignmentExists())) return;
      await Promise.all([currentUser.role === 'lecturer' ? loadAssignmentSubmissions() : loadMyAssignmentSubmission(), loadAssignmentDetails(), loadAssignmentFeedbackForum()]);
    }
    if (manual && failedLoads > failedBefore) showToast('Could not update. Check your connection.', true);
    else if (manual) showToast('✓ Updated now');
  } catch (error) {
    console.error('Auto sync:', error);
    if (manual) showToast('Could not update. Check your connection.', true);
  } finally {
    clearTimeout(watchdog);
    refreshInProgress = false;
    if (manual) { byId('refresh-btn').disabled = false; byId('refresh-btn').classList.remove('busy'); }
  }
}

// Something the user is looking at was deleted: go back to the course (or home if the course is gone too).
function leaveDeletedItem(message) {
  currentSessionId = null;
  currentAssignmentId = null;
  if (currentCourseId) { lastCoursePayload = ''; goBackToCourse(); } else goHome();
  showToast(message, true);
}

async function verifyCurrentCourseAccess() {
  const id = currentCourseId;
  if (!currentUser || !id) return true;
  try {
    const course = await api(`/api/courses/${encodeURIComponent(id)}`);
    if (id === currentCourseId) showCourseDetails(course.title, course.description);
    return true;
  } catch (error) {
    if (!currentUser) return false;
    if (![403, 404].includes(error.status) || id !== currentCourseId) return true; // a network error is not proof of deletion
    lastDashboardPayload = '';
    goHome();
    showToast('This course was deleted or your access was removed.', true);
    return false;
  }
}

async function refreshSessionStatus() {
  const id = currentSessionId;
  if (!id) return;
  try {
    const status = await api(`/api/sessions/${id}/status`);
    if (id !== currentSessionId) return;
    if (status.is_active !== currentSessionIsActive) {
      const writing = document.activeElement === byId('session-forum-input') && byId('session-forum-input').value.trim();
      openSessionView(id, status.is_active);
      if (writing && !status.is_active) return showToast('The lecture has ended. You can still send your question.');
      if (!status.is_active) showToast(currentUser.role === 'lecturer' ? 'The lecture has ended.'
        : 'The lecture has ended. The slides stay here.');
      return;
    }
    if ((status.title || null) !== currentLectureTitle) setLectureTitle(status.title);
    if (currentUser.role === 'student') {
      if (status.is_active) renderStudentAttendance(status);
      SCExceptions.drawStudent(status);
    }
  } catch (error) {
    if (error.status === 404 && id === currentSessionId) leaveDeletedItem('This lecture was deleted by the lecturer.');
    else console.warn('Cannot refresh lecture status:', error);
  }
}

// Side navigation mirrors where the user is: My courses > course > lecture / assignment.
/* Sidebar: "My courses" opens the list of courses under it */
let sideCourses = [];
// In the light look the list is a menu under the top bar. A menu closes by itself, so it is not remembered.
let courseMenuOpen = false;
const coursesAreMenu = () => getComputedStyle(byId('side-course-list')).position === 'absolute';
document.addEventListener('click', event => { if (courseMenuOpen && !event.target.closest('#nav-home')) toggleSideCourses(false); });
document.addEventListener('keydown', event => { if (courseMenuOpen && event.key === 'Escape') { toggleSideCourses(false); byId('nav-home').focus(); } });
function sideCoursesOpen() { if (coursesAreMenu()) return courseMenuOpen; try { return localStorage.getItem('smartclass-side-courses') === 'open'; } catch (e) { return false; } }
function toggleSideCourses(force = null) {
  const open = force === null ? !sideCoursesOpen() : force;
  if (coursesAreMenu()) { courseMenuOpen = open; return updateSideNav(); }
  try { localStorage.setItem('smartclass-side-courses', open ? 'open' : 'closed'); } catch (e) {}
  updateSideNav();
}
function renderSideCourses(courses) {
  sideCourses = Array.isArray(courses) ? courses : [];
  const list = byId('side-course-list');
  list.replaceChildren();
  const all = document.createElement('button');
  all.type = 'button'; all.className = 'side-course side-course-all'; all.textContent = 'All courses';
  all.onclick = () => goHome();
  list.appendChild(all);
  if (!sideCourses.length) {
    const empty = document.createElement('span'); empty.className = 'side-course-empty'; empty.textContent = 'No courses yet';
    list.appendChild(empty);
  }
  sideCourses.forEach(course => {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'side-course'; b.dataset.courseId = course.course_id;
    const name = document.createElement('span'); name.textContent = course.title || 'Untitled course'; name.setAttribute('data-no-translate', '');
    name.dir = 'auto';  // English names inside the Hebrew sidebar are cut at their end, not their start
    b.appendChild(name);
    b.onclick = () => openCourseView(course.course_id, course.title, course.description || '');
    list.appendChild(b);
  });
  if (currentUser?.role === 'lecturer') {  // also from inside a course, where the button of the home page is not on the screen
    const add = document.createElement('button');
    add.type = 'button'; add.className = 'side-course side-course-new'; add.textContent = '+ New course';
    add.onclick = createCourse;
    list.appendChild(add);
  }
  updateSideNav();
}

function updateSideNav() {
  const visible = (id) => !byId(id).classList.contains('hidden');
  const inCourse = Boolean(currentCourseId) && !visible('dashboard-section');
  const inLecture = inCourse && visible('session-view-section');
  const inAssignment = inCourse && visible('assignment-view-section');
  byId('nav-course').classList.toggle('hidden', !inCourse);
  byId('nav-course-title').textContent = currentCourseTitle || 'Course';
  byId('nav-lecture').classList.toggle('hidden', !inLecture);
  byId('nav-lecture-title').toggleAttribute('data-no-translate', Boolean(currentLectureTitle));
  byId('nav-lecture-title').textContent = currentLectureTitle || `Lecture #${lectureNumber(currentSessionId)}`;
  byId('nav-lecture-live').classList.toggle('hidden', !currentSessionIsActive);  // beside the name, so a long name cannot push it out
  byId('nav-assignment').classList.toggle('hidden', !inAssignment);
  byId('nav-assignment-title').textContent = byId('assignment-view-title').textContent || 'Assignment';
  const open = sideCoursesOpen();
  byId('side-course-list').classList.toggle('hidden', !open);
  byId('nav-home').setAttribute('aria-expanded', String(open));
  byId('nav-home').classList.toggle('expanded', open);
  // When the list is open, the current course is highlighted inside it instead of a separate item
  if (open && !coursesAreMenu() && inCourse && sideCourses.some(c => c.course_id === currentCourseId)) byId('nav-course').classList.add('hidden');
  byId('side-course-list').querySelectorAll('.side-course').forEach(b => {
    const isCurrent = inCourse && b.dataset.courseId === currentCourseId;
    b.classList.toggle('current', isCurrent && !inLecture && !inAssignment);
    b.classList.toggle('in-course', isCurrent);
  });
  byId('side-course-list').querySelector('.side-course-all')?.classList.toggle('current', !inCourse);
  const current = inLecture ? 'nav-lecture' : inAssignment ? 'nav-assignment' : inCourse ? 'nav-course' : (open ? '' : 'nav-home');
  ['nav-home', 'nav-course', 'nav-lecture', 'nav-assignment'].forEach(id => {
    byId(id).classList.toggle('current', id === current);
    if (id === current) byId(id).setAttribute('aria-current', 'page'); else byId(id).removeAttribute('aria-current');
  });
}

// What this person can open now, the first one first.
const SESSION_TABS = {
  lecturer: {live: ['attendance', 'forum', 'polls'], after: ['unclear', 'summary', 'forum', 'polls', 'attendance']},
  student: {live: ['forum', 'polls', 'practice', 'work'], after: ['summary', 'forum', 'polls', 'practice', 'work']}
};
function showSessionTabs(names) {
  const bar = document.querySelector('.session-tabs');
  [...bar.children].forEach(tab => tab.classList.toggle('hidden', !names.includes(tab.dataset.tab)));
  bar.append(...names.map(name => byId(`tab-${name}`)));
}
const activeSessionTab = () => document.querySelector('.session-tabs [aria-selected="true"]')?.dataset.tab;
function setSessionTab(name) {
  if (byId(`tab-${name}`)?.classList.contains('hidden') !== false) return;
  tabToChoose = false;
  rememberPlace({tab: name, question: null, poll: null});
  document.querySelectorAll('.session-tabs [role="tab"]').forEach(tab => {
    const selected = tab.dataset.tab === name;
    tab.setAttribute('aria-selected', String(selected));
    tab.classList.toggle('active', selected);
    tab.tabIndex = selected ? 0 : -1;
  });
  document.querySelectorAll('.session-extras-grid [data-panel]').forEach(panel => {
    panel.classList.toggle('tab-hidden', panel.dataset.panel !== name);
    panel.setAttribute('aria-labelledby', `tab-${panel.dataset.panel}`);
  });
  updateTabBadges();
  if (name === 'work') loadAssignmentsForCourse();
  announcePage('sc:tab', {name});
}
// Arrow keys move between the lecture tabs; in Hebrew the visual order is mirrored.
document.addEventListener('keydown', event => {
  const tab = event.target.closest?.('.session-tabs [role="tab"]');
  if (!tab || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
  const tabs = [...tab.parentElement.children].filter(t => !t.classList.contains('hidden'));
  const step = (event.key === 'ArrowRight') === (document.documentElement.dir !== 'rtl') ? 1 : -1;
  const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
  setSessionTab(next.dataset.tab);
  next.focus();
});
