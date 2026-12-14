# Live performance benchmark

The matched Unreal viewport benchmark has not run. A live host sample confirmed the
RTX 2050 reports 4,096 MiB dedicated capacity, 51 °C, 8.57 W and a 1,575 MHz
graphics clock. It was sampled with no Unreal Editor process observed, so it
cannot establish scene FPS, Unreal VRAM residency or optimization savings.

## Capture conditions

Use a disposable scene with a native Landscape, dense vegetation, repeated props,
rocks, buildings, PBR textures, several lights and streamable regions. Hold the
camera traversal, output resolution, scene contents, shader warm-up, engine build
and background workload constant. Capture at least three repetitions per profile
where feasible. Record internal resolution and the actual settings applied per run.

Measure A as original settings, B as Eco, C as Balanced and D as Adaptive.
Use E to verify that the original settings were restored and capture a matched
quality reference. Compare editor viewport captures consistently. Keep any
packaged-game measurements in a separate run.

Use engine frame captures for frame times, with a contiguous window of at least
100 valid observations per trial. `uccb.benchmark.frame_statistics` computes
average FPS, 1% low and median, p95 and p99 frame time. Capture host metrics with
`python -m uccb.capture`. NVIDIA readings are device-wide. Process budget fields
stay unavailable until a verified in-process DXGI sampler supplies them.

Once genuine matched trials exist, run
`python -m uccb.benchmark --rendering trials.csv`. The rendering mode requires
three matched trials per A–D condition and distinct quality-profile labels.
Missing measurements remain null. Preserve the original captures and screenshots
in addition to the summary. E restoration verification is a separate receipt.
