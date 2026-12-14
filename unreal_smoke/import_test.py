"""Run inside UnrealEditor-Cmd for the UCCB smoke project only."""
import hashlib
import json
from pathlib import Path

import unreal

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path())).resolve()
project_dir = project.parent
if project.name != "UCCBVerification.uproject" or not (project_dir / "uccb-import.json").is_file():
    raise RuntimeError("Expected isolated UCCB verification project")
plan = json.loads((project_dir / "uccb-import.json").read_text(encoding="utf-8"))
created = []
for item in plan:
    source = Path(item["file"])
    if hashlib.sha256(source.read_bytes()).hexdigest() != item["sha256"]:
        raise ValueError("Source checksum changed")
    destination = item["destination"]
    if not destination.startswith("/Game/CloudGenerated/") or unreal.EditorAssetLibrary.does_directory_exist(destination):
        raise ValueError("Unexpected or occupied destination")
    task = unreal.AssetImportTask()
    for key, value in dict(filename=str(source), destination_path=destination, automated=True,
                           replace_existing=False, replace_existing_settings=False, save=False).items():
        task.set_editor_property(key, value)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    objects = task.get_objects()
    if len(objects) != 1:
        raise RuntimeError(f"Expected one imported asset for {source.name}, got {len(objects)}")
    asset = objects[0]
    if asset.get_class().get_name() != item["class"]:
        raise RuntimeError(f"Unexpected Unreal class: {asset.get_class().get_name()}")
    created.append(dict(filename=source.name, object=asset.get_path_name(),
                        unreal_class=asset.get_class().get_name()))
receipt = project_dir / "uccb-receipt.json"
with receipt.open("x", encoding="utf-8") as stream:
    json.dump(created, stream, indent=2)
unreal.log(f"UCCB imported {len(created)} transient assets")
