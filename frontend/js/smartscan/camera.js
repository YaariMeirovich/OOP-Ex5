/* The live camera of the smart scan: opening it, its real zoom steps, and one full still picture.
   It never records and it never asks for the microphone. */
function createScanCamera(video, {ended = () => {}} = {}) {
  const MAX_BYTES = 12 * 1024 * 1024;  // the limit of the server for one photo
  const ZOOMS = [1, 1.5, 2], ERRORS = {NotAllowedError: 'blocked', SecurityError: 'blocked', NotFoundError: 'missing',
    OverconstrainedError: 'missing', NotReadableError: 'busy', AbortError: 'busy'};
  let stream = null, track = null, run = 0;
  let zooms = [], base = null, step = 0, queue = Promise.resolve();
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const problem = code => Object.assign(new Error(code), {code});
  const settings = () => track?.getSettings?.() || {};

  // The camera may need a moment until it reports the new zoom. The answer is what it really does, not what was asked.
  async function applyZoom(value) {
    const mine = track;
    if (!mine) return false;
    try { await mine.applyConstraints({advanced: [{zoom: value}]}); } catch (error) { return false; }
    for (let i = 0; i < 6 && mine === track; i++) {
      if (Math.abs(settings().zoom - value) <= Math.max(step, 0.01)) return true;
      await wait(60);
    }
    return false;
  }

  async function readZooms() {
    zooms = []; base = null; step = 0;
    const {zoom} = track.getCapabilities?.() || {}, now = settings().zoom;
    if (!zoom || !(zoom.max > zoom.min) || !Number.isFinite(now)) return;
    step = zoom.step || 0;
    base = now;
    if (now > zoom.min + step / 2 && await applyZoom(zoom.min)) base = zoom.min;  // counting needs the widest view
    if (!track) return;
    const exact = value => (step ? zoom.min + Math.round((value - zoom.min) / step) * step : value);
    ZOOMS.forEach(times => {
      const value = times === 1 ? base : Number(exact(base * times).toFixed(4));
      if (value >= zoom.min && value <= zoom.max && zooms.every(other => value - other.value > Math.max(step / 2, 0.01))) zooms.push({label: times, value});
    });
    if (zooms.length < 2) zooms = [];
  }

  const camera = {
    async start() {
      camera.stop();
      const mine = run;
      if (!window.isSecureContext) throw problem('insecure');
      if (!navigator.mediaDevices?.getUserMedia) throw problem('missing');
      let opened;
      try {
        opened = await navigator.mediaDevices.getUserMedia({audio: false,
          video: {facingMode: {ideal: 'environment'}, width: {ideal: 2560}, height: {ideal: 1440}}});
      } catch (error) { throw problem(ERRORS[error?.name] || 'failed'); }
      if (mine !== run) { opened.getTracks().forEach(one => one.stop()); throw problem('stopped'); }  // closed while the browser was asking
      stream = opened;
      track = stream.getVideoTracks()[0];
      if (!track) { camera.stop(); throw problem('missing'); }
      track.addEventListener('ended', () => { if (mine === run) ended(); });  // stop() below never fires it
      video.srcObject = stream;
      await Promise.race([video.play().catch(() => {}), wait(5000)]);
      for (let i = 0; i < 100 && mine === run && !video.videoWidth; i++) await wait(50);
      if (mine !== run) throw problem('stopped');
      if (!video.videoWidth) { camera.stop(); throw problem('failed'); }
      await readZooms().catch(() => { zooms = []; });
      if (mine !== run) throw problem('stopped');
    },

    stop() {
      run += 1;
      stream?.getTracks().forEach(one => one.stop());
      stream = track = null;
      zooms = []; base = null;
      video.srcObject = null;
    },

    // A camera that looks at the person is shown like a mirror. The still itself is never turned over.
    get mirrored() {
      const {facingMode} = settings();
      return facingMode ? facingMode === 'user' : Boolean(track) && !matchMedia('(pointer: coarse)').matches;
    },
    get zooms() { return zooms; },
    get level() { return base === null ? null : settings().zoom; },
    get zoomed() { return base !== null && settings().zoom > base + Math.max(step / 2, 0.01); },

    // One change at a time, in the order of the presses.
    zoomTo(value) {
      if (!zooms.some(zoom => zoom.value === value)) return Promise.resolve(false);
      const mine = run;
      const done = queue.then(() => mine === run && applyZoom(value)).catch(() => false);
      queue = done;
      return done;
    },

    // The whole picture of the camera in its own size, exactly what the screen shows. null when judge(canvas) refuses it.
    async still(judge = () => true) {
      const mine = run, canvas = document.createElement('canvas');
      canvas.width = video.videoWidth; canvas.height = video.videoHeight;
      if (!track || !canvas.width) throw problem('failed');
      try {
        canvas.getContext('2d').drawImage(video, 0, 0);
        if (!judge(canvas)) return null;
        for (const quality of [0.92, 0.8, 0.6]) {
          const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', quality));
          if (mine !== run) throw problem('stopped');
          if (!blob) break;
          if (blob.size < MAX_BYTES) return blob;
        }
        throw problem('failed');
      } finally { canvas.width = canvas.height = 0; }
    }
  };
  return camera;
}
