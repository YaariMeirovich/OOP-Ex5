/* The desk of the lecturer for one assignment: the submissions, the grades, revisions and comparisons. The assignment itself is in homework.js. */
async function loadAssignmentSubmissions() {
  if (currentUser.role!=='lecturer') return;
  loadAssignmentProgress();
  // Do not redraw a card while the lecturer types in it.
  const typing=document.activeElement?.closest('.sub-grade, .revision-request') && document.activeElement.matches('input, textarea');
  if (typing && byId('lecturer-submissions-container').dataset.signature) return;
  const id=currentAssignmentId;
  const container=byId('lecturer-submissions-container');
  if (container.dataset.assignment!==String(id)) { container.dataset.assignment=id; delete container.dataset.signature; container.replaceChildren(); }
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
    const stats=document.createElement('div');stats.className='cmp-stats';
    if (comparison.reviewed) [[comparison.reviewed,'AI-reviewed'],[comparison.average_recommended_grade??'—','Average AI grade']].forEach(([n,label])=>{
      const cell=document.createElement('div');const b=document.createElement('strong');b.textContent=n;
      const l=document.createElement('span');l.textContent=label;cell.append(b,l);stats.appendChild(cell);
    });
    if (stats.childElementCount) insights.appendChild(stats);
    const nameOf=Object.fromEntries(comparison.participant_mapping.map(entry=>[entry.label,entry.name]));
    const pairs=(comparison.text_overlap_pairs||[]).slice(0,3);
    if (pairs.length) {
      const h=document.createElement('strong');h.className='cmp-sub';h.textContent='Most similar text';insights.appendChild(h);
      pairs.forEach(pair=>{
        const line=document.createElement('div');line.className='cmp-pair';
        const who=document.createElement('span');who.append(el('bdi','',nameOf[pair.student_a],true),' · ',el('bdi','',nameOf[pair.student_b],true));
        const pc=document.createElement('b');pc.textContent=`${pair.token_overlap_percent}%`;
        line.append(who,pc);insights.appendChild(line);
      });
      insights.appendChild(el('p','cmp-note',comparison.comparison_insights));
    }
    const aiButton=document.createElement('button');
    aiButton.className='btn btn-quiet btn-sm';aiButton.type='button';
    aiButton.style.marginTop='12px';aiButton.textContent='✧ Generate AI comparative report';aiButton.classList.add('needs-ai');
    aiButton.onclick=()=>runAiComparison(aiButton);
    insights.appendChild(aiButton);
    if (comparison.ai_comparison_report) {
      const h=document.createElement('strong');h.className='cmp-sub';
      h.textContent=comparison.ai_comparison_fresh?'AI report':'Outdated AI report — regenerate after new submissions';
      const report=aiText('cmp-report',comparison.ai_comparison_report);
      insights.append(h,report);
    }
    if (comparison.ai_comparison_report) {  // who is behind each numbered label; only the lecturer gets this
      const list=el('ul','cmp-legend');
      comparison.participant_mapping.forEach(entry=>{
        const row=el('li');row.append(el('span','',`${entry.label}:`),' ',el('bdi','',entry.name,true));list.append(row);
      });
      insights.appendChild(list);
    }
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
      download.append('↓ ',el('span','file-name',fileNames(sub.file_url)));download.lastChild.setAttribute('data-no-translate','');download.title=sub.file_url;download.target='_blank';download.rel='noopener';
      who.append(name,download);
      const chip=document.createElement('span');chip.className='sub-chip '+st;
      chip.textContent=sub.held?'✓ Grade saved, not published yet':st==='approved'?'✓ Grade approved':st==='review'?'Waiting for your approval':
        sub.ai_status==='review_failed'?'AI review failed':sub.ai_status==='pending_content'?'File unreadable':
        sub.ai_status==='pending_configuration'?'Waiting for your grade':'AI review pending';
      if (isLate(sub)) who.append(el('span','sub-late','Submitted late'));
      if (sub.imported) who.append(el('span','sub-imported','From the Excel file'));
      const score=document.createElement('div');score.className='sub-score';
      score.innerHTML=`<strong>${escapeHtml(sub.llm_grade??'—')}</strong><span>${st==='approved'?'Final grade':sub.llm_grade!=null&&sub.llm_review?'AI grade':'No grade yet'}</span>`;
      header.append(face,who,chip,score);card.append(header);
      const parsed=parseReview(sub.llm_review);
      const review=parsed?.review?aiText('sub-review',parsed.review)
        :el('p',sub.ai_status==='pending_configuration'&&!parsed?'sub-review needs-ai':'sub-review',sub.ai_error||'No AI review yet.');
      card.append(review);
      if (parsed && sub.ai_status==='review_failed' && sub.ai_error) card.append(el('p','cmp-note',sub.ai_error));
      if (sub.previous) card.append(versionsPanel(sub));
      if (parsed) card.append(...reviewLists(parsed,'sub-lists'),...criteriaTable(parsed,true),...reviewDoubts(parsed));
      if (!sub.final_grade_approved) {  // also after a review: the assignment or its rubric may have changed
        const rerun=document.createElement('button');rerun.type='button';rerun.className='btn btn-quiet btn-sm';
        const waits=sub.ai_status==='pending';
        rerun.classList.add('needs-ai');rerun.textContent=waits?'Gemini is reviewing':'↻ Re-run AI review';rerun.disabled=waits;rerun.style.marginBottom='8px';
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
    container.appendChild(insights);
  } catch(e) {  // the cards that are here stay during a short network problem
    if (id===currentAssignmentId && !container.childElementCount) container.replaceChildren(makeNode('div','course-empty',e.message));
  }
}

