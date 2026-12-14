# UCCB 2.0 baseline audit

Checkpoint recorded December 14, 2026 before implementation changes.

| Component | Baseline status | Evidence or gap |
| --- | --- | --- |
| Job manifests, archive validation, staging, pause and retry | Locally verified | Existing ledger, protocol and worker tests pass under normal Windows access. |
| Colab CPU and CUDA recipes | Live verified for bounded recipes | CPU crate and terrain, L4 CUDA PBR fields and synthetic neural texture. See LIVE_COLAB_CPU.md. |
| Official Colab MCP | Partial | Local server tooling exists. Authenticated end-to-end execution from Antigravity is unverified. The artifact transport test could not import its module. |
| Antigravity registration | Partial | Fifteen tool schemas discovered. An authenticated cloud-to-Unreal Antigravity workflow is unverified. |
| Unreal import | Live verified for native smoke cases | Isolated Unreal 5.8.4 imported OBJ and PNG. Native Landscape, PBR assembly and bridge-driven import remain open. |
| Host telemetry | Live verified for device-wide GPU and host RAM | RTX 2050 with 4,096 MiB, driver 621.47, and 16,887,582,720 bytes of usable physical RAM. CPU registry reports i5-11400H. No running Unreal Editor process was observed. Process-specific memory and viewport frame capture remain unverified. |
| Rendering controls | Partial | Live isolated D3D12 effects-quality change and restoration. Construction, Preview and Playtest controller verified with an isolated adapter. |
| Asset optimization | Partial | CPU regular-grid LOD timings recorded. General mesh, proxies and full streaming pipeline remain open. |
| Account control | Locally verified | Local profile isolation and recovery tests pass. Two live browser profiles and provider-session recovery remain open. |
| Performance | Not certified | No identical-scene measurements for baseline, Eco, Balanced, Adaptive or Cinematic restoration. Existing benchmark helper uses earlier A/B equivalence rules. |
| Release | Partial | Installation and contract checks have local evidence. Public CI, redistribution review and complete release acceptance remain open. |

## Test baseline

The baseline run reported 25 passing tests and one import error. The failing test references the missing `uccb.colab_artifact` module. The contract drift check passed. The initial sandboxed run also hit temporary SQLite and MCP subprocess restrictions, which the normal Windows run resolved.

## Git reconciliation

The kit itself is a standalone workspace. The separate publishing checkout has 58 tracked files at `4223210`. Public main previously verified at `06a7a70b709efe1cc5b661f371c604bf975196d6` contains 57 files. The saved publish script asserts that the sole tree difference was the omission of `.github/workflows/check.yml`. Public GitHub returned zero workflows. Use the separate publishing checkout for local main checkpoints and preserve the kit and public branch independently.

## Subsequent Unreal API probe

A new Unreal 5.8.4 commandlet process observed the unsaved `/Temp/Untitled_0.Untitled`
world in a disposable project and exited with zero errors and warnings. The
project contained zero saved maps and assets. Python exposes heightmap import
onto an existing Landscape from a render target, but did not expose
`LandscapeEditorSubsystem`. Python exposes viewport size, camera control,
and viewport invalidation. This probe used NullRHI and did not create terrain,
render frames, or verify control of an existing editor session.
