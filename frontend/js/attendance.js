/* Lecturer attendance: the QR on the board, counting the room, and the cross-check.
   The lecturer's own headcount is the reference. A photo estimate only suggests a number. */

/* Attendance runs itself in three stages (decided by the server state, so a page refresh keeps the stage):
   qr      → check-ins open: the QR fills the screen and only "Close check-in" closes it
   verify  → check-ins locked: classroom photo + cross-check
   done    → approved: the whole attendance section is replaced by one summary line */

let photoPhoneOrigin = location.origin;

// ---- Classroom photo from the computer's camera --------------------------------------
// <input capture> opens the camera only on phones; desktop browsers show a file picker instead.
// On a computer we open the webcam in a dialog, capture a frame and send it like a chosen file.
let classCameraStream = null, classCameraFacing = 'environment', classCameraBlob = null;
let classCameraRun = 0;  // closing the camera while it is still starting cancels that start

let qrExpiresAt = 0;
let qrDurationMs = 10000;
let qrRefreshing = false;
let lastAttendanceState = null;

let classPhoto = null;          // a photo that is chosen as a file (room-photos.js)
let classPhotoButton = null;    // whether it has a camera button of its own now
let classPhotoSession = null;   // the lecture it belongs to
let estimateRunning = false;
let scanRound = null;           // the attendance round in which the guided camera was opened
let photoRound = null;          // and the one in which the file was chosen

function updateQrDisplay(codeText, qrText = codeText) {
  if (!codeText || byId('live-qr-text').textContent === codeDigits(codeText)) return;
  byId('live-qr-text').textContent = codeDigits(codeText);
  byId('live-qr-img').src = qrImageUrl(qrText);
  byId('live-qr-img').classList.remove('hidden');
}

// One question before the lecture ends. It also says what is still missing in the attendance.
const END_LECTURE = 'End the whole lecture? Slides and polls stop, and it cannot be reopened.';
const END_WITHOUT = {
  NO_HEADCOUNT: `${END_LECTURE}\n\nThere is no headcount. Attendance will be approved without comparing it with the room.`,
  MORE_CHECKINS: `${END_LECTURE}\n\nThere are more check-ins than people you counted. Attendance will be approved with this mismatch.`
};

const REQUEST_WAITS = '1 request from home still waits. You can decide after the lecture too.';
const REQUESTS_WAIT = 'requests from home still wait. You can decide after the lecture too.';

function missingBeforeEnd({attendance_approved, crosscheck}) {
  if (attendance_approved) return null;
  if (crosscheck.status === 'more_checkins') return 'MORE_CHECKINS';
  return crosscheck.status === 'no_count' && crosscheck.scanned ? 'NO_HEADCOUNT' : null;
}

// Ending also approves the attendance, so the question says with which numbers.
function attendanceAtEnd({attendance_approved, crosscheck}, missing) {
  if (attendance_approved || missing) return [];
  if (crosscheck.status === 'no_count') return ['Nobody checked in and nobody was counted, so the report will show every student as absent.'];
  return [`This also approves the attendance: ${crosscheck.scanned} on the list, ${crosscheck.people} counted in the room.`];
}

async function endLecture() {
  const id = currentSessionId;
  if (!id || currentUser.role !== 'lecturer') return;
  const button = byId('btn-end-lecture');
  button.disabled = true;
  try {
    const state = await api(`/api/sessions/${id}/live-state`), missing = missingBeforeEnd(state);
    const lines = [END_WITHOUT[missing] || END_LECTURE, ...attendanceAtEnd(state, missing)], waiting = SCExceptions.waiting(state);
    if (waiting) lines.push(waiting === 1 ? REQUEST_WAITS : `${waiting} ${REQUESTS_WAIT}`);
    if (id !== currentSessionId || !await sure(lines.map(line => SC_I18N.t(line)).join('\n\n'), 'End lecture', {danger: true})) return;
    const result = await api(`/api/sessions/${id}/close`, {method: 'POST', json: {approve_mismatch: missing !== null}});
    if (id !== currentSessionId) return;
    await openLecture(id);  // the same lecture, now with what happened in it
    showToast(`Lecture finished · Checked in: ${result.checked_in_count} · Headcount: ${result.headcount ?? 'not counted'}`);
  } catch (error) {
    // Somebody checked in while the question was open: nothing was ended, and the page shows the new numbers.
    showToast(END_WITHOUT[error.code] ? 'A student just checked in. Look at the attendance, then end the lecture again.' : error.message, true);
    loadLecturerLiveState();
  } finally { button.disabled = false; }
}

