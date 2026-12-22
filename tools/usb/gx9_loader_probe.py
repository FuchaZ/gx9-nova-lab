#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 loader3 / zboot 探测读取（只读，分级安全）

目的：回答「program 区写坏后还能不能启动」——这是移植的唯一致命阻断点。
     需要看 loader3（启动引导层）的实现，它不在已有的 9.5 MiB dump 里。

安全分级（从最安全到最需谨慎）：
  L1  probe   只读极小样本（0x400 字节/点），确认地址可读、是不是代码
  L2  scan    按块扫一段，带失败自动停
  L3  dump    整段完整 dump

用法：
    python usb/gx9_loader_probe.py probe
    python usb/gx9_loader_probe.py scan 0x80000000 0x80100000
    python usb/gx9_loader_probe.py dump 0x80000000 0x80100000 --out loader3

⚠️ 已知禁忌（交接文档 8.4）：
   - 读 0x40000000 会直接冻结相机（ARM 机上那是 MN103 程序基址），只能拔电池
   - service mode 4 分钟自动关机，每 2 分钟点一下触摸屏保活
   - 中途 SIGINT 可能卡死 USB 链路
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

_DLL_CANDIDATES = [
    os.environ.get("GX80_LIBUSB", ""),
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll"),
]
for _c in _DLL_CANDIDATES:
    if _c and Path(_c).is_file():
        _d = str(Path(_c).parent)
        if _d not in os.environ.get("PATH", ""):
            os.environ["PATH"] = _d + os.pathsep + os.environ.get("PATH", "")
        _FOUND_DLL = _c
        break
else:
    _FOUND_DLL = None

import ctypes.util as _cu  # noqa: E402
_orig = _cu.find_library


def _find(n):
    if n in ("usb-1.0", "libusb-1.0") and _FOUND_DLL:
        return _FOUND_DLL
    return _orig(n)


_cu.find_library = _find

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gx80_usb_probe import LibUSB, check_reply, read_packet  # noqa: E402

VID, PID = 0x04DA, 0x2370
OUT = Path(__file__).resolve().parent.parent / "out" / "mem"

# 绝对不能碰的地址（读它会冻结相机）
FORBIDDEN = [
    (0x40000000, 0x41000000, "MN103 程序基址区，读它会冻结相机"),
    # ── 2026-12-05 实测事故记录 ──────────────────────────────
    # 读 0x7c320000（SDHCI 控制器寄存器）→ USB 批量传输超时，
    # 之后连已知可读的 0x83e80000 也读不到，必须拔电池才恢复。
    # 教训：**硬件外设寄存器区不能按内存读**。下面的外设总线区间全部拦截。
    (0x70000000, 0x80000000, "硬件外设寄存器区（GIC/SDIO/UART/定时器），读它会冻结相机"),
    # ── 2026-12-05 第二次事故记录（RAM 空洞）────────────────────
    # 读 0x85C00000 起连续 320 块 → 每块都 libusb -7 超时，之后连对照组
    # 0x83E80000 也读不到，必须拔电池重上电。
    # 教训升级：不只是「外设寄存器不能读」，**未映射的 RAM 空洞同样会挂掉链路**。
    # 判据必须是「已实测可读」，不能靠「不和外设区重叠」反推。
    (0x85C00000, 0x85D00000, "⛔ 实测：service mode 下整段未映射，读它会让 USB 链路 "
                              "连续超时并需要拔电池（2026-12-05 事故）"),
    # 第二次事故：扫描到 0x85E50C00 时单块超时，之后对照组也读不到，需拔电池。
    # 教训：**RAM 里到处是空洞**，连续扫描（哪怕只在「标定过可读」的段内）
    #       依然会撞上未映射块。除定点读外不要扫。
    (0x85E50000, 0x86400000, "⛔ 实测：0x85E50C00 起未映射，扫描会让链路挂死"
                              "（2026-12-05 第二次事故）"),
]

