/* Assignments: the lists, one assignment with its due date, and its form for the lecturer. The student's work is in submission.js. */
let currentAssignmentDetails = null;
/* One assignment in a list: its name, until when, and where it stands. A student sees their own state, and the lecturer
   sees how many submitted. On the home page the name of the course is there too. */
function assignmentTile(assignment, {inCourse = true} = {}) {
  const tile = makeNode('button', 'course-assignment-tile'), words = makeNode('span', 'tile-words'), mine = assignment.my_submission;
  tile.type = 'button';
  words.append(userText('strong', 'course-assignment-title', assignment.title));
  if (!inCourse) words.append(userText('small', 'tile-course', assignment.course_title));
  const due = dueOf(assignment), when = dueText(due), asked = mine?.revision && !mine.revision_due;
  words.append(makeNode('small', 'course-assignment-due', mine?.revision_due ? `Revision due: ${when}` : `${asked ? 'Original due date' : 'Due'}: ${when}`));
  if (needsWork(assignment) && !asked) words.append(...timeLeft(due));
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
const isLate = submission => !submission.imported && Boolean(submission.due_date) && new Date(submission.submitted_at) > dueMoment(submission.due_date);
const dueOf = assignment => assignment.my_submission?.revision_due || assignment.due_date;
// The tiles change with the clock too: "Tomorrow", "Today", "The due date has passed".
const workSignature = rows => JSON.stringify([rows, today(), rows.map(row => isPast(dueOf(row)))]);
// What the two fields of a form say, as the server keeps it. A date that does not exist stays as typed, and the server refuses it.
function dueFrom(date, hour) {
  const moment = new Date(`${date}T${hour || LAST_HOUR}`);
  return isNaN(moment) ? date : `${moment.toISOString().slice(0, 16)}Z`;
}
const dueFields = due => (due ? {date: localDate(dueMoment(due)), hour: localHour(dueMoment(due))} : {date: '', hour: LAST_HOUR});

/* Words that were typed and not sent survive a reload of the page. They stay in this tab only, until they are sent or
   somebody signs out. The keys hold the email, so nobody sees the words of the person before. */
const WORK_DRAFTS = ['smartclass-new-assignment', 'smartclass-grading', 'smartclass-edit-assignment', 'smartclass-course-page', 'smartclass-replies'];
const keptWords = name => { try { return JSON.parse(sessionStorage.getItem(name)) || {}; } catch (e) { return {}; } };
function keepWords(name, key, words) {
  const all = keptWords(name);
  if (words) all[key] = words; else delete all[key];
  try { sessionStorage.setItem(name, JSON.stringify(all)); } catch (e) {}
}

// The form of a new assignment is one for all the courses, and what was typed in it belongs to one course.
const newAssignmentForm = byId('assignment-create-form');
const newAssignmentFields = () => [...newAssignmentForm.querySelectorAll('input:not([type=file]), textarea')];
const newAssignmentKey = () => `${currentUser.email}:${currentCourseId}`;
function keepNewAssignment() {
  const words = Object.fromEntries(newAssignmentFields().map(field => [field.id, field.value]));
  const written = newAssignmentFields().some(field => !['date', 'time'].includes(field.type) && field.value.trim());
  keepWords(WORK_DRAFTS[0], newAssignmentKey(), written && {words, open: !byId('assignment-studio').classList.contains('hidden')});
}
function returnNewAssignment() {
  const key = newAssignmentKey(), kept = keptWords(WORK_DRAFTS[0])[key];
  if (newAssignmentForm.dataset.of !== key) {
    newAssignmentForm.dataset.of = key;
    newAssignmentForm.reset();
    updateAssignmentBriefName();
    byId('assignment-create-feedback').textContent = '';
    if (kept) newAssignmentFields().forEach(field => { field.value = kept.words[field.id] ?? field.value; });
  }
  byId('assignment-studio').classList.toggle('hidden', currentUser.role !== 'lecturer' || !kept?.open);
}
newAssignmentForm?.addEventListener('input', keepNewAssignment);

function openCreateAssignmentUI(force = null) {
  const panel = byId('assignment-studio');
  const open = force === null ? panel.classList.contains('hidden') : Boolean(force);
  panel.classList.toggle('hidden', !open);
  if (open) {
    if (!byId('new-assignment-date').value) byId('new-assignment-date').value = localDate(new Date(Date.now()+7*86400000));
    panel.scrollIntoView({behavior:'smooth',block:'start'});
    byId('new-assignment-title').focus({preventScroll:true});
  }
  keepNewAssignment();
}

function updateAssignmentBriefName() {
  const file = byId('new-assignment-brief').files[0];
  byId('assignment-brief-name').textContent = file ? file.name : 'PDF, Word, ZIP or source file · up to 50 MB';
}
function updateEditedFileName() {
  const file = byId('edit-assignment-file').files[0];
  byId('edit-assignment-file-name').textContent = file ? file.name : 'PDF, Word, ZIP or source file · up to 50 MB';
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
  const btn = byId('assignment-publish-button'), key = newAssignmentKey();
  btn.disabled = true;
  btn.textContent = 'Publishing…';
  status.textContent = 'Saving requirements and notifying students…';
  try {
    await api(`/api/courses/${encodeURIComponent(currentCourseId)}/assignments`,{method:'POST',form:body});
    keepWords(WORK_DRAFTS[0], key, null);
    if (newAssignmentForm.dataset.of === key) {  // not the words of a course that was opened meanwhile
      newAssignmentForm.reset();
      updateAssignmentBriefName();
      status.textContent = '';
      openCreateAssignmentUI(false);
      focusIfLost(byId('btn-create-assignment'));
    }
    await Promise.all([loadAssignmentsForCourse(),loadNotifications()]);
    showToast(trialCourse ? '✓ Assignment published' : '✓ Assignment published. Students notified.');
  } catch(e) {status.textContent = e.message;}
  finally {btn.disabled=false;btn.textContent='Publish assignment';}
}

function openAssignmentView(assignmentId, title) {
  let shown;
  currentAssignmentId = assignmentId;
  mySubmission = null;
  hideAllSections();
  if (!tabOfCourse.has(currentCourseId)) tabOfCourse.set(currentCourseId, 'work');  // after a reload too, the way back leads to the assignments
  rememberPage({assignment: assignmentId, name: title, of: currentCourseId, title: currentCourseTitle, about: currentCourseDescription});
  byId('assignment-view-section').classList.remove('hidden');
  byId('assignment-view-title').textContent = readingOrder(title);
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
  } else { shown = loadAssignmentSubmissions(); byId('import-result').classList.add('hidden'); loadImport(); }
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
    byId('assignment-view-title').textContent = readingOrder(data.title);  // the lecturer may have changed it
    withLongWords(byId('assignment-view-title'));
    showPageTitle();
    updateSideNav();
    showDueDates();
    const said = data.description ? saidText('div', '', data.description).childNodes : ['Instructions are included in the attached official brief.'];
    byId('assignment-instructions').replaceChildren(...said);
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
  } catch(e) {
    if (id !== currentAssignmentId) return;
    if (e.status === 404) leaveDeletedItem('This assignment was deleted by the lecturer.');  // for example Back, after it was deleted
    else if (!currentAssignmentDetails) byId('assignment-instructions').textContent = e.message;
  }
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
  updateEditedFileName();
  byId('edit-assignment-remove-file').checked = false;
  byId('edit-assignment-current-file').textContent = d.reference_name
    ? `Current file: ${d.reference_name}. Choose a new file below to replace it.` : 'No file attached. You can add one below.';
  byId('edit-remove-file-row').classList.toggle('hidden', !d.reference_name);
  byId('edit-assignment-error').textContent = '';
  byId('edit-assignment-tells').classList.toggle('hidden', d.trial);
  editedFrom = editedWords(); editedVersion = d.version;
  const kept = keptWords(WORK_DRAFTS[2])[editKey()];  // the page was loaded again in the middle
  if (kept?.version === d.version) Object.entries(kept.words).forEach(([id, value]) => { byId(id).value = value; });
  openDialog('edit-assignment-overlay', 'edit-assignment-title');
}

