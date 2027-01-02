/* Windows inside the page, short messages at the bottom, a title that is edited in place, and the progress bar. */

/* ---- Dialogs: focus moves in, Tab stays inside, and closing returns to the button that opened it ---- */
const dialogOpeners = new Map();  // a question can stand on another window, and each returns to its own button
let openedAt = 0;
function openDialog(id, focusId) {
  openedAt = performance.now();
  byId('app-toast')?.classList.remove('show');  // an earlier message would cover the buttons of the window
  dialogOpeners.set(id, document.activeElement);
  byId(id).classList.remove('hidden');
  byId(focusId).focus();
}
function closeDialog(id) {
  if (byId(id).classList.contains('hidden')) return;
  byId(id).classList.add('hidden');
  if (dialogOpeners.get(id)?.isConnected) dialogOpeners.get(id).focus({preventScroll: true});  // a smooth scroll would still run while the next page opens
  dialogOpeners.delete(id);
}
/* Only a press that starts beside the window closes it. The second press of a double press lands there when the first
   one opened the window, and so does a mouse that marks text in a field and is let go outside. */
let pressedOn = null;
document.addEventListener('pointerdown', event => { pressedOn = event.target; }, true);
document.addEventListener('click', event => {
  const fromInside = pressedOn !== event.target && event.target.contains(pressedOn);
  pressedOn = null;
  if (event.target.matches?.('.join-overlay') && (performance.now() - openedAt < 600 || fromInside)) event.stopPropagation();
}, true);
document.addEventListener('keydown', event => {
  const dialog = event.key === 'Tab' && [...document.querySelectorAll('.join-overlay:not(.hidden)')].pop();
  if (!dialog) return;
  const items = [...dialog.querySelectorAll('button, input, textarea, select, a[href]')].filter(el => !el.disabled && el.offsetParent);
  if (!items.length) return;
  const first = items[0], last = items[items.length - 1], inside = dialog.contains(document.activeElement);
  if (event.shiftKey ? (!inside || document.activeElement === first || document.activeElement.id === 'sure-dialog') : (!inside || document.activeElement === last)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
});

/* A yes or no question, in a window of the page: if (await sure('Remove this question?', 'Remove')) …
   The first question of the text is the title, and what follows it stands below. A button that deletes is red,
   and then the keyboard starts at "Cancel". Closing the window in any way is a no.
   uninvited: the question comes by itself, maybe while somebody types, so no button has the focus and no key answers it. */
const QUESTION = /^((?:"[^"]*"|״[^״]*״|[^"״?])*\?)\s*([^]*)$/;
let answerSure = null;
function sure(text, yes, {danger = false, uninvited = false} = {}) {
  answerSure?.(false);
  const said = SC_I18N.t(text), [, title, rest] = QUESTION.exec(said) || [];
  const short = title && title.length <= 90;
  byId('sure-title').textContent = short ? title : SC_I18N.t('Continue?');
  byId('sure-text').replaceChildren(...(short ? rest : said).split(/\n+/).filter(line => line.trim()).map(line => makeNode('p', '', line)));
  byId('sure-yes').textContent = yes;
  byId('sure-yes').classList.toggle('is-danger', danger);
  return new Promise(resolve => {
    answerSure = answer => { answerSure = null; closeDialog('sure-overlay'); resolve(answer); };
    openDialog('sure-overlay', uninvited ? 'sure-dialog' : danger ? 'sure-no' : 'sure-yes');
  });
}

// When the browser does not let the page copy, the text is shown and selected.
function copyByHand(title, value) {
  ask({title, label: 'Press Ctrl+C to copy', submit: 'Close', value, save: async () => {}});
}

/* One field in a window of the page. save(value, ticked) may throw: then the window stays open, with the reason beside the field.
   tick: [name, note] of a choice under the field. */
