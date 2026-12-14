"""Run a preliminary viewport comparison in the disposable PerformanceLab."""
import csv
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import time

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from uccb.benchmark import frame_statistics
from uccb.dxgi import adapter_luid, process_memory

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path())).resolve()
folder = project.parent
if project.name != "UCCB_PerformanceLab.uproject" or not (folder / "uccb-lab.json").is_file():
    raise RuntimeError("Expected the disposable PerformanceLab project")
config = json.loads((folder / "uccb-lab.json").read_text(encoding="utf-8-sig"))
cycles = config.get("cycles", 1)
if type(cycles) is not int or not 1 <= cycles <= 3:
    raise ValueError("PerformanceLab supports one to three cycles")
control = config.get("fresh_control")
isolate = config.get("isolate_settings", False)
residency = config.get("texture_residency", False)
release_pins = residency and config.get("release_fixture_pins", False)
if residency and (isolate or control or cycles != 1):
    raise ValueError("Texture residency requires its dedicated one-cycle comparison")
if control not in (None, "baseline", "eco", "balanced") or control and cycles != 1:
    raise ValueError("A fresh-process control requires one selected profile")
if (folder / "preliminary.json").exists():
    raise RuntimeError("Use a fresh lab directory for each run")

editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
level_editor = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
world = editor.get_editor_world()
world_name = world.get_path_name() if world else ""
if not world_name.startswith("/Temp/Untitled"):
    raise RuntimeError("Expected a new unsaved editor world")
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
viewport = editor.get_level_viewport_size()
if viewport.x < 100 or viewport.y < 100:
    raise RuntimeError("A live level viewport is required")

system = unreal.SystemLibrary
profiles = {
    "baseline": {},
    "eco": {"r.Editor.Viewport.ScreenPercentageMode.RealTime": 0,
            "r.Editor.Viewport.ScreenPercentage": 65, "sg.ShadowQuality": 1, "sg.EffectsQuality": 1},
    "balanced": {"r.Editor.Viewport.ScreenPercentageMode.RealTime": 0,
                 "r.Editor.Viewport.ScreenPercentage": 80, "sg.ShadowQuality": 2, "sg.EffectsQuality": 2},
}
if isolate:
    profiles.update({
        "screen_percentage_only": {"r.Editor.Viewport.ScreenPercentageMode.RealTime": 0,
                                   "r.Editor.Viewport.ScreenPercentage": 65},
        "shadows_only": {"sg.ShadowQuality": 1},
        "effects_only": {"sg.EffectsQuality": 1},
    })
if residency and not release_pins:
    profiles = {"baseline": {}, "memory_saving": {
        "r.Streaming.MipBias": 2, "r.Streaming.UsePerTextureBias": 0}}
elif release_pins:
    profiles = {"baseline": {}, "memory_saving": {}}
keys = sorted(set().union(*profiles.values()))


def read_cvar(key):
    if key == "r.Streaming.MipBias":
        return system.get_console_variable_float_value(key)
    return system.get_console_variable_int_value(key)


original = {key: read_cvar(key) for key in keys}
changes = []
if not residency and not 25 <= original["r.Editor.Viewport.ScreenPercentage"] <= 200:
    raise RuntimeError("Editor viewport screen-percentage control unavailable")


def cvars(values):
    if editor.get_editor_world() != world:
        raise RuntimeError("World changed during the trial")
    for key, value in values.items():
        previous = read_cvar(key)
        if previous != value:
            before = process_memory(*luid)
            system.execute_console_command(world, f"{key} {value}")
            changes.append(dict(utc=datetime.now(timezone.utc).isoformat(), setting=key,
                                original=previous, requested=value, before=before,
                                immediately_after=process_memory(*luid)))
        if read_cvar(key) != value:
            raise RuntimeError(f"Could not verify {key}")


def spawn_mesh(mesh, x, y, z, scale):
    actor = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z))
    actor.static_mesh_component.set_static_mesh(mesh)
    actor.set_actor_scale3d(unreal.Vector(*scale))
    return actor


