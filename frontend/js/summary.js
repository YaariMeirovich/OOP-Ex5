const SUMMARY_STAGES = {  // [start %, end %, label]
  queued:      [35, 38, 'Starting'],
  sending:     [38, 55, 'Sending the video to Gemini'],
  processing:  [55, 72, 'Gemini is processing the video'],
  summarizing: [72, 97, 'Gemini is writing the summary']
};
let summaryPollTimer = null;

/* Text that was typed and not saved: {person and lecture: {text, base}}. It survives a reload and is cleared at sign-out.
   base is the saved summary it was typed on, so the server can tell when somebody changed that summary meanwhile. */
const DRAFTS_KEY = 'smartclass-summary-drafts';
let summaryDrafts = {};
try { summaryDrafts = JSON.parse(sessionStorage.getItem(DRAFTS_KEY)) || {}; } catch (e) {}
let savedSummaryText = '';  // the base of what is in the editor now

function keepSummaryDraft(key, text, base) {
  if (text === base) delete summaryDrafts[key]; else summaryDrafts[key] = {text, base};
  try { sessionStorage.setItem(DRAFTS_KEY, JSON.stringify(summaryDrafts)); } catch (e) {}
}
const hasSummaryDraft = () => Object.keys(summaryDrafts).some(key => key.startsWith(`${currentUser.email}:`));
function forgetSummaryDrafts() {
  summaryDrafts = {};
  try { sessionStorage.removeItem(DRAFTS_KEY); } catch (e) {}
}

function resetSummaryPanel() {
  clearTimeout(summaryPollTimer);
  savedSummaryText = '';
  byId('summary-editor').value = '';
  byId('ai-summary-text').textContent = 'Loading summary…';
  ['transcript-summary-box', 'video-summary-progress'].forEach(id => byId(id).classList.add('hidden'));
  byId('video-summary-status').textContent = '';
  byId('summarize-video-button').disabled = serverFeatures.gemini === false;
}

async function loadSessionSummary() {
  const sessionId = currentSessionId;
  try {
    const data = await api(`/api/sessions/${sessionId}/summary`);
    if (sessionId !== currentSessionId) return;
    const summary = data.summary || '';
    if (summary) byId('ai-summary-text').innerHTML = `<div data-no-translate>${renderSummaryText(summary)}</div>`;
    else byId('ai-summary-text').textContent = currentUser.role === 'lecturer' ? 'Write a summary below and press “Save summary” so that students see it.'
      : 'The summary will appear here after the lecturer publishes it.';
    SCAfter.figure('summary', summary ? '✓' : '–');
    const editor = byId('summary-editor');
    if (editor.value === savedSummaryText) {  // never replace text the lecturer is typing
      const draft = summaryDrafts[lectureKey()] || {text: summary, base: summary};
      editor.value = draft.text;
      savedSummaryText = draft.base;
    }
    editor.dir = directionOf(editor.value);
    byId('transcript-summary-box').classList.toggle('hidden', !data.transcript_summary);
    byId('transcript-summary-text').innerHTML = renderSummaryText(data.transcript_summary);
  } catch (error) {
    if (sessionId === currentSessionId && !savedSummaryText) byId('ai-summary-text').textContent = 'Unable to load summary.';
  }
}

async function generateVideoSummary() {
  const status=byId('video-summary-status');
  const video=byId('summary-video-file').files[0];
  const url=byId('summary-video-url').value.trim();
  if (!video && !url) {status.textContent='Choose a video or paste a public YouTube URL.';return;}
  if (video && video.size>500*1024*1024) {status.textContent=`This video is ${(video.size/1048576).toFixed(0)} MB — the limit is 500 MB. Compress it or upload a shorter part.`;return;}
  const body=new FormData();
  body.append('video_url',url);
  if (video) body.append('file',video);
  const button=byId('summarize-video-button');button.disabled=true;
  status.textContent='';
  const {ok,data,bar}=await requestWithProgress({url:`/api/sessions/${currentSessionId}/summarize-video`, body,
    holder:byId('video-summary-progress'), uploadLabel:'Uploading video', uploadOnly:true});
  if (!ok) { button.disabled=false; showToast(data.detail,true); return; }
  pollSummaryJob(currentSessionId, bar);
}