let askSave = null;
let askInput = 'ask-input';
function ask({title, label, submit, note = '', value = '', maxLength = 5000, many = false, choices = [], tick = null, save}) {
  askInput = many ? 'ask-lines' : 'ask-input';
  const input = byId(askInput);
  ['ask-input', 'ask-lines'].forEach(id => { byId(id).hidden = byId(id).disabled = id !== askInput; });
  byId('ask-label').htmlFor = askInput;
  byId('ask-note').textContent = note;
  byId('ask-title').textContent = title;
  byId('ask-label').textContent = label;
  byId('ask-submit').textContent = submit;
  byId('ask-error').textContent = byId('ask-done').textContent = '';
  Object.assign(input, {maxLength, value});
  byId('ask-choices').classList.toggle('hidden', !choices.length);
  byId('ask-choices').replaceChildren(...choices.map(([name, email]) => {
    const button = Object.assign(document.createElement('button'), {type: 'button', className: 'btn btn-quiet btn-sm', textContent: name});
    button.addEventListener('click', () => { input.value = [input.value.trim(), email].filter(Boolean).join('\n'); byId('ask-submit').focus(); });
    return button;
  }));
  byId('ask-tick').classList.toggle('hidden', !tick);
  byId('ask-tick-box').checked = false;
  [byId('ask-tick-name').textContent, byId('ask-tick-note').textContent] = tick || ['', ''];
  askSave = save;
  openDialog('ask-overlay', askInput);
  if (value) input.select();
}
function closeAsk() { askSave = null; closeDialog('ask-overlay'); }
// The person closes the window. A list that was pasted or typed is not thrown away by one key.
async function leaveAsk() {
  const list = byId('ask-lines');
  if (currentUser && askSave && askInput === 'ask-lines' && list.value.trim() && !await sure('Close without adding? The list that you wrote will be lost.', 'Close without saving', {danger: true})) return;
  closeAsk();
}
byId('ask-form').addEventListener('submit', async event => {
  event.preventDefault();
  const save = askSave, value = byId(askInput).value.trim(), button = byId('ask-submit');
  if (!save || !value || button.disabled) return;
  button.disabled = true;
  byId('ask-error').textContent = byId('ask-done').textContent = '';
  try {
    await save(value, byId('ask-tick-box').checked);
    if (askSave === save) closeAsk();
  } catch (error) { if (askSave === save) byId('ask-error').textContent = error.message; }
  finally { button.disabled = false; }
});

document.addEventListener('keydown', event => {
  if (event.key === 'Escape') closeWindows();
});
function closeWindows() {
  if (answerSure) return answerSure(false);  // only the question that stands on top
  SCAreaHelp.close();
  closeCourseMenu();
  leaveAsk();
  closeJoinCourseDialog();
  closeEditAssignment();
  closeSubmitPopup();
  toggleNotificationPanel(false);
  hidePhoneQrLarge();
  if (!byId('camera-overlay').classList.contains('hidden')) closeClassCamera();
}

function editTitleInPlace(heading, currentValue, placeholder, save) {
  const row = heading.parentElement;
  if (row.querySelector('.title-edit')) return;
  const form = document.createElement('form'); form.className = 'title-edit';
  const opener = document.activeElement;
  const input = document.createElement('input'); input.value = currentValue; input.placeholder = placeholder; input.maxLength = heading.id === 'current-course-title' ? 100 : 200; input.dir = 'auto'; input.setAttribute('aria-label', heading.id === 'current-course-title' ? 'Course name' : 'Lecture name');
  const ok = document.createElement('button'); ok.type = 'submit'; ok.className = 'btn btn-ink btn-sm'; ok.textContent = 'Save';
  const cancel = document.createElement('button'); cancel.type = 'button'; cancel.className = 'btn btn-quiet btn-sm'; cancel.textContent = 'Cancel';
  // On another page the same heading is the name of something else, so the form never goes along.
  const leave = () => { form.remove(); row.classList.remove('editing'); document.removeEventListener('sc:leave', leave); };
  const close = () => { leave(); focusIfLost(row.contains(opener) ? opener : heading); };
  document.addEventListener('sc:leave', leave);
  cancel.onclick = close;
  input.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); close(); } });
  form.onsubmit = async (e) => {
    e.preventDefault(); ok.disabled = true;
    try { await save(input.value.trim()); close(); } catch (err) { showToast(err.message, true); ok.disabled = false; }
  };
  form.append(input, ok, cancel);
  row.classList.add('editing'); row.appendChild(form);
  input.focus(); input.select();
}

