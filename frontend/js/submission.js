/* The student's own work in one assignment: what was handed in, its result, and the window that sends files. The assignment
   itself is in homework.js. */
const MAX_SUBMIT_FILES = 10, MAX_SUBMIT_BYTES = 50 * 1024 * 1024;
let pendingFiles = [];
let currentAssignmentMeta = null;   // {id, title, due_date, submitted}
let mySubmission = null;   // {assignmentId, ...my-submission}, also used by the submit dialog

/* The names of the files as the server keeps them: "a.py", or "2 files: a.py, b.py". Each name keeps its own direction. */
function fileNames(names) {
  const [, several] = /^\d+ files: (.+)$/s.exec(names) || [];
  return several ? several.split(', ').map(name => `\u2068${name}\u2069`).join(', ') : names;
}
const handedIn = names => (fileNames(names) === names ? `Submitted file: \u2068${names}\u2069` : `Submitted files: ${fileNames(names)}`);
function gradeCard(value, statusText, fileName) {
  const top = el('div', 'my-result-top final'), grade = el('div', 'my-grade'), meta = el('div', 'my-grade-meta');
  grade.dir = 'ltr';  // "70/100" also on a Hebrew page
  grade.append(el('strong', '', value ?? '—'), el('span', '', '/100'));
  meta.append(el('span', 'my-status final', statusText), el('small', '', fileName ? handedIn(fileName) : ''));
  top.append(grade, meta);
  return top;
}

/* What I handed in and when. A PDF, a picture and a text file open beside the page, and any other file is downloaded. */
function myFile(data) {
  const row = el('div', 'my-file'), words = el('div'), open = el('a', 'btn btn-quiet', data.can_view ? 'Open the file' : /^\d+ files: /.test(data.file_url) ? 'Download the files' : 'Download the file');
  const at = new Date(data.submitted_at), date = at.toLocaleDateString(pageLocale(), {dateStyle: 'medium'});
  words.append(el('strong', '', `Submitted on ${date} at ${at.toLocaleTimeString(pageLocale(), {hour: '2-digit', minute: '2-digit'})}`),
    el('small', '', handedIn(data.file_url)));
  open.href = `/api/submissions/${data.id}/file${data.can_view ? '?view=true' : ''}`;
  if (data.can_view) { open.target = '_blank'; open.rel = 'noopener'; }
  row.append(words, open);
  return row;
}

// The student's answer to a revision request: ticked items and "What I changed".
function answeredChecklist(revision) {
  const box = el('div', 'revision-answer'), list = el('ul', 'revision-list');
  revision.items.forEach(item => {
    const li = el('li', item.done ? 'done' : ''), mark = el('span', 'revision-mark', item.done ? '✓' : '○');
    mark.setAttribute('role', 'img'); mark.setAttribute('aria-label', item.done ? 'Marked as done' : 'Not marked as done');
    li.append(mark, el('span', '', item.text, true)); list.appendChild(li);
  });
  box.appendChild(list);
  if (revision.note) box.append(el('h5', '', 'What I changed'), el('p', 'revision-note', revision.note, true));
  return box;
}

function lecturerWords(version) {
  return version.feedback ? [reviewTitle('Feedback from your lecturer'), saidText('p', 'my-review-text lecturer-words', version.feedback)] : [];
}

// Only when the lecturer was first. When the student was first, nothing is said (backend/homework/imports.py).
const LECTURER_WAS_FIRST = 'Your lecturer already submitted this assignment for you, and that submission is the one that will be graded.';

