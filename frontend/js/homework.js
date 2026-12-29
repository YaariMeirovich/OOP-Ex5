let currentAssignmentDetails = null;
/* Submission popup (requirement: clicking an assignment opens a popup with the option to add files) */
const MAX_SUBMIT_FILES = 10, MAX_SUBMIT_BYTES = 50 * 1024 * 1024;
/* A title in the student's own result, which comes right under the name of the assignment. */
function reviewTitle(text) {
  const title = el('h4', '', text);
  title.setAttribute('aria-level', '2');
  return title;
}
let pendingFiles = [];
let currentAssignmentMeta = null;   // {id, title, due_date, submitted}

/* One assignment in a list: its name, until when, and where it stands. A student sees their own state, and the lecturer
   sees how many submitted. On the home page the name of the course is there too. */
function assignmentTile(assignment, {inCourse = true} = {}) {
  const tile = makeNode('button', 'course-assignment-tile'), words = makeNode('span', 'tile-words'), mine = assignment.my_submission;
  tile.type = 'button';
  words.append(userText('strong', 'course-assignment-title', assignment.title));
  if (!inCourse) words.append(userText('small', 'tile-course', assignment.course_title));
  const due = dueOf(assignment), when = dueText(due), asked = mine?.revision && !mine.revision_due;
  words.append(makeNode('small', 'course-assignment-due', mine?.revision_due ? `Revision due: ${when}` : `${asked ? 'Original due date' : 'Due'}: ${when}`));
  if (needsWork(assignment)) words.append(...timeLeft(due));
  words.append(...(assignment.progress ? progressChips(assignment.progress) : [myState(mine)]));
  tile.append(words, Object.assign(makeNode('span', 'tile-chevron', '›'), {ariaHidden: 'true'}));
  tile.addEventListener('click', () => {
    if (!inCourse) { currentCourseId = assignment.course_id; currentCourseTitle = assignment.course_title; currentCourseDescription = ''; }
    openAssignmentView(assignment.id, assignment.title);
  });
  return tile;
}
const chip = (kind, text) => makeNode('span', `assignment-chip ${kind}`, text);
function myState(mine) {
  if (!mine) return chip('todo', 'Not submitted');
  return chip(mine.revision ? 'todo' : mine.graded ? 'graded' : 'done', [mine.grade != null && `Grade: ${mine.grade}`,
    mine.revision ? 'Revision requested' : !mine.graded && (mine.grade != null ? 'New version waiting' : 'Waiting for grade')].filter(Boolean).join(' · '));
}
function progressChips({students, submitted, waiting}) {
  return [chip('done', `${submitted} of ${students} submitted`), ...(waiting ? [chip('todo', waiting === 1 ? '1 waits for a grade' : `${waiting} wait for a grade`)] : [])];
}
// Something is still expected from this student. For the lecturer: the assignment is still open.
const needsWork = ({progress, my_submission: mine, due_date}) => (progress ? !isPast(due_date) : !mine || mine.revision);
function timeLeft(due) {
  const days = Math.round((new Date(`${localDate(dueMoment(due))}T12:00`) - new Date(`${today()}T12:00`)) / 86400000);
  if (days > 14) return [];
  return [makeNode('small', `tile-left${days < 2 ? ' is-soon' : ''}`, isPast(due) ? 'The due date has passed' : days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : `${days} days left`)];
}

/* The home page: what is still open in all my courses, the nearest date first. Finished work stays inside its course. */
function showWorkAtHome(assignments) {
  const open = assignments.filter(row => needsWork(row) || !isPast(row.due_date) || row.progress?.waiting)
    .sort((a, b) => isPast(a.due_date) - isPast(b.due_date) || dueMoment(a.due_date) - dueMoment(b.due_date));
  const list = byId('home-work-list'), signature = workSignature(open);
  byId('home-work').classList.toggle('hidden', !open.length);
  if (list.dataset.signature === signature) return;
  list.dataset.signature = signature;
  list.replaceChildren(...open.map(row => assignmentTile(row, {inCourse: false})));
}

/* For the lecturer, above the submissions: how many submitted, who did not, and a file with the grades. */
async function loadAssignmentProgress() {
  const id = currentAssignmentId, box = byId('assignment-progress');
  if (box.dataset.assignment !== String(id)) { box.classList.add('hidden'); box.dataset.assignment = id; delete box.dataset.signature; }
  try {
    const progress = await api(`/api/assignments/${id}/progress`), signature = JSON.stringify(progress);
    if (id !== currentAssignmentId || box.dataset.signature === signature) return;
    box.dataset.signature = signature;
    const {missing, students, submitted} = progress, bar = makeNode('div', 'hw-bar'), fill = makeNode('i'), top = makeNode('div', 'hw-numbers');
    fill.style.width = `${students ? Math.round(submitted * 100 / students) : 0}%`;
    bar.append(fill);
    const download = makeButton('btn btn-quiet btn-sm', '↓ Grades (Excel)', () => downloadExcel(download, `/api/assignments/${id}/grades-report`, `grades_${id}.xlsx`));
    top.append(...progressChips(progress), download);
    box.replaceChildren(top, bar);
    if (missing.length) {
      const list = makeNode('ul', 'hw-missing'), who = makeNode('details');
      list.append(...missing.map(({name, email}) => {
        const row = makeNode('li');
        row.append(userText('strong', '', name || email));
        if (name) row.append(Object.assign(userText('small', '', email), {dir: 'ltr'}));
        return row;
      }));
      who.append(makeNode('summary', '', `Still missing (${missing.length})`), list);
      box.append(who);
    } else if (students) box.append(makeNode('p', 'hw-all', '✓ Everyone submitted'));
    box.classList.remove('hidden');
  } catch (error) { console.warn('Could not load who submitted:', error); }
}

