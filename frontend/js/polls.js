/* The polls of a lecture: voting, results, the bar that calls for a vote, and the form of a new poll. The live updates come from discussion.js. */
const MAX_POLL_OPTIONS = 12;

// ---- Polls ----
const polls = {key: '', items: [], shape: null, nodes: new Map(), votes: new Map(), request: 0, timer: null, busy: false};

function openPollsOf(key) {
  if (polls.key === key) return;
  clearTimeout(polls.timer);
  Object.assign(polls, {key, items: [], shape: null});
  polls.nodes.clear(); polls.votes.clear();
  byId('session-polls-list').replaceChildren();
}

// A link to one question leads to the question itself, also before the list has arrived.
let wantedPoll = null;
function showPoll(pollId) {
  setSessionTab('polls');
  rememberPlace({poll: pollId});
  wantedPoll = pollId;
  goToWantedPoll();
}
function goToWantedPoll() {
  const entry = wantedPoll && polls.nodes.get(wantedPoll);
  if (!entry) return;
  wantedPoll = null;
  entry.root.tabIndex = -1;
  setTimeout(() => { entry.root.scrollIntoView({block: 'center'}); entry.root.focus({preventScroll: true}); }, 50);
}

async function loadSessionPolls() {
  const sessionId = currentSessionId;
  if (!sessionId || !currentUser) return;
  openPollsOf(lectureKey());
  const request = ++polls.request;
  try {
    const items = await api(`/api/sessions/${sessionId}/polls`);
    if (sessionId !== currentSessionId) return;
    items.forEach(poll => polls.votes.set(poll.poll_id, {round: poll.round, options: poll.my_votes || []}));
    // If a live update arrived meanwhile, keep its newer results and only take my votes from this answer.
    renderPolls(request === polls.request ? items : polls.items);
    goToWantedPoll();
    if (tabToChoose) setSessionTab(items.some(canVote) ? 'polls' : 'forum');
  } catch (error) {
    const container = byId('session-polls-list');
    if (!container.childElementCount) container.appendChild(makeNode('div', 'course-empty', 'Unable to load polls.'));
  }
}

function myVotesIn(poll) {
  const mine = polls.votes.get(poll.poll_id);
  return mine && mine.round === poll.round ? mine.options : [];
}

function renderPolls(items) {
  polls.items = items;
  collectUnread('polls', items);
  SCAfter.figure('polls', items.length);
  const nodes = items.map(pollNode);
  if (!nodes.length) nodes.push(makeNode('div', 'course-empty', currentUser.role === 'lecturer' ? 'Press “New poll” to ask the class.' : 'Polls will appear here when the lecturer opens them.'));
  syncChildren(byId('session-polls-list'), nodes);
  refreshVoteBar();
  // A timed poll closes by the clock, without a message from the server.
  clearTimeout(polls.timer);
  const waits = items.filter(poll => poll.is_active && poll.expires_at).map(poll => new Date(poll.expires_at) - Date.now());
  if (waits.length) polls.timer = setTimeout(loadSessionPolls, Math.min(Math.max(0, Math.min(...waits)) + 1500, 3600000));
}

const canVote = poll => poll.is_active;

// The first open poll this student has not answered in its current round. Unknown until my votes were loaded.
function pollWaitingForMe() {
  if (currentUser?.role !== 'student') return null;
  return polls.items.find(poll => canVote(poll) && polls.votes.has(poll.poll_id) && !myVotesIn(poll).length) || null;
}