// ---- Feedback, revision request and comparison of versions, lecturer only ----
// Person and submission -> what the lecturer typed. It survives a redraw of the cards and a reload of the page.
const revisionDrafts = {
  get: key => keptWords(WORK_DRAFTS[1])[key],
  set: (key, words) => keepWords(WORK_DRAFTS[1], key, words)
};

function revisionRequest(sub, review, gradeInput) {
  const key = `${currentUser.email}/${sub.id}`;
  const feedback = sub.feedback || '';
  const saved = sub.revision ? {on: true, feedback, text: sub.revision.items.map(i => i.text).join('\n'), due: dueFields(sub.revision.due_date)}
    : {on: false, feedback, text: ((review && review.improvements) || []).slice(0, 3).map(i => i.replace(/```[^]*?(?:```|$)/g, ' ').replace(/^\s*[-*•]\s+/, '').replace(/\s+/g, ' ').trim().slice(0, 300)).join('\n'), due: dueFields()};
  let draft = revisionDrafts.get(key) || saved;
  // After a resubmission the lecturer decides again; only the typed texts are kept. A new review of the AI changes nothing that was typed.
  if (draft !== saved && draft.sent !== sub.submitted_at) draft = {on: false, text: draft.text, due: dueFields(), feedback: draft.feedback};
  const offered = gradeInput.value;
  const wordsLabel = el('label', 'field-label', 'Feedback for the student (optional)'), words = el('textarea', 'field-control');
  words.rows = 3; words.dir = 'auto'; words.maxLength = 3000; words.id = `feedback-${sub.id}`; wordsLabel.htmlFor = words.id; words.value = draft.feedback;
  const node = el('div', 'revision-request'), toggle = el('label', 'revision-toggle'), box = el('input'), fields = el('div', 'revision-fields');
  box.type = 'checkbox'; box.checked = draft.on;
  toggle.append(box, el('span', '', 'Ask for a revision with this grade'));
  const itemsLabel = el('label', 'field-label', 'What to improve: one item per line, up to 5'), items = el('textarea', 'field-control');
  items.rows = 3; items.dir = 'auto'; items.id = `revision-items-${sub.id}`; itemsLabel.htmlFor = items.id; items.value = draft.text ?? saved.text;
  const dueLabel = el('label', 'field-label', 'Revision due date (optional)'), due = el('input', 'field-control');
  due.type = 'date'; due.id = `revision-due-${sub.id}`; dueLabel.htmlFor = due.id; due.value = draft.due.date;
  const hourLabel = el('label', 'field-label', 'Hour'), hour = el('input', 'field-control'), when = el('div', 'due-fields');
  hour.type = 'time'; hour.id = `revision-hour-${sub.id}`; hourLabel.htmlFor = hour.id; hour.value = draft.due.hour;
  [[dueLabel, due], [hourLabel, hour]].forEach(pair => { const part = el('div'); part.append(...pair); when.append(part); });
  fields.append(itemsLabel, items, when);
  const show = () => fields.classList.toggle('hidden', !box.checked);
  if (draft.grade !== undefined) gradeInput.value = draft.grade;
  const remember = () => { revisionDrafts.set(key, {on: box.checked, feedback: words.value, text: items.value === saved.text ? undefined : items.value,
    due: {date: due.value, hour: hour.value}, grade: gradeInput.value === offered ? undefined : gradeInput.value, sent: sub.submitted_at}); show(); };
  [box, words, items, due, hour, gradeInput].forEach(input => input.addEventListener('input', remember));
  show();
  node.append(wordsLabel, words, el('p', 'cmp-note', 'Only this student sees it, together with the grade.'), toggle, fields);
  return {node, feedback: () => words.value, focus: () => items.focus(), forget: () => revisionDrafts.set(key, null),
    value: () => box.checked ? {items: items.value.split('\n').map(x => x.trim()).filter(Boolean), due_date: due.value ? dueFrom(due.value, hour.value) : null} : null};
}

