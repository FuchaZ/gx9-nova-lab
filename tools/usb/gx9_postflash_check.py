#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 刷写后只读核对（service mode，04DA:2370）

只发 `0x5c`（1 KiB 读）和 `0x9b`（半字读）。**不写任何东西。**

## 读什么

全部按 CPU 实际使用的低位虚拟地址读（字面量里的地址，不加 0x80000000）：

| 地址 | 内容 | 用来核对 |
|---|---|---|
| `0x03F60000` | 版本信息区（身份构造 `0x841B612C`、回放更新任务都从这里取版本） | 版本字 `0x0151` / `0x0152` |
| `0x03F00000` | `eep_fix` RAM 影像，128 KiB | 与官方 `eep_fix.bin`、`GX9F.TXT` 比 |
| `0x03EE0000` | `eep_adj` RAM 影像（每台机器独有） | 与 `GX9A.TXT` 比，校准是否原样保留 |
| `0x03EA0000` / `0x03EC0000` | `eep_ow_a` / `eep_ow_b` RAM 影像 | 与官方默认、`GX9U*.TXT` 比 |
| `0x84622800` | 验签公钥所在 1 KiB 块 | 官方公钥还是项目公钥 |
| `0x83F79020` / `0x83F7905E` / `0x84758000` / `0x84759000` | 改动站点 | 形态判定：全原厂 / stage1 / auto-stage1 |

原始数据写到 `out/eep_ram/<时间戳>/`。

## 用法

    python usb/gx9_postflash_check.py            # 只打印计划
    python usb/gx9_postflash_check.py --send     # 读取并核对
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "usb"))
import gx9_loader_probe as P  # noqa: E402  副作用：定位 libusb dll

from gx80_usb_probe import check_reply, read_packet  # noqa: E402

VID, PID = 0x04DA, 0x2370
CONTROL_ADDR = 0x83E80000
CONTROL_HEAD = bytes.fromhex("74f09fe5b02f10ee032002e29f00a0e3")
PUB_BLOCK = 0x84622800
PUB_OFF = 0x3AA
OFFICIAL_KEY = "9f1c0f68e2bad2b265fae5b36d625bf9bc0a9e6c49302542fa4a1815730829d1"
PROJECT_KEY = "76d1a6ba0bb28fe9db6eb40f5f0bbfcf40f0bd1b4eb8e8b6bc83d0584fd4f821"

# (名字, 起始地址, 字节数)。先读最关键的：版本、fix、adj。
REGIONS = (
    ("ver", 0x03F60000, 0x1000),
    ("fix", 0x03F00000, 0x20000),
    ("adj", 0x03EE0000, 0x20000),
    ("ow_a", 0x03EA0000, 0x20000),
    ("ow_b", 0x03EC0000, 0x20000),
)

# auto-stage1 刷后核对：读 RAM 里已从 flash 加载的 program 站点。
# 三种形态分别对应下表；任何一项都对不上就是「形态未知」，才是真问题。
FORM_AUTO_STAGE1 = {
    0x83F79020: "dff3eef7",          # bl 0x84759001
    0x83F7905E: "def3cff7",          # bl 0x84758001（stage1 起就在）
    0x84758000: "70470000",          # bx lr（stage1 起就在）
    0x84759000: "10b55cf6dbf610bd",  # push {r4,lr} / bl 0x841B5DBC / pop {r4,pc}
}
FORM_STAGE1 = {
    0x83F79020: "3cf2ccfe",          # 官方原值：说明还没刷 auto-stage1
    0x83F7905E: "def3cff7",
    0x84758000: "70470000",
    0x84759000: "ffffffffffffffff",
}
FORM_OFFICIAL = {
    0x83F79020: "3cf2ccfe",
    0x83F7905E: "02f099ff",
    0x84758000: "ffffffff",
    0x84759000: "ffffffffffffffff",
}
SITE_PROBE = (
    ("auto 站点", 0x83F79020, 4),
    ("cube 站点", 0x83F7905E, 4),
    ("stage1 空桩", 0x84758000, 4),
    ("auto 转发桩", 0x84759000, 8),
)

DUMPS = ROOT / "out" / "eep_dump"
FW = ROOT / "out" / "fw15"


