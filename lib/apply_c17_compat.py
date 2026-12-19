#!/usr/bin/env python3
"""C17 compatibility: add the two vendor hooks used by C17 vendor modules.

Targets the C16 (Android 16) OnePlus MT6991 source tree used by this workflow.
The C17 (Android 17) drop-in still boots the same 6.6.118 kernel but its vendor
modules additionally reference these two GKI tracepoints:

  android_vh_page_cache_ra_order_bypass  (oplus_bsp_mm_osvelte.ko)
  android_vh_mm_get_zone_mark            (oplus_bsp_zram_opt.ko)

Signatures were recovered from the C17 stock kernel BTF.  The expected symbol
CRCs are checked after the build by the workflow.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
if not (root / "include/trace/hooks/mm.h").is_file():
    root = root / "common"
if not (root / "include/trace/hooks/mm.h").is_file():
    raise SystemExit(f"not a kernel source tree: {root}")


def replace_once(rel, old, new, label):
    p = root / rel
    text = p.read_text()
    if new in text:
        print(f"[c17-compat] already applied: {label}")
        return
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[c17-compat] {label}: expected 1 anchor in {rel}, got {n}")
    p.write_text(text.replace(old, new, 1))
    print(f"[c17-compat] patched: {label}")


# 1. Declare the two missing vendor hooks in <trace/hooks/mm.h>.
mmh_ra_old = """DECLARE_HOOK(android_vh_ra_tuning_max_page,
\tTP_PROTO(struct readahead_control *ractl, unsigned long *max_page),
\tTP_ARGS(ractl, max_page));
"""
mmh_ra_new = mmh_ra_old + """DECLARE_HOOK(android_vh_page_cache_ra_order_bypass,
\tTP_PROTO(struct readahead_control *ractl, struct file_ra_state *ra,
\t\t int new_order, gfp_t *gfp, bool *bypass),
\tTP_ARGS(ractl, ra, new_order, gfp, bypass));
"""
replace_once("include/trace/hooks/mm.h", mmh_ra_old, mmh_ra_new,
             "declare android_vh_page_cache_ra_order_bypass")

mmh_wm_old = """DECLARE_HOOK(android_vh_watermark_fast_ok,
\tTP_PROTO(unsigned int order, gfp_t gfp_mask, bool *is_watermark_ok),
\tTP_ARGS(order, gfp_mask, is_watermark_ok));
"""
mmh_wm_new = mmh_wm_old + """DECLARE_HOOK(android_vh_mm_get_zone_mark,
\tTP_PROTO(struct zone *zone, unsigned long *mark),
\tTP_ARGS(zone, mark));
"""
replace_once("include/trace/hooks/mm.h", mmh_wm_old, mmh_wm_new,
             "declare android_vh_mm_get_zone_mark")

# 2. Call the readahead bypass hook exactly where C17 does (mm/readahead.c).
ra_old = """\tgfp_t gfp = readahead_gfp_mask(mapping);

\tif (!mapping_large_folio_support(mapping) || ra->size < 4)
\t\tgoto fallback;

\tlimit = min(limit, index + ra->size - 1);
"""
ra_new = """\tgfp_t gfp = readahead_gfp_mask(mapping);
\tbool bypass = false;

\tif (!mapping_large_folio_support(mapping) || ra->size < 4)
\t\tgoto fallback;

\ttrace_android_vh_page_cache_ra_order_bypass(ractl, ra, new_order, &gfp,
\t\t\t\t\t\t    &bypass);
\tif (bypass)
\t\tgoto fallback;

\tlimit = min(limit, index + ra->size - 1);
"""
replace_once("mm/readahead.c", ra_old, ra_new,
             "call android_vh_page_cache_ra_order_bypass in page_cache_ra_order")

# 3. Call the zone-mark hook where C17's pgdat_balanced() does (mm/vmscan.c).
vs_old = """\t\tif (sysctl_numa_balancing_mode & NUMA_BALANCING_MEMORY_TIERING)
\t\t\tmark = wmark_pages(zone, WMARK_PROMO);
\t\telse
\t\t\tmark = high_wmark_pages(zone);
\t\tif (zone_watermark_ok_safe(zone, order, mark, highest_zoneidx))
"""
vs_new = """\t\tif (sysctl_numa_balancing_mode & NUMA_BALANCING_MEMORY_TIERING)
\t\t\tmark = wmark_pages(zone, WMARK_PROMO);
\t\telse
\t\t\tmark = high_wmark_pages(zone);
\t\ttrace_android_vh_mm_get_zone_mark(zone, &mark);
\t\tif (zone_watermark_ok_safe(zone, order, mark, highest_zoneidx))
"""
replace_once("mm/vmscan.c", vs_old, vs_new,
             "call android_vh_mm_get_zone_mark in pgdat_balanced")

# 4. C17 exports cgroup_add_dfl_cftypes (00_DREAM / hybridswap_zram.ko uses it);
#    the C16 tree defines the function but does not export it.
cg_old = """\treturn cgroup_add_cftypes(ss, cfts);
}

/**
 * cgroup_add_legacy_cftypes - add an array of cftypes for legacy hierarchies
"""
cg_new = """\treturn cgroup_add_cftypes(ss, cfts);
}
EXPORT_SYMBOL_GPL(cgroup_add_dfl_cftypes);

/**
 * cgroup_add_legacy_cftypes - add an array of cftypes for legacy hierarchies
"""
replace_once("kernel/cgroup/cgroup.c", cg_old, cg_new,
             "export cgroup_add_dfl_cftypes for C17 hybridswap_zram")

# 5. Export both new tracepoints to modules (same place all mm hooks are exported).
vh = root / "drivers/android/vendor_hooks.c"
text = vh.read_text()
exports = [
    "android_vh_page_cache_ra_order_bypass",
    "android_vh_mm_get_zone_mark",
]
add = "".join(f"EXPORT_TRACEPOINT_SYMBOL_GPL({name});\n" for name in exports
              if f"EXPORT_TRACEPOINT_SYMBOL_GPL({name});" not in text)
if add:
    if not text.endswith("\n"):
        text += "\n"
    vh.write_text(text + add)
    print("[c17-compat] exported: " + ", ".join(exports))
else:
    print("[c17-compat] already exported")

print("[c17-compat] OK: all C17 vendor hook patches applied")
