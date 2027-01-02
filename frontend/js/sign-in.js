/* Signing in and out: one-time codes, invite codes, the public test accounts, and the return after a reload. */

let otpTimerId = null;
let otpDeadline = 0;
let otpEmail = '';       // the address the current code was requested for
let otpResendAt = 0;     // the server refuses a second code for the same address within a minute
const OTP_RESEND_MS = 60000;
let serverFeatures = {}; // GET /api/health: which optional services this server has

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

function loginEmail() { return byId('email-input').value.trim().toLowerCase(); }

// This server has no mail service, so a code would never arrive.
function noMail() { return !serverFeatures.demo && serverFeatures.email === false; }

async function loadServerFeatures(wait = 3000) {
  try { serverFeatures = await api('/api/health'); } catch (error) {
    console.warn('Server status unavailable:', error);
    setTimeout(() => loadServerFeatures(Math.min(wait * 2, 60000)), wait);  // without it the test accounts stay hidden
  }
  byId('demo-note').classList.toggle('hidden', !serverFeatures.demo);
  byId('mail-on').classList.toggle('hidden', noMail());  // the form stays, and the button says that no code can be sent yet
  if (serverFeatures.invites) loadInviteAccounts();
  else if (serverFeatures.demo) showTryRoles(['instructor', 'learner1'], []);
  byId('signup-note').classList.toggle('hidden', !serverFeatures.signup);
  const noAi = serverFeatures.gemini === false;
  byId('summarize-video-button').disabled = noAi;
  document.body.classList.toggle('no-ai', noAi);
  byId('video-summary-off').classList.toggle('hidden', !noAi);
}

// A page that stays open while the site is updated says so. Nothing reloads by itself, so no text is lost.
const VERSION_CHECK_MS = 60000;
let versionCheckedAt = Date.now();
async function checkPageVersion() {
  if (document.hidden || SCTour.running || !serverFeatures.version || Date.now() - versionCheckedAt < VERSION_CHECK_MS) return;
  versionCheckedAt = Date.now();
  const {version} = await api('/api/health').catch(() => ({}));
  if (version && version !== serverFeatures.version) byId('new-version').classList.remove('hidden');
}
setInterval(checkPageVersion, 5000);
document.addEventListener('visibilitychange', checkPageVersion);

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
    showTryRoles(accounts.open, accounts.code);
    fillAccounts('invite-account', accounts.code);
    byId('invite-toggle').classList.toggle('hidden', !accounts.code.length);
  } catch (error) { console.warn('Test accounts unavailable:', error); }
}

// Both roles are always in the same place. A role that needs a code says so and opens the code field.
const TRY_ROLES = {lecturer: 'instructor', student: 'learner1'};
let codeAccounts = [];
function showTryRoles(open, code) {
  codeAccounts = code;
  for (const [role, account] of Object.entries(TRY_ROLES)) {
    byId(`try-${role}`).classList.toggle('hidden', !open.includes(account) && !code.includes(account));
    byId(`try-${role}-code`).classList.toggle('hidden', !code.includes(account));
  }
  byId('try-no-lecturer').classList.toggle('hidden', !byId('try-lecturer').classList.contains('hidden'));
  byId('try-both').classList.toggle('hidden', byId('try-lecturer').classList.contains('hidden'));
  byId('try-box').classList.toggle('hidden', !open.length && !code.length);
  byId('try-shared').classList.toggle('hidden', Boolean(serverFeatures.demo));
}

