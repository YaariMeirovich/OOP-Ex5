/* The invitation link of a course. The lecturer creates, copies, replaces and turns it off beside the list of students.
   A student who opens <site>/#join=<token> signs in and is in the course. */

/* ---- The student ---- */
const JOIN_LINK = /#join=([\w-]{1,80})$/, JOIN_KEEP = 'smartclass-join';
let pendingJoin = null;
function keepJoinLink(token) {
  pendingJoin = token;
  try { sessionStorage.setItem(JOIN_KEEP, token); } catch (e) {}
}
function readJoinLink() {
  try { pendingJoin = sessionStorage.getItem(JOIN_KEEP); } catch (e) {}  // the page was loaded again before the sign-in
  const [, token] = JOIN_LINK.exec(location.hash) || [];
  if (!token) return;
  keepJoinLink(token);
  history.replaceState(null, '', location.pathname);  // the link must not stay in the address bar
}
// On the sign-in page: why the person is here, and to which course.
async function sayInvited() {
  const box = byId('login-invited'), token = pendingJoin;
  const say = (...words) => { box.replaceChildren(...words); box.classList.remove('hidden', 'dead'); };
  if (!token || currentUser) return box.classList.add('hidden');
  say('You are invited to a course. Sign in as a student, and you are in.');  // stays when the name does not come
  try {
    const {title} = await api('/api/courses/link-title', {method: 'POST', json: {token}});
    if (token === pendingJoin) say('You are invited to the course', ' ', userText('bdi', '', title), makeNode('span', '', 'Sign in as a student, and you are in.'));
  } catch (error) {
    if (error.code !== 'NO_LINK' || token !== pendingJoin) return;
    forgetJoinLink();  // the sign-in goes on without it
    say('This link does not work any more. Ask your lecturer for a new one.');
    box.classList.add('dead');
  }
}
function forgetJoinLink() {
  pendingJoin = null;
  try { sessionStorage.removeItem(JOIN_KEEP); } catch (e) {}
}

async function openJoinLink() {
  if (!currentUser) return;
  const token = pendingJoin;
  forgetJoinLink();
  sayInvited();  // not there any more after a sign-out
  if (!token) return;
  try { await joinByLink(token); }
  catch (error) {
    showToast(error.message, true);
    if (!error.status || error.status >= 500) keepJoinLink(token);  // no connection: loading the page again tries again
  }
}
async function joinByLink(token) {
  const course = await api('/api/courses/join-link', {method: 'POST', json: {token}});
  showToast(course.joined ? `✓ You are in the course \u2068${course.title}\u2069` : 'You are already enrolled');
  await openCourseView(course.course_id, course.title, course.description);
}
window.addEventListener('hashchange', () => { if (JOIN_LINK.test(location.hash)) { readJoinLink(); sayInvited(); openJoinLink(); } });

/* ---- The lecturer ---- */
(function () {
  const box = byId('course-link');
  let shown = null, drawn;  // the course whose link is on the screen, and that link

  async function load() {
    const course = currentCourseId;
    if (currentUser?.role !== 'lecturer' || !course) return;
    if (shown !== course) box.replaceChildren();
    try {
      const {token} = await api(path(course));
      // The page asks again every few seconds: the same link is not drawn again under the keyboard.
      if (course === currentCourseId && (shown !== course || drawn !== token)) draw(course, token);
    } catch (error) { console.warn('Could not load the invitation link:', error); }
  }
  const path = course => `/api/courses/${encodeURIComponent(course)}/link`;

  function draw(course, token) {
    shown = course; drawn = token;
    const words = makeNode('div', 'cl-words'), actions = makeNode('div', 'cl-actions');
    words.append(makeNode('h3', '', 'Invite with a link'), makeNode('p', '', token
      ? 'Send it to the class. Whoever opens it and signs in as a student is in the course.'
      : 'One link for the whole class. Whoever opens it as a student is in the course.'));
    box.replaceChildren(words, actions);
    if (!token) {
      actions.append(makeButton('btn btn-ink', 'Create an invitation link', event => change(event, course, 'POST')));
      return;
    }
    const link = `${location.origin}/#join=${token}`;
    const field = Object.assign(makeNode('input', 'field-control'), {value: link, readOnly: true, dir: 'ltr'});
    field.setAttribute('aria-label', 'Invitation link');
    field.addEventListener('focus', () => field.select());
    actions.append(field, makeButton('btn btn-ink', 'Copy the link', ({currentTarget}) => copy(link, currentTarget)),
      makeButton('btn btn-quiet', 'New link', event => change(event, course, 'POST', ['Replace the link? The old one stops working. Students who joined stay in the course.', 'New link'])),
      makeButton('btn btn-danger-quiet', 'Turn off', event => change(event, course, 'DELETE', ['Turn the link off? Nobody else can join with it. Students who joined stay in the course.', 'Turn off'])));
  }
  async function change({currentTarget: button}, course, method, question) {
    if (question && !await sure(...question, {danger: method === 'DELETE'})) return;
    button.disabled = true;
    try {
      const {token} = await api(path(course), {method});
      if (course !== currentCourseId) return;
      draw(course, token);
      showToast(token ? '✓ The link is ready' : 'The link is off');
      box.querySelector('.btn-ink').focus();
    } catch (error) { showToast(error.message, true); button.disabled = false; }
  }
  async function copy(link, button) {
    try {
      await navigator.clipboard.writeText(link);
      SCMotion.copied(box.querySelector('input'));
      button.textContent = '✓ Copied';
      setTimeout(() => { button.textContent = 'Copy the link'; }, 1600);
    } catch (error) { copyByHand('Copy the invitation link:', link); }
  }
  document.addEventListener('sc:course', load);
}());
