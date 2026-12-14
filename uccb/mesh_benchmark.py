"""Measure CPU heightfield mesh simplification separately from ZIP and baking."""
import json
import statistics
import time

from starter.worker import field, grid, normal_map
from uccb.validation import validate_obj


def measure():
    results = []
    for size in (33, 65):
        height, _, _ = field(size, 42, "cpu")
        for stride in (1, 2, 4):
            samples = []
            for _ in range(3):
                start = time.perf_counter()
                data = grid(height, stride)
                samples.append(round(time.perf_counter() - start, 6))
            results.append(dict(grid=size, stride=stride, device="cpu", triangles=validate_obj(data),
                                bytes=len(data), trials_seconds=samples,
                                median_seconds=statistics.median(samples)))
        start = time.perf_counter()
        baked = normal_map(height)
        results.append(dict(grid=size, operation="height-derived normal bake", device="cpu",
                            bytes=len(baked), seconds=round(time.perf_counter() - start, 6)))
    return results


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