// The bar is only needed while the options themselves are not on the screen.
const voteSight = {options: null, visible: false};
const voteObserver = new IntersectionObserver(entries => {
  voteSight.visible = entries[entries.length - 1].isIntersecting;
  refreshVoteBar();
}, {rootMargin: '-60px 0px -80px'});  // not behind the top bar or the vote bar itself
function refreshVoteBar() {
  const poll = pollWaitingForMe(), options = poll ? polls.nodes.get(poll.poll_id)?.body : null;
  if (options !== voteSight.options) {
    voteObserver.disconnect();
    Object.assign(voteSight, {options, visible: false});
    if (options) voteObserver.observe(options);
  }
  const text = poll?.slide ? `Vote about slide ${poll.slide}` : 'A poll is open';
  const full = Boolean(document.fullscreenElement || document.querySelector('.ls-main.is-full')), strip = document.querySelector('.ls-full-vote');
  for (const [bar, shown] of [[byId('vote-bar'), !voteSight.visible], [strip, full]]) {
    if (!bar) continue;
    const label = bar.querySelector('span');
    bar.classList.toggle('hidden', !poll || !shown);
    if (poll && shown && label.dataset.text !== text) { label.dataset.text = text; label.textContent = text; }
  }
}

function goToOpenPoll() {
  const poll = pollWaitingForMe();
  if (!poll) return refreshVoteBar();
  setSessionTab('polls');
  const card = polls.nodes.get(poll.poll_id).root;
  card.scrollIntoView({block: 'start'});
  card.querySelector('button.sc-poll-option')?.focus({preventScroll: true});
}
document.addEventListener('sc:leave', () => byId('vote-bar').classList.add('hidden'));

function pollStatusText(poll) {
  const one = poll.total_votes === 1;
  const people = poll.allow_multiple || poll.is_concept ? (one ? 'voter' : 'voters') : (one ? 'vote' : 'votes');
  const until = poll.expires_at && poll.is_active
    ? ` · Until ${new Date(poll.expires_at).toLocaleString(pageLocale(), {dateStyle: 'short', timeStyle: 'short'})}` : '';
  return `${poll.is_active ? '● Voting open' : '○ Voting closed'} · ${poll.total_votes} ${people}${until}`;
}

function resultBar(count, total, extraClass = '') {
  const percent = total ? Math.round(count * 100 / total) : 0;
  const track = makeNode('div', `sc-poll-results ${extraClass}`.trim());
  const fill = makeNode('div');
  fill.style.width = `${percent}%`;
  track.appendChild(fill);
  return {track, text: `${count} · ${percent}%`};
}

/* The options of a poll with whatever results the server lets this viewer see (null = hidden).
   `onVote` makes them buttons. After a revote both rounds are drawn one under the other. */
function movementNode({students, to_correct, to_wrong, stayed_correct, stayed_wrong}) {
  const box = makeNode('div', 'pv-moves'), list = makeNode('dl');
  [['Wrong, then right', to_correct], ['Right, then wrong', to_wrong], ['Right both times', stayed_correct],
    ['Wrong both times', stayed_wrong]].forEach(([label, number]) => {
    const cell = makeNode('div');
    cell.append(makeNode('dt', '', label), makeNode('dd', '', String(number)));
    list.append(cell);
  });
  box.append(makeNode('strong', '', `How the same ${students} students moved`), list,
    makeNode('p', '', 'Only you see this.'));
  return box;
}
function pollOptionNodes(poll, {mine = [], onVote = null} = {}) {
  const compare = Boolean(poll.results && poll.first_results);
  const nodes = [];
  if (compare) {
    const head = makeNode('div', 'pv-compare-head');
    head.append(makeNode('strong', '', 'Change after discussion'),
      makeNode('span', 'pv-key pv-key-first', `First vote: ${poll.first_total_votes} ${poll.first_total_votes === 1 ? 'voter' : 'voters'}`),
      makeNode('span', 'pv-key pv-key-second', `After discussion: ${poll.total_votes} ${poll.total_votes === 1 ? 'voter' : 'voters'}`));
    nodes.push(head);
  }
  // Only people who voted twice, so nobody who left or joined between the votes changes this comparison.
  if (poll.both_rounds) {
    const {students, before_correct, after_correct} = poll.both_rounds;
    nodes.push(makeNode('p', 'pv-both', `Of the ${students} who voted twice: ${before_correct} correct before, ${after_correct} after`));
  }
  if (poll.movement) nodes.push(movementNode(poll.movement));
  poll.options.forEach((option, index) => {
    const picked = mine.includes(index);
    const correct = poll.correct_option === index;
    const row = onVote ? makeButton('', '', () => onVote(index)) : makeNode('div');
    row.className = `sc-poll-option${picked ? ' selected' : ''}${correct ? ' pv-is-correct' : ''}`;
    if (onVote) row.setAttribute('aria-pressed', String(picked));
    const label = makeNode('span', 'pv-label');
    if (onVote) {
      const mark = makeNode('i', `pv-mark${poll.allow_multiple ? ' pv-many' : ''}${picked ? ' on' : ''}`);
      mark.setAttribute('aria-hidden', 'true');
      label.appendChild(mark);
    }
    label.appendChild(userText('span', 'pv-text', option));
    if (correct) label.appendChild(makeNode('b', 'pv-tag', 'Correct answer'));
    if (picked && !onVote) label.appendChild(makeNode('b', 'pv-tag pv-tag-mine', 'Your vote'));
    row.appendChild(label);
    nodes.push(row);
    if (compare) {
      [['Before', resultBar(poll.first_results[index], poll.first_total_votes, 'pv-first')],
       ['After', resultBar(poll.results[index], poll.total_votes, 'pv-second')]].forEach(([name, bar]) => {
        const line = makeNode('div', 'pv-round');
        line.append(makeNode('span', '', name), bar.track, numberText('span', 'sc-poll-votes', bar.text));
        nodes.push(line);
      });
    } else if (poll.results) {
      const bar = resultBar(poll.results[index], poll.total_votes);
      row.appendChild(numberText('span', 'sc-poll-votes', bar.text));
      nodes.push(bar.track);
    }
  });
  return nodes;
}

