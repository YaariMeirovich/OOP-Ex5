/* Import from a CSV file in two steps: choose the file, look at what will happen, and only then add. */

Admin.importUsers = async ({institution}, done) => {
  const {el} = Admin;
  const PROBLEMS = {
    bad_email: 'Not an email address', bad_role: 'The role must be student or lecturer', bad_name: 'The name is missing or too long', bad_columns: 'Wrong number of columns in this row',
    twice: 'The email appears twice in the file', reserved: 'Reserved for the administrator', fictional: 'Not the address of a real person', exists: 'Already in this institution',
    exists_unassigned: 'Has an account without an institution. Assign it on the Users page', conflict: 'Has an account with another role or institution',
  };
  const MOST_SHOWN = 100;
  let choices;
  try { choices = institution ? [institution] : (await Admin.api('/institutions/choices')).filter(place => place.active); } catch (error) { return Admin.toast(error.message, true); }
  if (!choices.length) return Admin.toast('Add an institution first', true);

  const place = el('select', {id: 'import-place', disabled: choices.length === 1}, ...choices.map(({id, name}) => { const option = el('option', {value: id}, name); option.setAttribute('data-no-translate', ''); return option; }));
  const file = el('input', {type: 'file', id: 'import-file', accept: '.csv,text/csv', class: 'unseen'});
  const fileName = el('span', {}, 'Choose a CSV file');
  const problem = el('p', {class: 'problem', role: 'alert'});
  const example = Admin.fixed('email,role,name\nstudent@example.com,student,ישראל ישראלי\nlecturer@example.com,lecturer,Dana Cohen', 'example');
  example.dir = 'ltr';
  const first = el('div', {},
    el('div', {class: 'field'}, el('label', {for: 'import-place'}, 'Institution'), place),
    el('div', {class: 'field'}, el('label', {class: 'drop', for: 'import-file'}, Admin.icon('upload'), fileName), file),
    el('div', {class: 'field'}, el('span', {class: 'label'}, 'What the file looks like'), example,
      Admin.button('Download a template', {icon: 'download', kind: 'row', onclick: event => Admin.download(event.currentTarget, '/template', 'smartclass-template.csv')})),
    problem);
  const look = Admin.button('Check the file', {kind: 'main', disabled: true, onclick: () => preview()});
  const cancel = Admin.button('Cancel', {kind: 'plain', onclick: () => dialog.close()});
  const dialog = Admin.window({title: 'Import users from CSV', about: 'Importing only adds new users. Nobody who already exists is changed or removed.', wide: true, body: first, foot: [look, cancel]});
  const body = dialog.querySelector('.window-body'), foot = dialog.querySelector('footer');
  const chooseFile = () => { look.disabled = !file.files.length; problem.textContent = ''; if (file.files.length) fileName.replaceWith(Object.assign(fileName, {textContent: file.files[0].name})); fileName.toggleAttribute('data-no-translate', Boolean(file.files.length)); };
  file.addEventListener('change', chooseFile);
  const drop = first.querySelector('.drop');
  drop.addEventListener('dragover', event => { event.preventDefault(); drop.classList.add('over'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', event => { event.preventDefault(); drop.classList.remove('over'); if (event.dataTransfer.files.length) { file.files = event.dataTransfer.files; chooseFile(); } });

  const send = async (step, digest) => {
    const form = new FormData();
    try { await file.files[0].arrayBuffer(); } catch { throw new Error('The file was changed after you chose it. Choose it again'); }  // as after a correction in Excel
    form.append('file', file.files[0]);
    form.append('institution_id', place.value);
    if (digest) form.append('digest', digest);
    return Admin.api(`/import/${step}`, {method: 'POST', form});
  };
  async function preview() {
    look.disabled = true;
    problem.textContent = '';
    try { showPlan(await send('preview')); } catch (error) { problem.textContent = error.message; } finally { look.disabled = false; }
  }
  function group(title, rows, open) {
    if (!rows.length) return null;
    const line = row => el('tr', {}, el('td', {class: 'number'}, Admin.fixed(row.line)), el('td', {}, row.email ? Admin.email(row.email) : ''), el('td', {}, row.name ? Admin.name(row.name) : ''),
      el('td', {}, row.result === 'new' ? Admin.role(row.role) : el('span', {class: 'why'}, PROBLEMS[row.result])));
    return el('details', {open}, el('summary', {}, el('span', {}, title), Admin.fixed(rows.length, 'count')),
      el('table', {class: 'plan'}, el('thead', {}, el('tr', {}, ...['Row', 'Email address', 'Full name', rows[0].result === 'new' ? 'Role' : 'Reason'].map(text => el('th', {scope: 'col'}, text)))), el('tbody', {}, ...rows.slice(0, MOST_SHOWN).map(line))),
      rows.length > MOST_SHOWN && el('p', {class: 'about'}, `And ${rows.length - MOST_SHOWN} more`));
  }
  function showPlan(plan) {
    const known = ['exists', 'exists_unassigned', 'conflict'], fresh = plan.rows.filter(row => row.result === 'new');
    const existing = plan.rows.filter(row => known.includes(row.result)), wrong = plan.rows.filter(row => row.result !== 'new' && !known.includes(row.result));
    const why = el('p', {class: 'problem', role: 'alert'});
    const go = Admin.button(`Add ${plan.new} users`, {kind: 'main', disabled: !plan.new, onclick: async () => {
      go.disabled = true;
      why.textContent = '';
      try {
        const {added} = await send('confirm', plan.digest);
        dialog.close();
        Admin.toast(`✓ Users added: ${added}`);
        done();
      } catch (error) {
        why.textContent = error.message;
        if (error.code === 'CHANGED') setTimeout(preview, 1500); else go.disabled = false;
      }
    }});
    body.replaceChildren(el('div', {class: 'plan-head'}, el('p', {class: 'about'}, 'Nothing was saved yet. Check the list and confirm.'), el('p', {class: 'who-line'}, Admin.name(plan.institution.name, 'strong'))),
      ...[group('Need a correction in the file', wrong, true), group('Already have an account, and stay as they are', existing, wrong.length === 0 && existing.length < 20), group('Will be added', fresh, true)].filter(Boolean), why);
    foot.replaceChildren(go, Admin.button('Choose another file', {onclick: () => { body.replaceChildren(first); foot.replaceChildren(look, cancel); file.value = ''; fileName.textContent = 'Choose a CSV file'; fileName.removeAttribute('data-no-translate'); look.disabled = true; }}), cancel);
    (plan.new ? go : foot.children[1]).focus();
  }
};
