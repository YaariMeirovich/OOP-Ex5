/* Questions and polls of a lecture.
   Both lists keep one DOM node per question or poll and only change the parts that differ, so an update
   from the classroom never clears a half-written answer or moves the keyboard focus. */

const MAX_POLL_OPTIONS = 12;

function initialsOf(name) {
  const parts = String(name || '?').split('@')[0].split(/[\s._-]+/).filter(Boolean);
  return ((parts[0] || '?')[0] + (parts[1] ? parts[1][0] : '')).toUpperCase();
}

function lectureKey() { return `${currentUser.email}:${currentSessionId}`; }

// ---- Questions ----
const GENERAL = 0;  // "not about a slide" in the filters and in the question form
const forum = {key: '', loaded: false, posts: [], nodes: new Map(), heads: new Map(), drafts: new Map(),
               onlyOpen: false, slide: null, slidePicked: false, sorted: null, request: 0, timer: null};
const QUESTION_STATES = {unanswered: 'Unanswered', promised: 'Answer still coming', not_confirmed: 'Not confirmed', got_it: 'Got it', unclear: 'Still unclear'};

const ME_TOO_NOTE = 'Only the number is shown, not your name.';

// A post by the lecturer is an announcement, not a question that waits for an answer.
function isOpenQuestion(post) { return !post.is_lecturer && ['unanswered', 'promised', 'unclear'].includes(post.status); }

// The question somebody is writing survives a reload of this tab. Nothing is kept after it is sent or after signing out.
const DRAFT = 'smartclass-question';
let draftSlide = null;  // the slide of a question that was half written before a reload
function savedDraft(key) {
  try { const saved = JSON.parse(sessionStorage.getItem(DRAFT)); if (saved?.key !== key) return ''; draftSlide = saved.slide; return saved.text; } catch { return ''; }
}
function keepDraft(text) {
  try { if (text.trim()) sessionStorage.setItem(DRAFT, JSON.stringify({key: forum.key, text, slide: byId('forum-slide').value})); else sessionStorage.removeItem(DRAFT); } catch { /* private mode */ }
}
document.addEventListener('input', event => {
  if (event.target.id === 'session-forum-input' || event.target.id === 'forum-slide') keepDraft(byId('session-forum-input').value);
});

function openForumOf(key) {
  if (forum.key === key) return;
  const input = byId('session-forum-input');
  const person = text => text.slice(0, text.lastIndexOf(':'));
  if (person(forum.key) !== person(key)) { forum.drafts.clear(); input.value = ''; if (forum.key) keepDraft(''); }  // somebody else signed in here
  else forum.drafts.set(forum.key, input.value);
  input.value = forum.drafts.get(key) || savedDraft(key);
  Object.assign(forum, {key, loaded: false, posts: [], onlyOpen: false, slide: null, slidePicked: false, sorted: null});
  forum.nodes.clear(); forum.heads.clear();
  byId('session-forum-posts').replaceChildren();
}

async function loadSessionForum() {
  const sessionId = currentSessionId;
  if (!sessionId || !currentUser) return;
  openForumOf(lectureKey());
  const request = ++forum.request;
  try {
    const posts = await api(`/api/sessions/${sessionId}/forum`);
    if (sessionId !== currentSessionId || request !== forum.request) return;
    forum.posts = posts;
    forum.loaded = true;
    collectUnread('forum', posts);
    renderForum();
  } catch (error) {
    const container = byId('session-forum-posts');
    if (!container.childElementCount) container.appendChild(makeNode('div', 'course-empty', 'Forum is unavailable.'));
  }
}

// Used by the question heatmap: a slide number, GENERAL, or null for every question.
function filterForumBySlide(slide) {
  forum.slide = slide;
  if (forum.loaded) renderForum();
}

