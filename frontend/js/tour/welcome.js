/* The quick tour, on the side of the real page: the welcome at the first sign-in, the frame of the tour,
   and "Help", which opens it again. The page under it is not touched, so closing the tour is a return to the same place.
   What was decided is kept in this browser, by email. */
window.SCTour = (() => {
  const welcome = byId('tour-welcome'), room = byId('tour-room'), key = () => `smartclass-tour:${currentUser.email}`;
  const decided = new Set();  // also when the browser does not let the page keep anything
  const HELLO = {student: 'In one minute we show you how to check in, follow the slides and ask.',
    lecturer: 'In one minute we show you how to start a lecture, take attendance and ask the class.'};
  let frame = null, waiting = null, opener = null;

  function seen() { try { return decided.has(currentUser.email) || Boolean(localStorage.getItem(key())); } catch (error) { return decided.has(currentUser.email); } }
  function remember(how) { decided.add(currentUser.email); try { localStorage.setItem(key(), how); } catch (error) {} }

  /* The welcome waits for a quiet moment: at home, with no lecture running, no code to check in with and no open window. */
  document.addEventListener('sc:courses', ({detail: {courses}}) => {
    byId('help-btn').classList.toggle('hidden', !currentUser);
    if (window.SCSample || !currentUser || seen() || frame || shownSection() !== 'dashboard-section' || !history.state?.page?.home) return;
    if (pendingCheckin || pendingJoin || courses.some(course => course.live)) { if (!welcome.classList.contains('hidden')) closeDialog('tour-welcome'); return; }
    if (document.querySelector('.join-overlay:not(.hidden)') || !byId('notification-panel').classList.contains('hidden') || !byId('account-changed').classList.contains('hidden')) return;
    byId('tour-hello-text').textContent = HELLO[currentUser.role];
    openDialog('tour-welcome', 'tour-start');
  });

  function skip() {
    if (welcome.classList.contains('hidden')) return;
    remember('skipped');
    closeDialog('tour-welcome');
    toHeading();
  }
  function toHeading() {
    const heading = byId(shownSection())?.querySelector('h1');
    if (heading) { heading.tabIndex = -1; heading.focus({preventScroll: true}); }
  }

  function help() {
    const checking = byId('session-view-section').classList.contains('checking-in') && shownSection() === 'session-view-section';
    byId('help-wait').classList.toggle('hidden', !checking);
    byId('help-tour').disabled = checking;
    openDialog('help-overlay', checking ? 'help-close' : 'help-tour');
  }
  function closeHelp() { closeDialog('help-overlay'); }

  function start() {
    if (frame || !currentUser) return;
    opener = welcome.classList.contains('hidden') ? byId('help-btn') : null;
    closeDialog('tour-welcome');
    closeHelp();
    toggleNotificationPanel(false);
    frame = Object.assign(makeNode('iframe', 'tour-frame'), {src: `/tour?lang=${SC_I18N.lang}&role=${currentUser.role}`, title: SC_I18N.t('Quick tour')});
    frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms');  // no windows and no downloads. A form is only answered by the sample
    frame.setAttribute('allow', "camera 'none'; microphone 'none'; fullscreen 'none'");
    room.classList.remove('hidden', 'is-ready');
    room.append(frame);
    for (const node of document.body.children) if (node !== room && node.tagName !== 'SCRIPT' && !node.inert) { node.inert = true; node.dataset.underTour = ''; }
    byId('tour-close').focus();
    waiting = setTimeout(() => { close(); showToast('The tour did not open. Try again from Help.', true); }, 15000);
  }
  function ready() {
    clearTimeout(waiting);
    room.classList.add('is-ready');
    frame.focus();
    frame.contentWindow.focus();
  }
  // Removing the frame removes the sample course with it.
  function close() {
    if (!frame) return false;
    clearTimeout(waiting);
    frame.remove();
    frame = null;
    room.classList.add('hidden');
    document.querySelectorAll('[data-under-tour]').forEach(node => { node.inert = false; delete node.dataset.underTour; });
    return true;
  }
  function finish(how) {
    if (!frame) return;
    remember(how);
    close();
    if (opener?.checkVisibility()) opener.focus(); else toHeading();
    if (how === 'finished') showToast('✓ That is all. The tour is always under Help.');
  }

  // Another page, a code that was scanned, signing out, or a session that ended: the tour goes away, and nothing is decided.
  document.addEventListener('sc:leave', () => { close(); closeDialog('tour-welcome'); closeHelp(); if (!currentUser) byId('help-btn').classList.add('hidden'); });
  addEventListener('storage', event => { if (event.key === 'smartclass-account' && event.newValue !== currentUser?.email) close(); });
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (frame) finish('skipped'); else skip();
    closeHelp();
  });

  return {start, skip, help, closeHelp, finish, ready, get running() { return Boolean(frame); },
    back() { if (frame) { finish('skipped'); return true; } if (!welcome.classList.contains('hidden')) { skip(); return true; } if (!byId('help-overlay').classList.contains('hidden')) { closeHelp(); return true; } return false; }};
})();
