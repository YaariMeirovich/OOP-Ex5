/* The shell of the site: shared state, server calls, moving between pages, refresh and the side navigation.
   Each area has its own file: courses.js (home and course pages), lecture.js, homework.js and so on.
   All files share one page. dom.js and dialogs.js load before this one. */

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

let qrIsEnabled = true;


/* One entry point for server calls. The session cookie identifies the user, so no call sends an email or role.
   Errors carry .status and, when the server sends one, a stable .code (for example QR_EXPIRED). */
// A press whose answer was lost may be saved already. The same press again carries the same number, and the server
// (backend/core/once.py) gives the first answer instead of saving twice.
const lostTries = new Map();
const newTry = () => `${Date.now()}-${Math.random().toString(36).slice(2)}`;
function pressOf(path, body) {
  const file = value => value instanceof File ? [value.name, value.size, value.lastModified] : value;
  return JSON.stringify([path, body instanceof FormData ? [...body].map(([name, value]) => [name, file(value)]) : body]);
}
let failedLoads = 0;  // most loaders keep the old content after an error, so "Refresh" looks here
let lostAction = false;  // "No connection" stands for something the person did, so an answer to another question does not take it away
async function api(path, {method = 'GET', json, form} = {}) {
  const options = {method, cache: 'no-store'};
  if (json !== undefined) { options.body = JSON.stringify(json); options.headers = {'Content-Type': 'application/json'}; }
  if (form) options.body = form;
  const press = method === 'POST' && pressOf(path, options.body);
  if (press) options.headers = {...options.headers, 'X-Try': lostTries.get(press) || newTry()};
  let response;
  try { response = await fetch(path, options); }
  catch (e) {  // no .status: the server never answered, or its answer was lost
    lostAction = method !== 'GET';
    if (method === 'GET') failedLoads++;
    if (press) lostTries.set(press, options.headers['X-Try']);
    throw new Error(OFFLINE);
  }
  lostTries.delete(press);
  const data = await response.json().catch(() => ({}));
  if (method !== 'GET') lostAction = false;
  if (response.ok) { if (!lostAction) hideToast(OFFLINE); return data; }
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

// The clock of this computer for a file. The name of the zone lets the server keep the hour of a summer lecture in the winter.
const fileClock = (when = new Date()) => `utc_offset=${-when.getTimezoneOffset()}&time_zone=${encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone || '')}`;
// An Excel file in the language of the page, with times of this computer's time zone.
async function downloadExcel(button, path, name) {
  button.disabled = true;
  try {
    const answer = await fetch(`${path}?${fileClock()}&language=${document.documentElement.lang}`).catch(() => { throw new Error(OFFLINE); });
    if (!answer.ok) {
      const {detail} = await answer.json().catch(() => ({}));
      throw new Error(detail?.message || detail || 'Could not download the file. Try again.');
    }
    const link = Object.assign(document.createElement('a'), {href: URL.createObjectURL(await answer.blob()), download: name});
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  } catch (error) { showToast(error.message, true); } finally { button.disabled = false; }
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
  readJoinLink();
  loadServerFeatures();
  restoreSession().then(sayInvited);  // whoever is signed in already goes straight into the course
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
  const which = ({home, course, lecture, assignment, draft}) => JSON.stringify([home, course, lecture, assignment, draft]);
  if (before && which(before) === which(page)) {  // also after Back and a reload: the browser is already there
    if (page.title) history.replaceState({...history.state, page: {...before, ...page}}, '');  // the name may be known only now
    return;
  }
  history[before ? 'pushState' : 'replaceState']({page, who: currentUser.email}, '');
}
async function openPage({page, place} = {}) {
  try {
    if (page?.lecture) { await openLecture(page.lecture); returnToPlace(place); }
    else if (page?.course) { openCourseView(page.course, page.title, page.about); if (page.tab) showCourseTab(page.tab); }
    else if (page?.assignment) {
      currentCourseId = page.of; currentCourseTitle = page.title; currentCourseDescription = page.about;
      openAssignmentView(page.assignment, page.name);
    } else if (page?.draft) await SCDrafts.open(page.draft);
    else goHome();
  } catch (error) { history.replaceState(null, ''); goHome(); showToast(error.message, true); }
}
let lastState = null;  // the history entry of the page on the screen
window.addEventListener('popstate', event => {
  if (!currentUser) return;
  toggleNotificationPanel(false);
  if (lastState && !location.hash && SCTour.back()) return history.pushState(lastState, '');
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
  ['dashboard-section', 'course-view-section', 'session-view-section', 'assignment-view-section', 'draft-view-section'].forEach(id => byId(id).classList.add('hidden'));
  stopCameraScanner();
  queueMicrotask(startNewPageAtTop);  // once the caller has shown its section
}

/* A new page starts at its top. The same page drawn again (a lecture that just ended) keeps its place. */
let shownPage = '';
const shownSection = () => ['dashboard-section', 'course-view-section', 'session-view-section', 'assignment-view-section', 'draft-view-section']
  .find(id => !byId(id).classList.contains('hidden'));
function showPageTitle() {
  const name = {'dashboard-section': 'My courses', 'course-view-section': currentCourseTitle, 'session-view-section': currentCourseTitle,
    'assignment-view-section': byId('assignment-view-title').textContent, 'draft-view-section': byId('draft-title').textContent}[shownSection()];
  const ours = ['My courses', 'Lecture without a name'].includes(name);  // a name that the lecturer wrote is not translated
  document.title = name ? `${ours ? SC_I18N.t(name) : name} · SmartClass Live` : 'SmartClass Live';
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

function startAutoSync() {
  if (autoSyncInterval) clearInterval(autoSyncInterval);
  autoSyncInterval = setInterval(() => {
    if (!currentUser || document.visibilityState === 'hidden' || SCTour.running) return;
    // During a lecture the WebSocket brings changes at once, so polling is only a safety net.
    const liveScreen = currentSessionId && currentSessionIsActive && window.SCLive?.connected;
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
      currentUser.role === 'lecturer' ? loadLecturerLiveState() : null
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
function closeWorkWindows() {  // they are about something that is not there any more
  answerSure?.(false);
  ['edit-assignment-overlay', 'submit-assignment-overlay'].forEach(closeDialog);
}
function leaveDeletedItem(message) {
  closeWorkWindows();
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
    if (id === currentCourseId) { showCourseDetails(course.title, course.description); showTrial(course.trial); }
    return true;
  } catch (error) {
    if (!currentUser) return false;
    if (![403, 404].includes(error.status) || id !== currentCourseId) return true; // a network error is not proof of deletion
    lastDashboardPayload = '';
    closeWorkWindows();
    goHome();
    showToast('This course was deleted or your access was removed.', true);
    return false;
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
    const name = document.createElement('span'); name.textContent = readingOrder(course.title) || 'Untitled course'; name.setAttribute('data-no-translate', '');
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
  byId('nav-course-title').textContent = readingOrder(currentCourseTitle) || 'Course';
  byId('nav-lecture').classList.toggle('hidden', !inLecture);
  byId('nav-lecture-title').toggleAttribute('data-no-translate', Boolean(currentLectureTitle));
  byId('nav-lecture-title').textContent = readingOrder(currentLectureTitle) || `Lecture #${lectureNumber(currentSessionId)}`;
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