function displayMySubmission(data) {
  const box = byId('student-feedback-box');
  // Once submitted, the result comes first; the upload area becomes "Submit a new version".
  byId('student-not-submitted').classList.add('hidden');
  byId('open-submit-popup').textContent = data.revision ? 'Submit a revised version' : 'Submit a new version';
  if (currentAssignmentMeta && currentAssignmentMeta.id === currentAssignmentId) {  // also when the window was opened before this answer came
    currentAssignmentMeta.submitted = true;
    showReplaceNote(data);
  }
  const signature = JSON.stringify([currentAssignmentId, data, document.documentElement.lang]);  // the dates are written in the language of the page
  if (box.dataset.signature === signature && !box.classList.contains('hidden')) return;  // keeps opened sections open
  box.dataset.signature = signature;
  box.classList.remove('hidden');
  box.replaceChildren();
  const previous = data.previous;
  if (isLate(data)) box.append(el('p', 'late-note', 'Submitted after the due date'));
  if (data.lecturer_was_first) box.append(el('p', 'lecturer-first', LECTURER_WAS_FIRST));

  if (!data.final_grade_approved) {
    // The AI grade is the lecturer's recommendation; the student sees a grade only after the lecturer approves it.
    const wait = el('div', 'my-waiting'), unreadable = data.ai_status === 'pending_content';
    wait.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9"/></svg>';
    const text = el('div');
    text.append(el('strong', '', unreadable ? 'Your file could not be read' : previous ? 'Your new version is waiting for your lecturer' : 'Waiting for your lecturer\'s grade'),
      el('p', '', unreadable ? (data.ai_error || 'Submit it as PDF, DOCX, ZIP, a picture or source files.')
        : previous ? 'Your approved grade below counts until your lecturer approves the new version.'
        : isPast(data.due_date) ? 'Your work was submitted. Your grade and feedback appear here once your lecturer approves them.'
        : 'Your work was submitted. Your grade and feedback appear here after the due date, once your lecturer approves them.'));
    wait.appendChild(text);
    wait.classList.toggle('problem', unreadable);
    box.append(wait, myFile(data));
    if (!previous) return;
    box.append(gradeCard(previous.grade, 'Current grade, from your previous version', previous.file_url), ...lecturerWords(previous));
    if (previous.revision) box.append(reviewTitle('Your answer to the revision request'), answeredChecklist(previous.revision));
    const review = parseReview(previous.review);
    if (review) {
      const old = el('details', 'my-previous');
      old.append(el('summary', '', 'Feedback on your previous version'), ...reviewParts(review).slice(1));
      box.appendChild(old);
    }
    return;
  }
  box.append(gradeCard(data.llm_grade, 'Final grade, approved by your lecturer'), myFile(data), ...lecturerWords(data));
  if (previous) box.appendChild(el('p', 'my-earlier', `Grade of your previous version: ${previous.grade}`));
  if (previous?.feedback) {
    const old = el('details', 'my-previous');
    old.append(el('summary', '', 'Feedback on your previous version'), ...lecturerWords(previous));
    box.appendChild(old);
  }
  if (data.revision) {
    const card = el('section', 'revision-card'), list = el('ul', 'revision-list');
    card.append(reviewTitle('Your lecturer asks for a revision'));
    if (data.revision.due_date) card.append(el('p', 'revision-due', `Revision due: ${dueText(data.revision.due_date)}`));
    data.revision.items.forEach(item => {
      const li = el('li'), mark = el('span', 'revision-mark', '○'); mark.setAttribute('aria-hidden', 'true');
      li.append(mark, el('span', '', item.text, true)); list.appendChild(li);
    });
    card.append(list, el('p', 'revision-help', 'Your grade stays until your lecturer approves the new version.'));
    box.appendChild(card);
  }
  const parsed = parseReview(data.llm_review);
  if (parsed) box.append(...reviewParts(parsed));  // null: graded by the lecturer without an AI review
}

async function loadMyAssignmentSubmission() {
  if (currentUser.role!=='student') return;
  const id=currentAssignmentId;
  try {
    const data=await api(`/api/assignments/${id}/my-submission`);
    if (currentAssignmentId!==id) return;
    mySubmission = {assignmentId: id, ...data};
    showDueDates();
    if (data.submitted) { displayMySubmission(data); if (data.final_grade_approved) markGradeRead(id); }
    else { byId('student-not-submitted').classList.remove('hidden'); if (currentAssignmentMeta) currentAssignmentMeta.submitted = false; }
  } catch(e) {console.warn('My submission:',e);}
}

// A new version waits beside the last approved grade.
const gradeStays = mine => Boolean(mine && (mine.final_grade_approved || mine.previous));
function openSubmitPopup() {
  // Read again at every opening: the lecturer may have changed the name or the date meanwhile.
  currentAssignmentMeta = {id: currentAssignmentId, title: byId('assignment-view-title').textContent, due_date: currentAssignmentDetails?.due_date,
                           submitted: !byId('student-feedback-box').classList.contains('hidden')};
  const m = currentAssignmentMeta;
  pendingFiles = []; renderPendingFiles();
  byId('submit-progress').classList.add('hidden');
  byId('submit-popup-title').textContent = m.title || 'Submit assignment';
  byId('submit-popup-title').toggleAttribute('data-no-translate', Boolean(m.title));
  const mine = mySubmission && mySubmission.assignmentId === m.id ? mySubmission : null;
  const revision = askedRevision(mine);
  const due = revision ? revision.due_date : m.due_date;  // a revision without a date is never late
  byId('submit-popup-meta').textContent = (due ? `${revision ? 'Revision due' : 'Due'} ${dueText(due)}. ` : '') + (due && isPast(due) ? 'The due date has passed, so your work will be marked as late. ' : '') + (serverFeatures.gemini
    ? 'Add your files. The AI reviews your work right after you submit.' : 'Add your files. Your lecturer reviews your work.');
  showReplaceNote(mine);
  renderRevisionForm(m.id, revision);
  openDialog('submit-assignment-overlay', 'student-file-upload');
}

