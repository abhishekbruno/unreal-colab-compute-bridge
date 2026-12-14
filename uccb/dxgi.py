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


def process_memory(adapter_low, adapter_high, node=0):
    """Query the local segment for the exact D3D adapter LUID, supplied by the caller."""
    if os.name != "nt":
        raise OSError("DXGI is only available on Windows")
    if not (0 <= adapter_low < 2**32 and -(2**31) <= adapter_high < 2**31 and 0 <= node < 32):
        raise ValueError("Invalid adapter LUID or node")
    factory_iid = GUID("7632e1f5-ee65-4dca-87fd-84cd75f8838d")
    adapter_iid = GUID("645967a4-1392-4310-a798-8053ce3e93fd")
    factory = c.c_void_p()
    adapter = c.c_void_p()
    create = c.WinDLL("dxgi.dll", winmode=0x800).CreateDXGIFactory1
    create.argtypes = [c.POINTER(GUID), c.POINTER(c.c_void_p)]
    create.restype = c.c_long

    def method(obj, slot, result, *args):
        pointer = c.cast(obj, c.POINTER(c.POINTER(c.c_void_p))).contents[slot]
        return c.WINFUNCTYPE(result, c.c_void_p, *args)(pointer)

    def checked(status):
        if status < 0:
            raise OSError(f"DXGI HRESULT 0x{status & 0xffffffff:08x}")

    checked(create(c.byref(factory_iid), c.byref(factory)))
    try:
        enum_by_luid = method(factory, 26, c.c_long, LUID, c.POINTER(GUID), c.POINTER(c.c_void_p))
        checked(enum_by_luid(factory, LUID(adapter_low, adapter_high), c.byref(adapter_iid), c.byref(adapter)))
        query = method(adapter, 14, c.c_long, c.c_uint32, c.c_uint32, c.POINTER(MemoryInfo))
        info = MemoryInfo()
        checked(query(adapter, node, 0, c.byref(info)))
        return dict(source="DXGI local segment, calling process", pid=os.getpid(),
                    budget_bytes=info.budget, used_bytes=info.usage, adapter_low=adapter_low,
                    adapter_high=adapter_high, node=node)
    finally:
        if adapter:
            method(adapter, 2, c.c_ulong)(adapter)
        method(factory, 2, c.c_ulong)(factory)