function renderForum() {
  const shown = forum.posts.filter(post =>
    (forum.slide === null || (post.slide || GENERAL) === forum.slide)
    && (!forum.onlyOpen || isOpenQuestion(post) || isAnswering(post.id)));
  renderForumFilters();
  refreshSlideChoice();
  byId('forum-name-note').classList.toggle('hidden', currentUser.role === 'lecturer');
  byId('forum-me-avatar').textContent = initialsOf(currentUser.name || currentUser.email);
  const nodes = [];
  if (forum.onlyOpen && forum.sorted) {
    const place = post => forum.sorted.has(post.id) ? forum.sorted.get(post.id) : Infinity;  // later questions go last
    nodes.push(...shown.slice().sort((a, b) => (place(a) > place(b)) - (place(a) < place(b))).map(forumNode));
  } else if (forum.onlyOpen) {
    const slides = [...new Set(shown.map(post => post.slide || GENERAL))].sort((a, b) => (a || Infinity) - (b || Infinity));
    slides.forEach(slide => {
      const group = shown.filter(post => (post.slide || GENERAL) === slide);
      nodes.push(forumGroupHead(slide, group.filter(isOpenQuestion).length), ...group.map(forumNode));
    });
  } else nodes.push(...shown.map(forumNode));
  if (!nodes.length) nodes.push(forumEmptyNote());
  syncChildren(byId('session-forum-posts'), nodes);
  goToWantedQuestion();
}

// A link from another page leads to the question itself. It waits here until the questions have arrived.
let wantedQuestion = null;
function showQuestion(postId) {
  rememberPlace({question: postId});
  wantedQuestion = postId;
  Object.assign(forum, {slide: null, onlyOpen: false});
  if (forum.loaded && forum.key === lectureKey()) renderForum();
}
let wantedText = '';  // from a notification, which knows the first 150 letters and not the number
function showQuestionLike(text) {
  wantedText = text;
  if (forum.loaded && forum.key === lectureKey()) renderForum();
}
function goToWantedQuestion() {
  const like = wantedText && forum.posts.find(post => post.message.startsWith(wantedText));
  if (like) { wantedText = ''; if (!wantedQuestion) rememberPlace({question: wantedQuestion = like.post_id ?? like.id}); }
  const entry = wantedQuestion && forum.nodes.get(wantedQuestion);
  if (!entry) return;
  wantedQuestion = null;
  entry.root.tabIndex = -1;
  entry.root.classList.add('fq-wanted');
  setTimeout(() => entry.root.classList.remove('fq-wanted'), 4000);
  setTimeout(() => { bringIntoView(() => entry.root); entry.root.focus({preventScroll: true}); }, 50);
}

function forumEmptyNote() {
  const first = currentUser.role === 'lecturer' ? "Students' questions appear here." : 'Ask the first one above. Everyone in the course can answer.';
  const [title, text] = !forum.posts.length ? ['No questions yet', first]
    : forum.onlyOpen ? ['No open questions', 'Every question here has an answer, and nobody marked it as still unclear.']
    : ['No questions here', 'Choose another slide or show all questions.'];
  const box = makeNode('div', 'forum-empty');
  box.append(makeNode('strong', '', title), makeNode('span', '', text));
  return box;
}

function forumGroupHead(slide, open) {
  if (!forum.heads.has(slide)) forum.heads.set(slide, makeNode('h4', 'fq-group'));
  const head = forum.heads.get(slide);
  const text = `${slide ? `Slide ${slide}` : 'General'} · ${open} open`;
  if (head.dataset.text !== text) { head.dataset.text = text; head.textContent = text; }
  return head;
}

function renderForumFilters() {
  const bar = byId('forum-filters');
  const staff = currentUser.role === 'lecturer';
  const open = forum.posts.filter(isOpenQuestion).length;
  const signature = JSON.stringify([staff, open, forum.onlyOpen, forum.slide, Boolean(forum.sorted), forum.posts.length > 0]);
  if (bar.dataset.signature === signature) return;
  bar.dataset.signature = signature;
  keepFocus(bar, () => {
    bar.replaceChildren();
    if (staff && forum.posts.length) {
      [[false, 'All questions'], [true, `Open questions (${open})`]].forEach(([value, label]) => {
        const button = makeButton('fq-filter', label, () => { forum.onlyOpen = value; forum.sorted = null; renderForum(); });
        button.setAttribute('aria-pressed', String(forum.onlyOpen === value));
        bar.appendChild(button);
      });
      if (forum.onlyOpen) {
        const sort = makeButton('fq-filter', 'Sort by Me too', sortByMeToo);
        sort.setAttribute('aria-pressed', String(Boolean(forum.sorted)));
        bar.appendChild(sort);
      }
    }
    if (forum.slide !== null) {
      const note = makeNode('span', 'fq-slide-filter');
      note.append(makeNode('span', '', forum.slide ? `Showing slide ${forum.slide}` : 'Showing general questions'),
        makeButton('link-btn', 'Show all questions', () => {
          filterForumBySlide(null);
          document.dispatchEvent(new CustomEvent('sc:forum-filter'));
        }));
      bar.appendChild(note);
    }
  });
}