cube = unreal.load_asset("/Engine/BasicShapes/Cube")
sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
if cube is None or sphere is None:
    raise RuntimeError("Engine primitives unavailable")

log = (folder / "lab.log").read_text(encoding="utf-8", errors="replace")
chosen = re.findall(r"Chosen D3D12 Adapter Id = (\d+)", log)
if not chosen:
    raise RuntimeError("The lab must run with D3D12 and a dedicated log")
hardware = re.findall(
    rf"Found D3D12 adapter {chosen[-1]}: (.*?) \(VendorId: ([0-9a-fA-F]+), DeviceId: ([0-9a-fA-F]+)",
    log,
)
if len(set(hardware)) != 1 or not hardware:
    raise RuntimeError("Could not identify the selected D3D12 adapter")
name, vendor, device = hardware[-1]
luid = adapter_luid(name, int(vendor, 16), int(device, 16))
(folder / "dxgi-startup.json").write_text(json.dumps({
    "utc": datetime.now(timezone.utc).isoformat(),
    "adapter": name,
    "world": world_name,
    "local": process_memory(*luid),
    "shared": process_memory(*luid, shared=True),
}, indent=2), encoding="utf-8")

resident_materials, texture_metadata = [], []
eligible_components = []
if residency:
    from unreal_smoke.residency_scene import materials

    resident_materials, texture_metadata = materials(folder)
spawn_mesh(cube, 0, 0, -55, (32, 32, 1))
for i in range(12):
    for j in range(12):
        x, y = (i - 5.5) * 225, (j - 5.5) * 225
        height = 1 + ((i * 3 + j * 7) % 9) / 2
        if (i + j) % 3:
            actor = spawn_mesh(cube, x, y, 50 * height, (1.4, 1.4, height))
        else:
            actor = spawn_mesh(sphere, x, y, height * 21, (0.85, 0.85, height * 0.6))
        if resident_materials:
            actor.static_mesh_component.set_material(0, resident_materials[(i * 12 + j) % len(resident_materials)])
            if len(eligible_components) < len(resident_materials):
                eligible_components.append(actor.static_mesh_component)
light = actors.spawn_actor_from_class(
    unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(pitch=-42, yaw=30))
light.get_component_by_class(unreal.DirectionalLightComponent).set_mobility(unreal.ComponentMobility.MOVABLE)

manifest = {
    "tier": "texture residency fixture" if residency else "preliminary primitives",
    "source_textures": texture_metadata,
    "mesh_actors": 145,
    "movable_directional_lights": 1,
    "camera": {"path": "orbit", "radius_cm": 2500, "height_cm": 1250, "measurement_seconds": 8},
    "viewport": [viewport.x, viewport.y],
    "world": world_name,
    "pid": os.getpid(),
    "adapter": name,
    "profiles": profiles,
    "original": original,
    "fresh_control": control,
    "release_fixture_pins": release_pins,
}
if residency:
    manifest["streaming_settings"] = {key: read_cvar(key) for key in (
        "r.TextureStreaming", "r.Streaming.PoolSize", "r.Streaming.MipBias",
        "r.Streaming.UsePerTextureBias", "r.Streaming.LimitPoolSizeToVRAM")}