def parse_txt(path: Path) -> bytes:
    """DSC→SD 导出的 TXT（每行 16 个 16 位字）→ 131072 字节。"""
    data = bytearray(0x20000)
    for line in path.read_text(errors="replace").splitlines():
        m = re.match(r"H([0-9A-Fa-f]{3})\s+((?:[0-9A-Fa-f]{4},?)+)", line)
        if not m:
            continue
        row = int(m.group(1), 16)
        for i, v in enumerate([int(x, 16) for x in m.group(2).split(",") if x]):
            struct.pack_into("<H", data, row * 32 + i * 2, v)
    return bytes(data)


def diff_words(a: bytes, b: bytes, label: str, show: int = 12) -> int:
    """逐字比较并打印摘要，返回不同的字数。"""
    n = len(a) // 2
    diffs = [i for i in range(n) if a[2 * i:2 * i + 2] != b[2 * i:2 * i + 2]]
    print(f"  {label}: {len(diffs)} / {n} 字不同")
    runs: list[list[int]] = []
    for i in diffs:
        if runs and i - runs[-1][1] <= 4:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    for lo, hi in runs[:show]:
        examples = " ".join(
            f"{struct.unpack_from('<H', a, w * 2)[0]:04x}->{struct.unpack_from('<H', b, w * 2)[0]:04x}"
            for w in range(lo, min(hi + 1, lo + 4)))
        print(f"     字 0x{lo:04x}..0x{hi:04x}（字节 0x{lo * 2:05x}）: {examples}")
    if len(runs) > show:
        print(f"     ... 共 {len(runs)} 段")
    return len(diffs)


def read_block(usb, addr: int, gap: float = 0.01) -> bytes:
    return check_reply(usb.exchange(read_packet(addr), 1, 1030, gap))


def read_bytes_at(usb, addr: int, n: int, gap: float = 0.01) -> bytes:
    """读任意地址的 n 字节：按 1 KiB 块对齐后切出，跨块再补读一块。

    `read_1k` 在 gx9_loader_probe 里自己做 `addr & ~0x3FF`，这里照同一约定，
    否则读到的是别的块。
    """
    base = addr & ~0x3FF
    buf = read_block(usb, base, gap)
    if addr - base + n > len(buf):
        buf += read_block(usb, base + 0x400, gap)
    return buf[addr - base:addr - base + n]


def check_sites(usb) -> int:
    """判定相机处于哪种形态，返回 1 表示「形态未知」（其余情况返回 0）。

    不把「还没刷 auto-stage1」当成错误——这是合法状态，只是说明下一步还没做。
    """
    print("\n== 改动站点核对（读 RAM 里已从 flash 加载的 program）==")
    got = {}
    for name, addr, n in SITE_PROBE:
        b = read_bytes_at(usb, addr, n)
        got[addr] = b.hex()
        print(f"  {name:<10s} @0x{addr:08x}  {got[addr]}")

    for label, form in (("auto-stage1（本次目标）", FORM_AUTO_STAGE1),
                        ("stage1（已刷过，未叠 auto）", FORM_STAGE1),
                        ("全原厂 / 官方", FORM_OFFICIAL)):
        diff = {a: (got.get(a), want) for a, want in form.items() if got.get(a) != want}
        if not diff:
            print(f"\n  → 形态判定：{label} ✅")
            return 0

    print("\n  ⚠️ 形态未知：与 auto-stage1 / stage1 / 官方三种形态都不符")
    for a, want in FORM_AUTO_STAGE1.items():
        if got.get(a) != want:
            print(f"     0x{a:08x}: 实得 {got.get(a)}，auto-stage1 期望 {want}")
    return 1


