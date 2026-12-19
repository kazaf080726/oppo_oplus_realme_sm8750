#!/usr/bin/env python3
"""C17 6.6.118 kexec genksyms-KABI guard (idempotent).

Restores the kexec-off genksyms view for the 15 symbols whose CRC drifts when
CONFIG_KEXEC_CORE=y, without weakening MODVERSIONS and without changing any
real struct layout or kexec code.

Usage:  python3 apply_kexec_kabi_guard.py <kernel_source_root>
        (e.g. .../kernel_workspace/common)
"""
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def patch_kexec_h(path):
    s = open(path, encoding="utf-8").read()
    if "#if defined(CONFIG_KEXEC_CORE) && !defined(__GENKSYMS__)" in s:
        print("kexec.h: already guarded")
        return
    old = "#ifdef CONFIG_KEXEC_CORE\n#include <linux/list.h>\n"
    new = "#if defined(CONFIG_KEXEC_CORE) && !defined(__GENKSYMS__)\n#include <linux/list.h>\n"
    assert s.count(old) == 1, "kexec.h anchor count=%d" % s.count(old)
    open(path, "w", encoding="utf-8").write(s.replace(old, new, 1))
    print("kexec.h: guarded CONFIG_KEXEC_CORE block for __GENKSYMS__")


def patch_cpu_c(path):
    s = open(path, encoding="utf-8").read()
    if "#ifndef __GENKSYMS__\n#include <linux/kexec.h>\n#endif" in s:
        print("cpu.c: already guarded")
        return
    old = "#ifdef CONFIG_KEXEC_CORE\n#include <linux/kexec.h>\n"
    new = "#ifdef CONFIG_KEXEC_CORE\n#ifndef __GENKSYMS__\n#include <linux/kexec.h>\n#endif\n"
    assert s.count(old) == 1, "cpu.c anchor count=%d" % s.count(old)
    open(path, "w", encoding="utf-8").write(s.replace(old, new, 1))
    print("cpu.c: guarded kexec.h include for __GENKSYMS__")


patch_kexec_h(os.path.join(ROOT, "include/linux/kexec.h"))
patch_cpu_c(os.path.join(ROOT, "drivers/base/cpu.c"))
print("kexec genksyms KABI guard: done")
