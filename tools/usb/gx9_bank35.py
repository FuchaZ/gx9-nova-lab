#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 设置区（stored bank）只读工具 —— 已知格式走 `0x38`，`0x35` 明确拒绝构造。

## 为什么这里没有 0x35 的实现

任务要求是用 `0x35`（文档：「读设置区，先加载 128 KiB bank」）去拿 `eep_ow_a/b`
的真实值。**它的包格式在本地所有可离线核对的地方都不存在**，证据链见
`out/analysis-bank35.md`，摘要：

1. 上游 NOVA（`.nova-src`）从未实现过 0x35。`developer/INSTALLER.md` §10 记录得很清楚：
   快速备份是用 `0x5c` 读 RAM 里 `0x49000` 的校准副本，慢速 fallback 才用 `0x38` 逐字读，
   **并且那个 fallback 在真机上 libusb -7 超时过**。上游手里有真机也只用了 0x38。
2. GX9 1.5 的 `program`（`out/mem/main_83e80000_00980000.bin`）里没有任何协议层常量：
   ACK `0800ff01` 仅在 0x84723222 出现一次、应答头 `0100ff05` / `0800ff36` 各 0 命中，
   `movw` 搜 VID:PID（0x04DA / 0x2370 / 0x2372）也是 0 命中 —— service 协议栈不在这一段。
3. `postboot5` 里 `cmp #0x9b` / `cmp #0x9c` 那一处经反汇编证实是 0x94..0x96 相邻的
   其它枚举表，不是 USB 分发器。
4. `04DA:2372` 只在 rootfs（Linux 侧）出现；service 端口 `04DA:2370` 不在 RTOS 侧。

按任务约束「不要猜着发」，这个脚本**不内置任何 0x35 的猜测帧**。若将来从抓包或上游
文档得到确定格式，用 `raw --frame-hex` 显式给出完整 16 字节帧即可复用同一套收发校验。

## 安全规则（沿用交接文档 §8.4）

- 默认 **dry-run**：只打印要发的帧，不碰设备；加 `--send` 才真正打开 `04DA:2370`。
- `0x38` 是只读命令，但仍需 `--send`。
- service mode 有 4 分钟自动关机，USB 读取不重置它；`bank` 子命令有 `--limit` 保护。
- 绝不在本脚本里做任何写操作（0x34 的格式也未实测，不提供）。

用法：
    python usb/gx9_bank35.py frame --area 0x22 --index 0xc00d      # 只算帧，不连相机
    python usb/gx9_bank35.py word --area 0x22 --index 0xc00d --send
    python usb/gx9_bank35.py bank --area 0x21 --start 0 --count 4096 --out ow_probe.bin --send
    python usb/gx9_bank35.py raw --frame-hex 0800ff... --send       # 仅在你确知格式时
