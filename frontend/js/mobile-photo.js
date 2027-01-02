/* The page a lecturer opens on a phone (mobile-photo.html): one photo of the class, sent with the key from the QR code. */
const get = id => document.getElementById(id);
const link = new URLSearchParams(location.hash.slice(1)), session = link.get('s'), token = link.get('t');
const ANSWER_MS = 6 * 60 * 1000;  // the same patience as the lecturer page
let sending = false;

function say(title, text, ok) {
  const box = document.createElement('div'), strong = document.createElement('strong'), p = document.createElement('p');
  box.className = `checkin-card-msg ${ok ? 'ok' : 'problem'}`;
  strong.textContent = title; p.textContent = text;
  box.append(strong, p);
  get('phone-message').replaceChildren(box);
  if (!SmartScan.isOpen()) box.scrollIntoView({behavior: 'smooth', block: 'nearest'});  // nothing moves under the scan
}

let classPhoto = null;
function update() {
  const chosen = Boolean(classPhoto?.file);
  get('phone-send-box').classList.toggle('hidden', !chosen);
  get('phone-send').disabled = sending || !chosen || !get('phone-consent').checked;
}
classPhoto = createClassPhoto(get('phone-photo'), {changed: update,
  problem: text => { if (text) say('This photo cannot be used', text); else get('phone-message').replaceChildren(); }});
classPhoto.clear();
get('phone-consent').onchange = update;
const nameTab = () => { document.title = `${SC_I18N.t('Class photo')} · SmartClass Live`; };
get('phone-language').onclick = () => { SC_I18N.toggle(); nameTab(); };
document.addEventListener('DOMContentLoaded', nameTab);

// The one request with a photo, for a chosen file and for the guided camera, which gives its own photo.
async function sendPhoto({signal, photo = null} = {}) {
  if (sending) return {ok: false, status: 0, data: {code: 'BUSY', detail: 'Another photo is being counted now. Wait a moment and try again.'}};
  const button = get('phone-send'), form = new FormData(), stop = new AbortController();
  const late = setTimeout(() => stop.abort('late'), ANSWER_MS), cancel = () => stop.abort('cancelled');
  if (signal) signal.addEventListener('abort', cancel, {once: true});
  form.append('files', photo || classPhoto.file);
  form.append('consent', 'true');
  sending = true; classPhoto.lock(true);
  button.textContent = 'Sending and counting…';
  get('phone-message').replaceChildren();
  let answer;
  try {
    const response = await fetch(`/api/sessions/${encodeURIComponent(session)}/photos`, {method: 'POST', body: form, headers: {'X-Photo-Token': token}, signal: stop.signal});
    const data = await response.json().catch(() => ({})), {detail} = data;
    if (!response.ok) data.detail = typeof detail === 'string' ? detail : (detail && detail.message) || 'Please check the photo and try again.';
    answer = {ok: response.ok, status: response.status, data: {...data, code: detail && detail.code}};
  } catch (error) {
    answer = {ok: false, status: 0, data: stop.signal.reason === 'late' ? {code: 'TIMEOUT', detail: 'The server took too long to answer. Try again'}
      : {code: 'OFFLINE', detail: 'Check your internet connection and try again.'}};
  }
  clearTimeout(late);
  if (signal) signal.removeEventListener('abort', cancel);
  sending = false;
  button.textContent = 'Estimate the number of people';
  classPhoto.lock(false);
  if (answer.ok && !photo) classPhoto.showPoints(answer.data.points);
  if (stop.signal.reason !== 'cancelled') sayAnswer(answer);
  return answer;
}

function sayAnswer({ok, data}) {
  if (ok) say('✓ Sent to the lecturer', 'The estimate is on the lecturer\'s screen.', true);
  else say(data.code === 'OFFLINE' ? 'No connection to SmartClass' : 'The photo was not counted', data.detail);
}
get('phone-send').onclick = () => sendPhoto();

/* ---- The guided camera (js/smartscan), and the same request ---- */
let gemini = true;
get('smartscan-open').onclick = event => SmartScan.open({phone: true, opener: event.currentTarget, canSend: () => gemini,
  byHand: () => say('Count by hand', "Type the number on the lecturer's screen.", true),
  send: (photo, {signal}) => sendPhoto({signal, photo})});
fetch('/api/health').then(answer => answer.json()).then(health => {
  gemini = health.gemini !== false;
  get('smartscan-entry').classList.toggle('hidden', health.smartscan !== true);
  get('smartscan-open').disabled = !gemini;
  if (!gemini) get('smartscan-note').textContent = 'This starts to work when the site has a Gemini key. Until then, count by hand.';
}).catch(() => {});  // without an answer a file can still be chosen

if (!/^\d+$/.test(session || '') || !token) {
  get('phone-form').classList.add('hidden');
  say('This link is not complete', "Scan the phone code on the lecturer's screen again.");
}
