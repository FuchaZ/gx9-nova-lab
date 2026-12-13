#!/usr/bin/env python3
"""全镜像字符串交叉引用：给定字符串地址，找引用它的代码站点。

两条路径都要看：
  1) LDR (literal)  T1  —— 最常见，字面量池紧邻代码
  2) MOVW/MOVT 配对    —— 大立即数
参考站点按运行时地址报告。
"""
import struct
import gx9img as G
import thumbscan_all as T

img = G.image()
_CALLS = None
_MOVW = None


def calls():
    global _CALLS
    if _CALLS is None:
        _CALLS = T.scan()
    return _CALLS


def movw_pairs(max_gap=12):
    """返回 {重建地址: [(movw_site, movt_site)]}。"""
    global _MOVW
    if _MOVW is not None:
        return _MOVW
    mv = T.scan_movw()
    movts = {}
    for site, imm, is_movt, rd in mv:
        if is_movt:
            movts.setdefault(rd, []).append((site, imm))
    m = {}
    for site, imm, is_movt, rd in mv:
        if is_movt:
            continue
        for msite, mimm in movts.get(rd, []):
            if 0 < msite - site <= max_gap * 4:
                m.setdefault((mimm << 16) | imm, []).append((site, msite))
                break
    _MOVW = m
    return m


def string_refs(str_addr):
    """返回 (literal_sites, movw_sites) 两个列表。"""
    lit = T.scan_literals()
    # literal 池里的值 == str_addr
    lit_sites = []
    for site, tgt, rt in lit:
        v = img.u32(tgt)
        if v == str_addr:
            lit_sites.append(site)
    lit_sites = sorted(set(lit_sites))
    mw = sorted({p[0] for p in movw_pairs().get(str_addr, [])})
    return lit_sites, mw


def find_string(s, base_list=((0x83E80000, 0x970000), (0x847F0000, 0x440000))):
    out = []
    b = s.encode() if isinstance(s, str) else s
    for base, size in base_list:
        buf = img.read(base, size)
        i = buf.find(b)
        while i >= 0:
            out.append(base + i)
            i = buf.find(b, i + 1)
    return out


if __name__ == "__main__":
    import sys
    for arg in sys.argv[1:] or ["KCSPEC_ARM_OPENVG", "GUI_CMD_RAWDEV_WB_MULTI_REDRAW", "FDL Font"]:
        addrs = find_string(arg)
        print(f"\n=== '{arg}' 出现 {len(addrs)} 处: {[hex(a) for a in addrs]}")
        for a in addrs:
            lit, mw = string_refs(a)
            print(f"  字符串 @{a:08X}")
            print(f"    LDR-literal 引用 {len(lit)} 处: {[hex(x) for x in lit[:10]]}")
            print(f"    MOVW/MOVT  引用 {len(mw)} 处: {[hex(x) for x in mw[:10]]}")
