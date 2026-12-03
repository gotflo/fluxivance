"""Vérifie une addition entière via l'API du pilote CUDA sous Windows."""

import ctypes as ct
import json
from datetime import UTC, datetime


PTX = b""".version 7.8
.target sm_89
.address_size 64
.visible .entry add_two(.param .u64 dst, .param .u32 a, .param .u32 b) {
    .reg .b32 %r<4>;
    .reg .b64 %p;
    ld.param.u64 %p, [dst];
    ld.param.u32 %r1, [a];
    ld.param.u32 %r2, [b];
    add.u32 %r3, %r1, %r2;
    st.global.u32 [%p], %r3;
    ret;
}
"""


def cuda_add():
    driver = ct.WinDLL("nvcuda.dll", winmode=0x800)  # DLL du système

    def call(function, *arguments):
        status = getattr(driver, function)(*arguments)
        if status:
            raise RuntimeError(f"{function} : CUresult {status}")

    device, version, result = ct.c_int(), ct.c_int(), ct.c_uint()
    context, module, kernel = ct.c_void_p(), ct.c_void_p(), ct.c_void_p()
    destination, a, b = ct.c_uint64(), ct.c_uint(17), ct.c_uint(25)
    call("cuInit", 0)
    call("cuDriverGetVersion", ct.byref(version))
    call("cuDeviceGet", ct.byref(device), 0)
    call("cuDevicePrimaryCtxRetain", ct.byref(context), device)
    try:
        call("cuCtxSetCurrent", context)
        call("cuModuleLoadData", ct.byref(module), ct.c_char_p(PTX))
        call("cuModuleGetFunction", ct.byref(kernel), module, ct.c_char_p(b"add_two"))
        call("cuMemAlloc_v2", ct.byref(destination), ct.c_size_t(ct.sizeof(result)))
        params = (ct.c_void_p * 3)(*[ct.addressof(v) for v in (destination, a, b)])
        call("cuLaunchKernel", kernel, 1, 1, 1, 1, 1, 1, 0, None, params, None)
        call("cuCtxSynchronize")
        call("cuMemcpyDtoH_v2", ct.byref(result), destination, ct.c_size_t(ct.sizeof(result)))
        if result.value != a.value + b.value:
            raise ValueError(f"Résultat GPU incorrect : {result.value}")
        return {"status": "PASS", "driver_api": version.value, "device_ordinal": device.value,
                "inputs": [a.value, b.value], "expected": 42, "copied_from_device": result.value,
                "ptx": "7.8", "target": "sm_89", "bytes_allocated": ct.sizeof(result),
                "finished_at": datetime.now(UTC).isoformat()}
    finally:
        if destination.value:
            call("cuMemFree_v2", destination)
        if module.value:
            call("cuModuleUnload", module)
        call("cuCtxSetCurrent", ct.c_void_p())
        call("cuDevicePrimaryCtxRelease_v2", device)


if __name__ == "__main__":
    print(json.dumps(cuda_add(), ensure_ascii=False))
