/* Institutions: the list, the windows that add and edit one, and switching one off and on. */

Admin.institutions = (() => {
  const {el} = Admin;
  const FIELDS = [
    {name: 'name', label: 'Institution name', required: true, max: 100},
    {name: 'english_name', label: 'Name in English', max: 100},
    {name: 'short_name', label: 'Abbreviation', max: 20},
  ];

  function add(done) {
    Admin.form({title: 'Add institution', fields: FIELDS, submit: 'Save', save: async values => {
      const made = await Admin.api('/institutions', {method: 'POST', json: values});
      Admin.toast('✓ The institution was added');
      done(made);
    }});
  }
  function edit(institution, done) {
    Admin.form({title: 'Edit institution', fields: FIELDS.map(field => ({...field, value: institution[field.name]})), submit: 'Save', save: async values => {
      // Only what was changed here: another window may have changed the rest.
      const changed = Object.fromEntries(Object.entries(values).filter(([name, value]) => value !== (institution[name] ?? '')));
      const saved = await Admin.api(`/institutions/${institution.id}`, {method: 'PATCH', json: changed});
      Admin.toast('✓ The changes were saved');
      done(saved);
    }});
  }
  function toggle(institution, done) {
    const off = institution.active, send = async () => {
      const saved = await Admin.api(`/institutions/${institution.id}/${off ? 'deactivate' : 'reactivate'}`, {method: 'POST'});
      Admin.toast(off ? '✓ The institution was disabled' : '✓ The institution is active again');
      done(saved);
    };
    const who = el('p', {class: 'who-line'}, Admin.name(institution.name, 'strong'));
    if (off) Admin.confirm({title: 'Disable this institution?', who, yes: 'Disable institution', action: send, lines: [
      `Users who lose access now: ${institution.people - institution.disabled}`, 'They are signed out at once. Courses, attendance, grades and every other record stay, and you can reactivate the institution at any time.']});
    else Admin.confirm({title: 'Reactivate this institution?', who, yes: 'Reactivate institution', danger: false, action: send, lines: [
      `Users who can sign in again: ${institution.people - institution.disabled}`, 'Users you disabled one by one stay disabled.']});
  }

  const buttons = (institution, done, short = true) => [
    Admin.button('Edit', {icon: 'edit', kind: 'row', onclick: () => edit(institution, done)}),
    institution.active ? Admin.button(short ? 'Disable' : 'Disable institution', {icon: 'off', kind: 'row off', onclick: () => toggle(institution, done)})
      : Admin.button(short ? 'Reactivate' : 'Reactivate institution', {icon: 'on', kind: 'row on', onclick: () => toggle(institution, done)})];

  function list({onChange = () => {}} = {}) {
    const changed = () => { made.load(); onChange(); };
    const made = Admin.list({
      url: () => '/institutions', params: {sort: 'name', down: false, page: 1, q: '', status: ''}, label: 'Institutions', searchLabel: 'Search by institution name',
      filters: [{name: 'status', label: 'Status', choices: [['', 'Every status'], ['active', 'Active'], ['inactive', 'Disabled']]}],
      columns: [{title: 'Institution name', sort: 'name', className: 'lead'}, {title: 'Lecturers', sort: 'lecturers', className: 'number', small: true},
        {title: 'Students', sort: 'students', className: 'number', small: true}, {title: 'Total users', sort: 'people', className: 'number', small: true},
        {title: 'Status', className: 'status'}, {title: 'Actions', className: 'actions', hidden: true}],
      row: item => [
        el('a', {href: `/admin/institutions/${item.id}`, 'data-go': true, class: 'row-link'}, Admin.name(item.name, 'strong'), item.short_name && Admin.name(item.short_name, 'small')),
        Admin.fixed(item.lecturers), Admin.fixed(item.students), Admin.fixed(item.people),
        Admin.state(item.active ? 'active' : 'disabled'), el('div', {class: 'row-buttons'}, ...buttons(item, changed))],
      nothing: 'No institution matches',
      empty: () => [el('strong', {}, 'No institutions yet'), el('p', {}, 'Add the first institution, and then add its lecturers and students.'),
        Admin.button('Add institution', {icon: 'plus', kind: 'main', onclick: () => add(changed)})],
    });
    return {...made, changed};
  }
  return {add, edit, toggle, buttons, list};
})();
