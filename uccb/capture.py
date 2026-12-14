"""Bounded read-only Windows host telemetry. Optional PID is observed without mutation."""
import argparse
import ctypes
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
                host_used_bytes=info.physical_total - info.physical_available)


def capture(samples, interval):
    if not 1 <= samples <= 60 or not 0.25 <= interval <= 10:
        raise ValueError("Capture bounds are 1-60 samples at 0.25-10 seconds")
    result = []
    for index in range(samples):
        result.append(dict(gpu=telemetry(), ram=ram()))
        if index < samples - 1:
            time.sleep(interval)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--interval", type=float, default=1)
    args = parser.parse_args()
    print(json.dumps(capture(args.samples, args.interval), indent=2))