function showReplaceNote(mine) {
  byId('submit-replace-note').classList.toggle('hidden', !currentAssignmentMeta.submitted);
  byId('submit-replace-note').textContent = gradeStays(mine)
    ? 'Your approved grade stays until your lecturer approves the new version.'
    : 'Submitting again replaces your previous files, review and grade.';
}

// The request an upload answers now: also when a version that answers it still waits for the lecturer.
function askedRevision(mine) {
  return (mine && (mine.revision || (!mine.final_grade_approved && mine.previous && mine.previous.revision))) || null;
}

// Checklist and "What I changed" inside the submit dialog. Closing and reopening keeps what was typed.
// When the lecturer changed the list, ticks stay on the items with the same text.
function renderRevisionForm(assignmentId, revision, changed = false) {
  const holder = byId('submit-revision'), list = byId('submit-revision-items'), note = byId('submit-revision-note');
  const owner = JSON.stringify([currentUser.email, assignmentId]), seen = JSON.stringify(revision ? revision.items.map(item => item.text) : []);
  const same = holder.dataset.owner === owner;
  // The request was withdrawn while the student wrote: the words stay in sight, so they can be copied.
  const withdrawn = changed && !revision && same && note.value.trim() !== '';
  holder.classList.toggle('hidden', !revision && !withdrawn);
  list.classList.toggle('hidden', !revision);
  note.readOnly = withdrawn;
  byId('submit-revision-title').textContent = withdrawn
    ? 'Your lecturer withdrew the request. You can still submit, but this note will not be sent.' : 'Tick what you improved';
  if (same && holder.dataset.seen === seen) return;
  const ticks = new Map(same ? [...list.querySelectorAll('input')].map(tick => [tick.nextElementSibling.textContent, tick.checked]) : []);
  if (!same || (!revision && !withdrawn)) note.value = revision ? revision.note : '';
  else if (revision && !note.value) note.value = revision.note;
  Object.assign(holder.dataset, {owner, seen});
  list.replaceChildren(...(revision ? revision.items : []).map((item, index) => {
    const label = el('label'), tick = el('input');
    tick.type = 'checkbox'; tick.name = 'done'; tick.value = index; tick.checked = ticks.get(item.text) ?? item.done;
    label.append(tick, el('span', '', item.text, true));
    return label;
  }));
}

// The server refused because the request is not the one in the dialog. Nothing the student prepared is lost.
async function showChangedRevision(assignmentId) {
  const mine = {assignmentId, ...await api(`/api/assignments/${assignmentId}/my-submission`)};
  if (currentAssignmentId === assignmentId) { mySubmission = mine; showDueDates(); if (mine.submitted) displayMySubmission(mine); }
  renderRevisionForm(assignmentId, askedRevision(mine), true);
  byId('submit-revision').scrollIntoView({block: 'nearest'});
}

function closeSubmitPopup() {
  if (byId('submit-assignment-button').disabled) return;  // don't close during upload
  closeDialog('submit-assignment-overlay');
}

function submitProblem(text) {
  createProgress(byId('submit-progress')).fail(`✕ ${text}`);
  byId('submit-progress').scrollIntoView({block: 'nearest'});  // on a phone it stands below the screen
}

// The list of types stands on the file field. A file that was dropped or pasted does not pass through it, so it is checked here.
function addPendingFiles(list) {
  const types = byId('student-file-upload').accept.split(','), refused = [];
  for (const f of Array.from(list || [])) {
    if (!types.includes(/\.[^.]*$/.exec(f.name)?.[0].toLowerCase())) { refused.push(f.name); continue; }
    if (pendingFiles.some(p => p.name === f.name && p.size === f.size)) continue;
    if (pendingFiles.length >= MAX_SUBMIT_FILES) { showToast(`Up to ${MAX_SUBMIT_FILES} files per submission.`, true); break; }
    pendingFiles.push(f);
  }
  if (pendingFiles.length && !byId('submit-assignment-button').disabled) byId('submit-progress').classList.add('hidden');  // "Add at least one file" is no longer true
  if (refused.length && !byId('submit-assignment-button').disabled) submitProblem(`Unsupported file type: ${refused.join(', ')}. Use PDF, DOCX, ZIP, a picture, text or source code`);
  renderPendingFiles();
}