// The order is taken once, when the lecturer clicks. New clicks on "Me too" change the numbers, not the places.
function sortByMeToo() {
  forum.sorted = forum.sorted ? null
    : new Map(forum.posts.slice().sort((a, b) => b.me_too - a.me_too).map((post, place) => [post.id, place]));
  renderForum();
}

// While somebody writes an answer the question stays on screen, even if it stops matching the filter.
function isAnswering(postId) {
  const entry = forum.nodes.get(postId);
  return Boolean(entry && !entry.composer.classList.contains('hidden')
    && (entry.input.value.trim() || entry.composer.contains(document.activeElement)));
}

function createForumEntry(post) {
  const root = makeNode('article', 'forum-post');
  const face = userText('span', 'avatar', initialsOf(post.student_name));
  face.setAttribute('aria-hidden', 'true');
  const meta = makeNode('div', 'fq-meta');
  const replies = makeNode('div', 'fq-replies');

  // Classmates add themselves to a question instead of asking it again.
  const meTooBox = makeNode('div', 'fq-metoo hidden');
  const meToo = makeButton('fq-filter', 'Me too', () => sendMeToo(post.id));
  meToo.title = ME_TOO_NOTE;
  const meTooNote = makeNode('span', 'sc-hint hidden', ME_TOO_NOTE);
  meTooBox.append(meToo, meTooNote);

  // The asker closes the loop: did the answers help?
  const confirmBox = makeNode('div', 'fq-confirm hidden');
  const answers = {};
  confirmBox.appendChild(makeNode('span', '', 'Did this answer your question?'));
  [['got_it', 'Got it'], ['unclear', 'Still unclear']].forEach(([status, label]) => {
    answers[status] = makeButton('fq-filter', label, () => confirmAnswer(post.id, status));
    confirmBox.appendChild(answers[status]);
  });

  const composer = makeNode('form', 'sc-inline-reply hidden');
  const input = makeNode('textarea', 'field-control');
  input.placeholder = 'Write a helpful reply…';
  input.setAttribute('aria-label', 'Your reply');
  input.maxLength = 3000;
  input.dir = 'auto';
  const send = makeNode('button', 'secondary-btn', 'Send reply');
  send.type = 'submit';
  composer.append(input, send);
  const toggle = makeButton('sc-text-btn', '↳ Reply', () => {
    composer.classList.toggle('hidden');
    if (!composer.classList.contains('hidden')) input.focus();
  });
  // One tap in the middle of the class. The question stays open until the answer is written.
  const promise = makeButton('sc-text-btn fq-promise hidden', 'Save for follow-up', async () => {
    promise.disabled = true;
    const on = promise.getAttribute('aria-pressed') !== 'true';
    try {
      await api(`/api/forum/${post.id}/promise`, {method: 'POST', json: {on}});
      if (on) showToast('✓ Saved. It stays open until you answer');
      await loadSessionForum();
    } catch (error) { showToast(error.message, true); }
    promise.disabled = false; focusIfLost(promise);
  });
  composer.addEventListener('submit', async event => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) { input.focus(); return; }
    send.disabled = true;
    if (await replyToSessionForum(post.id, text)) {
      input.value = '';
      composer.classList.add('hidden');
      toggle.focus();
      await loadSessionForum();
    }
    send.disabled = false;
  });
  root.append(face, userText('strong', '', post.student_name), userText('p', '', post.message),
    meta, meTooBox, replies, confirmBox, toggle, promise, composer);
  return {root, meta, promise, meTooBox, meToo, meTooNote, replies, confirmBox, answers, composer, input, signature: ''};
}