function pollHint(poll, staff) {
  if (poll.is_concept && poll.is_active) {
    if (staff) return poll.round === 1
      ? 'Only you see the results. If the answers are split, let students discuss and vote again.'
      : 'Second vote is open. Only you see the results until you close voting.';
    return poll.round === 1
      ? 'Think and vote on your own. Results appear after voting closes.'
      : 'Discuss with a classmate, then vote again. Results appear after voting closes.';
  }
  const several = !poll.allow_multiple ? '' : poll.is_active && !staff ? 'Select one or more answers' : 'Multiple answers allowed';
  const hidden = poll.is_active && !staff && !poll.results ? 'You see the results after you vote' : '';
  return [several, hidden].filter(Boolean).join(' · ');
}

function createPollEntry(poll) {
  const root = makeNode('article', 'poll-card');
  const top = makeNode('div', 'pv-top'), body = makeNode('div', 'pv-options'), actions = makeNode('div', 'pv-actions hidden');
  const comments = makeNode('details', 'sc-poll-comments');
  const title = makeNode('summary'), list = makeNode('div');
  const composer = makeNode('form', 'sc-comment-compose');
  const input = makeNode('input', 'field-control');
  input.type = 'text';
  input.placeholder = 'Add a comment to this poll…';
  input.setAttribute('aria-label', 'Add a comment to this poll…');
  input.maxLength = 1500;
  input.dir = 'auto';
  const send = makeNode('button', 'secondary-btn', 'Send');
  send.type = 'submit';
  composer.append(input, send);
  composer.addEventListener('submit', async event => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message) return;
    send.disabled = true;
    if (await postPollComment(poll.poll_id, message) && input.value.trim() === message) input.value = '';
    send.disabled = false;
  });
  comments.append(title, list, composer);
  root.append(userText('strong', '', poll.question), top, body, actions, comments);
  return {root, top, body, actions, comments, title, list, signature: '', commentSignature: ''};
}

