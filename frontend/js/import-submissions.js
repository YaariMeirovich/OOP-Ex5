/* The lecturer brings the submissions from an Excel or CSV file with links to GitHub (backend/homework/imports.py).
   The server downloads them one after another, and every line of the file gets its own answer. */
const IMPORT_STATES = {waiting: ['pending', 'Waits for its turn'], downloading: ['pending', 'Downloading…'], saved: ['approved', '✓ Added'],
  kept: ['review', 'Not replaced'], failed: ['problem', 'Not added']};
let importTimer = null;

function chooseImportFile() { byId('import-file').click(); }

async function importSubmissions(input) {
  const [file] = input.files, id = currentAssignmentId, body = new FormData();
  input.value = '';  // the same file can be chosen again
  if (!file) return;
  body.append('file', file);
  byId('import-button').disabled = true;
  try { showImport(id, await api(`/api/assignments/${id}/import`, {method: 'POST', form: body})); }
  catch (error) { byId('import-button').disabled = false; showToast(error.message, true); }
}

// Also after a reload: the work goes on at the server.
async function loadImport() {
  const id = currentAssignmentId;
  clearTimeout(importTimer);
  try { showImport(id, await api(`/api/assignments/${id}/import`)); }
  catch (error) {
    console.warn('Could not load the import:', error);
    if (byId('import-button').disabled && id === currentAssignmentId && currentUser) importTimer = setTimeout(loadImport, 4000);  // the internet was gone for a moment
  }
}

function showImport(id, {state, rows}) {
  if (id !== currentAssignmentId) return;
  const box = byId('import-result'), running = state === 'running', ready = rows.filter(row => !['waiting', 'downloading'].includes(row.state));
  const added = rows.filter(row => row.state === 'saved').length;
  if (state === 'idle' && byId('import-button').disabled && box.dataset.ready?.startsWith(`${id}:`)) {  // the server started again, and it forgot the import
    showToast('The site was updated in the middle of the import. Import the same file again.', true);
    loadAssignmentSubmissions();
  }
  byId('import-button').disabled = running;
  box.classList.toggle('hidden', !rows.length);
  if (rows.length) {
    const title = makeNode('p', 'import-title', running ? `Importing: ${ready.length} of ${rows.length}` : `Added ${added} of ${rows.length}`), list = makeNode('ul', 'import-rows');
    // What needs the lecturer comes first.
    list.append(...[...rows].sort((a, b) => (b.state === 'failed') - (a.state === 'failed')).map(row => {
      const item = makeNode('li'), who = makeNode('div', 'import-who'), [kind, words] = IMPORT_STATES[row.state];
      who.append(row.who ? userText('strong', '', row.who) : makeNode('strong', '', `Line ${row.line}`));
      if (row.link) who.append(Object.assign(userText('small', '', row.link), {dir: 'ltr'}));
      if (row.message) who.append(makeNode('small', 'import-problem', row.who ? `Line ${row.line}` : ''), makeNode('small', 'import-problem', row.message));
      item.append(who, makeNode('span', `sub-chip ${kind}`, words));
      return item;
    }));
    box.replaceChildren(title, list);
  }
  if (box.dataset.ready !== `${id}:${ready.length}` && rows.length) loadAssignmentSubmissions();  // new work is in the list below
  box.dataset.ready = `${id}:${ready.length}`;
  clearTimeout(importTimer);
  if (running) importTimer = setTimeout(loadImport, 1500);
}