function forumNode(post) {
  let entry = forum.nodes.get(post.id);
  if (!entry) { entry = createForumEntry(post); forum.nodes.set(post.id, entry); }
  const signature = JSON.stringify([post.slide, post.status, post.promised, post.replies, post.me_too, post.me_too_mine]);
  if (entry.signature === signature) return entry.root;
  entry.signature = signature;

  entry.meta.replaceChildren();
  if (post.slide) entry.meta.appendChild(makeNode('span', 'fq-chip', `Slide ${post.slide}`));
  if (post.is_lecturer) entry.meta.appendChild(makeNode('span', 'fq-role', 'Lecturer'));
  else entry.meta.appendChild(makeNode('span', `fq-chip fq-${post.status}`, post.status === 'got_it' && !post.mine ? 'Clear to the student' : QUESTION_STATES[post.status] || ''));
  entry.promise.classList.toggle('hidden', currentUser.role !== 'lecturer' || post.is_lecturer || (!post.promised && !isOpenQuestion(post)));
  entry.promise.setAttribute('aria-pressed', String(post.promised));
  entry.promise.textContent = post.promised ? 'Saved for follow-up' : 'Save for follow-up';
  const canJoin = currentUser.role === 'student' && !post.mine && !post.is_lecturer;
  entry.meTooBox.classList.toggle('hidden', !canJoin);
  entry.meToo.setAttribute('aria-pressed', String(Boolean(post.me_too_mine)));
  entry.meToo.textContent = post.me_too ? `Me too (${post.me_too})` : 'Me too';
  entry.meTooNote.classList.toggle('hidden', !post.me_too_mine);
  if (!canJoin && post.me_too) entry.meta.appendChild(makeNode('span', 'fq-chip fq-metoo-count', `Me too: ${post.me_too}`));

  entry.replies.replaceChildren(...post.replies.map(reply => {
    const node = makeNode('div', 'forum-reply');
    const who = makeNode('div', 'fq-who');
    who.appendChild(userText('strong', '', reply.author_name || ''));
    if (reply.is_lecturer) who.appendChild(makeNode('span', 'fq-role', 'Lecturer'));
    node.append(who, userText('p', '', reply.message));
    return node;
  }));

  entry.confirmBox.classList.toggle('hidden', !post.mine || post.is_lecturer || post.status === 'unanswered' || post.status === 'promised');
  Object.entries(entry.answers).forEach(([status, button]) => button.setAttribute('aria-pressed', String(post.status === status)));
  return entry.root;
}

async function sendMeToo(postId) {
  const current = forum.posts.find(post => post.id === postId);
  if (!current || forum.joining) return;
  forum.joining = true;
  try {
    const {count, on} = await api(`/api/forum/${postId}/me-too`, {method: 'POST', json: {on: !current.me_too_mine}});
    const post = forum.posts.find(item => item.id === postId);
    if (post) { post.me_too = count; post.me_too_mine = on; forumNode(post); }
  } catch (error) { showToast(error.message, true); }
  finally { forum.joining = false; }
}

async function confirmAnswer(postId, status) {
  try {
    await api(`/api/forum/${postId}/status`, {method: 'POST', json: {status}});
    await loadSessionForum();
  } catch (error) { showToast(error.message, true); }
}

// The question is about the slide on this person's screen, or general. live.js keeps that slide on screen
// while somebody is writing, although the class moves on.
function refreshSlideChoice() {
  const select = byId('forum-slide');
  let general = false;
  if (draftSlide) {  // the half-written question keeps its slide after a reload
    const wanted = draftSlide;
    draftSlide = null;
    if (wanted !== String(GENERAL)) SCLive.show(Number(wanted)); else general = true;
  }
  const {slide, slideCount} = SCLive.view();
  byId('forum-about').classList.toggle('hidden', !slideCount);
  if (!slideCount) return;
  if (general) forum.slidePicked = true;
  const chosen = general || (forum.slidePicked && select.value === String(GENERAL)) ? GENERAL : slide;
  const choices = [slide, GENERAL];
  if (select.dataset.choices !== choices.join()) {
    select.dataset.choices = choices.join();
    select.replaceChildren(...choices.map(value => {
      const option = makeNode('option', '', value ? `About slide ${value}` : 'General question');
      option.value = String(value);
      return option;
    }));
  }
  select.value = String(chosen);
}

async function postSessionForumMessage() {
  const input = byId('session-forum-input');
  const send = document.querySelector('.forum-composer button[type="submit"]');
  const message = input.value.trim();
  if (!message) { input.focus(); return; }
  if (send.disabled) return;
  const body = {message};
  if (SCLive.view().slideCount) body.slide = Number(byId('forum-slide').value) || null;
  send.disabled = true;
  try {
    await api(`/api/sessions/${currentSessionId}/forum`, {method: 'POST', json: body});
    input.value = '';
    keepDraft('');
    forum.slidePicked = false;
    // A new question must not be hidden by the filter its writer is looking at.
    if (forum.slide !== null && forum.slide !== (body.slide || GENERAL)) filterForumBySlide(null);
    await loadSessionForum();
  } catch (error) { showToast(error.message || 'Unable to post question.', true); }
  finally { send.disabled = false; focusIfLost(send); }
}

