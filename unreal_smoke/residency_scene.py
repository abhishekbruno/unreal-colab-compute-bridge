"""Attach generated texture assets to disposable lab actors without saving."""
import hashlib
import json
import re

import unreal


def materials(folder):
    source_root = folder / "uccb-residency-textures"
    with (source_root / "manifest.json").open(encoding="utf-8") as stream:
        sources = json.load(stream)
    if len(sources) != 8:
        raise ValueError("Expected eight bounded procedural textures")
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    editing = unreal.MaterialEditingLibrary
    destination = "/Game/UCCBResidency"
    if unreal.EditorAssetLibrary.does_directory_exist(destination):
        raise RuntimeError("The texture destination must be new")
    generated, metadata = [], []
    for index, source in enumerate(sources):
        if not re.fullmatch(r"UCCBResidency[0-9]{2}\.png", source["file"]):
            raise ValueError("Unexpected procedural source name")
        file = source_root / source["file"]
        if file.is_symlink():
            raise ValueError("Source must be a local generated file")
        with file.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != source["sha256"]:
                raise ValueError("Source digest changed")
        task = unreal.AssetImportTask()
        for key, value in dict(filename=str(file), destination_path=destination,
                               automated=True, replace_existing=False, save=False).items():
            task.set_editor_property(key, value)
        tools.import_asset_tasks([task])
        objects = task.get_objects()
        if len(objects) != 1 or not isinstance(objects[0], unreal.Texture2D):
            raise RuntimeError("Expected a single transient Texture2D")
        texture = objects[0]
        if texture.get_editor_property("never_stream"):
            raise RuntimeError("Generated texture is not eligible for streaming")
        material = tools.create_asset(f"M_UCCBResidency{index:02}", destination, unreal.Material,
                                      unreal.MaterialFactoryNew())
        if material is None:
            raise RuntimeError("Material creation failed")
        expression = editing.create_material_expression(material, unreal.MaterialExpressionTextureSample)
        expression.set_editor_property("texture", texture)
        if not editing.connect_material_property(expression, "RGB", unreal.MaterialProperty.MP_BASE_COLOR):
            raise RuntimeError("Texture material connection failed")
        editing.recompile_material(material)
        generated.append(material)
        metadata.append(dict(source, object=texture.get_path_name(), never_stream=False))
    return generated, metadata
