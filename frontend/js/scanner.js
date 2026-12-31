/* Student check-in. Four ways in, one server call:
   live camera, the phone's own camera app (it opens the link in the QR), a saved picture of the QR, or the typed code.
   Every problem is shown as one card with one sentence and one next step. */

let html5QrCode = null;

const QR_PICTURE_SIZES = [1600, 1000, 600];
const QR_SMALL_SCALES = [1.5, .75, .6, 1.25, 2, .5, .4, 3];  // the library misses some sharp codes at one size and reads them at another
let checkinCardKey = '';        // which card is on screen, so a refresh does not redraw it
let checkinSession = null;      // the lecture that card belongs to
let checkedInAt = 0;            // a status answer that left before the check-in must not undo it
let checkinBusy = false;
let lastCheckin = null;         // {sessionId, code, method}: repeated by "Try again" after a lost connection
let cameraRequest = 0;          // closing the camera while it is still starting cancels that start

const CHECKIN_ACTIONS = {
  camera: () => { clearCheckinCard(); startCameraScanner(); },
  picture: () => { clearCheckinCard(); byId('qr-picture').click(); },
  type: () => { clearCheckinCard(); byId('scan-qr-token').value = ''; byId('scan-qr-token').focus(); },
  retry: () => { clearCheckinCard(); if (lastCheckin) submitCheckin(lastCheckin); },
  refresh: () => { clearCheckinCard(); if (currentSessionId) refreshSessionStatus(); else goHome(); },
  courses: () => { clearCheckinCard(); goHome(); },
  signOut: () => { clearCheckinCard(); logout(); },
  close: () => clearCheckinCard()
};

// "Scan again" has to mean the way the student was already using.
function scanAgain(method) {
  if (method === 'typed' || (method === 'link' && !window.isSecureContext)) return {label: 'Type the new code', action: 'type'};
  if (method === 'picture') return {label: 'Choose a new picture', action: 'picture'};
  return {label: 'Scan again', action: 'camera'};
}

function checkinErrorCard(error, method) {
  switch (error.code) {
    case 'QR_EXPIRED':  // also what the server says about a wrong digit
      if (method === 'typed') return {title: 'That code did not work', text: 'Check the digits. If they are right, the code on the board has already changed, so type the new one.', label: 'Type the code', action: 'type'};
      return {title: 'That code is not valid now', text: 'The code on the board changes every 10 seconds, so use the one showing now.', ...scanAgain(method)};
    case 'CLOSED':
      return {title: 'Check-in is closed', text: 'Ask your lecturer to reopen it before you leave the room.', label: 'Check again', action: 'refresh'};
    case 'NOT_ENROLLED':
      return {title: 'You are not in this course yet', text: 'Join it with the course code from your lecturer, then scan again.', label: 'Go to my courses', action: 'courses'};
    case 'NOT_STUDENT':
      return {title: 'This is not a student account', text: 'Only students check in, so sign in with your student email.', label: 'Sign out', action: 'signOut'};
    case 'OTHER_LECTURE':
      return {title: 'That QR is for another lecture', text: 'Scan the QR on the board of this lecture, or open the other lecture first.', ...scanAgain(method)};
    case 'BAD_CODE':
      return {title: 'That is not a check-in code', text: 'The code is the 8 digits under the QR on the board.', ...(method === 'typed' ? {label: 'Type the code', action: 'type'} : scanAgain(method))};
    case 'NO_QR':
      return {title: 'No QR code found in this picture', text: 'Take it closer, with the whole QR sharp and inside the picture.', label: 'Choose another picture', action: 'picture'};
    case 'CAMERA_BLOCKED':
      return {title: 'The camera is blocked', text: 'Allow the camera for this site in the browser settings, or type the code instead.', label: 'Type the code', action: 'type'};
    case 'CAMERA_INSECURE':
      return {title: 'The camera cannot open on this page', text: "Browsers allow it only on HTTPS. Point your phone's own camera app at the QR and open the link, or type the code.", label: 'Type the code', action: 'type'};
    case 'CAMERA_MISSING':
      return {title: 'The camera did not start', text: 'It may be missing or in use by another app, so type the code instead.', label: 'Type the code', action: 'type'};
  }
  if (!error.status) return {title: 'No connection to SmartClass', text: 'You are not checked in yet. Check your internet connection.', label: 'Try again', action: 'retry'};
  return {title: 'Check-in did not work', text: error.message, label: 'Try again', action: 'retry'};
}

