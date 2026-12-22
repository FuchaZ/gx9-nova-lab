#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GX9 三键门五值 trace（RAM-only，service mode 04DA:2370）

把 108 B 的 trace blob 写到 0x84770000，把 0x83F79020 的
`bl 0x841B5DBC`（3cf2ccfe）临时改成 `bl 0x84770000`（f6f3eef7）。
blob 在开机时记录：
  [0] magic 'GXT1'
  [1..3] ADC A/B/C raw
  [4] 0x7F093080（u16, bit5 raw）
  [5] 0x7F088010（u16, bit2 raw）
  [6] 0x062191A8（u32, scan ctx[0]）
  [7] 0x841B5DBC 返回值（预期 0x200，不是 0/1）
  [8] 0x05ECA8D0（u32, media gate 成功标志）
  [9] 0x05ECAC60（u8, converter-2 flag）
到 0x84771000，然后调原函数返回。

用法：
    python usb/gx9_gate_trace.py                 # dry-run，只打印
    python usb/gx9_gate_trace.py --send          # 写 blob + hook
    python usb/gx9_gate_trace.py --read          # 读 log（重新进 service mode 后）
    python usb/gx9_gate_trace.py --restore       # 写回原 hook

安全：
- 只写 RAM（USB 0x9c），不写 flash/EEPROM。
- 0x9c 写的是 D-cache。0x83F79020 是开机路径上的指令；如果 I-cache 里
  仍是旧指令，trace 可能不执行。若 --read 的 magic 不对，先 --restore，
  再考虑“可刷诊断包”（见 out/analysis-gate-crosscheck.md §6.3）。
- ⚠️ **--restore 不等于清干净**：它只写回 hook 那 4 字节，既不刷 I-cache，
  也不清 0x84770000 的 blob。本工具不在 restore 时清 blob —— 如果 I-cache
  仍跳过去，执行全 FF 会死机。收尾必须：电源 OFF → **拔电池 10 秒**。
  开机比正常慢约 2 秒 = blob 的 20×100ms 循环还在跑（见
  out/analysis-gate-trace-result.md §6）。
- 0x84770000 区域在 service mode 下是全 FF；正常 P 模式是否空闲未验证。
  如果 blob 区不是全 FF，工具会拒绝写入。原 0x84758000 是 stage1 的 `bx lr` 桩，不能覆盖。

先构建 blob：
    python tools/gx9_gate_trace_build.py emit
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_gate_patch as G  # noqa: E402

TRACE_BIN = ROOT / "out" / "GX9TRACE.bin"
HOOK_ADDR = 0x83F79020
HOOK_ORIG = 0xFECCF23C          # bytes 3c f2 cc fe
HOOK_NEW = 0xF7EEF3F6           # bytes f6 f3 ee f7 (bl 0x84770000)
BLOB_ADDR = 0x84770000
LOG_ADDR = 0x84771000
LOG_WORDS = 22
MAGIC = 0x31545847              # 'GXT1' little-endian

ADC_RANGE = {
    "A": (0x14B, 0x1BB, 0x400),
    "B": (0x000, 0x038, 0x100),
    "C": (0x080, 0x0F0, 0x008),
}


def _blob() -> bytes:
    if not TRACE_BIN.is_file():
        raise SystemExit(
            f"⛔ 缺 {TRACE_BIN}；先运行：python tools/gx9_gate_trace_build.py emit")
    b = TRACE_BIN.read_bytes()
    if len(b) > 0x1000:
        raise SystemExit(f"⛔ trace blob 太大：{len(b):,} B")
    return b


def _open():
    usb = G.LibUSB()
    usb.open(G.VID, G.PID)
    blk = G.check_reply(usb.exchange(G.read_packet(G.CONTROL_ADDR), 1, 1030, 0.05))
    if blk[:16] != G.CONTROL_HEAD:
        raise RuntimeError("对照块与已知启动代码不一致，停止")
    return usb


def _write_u32(usb, addr: int, value: int) -> None:
    # 高半字先行，中间态仍在 RAM 内
    G.write_half(usb, addr + 2, (value >> 16) & 0xFFFF)
    time.sleep(0.03)
    G.write_half(usb, addr, value & 0xFFFF)
    time.sleep(0.03)
    got = G.read_u32(usb, addr)
    if got != value:
        raise RuntimeError(f"0x{addr:08x} 回读 0x{got:08x} != 0x{value:08x}")


