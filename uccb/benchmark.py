"""Summarize matched benchmark trials from measured CSV inputs."""
import argparse
import csv
import json
import math
from collections import defaultdict
from statistics import fmean, median, quantiles
from pathlib import Path

MATCH = ("scene_hash", "engine_build", "camera_hash", "resolution", "warmup_seconds",
         "background_profile", "asset_count")
METRICS = ("vram_peak_mb", "vram_median_mb", "budget_mb", "ram_peak_mb", "cpu_peak_percent",
           "frame_median_ms", "frame_p95_ms", "frame_p99_ms", "fps_median", "local_seconds",
           "cloud_seconds", "transfer_seconds", "wall_seconds", "cloud_peak_bytes",
           "compute_units", "triangles", "fps_1pct_low", "gpu_utilization_peak_percent",
           "gpu_temperature_peak_c", "fps_average", "vram_average_mb",
           "budget_pressure_peak_percent")


def frame_statistics(frame_times_ms):
    """Compute observed frame statistics from a warmed, contiguous capture."""
    times = sorted(float(value) for value in frame_times_ms)
    if len(times) < 100 or any(not math.isfinite(value) or value <= 0 for value in times):
        raise ValueError("Require at least 100 finite, positive frame times")
    percentiles = quantiles(times, n=100, method="inclusive")
    slowest = times[-math.ceil(len(times) / 100):]
    midpoint = median(times)
    return dict(frame_median_ms=midpoint, frame_p95_ms=percentiles[94],
                frame_p99_ms=percentiles[98], fps_median=1000 / midpoint,
                fps_1pct_low=1000 / fmean(slowest), fps_average=1000 / fmean(times))


def summarize(rows, *, rendering=False):
    grouped = defaultdict(list)
    seen = set()
    conditions = set()
    for row in rows:
        scenario = row["scenario"]
        key = scenario, row["run"]
        if (scenario not in "ABCD" or len(scenario) != 1 or not row["run"] or key in seen
                or not row["quality_profile"] or any(not row[field] for field in MATCH)):
            raise ValueError("Invalid trial metadata or duplicate trial")
        seen.add(key)
        conditions.add(tuple(row[field] for field in MATCH))
        values = {}
        for name in METRICS:
            raw = row.get(name)
            value = float(raw) if raw not in (None, "", "null") else None
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"Invalid measured value for {name}")
            values[name] = value
        grouped[scenario].append((row["quality_profile"], values))
    if len(conditions) != 1 or set(grouped) != set("ABCD") or any(len(rows) < 3 for rows in grouped.values()):
        raise ValueError("Require three or more matched trials in every scenario")
    profiles = {s: {quality for quality, _ in trials} for s, trials in grouped.items()}
    if any(len(v) != 1 for v in profiles.values()):
        raise ValueError("Require a consistent profile per condition")
    if not rendering and profiles["A"] != profiles["B"]:
        raise ValueError("Compute trials require equivalent A/B profiles")
    if rendering and len({next(iter(values)) for values in profiles.values()}) != 4:
        raise ValueError("Rendering trials require distinct baseline, Eco, Balanced and Adaptive profiles")
    result = {}
    for scenario, trials in sorted(grouped.items()):
        metrics = {}
        for name in METRICS:
            values = [trial[name] for _, trial in trials if trial[name] is not None]
            metrics[name] = dict(median=median(values) if values else None, measured=len(values))
        result[scenario] = dict(trials=len(trials), quality_profile=next(iter(profiles[scenario])),
                                metrics=metrics)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trials", type=Path)
    parser.add_argument("--rendering", action="store_true")
    args = parser.parse_args()
    with args.trials.open(encoding="utf-8-sig", newline="") as stream:
        print(json.dumps(summarize(csv.DictReader(stream), rendering=args.rendering), indent=2))

