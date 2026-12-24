/* The line of the semester: every lecture is a point in time, and a hard topic is a bar from the lecture where it was
   marked to the one where it was covered. A dashed bar still waits for the next class.
   Drawn by js/planning.js on the lecturer's course page. The opening page holds the same markup with an example. */
const LECTURES_ON_LINE = 12;

/* lectures: [{id, title, is_active}], oldest first. topics: [{label: node, from, back, done}] with lecture ids. */
function semesterLine({lectures, topics, open}) {
  const cut = lectures.length > LECTURES_ON_LINE, shown = lectures.slice(cut ? 1 - LECTURES_ON_LINE : 0);
  const before = cut ? 1 : 0, next = before + shown.length + 1;  // older lectures share the first place
  const line = makeNode('div', next > 5 ? 'sm many' : 'sm'), stops = makeNode('ol', 'sm-stops'), lanes = makeNode('ul', 'sm-lanes');
  line.style.setProperty('--n', next);
  if (cut) {
    const earlier = makeNode('li', 'sm-stop earlier');
    earlier.append(makeNode('span', '', 'Earlier lectures'));
    stops.append(earlier);
  }
  shown.forEach(lecture => {
    const stop = makeNode('li', `sm-stop${lecture.is_active ? ' live' : ''}`), button = makeNode('button');
    button.type = 'button';
    button.addEventListener('click', () => open(lecture));
    const name = lecture.title ? userText('span', '', lecture.title) : makeNode('span', '', `Lecture #${lecture.id}`);
    button.append(makeNode('b', '', String(lecture.id)), name);
    if (lecture.is_active) button.append(makeNode('small', '', 'Live now'));
    stop.append(button);
    stops.append(stop);
  });
  const last = makeNode('li', 'sm-stop next');
  last.append(makeNode('span', '', 'Next class'));
  stops.append(last);

  const place = id => { const at = shown.findIndex(lecture => lecture.id === id); return at < 0 ? 1 : before + at + 1; };
  topics.forEach(({label, from, back, done}) => {
    const lane = makeNode('li', `sm-lane${done ? ' done' : ''}`), name = makeNode('p', 'sm-name');
    const start = place(from), returned = back ? Math.max(start, place(back)) : done ? start : 0;
    name.append(label, makeNode('small', '', done ? 'Covered' : back ? 'Came back, not covered yet' : 'Waits for the next class'));
    name.style.gridColumn = `${start} / -1`;
    lane.append(name);
    if (returned) lane.append(semesterBar(start, returned, done ? 'end' : ''));
    if (!done) lane.append(semesterBar(returned || start, next, 'waits'));
    lanes.append(lane);
  });
  line.append(stops, lanes);
  return line;
}

function semesterBar(from, to, kind) {
  const bar = makeNode('i', `sm-bar ${kind}`);
  bar.setAttribute('aria-hidden', 'true');
  bar.style.gridColumn = `${from} / ${Math.max(to, from + 1)}`;
  bar.classList.toggle('point', from === to);
  return bar;
}