# ── 白名单：只允许读这些区间 ────────────────────────────────
# 原则：只开放**已实测可读**的 RAM/镜像区；其余一律拒绝。
# 宁可少读，不可再冻结一次。
ALLOWED = [
    (0x80000000, 0x84800000, "SMP 桩 / loader3 / zboot / program 镜像（实测上界 0x84800000）"),
    # ★ RAM 工作区「已实测可读」段（2026-12-05 两轮试探标定）。
    #   实测结论：RAM 里有**大量空洞**，连续扫描必撞空洞并挂链路。
    #   本段是唯一确认连续可读的区间（82688 个字连续读取成功）。
    #   ⚠️ 只用于**定点读**（读少数已知地址），禁止整段扫描。
    (0x85E00000, 0x85E50000, "RAM 工作区已实测可读段（linked 0x05E00000..0x05E50000）。"
                              "⚠️ 仅限定点读，不要连续扫"),
    (0x90000000, 0x94000000, "Linux 内核与用户态载荷区（DTB 0x922ff000 + 内核 0x92300000..0x92400000 已实测）"),
]


def check_forbidden(addr: int) -> None:
    """三重防护：显式禁读区 → 白名单 → 通过。"""
    for lo, hi, why in FORBIDDEN:
        if lo <= addr < hi:
            raise SystemExit(f"⛔ 拒绝读取 {addr:#010x}：{why}")

    # 读取会按 1 KiB 对齐，检查整个块
    blk = addr & ~0x3FF
    for lo, hi, why in ALLOWED:
        if lo <= blk and blk + 1024 <= hi:
            return
    raise SystemExit(
        f"⛔ 拒绝读取 {addr:#010x}：不在已知安全的白名单内。\n"
        f"   允许区间：\n" +
        "".join(f"     {lo:#010x}..{hi:#010x}  {why}\n" for lo, hi, why in ALLOWED) +
        f"   若确认该地址安全，请先加到 ALLOWED 并注明实测依据。"
    )

# 探测点：顺序很重要 —— **先读已知安全的对照点**，确认链路正常，
# 再去试探未知区。若未知区把相机搞卡，至少已证明起点是好的。
PROBES = [
    (0x83E80000, "★ 对照基准 A：program 启动代码（已知可读）"),
    (0x83F1C000, "★ 对照基准 B：设备标识 Panasonic/DC-GX9"),
    (0x8000F000, "dump 里有 1231 个指针落在此页 —— 最可能有内容"),
    (0x80000000, "loader3 候选（GX80 同名地址）"),
    (0x80120000, "zboot 候选（GX80 同名地址）"),
]


def read_1k(usb: LibUSB, addr: int, gap: float = 0.05) -> bytes:
    check_forbidden(addr)
    return check_reply(usb.exchange(read_packet(addr & ~0x3FF), 1, 1030, gap))


# 自校验基准：0x83e80000 与 0x83f1c000 的已知内容（来自既有 dump）
BASELINES = {
    0x83E80000: bytes.fromhex("74f09fe5b02f10ee032002e29f00a0e3"),  # ARM 启动代码
    0x83F1C000: b"Panasonic",                                       # 设备标识结构
}


def verify_baseline(addr: int, data: bytes) -> str:
    """校验读到的数据是否与已知内容一致 —— 防止地址映射变化导致误判。"""
    want = BASELINES.get(addr)
    if want is None:
        return ""
    got = data[:len(want)]
    if got == want:
        return "  ✅ 与已知内容逐字节一致（地址映射正确）"
    return f"  ⚠️ 与已知内容**不一致**！期望 {want.hex(' ')}，实得 {got.hex(' ')}"


def looks_like_code(b: bytes) -> str:
    """粗判这块内存像什么。"""
    if not b or all(x == 0 for x in b):
        return "全零（未映射或空区）"
    if b[:4] == b"\x7fELF":
        return "★ ELF 头！"
    z = b.count(0) / len(b)
    # Thumb 常见开头 push {..,lr}
    thumb = sum(1 for i in range(0, min(len(b) - 1, 64), 2)
                if (b[i] | (b[i + 1] << 8)) & 0xFF00 == 0xB500)
    if z < 0.15 and thumb >= 2:
        return f"像代码（零率{z*100:.0f}%，push密度{thumb}）"
    if z < 0.30:
        return f"像代码/数据混合（零率{z*100:.0f}%）"
    return f"像数据或填充（零率{z*100:.0f}%）"