function pollSummaryJob(sessionId, bar = null) {
  clearTimeout(summaryPollTimer);
  bar = bar || createProgress(byId('video-summary-progress'));
  const button = byId('summarize-video-button');
  button.disabled = true;
  const tick = async () => {
    if (sessionId !== currentSessionId) { button.disabled = false; return; }
    try {
      const job = await api(`/api/sessions/${sessionId}/summary-job`);
      if (job.state === 'running') {
        const [from, to, label] = SUMMARY_STAGES[job.stage] || SUMMARY_STAGES.queued;
        const expected = job.stage === 'summarizing' ? 90 : 40;   // seconds; longer videos take longer
        const pct = from + (to - from) * (1 - Math.exp(-(job.stage_elapsed || 0) / expected));
        bar.set(pct, `${label}… ${Math.round(pct)}% · ${Math.floor(job.elapsed / 60)}:${String(Math.round(job.elapsed % 60)).padStart(2,'0')} elapsed`);
        summaryPollTimer = setTimeout(tick, 2000);
        return;
      }
      button.disabled = false;
      if (job.state === 'done') {
        bar.done('✓ Summary ready · 100%');
        byId('summary-video-file').value = '';
        await loadSessionSummary();
        showToast('✓ Lecture summary saved. Students were notified.');
      } else if (job.state === 'error') {
        bar.fail('✕ ' + job.error);
        showToast(job.error, true);
      }
    } catch (e) { if (currentUser) summaryPollTimer = setTimeout(tick, 4000); }
  };
  tick();
}

async function resumeSummaryJobIfRunning() {
  if (!currentUser || currentUser.role !== 'lecturer' || !currentSessionId) return;
  try {
    const sessionId = currentSessionId;
    const job = await api(`/api/sessions/${sessionId}/summary-job`);
    if (job.state === 'running' && sessionId === currentSessionId) pollSummaryJob(sessionId);
  } catch (e) { console.warn('Summary status unavailable:', e); }
}

byId('summary-editor').addEventListener('input', ({target}) => {
  target.dir = directionOf(target.value);
  keepSummaryDraft(lectureKey(), target.value, savedSummaryText);
});

let savingSummary = false;  // a second press while saving would meet its own text as somebody else's change
async function saveSessionSummary() {
  if (savingSummary) return;
  const editor = byId('summary-editor'), sent = editor.value, text = sent.trim(), key = lectureKey();
  const url = `/api/sessions/${currentSessionId}/summary`, stillHere = () => currentUser && key === lectureKey();
  savingSummary = true;
  try {
    await api(url, {method: 'POST', json: {text, seen: savedSummaryText}});
    if (!stillHere()) return keepSummaryDraft(key, '', '');
    savedSummaryText = text;
    if (editor.value === sent) editor.value = text;  // otherwise more was typed while saving
    keepSummaryDraft(key, editor.value, text);
    await loadSessionSummary();
    showToast('✓ Summary saved. Students can read it now.');
  } catch (error) {
    if (error.code === 'CHANGED' && stillHere()) {  // the new summary is shown, and pressing Save again replaces it knowingly
      const latest = (await api(url).catch(() => ({}))).summary;
      if (latest !== undefined && stillHere()) {
        savedSummaryText = latest || '';
        keepSummaryDraft(key, editor.value, savedSummaryText);
        await loadSessionSummary();
      }
    }
    showToast(error.message, true);
  } finally { savingSummary = false; }
}

// One direction for the whole text, so a Hebrew line that starts with an English word keeps its order.
function directionOf(text) {
  const count = letters => (String(text || '').match(letters) || []).length;
  const hebrew = count(/[\u0590-\u05ff]/g), latin = count(/[a-z]/gi);
  return hebrew + latin === 0 ? 'auto' : hebrew * 2 >= latin ? 'rtl' : 'ltr';
}

// Lecture summaries come from Gemini as light Markdown: headings, bullets, bold. Escape first, then format.
function renderSummaryText(text) {
  const inline = (s) => escapeHtml(s).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`([^`]+)`/g, '<code>$1</code>');
  const out = [], dir = directionOf(text); let list = null;
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null; } };
  String(text || '').split(/\r?\n/).forEach(raw => {
    const line = raw.trim();
    let m;
    if (!line) { closeList(); return; }
    if ((m = line.match(/^#{1,6}\s+(.*)$/))) { closeList(); out.push(`<h4 dir="${dir}">${inline(m[1])}</h4>`); return; }
    if ((m = line.match(/^[-*•]\s+(.*)$/))) { if (list !== 'ul') { closeList(); out.push(`<ul dir="${dir}">`); list = 'ul'; } out.push(`<li>${inline(m[1])}</li>`); return; }
    if ((m = line.match(/^\d+[.)]\s+(.*)$/))) { if (list !== 'ol') { closeList(); out.push(`<ol dir="${dir}">`); list = 'ol'; } out.push(`<li>${inline(m[1])}</li>`); return; }
    closeList(); out.push(`<p dir="${dir}">${inline(line)}</p>`);
  });
  closeList();
  return out.join('');
}