function pollNode(poll) {
  let entry = polls.nodes.get(poll.poll_id);
  if (!entry) { entry = createPollEntry(poll); polls.nodes.set(poll.poll_id, entry); }
  const staff = currentUser.role === 'lecturer';
  const mine = myVotesIn(poll);
  const {comments = [], my_votes, ...shared} = poll;
  const signature = JSON.stringify([shared, mine]);
  if (entry.signature !== signature) {
    entry.signature = signature;
    // During a concept vote nobody can comment, so an answer is not given away.
    entry.comments.classList.toggle('hidden', Boolean(poll.comments_paused));
    entry.top.replaceChildren();
    if (poll.slide) entry.top.appendChild(makeNode('span', 'fq-chip pv-slide', `Vote about slide ${poll.slide}`));
    if (poll.is_concept) {
      entry.top.appendChild(makeNode('span', 'fq-chip', !poll.is_active ? 'Concept question'
        : poll.round === 1 ? 'Concept question: first vote' : 'Concept question: second vote'));
    }
    entry.top.appendChild(makeNode('div', 'sc-poll-state', pollStatusText(poll)));
    const hint = pollHint(poll, staff);
    if (hint) entry.top.appendChild(makeNode('div', 'sc-poll-hint', hint));
    const onVote = canVote(poll) && !staff ? index => voteInSessionPoll(poll.poll_id, index) : null;
    keepFocus(entry.body, () => entry.body.replaceChildren(...pollOptionNodes(poll, {mine, onVote})));
    keepFocus(entry.actions, () => {
      entry.actions.replaceChildren();
      if (staff && poll.is_active) {
        if (poll.is_concept && poll.round === 1) {
          const again = makeButton('btn btn-marker btn-sm', 'Discuss and revote', () => controlPoll(poll.poll_id, 'revote'));
          again.disabled = !poll.total_votes;  // nothing to discuss before the first vote
          if (again.disabled) again.title = 'Nobody has voted yet';
          entry.actions.appendChild(again);
        }
        entry.actions.appendChild(makeButton('btn btn-quiet btn-sm', 'Close voting', () => controlPoll(poll.poll_id, 'close')));
      }
      entry.actions.classList.toggle('hidden', !entry.actions.childElementCount);
    });
  }
  const commentSignature = JSON.stringify(comments);
  if (entry.commentSignature !== commentSignature) {
    entry.commentSignature = commentSignature;
    entry.title.textContent = comments.length ? `Comments (${comments.length})` : 'Add a comment';
    entry.list.replaceChildren(...comments.map(comment => {
      const item = makeNode('div', 'sc-poll-comment');
      item.append(userText('strong', '', comment.name || ''), userText('span', '', comment.message));
      return item;
    }));
  }
  return entry.root;
}

async function voteInSessionPoll(pollId, option) {
  if (polls.busy) return;  // a double tap on a multiple-answer poll would undo itself
  polls.busy = pollId;
  const seen = polls.items.find(poll => poll.poll_id === pollId)?.round, mine = polls.votes.get(pollId);
  const chosen = !(mine && mine.round === seen && mine.options.includes(option));  // what this press means on this screen
  try {
    const {my_votes, round} = await api(`/api/polls/${pollId}/vote`, {method: 'POST', json: {option, round: seen, chosen}});
    polls.votes.set(pollId, {round, options: my_votes});
    renderPolls(polls.items);  // the new totals arrive with the live state
    if (!SCLive.connected) await loadSessionPolls();
  } catch (error) { await loadSessionPolls(); showToast(error.message || 'Could not vote.', true); }  // in this order: an answer from the server hides "No connection"
  finally { polls.busy = null; }
}

let controllingPoll = false;  // a second press on the same button is not another wish
async function controlPoll(pollId, action) {
  if (controllingPoll) return;
  controllingPoll = true;
  try {
    await api(`/api/polls/${pollId}/${action}`, {method: 'POST'});
    if (action === 'revote') showToast('Second vote is open. Give the class a minute to discuss.');
  } catch (error) { showToast(error.message, true); }
  await loadSessionPolls();
  controllingPoll = false;
  const card = polls.nodes.get(pollId)?.root;  // the button that was pressed is not there any more
  if (card) { card.tabIndex = -1; focusIfLost(card); }
}

async function postPollComment(pollId, message) {
  try {
    await api(`/api/polls/${pollId}/comments`, {method: 'POST', json: {message}});
    await loadSessionPolls();
    return true;
  } catch (error) { showToast(error.message || 'Comment failed', true); return false; }
}