async function loadAssignmentsForCourse() {
  const courseId = currentCourseId;
  const container = byId('assignments-list');
  if (!container.childElementCount) container.innerHTML = '<div class="course-empty">Loading assignments…</div>';
  try {
    const assignments = await api(`/api/courses/${encodeURIComponent(courseId)}/assignments`);
    if (courseId !== currentCourseId) return;
    const signature = workSignature(assignments);
    if (container.dataset.signature === signature) return;  // redraw only on a real change, so focus is kept
    container.dataset.signature = signature;
    container.replaceChildren();
    if (!assignments.length) { container.replaceChildren(makeNode('div', 'course-empty', currentUser.role === 'lecturer' ? 'Press “New assignment” to publish an assignment to the students.'
      : 'Assignments will appear here after the lecturer publishes them.')); return; }
    container.replaceChildren(...assignments.map(assignment => assignmentTile(assignment)));
  } catch (error) {
    if (container.dataset.signature) return;  // keep the last list during a short network problem
    container.innerHTML = '<div class="course-empty">Unable to load assignments.</div>';
  }
}

const localDate = moment => moment.toLocaleDateString('en-CA');  // YYYY-MM-DD, like the date field
function today() { return localDate(new Date()); }

/* The only place that reads and writes a due date. "2027-01-03T21:59Z" is a moment in UTC and is shown in the time zone of
   the reader. "2027-01-03", from before there was an hour, lasts until the end of that day and is shown without an hour. */
const LAST_HOUR = '23:59';
const dueMoment = due => new Date(due.length === 10 ? `${due}T23:59:59.999` : due);
const localHour = moment => `${String(moment.getHours()).padStart(2, '0')}:${String(moment.getMinutes()).padStart(2, '0')}`;
const dueText = due => (due.length === 10 ? due : `${localDate(dueMoment(due))} at ${localHour(dueMoment(due))}`);
const isPast = due => new Date() > dueMoment(due);
const isLate = submission => new Date(submission.submitted_at) > dueMoment(submission.due_date);
const dueOf = assignment => assignment.my_submission?.revision_due || assignment.due_date;
// The tiles change with the clock too: "Tomorrow", "Today", "The due date has passed".
const workSignature = rows => JSON.stringify([rows, today(), rows.map(row => isPast(dueOf(row)))]);
// What the two fields of a form say, as the server keeps it. A date that does not exist stays as typed, and the server refuses it.
function dueFrom(date, hour) {
  const moment = new Date(`${date}T${hour || LAST_HOUR}`);
  return isNaN(moment) ? date : `${moment.toISOString().slice(0, 16)}Z`;
}
const dueFields = due => (due ? {date: localDate(dueMoment(due)), hour: localHour(dueMoment(due))} : {date: '', hour: LAST_HOUR});

function openCreateAssignmentUI(force = null) {
  const panel = byId('assignment-studio');
  const open = force === null ? panel.classList.contains('hidden') : Boolean(force);
  panel.classList.toggle('hidden', !open);
  if (open) {
    if (!byId('new-assignment-date').value) byId('new-assignment-date').value = localDate(new Date(Date.now()+7*86400000));
    panel.scrollIntoView({behavior:'smooth',block:'start'});
    byId('new-assignment-title').focus({preventScroll:true});
  }
}

function updateAssignmentBriefName() {
  const file = byId('new-assignment-brief').files[0];
  byId('assignment-brief-name').textContent = file ? file.name : 'PDF, Word, ZIP or source file · up to 50 MB';
}

