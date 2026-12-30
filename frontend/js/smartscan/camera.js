/* The live camera of the class photo: opening it at its widest view, and one full still picture.
   It never records and it never asks for the microphone. */
function createScanCamera(video, {ended = () => {}} = {}) {
  const MAX_BYTES = 12 * 1024 * 1024;  // the limit of the server for one photo
  const ERRORS = {NotAllowedError: 'blocked', SecurityError: 'blocked', NotFoundError: 'missing',
    OverconstrainedError: 'missing', NotReadableError: 'busy', AbortError: 'busy'};
  let stream = null, track = null, run = 0;
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const problem = code => Object.assign(new Error(code), {code});
  const settings = () => track?.getSettings?.() || {};

  // The camera may need a moment until it reports the new zoom. The answer is what it really does, not what was asked.
  async function applyZoom(value, step) {
    const mine = track;
    if (!mine) return false;
    try { await mine.applyConstraints({advanced: [{zoom: value}]}); } catch (error) { return false; }
    for (let i = 0; i < 20 && mine === track; i++) {
      if (Math.abs(settings().zoom - value) <= Math.max(step, 0.01)) return true;
      await wait(60);
    }
    return false;
  }

  // Counting needs the widest view. A camera that refuses stays as it is.
  async function widest() {
    const {zoom} = track.getCapabilities?.() || {}, now = settings().zoom;
    if (zoom && zoom.max > zoom.min && now > zoom.min + (zoom.step || 0) / 2) await applyZoom(zoom.min, zoom.step || 0);
  }

  const open = video => navigator.mediaDevices.getUserMedia({audio: false, video: {...video, width: {ideal: 2560}, height: {ideal: 1440}}});
  const any = {facingMode: {ideal: 'environment'}};

  const camera = {
    // wanted: the camera that was chosen before, or null. When it is not connected any more, another one opens.
    async start(wanted = null) {
      camera.stop();
      const mine = run;
      if (!window.isSecureContext) throw problem('insecure');
      if (!navigator.mediaDevices?.getUserMedia) throw problem('missing');
      let opened;
      try {
        opened = await (wanted ? open({deviceId: {exact: wanted}}).catch(error => {
          if (ERRORS[error?.name] !== 'missing' || mine !== run) throw error;
          return open(any);
        }) : open(any));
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
      await widest().catch(() => {});
      if (mine !== run) throw problem('stopped');
    },

    stop() {
      run += 1;
      stream?.getTracks().forEach(one => one.stop());
      stream = track = null;
      video.srcObject = null;
    },

    get id() { return settings().deviceId || null; },
    // Every camera that is connected. Browsers tell the names only after the person allowed a camera.
    async list() {
      const devices = await navigator.mediaDevices?.enumerateDevices?.() || [];
      return devices.filter(({kind, deviceId}) => kind === 'videoinput' && deviceId).map(({deviceId, label}) => ({id: deviceId, label}));
    },
    // The front camera of a phone is shown like a mirror. A camera of a computer points at the class, so left has to stay left.
    // The still itself is never turned over.
    get mirrored() { return settings().facingMode === 'user' && matchMedia('(pointer: coarse)').matches; },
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
