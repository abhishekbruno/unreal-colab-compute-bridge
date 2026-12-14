"""Build a bounded Colab validation notebook with its own immutable manifests."""
import argparse
import json
from pathlib import Path

from uccb.ledger import Ledger


def build(root, destination):
    kit = Path(__file__).resolve().parents[1]
    ledger = Ledger(root)
    template = json.loads((kit / "notebooks/UCCB_Smoke_Test.ipynb").read_text())
    specs = [
        dict(recipe="crate", size=1, seed=42, backend="cpu"),
        dict(recipe="terrain", size=505, seed=42, backend="cpu"),
        dict(recipe="pbr_texture", size=512, seed=42, backend="cuda"),
    ]
    if destination.exists():
        raise FileExistsError(destination)
    jobs = []
    for spec in specs:
        attempt = ledger.prepare(spec)
        jobs.append(dict(local=attempt["job_id"], job=json.loads(ledger.materialize(attempt).read_bytes())))

    def code(cell_id, source):
        return dict(cell_type="code", id=cell_id, metadata={}, execution_count=None,
                    outputs=[], source=source.splitlines(keepends=True))

    neural = (kit / "uccb/neural_texture.py").read_text().split('if __name__ == "__main__":')[0]
    setup = "".join(template["cells"][1]["source"])
    setup += "\n" + neural + "\n" + f"CASES = {jobs!r}\n"
    setup += """
def execute_case(case):
    job = case["job"]
    target = Path(tempfile.mkdtemp()) / (case["local"] + ".zip")
    result = run_job(job, target)
    print(json.dumps(result, indent=2))
    files.download(str(target))
"""
    template["cells"] = [
        dict(cell_type="markdown", id="instructions", metadata={}, source=[
            "# UCCB bounded Colab run\n",
            "Run setup and CPU cells on a CPU runtime first. Then switch to an existing approved GPU allocation, rerun setup, and execute the CUDA cells. Run each case at most once per attempt. Download results and disconnect.\n",
        ]),
        code("setup", setup),
        code("cpu-mesh", "execute_case(CASES[0])\n"),
        code("cpu-terrain", "execute_case(CASES[1])\n"),
        code("cuda-texture", """
import torch
subprocess.run(["nvidia-smi"], check=True, timeout=10)
assert torch.cuda.is_available()
probe = torch.arange(1024, dtype=torch.float32, device="cuda")
product = probe @ probe
torch.cuda.synchronize()
assert product.device.type == "cuda" and product.item() == 357389824
print(torch.cuda.get_device_name(), torch.cuda.get_device_properties(0).total_memory)
execute_case(CASES[2])
"""),
        code("cuda-neural", """
target = Path(tempfile.mkdtemp()) / "uccb_neural_cuda.png"
report = synthesize(target, "cuda")
print(json.dumps(report, indent=2))
files.download(str(target))
"""),
    ]
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(template, stream, indent=2)
    return [case["local"] for case in jobs]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_root", type=Path)
    parser.add_argument("notebook", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.data_root, args.notebook)))
