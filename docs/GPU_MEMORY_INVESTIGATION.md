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

## Repeated switching

The next disposable process produced 11 trial windows. DXGI local-segment
peaks are in MiB.

| Cycle | Baseline | Eco | Balanced | Restored |
| --- | ---: | ---: | ---: | ---: |
| 1 | 797.06 | 802.27 | 908.77 | 908.77 |
| 2 | 908.77 | 908.77 | 908.77 | 908.77 |
| 3 | 908.77 | 908.77 | 1,337.89 | Unavailable |

The first two cycles plateaued at the elevated allocation. The third cycle
ended after the disposable world changed during restoration. Its receipt
records restoration failure and the editor shut down. This run reproduces
retention after a profile switch, with a different magnitude than the earlier
210 MiB increase. The fresh-process controls use less memory than the warm
process and the existing samples do not distinguish cache, delayed release,
or another resource-lifetime cause. No leak has been established.

## Individual settings

One bounded D3D12 run on the primitive scene applied shadows, screen
percentage, then effects, with the order generated from seed 42. Each
adjustment had eight seconds of warm-up, eight seconds of measurement and
its own restored-baseline window. Average, peak and final reported local
memory were equal within every window of this run.

| Window | Average, peak and final memory (MiB) |
| --- | ---: |
| Baseline | 938.89 |
| Shadow quality 3 → 1 | 938.89 |
| Restored | 938.89 |
| Manual viewport screen percentage 65 | 938.89 |
| Restored | 938.89 |
| Effects quality 3 → 1 | 940.39 |
| Restored | 940.39 |

Unreal verified restoration of the console settings. The disposable lab
saved zero maps or assets. No control reduced resident memory on this
workload. The 1.50 MiB increase persisted through the final measured
window. This single run does not identify the resource class or explain
the earlier spikes. A prior attempt aborted during an initial viewport
resize and produced no valid window. The lab now restarts the initial
warm-up after a size change, with a bounded setup period.