// A screenshot has the same name every time it is pasted, so each gets the next number.
document.addEventListener('paste', event => {
  if (byId('submit-assignment-overlay').classList.contains('hidden')) return;
  const files = [...event.clipboardData.files];
  if (!files.length) return;
  event.preventDefault();
  addPendingFiles(files.map((file, index) => (file.name === 'image.png' ? new File([file], `screenshot-${pendingFiles.length + index + 1}.png`, {type: file.type}) : file)));
});

function renderPendingFiles() {
  const ul = byId('pending-files-list'); ul.replaceChildren();
  pendingFiles.forEach((f, i) => {
    const li = document.createElement('li');
    const name = el('span', 'file-name', f.name); name.title = f.name; name.setAttribute('data-no-translate', '');
    const size = document.createElement('small'); size.textContent = f.size < 1048576 ? `${Math.max(1, Math.round(f.size / 1024))} KB` : `${(f.size / 1048576).toFixed(1)} MB`;
    const x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', `Remove ${f.name}`);
    x.onclick = () => { pendingFiles.splice(i, 1); renderPendingFiles(); focusIfLost(ul.querySelectorAll('button')[Math.min(i, pendingFiles.length - 1)] || byId('submit-assignment-button')); };
    li.append(name, size, x); ul.appendChild(li);
  });
  const btn = byId('submit-assignment-button');
  if (!btn.disabled) btn.textContent = pendingFiles.length > 1 ? `Submit ${pendingFiles.length} files` : 'Submit';
}

async function submitAssignment() {
  const holder = byId('submit-progress');
  const m = currentAssignmentMeta || {id: currentAssignmentId};
  const keepsGrade = gradeStays(mySubmission && mySubmission.assignmentId === m.id ? mySubmission : null);
  if (!pendingFiles.length) return submitProblem('Add at least one file (click the box above).');
  const total = pendingFiles.reduce((n, f) => n + f.size, 0);
  if (total > MAX_SUBMIT_BYTES) return submitProblem(`Your files are ${(total / 1048576).toFixed(1)} MB together. The limit is 50 MB, so leave out videos and data files and keep the code.`);
  const body = new FormData();
  pendingFiles.forEach(f => body.append('files', f));
  body.append('checklist', byId('submit-revision').dataset.seen || '[]');
  if (byId('submit-revision').dataset.seen !== '[]') {
    document.querySelectorAll('#submit-revision-items input:checked').forEach(tick => body.append('done', tick.value));
    body.append('note', byId('submit-revision-note').value);
  }
  const btn = byId('submit-assignment-button'); btn.disabled = true; btn.textContent = 'Submitting…';
  try {
    const {ok, status, data} = await requestWithProgress({url: `/api/assignments/${m.id}/submissions`, body, holder,
      expectedSeconds: 25, uploadLabel: 'Uploading', aiLabel: 'Checking your files', doneLabel: 'Submitted'});
    if (!ok && data.code === 'REVISION_CHANGED') return await showChangedRevision(m.id);
    if (!ok && status === 409 && !data.code) {  // one upload per student at a time: nothing is wrong, only wait
      holder.replaceChildren(el('p', 'submit-wait', 'Your previous upload is still being saved. Wait a moment and submit again.'));
      holder.firstChild.setAttribute('role', 'status');
      return;
    }
    if (!ok) return;  // the reason is already on the screen, beside the button
    btn.disabled = false;
    closeSubmitPopup();
    byId('submit-revision').dataset.owner = '';
    // After submitting, the student lands on the assignment page: review, grade and class feedback.
    if (currentAssignmentId !== m.id || byId('assignment-view-section').classList.contains('hidden')) await openAssignmentView(m.id, m.title);
    else await Promise.all([loadMyAssignmentSubmission(), loadAssignmentFeedbackForum()]);
    SCMotion.filed();
    loadNotifications();
    showToast(data.lecturer_was_first ? LECTURER_WAS_FIRST : data.ai_status === 'pending_content' ? (data.ai_error || 'Your file could not be read. Submit it as PDF, DOCX, ZIP, a picture or source files.')
      : keepsGrade ? '✓ Submitted. Your last approved grade stays until your lecturer approves the new version.' : '✓ Submitted. Your grade appears after your lecturer approves it.', data.ai_status === 'pending_content' && !data.lecturer_was_first);
  } catch (e) { showToast(e.message, true); }
  finally { btn.disabled = false; renderPendingFiles(); }
}
