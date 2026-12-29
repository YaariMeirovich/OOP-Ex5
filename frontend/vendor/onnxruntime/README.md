# ONNX Runtime Web 1.31.1 (MIT, Microsoft)

This library runs the person detector of [SmartScan](../../../docs/smartscan/model.md) in the browser. Only `js/smartscan/detector-worker.js` loads it.

- Source: https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-1.31.1.tgz, folder `package/dist`
  (sha256 `bdccdb9fbb9ab537247c0c734e9b1d2b1b338b4f2a09faa58f0dc1cfa27c312c`)
- `LICENSE` and `ThirdPartyNotices.txt.gz` come from the tag `v1.31.1` of https://github.com/microsoft/onnxruntime

| File here | In the package | Bytes | sha256 |
|---|---|---|---|
| `ort.wasm.min.js` | the same | 53,796 | `b8a78c408c40da65fdc8ba0846f7b2948e92a4c6d6b23cc8e4165e428ad95443` |
| `ort-wasm-simd-threaded.js` | `ort-wasm-simd-threaded.mjs`, same content | 24,738 | `30ed0b5cd1182ede931fea448afb567d4dc705ec957af09f108a2be5f770dac3` |
| `ort-wasm-simd-threaded.wasm.gz` | `ort-wasm-simd-threaded.wasm`, `gzip -9 -n` | 3,799,557 | `ff3ceb5edf9744c42bf1467c8fe7d23c42b571ab7ada82a0dcdbad635964c3f9` |

The unpacked wasm has 14,848,852 bytes, sha256 `4b884c203b0fa48d057be3332c65513ff85aa3c5bddd6946acc0fab7ecda001d`.

We changed only the form of two files, not their content:

- The module is called `.js` and not `.mjs`. A browser refuses a module without a JavaScript type, and the type of `.mjs` depends on the
  computer of the server.
- The wasm file is compressed, and the worker unpacks it.
