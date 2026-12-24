let currentUser = null;
let currentCourseId = null;
let currentSessionId = null;
let currentAssignmentId = null;
let currentCourseTitle = '';
let currentCourseDescription = '';
let currentSessionIsActive = false;
let qrInterval = null;
let html5QrCode = null;
let otpTimerId = null;
let otpDeadline = 0;
let otpEmail = '';       // the address the current code was requested for
let otpResendAt = 0;     // the server refuses a second code for the same address within a minute
const OTP_RESEND_MS = 60000;
let serverFeatures = {}; // GET /api/health: which optional services this server has
let qrExpiresAt = 0;
let qrDurationMs = 10000;
let qrRefreshing = false;
let autoSyncInterval = null;
let lastSyncRun = 0;
let refreshInProgress = false;
let mobilePhotoPath = '';
let lastAttendanceScans=0, lastAttendancePeople=null, lastAttendanceState=null;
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
function updateTabBadges() {
  const inSession = !byId('session-view-section').classList.contains('hidden') && document.visibilityState !== 'hidden';
  [['forum', 'tab-forum'], ['polls', 'tab-polls']].forEach(([kind, tabId]) => {
    const tab = byId(tabId);
    if (!tab) return;
    let count = 0;
    if (currentUser && currentSessionId && (kind === 'forum' || currentUser.role === 'student')) {
      const seen = readSeen(kind);
      const keys = tabUnread[kind] || [];
      if (inSession && tab.classList.contains('active')) {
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
// Coming back to the home page shows at once which lecture is live.
window.addEventListener('focus', () => { if (currentUser && !byId('dashboard-section').classList.contains('hidden')) loadCourses(); });
let notificationState = {unread_total:0,unread_by_course:{},items:[]};
let notificationInitialized = false;
let notificationMutationVersion = 0;
let qrIsEnabled = true;
let tabToChoose = false;  // a live lecture just opened and nobody chose a tab yet
let lastNotificationIds = new Set();

const byId = (id) => document.getElementById(id);
/* One entry point for server calls. The session cookie identifies the user, so no call sends an email or role.
   Errors carry .status and, when the server sends one, a stable .code (for example QR_EXPIRED). */
let failedLoads = 0;  // most loaders keep the old content after an error, so "Refresh" looks here
async function api(path, {method = 'GET', json, form} = {}) {
  const options = {method, cache: 'no-store'};
  if (json !== undefined) { options.body = JSON.stringify(json); options.headers = {'Content-Type': 'application/json'}; }
  if (form) options.body = form;
  let response;
  try { response = await fetch(path, options); }
  catch (e) { if (method === 'GET') failedLoads++; throw new Error('Unable to reach SmartClass. Please try again.'); }  // no .status: the server never answered
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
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

// Draw QR codes in the browser (no server image library needed, nothing sent to third parties).
function qrImageUrl(text, dark = '#1c2b4a', level = 'M') {
  const qr = new SmartQR.QRCode(-1, SmartQR.ECL[level] || SmartQR.ECL.M);
  qr.addData(String(text)); qr.make();
  const count = qr.getModuleCount(), quiet = 4, scale = 10, size = (count + quiet * 2) * scale;
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, size, size); ctx.fillStyle = dark;
  for (let r = 0; r < count; r++) for (let c = 0; c < count; c++)
    if (qr.isDark(r, c)) ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale);
  return canvas.toDataURL('image/png');
}

function setLoginMessage(message, isError = false) {
  const node = byId('login-msg');
  node.textContent = message;
  node.classList.toggle('error', isError);
  if (isError) node.scrollIntoView({block: 'nearest'});  // short phone screens
}

// A demo server returns the code. It stays above the input until a new code or a sign-in, whatever goes wrong meanwhile.
function showDemoCode(code) {
  byId('demo-code').textContent = code ? `Demo mode: your verification code is ${code}` : '';
  byId('demo-code').classList.toggle('hidden', !code);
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
  byId('course-title').addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.repeat) { event.preventDefault(); createCourse(); }
  });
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

/* ---- Sign in ---- */
function loginEmail() { return byId('email-input').value.trim().toLowerCase(); }

async function loadServerFeatures() {
  try { serverFeatures = await api('/api/health'); } catch (error) { console.warn('Server status unavailable:', error); }
  byId('demo-note').classList.toggle('hidden', !serverFeatures.demo);
  // Without a mail service a code never arrives, so this way in is not offered.
  const noMail = !serverFeatures.demo && serverFeatures.email === false && serverFeatures.invites;
  ['email-way', 'or-email'].forEach(id => byId(id).classList.toggle('hidden', Boolean(noMail)));
  if (serverFeatures.invites) loadInviteAccounts();
  else showTryRoles(serverFeatures.demo, serverFeatures.demo, false);
  byId('signup-note').classList.toggle('hidden', !serverFeatures.signup);
  const noAi = serverFeatures.gemini === false;
  byId('summarize-video-button').disabled = noAi;
  document.body.classList.toggle('no-ai', noAi);
  byId('video-summary-off').classList.toggle('hidden', !noAi);
}

// A public test site opens fictional accounts, some to everybody and some with a private code.
// Everywhere else both parts stay hidden.
function fillAccounts(id, names) {
  byId(id).replaceChildren(...names.map(name => {
    const number = name.replace(/\D/g, '');
    return new Option(number ? `Test Learner ${number}` : 'Test Instructor', name);
  }));
}

async function loadInviteAccounts() {
  try {
    const accounts = await api('/api/auth/invite');
    fillAccounts('try-account', accounts.open);
    byId('try-other').classList.toggle('hidden', accounts.open.length < 2);
    showTryRoles(accounts.open.includes('instructor'), accounts.open.includes('learner1'), true);
    fillAccounts('invite-account', accounts.code);
    byId('invite-toggle').classList.toggle('hidden', !accounts.code.length);
    if (!accounts.open.length && !serverFeatures.email) toggleInvite(true, false);  // the only way in
  } catch (error) { console.warn('Test accounts unavailable:', error); }
}

function showTryRoles(lecturer, student, shared) {
  byId('try-box').classList.toggle('hidden', !lecturer && !student);
  byId('try-lecturer').classList.toggle('hidden', !lecturer);
  byId('try-student').classList.toggle('hidden', !student);
  byId('try-shared').classList.toggle('hidden', !shared);
}

// A demo asks for a code like everybody else and shows it, so the real way in can be seen.
async function tryRole(role) {
  if (!serverFeatures.demo) {
    byId('try-account').value = role === 'lecturer' ? 'instructor' : 'learner1';
    return openTestAccount();
  }
  byId('email-input').value = `${role}@example.com`;
  await requestOtp();
}

async function openTestAccount() {
  const button = byId('try-enter'), message = byId('try-msg');
  message.textContent = '';
  button.disabled = true;
  try { enterApp(await api('/api/auth/invite', {method: 'POST', json: {account: byId('try-account').value}})); }
  catch (error) { message.textContent = error.status ? error.message : 'Unable to sign in right now. Please try again.'; }
  finally { button.disabled = false; }
}

function toggleInvite(open = byId('invite-box').classList.contains('hidden'), focus = true) {
  byId('invite-box').classList.toggle('hidden', !open);
  byId('invite-toggle').setAttribute('aria-expanded', String(open));
  if (open && focus) byId('invite-account').focus();
}

async function useInvite() {
  const code = byId('invite-code').value.trim(), message = byId('invite-msg');
  message.textContent = '';
  if (!code) { byId('invite-code').focus(); message.textContent = 'Enter your invite code.'; return; }
  byId('invite-signin').disabled = true;
  try {
    enterApp(await api('/api/auth/invite', {method: 'POST', json: {account: byId('invite-account').value, code}}));
    byId('invite-code').value = '';
  } catch (error) {
    message.textContent = error.status ? error.message : 'Unable to sign in right now. Please try again.';
    byId('invite-code').select();
  } finally { byId('invite-signin').disabled = false; }
}

// The session cookie survives a page reload; the login board stays hidden until the server answers.
// localStorage only remembers that someone signed in here, so a first visit does not ask (and get a 401) for nothing.
async function restoreSession() {
  try { if (!localStorage.getItem('smartclass-signed-in')) return; } catch (e) {}
  document.body.classList.add('restoring');
  try { enterApp(await api('/api/auth/me')); }
  catch (error) {
    if (error.status === 401) localStorage.removeItem('smartclass-signed-in');
    else setLoginMessage('Unable to reach SmartClass. Please try again.', true);
  }
  finally { document.body.classList.remove('restoring'); }
}

async function requestOtp() {
  const email = loginEmail();
  if (!email) { byId('email-input').focus(); return setLoginMessage('Please enter your institutional email.', true); }
  const wait = Math.ceil((otpResendAt - Date.now()) / 1000);
  if (email === otpEmail && wait > 0) return setLoginMessage(`You can request a new code in ${wait} seconds.`, true);
  const buttons = [byId('otp-request'), byId('otp-resend')];
  buttons.forEach(b => { b.disabled = true; });
  setLoginMessage('Requesting your verification code…');
  try {
    const data = await api('/api/auth/request-otp', {method: 'POST', json: {email}});
    otpEmail = email;
    otpResendAt = Date.now() + OTP_RESEND_MS;
    showOtpBox();
    startOtpTimer(data.expires_in_seconds);
    showDemoCode(data.demo_code);
    setLoginMessage(data.demo_code ? '' : serverFeatures.signup ? 'Check your inbox and spam folder for an 8-digit code.'
      : 'Check your inbox. If this email is registered, an 8-digit code is on its way.');
  } catch (error) {
    if (error.status === 429) { otpEmail = email; showOtpBox(); }  // a code sent before a page reload still works
    setLoginMessage(error.status ? error.message : 'Unable to reach SmartClass. Please try again.', true);
  } finally {
    byId('otp-request').disabled = false;
    updateResendButton();
  }
}

function showOtpBox() {
  byId('otp-box').classList.remove('hidden');
  byId('signup-name-box').classList.toggle('hidden', !serverFeatures.signup);
  byId('otp-signin').disabled = false;
  byId('otp-input').value = '';
  byId('otp-input').focus();
}

function updateResendButton() {
  const wait = Math.ceil((otpResendAt - Date.now()) / 1000);
  byId('otp-resend').disabled = wait > 0;
  const label = wait > 0 ? `New code available in ${wait}s` : '↻ Request a new code';
  if (byId('otp-resend').textContent !== label) byId('otp-resend').textContent = label;
}

async function verifyOtp() {
  const email = loginEmail();
  const code = byId('otp-input').value.trim();
  if (!/^\d{8}$/.test(code)) { byId('otp-input').focus(); return setLoginMessage('Enter the 8-digit code to continue.', true); }
  if (otpDeadline && Date.now() >= otpDeadline) return setLoginMessage('Code expired. Request a fresh code.', true);
  byId('otp-signin').disabled = true;
  try {
    enterApp(await api('/api/auth/verify-otp', {method: 'POST', json: {email, code, name: byId('signup-name').value.trim()}}));
  } catch (error) {
    setLoginMessage(error.status ? error.message : 'Unable to sign in right now. Please try again.', true);
    byId('otp-input').select();
  } finally { byId('otp-signin').disabled = false; }
}

// One browser holds one sign-in. When another tab signs in as somebody else, this tab must not go on in the wrong name.
window.addEventListener('storage', event => {
  if (event.key !== 'smartclass-account' || !currentUser || !event.newValue || event.newValue === currentUser.email) return;
  byId('account-changed').classList.remove('hidden');
  byId('account-reload').focus();
});

function enterApp(user) {
  currentUser = user;
  try { localStorage.setItem('smartclass-signed-in', '1'); localStorage.setItem('smartclass-account', user.email); } catch (e) {}
  const isLecturer = user.role === 'lecturer';
  document.body.classList.toggle('public-account', Boolean(user.public));
  stopOtpTimer();
  showDemoCode(null);
  otpEmail = ''; otpResendAt = 0;
  byId('signup-name').value = '';
  ['login-section', 'otp-timer-box', 'otp-box', 'signup-name-box'].forEach(id => byId(id).classList.add('hidden'));
  ['sync-controls', 'notification-wrap', 'user-badge', 'logout-btn'].forEach(id => byId(id).classList.remove('hidden'));
  byId('badge-name').textContent = user.name;
  byId('badge-role').textContent = user.role;
  byId('badge-avatar').textContent = user.name.split(/\s+/).map(part => part[0]).slice(0, 2).join('').toUpperCase();
  byId('dashboard-user-name').textContent = user.name;
  byId('account-type').textContent = isLecturer ? 'Lecturer account' : 'Student account';
  byId('dashboard-role-copy').textContent = isLecturer
    ? 'Manage your courses, start classroom sessions, and organize assignments.'
    : 'Pick up where you left off and keep your learning moving forward.';
  notificationInitialized = false;
  loadNotifications();
  startAutoSync();
  goHome();
  openCheckinLink();
}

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

/* Page events for planning.js and study.js. sc:leave also comes before every new page, and on sign-out. */
function announcePage(name, detail = {}) { document.dispatchEvent(new CustomEvent(name, {detail})); }
function announceCourse() { announcePage('sc:course', {courseId: currentCourseId, role: currentUser.role}); }

function hideAllSections() {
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
function startNewPageAtTop() {
  const section = ['dashboard-section', 'course-view-section', 'session-view-section', 'assignment-view-section']
    .find(id => !byId(id).classList.contains('hidden'));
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
  const name = {'dashboard-section': 'My courses', 'course-view-section': currentCourseTitle, 'session-view-section': currentCourseTitle,
    'assignment-view-section': byId('assignment-view-title').textContent}[section];
  document.title = name ? `${SC_I18N.t(name)} · SmartClass Live` : 'SmartClass Live';
  shownPage = page;
}

function goHome() {
  if (!currentUser) return;
  currentCourseId = null;
  currentSessionId = null;
  currentAssignmentId = null;
  hideAllSections();
  byId('dashboard-section').classList.remove('hidden');
  byId('btn-enroll').classList.toggle('hidden', currentUser.role !== 'student');
  byId('lecturer-course-actions').classList.toggle('hidden', currentUser.role !== 'lecturer');
  loadCourses();
}

async function openCourseView(courseId, title, description = '') {
  if (currentCourseId !== courseId || byId('assignments-list').dataset.courseId !== courseId) {
    ['live-sessions-list', 'past-sessions-list', 'assignments-list'].forEach(id => byId(id).replaceChildren());
    byId('assignments-list').dataset.courseId = courseId;
    delete byId('assignments-list').dataset.signature;
  }
  currentCourseId = courseId;
  currentSessionId = null;
  currentAssignmentId = null;
  lastCoursePayload = '';
  courseHasLectures = courseHasStudents = true;
  byId('course-guide').classList.add('hidden');
  hideAllSections();
  byId('course-view-section').classList.remove('hidden');
  byId('assignment-studio').classList.add('hidden');
  showCourseDetails(title || currentCourseTitle || 'Course workspace', description);
  byId('course-code-value').textContent = courseId;
  byId('course-role-chip').textContent = currentUser.role === 'lecturer' ? 'Lecturer view' : 'Student view';
  const isLecturer = currentUser.role === 'lecturer';
  byId('btn-start-session').classList.toggle('hidden', !isLecturer);
  showLiveLecture(null);
  byId('btn-rename-course').classList.toggle('hidden', !isLecturer);
  byId('btn-create-assignment').classList.toggle('hidden', !isLecturer);
  byId('btn-add-student').classList.toggle('hidden', !isLecturer);
  byId('course-students-panel').classList.toggle('hidden', !isLecturer);
  ['course-total-lectures','course-total-students','course-total-assignments'].forEach(id => byId(id).textContent = '—');
  announceCourse();
  await Promise.all([loadRealSessionsForCourse(), loadAssignmentsForCourse(), loadCourseStudents(), loadJoinRequests(), loadCourseOverview(), verifyCurrentCourseAccess()]);
  await markCourseNotificationsRead(courseId);
}

function showCourseDetails(title, description) {
  currentCourseTitle = title;
  currentCourseDescription = description || '';
  byId('current-course-title').textContent = title;
  byId('course-description-text').textContent = currentCourseDescription || 'Your lectures, assignments and learning materials in one place.';
}

async function copyCurrentCourseId(button = document.querySelector('.course-code-copy')) {
  if (!currentCourseId) return;
  try {
    await navigator.clipboard.writeText(currentCourseId);
    const before = button.innerHTML;
    button.textContent = '✓ Copied';
    setTimeout(() => { if (button) button.innerHTML = before; }, 1400);
  } catch (error) { window.prompt('Copy Course ID:', currentCourseId); }
}

async function loadCourseOverview() {
  const courseId = currentCourseId;
  try {
    const data = await api(`/api/courses/${encodeURIComponent(courseId)}/overview`);
    if (courseId !== currentCourseId) return;
    byId('course-total-lectures').textContent = data.sessions_count;
    byId('course-total-students').textContent = data.students_count;
    byId('course-total-assignments').textContent = data.assignments_count;
  } catch (error) { console.warn('Could not load course overview:', error); }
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
    courseHasStudents = students.length > 0;
    showCourseGuide();
    container.replaceChildren();
    if (!students.length) { container.innerHTML = '<div class="course-empty">No students yet. Share the course code, or add a student by email.</div>'; return; }
    students.forEach(student => {
      const row = document.createElement('div');
      row.className = 'roster-row';
      row.innerHTML = '<span style="display:flex;align-items:center;gap:9px;min-width:0;"><span class="roster-avatar"></span><span style="min-width:0;" data-no-translate><strong class="roster-name" dir="auto"></strong><small class="roster-email"></small></span></span><button type="button" class="roster-remove" title="Remove from course" aria-label="Remove from course"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button>';
      row.querySelector('.roster-avatar').textContent = (student.name || student.email || 'S').slice(0,1).toUpperCase();
      row.querySelector('.roster-name').textContent = student.name || student.email;
      row.querySelector('.roster-email').textContent = student.email;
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
  await Promise.all([loadJoinRequests(), loadCourseStudents(), loadCourseOverview()]);
}

async function promptAddCourseStudent() {
  const email = prompt('Institutional email of the student to add:');
  if (!email || !email.trim()) return;
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/students`, {method: 'POST', json: {email: email.trim().toLowerCase()}});
    await Promise.all([loadCourseStudents(), loadJoinRequests(), loadCourseOverview()]);
    showToast('Student added successfully');
  } catch (error) { showToast(error.message, true); }
}

async function removeCourseStudent(email) {
  if (!confirm(`Remove ${email} from this course?`)) return;
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/students/${encodeURIComponent(email)}`, {method: 'DELETE'});
    await Promise.all([loadCourseStudents(), loadCourseOverview()]);
    showToast('Student removed successfully');
  } catch (error) { showToast(error.message, true); }
}

async function loadCourses() {
  try {
    const [courses, waiting] = await Promise.all([api('/api/courses'), currentUser?.role === 'student' ? api('/api/join-requests').catch(() => []) : []]);
    showWaitingRequests(waiting);
    if (currentUser) renderCoursesList(courses);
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
  byId('course-count').textContent = `${total} ${total === 1 ? 'course' : 'courses'}`;
  byId('courses-count-label').textContent = `${total} ${total === 1 ? 'course' : 'courses'}`;

  if (!total) {
    const isLecturer = currentUser.role === 'lecturer';
    container.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m3 9 9-5 9 5-9 5-9-5Z"/><path d="M7 11.3v5.1c2.9 2.2 7.1 2.2 10 0v-5.1"/></svg></div>
        <h3>${isLecturer ? 'Your teaching space is ready' : 'You have not joined a course yet'}</h3>
        <p>${isLecturer ? 'Create your first course using the form above.' : 'Use the “Join a course” button and enter the Course ID from your lecturer.'}</p>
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
      <span class="course-description" dir="auto"></span>
      <div class="course-card-footer"><span>Open course</span><span class="course-card-actions"><button class="course-id-copy" type="button" title="Copy course ID">ID: <span class="course-id"></span></button><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span></div>`;
    card.dataset.courseId = course.course_id || '';
    card.querySelector('.course-id').textContent = course.course_id || 'COURSE';
    card.querySelector('.course-title').textContent = course.title || 'Untitled course';
    card.querySelector('.course-description').textContent = course.description || 'Course workspace';
    card.querySelector('.course-description').classList.toggle('future-hidden', !course.description);
    if (course.live) {
      const footer = card.querySelector('.course-card-footer'), name = document.createElement('bdi');
      const lecture = document.createElement('span');
      card.classList.add('is-live');
      name.textContent = course.live.title || `Lecture #${course.live.session_id}`;
      if (course.live.title) name.setAttribute('data-no-translate', '');
      name.dir = 'auto';
      lecture.append('Live now');
      footer.firstElementChild.replaceChildren(lecture, ' · ', name);
      [card.querySelector('.course-title'), footer].forEach(node => node.addEventListener('click', event => {
        event.stopPropagation();
        openLiveLecture(course.live);
      }));
    }
    const copyButton = card.querySelector('.course-id-copy');
    copyButton.addEventListener('click', async (event) => {
      event.stopPropagation();
      try {
        await navigator.clipboard.writeText(String(course.course_id || ''));
        copyButton.classList.add('copied');
        copyButton.innerHTML = '✓ Copied';
        setTimeout(() => { copyButton.classList.remove('copied'); copyButton.innerHTML = `ID: <span class="course-id"></span>`; copyButton.querySelector('.course-id').textContent = course.course_id || 'COURSE'; }, 1400);
      } catch (error) {
        window.prompt('Copy this Course ID:', course.course_id || '');
      }
    });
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

async function createCourse() {
  const input = byId('course-title');
  const title = input.value.trim();
  if (!title) { input.focus(); return; }
  try {
    await api('/api/courses', {method: 'POST', json: {title}});
    input.value = '';
    await loadCourses();
  } catch (error) { showToast(error.message, true); }
}

async function renameCourse(course) {
  const newTitle = prompt('Enter the new course name:', course.title || '');
  if (newTitle === null) return;
  if (!newTitle.trim()) return showToast('Course name cannot be empty.', true);
  try {
    await api(`/api/courses/${encodeURIComponent(course.course_id)}`, {method: 'PATCH', json: {title: newTitle.trim()}});
    await loadCourses();
  } catch (error) { showToast(error.message, true); }
}

async function deleteCourse(course) {
  const confirmed = confirm(`Delete "${course.title}" (${course.course_id})?\nThis will also delete its sessions, assignments, and related course data. This action cannot be undone.`);
  if (!confirmed) return;
  try {
    await api(`/api/courses/${encodeURIComponent(course.course_id)}`, {method: 'DELETE'});
    await loadCourses();
  } catch (error) { showToast(error.message, true); }
}

async function logout() {
  if (!await SCStudy.readyToSignOut()) return;  // unsaved notes
  try { await api('/api/auth/logout', {method: 'POST'}); }
  catch (error) { return showToast('Could not sign out. Check your connection and try again.', true); }
  showSignIn();
  SCStudy.forgetDrafts();
  byId('email-input').value = '';
}

// The server no longer accepts this session (8 hours passed, or signed out in another tab).
function sessionExpired() {
  if (!currentUser) return;
  const email = currentUser.email;
  showSignIn();
  byId('email-input').value = email;
  setLoginMessage('Your session ended. Sign in again to continue.', true);
}

function showSignIn() {
  currentUser = null;
  try { localStorage.removeItem('smartclass-signed-in'); } catch (e) {}
  hideAllSections();
  clearTimeout(summaryPollTimer);
  if (autoSyncInterval) clearInterval(autoSyncInterval);
  autoSyncInterval = null;
  stopOtpTimer();
  lastDashboardPayload = '';
  currentCourseId = currentSessionId = currentAssignmentId = null;
  currentCourseTitle = currentCourseDescription = '';
  // Nothing of the previous user stays in the page for the next person at this computer.
  ['courses-list', 'side-course-list', 'course-students-list', 'notification-items'].forEach(id => byId(id).replaceChildren());
  delete byId('course-students-list').dataset.signature;
  notificationState = {unread_total: 0, unread_by_course: {}, items: []};
  notificationInitialized = false;
  byId('notification-count').classList.add('hidden');
  ['user-badge', 'logout-btn', 'otp-box', 'signup-name-box', 'otp-timer-box', 'sync-controls', 'notification-wrap', 'notification-panel',
   'join-course-overlay', 'edit-assignment-overlay', 'submit-assignment-overlay'].forEach(id => byId(id).classList.add('hidden'));
  byId('login-section').classList.remove('hidden');
  byId('otp-input').value = '';
  setLoginMessage('');
  byId('email-input').focus();
}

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
  if (event.key !== 'Escape') return;
  closeCourseMenu();
  closeJoinCourseDialog();
  closeEditAssignment();
  closeSubmitPopup();
  toggleNotificationPanel(false);
  hidePhoneQrLarge();
  if (!byId('camera-overlay').classList.contains('hidden')) closeClassCamera();
});

async function loadRealSessionsForCourse() {
  const live = byId('live-sessions-list');
  const past = byId('past-sessions-list');
  const courseId = currentCourseId;
  if (!live.childElementCount) live.innerHTML = '<div class="course-empty">Loading active lectures…</div>';
  if (!past.childElementCount) past.innerHTML = '<div class="course-empty">Loading lecture history…</div>';
  try {
    const sessions = await api(`/api/courses/${encodeURIComponent(courseId)}/sessions`);
    if (courseId !== currentCourseId) return;
    const signature = JSON.stringify(sessions);
    if (signature === lastCoursePayload) return;
    lastCoursePayload = signature;
    courseHasLectures = sessions.length > 0;
    showCourseGuide();
    const active = sessions.filter(s => s.is_active);
    const finished = sessions.filter(s => !s.is_active);
    showLiveLecture(active[0] || null);
    byId('live-sessions-count').textContent = `${active.length} live`;
    byId('past-sessions-count').textContent = `${finished.length} past`;
    const render = (container, items, isLive) => {
      container.replaceChildren();
      if (!items.length) {
        container.innerHTML = isLive
          ? '<div class="course-empty"><span class="empty-glyph">◯</span>No lecture is live right now.<br>When a lecturer starts one, it will appear here.</div>'
          : '<div class="course-empty"><span class="empty-glyph">▤</span>No previous lectures yet.<br>Completed lectures are saved here automatically.</div>';
        return;
      }
      items.forEach(session => {
        const row = document.createElement('div');
        row.className = 'lecture-row';
        row.dataset.sessionId = session.id;
        const tile = document.createElement('button');
        tile.type = 'button';
        tile.className = `lecture-tile${isLive ? ' live' : ''}`;
        tile.innerHTML = `<span class="lecture-tile-main"><span class="lecture-mark">${isLive ? '●' : Number(session.id)}</span><span class="lecture-tile-text"><strong dir="auto"${session.title ? ' data-no-translate' : ''}>${session.title ? escapeHtml(session.title) : (isLive ? `Lecture #${Number(session.id)} is live` : `Lecture #${Number(session.id)}`)}</strong><small>${isLive ? 'Open it for attendance, polls and questions' : (session.has_summary ? 'Summary available' : 'No summary yet')}</small></span></span><span class="lecture-end"><span class="lecture-status">${isLive ? 'Live' : 'Finished'}</span><span class="lecture-chevron">›</span></span>`;
        tile.addEventListener('click', () => openSessionView(session.id, isLive));
        row.appendChild(tile);
        if (!isLive && currentUser.role === 'lecturer') {
          const remove = document.createElement('button');
          remove.type = 'button';
          remove.className = 'lecture-delete';
          remove.title = `Delete lecture #${Number(session.id)}`;
          remove.setAttribute('aria-label', remove.title);
          remove.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>';
          remove.addEventListener('click', () => deleteLecture(session.id));
          row.appendChild(remove);
        }
        container.appendChild(row);
      });
    };
    render(live, active, true);
    render(past, finished, false);
  } catch (error) {
    if (!currentUser || lastCoursePayload) return;  // keep the last list during a short network problem
    live.innerHTML = `<div class="course-empty">${escapeHtml(error.message)}</div>`;
    past.innerHTML = '<div class="course-empty">Could not load lecture history.</div>';
  }
}

// While a lecture is live, opening it is the main action of the course page and starting another one is not.
function showLiveLecture(session) {
  const staff = currentUser.role === 'lecturer', open = byId('btn-open-live');
  byId('live-now').classList.toggle('hidden', !session);
  open.classList.toggle('hidden', !session || !staff);
  open.onclick = () => openSessionView(session.id, true);
  showMainCourseAction();
}
// One main button at a time: not "Start new lecture" while a lecture runs or while the preparation is being written.
function showMainCourseAction() {
  const start = byId('btn-start-session');
  const quiet = !byId('live-now').classList.contains('hidden') || Boolean(document.querySelector('#course-next .pl-form'));
  start.classList.toggle('btn-marker', !quiet);
  start.classList.toggle('btn-quiet', quiet);
}

// Shown until the first lecture or the first student.
let courseHasLectures = true, courseHasStudents = true;
function showCourseGuide() {
  byId('course-guide').classList.toggle('hidden', currentUser?.role !== 'lecturer' || courseHasLectures || courseHasStudents);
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
  const status = await api(`/api/sessions/${sessionId}/status`);
  currentCourseId = status.course_id;
  currentCourseTitle = status.course_title;
  currentCourseDescription = '';
  openSessionView(sessionId, status.is_active);
  return status;
}

function openSessionView(sessionId, isActive) {
  hideAllSections();
  currentSessionId = Number(sessionId);
  currentSessionIsActive = Boolean(isActive);
  tabUnread.forum = []; tabUnread.polls = [];
  byId('session-view-section').classList.remove('hidden');
  byId('view-session-id').textContent = currentSessionId;
  setLectureTitle(null);
  byId('btn-rename-lecture').classList.toggle('hidden', currentUser.role !== 'lecturer');
  byId('session-course-name').textContent = currentCourseTitle || '';
  setSessionTab(isActive ? 'forum' : 'summary');
  tabToChoose = Boolean(isActive);  // an open poll comes first, see discussion.js
  const composer = document.querySelector('.forum-composer'), staff = currentUser.role === 'lecturer';
  // A student comes here to ask, a lecturer to answer.
  if (staff) byId('session-forum-posts').after(composer, byId('forum-name-note')); else byId('forum-filters').before(composer, byId('forum-name-note'));
  byId('student-active-tools').classList.toggle('hidden', !isActive || currentUser.role !== 'student');
  byId('lecturer-active-tools').classList.toggle('hidden', !isActive || currentUser.role !== 'lecturer');
  byId('session-attendance-summary').classList.toggle('hidden', currentUser.role !== 'lecturer' || Boolean(isActive)); // step 3 shows these numbers during a live lecture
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
    ? '● Live now'
    : 'Completed lecture · Questions and summary remain available';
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
  loadSlideSummary();
  resumeSummaryJobIfRunning();
  if (currentUser.role === 'lecturer') loadLecturerLiveState();
  else if (isActive) { byId('student-active-tools').classList.remove('is-done'); byId('student-checkin-controls').classList.remove('hidden'); byId('student-attendance-closed').classList.add('hidden'); }
  refreshSessionStatus();  // title, attendance state, and whether the lecture is really still live
  window.SCLive?.open(currentSessionId);
  announcePage('sc:lecture', {sessionId: currentSessionId, courseId: currentCourseId, role: currentUser.role, isActive: currentSessionIsActive});
}

/* Live updates over the lecture's WebSocket (live.js). The Ex2 polling stays as a slower safety net. */
function showConnection(connected) {
  const node = byId('live-connection');
  node.classList.toggle('hidden', connected === null || !currentSessionIsActive);
  node.classList.toggle('lost', connected === false);
  node.textContent = connected ? 'Live updates' : 'Reconnecting…';
}
document.addEventListener('sc:connection', event => { if (currentSessionId) showConnection(Boolean(event.detail.connected)); });
document.addEventListener('sc:state', event => {
  const {state, prev} = event.detail;
  if (!currentUser || state.session_id !== currentSessionId) return;
  if (state.is_active !== currentSessionIsActive) return void refreshSessionStatus();
  if ((state.title || null) !== currentLectureTitle) setLectureTitle(state.title);
  if (prev && state.summary_rev !== prev.summary_rev) loadSessionSummary();
  if (prev && state.slide_count !== prev.slide_count) loadSlideSummary();
});

/* Rename course / lecture: the title becomes an input in place (Enter saves, Esc cancels) */
let currentLectureTitle = null;
function setLectureTitle(title) {
  currentLectureTitle = title || null;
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
  editTitleInPlace(byId('lecture-title'), currentLectureTitle || '', `Lecture #${currentSessionId}`, async (title) => {
    await api(`/api/sessions/${currentSessionId}`, {method: 'PATCH', json: {title}});
    setLectureTitle(title);
    lastCoursePayload = '';
    showToast(title ? '✓ Lecture renamed' : '✓ Lecture name cleared');
  });
}

// Delete a finished lecture with everything recorded in it (lecturer only).
async function deleteLecture(sessionId, fromLecturePage = false) {
  if (!currentUser || currentUser.role !== 'lecturer') return;
  if (!confirm(`Delete lecture #${sessionId}?\n\nIts attendance, Excel report, questions, polls, summary and the students' own notes will be removed. This cannot be undone.`)) return;
  try {
    await api(`/api/sessions/${sessionId}`, {method: 'DELETE'});
    showToast(`Lecture #${sessionId} deleted`);
    lastCoursePayload = '';
    if (fromLecturePage) goBackToCourse();
    else { loadRealSessionsForCourse(); loadCourseOverview(); }
  } catch (error) { showToast(error.message, true); }
}

function deleteCurrentLecture() { if (currentSessionId) deleteLecture(currentSessionId, true); }

function goBackToCourse() {
  openCourseView(currentCourseId, currentCourseTitle, currentCourseDescription);
}

const SUMMARY_STAGES = {  // [start %, end %, label]
  queued:      [35, 38, 'Starting'],
  sending:     [38, 55, 'Sending the video to Gemini'],
  processing:  [55, 72, 'Gemini is processing the video'],
  summarizing: [72, 97, 'Gemini is writing the summary']
};
let summaryPollTimer = null;

/* Persistent in-app notifications: polled with the existing 5s sync. */
function updateCourseUnreadBadges() {
  document.querySelectorAll('.course-card[data-course-id]').forEach(card => {
    const count = Number((notificationState.unread_by_course || {})[card.dataset.courseId] || 0);
    const badge = card.querySelector('.course-notice-count');
    if (badge) {badge.classList.toggle('hidden', !count);badge.textContent = count > 99 ? '99+' : String(count);}
  });
}

function toggleNotificationPanel(force = null) {
  const node = byId('notification-panel');
  const open = force === null ? node.classList.contains('hidden') : Boolean(force);
  node.classList.toggle('hidden', !open);
  byId('notification-button').setAttribute('aria-expanded', String(open));
  if (open) loadNotifications();
}

function formatNoticeTime(iso) {
  if (!iso) return '';
  const value = new Date(iso);
  return Number.isNaN(value.valueOf()) ? ''
    : value.toLocaleString(SC_I18N.lang === 'he' ? 'he-IL' : 'en-GB', {dateStyle: 'short', timeStyle: 'short'});
}

async function loadNotifications() {
  if (!currentUser) return;
  const userEmail = currentUser.email;
  const version = notificationMutationVersion;
  try {
    const data = await api('/api/notifications');
    if (!currentUser || currentUser.email !== userEmail || version !== notificationMutationVersion) return;
    const ids = new Set((data.items || []).map(n => n.id));
    if (notificationInitialized) {
      const latest = (data.items || []).find(n => !n.read && !lastNotificationIds.has(n.id));
      if (latest) showToast('🔔 ' + latest.title);
      if ((data.items || []).some(n => n.kind === 'enrolled' && !lastNotificationIds.has(n.id))) loadCourses();
    }
    lastNotificationIds = ids;
    notificationInitialized = true;
    const signature = JSON.stringify(data);
    if (signature === JSON.stringify(notificationState)) return;
    notificationState = data;
    byId('notification-count').classList.toggle('hidden', !data.unread_total);
    byId('notification-count').textContent = data.unread_total > 99 ? '99+' : String(data.unread_total);
    updateCourseUnreadBadges();
    const list = byId('notification-items');
    list.replaceChildren();
    if (!data.items || !data.items.length) {
      list.innerHTML = '<div class="notice-empty">You are all caught up. New course activity will appear here.</div>';
      return;
    }
    data.items.forEach(note => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'notice-entry' + (!note.read ? ' unread' : '');
      const title = document.createElement('strong'); title.dir = 'auto'; title.textContent = note.title;
      const message = document.createElement('span'); message.dir = /[א-ת]/.test(note.message) ? 'rtl' : 'auto'; message.textContent = note.message;
      const meta = document.createElement('small'); meta.textContent = `${note.course_id} · ${formatNoticeTime(note.created_at)}`;
      btn.append(title,message,meta);
      btn.onclick = () => openNotification(note);
      list.appendChild(btn);
    });
  } catch (e) { console.warn('Notification sync unavailable:',e); }
}

async function markCourseNotificationsRead(courseId) {
  if (!currentUser || !courseId) return;
  try {
    await api('/api/notifications/read-course', {method: 'POST', json: {course_id: courseId}});
    await loadNotifications();
  } catch (e) { console.warn('Could not mark course notifications:', e); }
}
async function deleteAllNotifications() {
  if (!currentUser) return;
  const email = currentUser.email;
  const button = document.querySelector('.notice-delete');
  if (button) button.disabled = true;
  notificationMutationVersion++;
  try {
    await api('/api/notifications', {method: 'DELETE'});
    if (!currentUser || currentUser.email !== email) return;
    notificationState = {unread_total:0,unread_by_course:{},items:[]};
    lastNotificationIds.clear();
    notificationInitialized = false;
    byId('notification-count').classList.add('hidden');
    byId('notification-count').textContent = '0';
    byId('notification-items').innerHTML = '<div class="notice-empty">All messages deleted.</div>';
    updateCourseUnreadBadges();
    showToast('All notification messages deleted');
    await loadNotifications();
  } catch(e) { showToast(e.message,true); await loadNotifications(); }
  finally { if (button) button.disabled = false; }
}

async function markAllNotificationsRead() {
  if (!currentUser) return;
  try {
    await api('/api/notifications/read-all', {method: 'POST'});
    await loadNotifications();
  } catch (e) {showToast(e.message,true);}
}

async function openNotification(note) {
  toggleNotificationPanel(false);
  api(`/api/notifications/${note.id}/read`, {method: 'POST'}).then(loadNotifications).catch(e => console.warn(e));
  if (note.kind === 'join_declined') return showToast(note.message);  // the student has no access to that course
  try {
    if (note.kind === 'enrolled') loadCourses();
    if (note.target_type === 'session' && note.target_id) return await openLecture(note.target_id);
    const course = await api(`/api/courses/${encodeURIComponent(note.course_id)}`);
    await openCourseView(course.course_id, course.title, course.description);
    if (note.kind === 'join_request') byId('course-students-panel').scrollIntoView({behavior: 'smooth', block: 'center'});
    if (note.target_type === 'assignment' && note.target_id) {
      const assignment = await api(`/api/assignments/${note.target_id}`);
      openAssignmentView(assignment.id, assignment.title);
    }
  } catch (e) { if (currentUser) { goHome(); showToast(e.message, true); } }
}

document.addEventListener('click', event => {
  if (!byId('notification-wrap').contains(event.target)) toggleNotificationPanel(false);
});

let currentAssignmentDetails = null;

/* Submission popup (requirement: clicking an assignment opens a popup with the option to add files) */
const MAX_SUBMIT_FILES = 10, MAX_SUBMIT_BYTES = 50 * 1024 * 1024;
let pendingFiles = [];
let currentAssignmentMeta = null;   // {id, title, due_date, submitted}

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
function hideToast(message) {
  if (shownToast === message) byId('app-toast').classList.remove('show');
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

function stopOtpTimer() {
  if (otpTimerId) clearInterval(otpTimerId);
  otpTimerId = null;
  otpDeadline = 0;
}

function startOtpTimer(seconds) {
  stopOtpTimer();
  otpDeadline = Date.now() + seconds * 1000;
  byId('otp-signin').disabled = false;
  byId('otp-timer-box').classList.remove('hidden');
  const tick = () => {
    const remaining = Math.max(0, otpDeadline - Date.now());
    const secs = Math.ceil(remaining / 1000);
    updateResendButton();
    const m = String(Math.floor(secs / 60)).padStart(2, '0');
    const s = String(secs % 60).padStart(2, '0');
    byId('otp-timer-text').textContent = `${m}:${s}`;
    byId('otp-timer-bar').style.width = `${Math.max(0, remaining / (seconds * 1000) * 100)}%`;
    byId('otp-timer-bar').classList.toggle('expired', remaining === 0);
    byId('otp-signin').disabled = remaining === 0;
    if (remaining === 0) {
      clearInterval(otpTimerId);
      otpTimerId = null;
      setLoginMessage('Verification code expired. Request a new one.', true);
    }
  };
  tick();
  otpTimerId = setInterval(tick, 250);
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
      loadRealSessionsForCourse(), loadCourseOverview(), loadAssignmentsForCourse(), loadCourseStudents(), loadJoinRequests()
    ]);
    else if (atSession) await Promise.all([
      refreshSessionStatus(), loadSessionForum(), loadSessionPolls(),
      currentUser.role === 'lecturer' ? loadLecturerLiveState() : Promise.resolve()
    ]);
    else if (!byId('assignment-view-section').classList.contains('hidden')) {
      if (!(await verifyCurrentAssignmentExists())) return;
      await Promise.all([currentUser.role === 'lecturer' ? loadAssignmentSubmissions() : loadMyAssignmentSubmission(),loadAssignmentFeedbackForum()]);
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
      openSessionView(id, status.is_active);
      if (!status.is_active) showToast(currentUser.role === 'lecturer' ? 'Lecture has ended. You can create time-limited polls.'
        : 'The lecture has ended. Questions and the summary stay available.');
      return;
    }
    if ((status.title || null) !== currentLectureTitle) setLectureTitle(status.title);
    if (currentUser.role === 'student' && status.is_active) renderStudentAttendance(status);
  } catch (error) {
    if (error.status === 404 && id === currentSessionId) leaveDeletedItem('This lecture was deleted by the lecturer.');
    else console.warn('Cannot refresh lecture status:', error);
  }
}

