/* The bell: notifications inside the site, the unread numbers on the course cards, and the switch of the updates by email. */

let notificationState = {unread_total:0,unread_by_course:{},items:[]};
let notificationInitialized = false;
let notificationMutationVersion = 0;
let lastNotificationIds = new Set();

/* Persistent in-app notifications: polled with the existing 5s sync. */
function updateCourseUnreadBadges() {
  document.querySelectorAll('.course-card[data-course-id]').forEach(card => {
    const count = Number((notificationState.unread_by_course || {})[card.dataset.courseId] || 0);
    const badge = card.querySelector('.course-notice-count');
    if (badge) {badge.classList.toggle('hidden', !count);badge.textContent = count > 99 ? '99+' : String(count);}
  });
}

// The number on the bell, also in its name, for whoever listens to the page.
function showUnreadTotal(total) {
  const count = byId('notification-count'), text = total > 99 ? '99+' : String(total || 0);
  count.classList.toggle('hidden', !total);
  count.textContent = text;
  byId('notification-button').setAttribute('aria-label', total ? `Notifications: ${text} unread` : 'Notifications');
}

function toggleNotificationPanel(force = null) {
  const node = byId('notification-panel');
  const open = force === null ? node.classList.contains('hidden') : Boolean(force);
  node.classList.toggle('hidden', !open);
  byId('notification-button').setAttribute('aria-expanded', String(open));
  if (open) { loadNotifications(); loadEmailChoice(); }
}

// Only for students, and only when the site can send emails.
function showEmailChoice({available, on, has_mailbox}) {
  byId('email-updates').classList.toggle('hidden', !available);
  byId('email-updates-on').checked = on;
  byId('email-updates-help').textContent = has_mailbox ? 'New assignments, grades, and a reminder a day before an assignment is due'
    : 'This test account has no mailbox, so no email is sent to it';
}
async function loadEmailChoice() {
  try { showEmailChoice(await api('/api/email-updates')); } catch (error) { console.warn('Could not load the choice about emails:', error); }
}
async function chooseEmailUpdates(box) {
  box.disabled = true;
  try {
    showEmailChoice(await api('/api/email-updates', {method: 'POST', json: {on: box.checked}}));
    showToast(box.checked ? '✓ You will get updates by email' : '✓ Updates by email are off');
  } catch (error) { box.checked = !box.checked; showToast(error.message, true); }
  box.disabled = false;
}

function formatNoticeTime(iso) {
  if (!iso) return '';
  const value = new Date(iso);
  return Number.isNaN(value.valueOf()) ? ''
    : value.toLocaleString(pageLocale(), {dateStyle: 'short', timeStyle: 'short'});
}

// The message of these is only a name or a question that somebody wrote, so "Exam" stays "Exam" on a Hebrew page.
const OWN_WORDS = new Set(['new_assignment', 'all_submitted', 'submission_added', 'new_poll', 'course_page']);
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
      // In the lecture itself the bar "A poll is open" already says it, at the same place on the screen, and whoever is inside knows that it started.
      const onScreen = latest && ['new_poll', 'new_session'].includes(latest.kind) && Number(latest.target_id) === currentSessionId;
      if (latest && !onScreen) { if (latest.kind === 'new_session' && currentUser.role === 'student') callToLecture(latest); else showToast(latest.title); }
      if ((data.items || []).some(n => n.kind === 'enrolled' && !lastNotificationIds.has(n.id))) loadCourses();
    }
    lastNotificationIds = ids;
    notificationInitialized = true;
    const signature = JSON.stringify(data);
    if (signature === JSON.stringify(notificationState) && data.items.length) return;  // the first answer may be empty, like the state before it
    notificationState = data;
    showUnreadTotal(data.unread_total);
    updateCourseUnreadBadges();
    const list = byId('notification-items');
    list.replaceChildren();
    if (!data.items || !data.items.length) {
      list.replaceChildren(makeNode('div', 'notice-empty', currentUser.role === 'lecturer' ? 'New questions, submissions and requests to join will appear here.'
        : 'New lectures, polls and assignments will appear here.'));
      return;
    }
    data.items.forEach(note => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'notice-entry' + (!note.read ? ' unread' : '');
      const title = document.createElement('strong'); title.dir = 'auto'; title.textContent = readingOrder(note.title);
      const message = document.createElement('span'); message.dir = /[א-ת]/.test(note.message) ? 'rtl' : 'auto'; message.textContent = (/[א-ת]/.test(note.message) ? holdFormulas(note.message) : note.message).replace(/( · due )(\d{4}-\d\d-\d\dT\d\d:\d\dZ)$/, (all, words, due) => words + dueText(due));
      const meta = document.createElement('small'); meta.append(userText('bdi', '', note.course_title || note.course_id), ` · ${formatNoticeTime(note.created_at)}`);
      const ownLecture = note.kind === 'attendance' && !/^Lecture #\d+$/.test(note.message);
      if (OWN_WORDS.has(note.kind) || ownLecture) message.setAttribute('data-no-translate', '');
      [title, message].forEach(withLongWords);
      btn.append(title,message,meta);
      btn.onclick = () => openNotification(note);
      list.appendChild(btn);
    });
  } catch (e) { console.warn('Notification sync unavailable:',e); }
}

