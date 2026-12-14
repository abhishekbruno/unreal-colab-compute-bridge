"""Small from-scratch neural texture smoke model with synthetic training data."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from PIL import Image


def synthesize(output, backend, seed=42, steps=48, size=128):
    import torch

    if backend not in ("cpu", "cuda") or not 1 <= steps <= 64 or size not in (64, 128, 256):
        raise ValueError("Unsupported neural smoke model parameters")
    if backend == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA neural generation requested but CUDA is unavailable")
    if output.exists():
        raise FileExistsError(output)
    start = time.perf_counter()
    torch.manual_seed(seed)
    device = torch.device(backend)
    if backend == "cuda":
        torch.cuda.reset_peak_memory_stats()

    def features(xy):
        x, y = xy.unbind(-1)
        return torch.stack((x, y, (x * 19).sin(), (y * 23).cos(),
                            ((x + y) * 11).sin(), ((x - y) * 17).cos()), dim=-1)

    random = torch.Generator(device=device).manual_seed(seed)
    model = torch.nn.Sequential(torch.nn.Linear(6, 24), torch.nn.SiLU(),
                                torch.nn.Linear(24, 24), torch.nn.SiLU(),
                                torch.nn.Linear(24, 3), torch.nn.Sigmoid()).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=.01)
    samples = []
    for _ in range(steps):
        uv = torch.rand((256, 2), generator=random, device=device)
        points = features(uv)
        value = (points[:, 2] * points[:, 3] + points[:, 4] * .4 + points[:, 5] * .2 + 1.6) / 3.2
        target = torch.stack((.18 + .67 * value, .13 + .52 * value, .09 + .41 * value), dim=-1)
        optimizer.zero_grad(set_to_none=True)
        loss = torch.nn.functional.mse_loss(model(points), target)
        loss.backward()
        optimizer.step()
        samples.append(loss.detach())

    with torch.inference_mode():
        axis = torch.linspace(0, 1, size, device=device)
        y, x = torch.meshgrid(axis, axis, indexing="ij")
        output_tensor = model(features(torch.stack((x, y), dim=-1)))
        if output_tensor.device.type != backend:
            raise RuntimeError("Unexpected neural execution device")
        rgb = (output_tensor * 255).round().to(torch.uint8).cpu().numpy()
    if backend == "cuda":
        torch.cuda.synchronize()
    with output.open("xb") as stream:
        Image.fromarray(rgb).save(stream, format="PNG")
    return dict(model="uccb-coordinate-mlp-v1", training_data="analytic synthetic colors",
                external_weights=False, backend=backend,
                gpu=torch.cuda.get_device_name() if backend == "cuda" else None,
                peak_cuda_bytes=torch.cuda.max_memory_allocated() if backend == "cuda" else None,
                first_loss=samples[0].item(), final_loss=samples[-1].item(),
                seconds=round(time.perf_counter() - start, 5),
                sha256=hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--backend", required=True, choices=("cpu", "cuda"))
    args = parser.parse_args()
    print(json.dumps(synthesize(args.output, args.backend), indent=2))
