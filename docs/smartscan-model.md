# Smart scan: the person detector

During a smart scan, a small model in the browser marks where people are in the camera picture. The guide uses the places for three things
only: a person is cut at an edge of the picture, somebody is so near that this is not a view of the class, or people hide each other and
another angle may help. It cannot notice that people are small or far away, because the model does not find them. The step of the back rows is therefore
left out only when enough people were found and even the smallest is large. **The boxes are never counted, never shown as a number and
never sent anywhere.** The estimate still comes from the photos that the lecturer sends, and the lecturer's own headcount decides.
Without the detector (old browser, failed download, slow device) the scan works, with less guidance.

## What was chosen

| | MediaPipe Tasks Vision 1.5.0 | **ONNX Runtime Web 1.31.1 + YOLOX-Nano** |
|---|---|---|
| Licence | Apache-2.0 | MIT (runtime), Apache-2.0 (model, by Megvii) |
| Sends data to others | Yes, metrics about use and performance | No |
| Decision | Rejected | Used |

MediaPipe processes pictures on the device, but the privacy notice in its own `README.md` says: "MediaPipe Tasks APIs send metrics about the
performance and utilization of the APIs in your app to Google", and asks the app to get consent for it. Its `vision_bundle.mjs` contains the
address `https://odml.pa.googleapis.com/v1/log`. A page that opens a camera in a class should not do that.

The detector asks only this site for files, and the browser tests check that. The files, their sources, licences and checksums are in
`frontend/vendor/onnxruntime/` and `frontend/vendor/yolox/`. The licences were read in the repositories of the two projects. The model was
trained by its authors on the COCO pictures; no COCO picture is in this repository.

## How it works

- `detector.js` starts one worker, only when `load()` is called. `detector-worker.js` downloads the runtime and the model and runs both.
- One thread, on the processor. The site needs no cross-origin isolation headers and no graphics card.
- The wasm file is stored compressed (3.8 MB instead of 14.8 MB) and the worker opens it. It looks at the first bytes, so it also works
  behind a server that opens the file on the way.
- The picture is made to fit in 416x416, in the top left corner, with grey (114) around it, as blue-green-red values from 0 to 255 without
  normalisation. This is what the YOLOX code does. On the test portrait, ONNX Runtime for Python with the YOLOX steps gave the same box and
  score (0.93), to two digits.
- Of the 80 classes only "person" is read: score = object x person, at least 0.3. Of two boxes that overlap more than 0.45, only the better one stays.
- One picture at a time. Three runs in a row over 1.5 seconds, or one without an answer for 10 seconds, turn it off.
- Needs WebAssembly SIMD, `DecompressionStream`, `Worker` and `createImageBitmap`. Otherwise nothing is downloaded.

## Measured

In the development container (4 shared cores, headless Chromium 159, server on the same machine), 60 runs on a 1280x720 picture:

| | |
|---|---|
| Download, first time | 7.5 MB (runtime 3.9 MB, model 3.7 MB). Later the browser asks whether the files changed |
| Load, from the same machine, with one trial run | 0.7 to 0.9 seconds |
| One picture | median 79 ms, 95% under 93 ms |
| Memory of the page's process | about 100 to 140 MB more while loaded; given back after `close()` |

**These are not phone numbers.** Chromium's 4x processor slowdown made the page's main thread 3.9 times slower, but not the worker:
for a worker it answers "Operation is only supported for pages, not workers". So a slow phone could not be imitated here, and a real one was
not measured. That is why the detector measures itself and turns itself off.

## Limits

- **Small, distant people are missed.** The picture shrinks to 416 pixels, so a row at the back of a hall is only a few pixels high. With copies
  of the test portrait in a 1280x720 picture, 200 pixel copies were found, 3 of 28 at 120 pixels, and none at 80 pixels or less. No box does not
  mean no people, and the guide must not read it that way.
- **It can also find too many**: 9 boxes for the 8 copies of 200 pixels. One more reason never to count them.
- **The threshold.** At 0.15 the 120 pixel copies gave 19 boxes instead of 3 and a wrong box appeared in a group of three; at 0.4 the
  120 pixel copies disappeared and only 5 of the 8 large ones stayed. None of the values found the copies of 80 pixels. 0.3 is also the default of the YOLOX
  demo. A false person at an edge would send the lecturer to move the phone for nothing, so it is not lower.
- These checks use one portrait and copies of it on a plain wall. They show that the code reads the model correctly. They say nothing about
  how well it works in a real class, with heads seen from behind, desks and laptops.
- The model learned from COCO, and may find some people less well than others. This was not checked.