function versionsPanel(sub) {
  const panel = el('details', 'versions'), old = sub.previous;
  panel.append(el('summary', '', `Compare with the previous version · Grade: ${old.grade}`));
  const answer = el('div', 'versions-answer');
  if (old.revision) answer.append(el('h5', '', 'Revision checklist, as the student marked it'), answeredChecklist(old.revision));
  if (old.feedback) answer.append(el('h5', '', 'Your feedback'), saidText('p', 'revision-note', old.feedback));
  const link = el('a', 'file-link'); link.append('↓ ', el('span', 'file-name', fileNames(old.file_url), true)); link.href = `/api/submissions/${sub.id}/previous-file`;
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
        col.append(review ? aiText('sub-review', review.review || '') : el('p', 'cmp-note', 'No AI review of this version.'));
        cols.appendChild(col);
      });
      body.replaceChildren(cols, el('h5', '', 'Changes in the text'));
      if (!data.diff) return body.append(el('p', 'cmp-note', 'No text to compare. Open both files.'));
      if (!data.diff.lines.length) return body.append(el('p', 'cmp-note', 'The text did not change.'));
      const diff = el('div', 'versions-diff', '', true); diff.dir = 'ltr'; diff.tabIndex = 0;
      diff.setAttribute('role', 'region'); diff.setAttribute('aria-label', SC_I18N.t('Changes in the text'));
      data.diff.lines.forEach(([sign, line]) => {
        const row = el('div', {'+': 'added', '-': 'removed', gap: 'gap'}[sign] || '');
        const text = el('span', '', sign === 'gap' ? '…' : /^[^A-Za-z\u0590-\u05FF]*[\u0590-\u05FF]/.test(line) ? holdFormulas(line) : line || ' '); text.dir = 'auto';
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
    holder, expectedSeconds:70, aiLabel:'Gemini is reviewing', doneLabel:'Review finished'});
  if (!ok) { showToast(data.detail,true); button.disabled=false; return; }
  showToast(data.ai_status==='reviewed'?'✓ AI review completed':(data.ai_error||'The review takes longer than usual. It will appear here by itself'),!['reviewed','pending'].includes(data.ai_status));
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
  if (!/^\d{1,3}$/.test(String(grade)) || Number(grade)>100) return showToast('Enter a whole number between 0 and 100.',true);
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
    showToast(currentAssignmentDetails?.trial?'✓ Grade approved':held?'✓ Saved. The student sees it after the due date passes.':revision?'✓ Grade approved and revision requested. Student notified.':'✓ Grade approved. Student notified.');
  }catch(e){
    showToast(e.message,true);
    if (e.code==='CHANGED') { byId('lecturer-submissions-container').dataset.signature=''; loadAssignmentSubmissions(); }
  } finally { button.disabled=false; }
}