// The lecturer started: the lecture comes to the screen of every student who is here. Whoever is in the middle of something is asked first.
async function callToLecture(note) {
  if (SCTour.running || document.querySelector('.join-overlay:not(.hidden)')) return showToast(note.title);
  const typed = [...document.querySelectorAll('textarea, input:not([type]), input[type="text"], input[type="file"]')].some(field => !field.readOnly && field.checkVisibility() && field.value.trim());
  const busy = typed || currentAssignmentId || (currentSessionId && currentSessionIsActive) || document.fullscreenElement || byId('practice').checkVisibility();
  const turn = turns, user = currentUser.email;
  try {
    const {is_active, course_title} = await api(`/api/sessions/${note.target_id}/status`);
    if (!is_active || currentUser?.email !== user) return;
    if ((busy || turn !== turns) && !await askToEnter(note.target_id, course_title)) return;
    if (currentSessionId === note.target_id) return;  // already there in another way
    api(`/api/notifications/${note.id}/read`, {method: 'POST'}).then(loadNotifications).catch(() => {});
    await openLecture(note.target_id);
    showToast('The lecture has started');
  } catch (error) { showToast(note.title); }
}

// The question leaves the screen when the lecture is over before it was answered.
async function askToEnter(sessionId, courseTitle) {
  const answer = sure(`The lecture in "${courseTitle}" has started. Enter now?`, 'Enter the lecture', {uninvited: true}), mine = answerSure;
  const watch = setInterval(async () => {
    const over = await api(`/api/sessions/${sessionId}/status`).then(({is_active}) => !is_active, error => error.status === 404);
    if (over && answerSure === mine) { mine(false); showToast('This lecture has already ended.'); }
  }, 5000);
  try { return await answer; } finally { clearInterval(watch); }
}

// A new grade stays unread until its assignment is on the screen: opening the course is not enough.
function markGradeRead(assignmentId) {
  const unread = notificationState.items.filter(note => !note.read && ['grade_approved', 'revision_requested'].includes(note.kind) && note.target_id === assignmentId);
  if (unread.length) Promise.all(unread.map(note => api(`/api/notifications/${note.id}/read`, {method: 'POST'}))).then(loadNotifications).catch(error => console.warn(error));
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
    showUnreadTotal(0);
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
    if (note.target_type === 'session' && note.target_id) {
      await openLecture(note.target_id);
      // The text of the question is in the notification, so the page goes to the question itself.
      if (/^forum_/.test(note.kind)) setSessionTab('forum');
      else if (/poll/.test(note.kind)) setSessionTab('polls');
      return;
    }
    let turn = turns;
    const course = await api(`/api/courses/${encodeURIComponent(note.course_id)}`);
    if (turn !== turns) return;  // another page was opened meanwhile, and it stays
    const shown = openCourseView(course.course_id, course.title, course.description);
    turn = turns;
    await shown;
    if (turn !== turns) return;
    if (note.kind === 'join_request') showCourseTab('students');
    if (note.kind === 'course_page') showCourseTab('page');
    if (note.target_type === 'assignment' && note.target_id) {
      const assignment = await api(`/api/assignments/${note.target_id}`);
      if (turn === turns) openAssignmentView(assignment.id, assignment.title);
    }
  } catch (e) { if (currentUser) { goHome(); showToast(e.message, true); } }
}

document.addEventListener('click', event => {
  if (!byId('notification-wrap').contains(event.target)) toggleNotificationPanel(false);
});
