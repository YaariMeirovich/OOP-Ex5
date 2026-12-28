/* The rooms of the light look (css/studio): the cover of every course, and the tabs of the lecture on a phone.
   It moves nothing in the other looks. */
(function () {
  if (!document.documentElement.classList.contains('studio')) return;

  /* Every course has one drawing, chosen from its code, so it is the same book everywhere */
  const COVERS = ['stack', 'plane', 'tree', 'wave', 'arch', 'orbit'];
  const coverOf = code => {
    const number = Number(/\d+/.exec(code || '')?.[0]) || [...String(code)].reduce((sum, letter) => sum + letter.charCodeAt(0), 0);
    return COVERS[(number + 1) % COVERS.length];
  };
  document.addEventListener('sc:courses', ({detail: {courses}}) => {
    document.querySelectorAll('#courses-list .course-card').forEach(card => { card.dataset.cover = coverOf(card.dataset.courseId); });
    const live = courses.find(course => course.live);
    if (live) byId('home-live').dataset.cover = coverOf(live.course_id);
  });
  // The list of courses in the bar shows the same covers, small
  const menu = byId('side-course-list');
  new MutationObserver(() => menu.querySelectorAll('[data-course-id]:not([data-cover])').forEach(row => { row.dataset.cover = coverOf(row.dataset.courseId); }))
    .observe(menu, {childList: true});
  document.addEventListener('sc:course', ({detail}) => { byId('course-view-section').dataset.cover = coverOf(detail.courseId); });

  /* The account: one key with the name on it opens a card, like the card a student carries. Refresh, the admin console and
     signing out are the same buttons as in the other looks, only moved into the card. */
  const badge = byId('user-badge'), key = makeNode('button'), card = makeNode('div', 'account-card hidden'), face = makeNode('div', 'account-face');
  Object.assign(key, {type: 'button', id: 'account-button'});
  card.id = 'account-card';
  key.setAttribute('aria-expanded', 'false');
  key.setAttribute('aria-controls', card.id);
  byId('badge-avatar').setAttribute('aria-hidden', 'true');
  badge.before(key, card);
  key.append(makeNode('span', 'account-word', 'Your account'), badge);
  const name = makeNode('strong'), role = makeNode('span', 'account-role'), picture = makeNode('span', 'avatar');
  name.dir = 'auto';
  for (const node of [name, picture]) node.setAttribute('data-no-translate', '');
  picture.setAttribute('aria-hidden', 'true');
  face.append(picture, name, role);
  card.append(face, byId('refresh-btn'), byId('admin-link'), byId('logout-btn'));

  function showAccount(open) {
    if (open === !card.classList.contains('hidden')) return;
    if (open) {
      [name.textContent, role.textContent, picture.textContent] = [currentUser.name, currentUser.role, byId('badge-avatar').textContent];
      toggleNotificationPanel(false);
    }
    card.classList.toggle('hidden', !open);
    key.setAttribute('aria-expanded', String(open));
  }
  key.addEventListener('click', () => showAccount(card.classList.contains('hidden')));
  // The card stays open during a refresh, so the turning arrow and its answer are seen
  document.addEventListener('click', event => { if (!key.contains(event.target) && (!card.contains(event.target) || event.target.closest('#logout-btn'))) showAccount(false); });
  document.addEventListener('focusin', event => { if (!key.contains(event.target) && !card.contains(event.target)) showAccount(false); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && !card.classList.contains('hidden')) { showAccount(false); key.focus(); } });
  document.addEventListener('sc:leave', () => showAccount(false));

  /* The tabs stand at the bottom of a phone, far from the part they open */
  document.querySelector('.session-tabs').addEventListener('click', event => {
    if (event.target.closest('[role="tab"]')) bringIntoView(() => document.querySelector('.session-extras-grid'));
  });
})();
