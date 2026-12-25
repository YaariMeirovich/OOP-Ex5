/* The projector window: a second screen for the class, driven by its own WebSocket.
   The server sends this view no names, emails, comments or questions, so nothing private can appear here. */

const projector = {session: 0, state: null, mover: null, connection: null, showPoll: null, lastPoll: null,
                   code: null, codeUntil: 0, codeTimer: null,
                   clock: partClock(), showTask: true};

async function projectorRequest(path, json) {
  const options = {cache: 'no-store'};
  if (json) Object.assign(options, {method: 'POST', body: JSON.stringify(json), headers: {'Content-Type': 'application/json'}});
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error((data.detail && data.detail.message) || data.detail || 'Could not reach the server');
  return data;
}

function setNotice(text) {
  byId('pj-notice').textContent = text;
  byId('pj-notice').classList.toggle('hidden', !text);
}

function startProjector() {
  projector.session = Number(location.hash.slice(1));
  if (!projector.session) { setNotice('Open this window with the Project button of a live lecture.'); return; }
  projector.mover = slideMover(projector.session, projectorRequest, error => {
    if (error) setNotice(error.message);
    if (projector.state) drawProjector();
  });
  projector.connection = liveSocket(`/ws/sessions/${projector.session}?view=projector`, {
    onMessage(message) {
      if (message.type !== 'state') return;
      const before = projector.state;
      projector.state = message;
      projector.mover.confirmed(message.slide);
      if (before?.part?.id !== message.part?.id) projector.showTask = true;
      projector.clock.set(message.part);
      followPoll(before);
      // The next part takes the screen from the results of a vote that is over.
      if (before?.part?.id !== message.part?.id && hasClock(message.part) && !message.polls.some(poll => poll.is_active)) projector.showPoll = false;
      if (message.attendance_open && !before?.attendance_open) refreshCode();
      drawProjector();
    },
    onConnection(connected) { setNotice(connected ? '' : 'Connection lost. Reconnecting…'); },
    onStop(code) {
      clearTimeout(projector.codeTimer);
      setNotice(code === 4401 ? 'You are signed out. Sign in as the lecturer in the main window, then reload this one.'
        : code === 4404 ? 'This lecture was deleted.' : 'Only the lecturer of this course can open the projector view.');
      byId('pj-stage').classList.add('hidden');
    }
  });
}

/* An open poll takes the main area. When it closes the results stay until the slide changes. */
function followPoll(before) {
  const {polls, slide} = projector.state;
  const open = polls.find(canVote), turn = open && `${open.poll_id}${open.pause ? ' again' : ''}`;
  const pauses = list => list?.some(poll => poll.pause === 'now');
  if (open && turn !== projector.lastPoll) { projector.lastPoll = turn; projector.showPoll = true; }
  else if (pauses(polls) && !pauses(before?.polls)) projector.showPoll = false;  // the lecturer explains, so the slide is back
  else if (before && before.slide !== slide && !open) projector.showPoll = false;
}

