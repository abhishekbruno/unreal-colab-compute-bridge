"""Windows DXGI process-local budget query. Call within the measured D3D process."""

import ctypes as c
import os
from uuid import UUID


class GUID(c.Structure):
    _fields_ = [("data", c.c_ubyte * 16)]

    def __init__(self, value):
        super().__init__((c.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le))


class LUID(c.Structure):
    _fields_ = [("low", c.c_uint32), ("high", c.c_int32)]


class MemoryInfo(c.Structure):
    _fields_ = [(name, c.c_uint64) for name in
                ("budget", "usage", "reservation_available", "reservation")]


class AdapterDescription(c.Structure):
    _fields_ = [("description", c.c_wchar * 128),
                *((key, c.c_uint32) for key in ("vendor", "device", "subsystem", "revision")),
                *((key, c.c_size_t) for key in ("dedicated_video", "dedicated_system", "shared_system")),
                ("luid", LUID), ("flags", c.c_uint32)]


def method(obj, slot, result, *args):
    pointer = c.cast(obj, c.POINTER(c.POINTER(c.c_void_p))).contents[slot]
    return c.WINFUNCTYPE(result, c.c_void_p, *args)(pointer)


def checked(status):
    if status < 0:
        raise OSError(f"DXGI HRESULT 0x{status & 0xffffffff:08x}")


def create_factory(iid):
    factory = c.c_void_p()
    create = c.WinDLL("dxgi.dll", winmode=0x800).CreateDXGIFactory1
    create.argtypes = [c.POINTER(GUID), c.POINTER(c.c_void_p)]
    create.restype = c.c_long
    checked(create(c.byref(GUID(iid)), c.byref(factory)))
    return factory


def adapter_luid(name, vendor, device):
    """Resolve the adapter positively identified by the current Unreal RHI log."""
    factory = create_factory("770aae78-f26f-4dba-a829-253c83d1b387")
    matches = []
    try:
        enumerate_adapter = method(factory, 12, c.c_long, c.c_uint32, c.POINTER(c.c_void_p))
        for index in range(64):
            adapter = c.c_void_p()
            status = enumerate_adapter(factory, index, c.byref(adapter))
            if status & 0xffffffff == 0x887A0002:
                break
            checked(status)
            try:
                info = AdapterDescription()
                checked(method(adapter, 10, c.c_long, c.POINTER(AdapterDescription))(adapter, c.byref(info)))
                if (info.description, info.vendor, info.device) == (name, vendor, device):
                    matches.append((info.luid.low, info.luid.high))
            finally:
                method(adapter, 2, c.c_ulong)(adapter)
    finally:
        method(factory, 2, c.c_ulong)(factory)
    if len(matches) != 1:
        raise OSError("Unreal RHI adapter did not resolve to a unique DXGI LUID")
    return matches[0]


def process_memory(adapter_low, adapter_high, node=0, *, shared=False):
    """Query the local segment for the exact D3D adapter LUID, supplied by the caller."""
    if os.name != "nt":
        raise OSError("DXGI is only available on Windows")
    if not (0 <= adapter_low < 2**32 and -(2**31) <= adapter_high < 2**31 and 0 <= node < 32):
        raise ValueError("Invalid adapter LUID or node")
    adapter_iid = GUID("645967a4-1392-4310-a798-8053ce3e93fd")
    factory = create_factory("7632e1f5-ee65-4dca-87fd-84cd75f8838d")
    adapter = c.c_void_p()
    try:
        enum_by_luid = method(factory, 26, c.c_long, LUID, c.POINTER(GUID), c.POINTER(c.c_void_p))
        checked(enum_by_luid(factory, LUID(adapter_low, adapter_high), c.byref(adapter_iid), c.byref(adapter)))
        query = method(adapter, 14, c.c_long, c.c_uint32, c.c_uint32, c.POINTER(MemoryInfo))
        info = MemoryInfo()
        checked(query(adapter, node, int(shared), c.byref(info)))
        segment = "non-local" if shared else "local"
        return dict(source=f"DXGI {segment} segment, calling process", pid=os.getpid(),
                    budget_bytes=info.budget, used_bytes=info.usage, adapter_low=adapter_low,
                    adapter_high=adapter_high, node=node)
    finally:
        if adapter:
            method(adapter, 2, c.c_ulong)(adapter)
        method(factory, 2, c.c_ulong)(factory)
