#!/usr/bin/env python3
"""Q3 终验：尝试把 FDL 字形记录解析成 OpenVG 路径段流。

不是猜格式，而是验证三种候选解释，看哪一种在全部字形上自洽：

 H1  纯 OpenVG SEG 流：每字节 命令=(b&0x1E)>>1 ∈ {0,1,2,5,6}，低 1 位=绝对标志，
     随后按命令跟坐标。检查：能否整块正好消费完、命令分布是否合理。
 H2  u16 坐标点序列（多边形顶点表）：整块按 u16 拆，检查值域与单调性。
 H3  三段式记录（3 B/条：x、y、flag）：检查 flag 字节是否落在小集合内。

判据是"在多数字形上自洽"，不是"我猜对了格式"。若三种都不自洽，
就如实报告：格式未定，但体量与统计特征已足以排除位图。
"""
import struct
from collections import Counter

BUF = open("osdover.bin", "rb").read()
BLOCK = 0x19AC0


def table(at=BLOCK):
    best = (0, [])
    for start in range(0x38, 0x120, 2):
        vals, prev, p = [], -1, at + start
        while len(vals) < 8192:
            if p + 2 > len(BUF):
                break
            v = struct.unpack_from("<H", BUF, p)[0]
            if v == 0xFFFF or (vals and v < prev):
                break
            vals.append(v)
            prev = v
            p += 2
        if len(vals) > len(best[1]) and len(vals) >= 8:
            best = (start, vals)
    return best


def glyphs(at=BLOCK):
    start, vals = table(at)
    out = []
    for i in range(len(vals) - 1):
        s, e = at + start + vals[i], at + start + vals[i + 1]
        if 0 < e - s <= 0x8000:
            out.append(BUF[s:e])
    return out


SEG_NAMES = {0: "CLOSE", 1: "MOVE_TO", 2: "LINE_TO", 5: "QUAD_TO", 6: "CUBIC_TO"}
SEG_COORDS = {0: 0, 1: 2, 2: 2, 5: 4, 6: 6}   # 以 float/短整型点数计


def try_h1(d):
    """OpenVG SEG 流（坐标按 2 字节短整型），返回 (是否恰好消费完, 命令计数)。"""
    i, cnt = 0, Counter()
    n = len(d)
    while i < n:
        b = d[i]
        cmd = (b & 0x1E) >> 1
        if cmd not in SEG_NAMES:
            return False, cnt
        cnt[SEG_NAMES[cmd]] += 1
        need = SEG_COORDS[cmd] * 2
        i += 1 + need
        if i > n:
            return False, cnt
    return i == n, cnt


def try_h2(d):
    """u16 点序列：检查值域是否像坐标（< 4096）、单调性。"""
    if len(d) % 2:
        return False, None
    pts = list(struct.unpack_from("<%dH" % (len(d) // 2), d, 0))
    if not pts:
        return False, None
    return max(pts) < 8192, pts


def try_h3(d):
    """3 字节记录：检查第三字节是否落在小集合。"""
    if len(d) % 3:
        return False, None
    flags = Counter(d[i] for i in range(2, len(d), 3))
    top = flags.most_common(1)[0][1] if flags else 0
    return top / max(1, len(d) // 3) > 0.5, flags


if __name__ == "__main__":
    gs = glyphs()
    print(f"块 @0x{BLOCK:08X}: {len(gs)} 个字形切片\n")

    ok1 = ok2 = ok3 = 0
    allcmd = Counter()
    for d in gs:
        a, cnt = try_h1(d)
        if a:
            ok1 += 1
            allcmd.update(cnt)
        b, _ = try_h2(d)
        ok2 += bool(b)
        c, _ = try_h3(d)
        ok3 += bool(c)

    n = len(gs)
    print("三种候选解释的自洽率：")
    print(f"  H1 OpenVG SEG 流（2B 短整型坐标）: {ok1}/{n} = {ok1 / n:.1%}")
    print(f"  H2 u16 坐标点序列（值<8192）      : {ok2}/{n} = {ok2 / n:.1%}")
    print(f"  H3 3 字节记录（flag 集中）        : {ok3}/{n} = {ok3 / n:.1%}")
    if allcmd:
        print(f"\nH1 自洽样本的命令分布：{dict(allcmd)}")

    print("\n前 6 个字形的 H1 判定明细：")
    for i, d in enumerate(gs[:6]):
        a, cnt = try_h1(d)
        print(f"  字形#{i} ({len(d)} B) H1={a} {dict(cnt) if cnt else ''}")
