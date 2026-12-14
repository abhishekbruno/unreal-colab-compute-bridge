# RTX 2050 memory investigation

The earlier PerformanceLab receipt showed peaks of approximately 814 MiB
in Baseline and 1,024 MiB after settings restoration. These are sampled DXGI
local-segment values from Unreal itself. The 210 MiB difference is unexplained.

The first repeated-switch experiment captured one Baseline, Eco and Balanced
window before a viewport size change invalidated the trial. Peak usage was
1,016.29, 981.96 and 1,246.49 MiB, respectively. The old size guard also
blocked settings restoration. The disposable editor exited and saved no maps
or assets. The lab now aborts measurements after a resize and attempts
restoration independently, provided the world identity remains the same.
It uses the installed Level Editor subsystem instead of a deprecated viewport
invalidation call that raised a warning in the editor.

The lab supports fresh-process controls and one to three same-process cycles.
Its receipt can record immediate DXGI samples around individual setting writes.
These immediate samples do not resolve asynchronous resource allocation or
release. The test does not identify which GPU allocations account for the
growth or establish a leak.

Two subsequent fresh-process controls used a 1,906 × 904 viewport and a
reported local budget of 3,367.70 MiB. Baseline peaked at 796.68 MiB and Eco
peaked at 735.89 MiB. Both restored verified console settings. This single
pair represents a 60.79 MiB (7.6%) difference on the primitive workload.
It does not establish repeatability or representative-scene savings.
