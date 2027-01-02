/* What was not understood, after the lecture (lecturer only): the topics that Gemini found, and under them the slides
   that students marked, with their notes. The server sends no names. */
(function () {
  const box = byId('unclear-box');
  let shownFor = 0, asking = false;

  async function load() {
    const session = currentSessionId;
    if (!session || currentUser?.role !== 'lecturer' || currentSessionIsActive) return;
    if (shownFor !== session) { shownFor = session; asking = false; box.replaceChildren(); delete box.dataset.signature; }
    try {
      const data = await api(`/api/sessions/${session}/unclear`);
      if (session === currentSessionId) draw(data);
    } catch (error) { if (!box.childElementCount) box.replaceChildren(makeNode('p', 'course-empty', 'Could not load this part.')); }
  }

  // "40% of the class", and how many students that is.
  let classSize = 0;
  function share({percent, students}) {
    const node = makeNode('span', 'un-count');
    node.append(makeNode('b', '', `${percent}%`), ' ', makeNode('span', '', `of the class did not understand (${students} of ${classSize})`));
    return node;
  }
  function openSlide(slide) {
    SCLive.show(slide);
    byId('live-stage').scrollIntoView({block: 'nearest'});
  }

  function draw(data) {
    SCAfter.marked(data);  // also when nothing changed: leaving the lecture cleared the tabs
    const signature = JSON.stringify([data, asking]);
    if (box.dataset.signature === signature) return;
    box.dataset.signature = signature;
    classSize = data.class_size;
    const line = byId('unclear-line');
    line.innerHTML = inlineMarks(data.report?.overview || '');
    line.dir = directionOf(data.report?.overview);
    line.toggleAttribute('data-no-translate', Boolean(data.report));
    line.classList.toggle('hidden', !data.report?.overview);
    box.replaceChildren();
    if (!data.slides.length) {
      box.append(makeNode('p', 'course-empty', 'Nobody marked a slide or asked a question in this lecture.'));
      return;
    }
    if (data.report) box.append(topics(data.report));
    if (data.writing && !asking) box.append(makeNode('p', 'un-writing', 'The AI is grouping the notes into topics…'));
    else if (data.can_ask_ai) {
      const button = makeButton(data.report ? 'btn btn-quiet btn-sm' : 'btn btn-ink', asking ? 'The AI is writing…' : data.report ? 'Write the topics again' : 'Find the topics with AI', askGemini);
      button.disabled = asking;
      box.append(button);
    }
    box.append(makeNode('h4', '', 'By slide'), ...data.slides.map(slideRow));
  }

  // The number, and under it the class: every seat is a student, and a lit one did not understand.
  function measure(row) {
    const node = makeNode('div', 'un-measure');
    node.append(share(row), SCAfter.seats(row.students, classSize));
    return node;
  }
  // The slide itself says more than its number.
  function slideKey(slide) {
    const key = makeButton('un-thumb', '', () => openSlide(slide));
    key.append(SCAfter.thumbnail(slide), makeNode('span', '', `Slide ${slide}`));
    return key;
  }

  function topics(report) {
    const part = makeNode('div', 'un-report'), list = makeNode('ol', 'un-topics');
    report.topics.forEach(topic => {
      const row = makeNode('li'), words = makeNode('div', 'un-words');
      words.append(aiLine('strong', '', topic.title));
      if (topic.why) words.append(aiLine('p', '', topic.why));
      if (topic.idea) { const idea = makeNode('p', 'un-idea'); idea.append(makeNode('b', '', 'An idea for next time:'), ' ', aiLine('span', '', topic.idea)); words.append(idea); }
      if (topic.students) row.append(measure(topic));
      row.append(words);
      const slides = topic.slides.filter(Boolean);
      if (slides.length) { const keys = makeNode('div', 'un-slides'); keys.append(...slides.map(slideKey)); row.append(keys); }
      list.append(row);
    });
    part.append(list, makeNode('p', 'sc-hint', 'Written by AI from the notes and questions of the students. It can be wrong.'));
    return part;
  }

  function slideRow(row) {
    const node = makeNode('article', 'un-slide'), words = makeNode('div', 'un-words');
    if (row.slide) node.append(slideKey(row.slide));
    words.append(row.title ? userText('strong', '', row.title) : makeNode('strong', '', row.slide ? `Slide ${row.slide}` : 'General'));
    if (row.notes.length) { const notes = makeNode('ul', 'un-notes'); notes.append(...row.notes.map(note => userText('li', '', note))); words.append(notes); }
    if (row.questions) { const links = makeNode('div', 'un-links'); links.append(makeButton('link-btn', row.questions === 1 ? '1 question' : `${row.questions} questions`, () => SCLive.pick(row.slide))); words.append(links); }
    node.append(words);
    if (row.students) node.append(measure(row));
    return node;
  }

  async function askGemini() {
    const session = currentSessionId;
    asking = true;
    const redraw = async work => { try { return await work(); } catch (error) { showToast(error.message, true); } finally { asking = false; } };
    box.querySelectorAll('button.btn').forEach(button => { button.disabled = true; button.textContent = 'The AI is writing…'; });
    const data = await redraw(() => api(`/api/sessions/${session}/unclear/report`, {method: 'POST'}));
    if (session !== currentSessionId) return;
    delete box.dataset.signature;
    if (data) draw(data); else load();
  }

  document.addEventListener('sc:lecture', load);
  // The report is written in the background when a lecture ends, and later questions change the numbers.
  document.addEventListener('sc:state', ({detail: {state, prev}}) => { if (prev && !state.is_active && !asking) load(); });
}());