// The card sits in the check-in box. When that box is not on screen (a link opened by someone who is
// not enrolled, or a lecture that ended) the same card opens as a dialog.
function showCheckinCard(card, ok = false) {
  const key = JSON.stringify([card, ok]);
  const inPage = !byId('session-view-section').classList.contains('hidden') && !byId('student-active-tools').classList.contains('hidden');
  const overlay = byId('checkin-overlay');
  const host = inPage ? byId('checkin-result') : byId('checkin-overlay-result');
  if (key === checkinCardKey && host.childElementCount) return;
  clearCheckinCard();
  checkinCardKey = key;
  checkinSession = currentSessionId;
  const box = document.createElement('div');
  box.className = `checkin-card-msg ${ok ? 'ok' : 'problem'}`;
  box.setAttribute('role', ok ? 'status' : 'alert');
  const title = document.createElement('strong'); title.textContent = card.title;
  const text = document.createElement('p'); text.textContent = card.text;
  box.append(title, text);
  if (!inPage && ok) card = {...card, label: 'Close', action: 'close'};
  if (card.label) {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'btn btn-marker btn-lg'; button.textContent = card.label;
    button.onclick = CHECKIN_ACTIONS[card.action];
    box.appendChild(button);
  }
  host.appendChild(box);
  overlay.classList.toggle('hidden', inPage);
  if (!inPage) (box.querySelector('button') || box).focus();
}

function clearCheckinCard() {
  checkinCardKey = '';
  byId('checkin-result').replaceChildren();
  byId('checkin-overlay-result').replaceChildren();
  byId('checkin-overlay').classList.add('hidden');
}