def hexdump(data: bytes, base: int, width=16, limit=None) -> None:
    n = len(data) if limit is None else min(limit, len(data))
    for i in range(0, n, width):
        c = data[i:i + width]
        hx = " ".join(f"{x:02x}" for x in c)
        asc = "".join(chr(x) if 32 <= x < 127 else "." for x in c)
        print(f"  {base+i:08x}  {hx:<{width*3}}  |{asc}|")


def cmd_probe(usb: LibUSB, gap: float) -> int:
    print("=== L1 安全性探测：每个点只读 1 KiB ===")
    print("顺序：先读已知可读的对照点 → 再试探未知区")
    print("（若某点让相机失去响应，立即停止，拔 USB 重插）\n")
    results = []
    baseline_ok = False
    for idx, (addr, note) in enumerate(PROBES):
        is_baseline = addr in BASELINES
        try:
            check_forbidden(addr)
            t0 = time.time()
            b = read_1k(usb, addr, gap)
            dt = (time.time() - t0) * 1000
            kind = looks_like_code(b)
            results.append((addr, note, kind, b))
            if is_baseline:
                baseline_ok = True
            print(f"✓ {addr:#010x}  [{dt:.0f}ms]  {kind}")
            print(f"   {note}")
            print(f"   前 16 字节: {b[:16].hex(' ')}")
            vb = verify_baseline(addr, b)
            if vb:
                print(vb)
            print()
        except SystemExit:
            raise
        except Exception as e:
            print(f"✗ {addr:#010x}  读取失败: {type(e).__name__}: {e}")
            print(f"   {note}")
            if is_baseline:
                print("\n⛔ 连对照点都读不到 → USB 链路本身有问题，停止后续探测。")
                print("   检查：service mode？线直连？Zadig 绑定？")
                return 1
            print("   ⚠ 该点不可读。相机若已卡住 → 拔 USB、重进 service mode。")
            print("   继续试下一个探测点 ...")
            print()

    print("\n=== 结论 ===")
    if baseline_ok:
        print("✅ 对照点可读，USB 链路正常。")
    code_pts = [r for r in results if "像代码" in r[2] or "ELF" in r[2]]
    zero_pts = [r for r in results if "全零" in r[2]]
    if code_pts:
        print("\n以下地址含代码，**值得进一步 dump**：")
        for a, note, kind, _ in code_pts:
            print(f"  {a:#010x}  {kind}")
            print(f"           （{note}）")
    if zero_pts:
        print("\n以下地址是全零（未映射 / 空区）：")
        for a, note, kind, _ in zero_pts:
            print(f"  {a:#010x}  （{note}）")
    if not code_pts:
        print("\n没找到明显代码区。可能：")
        print("  · GX9 的 loader3 不在 0x80000000（与 GX80 布局不同）")
        print("  · 或该区在 service mode 下未映射")
        print("→ 下一步：用 `scan 0x80000000 0x80200000` 找哪段可读")

    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / "loader_probe.bin"
    with p.open("wb") as f:
        for a, _, _, b in results:
            f.write(b)
    print(f"\n样本已保存: {p}  （{len(results)} 个 1 KiB 块按顺序拼接）")
    return 0


