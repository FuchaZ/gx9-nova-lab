#!/usr/bin/env python3
"""Q3 收尾：FDL 块精确结构 + 字形数据格式判定（SEG 命令 or 位图）。

结构线索（来自实测字节）：
  +0x00  "FDL Font" + 8×00         16 B 魔数
  +0x18  0x002e (46)                字号层级?
  +0x1a  0x0013 (19)
  +0x1c  0xffe7 (-25)               基线/下降
  +0x1e  0x004c (76)
  +0x40  "info" 段标签
  "info" 之后的 u16 单调序列 = 字形/子路径偏移目录

SEG 命令判据（OpenVG path segment encoding，bit0=绝对标志）：
  VG_CLOSE_PATH=0x00  VG_MOVE_TO=0x02  VG_LINE_TO=0x04
  VG_QUAD_TO=0x0A     VG_CUBIC_TO=0x0C
  字节 & 0x1E >> 1 应落在 {0,1,2,5,6} 这几类，且小整数占绝对多数。

位图判据：字节直方图集中在少数值，游程长（>4 B），0x00/0xFF 占比高。
"""
import struct
from collections import Counter

BUF = open("osdover.bin", "rb").read()


def blocks():
    out, i = [], BUF.find(b"FDL Font")
    while i >= 0:
        out.append(i)
        i = BUF.find(b"FDL Font", i + 1)
    return out


def seg_class(b):
    """把字节归到 OpenVG SEG 命令类（0=close,1=move,2=line,5=quad,6=cubic,其它=非SEG）。"""
    cmd = (b & 0x1E) >> 1
    return cmd if cmd in (0, 1, 2, 5, 6) else -1


def analyze_block(at):
    print(f"\n{'=' * 70}\n块 @0x{at:08X}\n{'=' * 70}")
    hdr = BUF[at:at + 0x50]
    for r in range(0, 0x50, 16):
        print(f"  +{r:03X}  " + " ".join(f"{x:02x}" for x in hdr[r:r + 16]))
    # 找 "info"
    info = BUF.find(b"info", at, at + 0x200)
    print(f"  'info' 标签 @ +0x{info - at:03X}" if info > 0 else "  无 'info'")
    # 从 "info"+4 起找最长单调 u16 表
    best = (0, [])
    for start in range((info - at) + 4 if info > 0 else 0x40, 0x120, 2):
        vals, prev, p = [], -1, at + start
        while len(vals) < 4096:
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
    start, vals = best
    if not vals:
        print("  未找到偏移表")
        return
    print(f"  偏移表 @ +0x{start:03X}，{len(vals)} 项，0..{vals[-1]}")
    # 字形切片统计
    sizes = [vals[i + 1] - vals[i] for i in range(len(vals) - 1)]
    nz = [s for s in sizes if s > 0]
    if not nz:
        return
    nz.sort()
    print(f"  子块 {len(nz)} 个：平均 {sum(nz) / len(nz):.1f} B，中位 {nz[len(nz) // 2]} B，"
          f"最小 {nz[0]} B，最大 {nz[-1]} B")
    # 取最大的几个子块做格式判定
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i])[:3]
    for idx in order:
        s = at + start + vals[idx]
        e = at + start + vals[idx + 1]
        if e <= s or e - s > 0x8000:
            continue
        d = BUF[s:e]
        c = Counter(d)
        segfmt = sum(c[b] for b in c if seg_class(b) >= 0)
        print(f"    子块#{idx} ({len(d)} B): SEG 类字节 {segfmt / len(d):.1%}, "
              f"0x00 {c[0] / len(d):.1%}, 唯一值 {len(c)}")
        print(f"      前 24 B: {' '.join(f'{x:02x}' for x in d[:24])}")


if __name__ == "__main__":
    for at in blocks()[:4]:
        analyze_block(at)