async function replyToSessionForum(postId, message) {
  try {
    await api(`/api/forum/${postId}/replies`, {method: 'POST', json: {message}});
    return true;
  } catch (error) { showToast(error.message || 'Unable to reply.', true); return false; }
}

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
    if (tabToChoose) setSessionTab(items.some(poll => poll.is_active) ? 'polls' : 'forum');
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
  const nodes = items.map(pollNode);
  if (!nodes.length) nodes.push(makeNode('div', 'course-empty', 'No polls yet. New polls will appear automatically.'));
  syncChildren(byId('session-polls-list'), nodes);
  refreshVoteBar();
  announcePollChange();
  // A timed poll closes by the clock, without a message from the server.
  clearTimeout(polls.timer);
  const waits = items.filter(poll => poll.is_active && poll.expires_at).map(poll => new Date(poll.expires_at) - Date.now());
  if (waits.length) polls.timer = setTimeout(loadSessionPolls, Math.min(Math.max(0, Math.min(...waits)) + 1500, 3600000));
}

// The first vote on a slide closed and the lecturer explains: the question is still open, and nobody can vote now.
const canVote = poll => poll.is_active && poll.pause !== 'now';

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
  const text = poll?.slide ? `Vote about slide ${poll.slide}` : 'A poll is open', label = byId('vote-bar').querySelector('span');
  if (poll && label.dataset.text !== text) { label.dataset.text = text; label.textContent = text; }
  byId('vote-bar').classList.toggle('hidden', !poll || voteSight.visible);
}

function goToOpenPoll() {
  const poll = pollWaitingForMe();
  if (!poll) return refreshVoteBar();
  setSessionTab('polls');
  const card = polls.nodes.get(poll.poll_id).root;
  card.scrollIntoView({block: 'start'});
  card.querySelector('button.sc-poll-option')?.focus({preventScroll: true});
}
document.addEventListener('sc:leave', () => { wantedText = ''; });
document.addEventListener('sc:leave', () => byId('vote-bar').classList.add('hidden'));

// Tells the lecture plan card that a poll opened, moved to its second vote or closed.
function announcePollChange() {
  const shape = JSON.stringify(polls.items.map(poll => [poll.poll_id, poll.round, poll.is_active]));
  const changed = polls.shape !== null && polls.shape !== shape;
  polls.shape = shape;
  if (changed) document.dispatchEvent(new CustomEvent('sc:polls-changed', {detail: {sessionId: currentSessionId}}));
}