function renderAttendanceCrosscheck(state) {
  const box = byId('attendance-crosscheck');
  const c = state.crosscheck || {status: 'no_count', message: ''};
  const signature = JSON.stringify([c, state.attendance_approved]);
  if (box.dataset.signature === signature) return;
  box.dataset.signature = signature;
  box.className = 'att-check ' + (state.attendance_approved ? 'approved' : c.status);
  box.replaceChildren();
  const title = document.createElement('strong');
  title.textContent = state.attendance_approved ? '✓ Attendance approved'
    : {no_count: 'Waiting for your headcount', more_checkins: '⚠ More check-ins than students counted',
       more_people: 'More students counted than check-ins', match: '✓ The numbers match'}[c.status];
  const text = document.createElement('div'); text.textContent = c.message;
  box.append(title, text);
  if (c.without_phone) box.append(makeNode('div', 'sc-hint', c.without_phone === 1 ? 'This includes 1 student without a phone.' : `This includes ${c.without_phone} students without a phone.`));
  if (c.status === 'match' && !state.attendance_approved && c.scanned) box.append(makeNode('div', 'sc-hint', 'This compares numbers, not names. To be sure, call a few names from the list.'));
  if (c.late && !state.attendance_approved && c.scanned === c.people) box.append(makeNode('div', 'sc-hint', 'The students you added as late are not part of this number. If they were already in the room when you counted, one check-in too many is possible.'));
  if (state.attendance_approved) return;  // the summary strip replaces this card
  const actions = document.createElement('div'); actions.className = 'att-actions';
  const btn = (label, cls, fn) => { const b = document.createElement('button'); b.type = 'button'; b.className = cls; b.textContent = label; b.onclick = fn; actions.appendChild(b); };
  if (c.status === 'more_checkins') {
    // Spec: (א) cancel & open a new attendance round, (ב) count again, (ג) approve anyway
    btn('Start attendance again', 'btn btn-quiet', () => confirmRestartAttendance(state.attendance_round));
    btn('Count the room again', 'btn btn-marker', recountRoom);
    btn('Approve anyway', 'btn btn-quiet', () => approveAttendance(true));
  } else if (c.status === 'more_people' || c.status === 'match') {
    btn(c.status === 'match' ? '✓ Approve' : 'Approve', 'success-btn', () => approveAttendance(false));
    btn('Count again', 'secondary-btn', recountRoom);
  }
  if (actions.childElementCount) box.appendChild(actions);
}

async function confirmRestartAttendance(round) {
  if (await sure('Discard all check-ins, the requests from home and the students you added, and open a new attendance QR? Students at home get a new number.', 'Start attendance again', {danger: true})) resetAttendanceFlow(round);
}

function recountRoom() {
  const field = byId('manual-people-count');
  field.scrollIntoView({behavior: 'smooth', block: 'center'});
  field.focus({preventScroll: true});
  field.select();
}

async function approveAttendance(approveMismatch) {
  if (savingAttendance) return;
  savingAttendance = true;
  try {
    await api(`/api/sessions/${currentSessionId}/approve`, {method: 'POST', json: {approve_mismatch: Boolean(approveMismatch)}});
    await loadLecturerLiveState();
    focusIfLost(byId('summary-count-text'));
    showToast('✓ Attendance approved · The report is ready to download');
  } catch (error) { showToast(error.message, true); }
  finally { savingAttendance = false; }
}

async function resetAttendanceFlow(round) {
  if (!currentSessionId || currentUser.role !== 'lecturer') return;
  try {
    await api(`/api/sessions/${currentSessionId}/reset-attendance`, {method: 'POST', json: {round}});
    clearClassPhoto();
    byId('manual-people-count').value = '';
    qrIsEnabled = true;
    updateQrToggleUI();
    await refreshQrCode();
    await loadLecturerLiveState();
    showToast('✓ Check-ins reset. A new attendance round is now open for this lecture.');
  } catch (error) { showToast(error.message, true); }
}

