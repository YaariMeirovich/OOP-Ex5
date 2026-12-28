// Smart scan: where people are in the picture of the camera, to guide the person who holds it (edges, small far rows).
// Never a count. Everything runs in a worker on this device; nothing is downloaded before load().
const DETECTOR_SIDE = 416;                // the same as in detector-worker.js
const DETECTOR_SLOW = { ms: 1500, runs: 3 };  // so many slow runs in a row, and guidance goes on without it
const DETECTOR_STUCK_MS = 10000;

function detectorSupported() {
  // The smallest module that uses SIMD: ONNX Runtime has no version without it.
  const simd = new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11]);
  return typeof Worker === "function" && typeof WebAssembly === "object" && WebAssembly.validate(simd)
    && typeof DecompressionStream === "function" && typeof createImageBitmap === "function";
}

function createPersonDetector({ base = "/static/", timeout = 30000 } = {}) {
  const VERSION = "?v=13";
  let state = "idle", reason = null, worker = null, loading = null, slow = 0;
  let settle = null;  // ends the one request that is waiting, with its answer or with null

  function stop(next, why) {
    state = next;
    reason = why;
    if (worker) { worker.onmessage = worker.onerror = null; worker.terminate(); }
    worker = null;
    if (settle) settle(null);
  }

  function ask(message, transfer, limit, late) {
    return new Promise(resolve => {
      const timer = setTimeout(() => stop("off", late), limit);
      settle = answer => { clearTimeout(timer); settle = null; resolve(answer); };
      worker.postMessage(message, transfer);
    });
  }

  async function start() {
    if (!detectorSupported()) { stop("off", "unsupported"); return false; }
    state = "loading";
    slow = 0;
    try {
      const root = new URL(base, location.href);
      worker = new Worker(new URL("js/smartscan/detector-worker.js" + VERSION, root));
      worker.onmessage = ({ data }) => data.ok ? settle && settle(data) : stop("off", "failed");
      worker.onerror = event => { event.preventDefault(); stop("off", "failed"); };
      if (!await ask({ base: root.href, version: VERSION }, [], timeout, "failed")) return false;
    } catch (_error) {
      stop("off", "failed");
      return false;
    }
    state = "ready";
    return true;
  }

  // A browser without OffscreenCanvas makes the small picture here instead of in the worker.
  function pixelsOf(bitmap, width, height) {
    const canvas = Object.assign(document.createElement("canvas"), { width, height });
    const context = canvas.getContext("2d");
    context.drawImage(bitmap, 0, 0, width, height);
    return context.getImageData(0, 0, width, height).data;
  }

  return {
    get state() { return state; },
    get reason() { return reason; },

    load() {
      if (state === "idle") loading = start();
      return state === "off" ? Promise.resolve(false) : loading;
    },

    // The bitmap belongs to the detector from here on: it is closed also when the answer is null.
    async detect(bitmap) {
      if (state !== "ready" || settle || !bitmap.width) { bitmap.close(); return null; }
      const scale = Math.min(DETECTOR_SIDE / bitmap.width, DETECTOR_SIDE / bitmap.height);
      const width = Math.max(1, Math.floor(bitmap.width * scale)), height = Math.max(1, Math.floor(bitmap.height * scale));
      let answer;
      if (typeof OffscreenCanvas === "function") {
        answer = await ask({ bitmap, width, height }, [bitmap], DETECTOR_STUCK_MS, "slow");
      } else {
        const pixels = pixelsOf(bitmap, width, height);
        bitmap.close();
        answer = await ask({ pixels, width, height }, [pixels.buffer], DETECTOR_STUCK_MS, "slow");
      }
      if (!answer) return null;
      slow = answer.result.ms > DETECTOR_SLOW.ms ? slow + 1 : 0;
      if (slow >= DETECTOR_SLOW.runs) stop("off", "slow");
      return answer.result;
    },

    // Safe at any moment. After it load() may start again, unless this device was found unfit.
    close() {
      if (state !== "off") stop("idle", null);
    }
  };
}
