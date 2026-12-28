# YOLOX-Nano, ONNX (Apache-2.0, Megvii)

Finds people in the picture of the camera during a smart scan. Loaded only by `js/smartscan/detector-worker.js`.

- Source: https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx, not changed
- `yolox_nano.onnx`: 3,659,407 bytes, sha256 `c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d`
- `LICENSE` comes from https://github.com/Megvii-BaseDetection/YOLOX (Copyright (c) 2021-2022 Megvii Inc. All rights reserved.)
- Input `images` 1x3x416x416, output `output` 1x3549x85, 80 COCO classes; only "person" is used.