(folder / "scene-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
results, frames, samples = [], [], []
if residency:
    order = ["baseline", "memory_saving", "restored"]
elif isolate:
    if control or cycles != 1:
        raise ValueError("Isolated settings require a single cycle and no fresh control")
    settings = ["screen_percentage_only", "shadows_only", "effects_only"]
    random.Random(42).shuffle(settings)
    order = ["baseline"] + [item for setting in settings for item in (setting, "restored")]
else:
    order = [control] if control else ["baseline", "eco", "balanced", "restored"] * cycles
started = time.perf_counter()
setup_deadline = started + 45
last_sample = 0
handle = None


def set_fixture_pins(enabled):
    if editor.get_editor_world() != world:
        raise RuntimeError("World changed before fixture pin action")
    if enabled:
        memory = process_memory(*luid)
        if memory["budget_bytes"] <= 0 or memory["used_bytes"] >= 0.75 * memory["budget_bytes"]:
            raise RuntimeError("Too little headroom to pin the eight disposable textures")
    for component in eligible_components:
        if component.get_editor_property("force_mip_streaming") != enabled:
            component.set_editor_property("force_mip_streaming", enabled)
        if component.get_editor_property("force_mip_streaming") != enabled:
            raise RuntimeError("Could not verify fixture streaming pin")


def finish(error=None):
    restoration = None
    try:
        cvars(original)
        if release_pins:
            set_fixture_pins(True)
        restoration = True
    except Exception as failure:
        restoration = str(failure)
    finally:
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.EditorPythonScripting.set_keep_python_script_alive(False)
    with (folder / "preliminary-frames.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["cycle", "trial", "utc", "pid", "source", "interval_ms"])
        for outcome in results:
            writer.writerows(outcome.pop("frames"))
    summary = {"manifest": manifest, "trials": results, "setting_changes": changes,
               "restored": restoration, "error": error}
    (folder / "preliminary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def tick(delta):
    global started, last_sample, viewport
    try:
        now = time.perf_counter()
        current_size = editor.get_level_viewport_size()
        if (current_size.x, current_size.y) != (viewport.x, viewport.y):
            if results or frames or now >= setup_deadline or min(current_size.x, current_size.y) < 100:
                raise RuntimeError("Viewport resized during the trial")
            viewport = current_size
            manifest["viewport"] = [viewport.x, viewport.y]
            (folder / "scene-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            started = now
        if not 0 < delta < 10:
            raise RuntimeError("Invalid Slate tick interval")
        elapsed = now - started
        profile = order[len(results)]
        phase = min(1, max(0, (elapsed - 8) / 8)) * math.tau
        editor.set_level_viewport_camera_info(
            unreal.Vector(2500 * math.cos(phase), 2500 * math.sin(phase), 1250),
            unreal.Rotator(pitch=-25, yaw=180 + math.degrees(phase)),
        )
        level_editor.editor_invalidate_viewports()
        if elapsed < 8:
            return
        stamp = datetime.now(timezone.utc).isoformat()
        cycle = 1 if isolate else len(results) // 4 + 1
        frames.append([cycle, profile, stamp, os.getpid(), "Unreal Slate post-tick delta", delta * 1000])
        if elapsed - last_sample >= 1:
            local = process_memory(*luid)
            shared = process_memory(*luid, shared=True)
            samples.append(dict(utc=stamp, elapsed_seconds=elapsed, local=local, shared=shared))
            if local["budget_bytes"] <= 0 or local["used_bytes"] >= 0.95 * local["budget_bytes"]:
                raise RuntimeError("Stopped at the local GPU memory safety threshold")
            last_sample = elapsed
        if elapsed < 16:
            return
        summary = frame_statistics(row[-1] for row in frames) if len(frames) >= 100 else None
        results.append(dict(profile=profile, cycle=cycle, frame_count=len(frames), frames=frames.copy(),
                            first_sample_utc=frames[0][2], last_sample_utc=frames[-1][2],
                            slate_tick_statistics=summary, memory=samples.copy()))
        if residency:
            unreal.log(f"UCCB resource diagnostic start: {profile}")
            system.execute_console_command(world, "ListTextures STREAMING -CSV")
            system.execute_console_command(world, "rhi.DumpMemory")
            unreal.log(f"UCCB resource diagnostic end: {profile}")
        frames.clear()
        samples.clear()
        if len(results) == len(order):
            finish()
            return
        cvars(original | profiles.get(order[len(results)], {}))
        if release_pins:
            set_fixture_pins(order[len(results)] != "memory_saving")
        started = time.perf_counter()
        last_sample = 0
    except Exception as exc:
        finish(str(exc))


cvars(original | profiles.get(control, {}))
if release_pins:
    set_fixture_pins(True)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
handle = unreal.register_slate_post_tick_callback(tick)