// Messages pop up at the bottom of the screen so they are visible on every screen size
// (the small header label is hidden on phones and narrow windows).
let toastTimer = null;
function showToast(message, isError = false) {
  let node = byId('app-toast');
  if (!node) {
    node = document.createElement('div');
    node.id = 'app-toast';
    node.setAttribute('role', 'status');
    node.setAttribute('aria-live', 'polite');
    node.onclick = () => node.classList.remove('show');
    document.body.appendChild(node);
  }
  node.textContent = String(message);
  node.classList.toggle('error', Boolean(isError));
  node.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('show'), isError ? 7000 : 3800);
  shownToast = String(message);
}
// Takes back a message that is no longer true, unless another one replaced it.
let shownToast = '';
const OFFLINE = 'Unable to reach SmartClass. Please try again.';
function hideToast(message) {
  if (shownToast === message && byId('app-toast')) byId('app-toast').classList.remove('show');
}

/* Progress bar: real upload % (from the browser), then an estimated % while the AI works.
   Gemini does not report its own progress, so the AI part is an estimate that slows down near
   the end and jumps to 100% when the answer arrives. */
function createProgress(holder) {
  holder.classList.remove('hidden');
  holder.innerHTML = '<div class="sc-progress"><div class="sc-progress-track" role="progressbar" aria-label="Progress" aria-valuemin="0" aria-valuemax="100"><div class="sc-progress-fill"></div></div><div class="sc-progress-label"></div></div>';
  const fill = holder.querySelector('.sc-progress-fill'), label = holder.querySelector('.sc-progress-label');
  const box = holder.firstElementChild;
  return {
    set(pct, text) { fill.style.width = `${Math.max(0, Math.min(100, pct))}%`; fill.parentElement.setAttribute('aria-valuenow', Math.round(pct)); label.textContent = text; },
    done(text) { box.classList.add('done'); this.set(100, text); },
    fail(text) { box.classList.add('failed'); label.setAttribute('role', 'alert'); label.textContent = text; }
  };
}

function requestWithProgress({url, method = 'POST', body = null, holder, expectedSeconds = 30,
                              uploadLabel = 'Uploading', aiLabel = 'Gemini is working', doneLabel = 'Done',
                              uploadOnly = false, signal = null}) {
  const bar = createProgress(holder);
  const hasUpload = body instanceof FormData && [...body.values()].some(v => v instanceof File);
  const uploadShare = hasUpload ? (uploadOnly ? 35 : 30) : 0;
  let ticker = null;
  const startAiEstimate = () => {
    if (ticker) return;
    const start = Date.now();
    const tick = () => {
      const t = (Date.now() - start) / 1000;
      const pct = uploadShare + (95 - uploadShare) * (1 - Math.exp(-t / expectedSeconds));
      bar.set(pct, `${aiLabel}… ${Math.round(pct)}% (estimated)`);
    };
    tick(); ticker = setInterval(tick, 300);
  };
  return new Promise(resolve => {
    const xhr = new XMLHttpRequest();
    xhr.open(method, url);
    xhr.timeout = (uploadOnly ? 30 : 6) * 60 * 1000;
    if (hasUpload) {
      bar.set(0, `${uploadLabel}… 0%`);
      xhr.upload.onprogress = e => {
        if (!e.lengthComputable) return;
        const p = e.loaded / e.total;
        bar.set(p * uploadShare, `${uploadLabel}… ${Math.round(p * 100)}%`);
      };
      xhr.upload.onload = () => { if (uploadOnly) bar.set(uploadShare, `${uploadLabel}… 100%`); else startAiEstimate(); };
    }
    const finish = (ok, status, data) => {
      clearInterval(ticker);
      if (!ok) {  // same rules as api(): detail may be text, {code, message} or a validation list
        const error = apiError(status, data.detail);
        data = {...data, detail: error.message, code: error.code};
        bar.fail(`✕ ${error.message}`);
      }
      else if (!uploadOnly) bar.done(`✓ ${doneLabel} · 100%`);
      resolve({ok, status, data, bar});
    };
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText || '{}'); } catch (e) { data = {detail: `Server error (${xhr.status})`}; }
      if (xhr.status === 413 && !data.detail) data.detail = 'The file is too large for the server';
      finish(xhr.status >= 200 && xhr.status < 300, xhr.status, data);
    };
    xhr.onerror = () => finish(false, 0, {detail: 'Network error — check your connection and try again'});
    xhr.ontimeout = () => finish(false, 0, {detail: 'The server took too long to answer. Try again'});
    xhr.onabort = () => finish(false, 0, {detail: 'Cancelled'});
    signal?.addEventListener('abort', () => xhr.abort(), {once: true});
    xhr.send(body);
    if (!hasUpload && !uploadOnly) startAiEstimate();
  });
}
