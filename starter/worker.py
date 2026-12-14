"""Finite procedural asset worker. All operations are fixed by the recipe."""
import io
import time
import zipfile

import numpy as np
from PIL import Image

try:
    from .protocol import validate_job, canonical, sha
except ImportError:
    from protocol import validate_job, canonical, sha


def png(array):
    stream = io.BytesIO()
    Image.fromarray(array).save(stream, format="PNG")
    return stream.getvalue()


def field(size, seed, backend):
    phases = np.random.default_rng(seed).uniform(0, 2 * np.pi, 6).tolist()
    if backend == "cuda":
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but unavailable")
        gpu = torch.cuda.get_device_name()
        torch.cuda.reset_peak_memory_stats()
        axis = torch.linspace(0, 1, size, device="cuda")
        y, x = torch.meshgrid(axis, axis, indexing="ij")
        z = sum(torch.sin(x * (k + 1) * 6.28 + phases[k]) *
                torch.cos(y * (k + 1) * 6.28 + phases[5 - k]) / (k + 1) for k in range(6))
        z = (z - z.min()) / (z.max() - z.min()).clamp_min(1e-8)
        torch.cuda.synchronize()
        return z.cpu().numpy(), gpu, torch.cuda.max_memory_allocated()
    axis = np.linspace(0, 1, size, dtype=np.float32)
    x, y = np.meshgrid(axis, axis)
    z = sum(np.sin(x * (k + 1) * 6.28 + phases[k]) *
            np.cos(y * (k + 1) * 6.28 + phases[5 - k]) / (k + 1) for k in range(6))
    return (z - z.min()) / max(float(z.max() - z.min()), 1e-8), None, None


def obj(vertices, uvs, normals, faces):
    lines = ["# UCCB mesh in meters, Z up"]
    for tag, rows in (("v", vertices), ("vt", uvs), ("vn", normals)):
        lines.extend(f"{tag} " + " ".join(f"{value:.7g}" for value in row) for row in rows)
    lines.extend("f " + " ".join(f"{i}/{i}/{i}" for i in row) for row in faces)
    return ("\n".join(lines) + "\n").encode("ascii")


def crate():
    corners = np.array([[-.5, -.5, 0], [.5, -.5, 0], [.5, .5, 0], [-.5, .5, 0],
                        [-.5, -.5, 1], [.5, -.5, 1], [.5, .5, 1], [-.5, .5, 1]])
    quads = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    vertices, uvs, normals, triangles = [], [], [], []
    for face, indices in enumerate(quads):
        a, b, c, d = corners[list(indices)]
        normal = np.cross(b - a, c - a)
        vertices.extend((a, b, c, d))
        normals.extend([normal] * 4)
        column, row = face % 3, face // 3
        uvs.extend(((column + u) / 3, (row + v) / 2)
                   for u, v in ((.04, .04), (.96, .04), (.96, .96), (.04, .96)))
        start = 4 * face + 1
        triangles.extend(((start, start + 1, start + 2), (start, start + 2, start + 3)))
    return obj(vertices, uvs, normals, triangles)


def normals_for(height, spacing):
    dy, dx = np.gradient(height, spacing)
    normals = np.stack((-dx, -dy, np.ones_like(height)), axis=-1)
    return normals / np.linalg.norm(normals, axis=-1, keepdims=True)


def normal_map(height):
    normals = normals_for(height * 0.04, 1 / (len(height) - 1))
    return png(np.rint((normals * .5 + .5) * 255).astype(np.uint8))


def grid(height, stride):
    """Simplify a regular grid by retaining every stride-th vertex on each axis."""
    z = height[::stride, ::stride] * .2
    n = len(z)
    x, y = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    faces = []
    for row in range(n - 1):
        for column in range(n - 1):
            a = row * n + column + 1
            faces.extend(((a, a + 1, a + n + 1), (a, a + n + 1, a + n)))
    return obj(np.stack((x, y, z), axis=-1).reshape(-1, 3),
               np.stack((x, y), axis=-1).reshape(-1, 2),
               normals_for(z, 1 / (n - 1)).reshape(-1, 3), faces)


def generate(spec):
    recipe, backend = spec["recipe"], spec["backend"]
    if recipe == "crate":
        return {"crate.obj": crate()}, None, None
    z, gpu, peak = field(spec["size"], spec["seed"], backend)
    if recipe == "terrain":
        files = {"heightmap.png": png(np.rint(z * 65535).astype(np.uint16))}
    elif recipe == "heightfield_lods":
        files = {"source.obj": grid(z, 1), "lod1.obj": grid(z, 2),
                 "lod2.obj": grid(z, 4), "normal.png": normal_map(z)}
    else:
        rgb = np.stack([50 + 145 * z, 35 + 95 * z, 24 + 55 * z], axis=-1).astype(np.uint8)
        files = {"base_color.png": png(rgb), "roughness.png": png((100 + 125 * z).astype(np.uint8)),
                 "height.png": png((255 * z).astype(np.uint8))}
        if recipe == "pbr_texture":
            files["normal.png"] = normal_map(z)
    return files, gpu, peak


def run_job(job, output):
    validate_job(job)
    start = time.perf_counter()
    spec = job["spec"]
    files, gpu, peak = generate(spec)
    manifest = dict(version=1, job_id=job["job_id"], job_sha256=sha(canonical(job)),
                    recipe=spec["recipe"], backend=spec["backend"], gpu=gpu,
                    peak_torch_allocated_bytes=peak, seconds=round(time.perf_counter() - start, 4),
                    files={name: sha(data) for name, data in files.items()},
                    notes="Finite procedural recipe. CUDA telemetry refers to scalar field generation.")
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
        archive.writestr("manifest.json", canonical(manifest))
    return manifest
