#!/usr/bin/env python3
"""Q3: 判定 FDL 字形数据是「路径(矢量)」还是「点阵(位图)」。

判别依据（对 blob 内单个字形切片做统计）：
  位图点阵：字节直方图集中在 0x00/0xFF/少数颜色值；游程长；熵低
  路径矢量：大量小整数（2/4 曲线/直线命令）、坐标 delta、熵高、0x00 少

同时把字形目录解析出来，看每个字形的尺寸与记录格式。
"""
import math
import struct
from collections import Counter

BUF = open("osdover.bin", "rb").read()


def entropy(b):
    if not b:
        return 0.0
    c = Counter(b)
    n = len(b)
    return -sum((v / n) * math.log2(v / n) for v in c.values())


def runs(b):
    """统计平均游程长度。"""
    if not b:
        return 0.0
    r, prev, cnt = 0, None, 0
    for x in b:
        if x == prev:
            cnt += 1
        else:
            r += 1
            prev = x
    return len(b) / r


def analyze(at, length=0x2000, tag=""):
    d = BUF[at:at + length]
    c = Counter(d)
    top = c.most_common(6)
    print(f"\n--- {tag} @0x{at:08X} ({len(d)} B) ---")
    print(f"    熵 {entropy(d):.3f} bit/B   平均游程 {runs(d):.2f} B")
    print(f"    最常见字节 {[(hex(k), v) for k, v in top]}")
    print(f"    0x00 占比 {c[0] / len(d):.1%}   0xFF 占比 {c[0xFF] / len(d):.1%}")
    return entropy(d), runs(d)


def block_header(at):
    """打印 FDL 块头 + 目录区。"""
    d = BUF[at:at + 0x60]
    print(f"\n===== FDL 块 @0x{at:08X} =====")
    for r in range(0, 0x60, 16):
        print(f"  +{r:03X}  " + " ".join(f"{x:02x}" for x in d[r:r + 16]))
    # 找 u16 单调表
    for start in range(0x10, 0x80, 2):
        vals, prev, p = [], -1, at + start
        while len(vals) < 512:
            v = struct.unpack_from("<H", BUF, p)[0]
            if v == 0xFFFF or (vals and v < prev):
                break
            vals.append(v)
            prev = v
            p += 2
        if len(vals) >= 64 and vals[-1] > 0x100:
            print(f"  -> +0x{start:03X} u16 表 {len(vals)} 项，0..{vals[-1]}，前 10 {vals[:10]}")
            return start, vals
    return None, None


if __name__ == "__main__":
    hits = [0x0, 0x19AC0, 0xDCE10, 0x123B74, 0x12B4EC, 0x228FD0, 0x2A6110]
    for h in hits[:4]:
        start, vals = block_header(h)
        if vals:
            # 每个字形切片
            base = h + start + 2 * len(vals)
            for g in range(0, 3):
                if g + 1 < len(vals):
                    s = h + start + vals[g]
                    e = h + start + vals[g + 1]
                    if 0 < e - s < 0x4000:
                        analyze(s, e - s, f"字形#{g}")
