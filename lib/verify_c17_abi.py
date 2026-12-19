#!/usr/bin/env python3
"""Validate C17 vendor-module ABI against a freshly built vmlinux Module.symvers.

manifest = {symbol: expected_crc} extracted from the `__versions` sections of
all 796 C17 vendor modules (vendor_boot platform ramdisk + vendor_dlkm +
system_dlkm).  Every symbol the C17 modules import from the kernel must be
exported by our build with the exact same CRC.
"""
import json
import sys
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("usage: verify_c17_abi.py Module.symvers c17_module_crc_manifest.json")

sv = {}
for line in Path(sys.argv[1]).read_text(errors="replace").splitlines():
    p = line.split()
    if len(p) >= 4 and p[0].startswith("0x"):
        sv[p[1]] = int(p[0], 16)

manifest = {k: int(v) for k, v in json.loads(Path(sys.argv[2]).read_text()).items()}
missing = sorted(s for s in manifest if s not in sv)
mismatch = sorted((s, manifest[s], sv[s]) for s in manifest if s in sv and sv[s] != manifest[s])

print(f"[c17-abi] Module.symvers entries: {len(sv)}")
print(f"[c17-abi] C17 expected kernel symbols: {len(manifest)}")
print(f"[c17-abi] missing: {len(missing)}")
print(f"[c17-abi] CRC mismatch: {len(mismatch)}")
for s in missing[:30]:
    print("  MISSING", s)
for s, e, a in mismatch[:30]:
    print(f"  CRC  {s}: expected 0x{e:08x}, got 0x{a:08x}")
if missing or mismatch:
    raise SystemExit(1)
print("[c17-abi] OK: all C17 vendor-module kernel symbols are exported with matching CRC")

for name in ("__tracepoint_android_vh_page_cache_ra_order_bypass",
             "__tracepoint_android_vh_mm_get_zone_mark",
             "cgroup_add_dfl_cftypes"):
    if name not in sv:
        raise SystemExit(f"[c17-abi] required new export missing: {name}")
print("[c17-abi] OK: all 3 new C17 exports present")
