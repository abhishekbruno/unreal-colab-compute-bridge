"""Bounded read-only Windows host telemetry."""
import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
import time

from uccb.vram import telemetry


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
        (name, ctypes.c_uint64) for name in ("physical_total", "physical_available", "page_total",
                                            "page_available", "virtual_total", "virtual_available",
                                            "extended_virtual_available")
    ]


def cpu_times():
    if os.name != "nt":
        return None
    counters = [ctypes.c_uint64() for _ in range(3)]
    read_times = ctypes.WinDLL("kernel32", use_last_error=True).GetSystemTimes
    read_times.argtypes = [ctypes.POINTER(ctypes.c_uint64)] * 3
    read_times.restype = ctypes.c_int
    if not read_times(*(ctypes.byref(counter) for counter in counters)):
        return None
    return tuple(counter.value for counter in counters)


def cpu_utilization(previous, current):
    if previous is None or current is None:
        return None
    idle, kernel, user = (end - start for start, end in zip(previous, current))
    total = kernel + user
    if total <= 0 or not 0 <= idle <= total:
        return None
    return 100 * (total - idle) / total


def ram():
    if os.name != "nt":
        return None
    info = MemoryStatus()
    info.length = ctypes.sizeof(info)
    get_memory = ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
    get_memory.argtypes = [ctypes.POINTER(MemoryStatus)]
    get_memory.restype = ctypes.c_int
    if not get_memory(ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    return dict(host_total_bytes=info.physical_total,
                host_available_bytes=info.physical_available,
                host_used_bytes=info.physical_total - info.physical_available)


def capture(samples, interval):
    if not 1 <= samples <= 60 or not 0.25 <= interval <= 10:
        raise ValueError("Capture bounds are 1-60 samples at 0.25-10 seconds")
    result = []
    previous_cpu = None
    for index in range(samples):
        gpu = telemetry()
        current_cpu = cpu_times()
        result.append(dict(sampled_utc=datetime.now(timezone.utc).isoformat(),
                           gpu=gpu, ram=ram(),
                           host_cpu_percent=cpu_utilization(previous_cpu, current_cpu)))
        previous_cpu = current_cpu
        if index < samples - 1:
            time.sleep(interval)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--interval", type=float, default=1)
    args = parser.parse_args()
    print(json.dumps(capture(args.samples, args.interval), indent=2))