function updateQrToggleUI() {
  const button = byId('qr-toggle-button');
  if (!button) return;
  button.textContent = qrIsEnabled ? 'Close check-in' : 'Reopen check-ins';
  button.setAttribute('aria-pressed',String(!qrIsEnabled));
  byId('live-qr-img').classList.toggle('hidden', !qrIsEnabled);
  if (!qrIsEnabled) {
    byId('live-qr-text').textContent = 'Check-ins locked';
    byId('qr-timer-text').textContent = 'Paused';
    byId('qr-timer-bar').style.width = '0%';
  }
}

async function toggleAttendanceQr() {
  if (!currentUser || !currentSessionId || currentUser.role !== 'lecturer') return;
  const button = byId('qr-toggle-button');
  button.disabled = true;
  const sessionId = currentSessionId;
  const intended = !qrIsEnabled;
  try {
    await api(`/api/sessions/${sessionId}/qr-control`, {method: 'POST', json: {enabled: intended}});
    if (sessionId !== currentSessionId) return;
    qrIsEnabled = intended;
    updateQrToggleUI();
    if (qrIsEnabled) { loadMobilePhotoUrl(); await refreshQrCode(); showToast('Check-ins reopened'); }
    await loadLecturerLiveState();
  } catch (error) { showToast(error.message, true); }
  finally { button.disabled = false; }
}

function applyQrResponse(data) {
  if (!data) return;
  qrIsEnabled = data.qr_enabled !== false;
  updateQrToggleUI();
  if (!qrIsEnabled || !data.qr_code) return;
  updateQrDisplay(data.qr_code, data.qr_text);
  setPhoneOrigin(data.qr_text);
  qrDurationMs = Math.max(1000, Number(data.period_seconds || 10) * 1000);
  qrExpiresAt = Date.now() + Math.max(0, Number(data.expires_in_seconds || 0) * 1000);
  tickQrTimer();
}

async function refreshQrCode() {
  const id = currentSessionId;
  if (qrRefreshing || !currentSessionIsActive || currentUser.role !== 'lecturer') return;
  qrRefreshing = true;
  try {
    const data = await api(`/api/sessions/${id}/qr`);
    if (id === currentSessionId && currentSessionIsActive) applyQrResponse(data);
  } catch (error) {
    if (qrIsEnabled) {
      byId('qr-timer-text').textContent = 'Retrying…';
      qrExpiresAt = Date.now() + 1500;
    }
  } finally { qrRefreshing = false; }
}

function tickQrTimer() {
  if (!currentSessionIsActive || !currentUser || currentUser.role !== 'lecturer' || !qrIsEnabled) return;
  const remaining = Math.max(0, qrExpiresAt - Date.now());
  byId('qr-timer-text').textContent = `${(remaining / 1000).toFixed(1)} sec`;
  byId('qr-timer-bar').style.width = `${Math.min(100, remaining / qrDurationMs * 100)}%`;
  if (remaining < 50 && !qrRefreshing) refreshQrCode();
}

let liveStateAsked = 0, liveStateShown = 0;  // an answer that arrives after a newer one is dropped
async function loadLecturerLiveState() {
  if (!currentUser || currentUser.role !== 'lecturer' || !currentSessionId) return;
  const id = currentSessionId;
  if (classPhotoSession !== id) { lastAttendanceState = null; clearClassPhoto(); classPhotoSession = id; byId('manual-people-count').value = ''; byId('class-photo-message').textContent = ''; }
  try {
    const turn = ++liveStateAsked, state = await api(`/api/sessions/${id}/live-state`);
    if (id !== currentSessionId || turn < liveStateShown) return;
    liveStateShown = turn;
    const people = state.headcount ?? null;
    const before = lastAttendanceState;
    if (before && state.attendance_round < before.attendance_round) return;  // an answer that was late
    lastAttendanceState = state;
    if (before && state.attendance_round !== before.attendance_round) startNewRound();
    else if (mobilePhotoPath === null && state.is_active && !state.attendance_approved) loadMobilePhotoUrl();
    if (typeof state.qr_enabled === 'boolean' && state.qr_enabled !== qrIsEnabled) {
      qrIsEnabled = state.qr_enabled;
      updateQrToggleUI();
      if (qrIsEnabled) refreshQrCode();
    }
    renderAttendanceCrosscheck(state);
    renderPhotoEstimate(state.photo);
    updateScanEntry();
    closeOldScan(state);
    SCExceptions.drawLecturer(state);
    ['live-checkin-count', 'verify-checkins'].forEach(name => { byId(name).textContent = state.checked_in_count; });
    byId('live-checkin-label').textContent = state.checked_in_count === 1 ? 'student checked in' : 'students checked in';
    byId('checkin-share-text').textContent = [ofCourse(state.student_count), ...SCExceptions.byHandText(state)].join(' · ');
    byId('live-headcount').textContent = people ?? '—';
    byId('lecturer-active-tools').dataset.photo = people === null ? '' : '1';  // step 2 is done
    renderCheckinList(state.students || []);
    // The report shows the clock of this computer on the day of the lecture (summer time included).
    byId('attendance-report-link').href = `/api/sessions/${id}/attendance-report?format=xlsx&${fileClock(new Date(state.approved_at || Date.now()))}&language=${document.documentElement.lang}`;
    if (state.is_active) applyAttendanceStage(state);
    else renderAttendanceSummary(state);
  } catch (error) { console.warn('Could not update lecture attendance:', error); }
}

