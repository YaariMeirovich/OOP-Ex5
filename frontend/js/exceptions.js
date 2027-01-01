/* Attendance of students who could not scan the QR (exceptions.py): the student asks from home and sees what the
   report says about them; the lecturer decides, and adds whoever came late or has no working phone. */
(function () {
  const KINDS = {home: 'From home', late: 'Arrived late', no_phone: 'No working phone'};
  const clock = time => new Date(time).toLocaleTimeString(pageLocale(), {hour: '2-digit', minute: '2-digit'});

  /* ---- Student ---- */
  let asking = false, shownFor = 0;
  function studentText({said, approved, exception, time}) {
    const kind = exception?.kind, home = kind === 'home';
    if (said === 'waiting') return ['Your request from home was sent', approved ? 'Your lecturer has not decided yet. Until then the report says "Not decided".'
      : 'Your lecturer decides. You can keep following the lecture.'];
    if (home && exception.status === 'declined') return ['Your lecturer did not accept attendance from home', approved ? 'The report says you were absent. If this is a mistake, talk to your lecturer.'
      : 'If you are in the room, scan the code. If this is a mistake, talk to your lecturer.'];
    if (said === 'present' && exception?.status === 'accepted') return ['✓ You are on the attendance list', home ? 'From home. The report says that you declared it and your lecturer accepted.'
      : kind === 'late' ? 'Your lecturer added you as arrived late.' : 'Your lecturer added you, because your phone did not work.'];
    if (!approved) return null;
    if (said === 'present') return ['✓ You are on the attendance list', `Checked in at ${clock(time)}`];
    if (said === 'absent') return ['The attendance report says you were absent', 'If this is a mistake, talk to your lecturer. They can still correct it.'];
    return null;  // joined later, or an old lecture that did not save the class list: nothing certain to say
  }
  function drawStudent(status) {
    const box = byId('my-attendance');
    if (shownFor !== status.session_id) { shownFor = status.session_id; asking = false; }
    const mine = status.my_attendance, text = mine && studentText(mine);
    // The list already says it, so the line "You are checked in" makes room for the slides.
    const line = byId('student-attendance-closed'), listed = Boolean(text && mine.said === 'present');
    const reading = listed && document.activeElement === line;  // the keyboard moves on with the text
    byId('student-active-tools').classList.toggle('is-listed', listed);
    const canAsk = Boolean(status.is_active && mine && !status.checked_in && !mine.exception);
    const signature = JSON.stringify([status.session_id, status.is_active, text, canAsk, asking]);
    box.classList.toggle('hidden', !text && !canAsk);
    if (box.dataset.signature === signature) return;
    box.dataset.signature = signature;
    box.setAttribute('aria-live', asking ? 'off' : 'polite');  // a form is not news
    const focused = reading || box.contains(document.activeElement);
    box.replaceChildren();
    if (text) {
      const said = makeNode('div', 'ax-receipt');
      said.append(makeNode('strong', '', text[0]), makeNode('span', '', text[1]));
      box.append(said);
    }
    if (canAsk) box.append(asking ? askForm(status) : makeButton('link-btn ax-open', "I'm not in the room", () => { asking = true; drawStudent(status); byId('call-number').focus(); }));
    if (focused && !asking) focusIfLost(box.querySelector('.ax-receipt') || box.querySelector('button'));
  }
  function askForm(status) {
    const form = makeNode('form', 'ax-ask');
    const label = makeNode('label', 'field-label', 'The number your lecturer gives in the call'), input = makeNode('input', 'field-control');
    Object.assign(input, {id: 'call-number', type: 'text', inputMode: 'numeric', autocomplete: 'off', maxLength: 4, dir: 'ltr', placeholder: '1234'});
    label.htmlFor = input.id;
    const send = makeNode('button', 'btn btn-ink', 'Send request'), problem = makeNode('p', 'ax-problem');
    send.type = 'submit';
    problem.setAttribute('role', 'alert');
    const row = makeNode('div', 'ax-row');
    row.append(input, send);
    form.append(label, row, problem, makeNode('p', 'sc-hint', 'Your lecturer decides. The report will say "Home, declared", because nobody can check where you are.'),
      makeButton('link-btn', 'Cancel', () => { asking = false; drawStudent(status); }));
    form.addEventListener('submit', async event => {
      event.preventDefault();
      problem.textContent = '';
      if (!/^\d{4}$/.test(input.value.trim())) { problem.textContent = 'Type the 4 digits.'; input.focus(); return; }
      send.disabled = true;
      try {
        await api(`/api/sessions/${status.session_id}/from-home`, {method: 'POST', json: {number: input.value.trim()}});
        asking = false;
        await refreshSessionStatus();
        const said = byId('my-attendance').querySelector('.ax-receipt');
        if (said) { said.tabIndex = -1; said.focus({preventScroll: true}); }
      } catch (error) { problem.textContent = error.message; send.disabled = false; focusIfLost(input); }
    });
    return form;
  }

  /* ---- Lecturer ---- */
  let open = false, openFor = 0, last = null;
  const onItsWay = new Set();
  const send = async (path, options, done) => {
    const wanted = JSON.stringify([currentSessionId, path, options]);
    if (onItsWay.has(wanted)) return;  // a second press on the same button; another student can be answered meanwhile
    onItsWay.add(wanted);
    try { await api(`/api/sessions/${currentSessionId}/exceptions${path}`, options); if (done) showToast(done); }
    catch (error) { showToast(error.message, true); }
    finally { onItsWay.delete(wanted); }
    await loadLecturerLiveState();
  };
  function drawLecturer(state) {
    const box = byId('attendance-exceptions'), {entries, can_add, call_number} = state.exceptions;
    if (openFor !== state.session_id) { openFor = state.session_id; open = false; }
    box.classList.toggle('hidden', !entries.length && !can_add.length && !call_number);  // nobody was added and nobody is left to add
    last = state;
    const signature = JSON.stringify([state.session_id, state.is_active, state.attendance_approved, state.exceptions]);
    if (box.dataset.signature === signature) return;
    // Somebody is choosing a name: keep the choice, and draw again when it is finished.
    if (box.contains(document.activeElement) && document.activeElement.matches('select')) return;
    box.dataset.signature = signature;
    const waiting = entries.filter(isWaiting);
    const focus = box.contains(document.activeElement) && document.activeElement.dataset.key;  // never from a field elsewhere
    const card = makeNode('details', 'ax-card'), summary = makeNode('summary');
    card.open = open;
    card.addEventListener('toggle', () => { open = card.open; });
    summary.append(makeNode('span', 'ax-title', 'At home, late or without a phone'));
    if (waiting.length) summary.append(makeNode('span', 'count-chip ax-waiting', waiting.length === 1 ? '1 waits for you' : `${waiting.length} wait for you`));
    else if (entries.length) summary.append(makeNode('span', 'count-chip', String(entries.length)));
    card.append(summary);
    if (call_number) {
      const line = makeNode('div', 'ax-number'), text = makeNode('div');
      text.append(makeNode('strong', '', 'Give this number only in the call'),
        makeNode('span', 'sc-hint', 'Students at home type it to ask for attendance. Say it and write it in the chat.'));
      line.append(numberText('b', '', call_number), text);
      line.lastChild.previousSibling.setAttribute('data-no-translate', '');
      card.append(line);
    }
    if (entries.length) {
      const list = makeNode('ul', 'ax-list');
      [...waiting, ...entries.filter(row => !isWaiting(row))].forEach(row => list.append(entryRow(row)));
      card.append(list);
      if (waiting.length > 1) card.append(keyed(makeButton('btn btn-quiet btn-sm', `Accept all ${waiting.length}`, () =>
        send('/decide', {method: 'POST', json: {ids: waiting.map(row => row.id), accept: true}})), 'all'));
    }
    if (can_add.length) card.append(addForm(can_add));
    box.replaceChildren(card);
    if (focus) (box.querySelector(`[data-key="${CSS.escape(focus)}"]`) || summary).focus({preventScroll: true});
  }
  // Everybody who is on the list without a scan, by the reason: "1 arrived late", "2 without a phone".
  const byHand = state => state.exceptions.entries.filter(row => row.status === 'accepted' && !row.scanned);
  const byHandText = state => [['late', 'arrived late'], ['no_phone', 'without a phone'], ['home', 'from home']]
    .map(([kind, text]) => [byHand(state).filter(row => row.kind === kind).length, text]).filter(([count]) => count).map(([count, text]) => `${count} ${text}`);
  const isWaiting = row => row.status === 'waiting' && !row.scanned;
  const keyed = (button, key) => { button.dataset.key = key; return button; };
  function entryRow(row) {
    const node = makeNode('li', `ax-${row.status}`), text = makeNode('div'), about = makeNode('small'), actions = makeNode('div', 'ax-actions');
    about.append(makeNode('span', '', KINDS[row.kind]), ' · ', numberText('span', '', clock(row.time)));
    if (row.scanned) about.append(' · ', makeNode('span', 'ax-both', `then checked in at ${clock(row.scanned)}`));
    if (row.after_approval) about.append(' · ', makeNode('span', '', 'after approval'));
    if (row.kind === 'home' && !row.scanned && row.status !== 'waiting') about.append(' · ', makeNode('span', '', row.status === 'accepted' ? 'accepted' : 'not accepted'));
    text.append(userText('strong', '', row.name), about);
    const decide = (label, accept, look) => keyed(makeButton(look, label, () =>
      send('/decide', {method: 'POST', json: {ids: [row.id], accept}})), `${accept}${row.id}`);
    if (row.kind !== 'home' && row.status === 'declined') about.append(' · ', makeNode('span', '', 'removed after approval'));
    if (row.scanned || (row.kind !== 'home' && row.status === 'declined')) { /* the check-in counts; the lecturer only sees both */ }
    else if (row.status === 'waiting') actions.append(decide('Accept', true, 'btn btn-ink btn-sm'), decide('Not accepted', false, 'btn btn-quiet btn-sm'));
    else if (row.kind === 'home') actions.append(decide(row.status === 'accepted' ? 'Change to not accepted' : 'Change to accepted', row.status !== 'accepted', 'link-btn'));
    else actions.append(keyed(makeButton('link-btn', 'Remove', () => send(`/${row.id}`, {method: 'DELETE'})), `remove${row.id}`));
    node.append(text, actions);
    return node;
  }
  function addForm(people) {
    const form = makeNode('form', 'ax-add'), who = makeNode('select', 'field-control'), why = makeNode('select', 'field-control');
    const option = (value, text, user) => { const node = user ? userText('option', '', text) : makeNode('option', '', text); node.value = value; return node; };
    who.setAttribute('aria-label', 'Student'); why.setAttribute('aria-label', 'Reason');
    who.append(option('', 'Choose a student'), ...people.map(([email, name]) => option(email, name, true)));
    why.append(option('late', KINDS.late), option('no_phone', KINDS.no_phone));
    const add = keyed(makeNode('button', 'btn btn-quiet', 'Add to the list'), 'add');
    add.type = 'submit';
    form.append(who, why, add);
    form.addEventListener('submit', event => {
      event.preventDefault();
      if (!who.value) { who.focus(); return; }
      add.disabled = true;
      add.focus();
      send('', {method: 'POST', json: {email: who.value, kind: why.value}}, '✓ Added to the attendance list').then(() => { add.disabled = false; });  // still here when it did not work
    });
    form.addEventListener('focusout', () => setTimeout(() => { if (last && !form.contains(document.activeElement)) drawLecturer(last); }, 0));
    return form;
  }

  window.SCExceptions = {drawStudent, stopAsking: () => { asking = false; }, drawLecturer, byHand, byHandText, waiting: state => state.exceptions.entries.filter(isWaiting).length};
  document.addEventListener('sc:lecture', ({detail}) => {
    byId('my-attendance').classList.add('hidden');
    byId('attendance-exceptions').classList.add('hidden');
    if (detail.role !== 'lecturer') last = null;
  });
}());
