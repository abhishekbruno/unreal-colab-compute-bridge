"""Local VRAM telemetry and an independent advisory pressure controller."""
import csv
from datetime import datetime, timezone
import shutil
import subprocess


def optional_number(value):
    try:
        return float(value)
    except ValueError:
        return None


def telemetry():
    command = shutil.which("nvidia-smi")
    if not command:
        return {"source": None, "adapters": [], "dxgi_budget_bytes": None}
    try:
        result = subprocess.run(
            [command, "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu,power.draw,clocks.gr",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, check=True, timeout=3,
        )
        adapters = [dict(name=name.strip(), global_used_mib=optional_number(used),
                         capacity_mib=optional_number(capacity), gpu_percent=optional_number(utilization),
                         temperature_c=optional_number(temperature), power_watts=optional_number(power),
                         graphics_clock_mhz=optional_number(clock))
                    for name, used, capacity, utilization, temperature, power, clock in
                    csv.reader(result.stdout.splitlines())]
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"source": None, "adapters": [], "dxgi_budget_bytes": None}
    return {"source": "nvidia-smi device-wide", "adapters": adapters, "dxgi_budget_bytes": None,
            "sampled_utc": datetime.now(timezone.utc).isoformat()}


class Pressure:
    def __init__(self):
        self.reset(None)

    def reset(self, identity):
        self.identity = identity
        self.last = self.low_since = self.suggested_at = None
        self.high_count = 0

    def observe(self, identity, now, usage, budget):
        if identity != self.identity:
            self.reset(identity)
        if not identity or budget <= 0 or usage < 0:
            self.reset(identity)
            return None
        if self.last is not None:
            if now <= self.last:
                self.reset(identity)
                return None
            if now - self.last > 5:
                self.reset(identity)
        self.last = now
        ratio = usage / budget
        self.high_count = self.high_count + 1 if ratio > 0.90 else 0
        if ratio >= 0.75:
            self.low_since = None
        elif self.low_since is None:
            self.low_since = now
        if self.suggested_at is not None and now - self.suggested_at < 20:
            return None
        if self.high_count >= 3:
            self.high_count = 0
            self.suggested_at = now
            return "reduce"
        if self.low_since is not None and now - self.low_since >= 30:
            self.low_since = now
            self.suggested_at = now
            return "restore"
        return None