// This page may be on the classroom screen, so names stay hidden until the lecturer asks for them.
function showCheckinNames(show) {
  byId('live-checkin-list').classList.toggle('hidden', !show);
  const button = byId('checkin-names-button');
  button.setAttribute('aria-expanded', String(show));
  button.textContent = show ? 'Hide names' : 'Show names';
}

function renderCheckinList(students) {
  const list = byId('live-checkin-list');
  const signature = JSON.stringify(students);
  if (list.dataset.signature === signature) return;  // redraw only on a change, so scrolling is kept
  list.dataset.signature = signature;
  list.replaceChildren();
  if (!students.length) { list.innerHTML = '<span class="sc-muted">Waiting for the first student…</span>'; return; }
  students.forEach(student => {
    const row = document.createElement('div');
    row.className = 'sc-checkin-row';
    row.setAttribute('data-no-translate', '');
    const name = document.createElement('span');
    name.dir = 'auto';
    name.textContent = '✓  ' + (student.name || student.email);
    const time = document.createElement('small');
    time.textContent = student.time ? new Date(student.time).toLocaleTimeString(pageLocale(), {hour:'2-digit',minute:'2-digit'}) : '';
    row.append(name, time);
    list.appendChild(row);
  });
}

// "Present" is the word of the report: who scanned and who was added by hand. When both are there, each is also said alone.
const howManyCame = state => state.checked_in_count + SCExceptions.byHand(state).length;
function whoCame(state) {
  const {attendance_approved, checked_in_count: scanned, student_count: all} = state, came = howManyCame(state), others = SCExceptions.byHandText(state);
  const present = came > all ? `${came} present` : `${came} present ${ofCourse(all)}`;  // somebody can have joined or left the course
  return [...(attendance_approved ? [present] : []), ...(attendance_approved && !others.length ? [] : [`${scanned} checked in`]), ...others];
}
const ofCourse = all => `of ${all} ${all === 1 ? 'student' : 'students'} in the course`;

// One line that replaces the three steps after approval, and in lectures that ended.
function renderAttendanceSummary(state) {
  const uncounted = state.headcount == null, approved = state.attendance_approved;
  const parts = [approved ? (uncounted ? 'Attendance saved without a headcount' : '✓ Attendance approved') : 'Attendance was not approved', ...whoCame(state),
    uncounted ? (approved ? '' : 'no headcount') : `${state.headcount} counted in the room`];
  if (state.approved_with_discrepancy && !uncounted) parts.push('approved with a mismatch');
  if (state.attendance_approved && !state.class_list_saved) parts.push('class list not saved (older version)');
  byId('summary-count-text').textContent = parts.filter(Boolean).join(' · ');
  byId('attendance-seats').replaceChildren(SCAfter.seats(howManyCame(state), Math.max(howManyCame(state), state.student_count)));
  SCAfter.figure('attendance', howManyCame(state));
  byId('session-attendance-summary').classList.toggle('uncounted', approved && uncounted);
  byId('attendance-report-link').classList.toggle('hidden', !state.report_ready);
  byId('summary-restart').classList.toggle('hidden', !state.is_active);
  byId('attendance-names-button').classList.toggle('hidden', state.is_active);
  if (namesShown) loadAttendanceNames();  // somebody was added or decided about
}

