/* How an AI review looks: the words, the points of each criterion and what to doubt. For the student and for the lecturer. */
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
    const col = el('div', items === parsed.improvements ? 'to-improve' : ''), ul = el('ul', '', '', true);
    ul.dir = directionOf(items.join(' '));
    items.map(item => String(item).replace(/^\s*[-*•]\s+/, '')).forEach(item => {
      if (!item.includes('```')) return ul.appendChild(aiLine('li', '', item));
      const line = el('li');
      line.append(aiText('', item));
      ul.appendChild(line);
    });
    col.append(el('h5', '', title), ul); cols.appendChild(col);
  });
  return [cols];
}

function reviewParts(parsed) {
  const parts = [reviewTitle('Feedback'), aiText('my-review-text', parsed.review || '')];
  parts.push(...reviewLists(parsed, 'my-review-cols'), ...criteriaTable(parsed));
  return parts;
}

/* The points of each criterion, with the words of the work that they stand on. The server keeps only quotes that are really there.
   unproved: the AI gave a quote and it was not found. Only the lecturer is told, because only the lecturer decides. */
function criteriaTable(parsed, lecturer = false) {
  if (!Array.isArray(parsed.criteria) || !parsed.criteria.length) return [];
  const table = el('table', 'my-criteria'), body = el('tbody');
  table.setAttribute('role', 'table');  // on a phone each row is a block, and a screen reader still reads a table
  table.innerHTML = '<thead><tr><th>Criterion</th><th>Score</th><th>Notes</th></tr></thead>';
  parsed.criteria.forEach(c => {
    const tr = el('tr'), notes = el('td'), points = el('td', '', c.max_score ? `${c.score ?? '—'}/${c.max_score}` : c.score ?? '', true);
    points.dir = 'ltr';
    notes.append(aiLine('span', '', c.notes ?? ''), ...(c.evidence || []).map(quote => Object.assign(el('code', 'evidence', quote, true), {dir: 'auto'})));
    if (lecturer && c.unproved) notes.append(el('small', 'evidence-missing', '⚠ The quote of the AI was not found in the work. Check this one yourself.'));
    if (lecturer && c.corrected) notes.append(el('small', 'evidence-missing', '⚠ The AI gave points outside the range of this criterion, and we corrected them. Check this one yourself.'));
    tr.append(el('td', '', c.name ?? '', true), points, notes);
    tr.setAttribute('role', 'row'); [...tr.cells].forEach(cell => cell.setAttribute('role', 'cell'));
    body.appendChild(tr);
  });
  table.appendChild(body);
  return [table];
}

/* What the lecturer should know before trusting the review: the code was not run, and what a second, separate review said. */
function reviewDoubts(parsed) {
  const box = el('div', 'review-doubts'), {second} = parsed, models = [parsed.model, second?.model].filter(Boolean);
  if (parsed.not_run) box.append(el('p', 'review-doubt', '⚠ The code was not run. A high grade does not prove that it works.'));
  if (parsed.far) box.append(el('p', 'review-doubt', `⚠ Two separate AI reviews are far apart: ${parsed.score} and ${second.score}. Check this work yourself.`));
  else if (second) box.append(el('p', 'cmp-note', `Two separate AI reviews: ${parsed.score} and ${second.score}. ${parsed.model === second.model ? 'The lower one is shown.' : 'The one of the main model is shown.'}`));
  else if (second === null) box.append(el('p', 'review-doubt', '⚠ The second AI review did not arrive, so this one was not compared.'));
  if (second && second.score !== parsed.score) box.append(foldedPart('The other AI review', aiText('', second.review || ''), ...criteriaTable(second, true)));
  if (parsed.solution) box.append(foldedPart('What the AI compared the work with',
    el('p', 'cmp-note', 'The AI wrote it before it saw the work. It can have mistakes.'), aiText('review-solution', parsed.solution)));
  if (models.length) box.append(el('p', 'cmp-note', `Written by: ${[...new Set(models)].join(', ')}`));
  const instead = parsed.instead || second?.instead;
  if (instead) box.append(foldedPart('The main model did not answer, so the backup one wrote both reviews', userText('p', 'cmp-note', instead)));
  return box.childElementCount ? [box] : [];
}
function foldedPart(title, ...content) {
  const part = el('details', 'review-more');
  part.append(el('summary', '', title), ...content);
  return part;
}

/* A title in the student's own result, which comes right under the name of the assignment. */
function reviewTitle(text) {
  const title = el('h4', '', text);
  title.setAttribute('aria-level', '2');
  return title;
}