def dump_region(usb, out_dir: Path, name: str, base: int, size: int) -> bytes:
    buf = bytearray()
    t0 = time.time()
    for a in range(base, base + size, 0x400):
        buf += read_block(usb, a)
    (out_dir / f"{name}_{base:08x}.bin").write_bytes(buf)
    print(f"  {name:<5s} 0x{base:08x}..0x{base + size:08x}  {size // 1024} KiB  "
          f"{time.time() - t0:.1f}s  sha256={hashlib.sha256(buf).hexdigest()[:16]}")
    return bytes(buf)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--send", action="store_true")
    args = ap.parse_args()

    if not args.send:
        for name, base, size in REGIONS:
            print(f"0x5c {name:<5s} 0x{base:08x}..0x{base + size:08x} ({size // 1024} KiB)")
        print(f"0x5c 公钥块 0x{PUB_BLOCK:08x}")
        for name, addr, n in SITE_PROBE:
            print(f"0x5c {name:<10s} 0x{addr:08x}  ({n} B，形态判定用)")
        print("dry-run: nothing sent")
        return 0

    stamp = time.strftime("%Y%m%d-%H%M%S")
    out_dir = ROOT / "out" / "eep_ram" / stamp
    out_dir.mkdir(parents=True, exist_ok=True)
    usb = P.LibUSB()
    try:
        usb.open(VID, PID)
        print(f"已连接 {VID:04X}:{PID:04X}   输出目录 {out_dir}")
        if read_block(usb, CONTROL_ADDR)[:16] != CONTROL_HEAD:
            raise RuntimeError("对照块与已知启动代码不一致，停止")

        print("\n== 读取 ==")
        data = {}
        for name, base, size in REGIONS:
            data[name] = dump_region(usb, out_dir, name, base, size)

        print("\n== 版本信息区 0x03F60000 ==")
        ver = data["ver"]
        words = struct.unpack_from("<16H", ver, 0)
        print("  前 32 字节:", " ".join(f"{w:04x}" for w in words))
        print(f"  [+0x0C] u32 = 0x{struct.unpack_from('<I', ver, 0x0C)[0]:08x}   [+0x12] u16 = 0x{struct.unpack_from('<H', ver, 0x12)[0]:04x}")
        for needle in (0x0151, 0x0152, 0x0153):
            hits = [hex(i) for i in range(0x200) if struct.unpack_from("<H", ver, 2 * i)[0] == needle]
            print(f"  区内出现 0x{needle:04x} 的位置: {hits or '无'}")

        print("\n== 验签公钥块 ==")
        key = read_block(usb, PUB_BLOCK)[PUB_OFF:PUB_OFF + 64]
        digest = hashlib.sha256(key).hexdigest()
        state = ("官方公钥" if digest == OFFICIAL_KEY else
                 "项目公钥" if digest == PROJECT_KEY else f"未知 ({digest[:16]}…)")
        print(f"  RAM 里的公钥: {state}")
        form_bad = check_sites(usb)

        print("\n== 与已有数据比较（当前 RAM 影像 → 参照）==")
        off_fix = (FW / "eep_fix.bin").read_bytes()
        off_adj = (FW / "eep_adj.bin").read_bytes()
        off_owa = (FW / "eep_ow_a.bin").read_bytes()
        off_owb = (FW / "eep_ow_b.bin").read_bytes()
        diff_words(data["fix"], off_fix, "eep_fix  vs 官方默认")
        if (DUMPS / "GX9F.TXT").exists():
            diff_words(data["fix"], parse_txt(DUMPS / "GX9F.TXT"), "eep_fix  vs GX9F.TXT (12-06 导出)")
        diff_words(data["adj"], off_adj, "eep_adj  vs 官方默认（不同是正常的）")
        if (DUMPS / "GX9A.TXT").exists():
            diff_words(data["adj"], parse_txt(DUMPS / "GX9A.TXT"), "eep_adj  vs GX9A.TXT (12-06 导出)")
        diff_words(data["ow_a"], off_owa, "eep_ow_a vs 官方默认")
        for txt in ("GX9U.TXT", "latest/GX9U.TXT", "GX9U.reset.TXT"):
            if (DUMPS / txt).exists():
                diff_words(data["ow_a"], parse_txt(DUMPS / txt), f"eep_ow_a vs {txt}")
        diff_words(data["ow_b"], off_owb, "eep_ow_b vs 官方默认")
        diff_words(data["ow_a"], data["ow_b"], "eep_ow_a vs eep_ow_b")

        print("\n== 关键字 ==")
        for name, off, note in (("fix", 0x1801A, "验签开关 policy"), ("fix", 0x18008, "版本规则"),
                                ("fix", 0x18018, "用户数据保留标志"), ("fix", 0x1801C, "强制更新标志"),
                                ("ow_a", 0x2800, "H140"), ("ow_a", 0xB068, "事故后变 1 的可疑标志")):
            print(f"  {name}+0x{off:05X} {note:<14s} = 0x{struct.unpack_from('<H', data[name], off)[0]:04x}")
        print("\n完成，未写入任何数据。")
        if form_bad:
            print("⚠️ 站点形态未知（见上）：与 auto-stage1 / stage1 / 官方都不符")
            return 1
        return 0
    except Exception as exc:
        print(f"\n中断: {type(exc).__name__}: {exc}")
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