/* Who was absent and who was present, after class. The groups come from the report, so the page and the file always agree.
   Like in class, the names are asked for only when the lecturer presses the button. */
let namesShown = false;
function showAttendanceNames(show) {
  namesShown = show;
  const button = byId('attendance-names-button');
  button.setAttribute('aria-expanded', String(show));
  button.textContent = show ? 'Hide names' : 'Show names';
  byId('attendance-names').classList.add('hidden');
  byId('attendance-names').replaceChildren();
  if (show) loadAttendanceNames();
}

async function loadAttendanceNames() {
  const id = currentSessionId;
  try {
    const names = await api(`/api/sessions/${id}/attendance-names`);
    if (id !== currentSessionId || !namesShown) return;
    byId('attendance-names').replaceChildren(...nameGroups(names));
    byId('attendance-names').classList.remove('hidden');
  } catch (error) {
    if (id !== currentSessionId || !namesShown) return;
    showAttendanceNames(false);
    showToast(error.message, true);
  }
}

function nameGroups({approved, class_list_saved, absent, waiting, unknown, present}) {
  const group = (title, people, note = '') => {
    const box = makeNode('div', 'an-group'), head = makeNode('h4'), list = makeNode('ul');
    head.append(makeNode('span', '', title), ' ', numberText('b', '', people.length));
    list.append(...people.map(({name, email}) => {
      const row = makeNode('li');
      row.append(userText('span', '', name));
      if (email !== name) row.append(userText('small', '', email));
      return row;
    }));
    box.append(head);
    if (note) box.append(makeNode('p', '', note));
    if (people.length) box.append(list);
    return box;
  };
  const groups = [];
  if (!approved) groups.push(makeNode('p', '', 'The attendance was not approved, so nobody is listed as absent.'));
  else if (class_list_saved) groups.push(group('Were absent', absent, absent.length ? '' : 'Nobody was absent.'));
  if (waiting.length) groups.push(group('Waiting for your decision', waiting, 'They asked for attendance from home. Until you decide they are not absent and not present.'));
  if (unknown.length) groups.push(group('Did not check in', unknown, 'The class list was not saved in this lecture, so we cannot tell who was absent.'));
  groups.push(group('Were present', present, present.length ? '' : 'Nobody was present.'));
  return groups;
}
['sc:lecture', 'sc:leave'].forEach(name => document.addEventListener(name, () => showAttendanceNames(false)));

// One file for the whole course: every approved lecture, every student.
const downloadCourseAttendance = button => downloadExcel(button,
  `/api/courses/${encodeURIComponent(currentCourseId)}/attendance-report`, `attendance_${currentCourseId}.xlsx`);

const WRONG_COUNT = 'Enter a valid people count, 0–1000.';
const COUNT_NOW = 'Check-ins closed. Now count the students, without yourself.';
function applyAttendanceStage(state) {
  const tools = byId('lecturer-active-tools');
  const stage = state.attendance_approved ? 'done' : (state.qr_enabled ? 'qr' : 'verify');
  const previous = tools.dataset.stage;
  tools.dataset.stage = stage;
  tools.classList.toggle('hidden', stage === 'done');
  if (stage !== previous) showCheckinNames(false);
  if (stage === 'qr' && previous === 'verify') byId('manual-people-count').value = '';  // the room is counted again
  // A lecture that opens after the attendance is done starts with the questions.
  if (stage === 'done' && !previous && activeSessionTab() === 'attendance') setSessionTab('forum');
  byId('session-attendance-summary').classList.toggle('hidden', stage !== 'done');
  if (stage === 'done') renderAttendanceSummary(state);
  if (previous === 'qr' && stage === 'verify') {
    showToast(COUNT_NOW);
    recountRoom();
  }
}

async function reopenCheckins() {
  if (!await sure('Reopen check-ins? Students will be able to scan again until you close check-in.', 'Reopen check-ins')) return;
  if (!qrIsEnabled) await toggleAttendanceQr();
}

/* ---- phone upload page ---- */
// The QR already carries the address phones can reach (PUBLIC_URL, or the address of this page).
function setPhoneOrigin(qrText) {
  if (!/^https?:/.test(qrText || '')) return;
  const origin = new URL(qrText).origin;
  if (origin === photoPhoneOrigin) return;
  photoPhoneOrigin = origin;
  setMobilePhotoUrl();
}