function pollStatusText(poll) {
  const one = poll.total_votes === 1;
  const people = poll.allow_multiple || poll.is_concept ? (one ? 'voter' : 'voters') : (one ? 'vote' : 'votes');
  const until = poll.expires_at
    ? ` · Until ${new Date(poll.expires_at).toLocaleString(pageLocale(), {dateStyle: 'short', timeStyle: 'short'})}` : '';
  return `${poll.pause === 'now' ? '○ First vote closed' : poll.is_active ? '● Voting open' : '○ Voting closed'} · ${poll.total_votes} ${people}${until}`;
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
    makeNode('p', '', 'Only you see this. Numbers without names, and they do not show why an answer changed.'));
  return box;
}
function pollOptionNodes(poll, {mine = [], onVote = null} = {}) {
  const compare = Boolean(poll.results && poll.first_results);
  const nodes = [];
  if (compare) {
    const head = makeNode('div', 'pv-compare-head');
    head.append(makeNode('strong', '', poll.pause ? 'Change after the explanation' : 'Change after discussion'),
      makeNode('span', 'pv-key pv-key-first', `First vote: ${poll.first_total_votes} ${poll.first_total_votes === 1 ? 'voter' : 'voters'}`),
      makeNode('span', 'pv-key pv-key-second', `${poll.pause ? 'After the explanation' : 'After discussion'}: ${poll.total_votes} ${poll.total_votes === 1 ? 'voter' : 'voters'}`));
    nodes.push(head);
  }
  // Only people who voted twice, so nobody who left or joined between the votes changes this comparison.
  if (poll.both_rounds) {
    const {students, before_correct, after_correct} = poll.both_rounds;
    nodes.push(makeNode('p', 'pv-both', `Of the ${students} who voted twice: ${before_correct} correct before, ${after_correct} after${poll.pause ? ' the explanation' : ''}`));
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
  if (poll.pause === 'now') return staff ? 'Only you see the results. Explain again, then open a second vote.'
    : 'The first vote is closed. A second vote opens after the explanation';
  if (poll.pause && poll.is_active && !staff) return 'Vote again after the explanation. Results appear after voting closes.';
  if (poll.is_concept && poll.is_active) {
    if (staff) return poll.round === 1
      ? 'Only you see the results. If the answers are split, let students discuss and vote again.'
      : 'Second vote is open. Only you see the results until you close voting.';
    return poll.round === 1
      ? 'Think and vote on your own. Results appear after voting closes.'
      : 'Discuss with a classmate, then vote again. Results appear after voting closes.';
  }
  if (!poll.allow_multiple) return '';
  return poll.is_active && !staff ? 'Select one or more answers' : 'Multiple answers allowed';
}

function createPollEntry(poll) {
  const root = makeNode('article', 'poll-card');
  const top = makeNode('div', 'pv-top'), body = makeNode('div', 'pv-options'), actions = makeNode('div', 'pv-actions hidden');
  const comments = makeNode('div', 'sc-poll-comments');
  const title = makeNode('h4'), list = makeNode('div');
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
    if (await postPollComment(poll.poll_id, message)) input.value = '';
    send.disabled = false;
  });
  const paused = makeNode('p', 'sc-hint', 'Comments open after voting closes.');
  comments.append(title, list, composer, paused);
  const practice = makeNode('div', 'pv-practice hidden');
  root.append(userText('strong', '', poll.question), top, body, actions, practice, comments);
  return {root, top, body, actions, practice, title, list, composer, paused, signature: '', commentSignature: ''};
}

function pollNode(poll) {
  let entry = polls.nodes.get(poll.poll_id);
  if (!entry) { entry = createPollEntry(poll); polls.nodes.set(poll.poll_id, entry); }
  const staff = currentUser.role === 'lecturer';
  const mine = myVotesIn(poll);
  const {comments = [], my_votes, ...shared} = poll;
  const fromPlan = staff && currentSessionIsActive && poll.plan_item_id;
  const signature = JSON.stringify([shared, mine, fromPlan]);
  if (entry.signature !== signature) {
    entry.signature = signature;
    // During a concept vote nobody can comment, so an answer is not given away.
    [entry.title, entry.list, entry.composer].forEach(node => node.classList.toggle('hidden', Boolean(poll.comments_paused)));
    entry.paused.classList.toggle('hidden', !poll.comments_paused);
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
          const again = makeButton('btn btn-marker btn-sm', poll.pause ? 'Vote again' : 'Discuss and revote', () => controlPoll(poll.poll_id, 'revote'));
          again.disabled = !poll.total_votes;  // nothing to discuss before the first vote
          if (again.disabled) again.title = 'Nobody has voted yet';
          entry.actions.appendChild(again);
        }
        entry.actions.appendChild(makeButton('btn btn-quiet btn-sm', 'Close voting', () => controlPoll(poll.poll_id, 'close')));
      }
      if (staff && poll.is_concept && !poll.is_active) {
        if (poll.in_practice) entry.actions.appendChild(makeNode('span', 'fq-chip fq-got_it', 'In practice'));
        entry.actions.appendChild(makeButton(`btn btn-quiet btn-sm${poll.in_practice ? ' row-edit' : ''}`, poll.in_practice ? 'Edit practice' : 'Add to practice',
          () => openPracticePanel(poll.poll_id)));
        if (fromPlan) entry.actions.appendChild(
          makeButton('sc-text-btn', 'Back to the topic', () => announcePage('sc:show-topic', {planItemId: poll.plan_item_id})));
        if (poll.in_practice) entry.actions.appendChild(
          makeButton('link-btn row-remove', 'Remove from practice', () => savePractice(poll.poll_id, {in_practice: false})));
      }
      entry.actions.classList.toggle('hidden', !entry.actions.childElementCount);
    });
  }
  const commentSignature = JSON.stringify(comments);
  if (entry.commentSignature !== commentSignature) {
    entry.commentSignature = commentSignature;
    entry.title.textContent = `Discussion · ${comments.length} ${comments.length === 1 ? 'comment' : 'comments'}`;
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
  } catch (error) { showToast(error.message || 'Could not vote.', true); await loadSessionPolls(); }
  finally { polls.busy = null; }
}

