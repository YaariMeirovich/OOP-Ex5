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

// Text written by people: never translated, and its direction follows its own first letters.
function userText(tag, className, text) {
  const node = makeNode(tag, className, text);
  node.dir = 'auto';
  node.setAttribute('data-no-translate', '');
  return node;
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