async function loadMobilePhotoUrl() {
  const id = currentSessionId;
  try {
    mobilePhotoPath ??= '';
    const data = await api(`/api/sessions/${id}/photo-link`);
    if (id !== currentSessionId) return;
    mobilePhotoPath = data.path;
    setMobilePhotoUrl();
  } catch (error) { byId('mobile-photo-link').textContent = 'Phone link unavailable'; }
}

function setMobilePhotoUrl() {
  if (!mobilePhotoPath) return;
  try {
    const url = new URL(mobilePhotoPath, photoPhoneOrigin + '/').href;
    byId('mobile-photo-link').href = url;
    byId('mobile-photo-link').textContent = 'Open upload page ↗';
    // Low error correction = fewer, bigger squares: much easier for a phone to read off a laptop screen.
    byId('mobile-photo-qr').src = qrImageUrl(url, undefined, 'L');
    byId('phone-qr-large').src = byId('mobile-photo-qr').src;
    const local = ['localhost', '127.0.0.1', '[::1]'].includes(new URL(url).hostname);
    byId('phone-local-note').classList.toggle('hidden', !local);
  } catch (error) { showToast('Phone link unavailable on this network.', true); }
}

async function copyMobilePhotoLink() {
  const url = byId('mobile-photo-link').href;
  if (!mobilePhotoPath || !url) return;
  try { await navigator.clipboard.writeText(url); showToast('Phone upload link copied'); }
  catch (error) { copyByHand('Copy this phone link:', url); }
}

function showPhoneQrLarge() {
  if (!byId('phone-qr-large').getAttribute('src')) { showToast('The phone link is still loading. Try again in a moment.', true); return; }
  byId('phone-qr-overlay').classList.remove('hidden');
}

function hidePhoneQrLarge() { byId('phone-qr-overlay').classList.add('hidden'); }

function takeClassPhoto() {
  const isPhone = window.matchMedia('(pointer: coarse)').matches && /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent);
  if (isPhone || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    byId('class-photo-camera').click();
    return;
  }
  openClassCamera();
}

async function openClassCamera() {
  classCameraBlob = null;
  byId('camera-overlay').classList.remove('hidden');
  byId('camera-preview').classList.add('hidden');
  byId('camera-video').classList.remove('hidden');
  ['camera-retake', 'camera-use'].forEach(id => byId(id).classList.add('hidden'));
  byId('camera-capture').classList.remove('hidden');
  byId('camera-capture').disabled = true;
  byId('camera-status').textContent = 'Starting the camera…';
  stopClassCameraStream();
  const run = classCameraRun;
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: classCameraFacing, width: { ideal: 1920 }, height: { ideal: 1080 } }, audio: false });
    if (run !== classCameraRun) { stream.getTracks().forEach(track => track.stop()); return; }
    classCameraStream = stream;
    const video = byId('camera-video');
    video.srcObject = classCameraStream;
    await video.play().catch(() => {});
    if (run !== classCameraRun) return;
    byId('camera-status').textContent = '';
    byId('camera-capture').disabled = false;
    const cameras = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
    if (run === classCameraRun) byId('camera-switch').classList.toggle('hidden', cameras.length < 2);
  } catch (error) {
    if (run !== classCameraRun) return;
    console.warn('Camera unavailable:', error);
    closeClassCamera();
    const reason = error && error.name === 'NotAllowedError'
      ? 'Camera permission was blocked. Allow the camera in the browser, or choose a photo file instead.'
      : (!window.isSecureContext ? 'The camera needs HTTPS or localhost. Choose a photo file instead.'
      : 'No camera was found on this computer. Choose a photo file instead.');
    showToast(reason, true);
    classPhoto.choose();
  }
}

function stopClassCameraStream() {
  classCameraRun++;
  if (classCameraStream) classCameraStream.getTracks().forEach(track => track.stop());
  classCameraStream = null;
  const video = byId('camera-video');
  if (video) video.srcObject = null;
}

function closeClassCamera() {
  stopClassCameraStream();
  const preview = byId('camera-preview');
  if (preview && preview.src) { URL.revokeObjectURL(preview.src); preview.removeAttribute('src'); }
  classCameraBlob = null;
  byId('camera-overlay').classList.add('hidden');
}

