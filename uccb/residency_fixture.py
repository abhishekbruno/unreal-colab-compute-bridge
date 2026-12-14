"""Generate distinct procedural color textures for a disposable Unreal lab."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


def prepare(project):
    if project.name != "UCCB_PerformanceLab.uproject" or not project.is_file():
        raise ValueError("A disposable PerformanceLab project is required")
    if not (project.parent / "uccb-lab.json").is_file():
        raise ValueError("Missing PerformanceLab marker")
    folder = project.parent / "uccb-residency-textures"
    folder.mkdir(exist_ok=False)
    assets = []
    for index, size in enumerate((1024, 1024, 2048, 2048, 2048, 2048, 4096, 4096)):
        texture = np.random.default_rng(index + 42).integers(0, 256, (size, size, 3), dtype=np.uint8)
        file = folder / f"UCCBResidency{index:02}.png"
        Image.fromarray(texture).save(file, compress_level=1)
        with file.open("rb") as stream:
            assets.append(dict(file=file.name, size=size,
                               sha256=hashlib.file_digest(stream, "sha256").hexdigest()))
    (folder / "manifest.json").write_text(json.dumps(assets, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    prepare(parser.parse_args().project.resolve())