// A demo types the shown code by itself, so a role is one press. The email form below keeps the real way in.
async function tryRole(role) {
  if (codeAccounts.includes(TRY_ROLES[role])) {
    toggleInvite(true);
    byId('invite-account').value = TRY_ROLES[role];
    return byId('invite-code').focus();
  }
  if (!serverFeatures.demo) {
    byId('try-account').value = TRY_ROLES[role];
    return openTestAccount();
  }
  byId('email-input').value = `${role}@example.com`;
  const code = await requestOtp();
  if (!code) return;
  byId('otp-input').value = code;
  await verifyOtp();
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
  try { if (!localStorage.getItem('smartclass-signed-in')) return localStorage.getItem('smartclass-admin') && restoreAdmin(); } catch (e) {}
  if (!restoreTries) document.body.classList.add('restoring');
  let user;
  try { user = await api('/api/auth/me'); }
  catch (error) {
    document.body.classList.remove('restoring');
    if (error.status !== 401) return restoreLater(restoreSession);
    localStorage.removeItem('smartclass-signed-in');
    if (restoreTries) setLoginMessage('');
    return;
  }
  if (currentUser) return;  // signed in by hand meanwhile
  if (restoreTries) setLoginMessage('');
  try {
    const {page, place, who} = history.state || {}, lecture = sessionStorage.getItem('smartclass-lecture'), fromLink = Boolean(pendingCheckin || pendingJoin);
    enterApp(user, true);
    document.body.classList.remove('restoring');  // from here a slow page never hides the sign-in board
    if (who === currentUser.email && (page?.course || page?.assignment || page?.draft) && !fromLink) await openPage({page});
    else if (lecture && !fromLink) {
      await openLecture(Number(lecture));
      if (page?.lecture === Number(lecture)) returnToPlace(place);
    }
  } catch (error) {
    if (![403, 404].includes(error.status)) showToast(error.message, true);  // else deleted meanwhile: the course list stays
    history.replaceState({page: {home: true}, who: currentUser?.email}, '');
  } finally { document.body.classList.remove('restoring'); }
}

// A page that was loaded in a moment without a connection: whoever is signed in gets in as soon as it is back.
let restoreTries = 0;
function restoreLater(again) {
  setLoginMessage('No connection to SmartClass. Trying again…', true);
  const go = () => {
    clearTimeout(timer);
    window.removeEventListener('online', go);
    if (!currentUser && !otpEmail) again();
  };
  const timer = setTimeout(go, Math.min(15000, 1000 * 2 ** restoreTries++));
  window.addEventListener('online', go);
}

// The administrator was here before. The mark in localStorage opens nothing: the server decides again.
async function restoreAdmin() {
  if (!restoreTries) document.body.classList.add('restoring');
  const answer = await fetch('/api/admin/me', {cache: 'no-store'}).catch(() => null);
  if (answer?.ok) return location.replace('/admin');
  document.body.classList.remove('restoring');
  if (!answer || answer.status >= 500) return restoreLater(restoreAdmin);
  localStorage.removeItem('smartclass-admin');
  setLoginMessage('Your session ended. Sign in again to continue.', true);
}

