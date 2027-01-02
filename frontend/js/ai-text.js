/* The words of Gemini. It writes light Markdown, also when it was asked for plain text, so its marks become headings, lists, bold words and code. */

// One direction for the whole text, so a Hebrew line that starts with an English word keeps its order. Letters of code do not count.
function directionOf(text) {
  const words = String(text || '').replace(/^[ \t]*```[\s\S]*?(?:^[ \t]*```|$(?![\s\S]))/gm, ' ').replace(/`[^`\n]+`/g, ' ');
  const count = letters => (words.match(letters) || []).length;
  const hebrew = count(/[\u0590-\u05ff]/g), latin = count(/[a-z]/gi);
  return hebrew + latin === 0 ? 'auto' : hebrew * 2 >= latin ? 'rtl' : 'ltr';
}

/* The marks inside one line: code, bold, and the time of a lecture. The line is escaped first, so nothing in it becomes a tag of its own.
   The code is put aside meanwhile, because ** in Python is not bold, and also outside of code 2**3 + 4**2 stays as it is. */
function inlineMarks(line, rtl = false) {
  const text = String(line ?? ''), codes = [], hebrew = rtl || /[\u0590-\u05FF]/.test(text);
  const bare = text.replace(/`([^`\n]+)`/g, (whole, code) => `\uE000${codes.push(code) - 1}\uE000`);
  return escapeHtml(hebrew ? holdFormulas(bare) : bare)
    .replace(/(^|[^\w)\]*])\*\*(\S(?:.*?\S)??)\*\*(?![\w*])/gm, '$1<strong>$2</strong>')
    .replace(/(^|\s)\[((?:\d{1,2}:)?\d{1,3}:\d{2})\]/g, '$1<time dir="ltr">$2</time>')
    .replace(/\uE000(\d+)\uE000/g, (whole, number) => `<code class="ai-code" dir="ltr">${escapeHtml(codes[number])}</code>`);
}

/* One line or a few, such as a hint: only the marks inside it. */
function aiLine(tag, className, text) {
  const node = userText(tag, className, text);
  node.innerHTML = (startsWrong(text) ? '\u200F' : '') + inlineMarks(text);
  return node;
}

/* A whole text, with its headings and lists. */
function aiText(className, text) {
  const node = userText('div', `ai-words ${className}`, text);
  node.dir = directionOf(text);
  node.innerHTML = renderSummaryText(text);
  return node;
}

/* What Gemini writes comes as light Markdown: headings of two sizes, lists, tables, code, and > for a definition. */
function renderSummaryText(text) {
  const out = [], dir = directionOf(text), lines = String(text || '').split(/\r?\n/);
  const marks = words => inlineMarks(words, dir === 'rtl');  // a cell with only pop() is in a Hebrew table too
  const cells = line => line.trim().replace(/^\||\|$/g, '').replace(/`[^`]*`|\\\|/g, part => part.replace(/\\?\|/g, '\uE001')).split('|')
    .map(cell => cell.trim().replace(/\uE001/g, '|'));  // a || b inside code, or \|, is not the border of a cell
  const isRow = line => /^\|.*\|$/.test((line || '').trim()), isRule = line => isRow(line) && cells(line).every(cell => /^:?-+:?$/.test(cell));
  const isHeading = /^(#{1,6})\s+(.*)$/;
  let list = null, fenced = false;
  // A text with only small headings starts from h4 too, so a screen reader finds no gap.
  const used = lines.filter(line => { if (line.trim().startsWith('```')) fenced = !fenced; return !fenced; }).map(line => isHeading.exec(line.trim())?.[1].length || 9);
  const biggest = Math.max(2, Math.min(...used));
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  const item = (kind, words, number) => { if (list !== kind) { closeList(); out.push(`<${kind} dir="${dir}">`); list = kind; } out.push(`<li${number ? ` value="${Number(number)}"` : ''}>${marks(words)}</li>`); };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    let m;
    if (line.startsWith('```')) {
      const code = [];
      while (++i < lines.length && !lines[i].trim().startsWith('```')) code.push(lines[i]);
      closeList(); out.push(`<pre dir="ltr"><code>${escapeHtml(code.join('\n'))}</code></pre>`);
    } else if (!line) closeList();
    else if ((m = line.match(isHeading))) { const size = m[1].length > biggest ? 'h5' : 'h4'; closeList(); out.push(`<${size} dir="${dir}">${marks(m[2])}</${size}>`); }
    else if ((m = line.match(/^>\s?(.*)$/))) { closeList(); out.push(`<blockquote dir="${dir}">${marks(m[1])}</blockquote>`); }
    else if (isRow(line) && isRule(lines[i + 1])) {
      const row = (tag, source) => `<tr>${cells(source).map(cell => `<${tag}>${marks(cell)}</${tag}>`).join('')}</tr>`, body = [];
      i++;
      while (isRow(lines[i + 1])) body.push(row('td', lines[++i]));
      closeList(); out.push(`<div class="summary-table"><table dir="${dir}"><thead>${row('th', line)}</thead><tbody>${body.join('')}</tbody></table></div>`);
    }
    else if ((m = line.match(/^[-*•]\s+(.*)$/))) item('ul', m[1]);
    else if ((m = line.match(/^(\d{1,4})[.)]\s+(.*)$/))) item('ol', m[2], m[1]);  // its own number, also after an empty line
    else { closeList(); out.push(`<p dir="${dir}">${marks(line)}</p>`); }
  }
  closeList();
  return out.join('');
}
