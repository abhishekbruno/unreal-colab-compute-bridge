# Texture residency in the disposable PerformanceLab

The texture fixture generates eight distinct deterministic RGB textures
at 1K, 2K and 4K, checks every SHA-256 before import, and builds transient
materials used on the existing mesh layout. No original assets are used
or changed. The generated assets remain unsaved.

At the end of each timed window the lab records `ListTextures STREAMING -CSV`
and `rhi.DumpMemory`. The texture report separates Unreal's per-texture
current dimensions and KiB from DXGI process memory. It also exposes
streaming membership, format and reported mip count. The RHI log has
individual resource categories, including vertex and index buffer memory
and UAV texture memory. Its aggregate is not a DXGI residency measurement.

Run `python -m uccb.residency_report LAB_LOG` to inspect the fixture's
texture results. The dashboard accepts `--resource-log LAB_LOG` alongside
the optional `--benchmark LAB_RECEIPT` to display the historical results.

## Editor mip-bias control

The first live D3D12 comparison imported all eight textures. Unreal listed
all eight as streaming members and kept them at 256×256, totaling
384 KiB in every window. Process DXGI peaks were 1,056.30 MiB in Baseline,
1,056.30 MiB in Memory Saving and 1,056.55 MiB after restoration.
The lab verified restoration and saved zero maps or assets.

The installed streaming implementation forces global mip bias to zero
while running in the editor and gates its VRAM pool limiting setting on
the same editor check. Console readback alone therefore cannot verify
those effects in an editor viewport. A standalone test requires its own
presentation capture, and the texture fixture is not the final Landscape
or World Partition workload.

## Releasing fixture pins

A separate editor process pinned the eight generated textures using only their
disposable mesh components. Unreal reported 34,304 KiB for those textures in
Baseline, after clearing the component flags, and after restoring the flags.
DXGI local usage held at 1,004.93 MiB for all three measured windows.
Setting readback and restoration passed, and the lab saved zero assets or maps.
The flags changed successfully, but the textures did not release resident
mips within the observed window. The reason for that retention is unresolved.
Absolute DXGI readings between the two processes are not a paired comparison.
