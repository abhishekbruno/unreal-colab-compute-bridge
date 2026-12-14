"""Read-only import plan for operator use with the existing Unreal bridge."""
from pathlib import Path

from starter.protocol import canonical, sha
from uccb.validation import MAX_BYTES


def plan_import(ledger, job_id, identity):
    # Identity is supplied by the operator from the existing bridge. Execution stays blocked
    # until an adapter can obtain it itself and check the same session immediately before import.
    required = {"project", "engine", "world", "session"}
    if not isinstance(identity, dict) or set(identity) != required or any(
        not isinstance(value, str) or not 1 <= len(value) <= 512 for value in identity.values()
    ):
        raise ValueError("Require complete project, engine, world and session identity")
    project = Path(identity["project"])
    if not project.is_absolute() or project.suffix.lower() != ".uproject":
        raise ValueError("Require a canonical Unreal project path")
    attempt = ledger.status(job_id)[-1]
    if attempt["state"] != "VERIFIED":
        raise ValueError("Require verified source files")
    result = attempt["result"]
    folder = ledger.root / "staging" / attempt["worker_id"] / result["archive_sha256"]
    target = f"/Game/CloudGenerated/{job_id}"
    on_disk = project.parent / "Content" / "CloudGenerated" / job_id
    if on_disk.exists() or on_disk.is_symlink():
        raise ValueError("Destination already exists")
    assets = []
    for name, digest in sorted(result["files"].items()):
        path = folder / name
        if path.is_symlink() or path.resolve().parent != folder:
            raise ValueError("Unexpected staged file path")
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or sha(data) != digest:
            raise ValueError("Staged file changed")
        if name == "source.obj":
            continue
        if name == "heightmap.png":
            kind, options = "landscape_heightmap", {"manual_only": True, "height_bits": 16}
        elif name.endswith(".obj"):
            kind, options = "static_mesh", {"source_units": "meters", "source_up": "Z"}
        else:
            kind = "texture"
            options = {"srgb": name == "base_color.png", "normal_map": name == "normal.png"}
        assets.append(dict(source=str(path), sha256=digest, bytes=len(data), kind=kind,
                           package=None if kind == "landscape_heightmap" else f"{target}/{path.stem}",
                           options=options))
    plan = dict(project_identity=identity, identity_attested_by="operator",
                verified_archive_sha256=result["archive_sha256"], destination=target,
                no_overwrite=True, save=False, place_actors=False, assets=assets,
                size_parameter=attempt["spec"]["size"])
    return dict(plan, plan_digest=sha(canonical(plan)))