async function requestOtp() {
  if (noMail()) {
    setLoginMessage(serverFeatures.invites ? 'Email codes are not connected on this site yet. For now, sign in with one of the test accounts.'
      : 'Email codes are not connected on this site yet.');
    return byId('login-msg').scrollIntoView({block: 'nearest'});
  }
  const email = loginEmail();
  if (!email) { byId('email-input').focus(); return setLoginMessage('Please enter your institutional email.', true); }
  const wait = Math.ceil((otpResendAt - Date.now()) / 1000);
  if (email === otpEmail && wait > 0) return setLoginMessage(`You can request a new code in ${wait} ${wait === 1 ? 'second' : 'seconds'}.`, true);
  if (byId('otp-request').disabled) return;  // a second Enter, before the first was answered
  const buttons = [byId('otp-request'), byId('otp-resend')];
  buttons.forEach(b => { b.disabled = true; });
  setLoginMessage('Requesting your verification code…');
  try {
    const data = await api('/api/auth/request-otp', {method: 'POST', json: {email}});
    if (serverFeatures.demo && !data.demo_code) return setLoginMessage('This email is not in the demo. Use one of the two buttons above.', true);
    otpEmail = email;
    otpResendAt = Date.now() + OTP_RESEND_MS;
    showOtpBox();
    startOtpTimer(data.expires_in_seconds);
    showDemoCode(data.demo_code);
    setLoginMessage(data.demo_code ? '' : serverFeatures.signup ? 'Check your inbox and spam folder for an 8-digit code.'
      : 'Check your inbox. If this email is registered, an 8-digit code is on its way.');
    return data.demo_code;
  } catch (error) {
    if (error.status === 429) {  // a code that was sent before a reload or a lost answer still works
      if (email !== otpEmail || Date.now() >= otpDeadline) { stopOtpTimer(); byId('otp-timer-box').classList.add('hidden'); }  // the old time is of another code
      otpEmail = email;
      showOtpBox();
    }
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
  if (byId('otp-signin').disabled) return;  // the same code was sent a moment ago, and it works only once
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

let lastUser = '';
function enterApp(user, reloaded = false) {
  if (user.administrator && !user.role) return location.assign('/admin');  // the code was of the administrator
  // Half-written forms wait for the same person after a session ends, and never for somebody else.
  if (lastUser && lastUser !== user.email) {
    document.querySelectorAll('#assignment-create-form, #edit-assignment-form, #poll-compose-form, .forum-composer').forEach(form => form.reset());
  }
  lastUser = user.email;
  currentUser = user;
  try { localStorage.setItem('smartclass-signed-in', '1'); localStorage.setItem('smartclass-account', user.email); if (!user.administrator) localStorage.removeItem('smartclass-admin'); } catch (e) {}
  stopOtpTimer();
  showDemoCode(null);
  otpEmail = ''; otpResendAt = 0;
  byId('signup-name').value = '';
  if (byId('login-section').contains(document.activeElement)) shownPage ||= 'sign-in';  // the keyboard goes on to the title of the first page
  ['login-section', 'otp-timer-box', 'otp-box', 'signup-name-box'].forEach(id => byId(id).classList.add('hidden'));
  ['sync-controls', 'notification-wrap', 'user-badge', 'logout-btn'].forEach(id => byId(id).classList.remove('hidden'));
  byId('admin-link').classList.toggle('hidden', !user.administrator);
  byId('badge-name').textContent = user.name;
  byId('badge-role').textContent = user.role;
  byId('badge-avatar').textContent = user.name.split(/\s+/).map(part => part[0]).slice(0, 2).join('').toUpperCase();
  byId('dashboard-user-name').textContent = user.name;
  notificationInitialized = false;
  loadNotifications();
  startAutoSync();
  // A new sign-in starts at home. After a reload the page that was open comes next, so home is not a step of its own.
  const comesBack = reloaded && history.state?.page && history.state.who === user.email;
  if (!comesBack) history.replaceState({page: {home: true}, who: user.email}, '');
  goHome(comesBack);
  openCheckinLink();
  openJoinLink();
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

async function logout() {
  if (hasSummaryDraft() && !await sure('A lecture summary is not saved yet. Sign out and lose it?', 'Sign out', {danger: true})) return;
  try { await api('/api/auth/logout', {method: 'POST'}); }
  catch (error) { return showToast('Could not sign out. Check your connection and try again.', true); }
  showSignIn();
  try { [DRAFT, PRACTICE_DRAFTS, NOTE_DRAFT, POLL_DRAFT, ...WORK_DRAFTS].forEach(name => sessionStorage.removeItem(name)); } catch (e) {}  // what somebody was writing
  forgetSummaryDrafts();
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
  answerSure?.(false);
  closeWindows();  // no window of the person before stands over the sign-in
  hideAllSections();
  tabOfCourse.clear();
  if (autoSyncInterval) clearInterval(autoSyncInterval);
  autoSyncInterval = null;
  resetSummaryPanel();
  stopOtpTimer();
  lastDashboardPayload = '';
  currentCourseId = currentSessionId = currentAssignmentId = null;
  currentCourseTitle = currentCourseDescription = '';
  // Nothing of the previous user stays in the page for the next person at this computer.
  ['courses-list', 'side-course-list', 'course-students-list', 'notification-items'].forEach(id => byId(id).replaceChildren());
  ['course-students-list', 'assignments-list'].forEach(id => delete byId(id).dataset.signature);
  notificationState = {unread_total: 0, unread_by_course: {}, items: []};
  notificationInitialized = false;
  showUnreadTotal(0);
  ['user-badge', 'logout-btn', 'otp-box', 'signup-name-box', 'otp-timer-box', 'sync-controls', 'notification-wrap', 'notification-panel',
   'join-course-overlay', 'edit-assignment-overlay', 'submit-assignment-overlay'].forEach(id => byId(id).classList.add('hidden'));
  byId('login-section').classList.remove('hidden');
  byId('otp-input').value = '';
  setLoginMessage('');
  if (!noMail()) byId('email-input').focus();
}