async function controlPoll(pollId, action) {
  const explained = polls.items.find(poll => poll.poll_id === pollId)?.pause;  // a slide check, see slide-check.js
  try {
    await api(`/api/polls/${pollId}/${action}`, {method: 'POST'});
    if (action === 'revote') showToast(explained ? 'Second vote is open' : 'Second vote is open. Give the class a minute to discuss.');
  } catch (error) { showToast(error.message, true); await loadSessionPolls(); return; }
  await loadSessionPolls();
  if (action === 'close' && polls.items.find(poll => poll.poll_id === pollId)?.is_concept) openPracticePanel(pollId, false);
}

/* After a concept question closes, the lecturer can offer it for practice after class. Skipping is fine:
   the same button stays on the closed poll. The panel is built once, so live updates do not clear it. */
async function openPracticePanel(pollId, focus = true) {  // focus is false when the form opens by itself
  const poll = polls.items.find(item => item.poll_id === pollId), entry = polls.nodes.get(pollId);
  if (!poll || !entry) return;
  let written = '';
  if (poll.in_practice) {  // the explanation is not part of the live state, which students also receive
    try {
      const cards = await api(`/api/courses/${currentCourseId}/practice`);
      written = cards.find(card => card.poll_id === pollId)?.explanation || '';
    } catch (error) { showToast(error.message, true); return; }
  }
  const close = () => { entry.practice.classList.add('hidden'); entry.practice.replaceChildren(); };
  const form = makeNode('form', 'sc-compose-card');
  const label = (text, control) => {
    control.id = `practice-${control.tagName.toLowerCase()}-${pollId}`;
    const node = makeNode('label', 'field-label', text);
    node.htmlFor = control.id;
    form.append(node, control);
  };
  form.append(makeNode('h4', '', poll.in_practice ? 'Edit practice' : 'Add to practice'),
    makeNode('p', 'sc-hint', 'Students can try this question again on their own after class. They see your explanation once they solve it.'));
  let correct = null;
  if (poll.correct_option === null) {
    correct = makeNode('select', 'field-control pv-correct-select');
    const none = makeNode('option', '', 'Choose the correct answer');
    none.value = '';
    correct.append(none, ...poll.options.map((text, index) => {
      const option = userText('option', '', text);
      option.value = String(index);
      return option;
    }));
    correct.required = true;
    label('Correct answer', correct);
  }
  const explanation = makeNode('textarea', 'field-control');
  Object.assign(explanation, {maxLength: 1000, required: true, dir: 'auto', value: written});
  label('Why is this the answer?', explanation);
  const save = makeNode('button', 'btn btn-ink', poll.in_practice ? 'Save' : 'Add to practice');
  save.type = 'submit';
  const buttons = makeNode('div', 'session-form-row');
  buttons.append(save, makeButton('sc-text-btn', poll.in_practice ? 'Cancel' : 'Skip', close));
  form.appendChild(buttons);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const body = {in_practice: true, explanation: explanation.value.trim()};
    if (!body.explanation) { explanation.focus(); return; }
    if (correct) body.correct_option = Number(correct.value);
    save.disabled = true;
    if (await savePractice(pollId, body)) { close(); showToast(poll.in_practice ? '✓ Saved' : '✓ Added to practice'); }
    save.disabled = false;
  });
  entry.practice.replaceChildren(form);
  entry.practice.classList.remove('hidden');
  if (focus) (correct || explanation).focus();
}

async function savePractice(pollId, body) {
  try {
    await api(`/api/polls/${pollId}/practice`, {method: 'PATCH', json: body});
    await loadSessionPolls();
    return true;
  } catch (error) { showToast(error.message, true); return false; }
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
    if (list.children.length > 2) { row.remove(); renumberPollOptions(); } else input.value = '';
    refreshCorrectChoices();
  });
  remove.title = 'Remove option';
  remove.setAttribute('aria-label', 'Remove option');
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
  });
  byId('poll-add-option').classList.toggle('hidden', rows.length >= MAX_POLL_OPTIONS);
}

function pollOptionValues() {
  return [...document.querySelectorAll('#poll-options-list .poll-option-input')].map(input => input.value.trim()).filter(Boolean);
}

