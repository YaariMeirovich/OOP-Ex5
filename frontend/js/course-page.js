/* The page of the course. The lecturer adds a syllabus, reads the page that was made from it, corrects a part and publishes.
   Students see only a published page. */
(function () {
  const box = byId('course-page'), body = makeNode('div', 'cp');
  const heading = makeNode('h2', '', 'Course page'), top = makeNode('div', 'panel-top'), tools = makeNode('div', 'cp-tools');
  heading.id = 'course-page-heading';
  top.append(heading, tools);
  box.append(top, body);
  let page = null, course = null, uploading = false, editing = null;
  const busy = new Set();  // the courses whose page is being made or saved now: a syllabus takes a minute, and another course can be opened meanwhile
  const staff = () => currentUser?.role === 'lecturer';
  const path = (rest = '') => `/api/courses/${encodeURIComponent(course)}/page${rest}`;

  const draftKey = () => `${currentUser.email}:${course}`;

  async function load() {
    if (!currentCourseId) return;
    if (course !== currentCourseId) { course = currentCourseId; page = null; editing = null; uploading = false; body.replaceChildren(); tools.replaceChildren(); }
    const wanted = course;
    try {
      const fresh = await api(path());
      if (wanted !== currentCourseId || (page && busy.has(wanted))) return;
      if (editing !== null) return;  // never under somebody who writes: the form belongs to the page that is on the screen
      const changed = JSON.stringify(fresh) !== JSON.stringify(page), kept = staff() && keptWords(WORK_DRAFTS[3])[draftKey()];
      page = fresh;
      if (!changed) return;
      const at = kept ? page.sections.findIndex(section => JSON.stringify(section) === kept.was) : -1;  // the page was loaded again in the middle
      if (at >= 0) editing = at;
      draw();
      if (at >= 0) ['input', 'textarea'].forEach((tag, number) => { body.querySelector(`.cp-edit ${tag}`).value = kept.words[number]; });
    } catch (error) { if (!page && wanted === currentCourseId) body.replaceChildren(makeNode('p', 'course-empty', 'Could not load the course page.')); }
  }

  // One part is edited at a time. What was typed in it is never thrown away by opening something else.
  function free() {
    const form = body.querySelector('.cp-edit'), changed = form && [...form.querySelectorAll('input, textarea')].find(field => field.value !== field.defaultValue);
    if (!changed) return true;
    showToast('Save or cancel the part that you are editing first.', true);
    changed.focus();
    return false;
  }
  function draw() {
    const ready = page.sections.length > 0;
    tools.replaceChildren();
    if (ready && page.file_name) {
      const file = makeNode('a', 'btn btn-quiet btn-sm', '↓ Syllabus');
      Object.assign(file, {href: path('/syllabus'), download: ''});
      tools.append(file);
    }
    if (staff() && ready) tools.append(makeButton('btn btn-quiet btn-sm', 'Replace the syllabus', () => { if (free()) { uploading = !uploading; editing = null; draw(); } }));
    const parts = [];
    if (staff() && (!ready || uploading)) parts.push(uploadForm(ready));
    if (staff() && ready && !uploading) parts.push(state());
    if (ready && !uploading) parts.push(...page.sections.map((section, index) => (editing === index ? editForm(section, index) : sectionNode(section, index))));
    if (!staff() && !ready) parts.push(makeNode('p', 'course-empty', 'The course page will appear here after the lecturer publishes it.'));
    body.replaceChildren(...parts);
  }

  async function work(node, call, done) {
    const wanted = course;
    if (busy.has(wanted)) return showToast('Still working on this page. It will appear here by itself.', true);
    busy.add(wanted);
    node.querySelectorAll('button').forEach(button => { button.disabled = true; });
    try {
      const fresh = await call();
      if (wanted !== currentCourseId) return;
      page = fresh; editing = null; uploading = false;
      keepWords(WORK_DRAFTS[3], draftKey(), null);
      draw();
      if (done) showToast(done);
    } catch (error) {
      if (error.code === 'CHANGED' && editing === null && !uploading && wanted === currentCourseId) {
        const now = await api(path()).catch(() => null);
        if (now && wanted === currentCourseId) { page = now; draw(); return showToast('This page was changed in another window. Look at it, and press again if it is still needed', true); }
      }
      showToast(error.message, true);
      node.querySelectorAll('button').forEach(button => { button.disabled = false; });
    } finally { busy.delete(wanted); }
  }
  const save = (node, sections, published, done) => work(node, () => api(path(), {method: 'PUT', json: {published, seen: page.updated_at, sections: sections.map(({title, items}) => ({title, items}))}}), done);

  /* ---- Lecturer: from a syllabus to a page ---- */
  function uploadForm(ready) {
    const form = makeNode('form', 'cp-upload'), input = makeNode('input', 'sr-file'), text = makeNode('textarea', 'field-control');
    Object.assign(input, {type: 'file', accept: '.pdf,.docx,.txt,.md', tabIndex: -1});
    input.setAttribute('aria-label', 'Syllabus file');
    Object.assign(text, {rows: 6, dir: 'auto', placeholder: 'Paste the syllabus here'});
    text.setAttribute('aria-label', 'Syllabus text');
    const status = makeNode('p', 'sc-feedback'), choose = makeButton('cp-drop', '', () => input.click());
    status.setAttribute('role', 'status');
    const make = makeNode('button', 'btn btn-quiet', 'Make the page from the text');
    make.type = 'submit';
    const send = content => {
      const data = new FormData();
      data.append(typeof content === 'string' ? 'text' : 'file', content);
      if (!busy.has(course)) status.textContent = page.can_ask_ai ? 'Gemini is reading the syllabus. This can take a minute.' : 'Building the page…';
      work(form, () => api(path('/syllabus'), {method: 'POST', form: data}), '✓ The page is ready. Read it and publish it.').finally(() => { status.textContent = ''; });
    };
    input.addEventListener('change', () => { if (input.files[0]) send(input.files[0]); input.value = ''; });
    form.addEventListener('submit', event => { event.preventDefault(); if (text.value.trim()) send(text.value); else text.focus(); });
    choose.append(makeNode('strong', '', 'Choose a syllabus file, or drop it here'), makeNode('small', '', 'PDF, Word or text, up to 5 MB'));
    choose.addEventListener('dragover', event => { event.preventDefault(); choose.classList.add('over'); });
    choose.addEventListener('dragleave', () => choose.classList.remove('over'));
    choose.addEventListener('drop', event => { event.preventDefault(); choose.classList.remove('over'); const file = event.dataTransfer.files[0]; if (file) send(file); });
    const paste = makeNode('details', 'cp-paste');
    paste.append(makeNode('summary', '', 'I have only the text'), text, make);
    form.append(makeNode('p', '', page.can_ask_ai ? 'Gemini reads the file and takes out only what is about the course. You read the page before the students see it.'
      : 'The syllabus becomes a clear page for your students. You read it before they see it.'), choose, input, paste);
    if (ready) form.append(makeButton('link-btn', 'Cancel', () => { uploading = false; draw(); }));
    form.append(status);
    return form;
  }

  function state() {
    const bar = makeNode('div', `cp-state${page.published ? ' published' : ''}`);
    bar.append(makeNode('p', '', page.published ? '✓ Students see this page' : page.by_ai ? 'Gemini made this page from the syllabus. Read it, correct what is needed, and publish.'
      : 'Only you see this page. Read it, correct what is needed, and publish.'));
    bar.append(page.published ? makeButton('btn btn-quiet btn-sm', 'Hide from students', () => free() && save(bar, page.sections, false, 'The page is hidden'))
      : makeButton('btn btn-ink', 'Publish to students', () => free() && save(bar, page.sections, true, '✓ The page is published')));
    return bar;
  }

  function editForm(section, index) {
    const form = makeNode('form', 'cp-edit'), title = makeNode('input', 'field-control'), lines = makeNode('textarea', 'field-control');
    Object.assign(title, {type: 'text', maxLength: 120, required: true, dir: 'auto', defaultValue: section.title});
    title.setAttribute('aria-label', 'Title of this part');
    const text = section.items.map(item => (item.detail ? `${item.name}: ${item.detail}` : item.name).replace(/\s*\n\s*/g, ' ')).join('\n');
    Object.assign(lines, {rows: Math.min(14, section.items.length + 2), dir: 'auto', required: true, defaultValue: text});
    lines.setAttribute('aria-label', 'Text of this part');
    const ok = makeNode('button', 'btn btn-ink btn-sm', 'Save'), row = makeNode('div', 'cp-tools');
    ok.type = 'submit';
    row.append(ok, makeButton('btn btn-quiet btn-sm', 'Cancel', () => { editing = null; keepWords(WORK_DRAFTS[3], draftKey(), null); draw(); load(); }),
      makeButton('btn btn-quiet btn-sm row-remove', 'Remove', async () => {
        if (page.sections.length === 1) return showToast('The page needs at least one part.', true);
        if (await sure('Remove this part from the page?', 'Remove', {danger: true})) save(form, page.sections.filter((_, at) => at !== index), page.published, '✓ Saved');
      }));
    form.append(title, lines, makeNode('p', 'sc-hint', 'One line for each item. Text after a colon stands beside it, for example: Week 1: Stacks'), row);
    form.addEventListener('input', () => keepWords(WORK_DRAFTS[3], draftKey(), {was: JSON.stringify(section), words: [title.value, lines.value]}));
    form.addEventListener('submit', event => {
      event.preventDefault();
      const items = lines.value === lines.defaultValue ? section.items : lines.value.split('\n').map(line => line.trim()).filter(Boolean).map(line => {
        const at = line.indexOf(': '), short = at > 0 && at <= 80;
        return short ? {name: line.slice(0, at).trim(), detail: line.slice(at + 2).trim()} : {name: line, detail: ''};
      });
      if (!items.length) return lines.focus();
      if (items.length > 40 || items.some(item => item.name.length > 1500 || item.detail.length > 1500)) return showToast('Up to 40 lines in one part, and up to 1,500 letters in a line.', true);
      save(form, page.sections.map((old, at) => (at === index ? {title: title.value.trim(), items} : old)), page.published, '✓ Saved');
    });
    return form;
  }

  /* ---- The page itself ---- */
  function sectionNode(section, index) {
    const node = makeNode('section', `cp-part cp-${section.kind}`), head = makeNode('div', 'cp-head');
    head.append(userText('h3', '', section.title));
    if (staff()) {
      const edit = makeButton('btn btn-quiet btn-sm row-edit', 'Edit', () => { if (!free()) return; editing = index; draw(); body.querySelector('.cp-edit input').focus(); });
      edit.setAttribute('aria-label', `Edit ${section.title}`);
      head.append(edit);
    }
    node.append(head);
    if (section.kind === 'text') node.append(...section.items.map(item => userText('p', '', item.detail ? `${item.name}: ${item.detail}` : item.name)));
    else {
      const list = makeNode(section.kind === 'schedule' ? 'ol' : 'ul');
      section.items.forEach(item => {
        const row = makeNode('li'), percent = section.kind === 'grades' && /(\d{1,3})\s*%/.exec(`${item.detail} ${item.name}`);
        row.append(userText(item.detail ? 'strong' : 'span', '', item.name));
        if (item.detail) row.append(userText('span', '', item.detail));
        if (percent) row.style.setProperty('--part', `${Math.min(100, Number(percent[1]))}%`);
        list.append(row);
      });
      node.append(list);
    }
    return node;
  }

  document.addEventListener('sc:course', load);
}());