function drawProjector() {
  const state = projector.state;
  const slide = projector.mover.wanted || state.slide;
  const poll = state.polls.find(item => item.is_active) || state.polls[0];
  const pollShown = state.is_active && Boolean(poll) && (projector.showPoll ?? !state.slide_count);
  const taskShown = state.is_active && !pollShown && hasClock(state.part) && projector.showTask;
  const slideShown = state.is_active && !pollShown && !taskShown && state.slide_count > 0;
  const checkin = state.is_active && state.attendance_open;

  byId('pj-stage').dataset.main = pollShown ? 'poll' : taskShown ? 'task' : slideShown ? 'slide' : 'title';
  byId('pj-stage').classList.toggle('pj-with-checkin', checkin);
  byId('pj-checkin').classList.toggle('hidden', !checkin);
  byId('pj-slide').classList.toggle('hidden', !slideShown);
  byId('pj-poll').classList.toggle('hidden', !pollShown);
  byId('pj-task').classList.toggle('hidden', !taskShown);
  byId('pj-title').classList.toggle('hidden', pollShown || taskShown || slideShown);
  if (taskShown) drawTask(state.part);

  if (slideShown) showSlideImage(byId('pj-slide'), slideUrl(projector.session, slide), `Slide ${slide}`);
  byId('pj-position').classList.toggle('hidden', !slideShown);
  byId('pj-position').textContent = `Slide ${slide} of ${state.slide_count}`;
  byId('pj-title').querySelector('h1').textContent = state.title || state.course_title;
  byId('pj-title').querySelector('p').textContent = !state.is_active ? 'The lecture has ended'
    : checkin ? 'Welcome. Scan the code to check in.' : 'Welcome';
  if (pollShown) drawProjectorPoll(poll);
  if (projector.checkin !== checkin) projector.checkin = checkin, fitPoll();

  byId('pj-course').textContent = state.title ? `${state.course_title} · ${state.title}` : state.course_title;
  byId('pj-count').textContent = state.checked_in_count === 1 ? '1 student checked in' : `${state.checked_in_count} students checked in`;
  const switcher = byId('pj-switch');
  const running = !poll?.is_active && hasClock(state.part);  // the task comes before a poll that already closed
  switcher.classList.toggle('hidden', !(state.is_active && (((poll || running) && state.slide_count) || (pollShown && running))));
  switcher.dataset.turns = running ? 'task' : 'poll';
  // Behind the results of a vote that is over, a task may still be running.
  switcher.textContent = running && !taskShown ? 'Show task' : pollShown || taskShown ? 'Show slide' : 'Show poll';
}

function drawTask(part) {
  const box = byId('pj-task'), title = box.querySelector('h1');
  box.querySelector('.pj-task-kind').textContent = part.kind === 'break' ? '' : 'Task';
  title.dir = 'auto';
  title.toggleAttribute('data-no-translate', part.kind !== 'break');
  title.textContent = part.kind === 'break' ? part.title : readingOrder(part.title);
  tickTask();
}
function tickTask() {
  if (!hasClock(projector.state?.part)) return;
  const box = byId('pj-task');
  box.querySelector('.pj-task-clock').textContent = projector.clock.text();
  box.querySelector('.pj-task-up').classList.toggle('hidden', projector.clock.left() > 0);
}
setInterval(tickTask, 500);

function drawProjectorPoll(poll) {
  const box = byId('pj-poll');
  const signature = JSON.stringify(poll);
  if (box.dataset.signature === signature) return;
  box.dataset.signature = signature;
  const step = !canVote(poll) ? '' : !poll.is_concept ? 'Vote now in SmartClass'
    : poll.round === 1 ? 'Think and vote on your own' : poll.pause ? 'Vote again after the explanation' : 'Discuss with a classmate, then vote again';
  const top = makeNode('div', 'pj-poll-top');
  if (poll.slide) top.appendChild(makeNode('span', 'pj-poll-slide', `Vote about slide ${poll.slide}`));
  if (step) top.appendChild(makeNode('span', 'pj-poll-step', step));
  top.appendChild(makeNode('span', '', pollStatusText({...poll, expires_at: null})));
  const options = makeNode('div', 'pv-options');
  options.append(...pollOptionNodes(poll));
  box.replaceChildren(top, userText('h1', '', poll.question), options);
  if (!poll.results) box.appendChild(makeNode('p', 'pj-hidden-note', 'Results appear after voting closes'));
  fitPoll();
}

/* Every answer must be on the screen. When the text is long the type gets smaller in steps, then the check-in code
   makes room, and then the answers stand in two columns. */
const POLL_FITS = [[1], [.9], [.9, 'code'], [.8, 'code'], [.9, 'code', 'columns'], [.8, 'code', 'columns'], [.72, 'code', 'columns'],
                   [.64, 'code', 'columns'], [.56, 'code', 'columns'], [.48, 'code', 'columns'], [.4, 'code', 'columns']];
