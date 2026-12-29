# SmartScan: the person detector

During a scan, a small model in the browser marks where people are in the camera picture. The [guide](how-it-works.md#how-it-is-built) uses these places only for the framing:

- somebody is cut at an edge, or so near that this is not a view of the class
- nobody was found yet, so the camera may not point at the class. After 8 seconds the scan goes on anyway
- at least six people were found and even the smallest is large, so the stop of the back rows is not needed

**The boxes are never counted, shown as a number or sent anywhere.** Without the detector the scan works, with less guidance.

## What was chosen

| What | MediaPipe Tasks Vision 1.5.0 | **ONNX Runtime Web 1.31.1 + YOLOX-Nano** |
|---|---|---|
| Licence | Apache-2.0 | MIT (runtime), Apache-2.0 (model, by Megvii) |
| Sends data to others | Yes, metrics about use and performance | No |
| Decision | Rejected | Used |

The `README.md` of MediaPipe says: "MediaPipe Tasks APIs send metrics about the performance and utilization of the APIs in your app to Google". A page that opens a camera in a class should not do that.

Our detector downloads files only from this site, and a browser test checks that. The sources and checksums are in [vendor/onnxruntime](../../frontend/vendor/onnxruntime/README.md) and [vendor/yolox](../../frontend/vendor/yolox/README.md).

## How it works

- The model runs in a worker, on the processor and on one thread.
- The picture is shrunk to fit in 416x416 pixels.
- Of the 80 classes of the model only "person" is read, with a score of at least 0.3. This is also the default of the YOLOX demo. The guide uses boxes from 0.35.
- When two boxes overlap by more than 0.45, only the better one stays.
- The detector turns itself off after three slow runs in a row (over 1.5 seconds each), or after 10 seconds without an answer.

## Measured

In the development container (4 shared cores, headless Chromium 159), 60 runs on a 1280x720 picture:

| What | Result |
|---|---|
| First download | 7.5 MB |
| Load, from the same machine | 0.7 to 0.9 seconds |
| One picture | Median 79 ms, 95% under 93 ms |
| Memory | About 100 to 140 MB more while the detector is loaded |

**These are not phone numbers.** No real phone was measured, so the detector measures itself and turns itself off on a slow device.

## Limits

- **It misses small, distant people.** In a 1280x720 picture with copies of one portrait, the copies of 200 pixels were found, 3 of 28 were found at 120 pixels, and none at 80 pixels or less.
- **It can also find too many:** 9 boxes for the 8 copies of 200 pixels.
- **The lowest score is a compromise.** At 0.15 there were false boxes, and at 0.4 only 5 of the 8 large copies stayed.
- These checks used one portrait on a plain wall. They say nothing about a real class, with heads seen from behind, desks and laptops.
- The model learned from the COCO pictures, and may find some people less well than others. This was not checked.