"""
from __future__ import annotations

import argparse
import hashlib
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
_orig_find = _cu.find_library


def _find(n):
    if n in ("usb-1.0", "libusb-1.0") and _FOUND_DLL:
        return _FOUND_DLL
    return _orig_find(n)


_cu.find_library = _find

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gx80_usb_probe import LibUSB, word_reply, word_request  # noqa: E402

VID, PID = 0x04DA, 0x2370

# 0x38 实测可用的 selector（交接文档 §11.6）：0x21 = ADJUST，0x22 = FIX。
# 0x20 是上游 NOVA 的校准 service area；OW 区（eep_ow_a/b）的 selector 未知。
KNOWN_AREAS = {
    0x20: "calibration/service area (NOVA: 24576 words)",
    0x21: "ADJUST ONLY (eep_adj.bin) — 实测可用",
    0x22: "FIX ONLY (eep_fix.bin) — 实测可用",
}


def describe_area(area: int) -> str:
    return KNOWN_AREAS.get(area, "UNKNOWN — 未实测，很可能被固件拒绝（0800ff01）")


def cmd_frame(args) -> int:
    frame = word_request(args.index, args.area)
    print(f"area  {args.area:#04x}  ({describe_area(args.area)})")
    print(f"index {args.index:#06x}  (byte offset {args.index * 2:#08x} within the bank)")
    print(f"frame {frame.hex(' ')}")
    print("dry-run: nothing sent")
    return 0


def cmd_word(args) -> int:
    if not args.send:
        return cmd_frame(args)
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        value = usb.exchange_word(args.index, args.area, args.delay)
        print(f"area=0x{args.area:02x} index=0x{args.index:04x} -> 0x{value:04x} ({value})")
        return 0
    finally:
        usb.close()


def cmd_bank(args) -> int:
    if args.count < 1:
        raise SystemExit("count must be >= 1")
    if args.count > args.limit:
        raise SystemExit(
            f"count {args.count} exceeds --limit {args.limit}; raise it deliberately "
            f"(a full 128 KiB bank is 65536 words and will not finish inside one "
            f"service-mode window)")
    print(f"area  0x{args.area:02x}  ({describe_area(args.area)})")
    print(f"words {args.count}  start index 0x{args.start:04x}  "
          f"bytes {args.start * 2:#x}..{(args.start + args.count) * 2:#x}")
    if not args.send:
        print(f"first frame {word_request(args.start, args.area).hex(' ')}")
        print("dry-run: nothing sent")
        return 0
    usb = LibUSB()
    raw = bytearray()
    try:
        usb.open(VID, PID)
        t0 = time.time()
        for i in range(args.count):
            index = args.start + i
            value = usb.exchange_word(index, args.area, args.delay)
            raw += value.to_bytes(2, "little")
            if i % 0x100 == 0 or i + 1 == args.count:
                print(f"  index 0x{index:04x}  {i + 1}/{args.count}", file=sys.stderr)
        out = Path(args.out)
        out.write_bytes(raw)
        print(f"wrote {len(raw)} B to {out}  sha256={hashlib.sha256(raw).hexdigest()}")
        print(f"elapsed {time.time() - t0:.1f}s")
        return 0
    finally:
        usb.close()


def cmd_raw(args) -> int:
    """Explicitly supplied frame only — the escape hatch for a future 0x35 format."""
    frame = bytes.fromhex(args.frame_hex.replace(" ", "").replace(",", ""))
    if len(frame) != 16:
        raise SystemExit(f"frame must be 16 bytes, got {len(frame)}")
    if frame[14] != (sum(frame[1:14]) & 0xFF):
        raise SystemExit(
            f"frame checksum byte {frame[14]:#04x} != sum(frame[1:14])&0xff "
            f"{(sum(frame[1:14]) & 0xFF):#04x} — a malformed frame is exactly the kind "
            f"of guess this tool refuses to make")
    print(f"frame {frame.hex(' ')}  (op={frame[3]:#04x})")
    if not args.send:
        print("dry-run: nothing sent (add --send once you are sure this is the right opcode)")
        return 0
    usb = LibUSB()
    try:
        usb.open(VID, PID)
        # Do not assume the reply type: read the 1-byte type first and stop if it is
        # not the class-8 simple-protocol type.  `LibUSB.exchange` would raise on a
        # mismatch, which hides the camera's actual answer.
        usb.prepare(0)
        usb.bulk(0x01, frame, len(frame))
        time.sleep(args.delay)
        usb.prepare(1)
        rtype = usb.bulk(0x82, None, 1)
        print(f"reply type {rtype.hex()}")
        if rtype != b"\x08":
            print("unexpected reply type — stopping here rather than guessing the length")
            return 0
        usb.prepare(1)
        body = usb.bulk(0x82, None, 16)
        print(f"reply body {body.hex(' ')}")
        if body[14] == (sum(body[1:14]) & 0xFF):
            print("reply checksum OK")
        else:
            print("reply checksum MISMATCH — treat this reply as garbage")
        return 0
    finally:
        usb.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("frame", help="print the 0x38 frame for an area/index (offline)")
    p.add_argument("--area", type=lambda s: int(s, 0), default=0x22)
    p.add_argument("--index", type=lambda s: int(s, 0), default=0)
    p.set_defaults(func=cmd_frame)

    p = sub.add_parser("word", help="read one word through 0x38 (read-only)")
    p.add_argument("--area", type=lambda s: int(s, 0), default=0x22)
    p.add_argument("--index", type=lambda s: int(s, 0), required=True)
    p.add_argument("--delay", type=float, default=0.05)
    p.add_argument("--send", action="store_true")
    p.set_defaults(func=cmd_word)

    p = sub.add_parser("bank", help="read a word range through 0x38 (read-only, slow)")
    p.add_argument("--area", type=lambda s: int(s, 0), default=0x21)
    p.add_argument("--start", type=lambda s: int(s, 0), default=0)
    p.add_argument("--count", type=lambda s: int(s, 0), required=True)
    p.add_argument("--out", default="bank_probe.bin")
    p.add_argument("--delay", type=float, default=0.02)
    p.add_argument("--limit", type=lambda s: int(s, 0), default=0x2000)
    p.add_argument("--send", action="store_true")
    p.set_defaults(func=cmd_bank)

    p = sub.add_parser("raw", help="send an explicitly supplied 16-byte frame")
    p.add_argument("--frame-hex", required=True)
    p.add_argument("--delay", type=float, default=0.1)
    p.add_argument("--send", action="store_true")
    p.set_defaults(func=cmd_raw)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
