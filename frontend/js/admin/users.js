/* Users: the list with its tabs, and the windows that add, show, edit, disable and assign people. */

Admin.users = (() => {
  const {el} = Admin;
  const ROLES = [['student', 'Student'], ['lecturer', 'Lecturer']];
  const places = async () => (await Admin.api('/institutions/choices')).filter(place => place.active).map(place => [place.id, place.name]);

  /* institution: chosen already on the page of an institution. role: from the tab that is open. */
  async function add({institution, role = 'student'}, done) {
    let choices;
    try { choices = await places(); } catch (error) { return Admin.toast(error.message, true); }
    if (!choices.length) {
      return Admin.confirm({title: 'Add an institution first', who: '', lines: ['Every user belongs to an institution.'], yes: 'Add institution', danger: false,
        action: async () => { setTimeout(() => Admin.institutions.add(made => add({institution: made, role}, done))); }});
    }
    const open = last => {
      const {dialog, form} = Admin.form({title: 'Add user', about: 'The user can sign in as soon as you save. No email is sent now.', submit: 'Save', again: 'Save and add another', fields: [
        {name: 'name', label: 'Full name', required: true, max: 100},
        {name: 'email', label: 'Email address', type: 'email', required: true, max: 254, placeholder: 'name@university.ac.il'},
        {name: 'role', label: 'Role', type: 'roles', required: true, choices: ROLES, value: last.role},
        {name: 'institution', label: 'Institution', required: true, choices: [['', 'Choose an institution', true], ...choices], value: last.institution},
        {name: 'active', label: 'Active', type: 'check', value: true, hint: 'Without this mark the account is saved but cannot sign in.'},
      ], save: async (values, another) => {
        await Admin.api('/users', {method: 'POST', json: {name: values.name, email: values.email, role: values.role, institution_id: Number(values.institution), active: values.active}});
        done();
        Admin.toast('✓ The user was added');
        if (another) { form.elements['field-name'].value = form.elements['field-email'].value = ''; form.elements['field-name'].focus(); }
      }});
      return dialog;
    };
    open({role, institution: institution?.id ?? (choices.length === 1 ? choices[0][0] : '')});
  }

  async function edit(person, done) {
    let user, choices;
    try { [user, choices] = await Promise.all([Admin.api(`/users/${person.id}`), places()]); } catch (error) { return Admin.toast(error.message, true); }
    const now = user.institution;
    if (now && !choices.some(([id]) => id === now.id)) choices.unshift([now.id, now.name]);
    Admin.form({title: 'Edit user', about: user.fixed ? 'This account already has courses or work, so its email and role cannot change.' : '', submit: 'Save', fields: [
      {name: 'name', label: 'Full name', required: true, max: 100, value: user.name},
      {name: 'email', label: 'Email address', type: 'email', required: true, max: 254, value: user.email, locked: user.fixed},
      {name: 'role', label: 'Role', type: 'roles', required: true, choices: ROLES, value: user.role, locked: user.fixed},
      {name: 'institution', label: 'Institution', plain: true, choices: [['', 'Not assigned', true], ...choices], value: now?.id},
    ], save: async values => {
      const json = {name: values.name};
      if (!user.fixed) Object.assign(json, {email: values.email, role: values.role});
      if (String(now?.id ?? '') !== values.institution) json.institution_id = values.institution ? Number(values.institution) : null;
      await Admin.api(`/users/${user.id}`, {method: 'PATCH', json});
      Admin.toast('✓ The changes were saved');
      done();
    }});
  }

  const face = user => el('div', {class: 'who-line'}, Admin.name(user.name, 'strong'), Admin.email(user.email));
  function toggle(user, done) {
    const off = user.state !== 'disabled', send = async () => {
      const {state} = await Admin.api(`/users/${user.id}/${off ? 'deactivate' : 'reactivate'}`, {method: 'POST'});
      if (state === 'institution_off') Admin.toast('The account is on, but its institution is disabled, so the user cannot sign in yet', true);
      else if (state === 'no_institution') Admin.toast('The account is on, but it has no institution, so the user cannot sign in yet', true);
      else Admin.toast(off ? '✓ The user was disabled' : '✓ The user is active again');
      done();
    };
    if (off) Admin.confirm({title: 'Disable this user?', who: face(user), yes: 'Disable user', action: send,
      lines: ['The user is signed out at once and cannot sign in. Courses, attendance, grades and every other record stay, and you can reactivate the user at any time.']});
    else Admin.confirm({title: 'Reactivate this user?', who: face(user), yes: 'Reactivate user', danger: false, action: send,
      lines: ['Courses, attendance, grades and every other record are as they were.']});
  }

  async function show(person, done) {
    let user;
    try { user = await Admin.api(`/users/${person.id}`); } catch (error) { return Admin.toast(error.message, true); }
    const line = (title, value) => [el('dt', {}, title), el('dd', {}, value)];
    const dialog = Admin.window({title: 'User details', body: el('div', {}, face(user), el('dl', {class: 'facts'},
      ...line('Role', Admin.role(user.role)), ...line('Institution', user.institution ? Admin.name(user.institution.name) : 'Not assigned'),
      ...line('Status', Admin.state(user.state)), ...line('Date added', user.added_at ? Admin.fixed(Admin.date(user.added_at)) : 'Before the admin console'),
      ...line('Courses', Admin.fixed(user.courses)))),
    foot: [Admin.button('Edit', {icon: 'edit', kind: 'main', onclick: () => { dialog.close(); edit(user, done); }}), Admin.button('Close', {kind: 'plain', onclick: () => dialog.close()})]});
  }

  /* institution: the page of one institution. Without it: everybody, with the institution as a column and a tab for people
     who have none yet. */
  function list({institution, onChange = () => {}, choices = []} = {}) {
    const params = {q: '', role: '', status: '', institution: institution?.id ?? '', unassigned: '', sort: 'name', down: false, page: 1};
    const TABS = [['all', 'All users', {}], ['student', 'Students', {role: 'student'}], ['lecturer', 'Lecturers', {role: 'lecturer'}], ['disabled', 'Disabled users', {status: 'disabled'}],
      ...(institution ? [] : [['unassigned', 'Not assigned', {unassigned: 'true'}]])];
    let tab = 'all', chosen = new Set();
    const tabs = TABS.map(([name, title]) => el('button', {type: 'button', 'data-tab': name, 'aria-pressed': String(name === tab), onclick: () => open(name)}, el('span', {}, title), Admin.fixed('', 'count')));
    const changed = () => { made.load(); onChange(); };
    const chosenBar = el('div', {class: 'chosen', hidden: true});
    const statusChoices = [['', 'Every status'], ['active', 'Can sign in'], ['blocked', 'Cannot sign in']];
    const pick = user => el('input', {type: 'checkbox', class: 'pick', 'aria-label': 'Choose this user', checked: chosen.has(user.id), onchange: event => { event.target.checked ? chosen.add(user.id) : chosen.delete(user.id); drawChosen(); }});

    const made = Admin.list({
      url: () => '/users', params, label: 'Users', searchLabel: 'Search by name or email',
      filters: [{name: 'status', label: 'Status', choices: statusChoices}, ...(institution ? [] : [{name: 'institution', label: 'Institution', choices: [['', 'Every institution'], ...choices.map(({id, name}) => [id, name, true])]}])],
      tools: [...(institution && !institution.active ? [] : [Admin.button('Import CSV', {icon: 'upload', onclick: () => Admin.importUsers({institution}, changed)})]),
        Admin.button('Export CSV', {icon: 'download', onclick: event => Admin.download(event.currentTarget, `/export?${made.query()}`, 'smartclass-users.csv')})],
      columns: [{title: 'Full name', sort: 'name', className: 'lead'}, {title: 'Email address', sort: 'email', className: 'mail'}, {title: 'Role', sort: 'role', className: 'role-cell'},
        ...(institution ? [] : [{title: 'Institution', sort: 'institution', className: 'place'}]),
        {title: 'Status', className: 'status'}, {title: 'Date added', sort: 'added', className: 'date', small: true}, {title: 'Actions', className: 'actions', hidden: true}],
      row: user => [
        [tab === 'unassigned' && pick(user), el('button', {type: 'button', class: 'row-link', onclick: () => show(user, changed)}, Admin.name(user.name, 'strong'))].filter(Boolean),
        Admin.email(user.email), Admin.role(user.role),
        ...(institution ? [] : [user.institution ? Admin.name(user.institution.name) : el('span', {class: 'none'}, 'Not assigned')]),
        Admin.state(user.state), user.added_at ? Admin.fixed(Admin.date(user.added_at)) : Admin.fixed('—'),
        el('div', {class: 'row-buttons'}, Admin.button('Edit', {icon: 'edit', kind: 'row', onclick: () => edit(user, changed)}),
          user.administrator ? el('span', {class: 'you'}, 'This is you') : user.state === 'disabled' ? Admin.button('Reactivate', {icon: 'on', kind: 'row on', onclick: () => toggle(user, changed)})
            : Admin.button('Disable', {icon: 'off', kind: 'row off', onclick: () => toggle(user, changed)}))],
      nothing: 'No user matches',
      empty: () => tab === 'unassigned' ? [el('strong', {}, 'Everybody belongs to an institution')]
        : tab === 'disabled' ? [el('strong', {}, 'No disabled users')]
        : [el('strong', {}, tab === 'lecturer' ? 'No lecturers yet' : tab === 'student' ? 'No students yet' : 'No users yet'), ...(institution && !institution.active ? [] : [el('p', {}, 'Add people one by one, or import a CSV file.'),
          Admin.button('Add user', {icon: 'plus', kind: 'main', onclick: () => addHere()})])],
      onLoad: ({counts}) => {
        tabs.forEach(button => { if (button.dataset.tab in counts) button.querySelector('.count').textContent = counts[button.dataset.tab]; });
        drawChosen();
      },
    });
    const addHere = () => add({institution, role: tab === 'lecturer' ? 'lecturer' : 'student'}, changed);
    function open(name) {
      tab = name; chosen = new Set(); drawChosen();
      tabs.forEach(button => button.setAttribute('aria-pressed', button.dataset.tab === name));
      keepTabInSight(tabs.find(button => button.dataset.tab === name));
      Object.assign(params, {role: '', status: '', unassigned: '', page: 1}, TABS.find(([key]) => key === name)[2]);
      const [status, place] = made.node.querySelectorAll('.tools select');
      status.hidden = name === 'disabled'; status.value = '';
      if (place) { place.hidden = name === 'unassigned'; if (place.hidden) { params.institution = ''; place.value = ''; } }
      made.load();
    }
    function drawChosen() {
      const boxes = [...made.node.querySelectorAll('.pick')];
      chosenBar.hidden = tab !== 'unassigned' || !boxes.length;
      const all = Admin.button('Choose everyone on this page', {onclick: () => { boxes.forEach(box => { if (!box.checked) box.click(); }); chosenBar.querySelector('.main').focus(); }});
      if (boxes.every(box => box.checked)) all.disabled = true;
      chosenBar.replaceChildren(el('span', {}, `Users chosen: ${chosen.size}`), all, Admin.button('Assign to an institution', {kind: 'main', disabled: !chosen.size, onclick: async () => {
        let options;
        try { options = await places(); } catch (error) { return Admin.toast(error.message, true); }
        Admin.form({title: 'Assign to an institution', about: `Users chosen: ${chosen.size}`, submit: 'Save', fields: [{name: 'institution', label: 'Institution', required: true, choices: [['', 'Choose an institution', true], ...options]}], save: async values => {
          await Admin.api('/users/assign', {method: 'POST', json: {users: [...chosen], institution_id: Number(values.institution)}});
          chosen = new Set(); drawChosen();
          Admin.toast('✓ The users were assigned');
          changed();
        }});
      }}));
    }
    const node = el('div', {}, el('div', {class: 'tabs', role: 'group', 'aria-label': 'Which users'}, ...tabs), chosenBar, made.node);
    return {node, load: made.load, open, add: addHere, changed};
  }
  return {add, edit, list};
})();