// Accepts the whole link from the QR, "QR-12345678", or just the digits.
function parseCheckin(text) {
  const value = String(text || '').trim();
  const link = value.match(/#checkin=(\d+)\.(\d{8})$/);
  if (link) return {sessionId: Number(link[1]), code: `QR-${link[2]}`};
  const code = value.replace(/\s+/g, '').match(/^(?:QR-?)?(\d{8})$/i);
  return code ? {sessionId: currentSessionId, code: `QR-${code[1]}`} : null;
}

function useScannedText(text, method) {
  const found = parseCheckin(text);
  if (!found) return showCheckinCard(checkinErrorCard({code: 'BAD_CODE'}, method));
  if (found.sessionId !== currentSessionId) return showCheckinCard(checkinErrorCard({code: 'OTHER_LECTURE'}, method));
  return submitCheckin({...found, method});
}

function scanAttendance() { return useScannedText(byId('scan-qr-token').value, 'typed'); }

// Called by app.js after the phone's camera app opened /#checkin=… and the student is signed in.
function checkInFromLink(sessionId, code) {
  return submitCheckin({sessionId: Number(sessionId), code, method: 'link'});
}

async function submitCheckin({sessionId, code, method}) {
  if (checkinBusy) return;
  checkinBusy = true;
  lastCheckin = {sessionId, code, method};
  byId('checkin-submit').disabled = true;
  try {
    const data = await api('/api/attendance/scan', {method: 'POST', json: {session_id: sessionId, qr_code: code}});
    if (currentSessionId && currentSessionId !== sessionId) return;  // moved to another lecture while waiting
    checkedInAt = Date.now();
    byId('scan-qr-token').value = '';
    showCheckedIn(data.time, data.status === 'already');
  } catch (error) {
    if (error.status === 401) return;  // app.js shows the sign-in page
    if (currentSessionId && currentSessionId !== sessionId) return;
    showCheckinCard(checkinErrorCard(error, method));
  } finally {
    checkinBusy = false;
    byId('checkin-submit').disabled = false;
    focusIfLost([byId('checkin-submit'), byId('checkin-result').querySelector('button'), byId('checkin-result')].find(node => node?.checkVisibility()));
  }
}

function showCheckedIn(time, already = false) {
  stopCameraScanner();
  const at = time ? new Date(time).toLocaleTimeString(pageLocale(), {hour: '2-digit', minute: '2-digit'}) : '';
  refreshSessionStatus();  // the link for students at home goes away
  showCheckinCard({title: already ? '✓ You were already checked in' : '✓ You are checked in',
    text: at ? `Checked in at ${at}` : 'Your lecturer can see you on the list.'}, true);
  SCMotion.checkedIn();
  byId('student-checkin-controls').classList.add('hidden');
  byId('checkin-intro').classList.add('hidden');
  byId('student-active-tools').classList.remove('is-done');
  byId('student-attendance-closed').classList.add('hidden');
  clearTimeout(doneTimer);
  doneTimer = setTimeout(() => { if (byId('checkin-result').querySelector('.ok')) showCheckinDone(); }, CHECKIN_SHOWN_MS);
}

// The confirmation was read: one line stays, and the slides move up.
const CHECKIN_SHOWN_MS = 5000;
let doneTimer = null;
function showCheckinDone() {
  clearTimeout(doneTimer);
  const line = byId('student-attendance-closed'), focused = byId('checkin-result').contains(document.activeElement);
  clearCheckinCard();
  line.textContent = '✓ You are checked in';
  line.classList.remove('hidden', 'missed');
  byId('student-active-tools').classList.add('is-done');
  if (focused) { line.tabIndex = -1; line.focus({preventScroll: true}); focusIfLost(byId('my-attendance').querySelector('.ax-receipt')); }
}

// The library that reads a QR is the largest file of the page. It loads beside the others, so the page does not wait for it.
const qrLibrary = () => window.Html5Qrcode ? Promise.resolve() : new Promise((ready, failed) => {
  const now = byId('qr-library');
  now.replaceWith(Object.assign(document.createElement('script'), {id: now.id, src: now.src, onload: ready, onerror: failed}));
});
const noLibrary = way => showCheckinCard({...checkinErrorCard({}), action: way});

/* ---- live camera ---- */
async function startCameraScanner() {
  clearCheckinCard();
  if (!window.isSecureContext || !navigator.mediaDevices) return showCheckinCard(checkinErrorCard({code: 'CAMERA_INSECURE'}));
  const request = ++cameraRequest;
  const container = byId('camera-container');
  container.classList.remove('hidden');
  let scanner = null, handled = false;
  const ready = await qrLibrary().then(() => true, () => false);
  if (request !== cameraRequest) return;  // closed meanwhile
  if (!ready) { container.classList.add('hidden'); return noLibrary('camera'); }
  try {
    if (html5QrCode && html5QrCode.isScanning) await html5QrCode.stop();
    scanner = html5QrCode = new Html5Qrcode('qr-reader');
    await scanner.start(
      { facingMode: 'environment' },
      { fps: 10, qrbox: (w, h) => { const side = Math.max(180, Math.floor(Math.min(w, h) * .8)); return {width: side, height: side}; }, aspectRatio: 1.0 },
      (decodedText) => {
        if (handled) return;  // the library can report the same code again before the camera stops
        handled = true;
        stopCameraScanner();
        useScannedText(decodedText, 'camera');
      },
      () => { /* Normal scanning noise; ignored while camera searches. */ }
    );
    if (request !== cameraRequest && scanner.isScanning) await scanner.stop();  // closed while starting
  } catch (error) {
    if (request !== cameraRequest) return;
    container.classList.add('hidden');
    const blocked = /NotAllowed|Permission|denied/i.test(String(error));
    showCheckinCard(checkinErrorCard({code: blocked ? 'CAMERA_BLOCKED' : 'CAMERA_MISSING'}));
  }
}

function stopCameraScanner() {
  cameraRequest++;
  const container = byId('camera-container');
  if (!container) return;
  container.classList.add('hidden');
  if (html5QrCode && html5QrCode.isScanning) {
    const scanner = html5QrCode;
    scanner.stop().then(() => scanner.clear()).catch((error) => console.warn('Camera stop:', error));
  }
}

/* ---- a saved picture or screenshot of the QR ---- */
async function scanQrPicture(input) {
  const file = input.files[0];
  input.value = '';
  if (!file) return;
  clearCheckinCard();
  try { await qrLibrary(); } catch (error) { return noLibrary('picture'); }
  let text = null;
  // Phone photos are huge and the library reads them badly at full size, so try smaller copies.
  const {width, height} = await createImageBitmap(file).catch(() => ({width: 0, height: 0}));
  const longest = Math.max(width, height), scales = QR_PICTURE_SIZES.map(size => Math.min(1, size / longest));
  if (longest && longest < 1000) scales.push(...QR_SMALL_SCALES);
  for (const scale of new Set(scales)) {
    try { text = await new Html5Qrcode('qr-picture-reader').scanFile(await scaledPicture(file, scale), false); break; }
    catch (error) { /* not readable at this size */ }
  }
  if (!text) return showCheckinCard(checkinErrorCard({code: 'NO_QR'}));
  return useScannedText(text, 'picture');
}

async function scaledPicture(file, scale) {
  const picture = await createImageBitmap(file);
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(picture.width * scale); canvas.height = Math.round(picture.height * scale);
  canvas.getContext('2d').drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close();
  const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
  return new File([blob], 'qr.png', {type: 'image/png'});
}

/* While check-in is open it has the page for itself. A student who cannot check in may go on, and come back to it. */
let skippedFor = null;
function letIn(inside) { byId('session-view-section').classList.toggle('checking-in', !inside); }
function skipCheckin() { skippedFor = currentSessionId; SCExceptions.stopAsking(); refreshSessionStatus(); }
function returnToCheckin() { skippedFor = null; refreshSessionStatus(); }

/* ---- status from the server (every refresh) ---- */
function renderStudentAttendance(status) {
  if (checkinSession !== null && checkinSession !== currentSessionId) clearCheckinCard();
  checkinSession = currentSessionId;
  if (!status.checked_in && Date.now() - checkedInAt < 4000) return;
  // Spec 3.4: the check-in disappears once the student reported and the lecturer closed the attendance session.
  // On the list from home, late or without a phone: there is nothing left to scan.
  const listed = status.my_attendance?.exception?.status === 'accepted';
  byId('student-active-tools').classList.toggle('hidden', listed);
  const closed = byId('student-attendance-closed');
  const open = status.attendance_open !== false;
  const needed = open && !status.checked_in;
  const skipped = needed && (skippedFor === currentSessionId || Boolean(status.my_attendance?.exception));
  letIn(!needed || skipped);
  byId('student-active-tools').classList.toggle('is-skipped', skipped);
  byId('student-checkin-controls').classList.toggle('hidden', !needed);
  byId('checkin-intro').classList.toggle('hidden', !needed);
  byId('student-active-tools').classList.remove('is-done');
  closed.classList.toggle('hidden', open);
  byId('student-active-tools').classList.toggle('is-closed', !open && !status.checked_in);  // one line, without a title
  const showing = byId('checkin-result').firstElementChild;
  const success = Boolean(showing && showing.classList.contains('ok'));
  if (!needed && !byId('camera-container').classList.contains('hidden')) stopCameraScanner();
  if (status.checked_in && (!open || Date.now() - checkedInAt >= CHECKIN_SHOWN_MS)) showCheckinDone();
  else if (!open) {
    clearCheckinCard();  // an earlier message no longer applies
    closed.classList.add('missed');
    closed.textContent = status.my_attendance?.exception ? 'Check-in is closed'  // the line below says the rest
      : 'Check-in is closed. If you are in class, tell your lecturer.';
  } else if (status.checked_in) {
    if (!success) showCheckedIn(null);
  } else if (success) clearCheckinCard();  // the lecturer restarted attendance: check in again
}

/* ---- live updates (js/live.js) ---- */
document.addEventListener('sc:state', ({detail}) => {
  if (!currentUser || currentUser.role !== 'student') return;
  const {state, prev} = detail;
  // The student's own check-in is not in the shared state, so ask for it when attendance changes.
  if (!prev || prev.attendance_open !== state.attendance_open || prev.attendance_approved !== state.attendance_approved
    || prev.attendance_round !== state.attendance_round
    || prev.exceptions_rev !== state.exceptions_rev) refreshSessionStatus();
});
