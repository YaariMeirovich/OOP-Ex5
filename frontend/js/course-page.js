/* The page of the course. The lecturer adds a syllabus, reads the page that was made from it, corrects a part and publishes.
   Students see only a published page. */
(function () {
  const box = byId('course-page'), body = makeNode('div', 'cp');
  const heading = makeNode('h2', '', 'Course page'), top = makeNode('div', 'panel-top'), tools = makeNode('div', 'cp-tools');
  heading.id = 'course-page-heading';
  top.append(heading, tools);
  box.append(top, body);
  let page = null, course = null, uploading = false, editing = null, busy = false;
  const staff = () => currentUser?.role === 'lecturer';
  const path = (rest = '') => `/api/courses/${encodeURIComponent(course)}/page${rest}`;

  async function load() {
    if (!currentCourseId) return;
    if (course !== currentCourseId) { course = currentCourseId; page = null; editing = null; uploading = false; body.replaceChildren(); tools.replaceChildren(); }
    const wanted = course;
    try {
      const fresh = await api(path());
      if (wanted !== currentCourseId || busy) return;
      const changed = JSON.stringify(fresh) !== JSON.stringify(page);
      page = fresh;
      if (changed && editing === null) draw();  // never under somebody who writes
    } catch (error) { if (!page && wanted === currentCourseId) body.replaceChildren(makeNode('p', 'course-empty', 'Could not load the course page.')); }
  }

  function draw() {
    const ready = page.sections.length > 0;
    tools.replaceChildren();
    if (ready && page.file_name) {
      const file = makeNode('a', 'btn btn-quiet btn-sm', '↓ Syllabus');
      Object.assign(file, {href: path('/syllabus'), download: ''});
      tools.append(file);
    }
    if (staff() && ready) tools.append(makeButton('btn btn-quiet btn-sm', 'Replace the syllabus', () => { uploading = !uploading; draw(); }));
    const parts = [];
    if (staff() && (!ready || uploading)) parts.push(uploadForm(ready));
    if (staff() && ready && !uploading) parts.push(state());
    if (ready && !uploading) parts.push(...page.sections.map((section, index) => (editing === index ? editForm(section, index) : sectionNode(section, index))));
    if (!staff() && !ready) parts.push(makeNode('p', 'course-empty', 'The lecturer has not published the course page yet.'));
    body.replaceChildren(...parts);
  }

  async function work(node, call, done) {
    if (busy) return;
    const wanted = course;
    busy = true;
    node.querySelectorAll('button').forEach(button => { button.disabled = true; });
    try {
      const fresh = await call();
      if (wanted !== currentCourseId) return;
      page = fresh; editing = null; uploading = false;
      draw();
      if (done) showToast(done);
    } catch (error) {
      showToast(error.message, true);
      node.querySelectorAll('button').forEach(button => { button.disabled = false; });
    } finally { busy = false; }
  }
  const save = (node, sections, published, done) => work(node, () => api(path(), {method: 'PUT', json: {published, sections: sections.map(({title, items}) => ({title, items}))}}), done);

  /* ---- Lecturer: from a syllabus to a page ---- */
  function uploadForm(ready) {
    const form = makeNode('form', 'cp-upload'), input = makeNode('input', 'sr-file'), text = makeNode('textarea', 'field-control');
    Object.assign(input, {type: 'file', accept: '.pdf,.docx,.txt,.md', tabIndex: -1});
    input.setAttribute('aria-label', 'Syllabus file');
    Object.assign(text, {rows: 6, dir: 'auto', placeholder: currentUser.public ? 'Paste the syllabus here' : 'Or paste the syllabus here'});
    text.setAttribute('aria-label', 'Syllabus text');
    const status = makeNode('p', 'sc-feedback'), choose = makeButton('btn btn-ink', 'Choose a syllabus file', () => input.click());
    status.setAttribute('role', 'status');
    const make = makeNode('button', 'btn btn-quiet', 'Make the page from the text');
    make.type = 'submit';
    const send = content => {
      const data = new FormData();
      data.append(typeof content === 'string' ? 'text' : 'file', content);
      status.textContent = 'Building the page. This can take a minute.';
      work(form, () => api(path('/syllabus'), {method: 'POST', form: data}), '✓ The page is ready. Read it and publish it.').finally(() => { status.textContent = ''; });
    };
    input.addEventListener('change', () => { if (input.files[0]) send(input.files[0]); input.value = ''; });
    form.addEventListener('submit', event => { event.preventDefault(); if (text.value.trim()) send(text.value); else text.focus(); });
    form.append(makeNode('p', '', 'Add the syllabus, and it becomes a clear page for your students. You read it before they see it.'));
    if (!currentUser.public) form.append(choose, input, makeNode('small', 'sc-hint', 'PDF, Word or text, up to 5 MB'));
    form.append(text, make);
    if (ready) form.append(makeButton('link-btn', 'Cancel', () => { uploading = false; draw(); }));
    form.append(status);
    return form;
  }

  function state() {
    const bar = makeNode('div', `cp-state${page.published ? ' published' : ''}`);
    bar.append(makeNode('p', '', page.published ? '✓ Students see this page' : 'Only you see this page. Read it, correct what is needed, and publish.'));
    bar.append(page.published ? makeButton('btn btn-quiet btn-sm', 'Hide from students', () => save(bar, page.sections, false, 'The page is hidden'))
      : makeButton('btn btn-ink', 'Publish to students', () => save(bar, page.sections, true, '✓ The page is published')));
    return bar;
  }

  function editForm(section, index) {
    const form = makeNode('form', 'cp-edit'), title = makeNode('input', 'field-control'), lines = makeNode('textarea', 'field-control');
    Object.assign(title, {type: 'text', maxLength: 120, required: true, dir: 'auto', value: section.title});
    title.setAttribute('aria-label', 'Title of this part');
    const text = section.items.map(item => (item.detail ? `${item.name}: ${item.detail}` : item.name)).join('\n');
    Object.assign(lines, {rows: Math.min(14, section.items.length + 2), dir: 'auto', required: true, value: text});
    lines.setAttribute('aria-label', 'Text of this part');
    const ok = makeNode('button', 'btn btn-ink btn-sm', 'Save'), row = makeNode('div', 'cp-tools');
    ok.type = 'submit';
    row.append(ok, makeButton('btn btn-quiet btn-sm', 'Cancel', () => { editing = null; draw(); }),
      makeButton('btn btn-quiet btn-sm row-remove', 'Remove', () => {
        if (page.sections.length === 1) return showToast('The page needs at least one part.', true);
        if (confirm('Remove this part from the page?')) save(form, page.sections.filter((_, at) => at !== index), page.published, '✓ Saved');
      }));
    form.append(title, lines, makeNode('p', 'sc-hint', 'One line for each item. Text after a colon stands beside it, for example: Week 1: Stacks'), row);
    form.addEventListener('submit', event => {
      event.preventDefault();
      const items = lines.value.split('\n').map(line => line.trim()).filter(Boolean).map(line => {
        const at = line.indexOf(': '), short = at > 0 && at <= 80;
        return short ? {name: line.slice(0, at).trim(), detail: line.slice(at + 2).trim()} : {name: line, detail: ''};
      });
      if (!items.length) return lines.focus();
      save(form, page.sections.map((old, at) => (at === index ? {title: title.value.trim(), items} : old)), page.published, '✓ Saved');
    });
    return form;
  }

  /* ---- The page itself ---- */
  function sectionNode(section, index) {
    const node = makeNode('section', `cp-part cp-${section.kind}`), head = makeNode('div', 'cp-head');
    head.append(userText('h3', '', section.title));
    if (staff()) {
      const edit = makeButton('btn btn-quiet btn-sm row-edit', 'Edit', () => { editing = index; draw(); body.querySelector('.cp-edit input').focus(); });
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
