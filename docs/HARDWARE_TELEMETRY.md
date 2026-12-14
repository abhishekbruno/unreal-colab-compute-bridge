# Unreal process GPU telemetry

PerformanceLab reads the chosen adapter's name, vendor ID and device ID from
the current Unreal D3D12 log. The sampler resolves a unique DXGI adapter LUID
and calls `IDXGIAdapter3::QueryVideoMemoryInfo` inside Unreal. It records the
calling PID and reports local and non-local segment budget and current usage
in bytes. Host NVIDIA measurements remain device-wide.

The first in-process receipt on the RTX 2050 recorded a local budget of
3,531,289,396 bytes and local usage of 714,895,360 bytes. Non-local usage was
257,835,008 bytes. These are startup observations from the disposable editor.

The initial lab captures viewport callback timing via Slate. Presented-frame
timing, game/render/GPU thread timing, texture pool pressure and streaming hitches
still require the engine profiler. Device temperature and host CPU/RAM are
available through the existing external capture tool.