function switchClassCamera() {
  classCameraFacing = classCameraFacing === 'environment' ? 'user' : 'environment';
  openClassCamera();
}

function captureClassPhoto() {
  const video = byId('camera-video');
  if (!video.videoWidth) return;
  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth; canvas.height = video.videoHeight;
  canvas.getContext('2d').drawImage(video, 0, 0);
  canvas.toBlob(blob => {
    if (!blob) { showToast('Could not capture the photo. Try again.', true); return; }
    classCameraBlob = blob;
    const preview = byId('camera-preview');
    preview.src = URL.createObjectURL(blob);
    preview.classList.remove('hidden');
    video.classList.add('hidden');
    stopClassCameraStream();
    byId('camera-capture').classList.add('hidden');
    byId('camera-switch').classList.add('hidden');
    byId('camera-retake').classList.remove('hidden');
    byId('camera-use').classList.remove('hidden');
  }, 'image/jpeg', 0.92);
}

function retakeClassPhoto() {
  const preview = byId('camera-preview');
  if (preview.src) { URL.revokeObjectURL(preview.src); preview.removeAttribute('src'); }
  openClassCamera();
}

function useCapturedClassPhoto() {
  if (!classCameraBlob) return;
  const file = new File([classCameraBlob], `classroom-${Date.now()}.jpg`, { type: 'image/jpeg' });
  closeClassCamera();
  classPhoto.set(file);
}

/* ---- optional estimate from one photo of the whole class ---- */
function clearClassPhoto() {
  byId('photo-consent').checked = false;
  byId('class-photo-progress').classList.add('hidden');
  byId('photo-message').textContent = '';
  classPhoto.clear();
}

// The photo shows the class of one round, and the phone link belongs to it too. Another round may have begun on another screen.
function startNewRound() {
  loadMobilePhotoUrl();
  if (estimateRunning || !classPhoto.file) return;  // the server answers for a photo that is on its way
  classPhoto.clear();
  byId('photo-consent').checked = false;
  byId('photo-message').textContent = 'A new attendance round began, so the old photo was removed.';
}

function photoChanged() {
  if (!classPhoto?.file) photoRound = null;
  else photoRound ??= lastAttendanceState?.attendance_round ?? null;
  updateEstimateButton();
}

function updateEstimateButton() {
  const chosen = Boolean(classPhoto?.file);
  byId('photo-send').classList.toggle('hidden', !chosen);
  byId('photo-estimate-button').disabled = estimateRunning || serverFeatures.gemini === false || !chosen || !byId('photo-consent').checked;
}

function estimateFromPhotos() {
  if (!estimateRunning && classPhoto.file && byId('photo-consent').checked) sendClassPhoto({round: photoRound});
}

// The one request with a photo of the class, for a chosen file and for the guided camera, which gives its own photo.
// round: the attendance round in which the photo was taken. The server refuses it in another one.
async function sendClassPhoto({signal, round, photo = null}) {
  const id = currentSessionId, message = byId('photo-message');
  const body = new FormData();
  body.append('files', photo || classPhoto.file);
  body.append('consent', 'true');
  if (round != null) body.append('round', round);
  estimateRunning = true;
  classPhoto.lock(true);
  message.textContent = '';
  const answer = await requestWithProgress({signal, url: `/api/sessions/${id}/photos`, body, holder: byId('class-photo-progress'),
    expectedSeconds: 15, uploadLabel: 'Uploading photo', aiLabel: 'Gemini is counting', doneLabel: 'Estimate ready'});
  const {ok, data} = answer;
  estimateRunning = false;
  classPhoto.lock(false);
  if (id !== currentSessionId) return answer;
  if (ok) { if (!photo) classPhoto.showPoints(data.points); }
  else if (data.code !== 'RESTARTED') message.textContent = 'Your own headcount above still works.';  // the reason is under the bar
  loadLecturerLiveState();
  return answer;
}

/* ---- The guided camera (js/smartscan), and the same request ---- */
function updateScanEntry() {
  byId('smartscan-entry').classList.toggle('hidden', serverFeatures.smartscan !== true || !lastAttendanceState);
  byId('smartscan-open').disabled = serverFeatures.gemini === false;
  const own = serverFeatures.smartscan !== true;
  if (classPhoto && own !== classPhotoButton) { classPhotoButton = own; classPhoto.render(); }  // only then: a new button under the finger loses the press
}

