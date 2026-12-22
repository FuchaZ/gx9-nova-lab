#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 updater 验签公钥的 RAM 写入（只写内存，断电即恢复）

背景
----
首次刷入自制包时，相机仍在用**官方**公钥验签。NOVA 的做法是：趁相机停在
「是否更新固件」询问界面时，用 0x9c 把这 64 字节换成项目公钥，未修改的
官方验签路径就会接受项目签名的包。**只写 RAM，不碰 flash，断电恢复原值。**

地址（全部 A 级，见 GX9-地址表-v0.md §4）
------------------------------------------
    公钥 linked      0x04622BAA
    公钥 运行时      0x84622BAA      (= linked + 0x80000000)
    所在 1 KiB 块    0x84622800      (1 KiB 对齐，读块用 0x5c)
    块内偏移         0x3AA
    长度             64 B (P-256 X‖Y，各 32 B 小端)

用法
----
    python usb/gx9_pubkey.py inspect    # 只读：读块 + 判断当前是官方/项目/未知
    python usb/gx9_pubkey.py apply      # 写项目公钥（32 次半字写 + 整块读回验证）
    python usb/gx9_pubkey.py restore    # 写回官方公钥

前置
----
相机必须以 **04DA:2370** 暴露（service mode，或更新询问界面）。
正常 P 模式只有 04DA:2372（U 盘），本工具会连不上。

安全
----
- 写前先读整块，与 program.bin 逐字节比对；不符就拒绝（避免在未知固件上乱写）
- 写后读回整块，必须等于「原块 + 新公钥 64 字节」，其它字节一个都不许变
- 不做任何 flash 操作
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "usb"))
sys.path.insert(0, str(ROOT / ".nova-src" / "installer" / "project"))

import gx9_loader_probe as P  # noqa: E402  副作用：patch find_library 找到 libusb dll
from gx80_policy_probe import read_word, write_word  # noqa: E402

PROGRAM = ROOT / "out" / "fw15" / "program.bin"
PROGRAM_RUNTIME = 0x83E80000

PUB_RT = 0x84622BAA
BLOCK_RT = PUB_RT & ~0x3FF          # 0x84622800
OFF = PUB_RT - BLOCK_RT             # 0x3AA
KEY_FILE = ROOT / ".nova-src" / "installer" / "project" / "keys" / "gx80_custom_p256.json"


def read_block(usb, address: int) -> bytes:
    data = P.check_reply(usb.exchange(P.read_packet(address), 1, 1030, 0.05))
    if len(data) != 1024:
        raise RuntimeError(f"短块 {len(data)} B（期望 1024）")
    return bytes(data)


def _load_sign():
    import gx80_sign  # noqa: PLC0415
    return gx80_sign


def keys() -> tuple[bytes, bytes]:
    """返回 (官方公钥, 项目公钥)，都从本地文件算，不依赖相机。"""
    image = PROGRAM.read_bytes()
    off = BLOCK_RT - PROGRAM_RUNTIME
    ref = image[off:off + 1024]
    official = ref[OFF:OFF + 64]

    kp = json.loads(KEY_FILE.read_text())
    custom = _load_sign().pub_le(int(kp["d"], 16))
    if len(custom) != 64:
        raise SystemExit(f"项目公钥长度异常：{len(custom)}")
    return official, custom


def state_of(block: bytes, ref: bytes, custom: bytes) -> str:
    pub = block[OFF:OFF + 64]
    if block == ref:
        return "official"
    if block == ref[:OFF] + custom + ref[OFF + 64:]:
        return "custom"
    return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--inspect", action="store_true", help="只读检查")
    g.add_argument("--apply", action="store_true", help="写项目公钥")
    g.add_argument("--restore", action="store_true", help="写回官方公钥")
    args = ap.parse_args()

    image = PROGRAM.read_bytes()
    off = BLOCK_RT - PROGRAM_RUNTIME
    ref = image[off:off + 1024]
    official, custom = keys()
    print(f"块 {BLOCK_RT:#010x}（1 KiB）  公钥 @ +{OFF:#x}  64 B")
    print(f"  官方公钥 sha256 {hashlib.sha256(official).hexdigest()[:32]}…")
    print(f"  项目公钥 sha256 {hashlib.sha256(custom).hexdigest()[:32]}…")

    usb = P.LibUSB()
    try:
        usb.open(0x04DA, 0x2370)
        before = read_block(usb, BLOCK_RT)
        state = state_of(before, ref, custom)
        print(f"\n当前状态：{state}")
        if state == "unknown":
            diff = [i for i in range(1024) if before[i] != ref[i]]
            print(f"⛔ 块内容与本地 program.bin 不符（{len(diff)} 字节不同，首个 +{diff[0]:#x}）")
            print("   拒绝继续：相机跑的不是预期的 1.5 构建。")
            return 3

        if args.inspect:
            return 0

        target = custom if args.apply else official
        want = ref[:OFF] + target + ref[OFF + 64:]
        if before == want:
            print("已经是目标状态，无需写入。")
            return 0

        # 32 次半字写
        for i in range(32):
            w = int.from_bytes(target[2 * i:2 * i + 2], "little")
            write_word(usb, PUB_RT + 2 * i, w)

        # 整块读回验证
        after = read_block(usb, BLOCK_RT)
        ok = after == want
        changed = sum(1 for i in range(1024) if after[i] != before[i])
        print(f"\n写入完成：读回{'✅ 一致' if ok else '❌ 不一致'}，块内 {changed} 字节变化")
        if not ok:
            for i in range(1024):
                if after[i] != want[i]:
                    print(f"  首个不符 +{i:#x}: 期望 {want[i]:#04x} 实得 {after[i]:#04x}")
                    break
            return 1
        print("公钥现在 =", "项目公钥" if args.apply else "官方公钥", "（仅 RAM，断电恢复）")
        return 0
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