def cmd_scan(usb: LibUSB, lo: int, hi: int, gap: float, maxfail: int) -> int:
    lo &= ~0x3FF
    size = hi - lo
    print(f"=== L2 扫描 {lo:#010x}..{hi:#010x}  ({size//1024} 块) ===")
    buf = bytearray(size)
    ok = bytearray(size)
    fails = 0
    n = 0
    t0 = time.time()
    a = lo
    while a < lo + size:
        off = a - lo
        try:
            check_forbidden(a)
            b = read_1k(usb, a, gap)
            buf[off:off + 1024] = b[:1024]
            ok[off:off + 1024] = b"\x01" * 1024
            fails = 0
        except SystemExit:
            raise
        except Exception as e:
            fails += 1
            print(f"  ✗ {a:#010x} ({fails}/{maxfail}) {type(e).__name__}", flush=True)
            if fails >= maxfail:
                print(f"  连续失败 {fails} 次，停止（相机可能卡住）")
                break
        a += 1024
        n += 1
        if n % 256 == 0:
            el = time.time() - t0
            rate = n / el if el else 0
            eta = (size // 1024 - n) / rate if rate else 0
            print(f"  ... {a:#010x}  {n} 块  {el:.0f}s  ETA {eta:.0f}s", flush=True)

    el = time.time() - t0
    good = sum(ok) // 1024
    total = n
    print(f"\n完成: {total} 块尝试, {good} 成功, {el:.1f}s")
    OUT.mkdir(parents=True, exist_ok=True)
    stem = f"scan_{lo:08x}_{size:08x}"
    (OUT / f"{stem}.bin").write_bytes(bytes(buf))
    (OUT / f"{stem}.okmap").write_bytes(bytes(ok))
    print(f"数据: {OUT/stem}.bin")
    print(f"位图: {OUT/stem}.okmap")
    # 报告可读区
    runs = []
    cur = None
    for i in range(0, size, 1024):
        hit = ok[i]
        if hit and cur is None:
            cur = i
        if not hit and cur is not None:
            runs.append((lo + cur, lo + i))
            cur = None
    if cur is not None:
        runs.append((lo + cur, lo + size))
    print(f"\n可读区段 {len(runs)} 段:")
    for s, e in runs[:20]:
        print(f"  {s:#010x}..{e:#010x}  ({e-s:#x} B)")
    return 0


def cmd_dump(usb: LibUSB, lo: int, hi: int, gap: float, maxfail: int, out: str) -> int:
    print(f"=== L3 完整 dump {lo:#010x}..{hi:#010x} ===")
    lo &= ~0x3FF
    size = hi - lo
    print(f"{size//1024} 块，预计 {size//1024/97:.0f}s（按已知 ~97 块/秒）")
    rc = cmd_scan(usb, lo, hi, gap, maxfail)
    # 重命名
    stem = f"scan_{lo:08x}_{size:08x}"
    for ext in (".bin", ".okmap"):
        src = OUT / f"{stem}{ext}"
        dst = OUT / f"{out}{ext}"
        if src.exists():
            if dst.exists():
                dst.unlink()
            src.rename(dst)
    print(f"\n已重命名为: {out}.bin / {out}.okmap")
    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["probe", "scan", "dump"])
    ap.add_argument("lo", nargs="?", type=lambda s: int(s, 0))
    ap.add_argument("hi", nargs="?", type=lambda s: int(s, 0))
    ap.add_argument("--gap", type=float, default=0.01, help="每块延迟（秒）")
    ap.add_argument("--maxfail", type=int, default=5)
    ap.add_argument("--out", default="loader3")
    args = ap.parse_args()

    print(f"libusb: {_FOUND_DLL or '(系统搜索)'}")
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        print(f"✓ 已连接 {VID:04X}:{PID:04X}\n")
        if args.cmd == "probe":
            return cmd_probe(usb, args.gap)
        if args.lo is None or args.hi is None:
            print("scan/dump 需要 lo hi 两个地址")
            return 1
        if args.cmd == "scan":
            return cmd_scan(usb, args.lo, args.hi, args.gap, args.maxfail)
        return cmd_dump(usb, args.lo, args.hi, args.gap, args.maxfail, args.out)
    except RuntimeError as e:
        print(f"\n✗ 连接失败: {e}")
        print("\n检查清单：")
        print("  1. 相机是否进 service mode（P + PLAYBACK + AF/AE LOCK + → 开机）")
        print("  2. USB 线是否直连电脑（不经 hub）")
        print("  3. 04DA:2370 是否已用 Zadig 绑定 WinUSB")
        print("  4. 是否被别的程序占用")
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
