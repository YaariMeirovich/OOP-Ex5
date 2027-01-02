/* Small helpers that every page loads: page elements, texts of people, QR pictures and the language of dates. */

const byId = (id) => document.getElementById(id);
// Dates and times in the language of the page, with a 24-hour clock.
const pageLocale = () => (SC_I18N.lang === 'he' ? 'he-IL' : 'en-GB');

function makeNode(tag, className = '', text = '') {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== '') node.textContent = text;
  return node;
}

/* dir="auto" follows the first letter, so a Hebrew question that starts with code ("pop אחרי push A. מה חוזר?") would be
   laid out from the left. A mark at its start puts it right. In a Hebrew page every text with Hebrew words is Hebrew;
   in an English page a sentence may quote one Hebrew word, so there the Hebrew needs a real share of the letters. */
function startsWrong(text) {
  if (typeof text !== 'string' || !/^[^\u0590-\u05FF]*[A-Za-z][^]*[\u0590-\u05FF]/.test(text)) return false;
  const hebrew = text.match(/[\u0590-\u05FF]/g).length, latin = text.match(/[A-Za-z]/g).length;
  return document.documentElement.dir === 'rtl' || hebrew > latin / 2;
}
/* Signs at the edge of an English word jump to its other side in a Hebrew line ("()stack.pop", "<Stack<T", "++C"), and a formula
   turns around ("f(3) - f(1) = 4"). So a word and its signs, and a whole formula, are held together from left to right. */
