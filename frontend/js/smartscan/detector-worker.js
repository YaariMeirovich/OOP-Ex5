// Smart scan: finds people in one small picture, inside this device. The picture never leaves the browser.
// YOLOX-Nano on ONNX Runtime Web (see docs/smartscan/model.md). Only for guidance, never for the count.
"use strict";

const SIDE = 416;          // the model's input is a square of this side
const STRIDES = [8, 16, 32];
const VALUES = 85;         // per cell: x, y, width, height, "something is here", 80 classes (person is the first)
const MIN_SCORE = 0.3;     // see docs/smartscan/model.md
const MAX_OVERLAP = 0.45;  // two boxes that overlap more than this are the same person
const GREY = 114;          // the padding YOLOX was trained with

const input = new Float32Array(3 * SIDE * SIDE);
let session = null, context = null;

async function download(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${answer.status} ${url}`);
  return answer.arrayBuffer();
}

// The file is stored compressed. A server that adds "Content-Encoding: gzip" makes the browser open it already,
// so the first bytes decide and not the name.
async function unzip(buffer) {
  const [first, second] = new Uint8Array(buffer, 0, 2);
  if (first !== 0x1f || second !== 0x8b) return buffer;
  return new Response(new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

async function load({ base, version }) {
  const url = path => new URL(path, base).href + version;
  importScripts(url("vendor/onnxruntime/ort.wasm.min.js"));
  const [wasm, model] = await Promise.all([
    download(url("vendor/onnxruntime/ort-wasm-simd-threaded.wasm.gz")).then(unzip), download(url("vendor/yolox/yolox_nano.onnx"))]);
  Object.assign(ort.env.wasm, { numThreads: 1, proxy: false, wasmBinary: wasm,
                                wasmPaths: { mjs: url("vendor/onnxruntime/ort-wasm-simd-threaded.js") } });
  session = await ort.InferenceSession.create(new Uint8Array(model), { executionProviders: ["wasm"] });
  ort.env.wasm.wasmBinary = undefined;  // 15 MB that are not needed again
  await infer();  // the first run is slower than the others, and shows that the model really works here
}

function pixelsOf(bitmap, width, height) {
  context = context || new OffscreenCanvas(SIDE, SIDE).getContext("2d", { willReadFrequently: true });
  context.drawImage(bitmap, 0, 0, width, height);
  return context.getImageData(0, 0, width, height).data;
}

// YOLOX expects the picture in the top left corner, blue-green-red, 0-255, one colour after the other.
function fill(pixels, width, height) {
  input.fill(GREY);
  const plane = SIDE * SIDE;
  for (let y = 0, from = 0; y < height; y++) {
    for (let x = 0, to = y * SIDE; x < width; x++, to++, from += 4) {
      input[to] = pixels[from + 2];
      input[to + plane] = pixels[from + 1];
      input[to + 2 * plane] = pixels[from];
    }
  }
}

async function infer() {
  const tensor = new ort.Tensor("float32", input, [1, 3, SIDE, SIDE]);
  const outputs = await session.run({ [session.inputNames[0]]: tensor });
  const output = outputs[session.outputNames[0]];
  const values = output.data;
  output.dispose();
  tensor.dispose();
  return values;
}

// Every cell of the three grids proposes one box, relative to the cell. Returned as fractions of the real picture.
function people(values, width, height) {
  const found = [];
  let at = 0;
  for (const stride of STRIDES) {
    const cells = SIDE / stride;
    for (let row = 0; row < cells; row++) {
      for (let column = 0; column < cells; column++, at += VALUES) {
        const score = values[at + 4] * values[at + 5];
        if (!(score >= MIN_SCORE)) continue;
        const x = (values[at] + column) * stride, y = (values[at + 1] + row) * stride;
        const halfW = Math.exp(values[at + 2]) * stride / 2, halfH = Math.exp(values[at + 3]) * stride / 2;
        const part = (value, size) => Math.min(1, Math.max(0, value / size));
        const left = part(x - halfW, width), top = part(y - halfH, height);
        const box = { x: left, y: top, w: part(x + halfW, width) - left, h: part(y + halfH, height) - top, score };
        if (box.w > 0 && box.h > 0) found.push(box);
      }
    }
  }
  found.sort((a, b) => b.score - a.score);
  const kept = [];
  for (const box of found) if (kept.every(other => overlap(box, other) <= MAX_OVERLAP)) kept.push(box);
  return kept;
}

function overlap(a, b) {
  const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
  return w > 0 && h > 0 ? w * h / (a.w * a.h + b.w * b.h - w * h) : 0;
}

async function detect({ bitmap, pixels, width, height }) {
  const start = performance.now();
  try {
    fill(pixels || pixelsOf(bitmap, width, height), width, height);
  } finally {
    if (bitmap) bitmap.close();
  }
  const found = people(await infer(), width, height);
  return { people: found, ms: performance.now() - start };
}

onmessage = async ({ data }) => {
  try {
    postMessage({ ok: true, result: await (data.base ? load(data) : detect(data)) });
  } catch (error) {
    postMessage({ ok: false, error: String(error && error.message || error) });
  }
};
