#!/usr/bin/env python3
"""地址构造扫描：识别 movw/movt 配对，重建 32 位地址。

Thumb-2 中取地址的典型序列：
    movw rX, #addr_lo        (F240 xxxx)
    movt rX, #addr_hi        (F2C0 xxxx)
两条之间常隔 1-3 条无关指令，但 rd 相同。

输出：[(movw 站点, movt 站点, 重建地址, rd)]
"""
import sys
import thumbscan as T
import gx9probe as P

mv = T.scan_movw()          # [(site, imm, is_movt, rd)]
BY_SITE = {s: (imm, is_movt, rd) for s, imm, is_movt, rd in mv}


def build_pairs(max_gap=8):
    """返回 movw/movt 配对列表。"""
    out = []
    movws = [(s, imm, rd) for s, imm, is_movt, rd in mv if not is_movt]
    movts = {s: (imm, rd) for s, imm, is_movt, rd in mv if is_movt}
    for s, imm, rd in movws:
        # 向后最多 max_gap 条指令（movw/movt 各 4B，按 4 字节步进粗筛）
        for k in range(1, max_gap + 1):
            site = s + 4 * k
            if site in movts:
                imm_hi, rd_hi = movts[site]
                if rd_hi == rd:
                    out.append((s, site, (imm_hi << 16) | imm, rd))
                    break
    return out


if __name__ == "__main__":
    pairs = build_pairs()
    print(f"重建地址 {len(pairs)} 处")
    targets = [int(a, 16) for a in sys.argv[1:]]
    for t in targets:
        hits = [(s, m, a, rd) for s, m, a, rd in pairs if a == t]
        print(f"\n=== 0x{t:08X}: {len(hits)} 处 ===")
        for s, m, a, rd in hits:
            print(f"  movw@{s:08X} movt@{m:08X}  r{rd}")
    if not targets:
        # 概览：落在 FDL Font / KCSPEC / OpenVG 附近的
        for name, addr in (("FDL Font", 0x8401586C), ("KCSPEC_ARM_OPENVG", 0x847F69CC)):
            hits = [(s, m) for s, m, a, rd in pairs if a == addr]
            print(f"{name} 0x{addr:08X}: {len(hits)} 处 {[(hex(s), hex(m)) for s, m in hits]}")