function fitPoll() {
  const main = byId('pj-main'), box = byId('pj-poll'), stage = byId('pj-stage');
  if (box.classList.contains('hidden')) { stage.classList.remove('pj-small-code'); return; }
  for (const [size, ...ways] of POLL_FITS) {
    box.style.setProperty('--fit', size);
    box.classList.toggle('pj-columns', ways.includes('columns'));
    stage.classList.toggle('pj-small-code', ways.includes('code'));
    if (main.scrollHeight <= main.clientHeight) return;
  }
}
// The window, the check-in column, the font or the language changed.
const pollSizes = new ResizeObserver(() => requestAnimationFrame(fitPoll));

// ---- Check-in code: a new one every 10 seconds. An expired code is never left on the screen. ----
async function refreshCode() {
  clearTimeout(projector.codeTimer);
  if (!projector.state?.attendance_open) return;
  let wait = 2000;
  try {
    const code = await projectorRequest(`/api/sessions/${projector.session}/qr`);
    if (code.qr_enabled) {
      projector.code = code;
      projector.codeUntil = Date.now() + code.expires_in_seconds * 1000 + 8000;  // the server accepts the previous code too
      wait = Math.max(500, code.expires_in_seconds * 1000 + 150);
    } else projector.code = null;
  } catch (error) { /* keep the current code while it is still valid and try again */ }
  drawCode();
  projector.codeTimer = setTimeout(refreshCode, wait);
}

function drawCode() {
  const valid = projector.code && Date.now() < projector.codeUntil;
  byId('pj-qr').classList.toggle('hidden', !valid);
  byId('pj-qr-wait').classList.toggle('hidden', Boolean(valid));
  byId('pj-code').textContent = valid ? codeDigits(projector.code.qr_code) : '';
  if (valid && byId('pj-qr').dataset.text !== projector.code.qr_text) {
    byId('pj-qr').dataset.text = projector.code.qr_text;
    byId('pj-qr').src = qrImageUrl(projector.code.qr_text, '#000000');
  }
}

byId('pj-full').addEventListener('click', () => {
  if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => {});
});
document.addEventListener('fullscreenchange', () => {
  byId('pj-full').textContent = document.fullscreenElement ? 'Exit full screen' : 'Full screen';
});
byId('pj-switch').addEventListener('click', () => {
  const main = byId('pj-stage').dataset.main;
  // One press always does what the button says: from a vote or a task to the slide, and back.
  if (byId('pj-switch').dataset.turns === 'task' && main !== 'task') { projector.showTask = true; projector.showPoll = false; }
  else if (main !== 'slide') projector.showPoll = projector.showTask = false;
  else projector.showPoll = true;
  drawProjector();
});
// A lecturer with a clicker usually has this window in front. Clickers send Page Down and Page Up.
document.addEventListener('keydown', event => {
  const state = projector.state;
  if (!state?.is_active || !state.slide_count) return;
  const by = event.key === 'PageDown' ? 1 : event.key === 'PageUp' ? -1 : slideStep(event);
  if (!by) return;
  event.preventDefault();
  // The class is busy with a vote or a task: a press on the clicker must not move a slide that nobody sees.
  const main = byId('pj-stage').dataset.main;
  if (main === 'task' || (main === 'poll' && (hasClock(state.part) || state.polls.some(canVote)))) return;
  const slide = (projector.mover.wanted || state.slide) + by;
  if (slide >= 1 && slide <= state.slide_count) projector.mover.go(slide);
});
// The main window reuses this one for another lecture, and its language button is followed here.
window.addEventListener('hashchange', () => location.reload());
window.addEventListener('storage', event => {
  if (event.key === 'smartclass-lang' && event.newValue && event.newValue !== SC_I18N.lang) SC_I18N.toggle();
});
document.addEventListener('DOMContentLoaded', () => {
  document.title = 'SmartClass Live · Lecture';
  pollSizes.observe(byId('pj-stage'));
  pollSizes.observe(byId('pj-poll'));
  startProjector();
});