// ---- New poll form ----
function addPollOptionField(value = '', focus = false) {
  const list = byId('poll-options-list');
  if (list.children.length >= MAX_POLL_OPTIONS) return null;
  const row = makeNode('div', 'poll-option-row');
  const input = makeNode('input', 'field-control poll-option-input');
  input.type = 'text'; input.maxLength = 100; input.value = value; input.dir = 'auto';
  const remove = makeButton('', '×', () => {
    const at = [...list.children].indexOf(row);
    forgetCorrect(byId('poll-correct'), input);
    if (list.children.length > 2) { row.remove(); renumberPollOptions(); } else input.value = '';
    refreshCorrectChoices();
    keepPollDraft();
    focusIfLost(list.children[Math.max(at - 1, 0)].querySelector('button'));
  });
  remove.title = 'Remove option';
  // Like WhatsApp: typing in the last option opens a new empty one.
  input.addEventListener('input', () => {
    if (input.value.trim() && row === list.lastElementChild) addPollOptionField();
    refreshCorrectChoices();
  });
  row.append(input, remove); list.appendChild(row);
  renumberPollOptions();
  if (focus) input.focus();
  return input;
}

function renumberPollOptions() {
  const rows = [...byId('poll-options-list').children];
  rows.forEach((row, i) => {
    const input = row.querySelector('input');
    input.placeholder = `Option ${i + 1}`;
    input.setAttribute('aria-label', `Option ${i + 1}`);
    row.querySelector('button').setAttribute('aria-label', `Remove option ${i + 1}`);
  });
  byId('poll-add-option').classList.toggle('hidden', rows.length >= MAX_POLL_OPTIONS);
}

function pollOptionValues() {
  return [...document.querySelectorAll('#poll-options-list .poll-option-input')].map(input => input.value.trim()).filter(Boolean);
}

// The correct answer is chosen among the options written so far.
const refreshCorrectChoices = () => fillCorrect(byId('poll-correct'), [...document.querySelectorAll('#poll-options-list .poll-option-input')]);

/* The choice belongs to a field and not to its text, so the correct answer stays when a mistake in its words is fixed.
   Also for the polls that are prepared before a lecture, in drafts.js. */
const correctField = new WeakMap();  // the list of choices -> the field of the chosen option
function chooseCorrect(select, fields, text) {
  const field = text && fields.find(input => input.value.trim() === text);
  if (field) correctField.set(select, field); else correctField.delete(select);
  fillCorrect(select, fields);
}
function forgetCorrect(select, field) { if (correctField.get(select) === field) correctField.delete(select); }
function fillCorrect(select, fields) {
  const chosen = correctField.get(select), choice = (node, value) => Object.assign(node, {value});
  const texts = [...new Set(fields.map(input => input.value.trim()).filter(Boolean))];
  select.replaceChildren(choice(makeNode('option', '', 'No correct answer'), ''), ...texts.map(text => choice(userText('option', '', text), text)));
  select.value = fields.includes(chosen) ? chosen.value.trim() : '';
  select.onchange = () => chooseCorrect(select, fields, select.value);
}

function refreshConceptForm() {
  const concept = byId('poll-concept').checked && currentSessionIsActive;
  byId('poll-concept-box').classList.toggle('hidden', !currentSessionIsActive);  // needs a class that can discuss
  byId('poll-correct-box').classList.toggle('hidden', !concept);
  byId('poll-allow-multiple').disabled = concept;
  if (concept) byId('poll-allow-multiple').checked = false;
}

