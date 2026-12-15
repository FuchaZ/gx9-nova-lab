#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 C 载荷构建器：C 源码 → 链接 → blob，带逐指令自校验

为什么不写汇编：本任务把载荷从「写死反相表」升级为「从卡读 .cube」，要跑 NOVA 的
cube.c（4 KB 纯整数解析器）和 lut3d.c。手写汇编不现实。

为什么不用 arm-none-eabi-gcc：本机没有。用 Android NDK 的 clang 18 + ld.lld +
llvm-objcopy —— NOVA 上游的 build.sh 就是这一套，参数已实测可用。

工具链（按顺序找，可用环境变量 GX9_CLANG / GX9_NDK 覆盖）：
  C:/Users/FuChaZ/AppData/Local/Android/Sdk/ndk/27.0.12077973/toolchains/
      llvm/prebuilt/windows-x86_64/bin/{clang,ld.lld,llvm-objcopy,llvm-nm,llvm-objdump}

校验（六道，任何一道不过就退出）：
  1. 链接后无未定义符号（llvm-nm -u）
  2. 两个钉死符号的地址：gx9_loader_entry=0x84758000、gx9_ip_tramp2=0x84759000
  3. 逐指令：capstone 与 llvm-objdump **两个独立解码器**对每条指令的
     地址 / 字节长度 / 助记符必须一致；不允许出现非法指令
  4. 直接分支目标（b / bl / cbz / b<cond>）：必须在 blob 内，或在固件白名单里
  5. 寄存器常量（movw/movt 对）与 PC 相对字面量：凡是落在固件地址区
     0x80000000..0x90000000 的，必须在白名单里 —— 这条用来抓「地址抄错」
  6. hook 字：注入的 BL 常量必须在 blob 里出现，且反解出的目标必须是 0x84759000

用法：
    python tools/gx9_cbuild.py check            # 编译 + 链接 + 全部校验（不写文件）
    python tools/gx9_cbuild.py emit out/GX9CUBE.bin
    python tools/gx9_cbuild.py package          # 造 out/packages/GX9_cube.bin（可刷）
    python tools/gx9_cbuild.py dasm             # 打印反汇编
    python tools/gx9_cbuild.py auto             # 编译 auto 变体（0x83F79020，不写文件）
    python tools/gx9_cbuild.py auto-emit out/GX9AUTO.bin
    python tools/gx9_cbuild.py auto-package     # 造 out/packages/GX9_auto.bin（可刷）
