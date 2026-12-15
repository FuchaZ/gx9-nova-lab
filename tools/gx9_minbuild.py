#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 最小原生插件 loader 的离线构建/校验（原型，不造可刷包）

用法：
    python tools/gx9_minbuild.py check          # 编译 + 校验，不写文件
    python tools/gx9_minbuild.py emit           # 写 out/GX9MIN.bin + out/GX9MINPLUGIN.bin
    python tools/gx9_minbuild.py dasm           # 打印 loader 反汇编

默认按 auto 模式（原函数 0x841B5DBC）；--cube 切到 0x83F7BF94。
--flags 0x800 可改 open 的 flags（默认 0x0401，来自上游文档）。

这不是可刷包：四个原生文件 API 的 flags/read 参数仍需真机/模拟确认。
"""
from __future__ import annotations

import hashlib
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gx9_cbuild as C  # noqa: E402

SRC_LOADER = ROOT / "archive" / "legacy" / "port" / "gx9_min_loader.c"
LD_LOADER = ROOT / "archive" / "legacy" / "port" / "gx9_min.ld"
SRC_PLUGIN = ROOT / "archive" / "legacy" / "port" / "gx9_min_plugin.c"
LD_PLUGIN = ROOT / "archive" / "legacy" / "port" / "gx9_min_plugin.ld"

LOADER_BASE = 0x84758000
PLUGIN_BASE = 0x84770000
PLUGIN_ENTRY_OFF = 0x20
HDR_LEN = 0x18
MAGIC = 0x50395847  # 'GX9P'

CFLAGS = [
    "--target=armv7a-none-eabi", "-mthumb", "-mcpu=cortex-a7",
    "-mfloat-abi=soft", "-O2", "-ffreestanding", "-fno-builtin", "-nostdlib",
    "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
    "-fno-pic", "-mno-unaligned-access",
    "-Wall", "-Wextra", "-Wno-unused-parameter",
    "-Wno-int-to-pointer-cast", "-Wno-pointer-to-int-cast",
    "-ffunction-sections", "-fdata-sections", "-fstack-usage",
]

# 允许的固件/插件地址（even 与 odd 都收）
ALLOWED = {
    0x840EBB48, 0x840EBB49,   # parse_path
    0x8409A0A4, 0x8409A0A5,   # open
    0x83FEF620, 0x83FEF621,   # read
    0x84098136, 0x84098137,   # close
    0x841B5DBC, 0x841B5DBD,   # auto 原函数
    0x83F7BF94, 0x83F7BF95,   # cube 原函数
    PLUGIN_BASE, PLUGIN_BASE + PLUGIN_ENTRY_OFF,
    PLUGIN_BASE + PLUGIN_ENTRY_OFF + 1,
}


def _run(cmd: list[str], what: str) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout + r.stderr)
        raise SystemExit(f"⛔ {what} 失败")


def _sym(tools: dict[str, str], elf: Path, name: str) -> int:
    r = subprocess.run([tools["llvm-nm"], "--defined-only", "-S", str(elf)],
                       capture_output=True, text=True)
    for ln in (r.stdout or "").splitlines():
        p = ln.split()
        if len(p) >= 3 and p[-1] == name:
            return int(p[0], 16)
        if len(p) >= 2 and p[-1] == name:
            return int(p[0], 16)
    raise SystemExit(f"⛔ 符号 {name} 不存在")


def _undef(tools: dict[str, str], elf: Path) -> None:
    r = subprocess.run([tools["llvm-nm"], "-u", str(elf)],
                       capture_output=True, text=True)
    if (r.stdout or "").strip():
        raise SystemExit("⛔ 有未定义符号：\n" + r.stdout)


def _objcopy(tools: dict[str, str], elf: Path, binp: Path,
             sections: tuple[str, ...]) -> None:
    cmd = [tools["llvm-objcopy"], "-O", "binary"]
    for s in sections:
        cmd += ["--only-section", s]
    cmd += [str(elf), str(binp)]
    _run(cmd, "objcopy")


def _compile_link(tools: dict[str, str], src: Path, ld: Path,
                  cflags: list[str], outdir: Path, stem: str) -> tuple[Path, Path]:
    obj = outdir / (stem + ".o")
    elf = outdir / (stem + ".elf")
    _run([tools["clang"], *cflags, "-c", str(src), "-o", str(obj)], f"编译 {src.name}")
    _run([tools["ld.lld"], "-T", str(ld), "--gc-sections",
          "-o", str(elf), str(obj)], f"链接 {src.name}")
    _undef(tools, elf)
    return elf, obj


def _check_refs(blob: bytes) -> None:
    import capstone as cs
    md = C._capstone()
    own_lo, own_hi = LOADER_BASE, LOADER_BASE + len(blob) + 4
    regval: dict[int, int] = {}
    for ins in md.disasm(blob, LOADER_BASE):
        mn = ins.mnemonic
        if ins.group(cs.CS_GRP_JUMP) or ins.group(cs.CS_GRP_CALL):
            for op in ins.operands:
                if op.type == cs.CS_OP_IMM:
                    tgt = op.imm & 0xFFFFFFFF
                    if not (own_lo <= tgt < own_hi or tgt in ALLOWED):
                        raise SystemExit(
                            f"⛔ 分支 @ {ins.address:#x} → {tgt:#x} 不在允许范围")
        try:
            _reads, writes = ins.regs_access()
        except Exception:
            writes = []
        if mn == "movw" and len(ins.operands) >= 2:
            rd = ins.operands[0].reg
            regval[rd] = ins.operands[1].imm & 0xFFFF
        elif mn == "movt" and len(ins.operands) >= 2:
            rd = ins.operands[0].reg
            if rd in regval:
                full = ((ins.operands[1].imm & 0xFFFF) << 16) | regval.pop(rd)
                if 0x80000000 <= full < 0x90000000 and not (
                        own_lo <= full < own_hi or full in ALLOWED):
                    raise SystemExit(
                        f"⛔ 常量 @ {ins.address:#x} → {full:#x} 不在允许范围")
        else:
            for w in writes:
                regval.pop(w, None)


def _build_loader(auto: bool, flags: int) -> tuple[bytes, dict]:
    tools = C.find_tools()
    cflags = list(CFLAGS)
    if auto:
        cflags.append("-DGX9_AUTO_ENTRY=1")
    cflags.append(f"-DGX9_OPEN_FLAGS={flags:#x}u")
    tmp = Path(tempfile.mkdtemp(prefix="gx9min-"))
    elf, _obj = _compile_link(tools, SRC_LOADER, LD_LOADER, cflags, tmp, "loader")
    entry = _sym(tools, elf, "gx9_min_entry")
    if (entry & ~1) != LOADER_BASE:
        raise SystemExit(f"⛔ gx9_min_entry @ {entry:#x}，期望 {LOADER_BASE:#x}")
    binp = tmp / "loader.bin"
    _objcopy(tools, elf, binp,
             (".text.entry", ".text", ".rodata", ".data"))
    blob = binp.read_bytes()
    print(f"  debug: loader {len(blob):#x} B; path@"
          f"{blob.find(b'a:\\GX9.PLG'):#x}; elf {elf}")
    if len(blob) > 0x2000:
        raise SystemExit(f"⛔ loader 太大：{len(blob):,} B（上限 0x2000）")
    _check_refs(blob)
    return blob, dict(elf=str(elf), tmp=str(tmp), entry=entry)


def _build_plugin() -> tuple[bytes, bytes, dict]:
    tools = C.find_tools()
    tmp = Path(tempfile.mkdtemp(prefix="gx9minp-"))
    elf, _obj = _compile_link(tools, SRC_PLUGIN, LD_PLUGIN, CFLAGS, tmp, "plugin")
    entry = _sym(tools, elf, "gx9_min_plugin_entry")
    if (entry & ~1) != PLUGIN_BASE + PLUGIN_ENTRY_OFF:
        raise SystemExit(
            f"⛔ gx9_min_plugin_entry @ {entry:#x}，"
            f"期望 {PLUGIN_BASE + PLUGIN_ENTRY_OFF:#x}")
    binp = tmp / "plugin.bin"
    _objcopy(tools, elf, binp, (".text", ".rodata", ".data"))
    payload = binp.read_bytes()
    size = HDR_LEN + len(payload)
    hdr = struct.pack("<6I", MAGIC, 1, PLUGIN_BASE,
                      PLUGIN_ENTRY_OFF, size,
                      zlib.crc32(payload) & 0xFFFFFFFF)
    assert len(hdr) == HDR_LEN
    plugin = hdr + payload
    return plugin, payload, dict(elf=str(elf), tmp=str(tmp), entry=entry)


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    auto = "--cube" not in sys.argv
    flags = 0x0401
    if "--flags" in sys.argv:
        flags = int(sys.argv[sys.argv.index("--flags") + 1], 0)

    print(f"=== GX9 最小原生 loader（{'auto' if auto else 'cube'}，"
          f"open flags {flags:#x}）===")
    loader, li = _build_loader(auto, flags)
    plugin, payload, pi = _build_plugin()

    print(f"  loader   {len(loader):,} B  @ {LOADER_BASE:#x}  "
          f"sha256 {hashlib.sha256(loader).hexdigest()[:16]}…")
    print(f"  plugin   {len(plugin):,} B（payload {len(payload)} B）"
          f"  @ {PLUGIN_BASE:#x}  entry +{PLUGIN_ENTRY_OFF:#x}")
    print(f"  插件头   GX9P / v1 / load {PLUGIN_BASE:#x} / crc "
          f"{struct.unpack_from('<I', plugin, 20)[0]:#010x}")
    print("  ✅ 入口、未定义符号、大小、分支/常量白名单全部通过")

    if cmd == "dasm":
        import capstone as cs
        md = cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB)
        for ins in md.disasm(loader, LOADER_BASE):
            print(f"  {ins.address:#010x}  {ins.bytes.hex():<10} "
                  f"{ins.mnemonic:<9} {ins.op_str}")
        return 0
    if cmd == "check":
        return 0
    if cmd == "emit":
        out = ROOT / "out"
        out.mkdir(parents=True, exist_ok=True)
        (out / "GX9MIN.bin").write_bytes(loader)
        (out / "GX9MINPLUGIN.bin").write_bytes(plugin)
        print(f"\n已写出 {out / 'GX9MIN.bin'}  ({len(loader):,} B)")
        print(f"已写出 {out / 'GX9MINPLUGIN.bin'}  ({len(plugin):,} B)")
        print(f"sha256 loader {hashlib.sha256(loader).hexdigest()}")
        print(f"sha256 plugin {hashlib.sha256(plugin).hexdigest()}")
        return 0
    print(f"未知命令 {cmd!r}（check | emit | dasm）", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
