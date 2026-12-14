"""Bounded parsing and durable staging for the supported worker formats."""
import io
import json
import math
import re
import stat
import zipfile
from pathlib import Path

from PIL import Image

from starter.protocol import OUTPUTS, canonical, sha, validate_job

MAX_BYTES = 64 * 1024 * 1024
PNG_MODES = {
    "heightmap.png": (16, 0),
    "base_color.png": (8, 2),
    "roughness.png": (8, 0),
    "height.png": (8, 0),
    "normal.png": (8, 2),
}


def read_json(data):
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("Duplicate JSON key")
        return result

    def constant(_):
        raise ValueError("Non-finite JSON value")

    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)


def validate_png(name, data, size):
    if (len(data) < 33 or data[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"
            or tuple(data[24:26]) != PNG_MODES[name]):
        raise ValueError("Unexpected PNG representation")
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        if image.size != (size, size) or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Unexpected PNG dimensions or frame count")
        image.verify()
    with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
        image.load()


def validate_obj(data):
    if len(data) > 8_000_000:
        raise ValueError("Mesh exceeds byte budget")
    vertices, uv, normals, faces = [], [], [], set()
    for line in data.decode("ascii").splitlines():
        fields = line.split()
        if not fields or fields[0].startswith("#"):
            continue
        kind, *values = fields
        if kind in ("v", "vt", "vn"):
            points = tuple(map(float, values))
            if len(points) != (2 if kind == "vt" else 3) or any(
                not math.isfinite(value) or abs(value) > 10000 for value in points
            ):
                raise ValueError("Invalid mesh coordinates")
            if kind == "vt" and any(not 0 <= value <= 1 for value in points):
                raise ValueError("UV outside supported range")
            if kind == "vn" and not 0.99 <= math.hypot(*points) <= 1.01:
                raise ValueError("Non-unit normal")
            {"v": vertices, "vt": uv, "vn": normals}[kind].append(points)
        elif kind == "f":
            if len(values) != 3 or len(faces) >= 30000:
                raise ValueError("Mesh exceeds triangle budget or contains a polygon")
            indices = []
            for value in values:
                if not re.fullmatch(r"[1-9][0-9]{0,5}/[1-9][0-9]{0,5}/[1-9][0-9]{0,5}", value):
                    raise ValueError("Expected positive vertex/UV/normal indices")
                vertex, texcoord, normal = map(int, value.split("/"))
                if vertex > len(vertices) or texcoord > len(uv) or normal > len(normals):
                    raise ValueError("Invalid mesh index")
                indices.append(vertex)
            face = tuple(sorted(indices))
            a, b, c = (vertices[index - 1] for index in indices)
            u = [b[i] - a[i] for i in range(3)]
            v = [c[i] - a[i] for i in range(3)]
            if (face in faces or len(set(face)) != 3 or
                    math.hypot(*(u[i - 2] * v[i - 1] - u[i - 1] * v[i - 2] for i in range(3))) <= 1e-12):
                raise ValueError("Duplicate or degenerate triangle")
            faces.add(face)
        else:
            raise ValueError("Unsupported OBJ statement")
        if max(len(vertices), len(uv), len(normals)) > 90000:
            raise ValueError("Mesh attribute budget exceeded")
    if not faces:
        raise ValueError("Empty mesh")
    return len(faces)


def read_result(path: Path, job):
    validate_job(job)
    spec = job["spec"]
    expected = OUTPUTS[spec["recipe"]]
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Archive exceeds byte budget")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        names = {item.filename for item in infos}
        if len(infos) != len(names) or names != expected | {"manifest.json"}:
            raise ValueError("Unexpected ZIP members")
        if sum(item.file_size for item in infos) > MAX_BYTES:
            raise ValueError("Expanded ZIP exceeds byte budget")
        for item in infos:
            mode = stat.S_IFMT(item.external_attr >> 16)
            if (mode not in (0, stat.S_IFREG) or item.is_dir() or item.flag_bits & 1
                    or item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    or item.file_size > 1024 * max(1, item.compress_size)):
                raise ValueError("Unsupported ZIP member")
        if archive.getinfo("manifest.json").file_size > 16384:
            raise ValueError("Manifest exceeds byte budget")
        result = read_json(archive.read("manifest.json"))
        identity = dict(version=1, job_id=job["job_id"], job_sha256=sha(canonical(job)),
                        recipe=spec["recipe"], backend=spec["backend"])
        fields = set(identity) | {"files", "gpu", "peak_torch_allocated_bytes", "seconds", "notes"}
        if (not isinstance(result, dict) or set(result) != fields
                or type(result["version"]) is not int
                or any(result[key] != value for key, value in identity.items())):
            raise ValueError("Invalid manifest identity or fields")
        hashes = result["files"]
        if not isinstance(hashes, dict) or set(hashes) != expected:
            raise ValueError("Invalid output hashes")
        seconds, peak, gpu, notes = (result[key] for key in
                                      ("seconds", "peak_torch_allocated_bytes", "gpu", "notes"))
        if (type(seconds) not in (int, float) or not 0 <= seconds <= 3600
                or not isinstance(notes, str) or len(notes) > 512
                or (gpu is not None and (not isinstance(gpu, str) or not 1 <= len(gpu) <= 120))
                or (peak is not None and (type(peak) is not int or peak <= 0))
                or (spec["backend"] == "cuda" and (gpu is None or peak is None))
                or (spec["backend"] == "cpu" and (gpu is not None or peak is not None))):
            raise ValueError("Invalid worker telemetry")
        payload = {name: archive.read(name) for name in expected}
    for name, content in payload.items():
        if sha(content) != hashes[name]:
            raise ValueError("Output checksum mismatch")
        if name.endswith(".png"):
            validate_png(name, content, spec["size"])
        else:
            validate_obj(content)
    return result, payload, sha(data)