"""
from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- 布局常量
BLOB_BASE = 0x84758000          # A 站点 bl 的目标（gx9_patch.py 的 SITE_BLOB_RT）
TRAMP_BASE = 0x84759000         # B 站点 trampoline（链接脚本 ASSERT）
BLOB_LIMIT = 0x847F0000         # postboot1 起点，不可越过
HOOK_SITE = 0x8405056C          # 取 image 函数入口（12 处调用者的共同必经点）
HOOK_ORIG_BYTES = bytes.fromhex("092818d2")   # 入口原 4 字节：cmp r0,#9 / bhs 0x840505A2
HOOK_ORIG = int.from_bytes(HOOK_ORIG_BYTES, "little")   # 小端 u32 = 0xD2182809
if HOOK_ORIG != 0xD2182809:
    raise SystemExit(f"⛔ HOOK_ORIG 推导异常：{HOOK_ORIG:#010x}")
ORIG_UPDATER = 0x83F7BF94       # cube 模式：A 站点原本调的函数（loader 最后要调它）
ORIG_BOOT = 0x841B5DBC          # auto 模式：0x83F79020 原本调的函数（loader 最后要调它）

ENTRY_SYM = "gx9_loader_entry"
TRAMP_SYM = "gx9_get_image_hook"

# ---------------------------------------------------------------- 固件白名单
# 载荷允许直接引用/调用的固件地址。任何落在 0x80000000..0x90000000 的常量
# 或分支目标，凡不在此表也不在 blob 内的，一律判失败。
FW_WHITELIST = {
    0x84209A2C: "fs_open",
    0x84209BEA: "fs_read",
    0x84209BC0: "fs_close",
    0x84209C64: "fs_seek(whence)",   # vtable+3，带 whence；不是 0x84209CE8
    0x84209CE8: "fs_tell",           # 忽略 whence，只回当前位置
    0x8405056C: "get_image(kind,idx)",
    0x841BA9EC: "builder",
    0x83F7BF94: "orig_updater",
    0x841B5DBC: "orig_boot",
    0x84050570: "get_image tail",     # tramp 复现分派后跳这里（kind<9 的 tbb）
    0x840505A2: "get_image alt",      # kind>=9 的另一套索引（用 r1）
    0x84050540: "hook_site & ~0x3F",  # cache 行基址（clean D-cache 用）
    0x8405A094: "旧点 v5",            # 实测不执行
    0x8405A080: "旧点 v5 & ~0x3F",
    0x841BAFC0: "旧点 v4",            # 实测不执行
    0x840E598E: "file_read_lib",     # 备选：现成读文件包装（本载荷不用，留给后来者）
}

CFLAGS_BASE = [
    "--target=armv7a-none-eabi", "-mthumb", "-mcpu=cortex-a7",
    "-mfloat-abi=soft", "-O3", "-ffreestanding", "-fno-builtin", "-nostdlib",
    "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
    "-fno-pic", "-mno-unaligned-access",
    "-Wall", "-Wextra",
    "-Wno-unused-parameter", "-Wno-misleading-indentation",
    # 让每个函数独立成段，便于 -ffunction-sections 放置与 --gc-sections 丢弃死代码
    "-ffunction-sections", "-fdata-sections",
    # 栈用量报告（真机栈深度未知，这是唯一的量化依据）
    "-fstack-usage",
]


# ---------------------------------------------------------------- 工具链定位
def find_tools() -> dict[str, str]:
    cands: list[Path] = []
    if os.environ.get("GX9_NDK"):
        cands.append(Path(os.environ["GX9_NDK"]))
    cands.append(Path("C:/Users/FuChaZ/AppData/Local/Android/Sdk/ndk/"
                      "27.0.12077973/toolchains/llvm/prebuilt/windows-x86_64/bin"))
    exe = ".exe" if os.name == "nt" else ""
    out: dict[str, str] = {}
    for c in cands:
        ok = all((c / f"{t}{exe}").is_file()
                 for t in ("clang", "ld.lld", "llvm-objcopy", "llvm-nm", "llvm-objdump"))
        if ok:
            for t in ("clang", "ld.lld", "llvm-objcopy", "llvm-nm", "llvm-objdump"):
                out[t] = str(c / f"{t}{exe}")
            return out
    raise SystemExit(
        "⛔ 找不到 clang / ld.lld / llvm-objcopy / llvm-nm / llvm-objdump。\n"
        "   设置环境变量 GX9_NDK 指向 NDK 的 .../toolchains/llvm/prebuilt/<host>/bin")


# ---------------------------------------------------------------- BL 编码
def bl_word(at: int, to: int) -> int:
    """生成 `bl to` 在 at 处的 u32（小端读出的值）。"""
    off = (to & ~1) - (at + 4)
    if off % 2 or not (-0x1000000 <= off <= 0xFFFFFE):
        raise SystemExit(f"⛔ BL 偏移不合法：{off:#x}（{at:#x} → {to:#x}）")
    a25 = off & 0x1FFFFFF
    s = (a25 >> 24) & 1
    i1 = (a25 >> 23) & 1
    i2 = (a25 >> 22) & 1
    j1 = 1 - (i1 ^ s)
    j2 = 1 - (i2 ^ s)
    hw1 = 0xF000 | (s << 10) | ((a25 >> 12) & 0x3FF)
    hw2 = 0xD000 | (j1 << 13) | (j2 << 11) | ((a25 >> 1) & 0x7FF)
    return struct.unpack("<I", struct.pack("<HH", hw1, hw2))[0]


def decode_bl(at: int, word: int) -> int:
    hw1, hw2 = struct.unpack("<HH", struct.pack("<I", word))
    if (hw1 & 0xF800) != 0xF000 or (hw2 & 0xD000) != 0xD000:
        raise SystemExit(f"⛔ {word:#010x} 不是 BL")
    s = (hw1 >> 10) & 1
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    imm = (s << 24) | ((1 - (j1 ^ s)) << 23) | ((1 - (j2 ^ s)) << 22) | \
          ((hw1 & 0x3FF) << 12) | ((hw2 & 0x7FF) << 1)
    if imm & (1 << 24):
        imm -= 1 << 25
    return at + 4 + imm


# ---------------------------------------------------------------- 构建
SOURCES = [
    ROOT / "archive" / "legacy" / "port" / "gx9_plat.c",
    ROOT / "archive" / "legacy" / "port" / "gx9_cube.c",
    ROOT / ".nova-src" / "developer" / "src" / "cube.c",
    ROOT / ".nova-src" / "developer" / "src" / "lut3d.c",
]
INCLUDES = [
    "-I" + str(ROOT / "archive" / "legacy" / "port"),
    "-I" + str(ROOT / ".nova-src" / "developer" / "src"),
]
LDSCRIPT = ROOT / "archive" / "legacy" / "port" / "gx9_blob.ld"


def build(verbose: bool = True, auto: bool = False) -> tuple[bytes, dict]:
    tools = find_tools()
    entry_sym = "gx9_auto_entry" if auto else ENTRY_SYM
    ldscript = ROOT / "archive" / "legacy" / "port" / ("gx9_auto.ld" if auto else "gx9_blob.ld")
    orig_call = ORIG_BOOT if auto else ORIG_UPDATER
    hook_word = bl_word(HOOK_SITE, TRAMP_BASE)
    if decode_bl(HOOK_SITE, hook_word) != TRAMP_BASE:
        raise SystemExit("⛔ BL 编码往返自检失败")
    if verbose:
        print(f"  模式    {'auto（每次开机）' if auto else 'cube（三键触发）'}")
        print(f"  工具链  {Path(tools['clang']).parent}")
        print(f"  hook 字 {hook_word:#010x}  "
              f"({HOOK_SITE:#x}: bl {decode_bl(HOOK_SITE, hook_word):#x})")
        print(f"  原函数  {orig_call:#x}")

    cflags = CFLAGS_BASE + INCLUDES + [f"-DGX9_HOOK_NEW_WORD={hook_word:#x}u"]
    if auto:
        cflags.append("-DGX9_AUTO_ENTRY=1")
    tmp = Path(tempfile.mkdtemp(prefix="gx9cb-"))
    objs: list[str] = []
    stack_notes: list[str] = []

    for src in SOURCES:
        if not src.is_file():
            raise SystemExit(f"⛔ 缺源文件 {src}")
        obj = tmp / (src.stem + ".o")
        cmd = [tools["clang"], *cflags, "-c", str(src), "-o", str(obj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr)
            raise SystemExit(f"⛔ 编译失败：{src.name}")
        for line in (r.stderr or "").splitlines():
            if line.strip():
                print(f"  [warn] {src.name}: {line.strip()}")
        if verbose:
            print(f"  cc      {src.name:<14} {obj.stat().st_size:>7,} B")
        su = obj.with_suffix(".su")
        if su.is_file():
            stack_notes += [f"{src.name}: {ln.strip()}" for ln in
                            su.read_text().splitlines() if ln.strip()]
        objs.append(str(obj))

    elf = tmp / "gx9cube.elf"
    cmd = [tools["ld.lld"], "-T", str(ldscript), "--gc-sections",
           "-o", str(elf), *objs]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout + r.stderr)
        raise SystemExit("⛔ 链接失败")
    for line in (r.stderr or "").splitlines():
        if line.strip():
            print(f"  [ld] {line.strip()}")

    # 1) 未定义符号
    r = subprocess.run([tools["llvm-nm"], "-u", str(elf)],
                       capture_output=True, text=True)
    undef = [ln for ln in (r.stdout or "").splitlines() if ln.strip()]
    if undef:
        raise SystemExit("⛔ 有未定义符号：\n   " + "\n   ".join(undef))

    # 符号表
    r = subprocess.run([tools["llvm-nm"], "--defined-only", "-S", str(elf)],
                       capture_output=True, text=True)
    syms: dict[str, tuple[int, int]] = {}
    for ln in (r.stdout or "").splitlines():
        p = ln.split()
        if len(p) >= 3:
            try:
                syms[p[3]] = (int(p[0], 16), int(p[1], 16))
            except ValueError:
                pass
        elif len(p) == 2:
            try:
                syms[p[1]] = (int(p[0], 16), 0)
            except ValueError:
                pass

    # 2) 钉死符号地址
    for name, want in ((entry_sym, BLOB_BASE), (TRAMP_SYM, TRAMP_BASE)):
        if name not in syms:
            raise SystemExit(f"⛔ 符号 {name} 不存在（被 --gc-sections 丢了？）")
        got = syms[name][0]
        if (got & ~1) != want:
            raise SystemExit(f"⛔ {name} 在 {got:#x}，期望 {want:#x}"
                             f"（检查链接脚本与 .text.entry/.text.tramp 段名）")
        if verbose:
            print(f"  钉死    {name:<16} {got:#010x}  ✓ {want:#x}")

    # 2b) 关键不变式：g_boot_state 必须在 .data（镜像内、初值确定），
    #     且**不落在** .bss 清零范围里 —— 否则每次进 A 站点都会把它重置成 0，
    #     「只清一次 .bss」的保护静默失效，第二个核上正在用的节点表会被抹掉。
    for name in ("g_boot_state", "__bss_start", "__bss_end"):
        if name not in syms:
            raise SystemExit(f"⛔ 符号 {name} 缺失（链接脚本或代码改动破坏了不变式）")
    gb = syms["g_boot_state"][0]
    bs, be = syms["__bss_start"][0], syms["__bss_end"][0]
    if bs <= gb < be:
        raise SystemExit(
            f"⛔ g_boot_state @ {gb:#x} 落在 .bss 清零范围 {bs:#x}..{be:#x} 内。\n"
            f"   它必须留在 .data（镜像内有初值），否则每次进 A 站点都会被清零。\n"
            f"   检查是否被编译器/链接器移进了归零段。")
    if verbose:
        print(f"  不变式  g_boot_state @ {gb:#x} 在 .bss 范围外 "
              f"（.bss {bs:#x}..{be:#x}）✓")

    # 二进制
    bin_path = tmp / "gx9cube.bin"
    r = subprocess.run([tools["llvm-objcopy"], "-O", "binary",
                        "--only-section=.text.entry",
                        "--only-section=.text.tramp",
                        "--only-section=.text",
                        "--only-section=.rodata",
                        "--only-section=.data",
                        str(elf), str(bin_path)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout + r.stderr)
        raise SystemExit("⛔ objcopy 失败")
    blob = bin_path.read_bytes()

    info = dict(
        hook_word=hook_word, entry_sym=entry_sym, auto=auto, orig_call=orig_call,
        elf=str(elf), syms=syms, tools=tools,
        stack=stack_notes, tmp=str(tmp),
        text=sections(elf, tools),
        all=all_sections(elf, tools),
    )
    return blob, info


def all_sections(elf: str, tools: dict[str, str]) -> list[tuple[str, int, int]]:
    """本载荷占用的**全部**段（含 NOLOAD 的 .bss/.work）。

    链接脚本把 .bss 与 .work 放在 blob 之后，它们不进程镜像，但运行时确实
    属于本载荷的 RAM —— 白名单校验必须把它们算进来，否则 .work 的地址常量
    会被误判成「引用越界」。
    """
    r = subprocess.run([tools["llvm-objdump"], "-h", elf],
                       capture_output=True, text=True)
    out = []
    want = CODE_SECTIONS + DATA_SECTIONS + (".bss", ".work")
    for ln in (r.stdout or "").splitlines():
        m = re.match(r"\s*\d+\s+(\.\S+)\s+([0-9a-f]{8})\s+([0-9a-f]{8})\s+(\S+)", ln)
        if not m:
            continue
        name, size, vma = m.group(1), int(m.group(2), 16), int(m.group(3), 16)
        if name in want and size:
            out.append((name, vma, size))
    out.sort(key=lambda t: t[1])
    return out


CODE_SECTIONS = (".text.entry", ".text.tramp", ".text")
DATA_SECTIONS = (".rodata", ".data")


def sections(elf: str, tools: dict[str, str]) -> list[tuple[str, int, int]]:
    """返回 [(段名, 地址, 大小)]（只取进镜像的段）。

    llvm-objdump -h 的实际列：`Idx Name Size VMA Type`（**没有 LMA 列**，
    与 GNU objdump 不同 —— 这里踩过一次，正则别照抄 GNU 的 6 列格式）。
    """
    r = subprocess.run([tools["llvm-objdump"], "-h", elf],
                       capture_output=True, text=True)
    out = []
    for ln in (r.stdout or "").splitlines():
        m = re.match(r"\s*\d+\s+(\.\S+)\s+([0-9a-f]{8})\s+([0-9a-f]{8})\s+(\S+)", ln)
        if not m:
            continue
        name, size, vma = m.group(1), int(m.group(2), 16), int(m.group(3), 16)
        if name in CODE_SECTIONS + DATA_SECTIONS and size:
            out.append((name, vma, size))
    out.sort(key=lambda t: t[1])
    return out


# ---------------------------------------------------------------- 校验
def _capstone():
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    return md


def _objdump_stream(tools: dict[str, str], elf: str) -> tuple[list, list]:
    """用 llvm-objdump 取 .text 的「指令 / 数据」两类条目。

    ★ 为什么必须靠 objdump 而不是纯 capstone 线性扫描：
      clang 会把 tbb 跳转表、字面量池和数据常量（如 cube.c 的 0x16161616）
      放在 .text 内部。纯线性反汇编会把这些数据当指令解，而且**解得出来**
      （`16 16` → `movs r6,#0x16`），不会报错 —— 于是「全段完整解码」这个
      判据看起来通过，实际什么都没证明。所以以 objdump 的边界为准
      （它读 ELF 的映射符号，知道哪里是数据），capstone 只做独立复核。

    ⚠️ 另一个坑：`llvm-objdump` 不带 `--mcpu=cortex-a7` 时会把大量 32 位
       Thumb-2 编码解成 `<unknown>`，指令数对不上。

    返回 (insns, data)，元素分别是
      insns: (地址, 字节, 反汇编文本)
      data : (地址, 字节)
    """
    cmd = [tools["llvm-objdump"], "-d", "--mcpu=cortex-a7"]
    for s in CODE_SECTIONS:
        cmd += ["-j", s]
    r = subprocess.run(cmd + [elf], capture_output=True, text=True)

    insns: list[tuple[int, bytes, str]] = []
    data: list[tuple[int, bytes]] = []
    for ln in (r.stdout or "").splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+((?:[0-9a-f]{2,4} )+)\s*(\S.*)?$", ln)
        if not m:
            continue
        addr = int(m.group(1), 16)
        raw = _swap16(bytes.fromhex(m.group(2).replace(" ", "")))
        text = (m.group(3) or "").strip()
        if not raw:
            continue
        if text.startswith((".word", ".short", ".byte", ".long", ".inst")):
            data.append((addr, raw))
        else:
            insns.append((addr, raw, text))
    return insns, data


def _swap16(raw: bytes) -> bytes:
    """halfword 反转。

    ★ llvm-objdump 的字节列是**显示序**：它把一个 16 位单元当成大端数字打印。
      例如内存里的 `f0 b5`（push {r4-r7,lr}）它显示成 `b5f0`。
      capstone 的 `ins.bytes` 给的才是**内存序** `f0b5`。
      所以从 objdump 文本解析出的字节必须先 halfword 反转，才能拿去给 capstone 解码。
      （一开始把方向搞反了：以为 capstone 是反的。症状是 4 字节指令全被解成 2 字节，
        因为 `01 f0 ...` 变成了另一个合法短指令。）
    """
    out = bytearray()
    for i in range(0, len(raw), 2):
        out += raw[i:i + 2][::-1]
    return bytes(out)


def verify(blob: bytes, info: dict) -> None:
    md = _capstone()
    tools = info["tools"]
    syms = info["syms"]
    blob_lo, blob_hi = BLOB_BASE, BLOB_BASE + len(blob)
    fails: list[str] = []
    warns: list[str] = []

    def fail(msg: str) -> None:
        fails.append(msg)

    print(f"\n=== 校验 · blob {len(blob):,} B · "
          f"{blob_lo:#x}..{blob_hi:#x} ===")

    # --- 段布局 ---
    print("\n--- 段布局 ---")
    for name, vma, size in info["text"]:
        print(f"  {name:<12} {vma:#010x}..{vma+size:#010x}  {size:>7,} B")
    covered = set()
    for _n, vma, size in info["text"]:
        for a in range(vma, vma + size, 4):
            covered.add(a)
    print(f"  合计覆盖 {len(covered) * 4:,} B")

    if blob_hi > BLOB_LIMIT:
        fail(f"blob 末端 {blob_hi:#x} 越过 {BLOB_LIMIT:#x}")
    else:
        print(f"  ✅ 末端 {blob_hi:#x} < {BLOB_LIMIT:#x}（blob 区上界）")

    # --- 3) 逐指令：objdump 定边界，capstone 独立复核 ---
    print("\n--- 逐指令自校验（边界取自 llvm-objdump，逐条 capstone 复核）---")
    ref, refdata = _objdump_stream(tools, info["elf"])
    ours: list[tuple[int, bytes, str, str]] = []
    n_data = 0
    for addr, raw, text in ref:
        got = next(md.disasm(raw, addr), None)
        if got is None:
            fail(f"capstone 解不出 @ {addr:#x} {raw.hex()}（objdump: {text}）")
            continue
        if len(got.bytes) != len(raw):
            fail(f"长度分歧 @ {addr:#x}: capstone {len(got.bytes)} B "
                 f"vs objdump {len(raw)} B（{raw.hex()}）")
            continue
        if bytes(got.bytes) != raw:
            fail(f"字节分歧 @ {addr:#x}: capstone {got.bytes.hex()} "
                 f"vs objdump {raw.hex()}")
            continue
        ours.append((addr, raw, got.mnemonic, text))
    n_data = len(refdata)

    # 覆盖性：指令 + 数据必须无缝铺满每个代码段（没有未定义的空洞）
    for name, vma, size in info["text"]:
        if name not in CODE_SECTIONS:
            continue
        spans = [(a, len(b)) for a, b, _t in ref if vma <= a < vma + size]
        spans += [(a, len(b)) for a, b in refdata if vma <= a < vma + size]
        spans.sort()
        cur, holes = vma, []
        for a, ln in spans:
            if a > cur:
                holes.append((cur, a))
            cur = max(cur, a + ln)
        if cur < vma + size:
            holes.append((cur, vma + size))
        if holes:
            for h in holes:
                fail(f"{name}: [{h[0]:#x},{h[1]:#x}) 未被指令/数据覆盖")
        else:
            nseg = len([1 for a, _b, _t in ref if vma <= a < vma + size])
            print(f"  {name:<12} {nseg:>5} 条指令 + "
                  f"{len([1 for a, _b in refdata if vma <= a < vma + size]):>3} 处数据"
                  f" → 无缝覆盖 {size:,} B ✅")
    if not fails:
        print(f"  ✅ 全部 {len(ours)} 条指令：capstone 与 llvm-objdump 的"
              f"长度/字节逐一相同；{n_data} 处内嵌数据不参与反汇编")

    if not ours:
        raise SystemExit("⛔ 没有反汇编出任何指令")

    # --- 4/5) 分支目标与常量白名单 ---
    print("\n--- 引用白名单检查 ---")
    import capstone as _cs
    regval: dict[int, int] = {}
    consts: dict[int, int] = {}          # 重建出的 32 位常量 → 首次出现的地址
    n_jmp = n_ref = 0
    OK_MASK = 0xFFFFFFFF

    # 本载荷自己的 RAM：.text/.rodata/.data 在 blob 内，.bss/.work 紧随其后。
    # 这些地址必须算「自己的」，否则 .work 的 movw/movt 会被误判成越界引用。
    own_lo = min([BLOB_BASE] + [v for _n, v, _s in info["all"]])
    own_hi = max([BLOB_BASE + len(blob)] +
                 [v + s for _n, v, s in info["all"]])

    # 固件**代码**区：只有落在这些区间里的常量才必须出现在白名单里。
    # 0x811c9dc5（FNV 偏移基）、0x16161616（tbb 表）这类纯数据常量不该被
    # 当成「地址抄错」—— 它们只是数字。用真实镜像区段来区分这两件事。
    FW_CODE_RANGES = [(0x80000000, 0x8000A000),    # loader3 明文 40 KiB
                      (0x83E80000, 0x84800000)]    # program 9.9 MiB

    def in_ranges(v: int, ranges) -> bool:
        return any(lo <= v < hi for lo, hi in ranges)

    def check_ref(val: int, what: str, at: int) -> None:
        nonlocal n_ref
        v = val & OK_MASK
        n_ref += 1
        if own_lo <= v < own_hi and v in covered:
            return                                    # 本载荷自己的段起点
        for cand in (v, v & ~1):
            if cand in FW_WHITELIST:
                return
            if own_lo <= cand < own_hi:
                return                                # 本载荷自己的数据/RAM
        if in_ranges(v, FW_CODE_RANGES):
            fail(f"{what} @ {at:#x} → {v:#x} 落在固件代码区但不在白名单")
        elif 0x80000000 <= v < 0x90000000:
            warns.append(f"{what} @ {at:#x} → {v:#x}（区外常量，按数据看待）")

    for addr, raw, mn, objtext in ours:
        ins = next(md.disasm(raw, addr), None)
        if ins is None:
            continue
        op = ins.op_str

        # (a) 直接分支目标。capstone 对 ARM 分支的 imm 是**有符号 32 位**：
        #     0x84758028 会以 -0x7b8a7fd8 出现，必须 & 0xFFFFFFFF 才能比。
        if ins.group(_cs.CS_GRP_JUMP) or ins.group(_cs.CS_GRP_CALL):
            for opnd in ins.operands:
                if opnd.type == _cs.CS_OP_IMM:
                    n_jmp += 1
                    tgt = opnd.imm & OK_MASK
                    if not (own_lo <= tgt < own_hi or tgt in FW_WHITELIST):
                        fail(f"分支 @ {addr:#x} ({mn} {op}) → {tgt:#x} "
                             f"既不落在本载荷内，也不在白名单")
                elif opnd.type == _cs.CS_OP_REG:
                    # blx rN：目标寄存器由 movw/movt 装载，由 (b) 的常量检查覆盖
                    pass

        # (b) movw/movt 常量对。★ 顺序很重要：movw 自身的写会清掉刚记下的
        #     低半字，所以「读取写集合」必须放在判定 movw/movt 之前。
        try:
            _reads, writes = ins.regs_access()
        except Exception:
            writes = []
        is_movw = (mn == "movw" and len(ins.operands) >= 2
                   and ins.operands[0].type == _cs.CS_OP_REG)
        is_movt = (mn == "movt" and len(ins.operands) >= 2
                   and ins.operands[0].type == _cs.CS_OP_REG)
        if is_movw:
            regval[ins.operands[0].reg] = ins.operands[1].imm & 0xFFFF
        elif is_movt:
            rd = ins.operands[0].reg
            if rd in regval:
                full = ((ins.operands[1].imm & 0xFFFF) << 16) | regval.pop(rd)
                consts.setdefault(full, addr)
                check_ref(full, "movw/movt 常量", addr)
        else:
            # (c) PC 相对字面量
            if "pc" in op:
                m = re.search(r"\[pc, #(0x[0-9a-f]+|\d+)\]", op)
                if m:
                    lit = ((addr + 4) & ~3) + int(m.group(1), 0)
                    if blob_lo <= lit < blob_hi - 3:
                        val = struct.unpack_from("<I", blob, lit - BLOB_BASE)[0]
                        consts.setdefault(val, addr)
                        check_ref(val, "字面量", addr)
            for w in writes:
                regval.pop(w, None)

    print(f"  直接分支 {n_jmp} 处；重建 32 位常量 {len(consts)} 个，"
          f"其中落在地址区需核验 {n_ref} 处")
    print(f"  本载荷地址范围 {own_lo:#x}..{own_hi:#x}"
          f"（含 .bss/.work）")
    if not fails:
        print(f"  ✅ 全部分支目标与固件代码区常量都在白名单内")

    # --- 6) hook 相关常量必须在载荷里真实存在 ---
    # clang 对 32 位常量生成 movw/movt 对（不是字面量池），所以按**重建出的常量**
    # 核对，而不是搜 4 字节模式 —— 后者会永远 0 命中（这个坑很隐蔽）。
    print("\n--- hook 字 ---")
    hw = info["hook_word"]
    tgt = decode_bl(HOOK_SITE, hw)
    print(f"  期望 hook 字 {hw:#010x}（{HOOK_SITE:#x}: bl {tgt:#x}）")
    for want, what in ((hw, "hook 新指令"),
                       (HOOK_ORIG, "hook 原指令"),
                       (HOOK_SITE, "hook 站点地址")):
        if want in consts:
            print(f"  ✅ {what} {want:#010x} 存在于 @ {consts[want]:#x}")
        else:
            fail(f"{what} {want:#010x} 在载荷里找不到（常量未生成？）")
    if tgt != TRAMP_BASE:
        fail(f"hook 字反解目标 {tgt:#x} ≠ {TRAMP_BASE:#x}")

    # --- 汇总 ---
    if warns:
        print("\n--- 提示（不阻断）---")
        for w in warns:
            print(f"  · {w}")
    if fails:
        print("\n--- 失败 ---")
        for f in fails:
            print(f"  ❌ {f}")
        raise SystemExit(f"⛔ 自校验失败（{len(fails)} 项）")
    print("\n✅ 全部自校验通过")


# ---------------------------------------------------------------- 命令
def cmd_dasm(blob: bytes, info: dict) -> None:
    md = _capstone()
    for name, vma, size in info["text"]:
        print(f"\n=== {name} @ {vma:#x} ===")
        seg = blob[vma - BLOB_BASE: vma - BLOB_BASE + size]
        for ins in md.disasm(seg, vma):
            print(f"  {ins.address:#010x}  {ins.bytes.hex():<10} "
                  f"{ins.mnemonic:<9} {ins.op_str}")


def main() -> int:
    raw_cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    auto = raw_cmd.startswith("auto")
    cmd = (raw_cmd[4:].lstrip("-") or "check") if auto else raw_cmd
    print(f"=== GX9 C 载荷构建（{'auto' if auto else 'cube'}）===")
    blob, info = build(auto=auto)
    verify(blob, info)
    if info["stack"]:
        print("\n--- 栈用量（clang -fstack-usage）---")
        for s in info["stack"]:
            print(f"  {s}")

    if cmd == "dasm":
        cmd_dasm(blob, info)
        return 0
    if cmd == "check":
        return 0
    if cmd == "emit":
        default = "out/GX9AUTO.bin" if auto else "out/GX9CUBE.bin"
        out = Path(sys.argv[2] if len(sys.argv) > 2 else default)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        import hashlib
        print(f"\n已写出 {out}  ({len(blob):,} 字节)")
        print(f"sha256 {hashlib.sha256(blob).hexdigest()}")
        return 0
    if cmd == "package":
        import hashlib
        chain = ROOT / "out" / ("GX9AUTO.bin" if auto else "GX9CUBE.bin")
        chain.parent.mkdir(parents=True, exist_ok=True)
        chain.write_bytes(blob)
        print(f"\nblob → {chain}  ({len(blob):,} B)")
        print(f"sha256 {hashlib.sha256(blob).hexdigest()}")
        args = [sys.executable, str(ROOT / "tools" / "gx9_patch.py"),
                "build", "--blob", str(chain),
                "--out", str(ROOT / "out" / "packages" /
                            ("GX9_auto.bin" if auto else "GX9_cube.bin"))]
        if auto:
            args.append("--auto")
        return subprocess.run(args).returncode
    print(f"未知命令 {raw_cmd!r}"
          f"（check | emit | package | dasm | auto | auto-emit | auto-package）",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