// Side navigation mirrors where the user is: My courses > course > lecture / assignment.
/* Sidebar: "My courses" opens the list of courses under it */
let sideCourses = [];
function sideCoursesOpen() { try { return localStorage.getItem('smartclass-side-courses') === 'open'; } catch (e) { return false; } }
function toggleSideCourses(force = null) {
  const open = force === null ? !sideCoursesOpen() : force;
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
  byId('nav-lecture-title').textContent = currentLectureTitle || `Lecture #${currentSessionId || ''}`;
  byId('nav-lecture-live').classList.toggle('hidden', !currentSessionIsActive);  // beside the name, so a long name cannot push it out
  byId('nav-assignment').classList.toggle('hidden', !inAssignment);
  byId('nav-assignment-title').textContent = byId('assignment-view-title').textContent || 'Assignment';
  const open = sideCoursesOpen();
  byId('side-course-list').classList.toggle('hidden', !open);
  byId('nav-home').setAttribute('aria-expanded', String(open));
  byId('nav-home').classList.toggle('expanded', open);
  // When the list is open, the current course is highlighted inside it instead of a separate item
  if (open && inCourse && sideCourses.some(c => c.course_id === currentCourseId)) byId('nav-course').classList.add('hidden');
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

function setSessionTab(name) {
  tabToChoose = false;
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
}
// Arrow keys move between the lecture tabs; in Hebrew the visual order is mirrored.
document.addEventListener('keydown', event => {
  const tab = event.target.closest?.('.session-tabs [role="tab"]');
  if (!tab || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
  const tabs = [...tab.parentElement.children].filter(t => t.role === 'tab');
  const step = (event.key === 'ArrowRight') === (document.documentElement.dir !== 'rtl') ? 1 : -1;
  const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
  setSessionTab(next.dataset.tab);
  next.focus();
});

/* Attendance runs itself in three stages (decided by the server state, so a page refresh keeps the stage):
   qr      → check-ins open: the QR fills the screen and only "End check-in" closes it
   verify  → check-ins locked: classroom photo + cross-check
   done    → approved: the whole attendance section is replaced by one summary line */

let photoPhoneOrigin = location.origin;

// ---- Classroom photo from the computer's camera --------------------------------------
// <input capture> opens the camera only on phones; desktop browsers show a file picker instead.
// On a computer we open the webcam in a dialog, capture a frame and send it like a chosen file.
let classCameraStream = null, classCameraFacing = 'environment', classCameraBlob = null;

const MAX_POLL_OPTIONS = 12;
