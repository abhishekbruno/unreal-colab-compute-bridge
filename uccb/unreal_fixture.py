"""Build an isolated import fixture using verified synthetic CPU worker results."""
import argparse
import json
from pathlib import Path

from uccb.cli import run_cpu
from uccb.ledger import Ledger


def prepare(directory):
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "UCCBVerification.uproject").write_text(json.dumps({
        "FileVersion": 3,
        "Plugins": [{"Name": "PythonScriptPlugin", "Enabled": True},
                    {"Name": "EditorScriptingUtilities", "Enabled": True}],
    }), encoding="utf-8")
    ledger = Ledger(directory / "data")
    plan = []
    for recipe, size, files, kind in (
        ("crate", 1, ["crate.obj"], "StaticMesh"),
        ("pbr_texture", 512, ["base_color.png", "normal.png"], "Texture2D"),
        ("terrain", 505, ["heightmap.png"], "Texture2D"),
    ):
        result = run_cpu(ledger, ledger.prepare(dict(recipe=recipe, size=size, seed=42, backend="cpu")))
        folder = ledger.root / "staging" / result["worker_id"] / result["result"]["archive_sha256"]
        for file in files:
            plan.append(dict(file=str(folder / file), sha256=result["result"]["files"][file],
                             destination=f"/Game/CloudGenerated/{result['job_id']}/{Path(file).stem}",
                             **{"class": kind}))
    (directory / "uccb-import.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("project_directory", type=Path)
    prepare(parser.parse_args().project_directory.resolve())