async function createCourseAssignment(event) {
  event.preventDefault();
  const title = byId('new-assignment-title').value.trim();
  const description = byId('new-assignment-description').value.trim();
  const rubric = byId('new-assignment-rubric').value.trim();
  const date = byId('new-assignment-date').value, dueDate = date && dueFrom(date, byId('new-assignment-hour').value);
  const file = byId('new-assignment-brief').files[0];
  const status = byId('assignment-create-feedback');
  if (!title || !dueDate || (!description && !file)) {
    status.textContent = 'Enter a title, due date, and either instructions or an assignment document.';
    return;
  }
  if (isPast(dueDate) && !await sure('This due date has passed, so every submission will be late. Publish anyway?', 'Publish assignment')) return;
  const body = new FormData();
  body.append('title',title);
  body.append('description',description);
  body.append('due_date',dueDate);
  body.append('rubric',rubric);
  if (file) body.append('file',file);
  const btn = byId('assignment-publish-button');
  btn.disabled = true;
  btn.textContent = 'Publishing…';
  status.textContent = 'Saving requirements and notifying students…';
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/assignments`,{method:'POST',form:body});
    byId('assignment-create-form').reset();
    updateAssignmentBriefName();
    status.textContent = '';
    openCreateAssignmentUI(false);
    await Promise.all([loadAssignmentsForCourse(),loadNotifications()]);
    showToast('✓ Assignment published. Students notified.');
  } catch(e) {status.textContent = e.message;}
  finally {btn.disabled=false;btn.textContent='Publish assignment';}
}

function openAssignmentView(assignmentId, title) {
  let shown;
  currentAssignmentId = assignmentId;
  mySubmission = null;
  hideAllSections();
  rememberPage({assignment: assignmentId, name: title, of: currentCourseId, title: currentCourseTitle, about: currentCourseDescription});
  byId('assignment-view-section').classList.remove('hidden');
  byId('assignment-view-title').textContent = title;
  const isStudent = currentUser.role === 'student';
  byId('student-assignment-tools').classList.toggle('hidden', !isStudent);
  byId('lecturer-assignment-tools').classList.toggle('hidden', isStudent);
  byId('assignment-lecturer-actions').classList.toggle('hidden', isStudent);
  currentAssignmentDetails = null;
  byId('assignment-original-due').classList.add('hidden');
  showFileNote(null);
  byId('assignment-instructions').textContent = 'Loading official assignment requirements…';
  byId('assignment-reference-link').classList.add('hidden');
  byId('assignment-reference-view').classList.add('hidden');
  byId('assignment-rubric-text').classList.add('hidden');
  if (isStudent) {
    byId('student-feedback-box').classList.add('hidden');
    byId('student-not-submitted').classList.add('hidden');
    byId('open-submit-popup').textContent = 'Submit assignment';
    shown = loadMyAssignmentSubmission();
  } else shown = loadAssignmentSubmissions();
  loadAssignmentDetails();
  loadAssignmentFeedbackForum();
  return shown;  // when the submission is on the page
}

// An open revision has its own date; the first one stays beside it with its own name.
function showDueDates() {
  const original = currentAssignmentDetails && currentAssignmentDetails.due_date;
  if (!original) return;
  const mine = mySubmission && mySubmission.assignmentId === currentAssignmentId ? mySubmission : null;
  const revision = (askedRevision(mine) || {}).due_date;
  byId('assignment-due').textContent = revision ? `Revision due: ${dueText(revision)}` : `Due: ${dueText(original)}`;
  byId('assignment-original-due').textContent = revision ? `Original due date · ${dueText(original)}` : '';
  byId('assignment-original-due').classList.toggle('hidden', !revision);
}

// Only the lecturer gets this note. It stands apart from the instructions, which are the lecturer's own words.
function showFileNote(reason) {
  const note = byId('assignment-file-note');
  note.classList.toggle('hidden', !reason);
  note.replaceChildren(...(reason ? [makeNode('strong', '', 'Visible only to you: the attached file could not be read automatically.'),
    makeNode('span', '', reason), makeNode('span', 'needs-ai', 'The AI still receives a PDF itself when possible. If the reviews look wrong, attach the file again as PDF or Word.')] : []));
}

async function loadAssignmentDetails() {
  const id = currentAssignmentId;
  try {
    const data = await api(`/api/assignments/${id}`);
    if (id !== currentAssignmentId) return;
    currentAssignmentDetails = data;
    byId('assignment-view-title').textContent = data.title;  // the lecturer may have changed it
    showPageTitle();
    updateSideNav();
    showDueDates();
    byId('assignment-instructions').textContent = readingOrder(data.description) || 'Instructions are included in the attached official brief.';
    const rubric = byId('assignment-rubric-text');
    rubric.classList.toggle('hidden',!data.rubric);
    rubric.textContent = data.rubric ? 'Evaluation rubric\n'+readingOrder(data.rubric) : '';
    const link = byId('assignment-reference-link');
    link.classList.toggle('hidden',!data.reference_name);
    if (data.reference_name) {
      link.textContent = '↓ Download · '+data.reference_name;
      link.href = `/api/assignments/${id}/reference`;
    }
    const view = byId('assignment-reference-view');
    view.classList.toggle('hidden', !data.reference_name || !data.reference_can_view);
    view.href = `/api/assignments/${id}/reference?view=true`;
    showFileNote(data.extraction_note);
  } catch(e) {if (id === currentAssignmentId && !currentAssignmentDetails) byId('assignment-instructions').textContent = e.message;}
}


let mySubmission = null;   // {assignmentId, ...my-submission}, also used by the submit dialog

// own: written by a person or by the AI
const el = (tag, className, text, own = false) => (own ? userText : makeNode)(tag, className, text);

function parseReview(raw) {
  try { return raw ? JSON.parse(raw) : null; } catch (e) { return {review: raw}; }
}

// Two columns, or nothing when the review has no lists.
function reviewLists(parsed, className) {
  const lists = [['What works well', parsed.strengths], ['What to improve', parsed.improvements]].filter(([, items]) => Array.isArray(items) && items.length);
  if (!lists.length) return [];
  const cols = el('div', className);
  lists.forEach(([title, items]) => {
    const col = el('div'), ul = el('ul', '', '', true);
    items.forEach(item => ul.appendChild(el('li', '', item)));
    col.append(el('h5', '', title), ul); cols.appendChild(col);
  });
  return [cols];
}

function reviewParts(parsed) {
  const parts = [reviewTitle('Feedback'), el('p', 'my-review-text', parsed.review || '', true)];
  parts.push(...reviewLists(parsed, 'my-review-cols'));
  if (Array.isArray(parsed.criteria) && parsed.criteria.length) {
    const table = el('table', 'my-criteria');
    table.innerHTML = '<thead><tr><th>Criterion</th><th>Score</th><th>Notes</th></tr></thead>';
    const body = el('tbody', '', '', true);
    parsed.criteria.forEach(c => {
      const tr = el('tr');
      [c.name, c.max_score ? `${c.score}/${c.max_score}` : c.score, c.notes].forEach(v => tr.appendChild(el('td', '', v ?? '')));
      body.appendChild(tr);
    });
    table.appendChild(body); parts.push(table);
  }
  return parts;
}

/* The names of the files as the server keeps them: "a.py", or "2 files: a.py, b.py". Each name keeps its own direction. */
function handedIn(names) {
  const [, several] = /^\d+ files: (.+)$/s.exec(names) || [];
  const own = name => `\u2068${name}\u2069`;
  return several ? `Submitted files: ${several.split(', ').map(own).join(', ')}` : `Submitted file: ${own(names)}`;
}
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
  return version.feedback ? [reviewTitle('Feedback from your lecturer'), el('p', 'my-review-text lecturer-words', version.feedback, true)] : [];
}

function displayMySubmission(data) {
  const box = byId('student-feedback-box');
  // Once submitted, the result comes first; the upload area becomes "Submit a new version".
  byId('student-not-submitted').classList.add('hidden');
  byId('open-submit-popup').textContent = data.revision ? 'Submit a revised version' : 'Submit a new version';
  if (currentAssignmentMeta && currentAssignmentMeta.id === currentAssignmentId) currentAssignmentMeta.submitted = true;
  const signature = JSON.stringify([currentAssignmentId, data, document.documentElement.lang]);  // the dates are written in the language of the page
  if (box.dataset.signature === signature && !box.classList.contains('hidden')) return;  // keeps opened sections open
  box.dataset.signature = signature;
  box.classList.remove('hidden');
  box.replaceChildren();
  const previous = data.previous;
  if (isLate(data)) box.append(el('p', 'late-note', 'Submitted after the due date'));

  if (!data.final_grade_approved) {
    // The AI grade is the lecturer's recommendation; the student sees a grade only after the lecturer approves it.
    const wait = el('div', 'my-waiting'), unreadable = data.ai_status === 'pending_content';
    wait.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9"/></svg>';
    const text = el('div');
    text.append(el('strong', '', unreadable ? 'Your file could not be read' : previous ? 'Your new version is waiting for your lecturer' : 'Waiting for your lecturer\'s grade'),
      el('p', '', unreadable ? (data.ai_error || 'Submit it as PDF, DOCX, ZIP, a picture or source files.')
        : previous ? 'Your approved grade below counts until your lecturer approves the new version.'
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

function openEditAssignment() {
  const d = currentAssignmentDetails;
  if (!d) return showToast('Assignment details are still loading. Try again in a moment.', true);
  byId('edit-assignment-title').value = d.title || '';
  const due = dueFields(d.due_date);
  byId('edit-assignment-date').value = due.date;
  byId('edit-assignment-hour').value = due.hour;
  byId('edit-assignment-description').value = d.description || '';
  byId('edit-assignment-rubric').value = d.rubric || '';
  byId('edit-assignment-file').value = '';
  byId('edit-assignment-remove-file').checked = false;
  byId('edit-assignment-current-file').textContent = d.reference_name
    ? `Current file: ${d.reference_name}. Choose a new file below to replace it.` : 'No file attached. You can add one below.';
  byId('edit-remove-file-row').classList.toggle('hidden', !d.reference_name);
  byId('edit-assignment-error').textContent = '';
  openDialog('edit-assignment-overlay', 'edit-assignment-title');
}

function closeEditAssignment() { closeDialog('edit-assignment-overlay'); }

async function saveEditedAssignment(event) {
  event.preventDefault();
  const error = byId('edit-assignment-error');
  const body = new FormData();
  body.append('title', byId('edit-assignment-title').value.trim());
  body.append('due_date', dueFrom(byId('edit-assignment-date').value, byId('edit-assignment-hour').value));
  body.append('description', byId('edit-assignment-description').value.trim());
  body.append('rubric', byId('edit-assignment-rubric').value.trim());
  body.append('remove_file', byId('edit-assignment-remove-file').checked);
  const file = byId('edit-assignment-file').files[0];
  if (file) {
    if (file.size > MAX_SUBMIT_BYTES) { error.textContent = 'The file is larger than 50 MB.'; return; }
    body.append('file', file);
  }
  const btn = byId('edit-assignment-save'); btn.disabled = true; btn.textContent = 'Saving…'; error.textContent = '';
  try {
    await api(`/api/assignments/${currentAssignmentId}`, {method: 'PATCH', form: body});
    closeEditAssignment();
    await loadAssignmentDetails();
    showToast('✓ Assignment updated. Students were notified.');
  } catch (e) { error.textContent = e.message; }
  finally { btn.disabled = false; btn.textContent = 'Save changes'; }
}

async function deleteCurrentAssignment() {
  const title = byId('assignment-view-title').textContent;
  if (!await sure(`Delete "${title}"?\n\nAll student submissions, AI reviews and grades for this assignment will be deleted too. This cannot be undone.`, 'Delete assignment', {danger: true})) return;
  try {
    const data = await api(`/api/assignments/${currentAssignmentId}`, {method: 'DELETE'});
    currentAssignmentId = null;
    goBackToCourse();
    showToast(`✓ Assignment deleted${data.deleted_submissions ? ` (with ${data.deleted_submissions} submission${data.deleted_submissions === 1 ? '' : 's'})` : ''}.`);
  } catch (e) { showToast(e.message, true); }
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
function openSubmitPopup(meta = null) {
  if (meta) currentAssignmentMeta = meta;
  if (!currentAssignmentMeta || currentAssignmentMeta.id !== (meta ? meta.id : currentAssignmentId))
    currentAssignmentMeta = {id: currentAssignmentId, title: byId('assignment-view-title').textContent,
                             due_date: currentAssignmentDetails && currentAssignmentDetails.due_date, submitted: !byId('student-feedback-box').classList.contains('hidden')};
  const m = currentAssignmentMeta;
  pendingFiles = []; renderPendingFiles();
  byId('submit-progress').classList.add('hidden');
  byId('submit-popup-title').textContent = m.title || 'Submit assignment';
  const mine = mySubmission && mySubmission.assignmentId === m.id ? mySubmission : null;
  const revision = askedRevision(mine);
  const due = (revision && revision.due_date) || m.due_date;
  byId('submit-popup-meta').textContent = (due ? `${revision && revision.due_date ? 'Revision due' : 'Due'} ${dueText(due)}. ` : '') + (due && isPast(due) ? 'The due date has passed, so your work will be marked as late. ' : '') + (serverFeatures.gemini
    ? 'Add your files. The AI reviews your work right after you submit.' : 'Add your files. Your lecturer reviews your work.');
  const keepsGrade = gradeStays(mine);
  byId('submit-replace-note').classList.toggle('hidden', !m.submitted);
  byId('submit-replace-note').textContent = keepsGrade
    ? 'Your approved grade stays until your lecturer approves the new version.'
    : 'Submitting again replaces your previous files, review and grade.';
  renderRevisionForm(m.id, revision);
  openDialog('submit-assignment-overlay', 'student-file-upload');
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

function submitProblem(text) { createProgress(byId('submit-progress')).fail(`✕ ${text}`); }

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
    x.onclick = () => { pendingFiles.splice(i, 1); renderPendingFiles(); };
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
    showToast(data.ai_status === 'pending_content' ? (data.ai_error || 'Your file could not be read. Submit it as PDF, DOCX, ZIP, a picture or source files.')
      : keepsGrade ? '✓ Submitted. Your last approved grade stays until your lecturer approves the new version.' : '✓ Submitted. Your grade appears after your lecturer approves it.', data.ai_status === 'pending_content');
  } catch (e) { showToast(e.message, true); }
  finally { btn.disabled = false; renderPendingFiles(); }
}

async function loadAssignmentFeedbackForum() {
  const id=currentAssignmentId;
  byId('feedback-forum-help').textContent = currentUser.role==='lecturer'
    ? 'Students see the AI feedback on a submission here, without names or grades, only after you approve its grade. What you write to a student stays private.'
    : "AI feedback on classmates' submissions, without names or grades. Each one appears after the lecturer approves its grade.";
  const list=byId('assignment-feedback-list');
  try {
    const items=await api(`/api/assignments/${id}/feedback`);
    if (id!==currentAssignmentId) return;
    list.replaceChildren();
    byId('shared-feedback').classList.toggle('needs-ai', !items.length);  // only AI feedback is shared
    if (!items.length) {list.replaceChildren(makeNode('div', 'course-empty', currentUser.role === 'lecturer' ? 'AI feedback will appear here after the AI reviews a submission.'
      : 'AI feedback will appear here after the lecturer approves the grade.'));return;}
    items.forEach(item=>{
      const node=document.createElement('div');node.className='feedback-item';
      const label=document.createElement('strong');label.textContent=item.approved?item.label:`${item.label} · Not shared yet`;
      const text=document.createElement('p');text.setAttribute('data-no-translate','');text.textContent=item.review;
      node.append(label,text);list.appendChild(node);
    });
  } catch(e){list.textContent=e.message;}
}

async function loadAssignmentSubmissions() {
  if (currentUser.role!=='lecturer') return;
  loadAssignmentProgress();
  // Do not redraw a card while the lecturer types in it.
  const typing=document.activeElement?.closest('.sub-grade, .revision-request') && document.activeElement.matches('input, textarea');
  if (typing && byId('lecturer-submissions-container').dataset.signature) return;
  const id=currentAssignmentId;
  const container=byId('lecturer-submissions-container');
  try {
    const [submissions,comparison]=await Promise.all([
      api(`/api/assignments/${id}/submissions`), api(`/api/assignments/${id}/comparison`)
    ]);
    if (id!==currentAssignmentId) return;
    const signature=JSON.stringify([id,submissions,comparison]);
    if (container.dataset.signature===signature) return;
    container.dataset.signature=signature;
    container.replaceChildren();
    const insights=document.createElement('div');insights.className='comparison-panel';
    const approvedCount=submissions.filter(x=>x.final_grade_approved).length;
    const stats=document.createElement('div');stats.className='cmp-stats';
    [[comparison.total_submissions,'Submissions'],[comparison.reviewed,'AI-reviewed'],[approvedCount,'Grades approved'],
     [comparison.average_recommended_grade??'—','Average AI grade']]
     .filter(([,label])=>serverFeatures.gemini||comparison.reviewed||!label.includes('AI')).forEach(([n,label])=>{
      const cell=document.createElement('div');const b=document.createElement('strong');b.textContent=n;
      const l=document.createElement('span');l.textContent=label;cell.append(b,l);stats.appendChild(cell);
    });
    insights.appendChild(stats);
    const pairs=(comparison.text_overlap_pairs||[]).slice(0,3);
    if (pairs.length) {
      const h=document.createElement('strong');h.className='cmp-sub';h.textContent='Most similar text';insights.appendChild(h);
      pairs.forEach(pair=>{
        const line=document.createElement('div');line.className='cmp-pair';
        const who=document.createElement('span');who.append(el('span','',pair.student_a),' / ',el('span','',pair.student_b));
        const pc=document.createElement('b');pc.textContent=`${pair.token_overlap_percent}%`;
        line.append(who,pc);insights.appendChild(line);
      });
    }
    const note=document.createElement('p');note.className='cmp-note';note.textContent=comparison.comparison_insights;
    insights.appendChild(note);
    const aiButton=document.createElement('button');
    aiButton.className='btn btn-quiet btn-sm';aiButton.type='button';
    aiButton.style.marginTop='12px';aiButton.textContent='✧ Generate AI comparative report';aiButton.classList.add('needs-ai');
    aiButton.onclick=()=>runAiComparison(aiButton);
    insights.appendChild(aiButton);
    if (comparison.ai_comparison_report) {
      const h=document.createElement('strong');h.className='cmp-sub';
      h.textContent=comparison.ai_comparison_fresh?'AI report':'Outdated AI report — regenerate after new submissions';
      const report=document.createElement('p');report.className='cmp-report';report.dir='auto';
      report.setAttribute('data-no-translate','');report.textContent=comparison.ai_comparison_report;
      insights.append(h,report);
    }
    if (pairs.length || comparison.ai_comparison_report) {  // who is behind each numbered label; only the lecturer gets this
      const list=el('ul','cmp-legend');
      comparison.participant_mapping.forEach(entry=>{
        const row=el('li');row.append(el('span','',`${entry.label}:`),' ',el('bdi','',entry.name,true));list.append(row);
      });
      insights.appendChild(list);
    }
    container.appendChild(insights);
    if (!submissions.length) {const e=document.createElement('div');e.className='course-empty';e.textContent='Submissions will appear here after students submit the assignment.';container.appendChild(e);return;}
    submissions.sort((a,b)=>a.final_grade_approved-b.final_grade_approved);  // the work that waits comes first
    submissions.forEach(sub=>{
      const card=document.createElement('div');
      const st=sub.final_grade_approved?'approved':sub.ai_status==='reviewed'?'review':'pending';
      card.className='student-submission-card '+st;
      const header=document.createElement('div');header.className='sub-head';
      const face=document.createElement('span');face.className='avatar';face.setAttribute('aria-hidden','true');face.textContent=initialsOf(sub.student_name);
      const who=document.createElement('div');who.className='sub-who';
      const name=document.createElement('strong');name.textContent=sub.student_name;name.title=sub.student_email;name.setAttribute('data-no-translate','');
      const download=document.createElement('a');download.href=`/api/submissions/${sub.id}/file`;
      download.append('↓ ',el('span','file-name',sub.file_url));download.lastChild.setAttribute('data-no-translate','');download.title=sub.file_url;download.target='_blank';download.rel='noopener';
      who.append(name,download);
      const chip=document.createElement('span');chip.className='sub-chip '+st;
      chip.textContent=sub.held?'✓ Grade saved, not published yet':st==='approved'?'✓ Grade approved':st==='review'?'Waiting for your approval':
        sub.ai_status==='review_failed'?'AI review failed':sub.ai_status==='pending_content'?'File unreadable':
        sub.ai_status==='pending_configuration'?'Waiting for your grade':'AI review pending';
      if (isLate(sub)) who.append(el('span','sub-late','Submitted late'));
      const score=document.createElement('div');score.className='sub-score';
      score.innerHTML=`<strong>${escapeHtml(sub.llm_grade??'—')}</strong><span>${st==='approved'?'Final grade':sub.llm_grade!=null&&sub.llm_review?'AI grade':'No grade yet'}</span>`;
      header.append(face,who,chip,score);card.append(header);
      const parsed=parseReview(sub.llm_review);
      const review=document.createElement('p');review.className=sub.ai_status==='pending_configuration'?'sub-review needs-ai':'sub-review';
      if (parsed) review.setAttribute('data-no-translate','');
      review.textContent=(parsed&&parsed.review)||sub.ai_error||'No AI review yet.';
      card.append(review);
      if (parsed && sub.ai_status==='review_failed' && sub.ai_error) card.append(el('p','cmp-note',sub.ai_error));
      if (sub.previous) card.append(versionsPanel(sub));
      if (parsed) card.append(...reviewLists(parsed,'sub-lists'));
      if (sub.ai_status!=='reviewed' && !sub.final_grade_approved) {
        const rerun=document.createElement('button');rerun.type='button';rerun.className='btn btn-quiet btn-sm';
        rerun.classList.add('needs-ai');rerun.textContent='↻ Re-run AI review';rerun.style.marginBottom='8px';
        rerun.onclick=()=>rerunSubmissionReview(sub.id,rerun);
        card.append(rerun);
      }
      const grade=document.createElement('div');grade.className='sub-grade';
      const label=document.createElement('label');label.textContent='Final grade';label.className='field-label';label.htmlFor=`grade-${sub.id}`;
      const input=document.createElement('input');input.type='number';input.min='0';input.max='100';input.className='field-control grade-input';input.id=`grade-${sub.id}`;input.value=sub.llm_grade??'';
      // One button for both cases: the box starts with the AI grade, and the number in it becomes the final grade.
      const approve=document.createElement('button');approve.type='button';approve.className=`btn ${sub.final_grade_approved?'btn-quiet':'btn-live'} btn-sm`;
      approve.textContent=sub.final_grade_approved?'Save changes':'Approve grade';
      const request=revisionRequest(sub,parsed,input);
      approve.onclick=()=>updateGrade(sub,input.value,request,approve);
      grade.append(label,input,approve);
      const due=currentAssignmentDetails&&currentAssignmentDetails.id===id&&currentAssignmentDetails.due_date;
      if (sub.held) grade.append(el('p','cmp-note grade-held',due?`The student sees the grade after the due date: ${dueText(due)}`:'The student sees the grade after the due date passes.'));
      card.append(request.node,grade);container.appendChild(card);
    });
  } catch(e) {container.textContent=e.message;}
}

// ---- Feedback, revision request and comparison of versions, lecturer only ----
const revisionDrafts = new Map();   // submission id -> what the lecturer typed; survives a redraw of the cards

function revisionRequest(sub, review, gradeInput) {
  const key = `${currentUser.email}/${sub.id}`;
  const feedback = sub.feedback || '';
  const saved = sub.revision ? {on: true, feedback, text: sub.revision.items.map(i => i.text).join('\n'), due: dueFields(sub.revision.due_date)}
    : {on: false, feedback, text: ((review && review.improvements) || []).slice(0, 3).map(i => i.replace(/\s+/g, ' ').slice(0, 300)).join('\n'), due: dueFields()};
  let draft = revisionDrafts.get(key) || saved;
  // After a resubmission the lecturer decides again; only the typed texts are kept.
  if (draft !== saved && draft.version !== sub.version) draft = {on: false, text: draft.text, due: dueFields(), feedback: draft.feedback};
  const wordsLabel = el('label', 'field-label', 'Feedback for the student (optional)'), words = el('textarea', 'field-control');
  words.rows = 3; words.dir = 'auto'; words.maxLength = 3000; words.id = `feedback-${sub.id}`; wordsLabel.htmlFor = words.id; words.value = draft.feedback;
  const node = el('div', 'revision-request'), toggle = el('label', 'revision-toggle'), box = el('input'), fields = el('div', 'revision-fields');
  box.type = 'checkbox'; box.checked = draft.on;
  toggle.append(box, el('span', '', 'Ask for a revision with this grade'));
  const itemsLabel = el('label', 'field-label', 'What to improve: one item per line, up to 5'), items = el('textarea', 'field-control');
  items.rows = 3; items.dir = 'auto'; items.id = `revision-items-${sub.id}`; itemsLabel.htmlFor = items.id; items.value = draft.text;
  const dueLabel = el('label', 'field-label', 'Revision due date (optional)'), due = el('input', 'field-control');
  due.type = 'date'; due.id = `revision-due-${sub.id}`; dueLabel.htmlFor = due.id; due.value = draft.due.date;
  const hourLabel = el('label', 'field-label', 'Hour'), hour = el('input', 'field-control'), when = el('div', 'due-fields');
  hour.type = 'time'; hour.id = `revision-hour-${sub.id}`; hourLabel.htmlFor = hour.id; hour.value = draft.due.hour;
  [[dueLabel, due], [hourLabel, hour]].forEach(pair => { const part = el('div'); part.append(...pair); when.append(part); });
  fields.append(itemsLabel, items, when);
  const show = () => fields.classList.toggle('hidden', !box.checked);
  if (draft.grade !== undefined) gradeInput.value = draft.grade;
  const remember = () => { revisionDrafts.set(key, {on: box.checked, feedback: words.value, text: items.value, due: {date: due.value, hour: hour.value}, grade: gradeInput.value, version: sub.version}); show(); };
  [box, words, items, due, hour, gradeInput].forEach(input => input.addEventListener('input', remember));
  show();
  node.append(wordsLabel, words, el('p', 'cmp-note', 'Only this student sees it, together with the grade.'), toggle, fields);
  return {node, feedback: () => words.value, focus: () => items.focus(), forget: () => revisionDrafts.delete(key),
    value: () => box.checked ? {items: items.value.split('\n').map(x => x.trim()).filter(Boolean), due_date: due.value ? dueFrom(due.value, hour.value) : null} : null};
}

function versionsPanel(sub) {
  const panel = el('details', 'versions'), old = sub.previous;
  panel.append(el('summary', '', `Compare with the previous version · Grade: ${old.grade}`));
  const answer = el('div', 'versions-answer');
  if (old.revision) answer.append(el('h5', '', 'Revision checklist, as the student marked it'), answeredChecklist(old.revision));
  if (old.feedback) answer.append(el('h5', '', 'Your feedback'), el('p', 'revision-note', old.feedback, true));
  const link = el('a', 'file-link'); link.append('↓ ', el('span', 'file-name', old.file_url)); link.href = `/api/submissions/${sub.id}/previous-file`;
  link.target = '_blank'; link.rel = 'noopener'; answer.append(link);
  const body = el('div', 'versions-body');
  panel.append(answer, body);
  panel.open = openVersions.has(sub.id);
  const load = async () => {
    panel.open ? openVersions.add(sub.id) : openVersions.delete(sub.id);
    if (!panel.open || body.childElementCount) return;
    body.replaceChildren(el('p', 'cmp-note', 'Loading…'));
    try {
      const data = await api(`/api/submissions/${sub.id}/compare`);
      const cols = el('div', 'versions-cols');
      [['Previous version', data.old], ['New version', data.new]].forEach(([title, version]) => {
        const col = el('div'), review = parseReview(version.review);
        col.append(el('h5', '', title), el('p', 'versions-grade', version.grade != null ? `Grade: ${version.grade}` : 'No grade yet'));
        col.append(review ? el('p', 'sub-review', review.review || '', true) : el('p', 'cmp-note', 'No AI review of this version.'));
        cols.appendChild(col);
      });
      body.replaceChildren(cols, el('h5', '', 'Changes in the text'));
      if (!data.diff) return body.append(el('p', 'cmp-note', 'No text to compare. Open both files.'));
      if (!data.diff.lines.length) return body.append(el('p', 'cmp-note', 'The text did not change.'));
      const diff = el('div', 'versions-diff', '', true); diff.dir = 'ltr'; diff.tabIndex = 0;
      diff.setAttribute('role', 'region'); diff.setAttribute('aria-label', SC_I18N.t('Changes in the text'));
      data.diff.lines.forEach(([sign, line]) => {
        const row = el('div', {'+': 'added', '-': 'removed', gap: 'gap'}[sign] || '');
        const text = el('span', '', sign === 'gap' ? '…' : line || ' '); text.dir = 'auto';
        row.append(el('b', '', sign === 'gap' ? ' ' : sign), text); diff.appendChild(row);
      });
      body.append(diff);
      if (data.diff.truncated) body.append(el('p', 'cmp-note', 'Long text: only part of the changes is shown. Open both files to see everything.'));
    } catch (error) { body.replaceChildren(el('p', 'cmp-note', error.message)); }
  };
  panel.addEventListener('toggle', load);
  return panel;
}
const openVersions = new Set();   // submission ids whose comparison is open, so a redraw keeps them open

async function rerunSubmissionReview(submissionId, button) {
  button.disabled=true;
  const holder=document.createElement('div');button.after(holder);
  const {ok,data}=await requestWithProgress({url:`/api/submissions/${submissionId}/rerun-review`,
    holder, expectedSeconds:25, aiLabel:'Gemini is reviewing', doneLabel:'Review finished'});
  if (!ok) { showToast(data.detail,true); button.disabled=false; return; }
  showToast(data.ai_status==='reviewed'?'✓ AI review completed':(data.ai_error||'Review still pending'),data.ai_status!=='reviewed');
  setTimeout(async()=>{byId('lecturer-submissions-container').dataset.signature='';await loadAssignmentSubmissions();},900);
}

async function runAiComparison(button) {
  button.disabled=true;button.textContent='Comparing submissions with Gemini…';
  try {
    await api(`/api/assignments/${currentAssignmentId}/comparison`,{method:'POST'});
    byId('lecturer-submissions-container').dataset.signature='';
    await loadAssignmentSubmissions();
    showToast('✓ AI comparison generated for the lecturer');
  }catch(e){showToast(e.message,true);}
  finally{button.disabled=false;button.textContent='✧ Generate AI comparative report';}
}

async function updateGrade(submission,grade,request,button) {
  if (!/^\d{1,3}$/.test(String(grade)) || Number(grade)>100) return showToast('Enter a valid grade between 0 and 100.',true);
  const revision=request.value();
  if (revision && (!revision.items.length || revision.items.length>5 || revision.items.some(item=>item.length>300))) {
    request.focus();
    return showToast(revision.items.length ? 'Write 1 to 5 items, one per line, up to 300 characters each.' : 'Write at least one item to improve.',true);
  }
  button.disabled=true;
  try {
    // version: the server refuses if the student resubmitted since this card was drawn.
    const {held}=await api(`/api/submissions/${submission.id}/grade`,{method:'POST',json:{grade:Number(grade),approved:true,version:submission.version,revision,feedback:request.feedback()}});
    request.forget();
    byId('lecturer-submissions-container').dataset.signature='';
    await loadAssignmentSubmissions();
    showToast(held?'✓ Saved. The student sees it after the due date passes.':revision?'✓ Grade approved and revision requested. Student notified.':'✓ Grade approved. Student notified.');
  }catch(e){
    showToast(e.message,true);
    if (e.code==='CHANGED') { byId('lecturer-submissions-container').dataset.signature=''; loadAssignmentSubmissions(); }
  } finally { button.disabled=false; }
}

async function verifyCurrentAssignmentExists() {
  const id = currentAssignmentId;
  if (!currentUser || !id) return true;
  try {
    await api(`/api/assignments/${id}`);
  } catch (error) {
    if (error.status === 404 && id === currentAssignmentId) { leaveDeletedItem('This assignment was deleted by the lecturer.'); return false; }
  }
  return true;
}
