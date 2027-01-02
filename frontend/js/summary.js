const SUMMARY_STAGES = {  // [start %, end %, label]
  queued:       [35, 38, 'Starting'],
  sending:      [38, 50, 'Sending the video to Gemini'],
  processing:   [50, 60, 'Gemini is processing the video'],
  transcribing: [60, 80, 'Gemini is writing the transcript'],
  summarizing:  [80, 91, 'Gemini is writing the summary'],
  checking:     [91, 98, 'Gemini is checking the summary'],
  waiting:      [0, 0, 'Gemini is busy. We try again in a minute']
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

// A recording that was chosen for one lecture is never summarized into another.
let recordingOf = null;
const openLectureKey = () => currentUser && lectureKey();
function forgetRecording() {
  recordingOf = openLectureKey();
  byId('summary-video-file').value = byId('summary-video-url').value = '';
  byId('video-drop-name').textContent = 'Choose a video file';
}

let summaryOpening = 0;  // an answer for an earlier opening of the same lecture is dropped
function resetSummaryPanel() {
  summaryOpening += 1;
  if (recordingOf !== openLectureKey()) forgetRecording();
  clearTimeout(summaryPollTimer);
  savedSummaryText = '';
  byId('summary-editor').value = '';
  byId('ai-summary-text').textContent = 'Loading summary…';
  ['transcript-summary-box', 'video-summary-progress', 'lecture-transcript'].forEach(id => byId(id).classList.add('hidden'));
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
    showTranscript(sessionId, data.has_transcript);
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

// It can be long, so it is loaded only when the lecturer opens it.
function showTranscript(sessionId, exists) {
  const box = byId('lecture-transcript'), text = byId('transcript-text');
  box.classList.toggle('hidden', !exists);
  box.open = false;
  text.replaceChildren();
  box.ontoggle = async () => {
    if (!box.open || text.childElementCount) return;
    try {
      const data = await api(`/api/sessions/${sessionId}/transcript`);
      if (sessionId !== currentSessionId) return;
      byId('transcript-partial').classList.toggle('hidden', data.complete);
      text.dir = directionOf(data.text);
      text.replaceChildren(...(data.text || '').split(/\n+/).filter(Boolean).map(line => {
        const [, time, words] = /^\[([\d:]+)\]\s*(.*)$/.exec(line) || [null, '', line], row = makeNode('p');
        if (time) row.append(Object.assign(userText('time', '', time), {dir: 'ltr'}));
        row.append(userText('span', '', words));
        return row;
      }));
    } catch (error) { showToast(error.message, true); }
  };
}

// The recording is not needed again: also after a summary that failed.
async function summarizeFromTranscript(button) {
  const sessionId = currentSessionId;
  button.disabled = true;
  try {
    await api(`/api/sessions/${sessionId}/summarize-transcript`, {method: 'POST'});
    if (sessionId === currentSessionId) pollSummaryJob(sessionId);
  } catch (error) { showToast(error.message, true); }
  finally { button.disabled = false; }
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
  const button=byId('summarize-video-button'), sessionId=currentSessionId;button.disabled=true;
  status.textContent='';
  const {ok,data,bar}=await requestWithProgress({url:`/api/sessions/${sessionId}/summarize-video`, body,
    holder:byId('video-summary-progress'), uploadLabel:'Uploading video', uploadOnly:true});
  if (!ok) { button.disabled=false; showToast(data.detail,true); return; }
  if (sessionId===currentSessionId) pollSummaryJob(sessionId, bar);  // else the lecturer went on: the page shows the progress when it opens again
  else button.disabled=false;
}

function pollSummaryJob(sessionId, bar = null) {
  clearTimeout(summaryPollTimer);
  bar = bar || createProgress(byId('video-summary-progress'));
  const button = byId('summarize-video-button');
  button.disabled = true;
  let reached = 0;
  const tick = async () => {
    if (sessionId !== currentSessionId) return;
    try {
      const job = await api(`/api/sessions/${sessionId}/summary-job`);
      if (sessionId !== currentSessionId) return;  // the page shows another lecture now
      if (job.state === 'running') {
        const [from, to, label] = SUMMARY_STAGES[job.stage] || SUMMARY_STAGES.queued;
        const expected = {transcribing: 180, summarizing: 90}[job.stage] || 40;   // seconds; longer videos take longer
        // While we wait for Gemini, and when the stage begins again after that, the bar never goes back.
        const pct = reached = Math.max(reached, job.stage === 'waiting' ? 0 : from + (to - from) * (1 - Math.exp(-(job.stage_elapsed || 0) / expected)));
        bar.set(pct, `${label}… ${Math.round(pct)}% · ${Math.floor(job.elapsed / 60)}:${String(Math.round(job.elapsed % 60)).padStart(2,'0')} elapsed`);
        summaryPollTimer = setTimeout(tick, 2000);
        return;
      }
      button.disabled = false;
      if (job.state === 'done') {
        bar.done('✓ Summary ready · 100%');
        forgetRecording();
        await loadSessionSummary();
        showToast('✓ Lecture summary saved. Students were notified.');
      } else if (job.state === 'error') {
        bar.fail('✕ ' + job.error);
        await loadSessionSummary();  // the transcript may have been saved
        showToast(job.error, true);
      } else {  // the server started again, and it forgot the work
        bar.fail('✕ The site was updated in the middle of the summary. Start it again.');
        await loadSessionSummary();
      }
    } catch (e) { if (currentUser) summaryPollTimer = setTimeout(tick, 4000); }
  };
  tick();
}

async function resumeSummaryJobIfRunning() {
  if (!currentUser || currentUser.role !== 'lecturer' || !currentSessionId) return;
  try {
    const sessionId = currentSessionId, opening = summaryOpening;
    const job = await api(`/api/sessions/${sessionId}/summary-job`);
    if (sessionId !== currentSessionId || opening !== summaryOpening) return;
    if (job.state === 'running') pollSummaryJob(sessionId);
    else if (job.state === 'error' && !savedSummaryText) createProgress(byId('video-summary-progress')).fail('✕ ' + job.error);  // it failed while nobody looked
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
    showToast(text ? '✓ Summary saved. Students can read it now.' : '✓ The summary was removed');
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