function openSmartScan(opener) {
  if (currentUser?.role !== 'lecturer' || !currentSessionIsActive || serverFeatures.smartscan !== true || !lastAttendanceState) return;
  scanRound = lastAttendanceState.attendance_round;
  SmartScan.open({opener,
    canSend: () => serverFeatures.gemini !== false,
    checkedIn: () => lastAttendanceState?.checked_in_count ?? null,
    handoff: showPhoneQrLarge,
    byHand: recountRoom,
    async send(photo, {signal}) {
      if (estimateRunning) return {ok: false, status: 0, data: {code: 'BUSY', detail: 'Another photo is being counted now. Wait a moment and try again.'}};
      return sendClassPhoto({signal, round: scanRound, photo});
    }});
}

// The photo belongs to one round of one lecture. While it is being sent the server's answer says what happened.
function closeOldScan(state) {
  if (!SmartScan.isOpen() || SmartScan.sending() || SmartScan.refused()) return;
  if (state.is_active && !state.attendance_approved && state.attendance_round === scanRound) return;
  SmartScan.close('attendance changed');
  showToast('The attendance changed, so the camera was closed.', true);
}

// The lecturer always types the headcount: there is no button that copies an estimate.
function renderPhotoEstimate(photo) {
  const box = byId('photo-estimate-result');
  box.classList.toggle('hidden', !photo);
  if (!photo) return;
  if (box.dataset.counted !== photo.counted_at) byId('photo-estimate').open = true;  // e.g. just sent from the phone
  box.dataset.counted = photo.counted_at;
  byId('photo-counts').textContent = `Estimate: ${photo.people}`;
}

// A number the photo does not support is only questioned, never refused.
async function confirmHeadcount(people) {
  const photo = lastAttendanceState && lastAttendanceState.photo;
  if (!photo || people === photo.people) return true;
  return sure(`The estimate is ${photo.people}. Save ${people} anyway?`, 'Save');
}

let savingAttendance = false;  // a second press while the first is on its way does nothing
async function submitManualCount() {
  if (savingAttendance) return;
  const raw = byId('manual-people-count').value.trim();
  const count = Number(raw);
  if (raw === '' || !Number.isInteger(count) || count < 0 || count > 1000) return showToast(WRONG_COUNT, true);
  savingAttendance = true;
  try {
    if (!await confirmHeadcount(count)) return recountRoom();
    await api(`/api/sessions/${currentSessionId}/headcount`, {method: 'POST', json: {people: count}});
    byId('class-photo-message').textContent = '✓ Headcount saved';
    hideToast(COUNT_NOW);
    hideToast(WRONG_COUNT);
    await loadLecturerLiveState();
    document.querySelector('.sc-verify-card').scrollIntoView({behavior: 'smooth', block: 'nearest'});
  } catch (error) { showToast(error.message, true); }
  finally { savingAttendance = false; }
}

/* ---- live updates (js/live.js) ---- */
let liveStateTimer = null;
document.addEventListener('sc:state', ({detail}) => {
  if (!currentUser || currentUser.role !== 'lecturer') return;
  const {state, prev} = detail;
  const changed = !prev || ['checked_in_count', 'attendance_open', 'attendance_approved', 'exceptions_rev'].some(key => prev[key] !== state[key]);
  // While counting, photos sent from the phone also arrive this way. One request per second is enough for a full class.
  if (!changed && byId('lecturer-active-tools').dataset.stage !== 'verify') return;
  if (!liveStateTimer) liveStateTimer = setTimeout(() => { liveStateTimer = null; loadLecturerLiveState(); }, prev ? 700 : 0);
});

document.addEventListener('DOMContentLoaded', () => {
  classPhoto = createClassPhoto(byId('class-photo'), {takePhoto: takeClassPhoto, canTake: () => serverFeatures.smartscan !== true, changed: photoChanged,
    problem: text => { byId('photo-message').textContent = text; }});
  classPhoto.clear();
});

// The language may have changed after the address was written.
byId('attendance-report-link').addEventListener('click', ({currentTarget: link}) => { link.href = link.href.replace(/language=\w*/, `language=${document.documentElement.lang}`); });
