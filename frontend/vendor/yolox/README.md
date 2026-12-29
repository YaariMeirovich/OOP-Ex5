# YOLOX-Nano, ONNX (Apache-2.0, Megvii)

This model finds people in the camera picture during a scan with [SmartScan](../../../docs/smartscan/model.md). Only `js/smartscan/detector-worker.js` loads it.

- Source: https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx, not changed
- `yolox_nano.onnx`: 3,659,407 bytes, sha256 `c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d`
- `LICENSE` comes from https://github.com/Megvii-BaseDetection/YOLOX (Copyright (c) 2021-2022 Megvii Inc. All rights reserved.)
- Input `images` 1x3x416x416, output `output` 1x3549x85, 80 COCO classes. Only "person" is used
