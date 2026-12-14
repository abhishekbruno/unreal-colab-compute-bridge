import json
from pathlib import Path
import sys

from starter.protocol import RECIPES, OUTPUTS

root = Path(__file__).resolve().parents[1]
protocol = (root / "starter/protocol.py").read_text()
worker = (root / "starter/worker.py").read_text()
worker = worker[:worker.index("try:")] + worker[worker.index("\n\ndef png"):]
path = root / "notebooks/UCCB_Smoke_Test.ipynb"
notebook = json.loads(path.read_text())
notebook["cells"][1]["source"] = (
    "import json, uuid, tempfile, subprocess\nfrom google.colab import files\n"
    + protocol + "\n" + worker
).splitlines(keepends=True)
notebook["cells"][3]["source"] = (
    'UPLOAD_JOB = True\nALLOW_CUDA = False\n'
    'if UPLOAD_JOB:\n'
    '    uploaded = files.upload()\n'
    '    if set(uploaded) != {"job.json"} or len(uploaded["job.json"]) > 4096:\n'
    '        raise ValueError("Upload only the prepared job.json")\n'
    '    job = validate_job(json.loads(uploaded["job.json"]))\n'
    'else:\n'
    '    job = validate_job(dict(version=1, job_id=uuid.uuid4().hex,\n'
    '                            spec=dict(recipe="terrain", size=505, seed=42, backend="cpu")))\n'
    'if job["spec"]["backend"] == "cuda":\n'
    '    if not ALLOW_CUDA:\n'
    '        raise ValueError("Confirm approved existing GPU allocation before enabling CUDA.")\n'
    '    subprocess.run(["nvidia-smi"], check=True, timeout=10)\n'
    'print(json.dumps(job, indent=2))\n'
).splitlines(keepends=True)
notebook["cells"][2]["source"] = [
    "## Choose a job\n",
    "Confirm the selected Google profile and existing allocation in Colab. Upload the exact queued job.json. Enable CUDA only after operator approval.\n",
]
items = {root / "contracts/job.schema.json": None, root / "contracts/result.schema.json": None}
job = json.loads((root / "contracts/job.schema.json").read_text())
spec = job["properties"]["spec"]
spec["properties"]["recipe"]["enum"] = list(RECIPES)
spec["allOf"] = []
for recipe, sizes in RECIPES.items():
    constraints = {"size": {"enum": list(sizes)}}
    if recipe in ("crate", "heightfield_lods"):
        constraints["backend"] = {"const": "cpu"}
    spec["allOf"].append({"if": {"properties": {"recipe": {"const": recipe}}},
                          "then": {"properties": constraints}})
items[root / "contracts/job.schema.json"] = job

result = json.loads((root / "contracts/result.schema.json").read_text())
props = result["properties"]
props["recipe"]["enum"] = list(RECIPES)
props.update(gpu={"type": ["string", "null"], "maxLength": 120},
             peak_torch_allocated_bytes={"type": ["integer", "null"], "minimum": 1},
             seconds={"type": "number", "minimum": 0, "maximum": 3600},
             notes={"type": "string", "maxLength": 512})
result.update(required=list(props), additionalProperties=False)
result["allOf"] = [
    {"if": {"properties": {"recipe": {"const": recipe}}},
     "then": {"properties": {"files": {"required": sorted(names),
                                      "propertyNames": {"enum": sorted(names)}}}}}
    for recipe, names in OUTPUTS.items()
]
result["allOf"].extend(
    {"if": {"properties": {"backend": {"const": backend}}},
     "then": {"properties": {"gpu": {"type": gpu}, "peak_torch_allocated_bytes": {"type": peak}}}}
    for backend, gpu, peak in (("cpu", "null", "null"), ("cuda", "string", "integer"))
)
items[root / "contracts/result.schema.json"] = result
items[path] = notebook
for dest, content in items.items():
    expected = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        if dest.read_text(encoding="utf-8") != expected:
            raise SystemExit(f"Generated file is stale: {dest.name}")
    else:
        dest.write_text(expected, encoding="utf-8")
