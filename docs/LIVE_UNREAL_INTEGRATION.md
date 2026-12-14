# PerformanceLab

`unreal_smoke/performance_lab.py` is a preliminary live viewport fixture for a
disposable project named `UCCB_PerformanceLab.uproject`. It requires an
`uccb-lab.json` marker, an untitled world, a live viewport, D3D12 and a current
`lab.log` in the same directory. Run with the installed Unreal Editor and
`-ExecutePythonScript`, using forward slashes in the script path on Windows.

The fixture spawns 145 primitive mesh actors and a movable directional light.
It records the observed viewport size, engine world, PID, camera route and
quality settings. The comparison exercises Baseline, Eco, Balanced and
Restored in a single disposable editor process. It verifies console setting
readback, aborts on dangerous local budget pressure and attempts restoration
on failure. The fixture keeps its generated actors in an unsaved world.

This fixture is a preliminary smoke workload. Native imported Landscape,
representative tiered content, effective internal resolution verification,
matched screenshots, Adaptive and certified frame timing remain pending.
