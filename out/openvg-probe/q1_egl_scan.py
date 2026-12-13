#!/usr/bin/env python3
"""Q1: 在 GX9 dump 中定位 EGL/OpenVG 库。

思路：
 1) 0x847F6D3E 是"取当前 EGL 线程状态结构"的 getter，找出它全部 BL 调用者，
    调用者集合即 EGL API 层。
 2) 扫 movw 立即数 0x11xx（OpenVG 1.1 参数枚举区）与 0x30xx（EGL 枚举区），
    按地址聚类，判定是否存在独立 VG 实现。
 3) 扫 postboot1 头部的指针表，找导出分发表。
"""
import gx9probe as P
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

buf = P.load()


def decode_all(lo, hi):
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    md.detail = True
    return list(md.disasm(buf[lo:hi], P.DUMP_BASE + lo))


def bl_targets(lo, hi):
    """收集区间内所有 BL/B.W 目标 -> 出现地址列表。"""
    res = {}
    for ins in decode_all(lo, hi):
        m = ins.mnemonic
        if m in ("bl", "blx") and ins.op_str.startswith("#0x"):
            t = int(ins.op_str[1:], 16)
            res.setdefault(t, []).append(ins.address)
        elif m == "b.w":
            t = int(ins.op_str[1:], 16) if ins.op_str.startswith("#0x") else None
            if t is not None:
                res.setdefault(t, []).append(ins.address)
    return res


def movw_scan(lo, hi, want):
    """扫 movw/movs 立即数落在 want 集合内。返回 [(addr, imm)]。"""
    out = []
    for ins in decode_all(lo, hi):
        if ins.mnemonic in ("movw", "mov"):
            s = ins.op_str
            if "#0x" in s:
                try:
                    imm = int(s.split("#0x")[1].split(",")[0].strip(), 16)
                except ValueError:
                    continue
                if imm in want:
                    out.append((ins.address, imm))
    return out


if __name__ == "__main__":
    # ---- 1) 0x847F6D3E 的调用者 ----
    print("=" * 70)
    print("1) 0x847F6D3E (EGL 线程状态 getter) 的 BL 调用者")
    print("=" * 70)
    calls = bl_targets(0, len(buf))
    getter = 0x847F6D3E
    hits = calls.get(getter, [])
    print(f"调用者数: {len(hits)}")
    for a in sorted(hits):
        print(f"  {a:08X}")

    print()
    print("=" * 70)
    print("2) 0x847F7024 的调用者")
    print("=" * 70)
    hits2 = calls.get(0x847F7024, [])
    print(f"调用者数: {len(hits2)}")
    for a in sorted(hits2):
        print(f"  {a:08X}")