let editedFrom = '', editedVersion = '';
const editKey = () => `${currentUser.email}:${currentAssignmentId}`;
const EDIT_FIELDS = ['edit-assignment-title', 'edit-assignment-date', 'edit-assignment-hour', 'edit-assignment-description', 'edit-assignment-rubric'];
byId('edit-assignment-form').addEventListener('input', () => keepWords(WORK_DRAFTS[2], editKey(),
  {version: editedVersion, words: Object.fromEntries(EDIT_FIELDS.map(id => [id, byId(id).value]))}));
const editedWords = () => JSON.stringify([...byId('edit-assignment-form').elements].map(field => (field.type === 'checkbox' ? field.checked : field.value)));
async function closeEditAssignment() {
  const changed = currentUser && !byId('edit-assignment-overlay').classList.contains('hidden') && editedWords() !== editedFrom;
  if (changed && !await sure('Close without saving? The changes in this assignment will be lost.', 'Close without saving', {danger: true})) return;
  if (changed) keepWords(WORK_DRAFTS[2], editKey(), null);
  closeDialog('edit-assignment-overlay');
}

async function saveEditedAssignment(event) {
  event.preventDefault();
  const error = byId('edit-assignment-error');
  const body = new FormData();
  body.append('title', byId('edit-assignment-title').value.trim());
  body.append('due_date', dueFrom(byId('edit-assignment-date').value, byId('edit-assignment-hour').value));
  body.append('description', byId('edit-assignment-description').value.trim());
  body.append('rubric', byId('edit-assignment-rubric').value.trim());
  body.append('seen', editedVersion);
  body.append('remove_file', byId('edit-assignment-remove-file').checked);
  const file = byId('edit-assignment-file').files[0];
  if (file) {
    if (file.size > MAX_SUBMIT_BYTES) { error.textContent = 'The file is larger than 50 MB.'; return; }
    body.append('file', file);
  }
  const btn = byId('edit-assignment-save'), id = currentAssignmentId, trial = currentAssignmentDetails?.trial; btn.disabled = true; btn.textContent = 'Saving…'; error.textContent = '';
  try {
    const {changed} = await api(`/api/assignments/${id}`, {method: 'PATCH', form: body});
    keepWords(WORK_DRAFTS[2], editKey(), null);
    closeDialog('edit-assignment-overlay');
    await loadAssignmentDetails();
    showToast(trial || !changed ? '✓ Assignment updated' : '✓ Assignment updated. Students were notified.');
  } catch (e) {
    if (e.code === 'CHANGED') {  // Save again replaces the other change knowingly, and Edit shows it
      await loadAssignmentDetails();
      if (id === currentAssignmentId) editedVersion = currentAssignmentDetails?.version ?? editedVersion;
    }
    error.textContent = e.message;
  } finally { btn.disabled = false; btn.textContent = 'Save changes'; }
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

async function loadAssignmentFeedbackForum() {
  const id=currentAssignmentId;
  byId('feedback-forum-help').textContent = currentUser.role==='lecturer'
    ? 'Students see the AI feedback on a submission here, without names or grades, only after you approve its grade. What you write to a student stays private.'
    : "AI feedback on classmates' submissions, without names or grades. Each one appears after the lecturer approves its grade.";
  const list=byId('assignment-feedback-list');
  if (list.dataset.assignment!==String(id)) { list.dataset.assignment=id; list.replaceChildren(); }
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
      node.append(label,aiText('',item.review));list.appendChild(node);
    });
  } catch(e) {if (id===currentAssignmentId && !list.childElementCount) list.replaceChildren(makeNode('div','course-empty',e.message));}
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
