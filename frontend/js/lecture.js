/* The page of one lecture: opening it, its tabs with their unread badges, its name, and what changes when it ends. */

let tabToChoose = false;  // a live lecture just opened and nobody chose a tab yet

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

// When the lecture ends, whoever is writing a question, a reply or a comment stays there.
function fieldInUse() {
  const field = document.activeElement;
  return field?.matches('.session-extras-grid [data-panel] textarea') && field.value.trim() ? field : null;
}

function openSessionView(sessionId, isActive) {
  const again = currentSessionId === Number(sessionId), ended = again && currentSessionIsActive && !isActive;
  const field = ended && fieldInUse(), writing = field && field.closest('[data-panel]').dataset.panel;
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
  withLongWords(byId('session-course-name'));
  const tabs = SESSION_TABS[currentUser.role][isActive ? 'live' : 'after'];
  showSessionTabs(tabs);
  setSessionTab(tabs.includes(writing) ? writing : tabs[0]);
  byId('session-view-section').dataset.role = currentUser.role;
  byId('session-view-section').classList.toggle('after-class', currentUser.role === 'lecturer' && !isActive);
  letIn(!isActive || currentUser.role !== 'student');  // a student waits for the status, see scanner.js
  byId('student-active-tools').classList.remove('is-skipped', 'is-closed');
  tabToChoose = Boolean(isActive) && currentUser.role === 'student';  // an open poll comes first, see discussion.js
  const composer = document.querySelector('.forum-composer'), staff = currentUser.role === 'lecturer';
  // A student comes here to ask, a lecturer to answer.
  if (staff) byId('session-forum-posts').after(composer, byId('forum-name-note')); else byId('forum-filters').before(composer, byId('forum-name-note'));
  if (writing) field.focus({preventScroll: true});  // hiding and moving it took the keyboard away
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
    mobilePhotoPath = null;  // asked for with the first state, when the check-ins are open
    byId('mobile-photo-link').textContent = 'Preparing phone link…';
    refreshQrCode();
    qrInterval = setInterval(tickQrTimer, 200);
  }
  loadSessionForum();
  loadSessionPolls();
  resetSummaryPanel();
  loadSessionSummary().then(resumeSummaryJobIfRunning);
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
  byId('lecture-title-custom').textContent = readingOrder(title) || '';
  withLongWords(byId('lecture-title-custom'));
  byId('lecture-title-custom').classList.toggle('hidden', !title);
  byId('lecture-title-default').classList.toggle('hidden', Boolean(title));
  updateSideNav();
}

function renameCurrentLecture() {
  editTitleInPlace(byId('lecture-title'), currentLectureTitle || '', `Lecture #${lectureNumber(currentSessionId)}`, async (title) => {
    const id = currentSessionId;
    await api(`/api/sessions/${id}`, {method: 'PATCH', json: {title}});
    if (id === currentSessionId) setLectureTitle(title);
    lastCoursePayload = '';
    showToast(title ? '✓ Lecture renamed' : '✓ Lecture name cleared');
  });
}

// Delete a finished lecture with everything recorded in it (lecturer only).
async function deleteLecture(sessionId, title, fromLecturePage = false) {
  if (!currentUser || currentUser.role !== 'lecturer') return;
  if (!await sure(`${title ? `Delete the lecture "${title}"?` : `Delete lecture #${lectureNumber(sessionId)}?`}\n\nIts slides, attendance, questions, polls and summary will be removed. This cannot be undone.`, 'Delete lecture', {danger: true})) return;
  try {
    await api(`/api/sessions/${sessionId}`, {method: 'DELETE'});
    showToast(title ? `The lecture "${title}" was deleted` : `Lecture #${lectureNumber(sessionId)} deleted`);
    lastCoursePayload = '';
    if (fromLecturePage) goBackToCourse();
    else loadRealSessionsForCourse();
  } catch (error) { showToast(error.message, true); }
}

function deleteCurrentLecture() { if (currentSessionId) deleteLecture(currentSessionId, currentLectureTitle, true); }

async function refreshSessionStatus() {
  const id = currentSessionId;
  if (!id) return;
  try {
    const status = await api(`/api/sessions/${id}/status`);
    if (id !== currentSessionId) return;
    if (status.is_active !== currentSessionIsActive) {
      const writing = fieldInUse();
      const hadSlides = SCLive.view().slideCount > 0;
      const turn = turns;
      openSessionView(id, status.is_active);
      turns = turn;  // the same page is drawn again. A page that was asked for and is still loading opens as usual
      if (writing && !status.is_active) return showToast('The lecture has ended. You can still send what you are writing.');
      if (!status.is_active) showToast(currentUser.role === 'lecturer' ? 'The lecture has ended.'
        : hadSlides ? 'The lecture has ended. The slides stay here.' : 'The lecture has ended.');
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

// What this person can open now, the first one first. Practice and assignments are in the page of the course.
const SESSION_TABS = {
  lecturer: {live: ['attendance', 'forum', 'polls'], after: ['unclear', 'summary', 'forum', 'polls', 'attendance']},
  student: {live: ['forum', 'polls'], after: ['summary', 'forum', 'polls']}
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
  keepTabInSight(byId(`tab-${name}`));
  document.querySelectorAll('.session-extras-grid [data-panel]').forEach(panel => {
    panel.classList.toggle('tab-hidden', panel.dataset.panel !== name);
    panel.setAttribute('aria-labelledby', `tab-${panel.dataset.panel}`);
  });
  updateTabBadges();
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