const FORMULA = (() => {
  const call = String.raw`\([^()\u0590-\u05FF\n]*\)|\[[^[\]\u0590-\u05FF\n]*\]|<(?:[^<>\u0590-\u05FF\n]|<[^<>\u0590-\u05FF\n]*>)*>`;
  const word = String.raw`(?:\bC(?:\+\+|#)|(?:\+\+|--)?\d*[A-Za-z_][\w.]*(?:${call})*(?:(?:\+\+|--)(?![\w\u0590-\u05FF]))?|\d(?:[\d.,:]*\d)?)`;
  const group = String.raw`\((?:[^()\u0590-\u05FF\n]|\([^()\u0590-\u05FF\n]*\))*\)`, sign = String.raw`[ \t]*[-+*/%^=<>≤≥≠·×÷&|]+[ \t]*[-+!]?`;
  return new RegExp(String.raw`https?:\/\/[^\s\u0590-\u05FF]*[^\s\u0590-\u05FF.,;:!?]|(?:${word}|${group}(?=${sign}[\w(]))(?:${sign}(?:${word}|${group}))*`, 'g');
})();
// Plain words, dates, hours and addresses are in order without help, and get no marks.
function holdFormulas(text) {
  const held = found => (/[()[\]<>#]|\+\+|--|^\d.*[+*^=≤≥≠·×÷]/.test(found) ? `\u2066${found}\u2069` : found);
  return text.replace(FORMULA, (found, at) => {
    if (/^https?:/.test(found)) {
      const end = found.includes('(') ? '' : /[).,;:!?]*$/.exec(found)[0], address = end ? found.slice(0, -end.length) : found;  // "(https://a.com)"
      return (/\w$/.test(address) ? address : `\u2066${address}\u2069`) + end;
    }
    if (/--[A-Za-z]{2}/.test(found) && !/[()[\]<>]/.test(found) && /[\w.][ \t]+$/.test(text.slice(0, at))) return found;  // the rest of "git push --force"
    // "Exercise 2 - Linked lists" and "(LIFO) - Stack" are a title and its name, and not a subtraction
    const named = /(?:תרגיל|תרגול|הרצאה|שיעור|מטלה|שבוע|פרק|מעבדה|שאלה|חלק|מפגש|יחידה|נושא|מבחן|שלב|סעיף|עבודה|דוגמה)[ \t]+$/.test(text.slice(0, at));
    const [title] = (named ? /^\d[\d.,:/]*[ \t]+[-/|][ \t]+(?=[A-Za-z_])/ : /^(?:\d[\d.,:/]*|\([^()\d+*/%^=<>]*\))[ \t]+[-/|][ \t]+(?=[A-Za-z_]{2})(?!\w+\(|[^]*[=+*^])/).exec(found) || [''];
    return title + (found === title ? '' : held(found.slice(title.length)));
  });
}
function readingOrder(text) {
  if (typeof text !== 'string' || !/[\u0590-\u05FF]/.test(text)) return text;
  return (startsWrong(text) ? '\u200F' : '') + holdFormulas(text).replace(/\n(.+)/g, (whole, line) => (startsWrong(line) ? `\n\u200F${line}` : whole));
}
/* The same for a field while somebody writes in it. The text itself gets no mark, because it is sent to the server. */
['input', 'focusin'].forEach(name => document.addEventListener(name, ({target}) => {
  if (!target.matches?.('input[dir], textarea[dir]') || !['auto', 'rtl'].includes(target.dir)) return;
  target.dir = startsWrong(target.value) ? 'rtl' : 'auto';
}));

/* Brings a place into view and keeps it there while the boxes above it still load. Stops when the person scrolls. */
let settling = null;
function bringIntoView(find) {
  settling?.();
  const move = () => {
    const node = find();
    if (!node?.offsetParent) return;
    const {top, height} = node.getBoundingClientRect(), wanted = parseFloat(getComputedStyle(node).scrollMarginTop) || 0;
    if (Math.abs(top - Math.max(wanted, 76)) > 6 || height === 0) window.scrollTo({top: window.scrollY + top - Math.max(wanted, 76), behavior: 'instant'});
  };
  const watch = new ResizeObserver(move), stop = () => { watch.disconnect(); clearTimeout(end); ['wheel', 'touchstart', 'keydown', 'pointerdown'].forEach(name => removeEventListener(name, stop)); };
  const end = setTimeout(stop, 2500);
  ['wheel', 'touchstart', 'keydown', 'pointerdown'].forEach(name => addEventListener(name, stop, {passive: true}));
  settling = stop;
  requestAnimationFrame(() => { move(); watch.observe(document.body); });
}

// Text written by people: never translated, and its direction follows its own words.
function userText(tag, className, text) {
  const node = makeNode(tag, className, readingOrder(text));
  node.dir = 'auto';
  node.setAttribute('data-no-translate', '');
  return withLongWords(node);
}
// A long address of a website in a question must not push the page wider than the screen. Other words are never cut.
function withLongWords(node) {
  const long = /[^\s-]{25}/.test(node.textContent);
  Object.assign(node.style, {overflowWrap: long ? 'anywhere' : '', minWidth: long ? '0' : ''});
  return node;
}

/* A question in a programming course often holds a few lines of code. They keep their steps and are read from the left,
   also between Hebrew lines. Code is what stands between two ``` lines, or two lines and more that look like code one after the other. */
const CODE_LINE = new RegExp([
  /[{};]\s*$/, /^\s*[}\])]+[;,]?\s*$/, /^\s*(def|class|if|elif|else|for|while|try|except|finally|with|switch|case)\b.*[:{]\s*$/, /^\s*from [\w.]+ import /,
  /^\s*(import|return|raise|throw|package)\b/, /^\s*(#include|@\w|>>> )/, /^\s*(public|private|protected|int|double|float|boolean|String|void|const)\s+\w/,
  /^\s*[\w.[\]]+\s*[-+*/%]?=\s*\S/, /^\s*[\w.]+\(.*\)[;:]?\s*$/, /^(\t| {2,})\s*[A-Za-z_]/].map(sign => sign.source).join('|'));
function looksLikeCode(line) {
  const words = line.replace(/(["']).*?\1/g, '""').replace(/(#|\/\/)(?!include).*$/, '');  // a comment or a printed text may be in Hebrew
  return words.trim() ? !/[\u0590-\u05FF]/.test(words) && CODE_LINE.test(words) : null;  // null: an empty line or only a comment, which belongs to its neighbours
}
function partsWithCode(text) {
  return text.split(/```[\w+#-]*[ \t]*\n?([^]*?)(?:```|$)/).flatMap((part, index) => {
    if (index % 2) return [{code: true, text: part}];
    const lines = part.split('\n'), parts = [];
    for (let i = 0; i < lines.length;) {
      let end = i;
      if (looksLikeCode(lines[i])) for (let next = i + 1; next < lines.length && looksLikeCode(lines[next]) !== false; next++) if (looksLikeCode(lines[next])) end = next;
      const code = end > i, chunk = lines.slice(i, end + 1).join('\n');
      if (!code && parts.length && !parts.at(-1).code) parts.at(-1).text += `\n${chunk}`;
      else parts.push({code, text: chunk});
      i = end + 1;
    }
    return parts;
  }).map(part => ({...part, text: part.code ? part.text.replace(/^\s*\n|\s+$/g, '') : part.text.trim()})).filter(part => part.text);
}
// show: how the words between the code are written (aiLine for words of the AI).
function saidText(tag, className, text, show = userText) {
  const parts = partsWithCode(String(text ?? ''));
  if (!parts.some(part => part.code)) return show(tag, className, text);
  const node = makeNode(tag, className);
  node.setAttribute('data-no-translate', '');
  node.append(...parts.map(part => {
    if (!part.code) return show('span', 'said-part', part.text);
    const code = makeNode('code', 'said-code', part.text);
    return Object.assign(code, {dir: 'ltr', tabIndex: 0});
  }));
  return node;
}

// Code is always read from the left, and scrolls inside its own box.
function codeBlock(text) {
  const pre = makeNode('pre', '', text);
  pre.dir = 'ltr';
  pre.tabIndex = 0;
  pre.setAttribute('data-no-translate', '');
  return pre;
}

function numberText(tag, className, text) {
  const node = makeNode(tag, className, text);
  node.dir = 'ltr';
  return node;
}

function makeButton(className, text, onClick) {
  const button = makeNode('button', className, text);
  button.type = 'button';
  if (onClick) button.addEventListener('click', onClick);
  return button;
}

function syncChildren(parent, nodes) {
  const wanted = new Set(nodes);
  [...parent.childNodes].forEach(node => { if (!wanted.has(node)) node.remove(); });
  nodes.forEach((node, i) => { if (parent.childNodes[i] !== node) parent.insertBefore(node, parent.childNodes[i] || null); });
}

/* A row of tabs that is wider than a phone moves sideways, so the open tab is never cut. The page itself does not move. */
function keepTabInSight(tab) {
  requestAnimationFrame(() => {
    if (!tab?.offsetParent) return;
    const row = tab.parentElement.getBoundingClientRect(), box = tab.getBoundingClientRect();
    const by = box.left < row.left ? box.left - row.left - 8 : box.right > row.right ? box.right - row.right + 8 : 0;
    if (by) tab.parentElement.scrollBy({left: by, behavior: 'instant'});
  });
}

/* A button that is switched off while it works, or that goes away, drops the keyboard focus to the page. This puts it back. */
function focusIfLost(node) {
  const now = document.activeElement;
  if (!node || (now && now !== document.body && now.checkVisibility())) return;
  if (!node.matches('button, input, textarea, select, summary, a[href]')) node.tabIndex = -1;
  node.focus({preventScroll: true});
}

// Redraws the buttons in a box and puts the keyboard focus back on the same one.
function keepFocus(box, redraw) {
  const index = [...box.querySelectorAll('button')].indexOf(document.activeElement);
  redraw();
  if (index >= 0) box.querySelectorAll('button')[index]?.focus();
}

// Draw QR codes in the browser (no server image library needed, nothing sent to third parties).
// Eight digits are read aloud and typed more easily in two halves. The server's name for the code starts with "QR-".
const codeDigits = code => code.replace(/^QR-(\d{4})(\d{4})$/, '$1 $2');
const qrColor = () => getComputedStyle(document.documentElement).getPropertyValue('--qr').trim() || '#1c2b4a';
function qrImageUrl(text, dark = qrColor(), level = 'M') {
  const qr = new SmartQR.QRCode(-1, SmartQR.ECL[level] || SmartQR.ECL.M);
  qr.addData(String(text)); qr.make();
  const count = qr.getModuleCount(), quiet = 4, scale = 10, size = (count + quiet * 2) * scale;
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, size, size); ctx.fillStyle = dark;
  for (let r = 0; r < count; r++) for (let c = 0; c < count; c++)
    if (qr.isDark(r, c)) ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale);
  return canvas.toDataURL('image/png');
}

// A file that is dropped beside its box would open instead of the page, and everything that was typed would be lost.
for (const kind of ['dragover', 'drop']) {
  window.addEventListener(kind, event => {
    if (event.defaultPrevented || !event.dataTransfer?.types.includes('Files') || event.target.closest?.('input[type="file"]')) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'none';
  });
}
