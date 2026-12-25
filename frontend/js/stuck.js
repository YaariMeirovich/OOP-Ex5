/* For a student: the slides I marked as not understood. After class they stand under the slides, with a way to practice them.
   practice.js shows the same list for the whole course. */

// One line for each slide: its number and title lead to the slide, and my own note stands under them.
function stuckTopics(slides) {
  const list = makeNode('ul', 'stuck-list');
  list.append(...slides.map(({slide, title, note, session_id}) => {
    const item = makeNode('li'), open = makeButton('stuck-slide', '', async () => {
      try { if (session_id && session_id !== currentSessionId) await openLecture(session_id); SCLive.show(slide); byId('live-stage').scrollIntoView({block: 'nearest'}); }
      catch (error) { showToast(error.message, true); }
    });
    open.append(makeNode('b', '', `Slide ${slide}`));
    if (title) open.append(userText('span', '', title));
    item.append(open);
    if (note) item.append(userText('p', 'stuck-note', note));
    return item;
  }));
  return list;
}

(function () {
  const box = byId('my-marks');

  async function load() {
    const session = currentSessionId;
    if (!session || currentUser?.role !== 'student' || currentSessionIsActive) return box.classList.add('hidden');
    try {
      const {mine, can_practice} = await api(`/api/sessions/${session}/unclear`);
      if (session !== currentSessionId || currentSessionIsActive) return;
      const slides = mine.filter(mark => mark.slide);  // 0 only in old data
      box.classList.toggle('hidden', !slides.length);
      box.replaceChildren(makeNode('h2', '', 'What I did not understand'), stuckTopics(slides));
      if (can_practice) box.append(makeButton('btn btn-ink', slides.length === 1 ? 'Practice this topic' : 'Practice these topics',
        () => announcePage('sc:practice-stuck', {sessionId: session})));
    } catch (error) { console.warn('Could not load the marked slides:', error); }
  }
  document.addEventListener('sc:leave', () => box.classList.add('hidden'));
  document.addEventListener('sc:lecture', load);
}());