// The correct answer is chosen among the options written so far.
function refreshCorrectChoices() {
  const select = byId('poll-correct'), chosen = select.value;
  const values = [...new Set(pollOptionValues())];
  const none = makeNode('option', '', 'No correct answer');
  none.value = '';
  select.replaceChildren(none, ...values.map(value => {
    const option = userText('option', '', value);
    option.value = value;
    return option;
  }));
  select.value = values.includes(chosen) ? chosen : '';
}

function refreshConceptForm() {
  const concept = byId('poll-concept').checked && currentSessionIsActive;
  byId('poll-concept-box').classList.toggle('hidden', !currentSessionIsActive);  // needs a class that can discuss
  byId('poll-correct-box').classList.toggle('hidden', !concept);
  byId('poll-allow-multiple').disabled = concept;
  if (concept) byId('poll-allow-multiple').checked = false;
}

function resetPollComposer() {
  byId('poll-question').value = '';
  byId('poll-allow-multiple').checked = false;
  byId('poll-concept').checked = false;
  linkPollToPlan(null);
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
  } else linkPollToPlan(null);
}

// "Ask a concept question" on the lecture plan: the result is later shown beside the plan item.
const pollPlan = {item: null};
function linkPollToPlan(item) {
  pollPlan.item = item;
  const note = byId('poll-plan-note');
  note.classList.toggle('hidden', !item);
  note.replaceChildren();
  if (item) note.append(makeNode('span', '', 'For your plan:'), document.createTextNode(' '), userText('b', '', item.label));
}
document.addEventListener('sc:ask-concept', ({detail: {planItemId, label, question, options, correct_option: correct}}) => {
  if (!currentSessionIsActive || currentUser?.role !== 'lecturer') return;
  setSessionTab('polls');
  if (!byId('poll-question').value.trim()) resetPollComposer();  // a poll the lecturer already started stays
  togglePollComposer(true);
  if (!byId('poll-question').value.trim()) {
    byId('poll-question').value = String(question || label || '').slice(0, 300);
    if (options) {  // the question of the last time, ready to open or to change
      byId('poll-options-list').replaceChildren();
      options.forEach(value => addPollOptionField(value));
      refreshCorrectChoices();
      byId('poll-correct').value = options[correct];
    }
  }
  byId('poll-concept').checked = true;
  refreshConceptForm();
  linkPollToPlan({id: planItemId, label});
  byId('poll-compose-form').scrollIntoView({block: 'center'});
  byId('poll-question').select();
});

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
  if (concept && pollPlan.item) body.plan_item_id = pollPlan.item.id;
  const submit = byId('poll-compose-form').querySelector('button[type="submit"]');
  submit.disabled = true;
  try {
    const {poll_id} = await api(`/api/sessions/${currentSessionId}/polls`, {method: 'POST', json: body});
    resetPollComposer();
    togglePollComposer(false);
    await loadSessionPolls();
    goToNewPoll(poll_id);
    showToast('✓ Poll published to students');
  } catch (error) { feedback.textContent = error.message || 'Poll could not be published'; }
  finally { submit.disabled = false; }
}

// ---- Live updates ----
document.addEventListener('sc:state', ({detail: {state, prev}}) => {
  if (!currentUser || state.session_id !== currentSessionId) return;
  openPollsOf(lectureKey());
  ++polls.request;
  renderPolls(state.polls);
  // My own votes are not part of the shared state.
  if (currentUser.role === 'student' && state.polls.some(poll => !polls.votes.has(poll.poll_id))) loadSessionPolls();
  refreshSlideChoice();
  if (!forum.loaded || !prev || prev.forum_rev !== state.forum_rev) {
    // Merge bursts of questions and spread the requests of a full class.
    clearTimeout(forum.timer);
    forum.timer = setTimeout(loadSessionForum, 50 + Math.random() * 350);
  }
});
// The same student voted on another phone or in another tab.
document.addEventListener('sc:votes', ({detail}) => {
  if (polls.busy === detail.poll_id || !polls.votes.has(detail.poll_id)) return;
  polls.votes.set(detail.poll_id, {round: detail.round, options: detail.my_votes});
  renderPolls(polls.items);
});
// Back after a lost connection: a vote from another screen may have been missed.
document.addEventListener('sc:me', () => { if (currentUser?.role === 'student' && polls.votes.size) setTimeout(loadSessionPolls, Math.random() * 1000); });
// The question form follows the slide a person is looking at.
document.addEventListener('sc:view', () => { if (currentUser && forum.key) refreshSlideChoice(); });