// A poll that is being written survives a reload of the page.
const POLL_DRAFT = 'smartclass-poll';
function keepPollDraft() {
  const text = {key: lectureKey(), question: byId('poll-question').value, options: pollOptionValues(), multiple: byId('poll-allow-multiple').checked,
    concept: byId('poll-concept').checked, correct: byId('poll-correct').value};
  try { if (text.question.trim() || text.options.length) sessionStorage.setItem(POLL_DRAFT, JSON.stringify(text)); else sessionStorage.removeItem(POLL_DRAFT); } catch (e) {}
}
function forgetPollDraft() { try { sessionStorage.removeItem(POLL_DRAFT); } catch (e) {} }
function returnPollDraft() {
  const form = byId('poll-compose-form');
  if (form.dataset.of && form.dataset.of !== lectureKey()) { form.reset(); resetPollComposer(); }  // the words of another lecture
  form.dataset.of = lectureKey();
  let kept = null;
  try { kept = JSON.parse(sessionStorage.getItem(POLL_DRAFT)); } catch (e) {}
  if (currentUser?.role !== 'lecturer' || kept?.key !== lectureKey() || byId('poll-question').value) return;
  resetPollComposer();
  byId('poll-question').value = kept.question;
  byId('poll-options-list').replaceChildren();
  [...kept.options, ''].forEach(option => addPollOptionField(option));
  if (kept.options.length < 1) addPollOptionField();
  byId('poll-allow-multiple').checked = kept.multiple;
  byId('poll-concept').checked = kept.concept;
  chooseCorrect(byId('poll-correct'), [...document.querySelectorAll('#poll-options-list .poll-option-input')], kept.correct);
  refreshConceptForm();
  byId('poll-compose-form').classList.remove('hidden');
}
document.addEventListener('sc:lecture', returnPollDraft);
byId('poll-compose-form')?.addEventListener('input', keepPollDraft);  // the projector page has no form

function resetPollComposer() {
  byId('poll-question').value = '';
  byId('poll-allow-multiple').checked = false;
  byId('poll-concept').checked = false;
  byId('poll-options-list').replaceChildren();
  addPollOptionField(); addPollOptionField();
  refreshCorrectChoices();
  refreshConceptForm();
  byId('poll-create-feedback').textContent = '';
}

function togglePollComposer(show = null) {
  // Past lectures may also get polls (with a voting time window), so only the role is checked.
  if (!currentUser || currentUser.role !== 'lecturer') return;
  const form = byId('poll-compose-form');
  form.classList.toggle('hidden', show === null ? !form.classList.contains('hidden') : !show);
  if (!form.classList.contains('hidden')) {
    if (!byId('poll-options-list').children.length) resetPollComposer();
    refreshConceptForm();
    byId('poll-question').focus();
  }
}

// The form that closed was higher than the new poll, so the page would jump to another part of the desk.
function goToNewPoll(pollId) {
  const card = polls.nodes.get(pollId)?.root;
  if (!card?.offsetParent) return;
  card.tabIndex = -1;
  card.focus({preventScroll: true});
  bringIntoView(() => document.querySelector('.session-extras-grid'));  // with its heading, and the newest poll is the first one
}

async function createSessionPollFromForm(event) {
  event.preventDefault();
  const question = byId('poll-question').value.trim();
  const options = pollOptionValues();
  const feedback = byId('poll-create-feedback');
  if (!question || options.length < 2) { feedback.textContent = 'Enter a question and at least 2 options.'; return; }
  if (new Set(options).size !== options.length) { feedback.textContent = 'Each option must be different.'; return; }
  const concept = currentSessionIsActive && byId('poll-concept').checked;
  const body = {question, options, allow_multiple: byId('poll-allow-multiple').checked, is_concept: concept};
  if (concept && byId('poll-correct').value) body.correct_option = options.indexOf(byId('poll-correct').value);
  if (!currentSessionIsActive) body.duration_minutes = Number(byId('poll-duration').value) || 60;
  const submit = byId('poll-compose-form').querySelector('button[type="submit"]');
  submit.disabled = true;
  try {
    const {poll_id} = await api(`/api/sessions/${currentSessionId}/polls`, {method: 'POST', json: body});
    forgetPollDraft();
    resetPollComposer();
    togglePollComposer(false);
    await loadSessionPolls();
    goToNewPoll(poll_id);
    showToast('✓ Poll published to students');
  } catch (error) { feedback.textContent = error.message || 'Poll could not be published'; }
  finally { submit.disabled = false; }
}