def _write_blob(usb, blob: bytes) -> None:
    padded = blob + b"\xff" * ((-len(blob)) % 2)
    for i in range(0, len(padded), 2):
        v = int.from_bytes(padded[i:i + 2], "little")
        G.write_half(usb, BLOB_ADDR + i, v)
        if i % 0x40 == 0:
            time.sleep(0.02)
    for i in range(0, len(padded), 4):
        want = int.from_bytes(padded[i:i + 4].ljust(4, b"\xff"), "little")
        got = G.read_u32(usb, BLOB_ADDR + i)
        if got != want:
            raise RuntimeError(
                f"blob 回读不符 @0x{BLOB_ADDR + i:08x}: 0x{got:08x} != 0x{want:08x}")


def _check_blob_area(usb, n: int) -> None:
    bad = []
    for i in range(0, n, 4):
        got = G.read_u32(usb, BLOB_ADDR + i)
        if got != 0xFFFFFFFF:
            bad.append((BLOB_ADDR + i, got))
            if len(bad) >= 4:
                break
    if bad:
        raise RuntimeError(
            "blob 区不是全 FF，拒绝覆盖："
            + ", ".join(f"0x{a:08x}=0x{v:08x}" for a, v in bad))


def _show_log(values: list[int]) -> None:
    print("\n=== trace log @ 0x84771000 ===")
    names = ["magic",
             "pre ADC A", "pre ADC B", "pre ADC C", "pre bit5", "pre bit2",
             "pre scan ctx", "pre orig ret", "pre media ok", "pre conv2",
             "post ADC A", "post ADC B", "post ADC C", "post bit5", "post bit2",
             "post scan ctx", "post media ok", "post conv2",
             "end magic", "rc2", "iters", "valid"]
    for i, (n, v) in enumerate(zip(names, values)):
        print(f"  [{i:02d}] {n:<14} 0x{v:08x}  ({v})")

    magic = values[0]
    if magic != MAGIC:
        print("\n❌ magic 不是 GXT1：hook 没有执行，或 log 被覆盖。")
        print("   可能：I-cache 仍执行旧指令 / 待机唤醒没有重新走 0x83F79020 / "
              "RAM patch 被清掉。")
        return

    print("\n✅ blob 执行了。")

    def check_adc(prefix: str, base: int) -> None:
        for idx, ch in ((base, "A"), (base + 1, "B"), (base + 2, "C")):
            raw = values[idx] & 0xFFFF
            lo, hi, bit = ADC_RANGE[ch]
            ok = lo <= raw <= hi
            print(f"  {prefix} ADC {ch}: raw=0x{raw:04x}  "
                  f"期望[0x{lo:03x},0x{hi:03x}]  "
                  f"{'✅ 命中' if ok else '❌ 不命中'}  (bit 0x{bit:03x})")
        if all((values[i] & 0xFFFF) in (0x0000, 0xFFFF)
               for i in (base, base + 1, base + 2)):
            print(f"  ⚠️ {prefix} 三路 ADC 全 0 或全 FFFF：疑似未采样/悬空。")

    check_adc("pre ", 1)
    check_adc("post", 10)

    for prefix, base in (("pre ", 1), ("post", 10)):
        v5 = values[base + 3] & 0xFFFF
        b5 = (v5 >> 5) & 1
        print(f"  {prefix} bit5 raw 0x{v5:04x}  bit5={b5}  "
              f"{'0 = 第一道门放行' if b5 == 0 else '1 = 第一道门可能拦'}")
        v2 = values[base + 4] & 0xFFFF
        b2 = (v2 >> 2) & 1
        print(f"  {prefix} bit2 raw 0x{v2:04x}  bit2={b2}  "
              f"{'0 = 第二道门放行' if b2 == 0 else '1 = 第二道门可能拦'}")
        print(f"  {prefix} scan ctx[0] 0x{values[base + 5]:08x}"
              f"（结构首字，不是已确认的 key mask）")
        print(f"  {prefix} media success 0x{values[base + 7]:08x} "
              f"bit0={values[base + 7] & 1}（1 = 门曾成功）")
        print(f"  {prefix} converter-2 0x{values[base + 8]:08x}")

    print(f"  orig ret 0x{values[7]:08x}（0x200 = 原函数正常返回；不是 0/1）")
    print(f"  rc2      0x{values[19]:08x}")
    print(f"  iters    {values[20]} × 100 ms")
    print(f"  valid    {values[21]}")
    if (values[18] & 0xFFFFFFFF) != 0x32545847:
        print("  ⚠️ end magic 不是 GXT2：post 块没有写完（原函数可能没返回）。")

    def adc_valid(base: int) -> bool:
        return all(
            ADC_RANGE[ch][0] <= (values[base + k] & 0xFFFF) <= ADC_RANGE[ch][1]
            for k, ch in enumerate(("A", "B", "C")))

    pre_valid = adc_valid(1)
    post_valid = adc_valid(10)
    if not pre_valid and not post_valid:
        print("  🔴 pre/post ADC 都不满足键区间：0x841B5DBC 没有初始化有效键状态。")
    elif not pre_valid and post_valid:
        print("  🟡 pre ADC 不满足、post 满足：0x841B5DBC + delay 后采样有效。")
    elif pre_valid and not post_valid:
        print("  🟠 pre 满足、post 反而不满足：原函数可能清掉/改写了键状态。")
    else:
        print("  🟢 pre/post ADC 都满足：0x841B5DBC 之前就已采样。")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--send", action="store_true", help="写 blob + hook")
    grp.add_argument("--read", action="store_true", help="读 log")
    grp.add_argument("--restore", action="store_true", help="写回原 hook")
    ap.add_argument("--force", action="store_true",
                    help="允许覆盖非 FF blob 区（已知是上一版 trace）")
    args = ap.parse_args()

    blob = _blob()
    print(f"trace blob  {len(blob):,} B  sha256 {hashlib.sha256(blob).hexdigest()}")
    print(f"hook        0x{HOOK_ADDR:08x}  0x{HOOK_ORIG:08x} -> 0x{HOOK_NEW:08x}")
    print(f"blob/log    0x{BLOB_ADDR:08x} / 0x{LOG_ADDR:08x}")

    if not (args.send or args.read or args.restore):
        print("\ndry-run：未连接相机。")
        return 0

    usb = _open()
    try:
        if args.read:
            vals = [G.read_u32(usb, LOG_ADDR + 4 * i) for i in range(LOG_WORDS)]
            _show_log(vals)
            return 0

        if args.restore:
            cur = G.read_u32(usb, HOOK_ADDR)
            print(f"当前 hook 0x{cur:08x}")
            if cur == HOOK_ORIG:
                print("RAM 里已经是原值（之前 restore 过）。")
                print("⚠️ 但 I-cache 可能仍持有 blob 的 `bl`，而且 blob 区还在 —— "
                      "这正是「开机慢约 2 秒」的原因。")
                print("→ 电源 OFF，拔电池 10 秒，再开机。")
                return 0
            if cur != HOOK_NEW:
                raise RuntimeError("hook 既不是原值也不是 trace 值，拒绝覆盖")
            _write_u32(usb, HOOK_ADDR, HOOK_ORIG)
            print("✅ 已写回原 hook 0x3cf2ccfe")
            print("⚠️ 这还不够：0x9c 只写 D-cache，不刷 I-cache，也不清 blob 区。")
            print("→ 电源 OFF，拔电池 10 秒，再开机；否则可能仍慢约 2 秒。")
            return 0

        # --send
        cur = G.read_u32(usb, HOOK_ADDR)
        print(f"当前 hook 0x{cur:08x}")
        if cur == HOOK_NEW:
            print("hook 已经是 trace 值；直接 --read 或 --restore。")
            return 0
        if cur != HOOK_ORIG:
            raise RuntimeError("hook 不是原值 0x3cf2ccfe，停止")

        if args.force:
            print("⚠️ --force：跳过 blob 区 FF 检查（仅用于覆盖自己上一版 trace）")
        else:
            _check_blob_area(usb, len(blob))
        _write_blob(usb, blob)
        print(f"✅ blob 已写入 0x{BLOB_ADDR:08x} 并回读一致")
        _write_u32(usb, HOOK_ADDR, HOOK_NEW)
        print("✅ hook 已改为 0xf6f3eef7（bl 0x84770000）")

        print("\n现在：电源开关 OFF（待机，不拔电池）→ 再开机进 service mode → "
              "运行 `python usb/gx9_gate_trace.py --read`。")
        print("如果 magic 不是 GXT1：先 `--restore`，可能是 I-cache/待机未重新执行。")
        return 0
    except Exception as exc:
        print(f"\n中断: {type(exc).__name__}: {exc}")
        # 如果 hook 已经改过但流程失败，尽量恢复原值
        try:
            if G.read_u32(usb, HOOK_ADDR) == HOOK_NEW:
                _write_u32(usb, HOOK_ADDR, HOOK_ORIG)
                print("已自动写回原 hook。")
        except Exception as exc2:
            print(f"自动恢复失败: {type(exc2).__name__}: {exc2}")
        return 1
    finally:
        usb.close()


if __name__ == "__main__":
    raise SystemExit(main())
