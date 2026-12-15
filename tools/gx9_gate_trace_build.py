#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建 GX9 三键门五值 trace blob（离线，不接触相机）

用法：
    python tools/gx9_gate_trace_build.py check
    python tools/gx9_gate_trace_build.py emit
    python tools/gx9_gate_trace_build.py dasm
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gx9_minbuild as M  # noqa: E402

SRC = ROOT / "archive" / "legacy" / "port" / "gx9_gate_trace.c"
LD = ROOT / "archive" / "legacy" / "port" / "gx9_gate_trace.ld"
BASE = 0x84770000
LOG = 0x84771000


def build() -> tuple[bytes, dict]:
    tools = M.C.find_tools()
    tmp = Path(tempfile.mkdtemp(prefix="gx9trace-"))
    elf, _obj = M._compile_link(tools, SRC, LD, M.CFLAGS, tmp, "trace")
    entry = M._sym(tools, elf, "gx9_trace_entry")
    if (entry & ~1) != BASE:
        raise SystemExit(f"⛔ gx9_trace_entry @ {entry:#x}，期望 {BASE:#x}")
    binp = tmp / "trace.bin"
    M._objcopy(tools, elf, binp, (".text.entry", ".text", ".rodata", ".data"))
    blob = binp.read_bytes()
    if len(blob) > (LOG - BASE):
        raise SystemExit(f"⛔ trace blob 太大：{len(blob):,} B（上限 {LOG - BASE:,}）")
    return blob, dict(elf=str(elf), tmp=str(tmp), entry=entry)


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    blob, info = build()
    print(f"=== GX9 三键门 trace blob ===")
    print(f"  size     {len(blob):,} B  @ {BASE:#x}")
    print(f"  log      {LOG:#x}（10 × u32）")
    print(f"  sha256   {hashlib.sha256(blob).hexdigest()}")
    print("  ✅ 入口/未定义符号/大小检查通过")

    if cmd == "dasm":
        import capstone as cs
        md = cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB)
        for ins in md.disasm(blob, BASE):
            print(f"  {ins.address:#010x}  {ins.bytes.hex():<10} "
                  f"{ins.mnemonic:<9} {ins.op_str}")
        return 0
    if cmd == "check":
        return 0
    if cmd == "emit":
        out = ROOT / "out"
        out.mkdir(parents=True, exist_ok=True)
        (out / "GX9TRACE.bin").write_bytes(blob)
        print(f"\n已写出 {out / 'GX9TRACE.bin'}  ({len(blob):,} B)")
        return 0
    print(f"未知命令 {cmd!r}（check | emit | dasm）", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
