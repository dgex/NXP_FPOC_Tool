# Recipe: ML inference (eIQ)

- SDK queries: `S sdk find "eiq"`, `S sdk find "tflm"`, `S sdk find "neutron"`, `S sdk find "label image"`.
- Base: the SDK eIQ example closest to the model type (image classification, keyword spotting,
  anomaly). MCX N: models converted for the Neutron NPU with the eIQ toolkit; RT: TFLM on Cortex-M7.
- Plan: sensor/camera/mic pins from the matching board demo (proven routes).
- Integrate: run the example unchanged first (proves toolchain + memory layout), then swap the
  model file and labels; keep tensor arena placement from the example.
- Pitfalls: arena/model size vs RAM regions (`MEM` lines of `S build`), model ops not supported by
  the NPU converter (falls back to CPU = slow), input preprocessing mismatch (scale/zero-point).
- Acceptance: console `label=<x> score=0.\d+ time=\d+ms` with known test inputs.
