# UCCB Control Center

From the UCCB checkout, run `python -m uccb.dashboard --root .uccb-data` and open
`http://127.0.0.1:8768/`. Stop the service with Ctrl+C. The optional
`--port` and `--interval` arguments select the port and sampling interval.
Use `--benchmark PATH` to display a historical PerformanceLab JSON receipt.

The service reads the existing UCCB database in SQLite read-only mode. Each
sample combines host CPU/RAM counters, existing NVIDIA telemetry, the latest
50 local job attempts and up to 50 ledger events. Stream readers share a
collector and the dashboard suspends its stream while the tab is hidden.
The utilization graph retains 60 observations. No backend is launched by
loading the page on another device.

The service binds to IPv4 loopback, rejects unexpected Host and Origin values
and exposes only read-only routes. Rendering controls are disabled until
there is a verified live editor adapter. Live Colab status, progress
percentages, Unreal import status, presented FPS and per-process GPU memory
remain unavailable on the dashboard until their live producers are connected.
The historical table labels Slate separately from presented FPS.

## Rendering control scope

- Immediate controls include verified viewport screen percentage and effects
  or shadow quality settings. Treat these as rendering workload controls
  until measurements show a residency change.
- Memory controls include texture residency, development proxies and
  eligible streaming regions. They require separate before-and-after
  measurements and project-aware restore operations.
- Restart-dependent settings require operator authorization and review of
  unsaved projects. The Control Center does not launch an editor restart.
