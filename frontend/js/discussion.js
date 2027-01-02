/* The questions of a lecture, and the live updates of the questions and the polls (polls.js).
   Both lists keep one DOM node per question or poll and only change the parts that differ, so an update
   from the classroom never clears a half-written answer or moves the keyboard focus. */

function initialsOf(name) {
  const parts = String(name || '?').split('@')[0].split(/[\s._-]+/).filter(Boolean);
  return ((parts[0] || '?')[0] + (parts[1] ? parts[1][0] : '')).toUpperCase();
}

function lectureKey() { return `${currentUser.email}:${currentSessionId}`; }

// ---- Questions ----
const GENERAL = 0;  // "not about a slide" in the filters and in the question form
const forum = {key: '', loaded: false, posts: [], nodes: new Map(), heads: new Map(), drafts: new Map(),
               onlyOpen: false, slide: null, slidePicked: false, request: 0, timer: null};
const QUESTION_STATES = {unanswered: 'Unanswered', not_confirmed: 'Not confirmed', got_it: 'Got it', unclear: 'Still unclear'};

const ME_TOO_NOTE = 'Only the number is shown, not your name.';

// A post by the lecturer is an announcement, not a question that waits for an answer.
function isOpenQuestion(post) { return !post.is_lecturer && ['unanswered', 'unclear'].includes(post.status); }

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
  Object.assign(forum, {key, loaded: false, posts: [], onlyOpen: false, slide: null, slidePicked: false});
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

// A slide number, GENERAL, or null for every question.
function filterForumBySlide(slide) {
  forum.slide = slide;
  if (forum.loaded) renderForum();
}

function renderForum() {
  const shown = forum.posts.filter(post =>
    (forum.slide === null || (post.slide || GENERAL) === forum.slide)
    && (!forum.onlyOpen || isOpenQuestion(post) || isAnswering(post.id)));
  SCAfter.questions(forum.posts.length, forum.posts.filter(isOpenQuestion).length);
  renderForumFilters();
  refreshSlideChoice();
  byId('forum-name-note').classList.toggle('hidden', currentUser.role === 'lecturer');
  const nodes = [];
  if (forum.onlyOpen) {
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
function goToWantedQuestion() {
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
  const signature = JSON.stringify([staff, open, forum.onlyOpen, forum.slide, forum.posts.length > 0]);
  if (bar.dataset.signature === signature) return;
  bar.dataset.signature = signature;
  keepFocus(bar, () => {
    bar.replaceChildren();
    if (staff && forum.posts.length) {
      [[false, 'All questions'], [true, `Open questions (${open})`]].forEach(([value, label]) => {
        const button = makeButton('fq-filter', label, () => { forum.onlyOpen = value; renderForum(); });
        button.setAttribute('aria-pressed', String(forum.onlyOpen === value));
        bar.appendChild(button);
      });
    }
    if (forum.slide !== null) {
      const note = makeNode('span', 'fq-slide-filter');
      note.append(makeNode('span', '', forum.slide ? `Showing slide ${forum.slide}` : 'Showing general questions'),
        makeButton('link-btn', 'Show all questions', () => filterForumBySlide(null)));
      bar.appendChild(note);
    }
  });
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
  const key = `${currentUser.email}:${post.id}`, kept = keptWords(WORK_DRAFTS[4])[key];  // it also outlives a reload
  if (kept) { input.value = kept; composer.classList.remove('hidden'); }
  input.addEventListener('input', () => keepWords(WORK_DRAFTS[4], key, input.value));
  const send = makeNode('button', 'secondary-btn', 'Send reply');
  send.type = 'submit';
  composer.append(input, send);
  const toggle = makeButton('sc-text-btn', '↳ Reply', () => {
    composer.classList.toggle('hidden');
    if (!composer.classList.contains('hidden')) input.focus();
  });
  composer.addEventListener('submit', async event => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) { input.focus(); return; }
    send.disabled = true;
    if (await replyToSessionForum(post.id, text)) {
      showToast('✓ Reply sent');
      if (input.value.trim() === text) { input.value = ''; keepWords(WORK_DRAFTS[4], key, null); composer.classList.add('hidden'); toggle.focus(); }  // else more was written meanwhile
      await loadSessionForum();
    }
    send.disabled = false;
  });
  root.append(face, userText('strong', '', post.student_name), saidText('p', '', post.message),
    meta, meTooBox, replies, confirmBox, toggle, composer);
  return {root, meta, meTooBox, meToo, meTooNote, replies, confirmBox, answers, composer, input, signature: ''};
}

function forumNode(post) {
  let entry = forum.nodes.get(post.id);
  if (!entry) { entry = createForumEntry(post); forum.nodes.set(post.id, entry); }
  const signature = JSON.stringify([post.slide, post.status, post.replies, post.me_too, post.me_too_mine]);
  if (entry.signature === signature) return entry.root;
  entry.signature = signature;

  entry.meta.replaceChildren();
  if (post.slide) entry.meta.appendChild(makeNode('span', 'fq-chip', `Slide ${post.slide}`));
  if (post.is_lecturer) entry.meta.appendChild(makeNode('span', 'fq-role', 'Lecturer'));
  else entry.meta.appendChild(makeNode('span', `fq-chip fq-${post.status}`, post.status === 'got_it' && !post.mine ? 'Clear to the student' : QUESTION_STATES[post.status] || ''));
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
    node.append(who, saidText('p', '', reply.message));
    return node;
  }));

  entry.confirmBox.classList.toggle('hidden', !post.mine || post.is_lecturer || post.status === 'unanswered');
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

// The question is about the slide on this person's screen, or general. A question that is being written keeps its slide
// when the class moves on.
function refreshSlideChoice() {
  const select = byId('forum-slide');
  let general = false;
  if (draftSlide) {  // the half-written question keeps its slide after a reload
    const wanted = draftSlide;
    draftSlide = null;
    if (wanted === String(GENERAL)) general = true;
    else if (currentSessionIsActive) forum.about = Number(wanted);
    else SCLive.show(Number(wanted));
  }
  const {slide: shown, slideCount} = SCLive.view();
  const slide = forum.about = currentSessionIsActive && byId('session-forum-input').value.trim() && forum.about || shown;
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
  const body = {message}, key = forum.key;
  if (SCLive.view().slideCount) body.slide = Number(byId('forum-slide').value) || null;
  send.disabled = true;
  try {
    await api(`/api/sessions/${currentSessionId}/forum`, {method: 'POST', json: body});
    if (forum.key !== key) { forum.drafts.delete(key); return; }  // moved to another lecture while it was sent
    if (input.value.trim() === message) { input.value = ''; keepDraft(''); forum.slidePicked = false; }  // else more was written meanwhile
    refreshSlideChoice();
    // A new question must not be hidden by the filter its writer is looking at.
    if (forum.slide !== null && forum.slide !== (body.slide || GENERAL)) filterForumBySlide(null);
    await loadSessionForum();
    showToast('✓ Question sent');
  } catch (error) { showToast(error.message || 'Unable to post question.', true); }
  finally { send.disabled = false; focusIfLost(send); }
}

async function replyToSessionForum(postId, message) {
  try {
    await api(`/api/forum/${postId}/replies`, {method: 'POST', json: {message}});
    return true;
  } catch (error) { showToast(error.message || 'Unable to reply.', true); return false; }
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
