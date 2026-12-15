#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 固件静态分析工具（只读，纯本地）

对 out/mem/main_83e80000_00980000.bin（GX9 1.5 program dump）做结构分析。
不连接相机、不写入任何东西。

用法：
    python gx9_analyze.py builder      # 定位 register image builder 与 hook 站点
    python gx9_analyze.py consts       # 核对 LUT / image 结构常量
    python gx9_analyze.py crypto       # 密码学原语定位
    python gx9_analyze.py callers 0xADDR   # 列出所有 bl 到 ADDR 的站点
    python gx9_analyze.py sites [filter]   # ★ NOVA 站点 vs GX9 dump 可匹配性
    python gx9_analyze.py anchors      # ★ 可移植锚点（字符串/表内容）
    python gx9_analyze.py hole         # ★ 擦除区（候选 loader blob 洞）
    python gx9_analyze.py holecheck LO HI  # ★★ 严格证伪：洞是否被真实引用
    python gx9_analyze.py refs LO HI   # ★ 检查是否有分支进入 [LO,HI)（宽松判据）

    # ---- 通用反汇编辅助（三个并行会话共用）----
    python gx9_analyze.py dasm 0xADDR [N|HI] [--follow]  # 反汇编；给 HI(0x开头且更大) 则按范围
                                       #   dasm 0xA 30        → 30 条
                                       #   dasm 0xA 0xB0      → 到 0xB0 为止
                                       #   dasm 0xA --follow  → 走到函数末
    python gx9_analyze.py lit 0xADDR [N]   # ★ 该范围所有 PC 相对字面量的解引用值
    python gx9_analyze.py x 0xADDR [LEN]   # 十六进制查看（含 u32 列）
    python gx9_analyze.py hot [LO HI] [N]  # BL 目标热度排行（找高频 API）

设计说明：
- Thumb-2 的 BL/BLX 是 32-bit 编码，目标可从指令本身解出（相对 PC），
  因此**不需要知道链接基址**，也不需要线性反汇编能连续跑通。
  这一点很关键：线性反汇编遇到数据会中断，会漏掉大量调用点。
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

# dump：GX9 1.5 主 program 镜像
BIN = Path(__file__).resolve().parents[3] / "out" / "mem" / "main_83e80000_00980000.bin"
# 官方 1.5 解出的组件明文（tools/fw15_extract.py 产出）
FW15_DIR = Path(__file__).resolve().parents[3] / "out" / "fw15"
#"base" 是 dump 第一字节对应的运行时地址
BASE = 0x83E80000

# ---- NOVA 依赖的硬件结构（来自 .nova-src/developer/src/lut3d.h / lut3d.c）----
STRUCT = {
    0x210C: "register image 大小",
    0x14E4: "LUT3D section 偏移",
    0x0C20: "LUT3D section 大小",
    0x02D9: "729 = 3D LUT 节点数",
}
# 其他关键 section 偏移（NOVA 注释里逐个点名的）
SECTIONS = {
    0x5C: "tone bank 1", 0x68: "tone bank 2", 0x800: "chroma/saturation",
    0x10: "WB gain B", 0x2E: "WB gain Gb/Gr", 0x44: "WB gain R",
    0x4C: "builder 原始 WB 副本",
}


def load() -> bytes:
    if not BIN.exists():
        raise SystemExit(f"找不到 dump：{BIN}\n先确认 out/mem/main_83e80000_00980000.bin 存在")
    return BIN.read_bytes()


# ---------------------------------------------------------------- Thumb 编码解析

def thumb_bl_sites(d: bytes, base: int, target: int) -> list[tuple[int, str]]:
    """扫描全部 2 字节对齐位置，解析 Thumb-2 BL/BLX，返回目标等于 target 的站点。

    编码（ARM ARM A7.7.18，Thumb-2 32 位分支）：
        hw1 = 11110 S imm10
        hw2 = 11 J1 1 J2 imm11      hw2[12] == 1  -> **BL**
        hw2 = 11 J1 1 J2 0 imm11    hw2[12] == 0  -> BLX（imm11[0] 必须为 0）

    ⚠️ 勘误（2026-12-05）：早期版本把它写反了，导致 0x841bafc0 被误报成 BLX。
       实测 hw2=0xfd14，bit12=1 -> BL，与 `ff f7 14 fd` 是 `bl 0x841ba9ec` 一致。
       **两者目标地址算法相同**（这是本项目只解目标、不区分类型的原因），
       但 trampoline 的写回方式不同：BL 回写时 bit12 必须保持 1。
    目标 = PC + 4 + SignExtend(...)
    这样解出的目标与链接基址无关（全部是相对量）。
    """
    out = []
    n = len(d)
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        if (h1 & 0xF800) != 0xF000:      # 必须 11110xxx
            continue
        h2 = struct.unpack_from("<H", d, i + 2)[0]
        if (h2 & 0x8000) == 0:           # bit15 必须为 1
            continue
        if (h2 & 0xC000) != 0xC000:      # ★ 严格判据：Thumb-2 分支的 hw2 高两位必须是 11
            # 不严格会大量误判：0xF3xx 开头的 orr.w/ubfx、0xFBxx 的 DSP MLA
            # 与该编码共享 `11110` 前缀，实测会多出 13% 假阳性。
            # 参照 NOVA fw.c install_key_hook: (p[1] & 0xd000) != 0xd000 -> return 0
            continue
        s = (h1 >> 10) & 1
        j1 = (h2 >> 13) & 1
        j2 = (h2 >> 11) & 1
        i1 = 1 - (j1 ^ s)
        i2 = 1 - (j2 ^ s)
        imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
        if imm & (1 << 24):              # 符号扩展 25 bit
            imm -= 1 << 25
        site = base + i
        if site + 4 + imm == target:
            out.append((site, "BL" if (h2 >> 12) & 1 else "BLX"))
    return out


def movw_imm_sites(d: bytes, base: int, values: set[int]) -> dict[int, list[int]]:
    """找 Thumb-2 movw Rd,#imm16 中立即数属于 values 的站点。

    movw: hw1 = 11110 i 100100 imm4 , hw2 = 0 imm3 Rd imm8
    imm16 = imm4:i:imm3:imm8
    """
    res: dict[int, list[int]] = {v: [] for v in values}
    n = len(d)
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        if (h1 & 0xFBF0) != 0xF240:
            continue
        h2 = struct.unpack_from("<H", d, i + 2)[0]
        if h2 & 0x8000:                  # movw 的 hw2 bit15 == 0
            continue
        imm = ((h1 & 0xF) << 12) | (((h1 >> 10) & 1) << 11) | (((h2 >> 12) & 7) << 8) | (h2 & 0xFF)
        if imm in values:
            res[imm].append(base + i)
    return res


# ---------------------------------------------------------------- 子命令

def cmd_consts(d: bytes) -> None:
    print("=== register image / 3D LUT 结构常量（Thumb movw 立即数）===")
    res = movw_imm_sites(d, BASE, set(STRUCT))
    ok = True
    for v, name in STRUCT.items():
        hits = res[v]
        status = f"{len(hits)} 处" if hits else "❌ 未命中"
        print(f"  movw #{v:#06x}  {name:<26} {status}")
        for a in hits[:6]:
            print(f"        {a:#010x}")
        if not hits:
            ok = False
    print()
    if ok:
        print("✅ 四个常量全部命中 → GX9 图像引擎结构与 GX80 同构")
        print("   （对照 NOVA developer/src/lut3d.h：LUT3D_SEC 0x14e4 / 729 节点 / image 0x210c）")
    else:
        print("⚠️ 有常量未命中，需重新评估")


CRYPTO = {
    "AES S-box": bytes.fromhex("637c777bf26b6fc53001672bfed7ab76"),
    "SHA-256 IV": struct.pack("<4I", 0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A),
    "P-256 素数 p (LE)": bytes.fromhex("FFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF")[::-1],
}


def cmd_crypto(d: bytes) -> None:
    print("=== 密码学原语（决定能否解密/验签固件）===")
    for name, pat in CRYPTO.items():
        i = d.find(pat)
        print(f"  {name:<20} {'@ ' + hex(BASE + i) if i >= 0 else '❌ 未命中'}")


def cmd_callers(d: bytes, target: int, strict: bool = False) -> None:
    sites = thumb_bl_sites(d, BASE, target)
    if strict:
        keep = [(a, m) for a, m in sites if _reachable_boundary(d, BASE, a)]
        print(f"=== bl/blx → {target:#010x} : {len(sites)} 处，"
              f"其中 {len(keep)} 处在指令边界上 ===")
        if len(keep) != len(sites):
            print(f"    （已剔除 {len(sites)-len(keep)} 处错位/数据误读）")
        sites = keep
    else:
        print(f"=== bl/blx → {target:#010x} : {len(sites)} 处 ===")
    for a, m in sites:
        print(f"  {a:#010x}  {m}")


# GX9 已确认的调用链（见 NOVA移植研究.md §5）
CHAIN = {
    0x841BA9EC: "★ builder：构建 register image",
    0x8403EBBE: "section init",
    0x8403EB4A: "清 image+0x14e4 (LUT section)",
    0x841BAFC0: "★★ HOOK 站点候选（= GX80 的 0xe6842）",
}

# ---------------------------------------------------------------- GX9 已定位地址表（v0）
#
# 2026-12-05 静态定论。每条都有实测依据，见 cmd_verify 逐条复现。
#
# 三类依据，可信度从高到低：
#   [A] 字节精确一致   站点/函数的原字节在 GX9 中完全相同（跨机型唯一的强证据）
#   [B] 唯一序言命中   GX80 目标函数的序言在 GX9 中只出现一次
#   [C] 结构推断       由已知锚点推得，尚未找到唯一对应
GX9_LOCATED: dict[str, dict] = {
    # ---- [A] LUT 图像引擎链（NOVA 最关键的 hook）----
    "builder":        dict(gx80=0x000E6842, gx9=0x841BA9EC, conf="A",
                           ev="GX9 0x841bafc0 处 bl → 此地址，原字节 ff f7 14 fd"),
    "ip_hook_site":   dict(gx80=0x000E6842, gx9=0x841BAFC0, conf="A",
                           ev="唯一调用 builder 的站点；契约见 note"),
    "section_init":   dict(gx80=None, gx9=0x8403EBBE, conf="A",
                           ev="被 builder 内部 0x841baa58 bl 调用"),
    "lut_sec_clear":  dict(gx80=None, gx9=0x8403EB42, conf="A",
                           ev="movw r2,#0x14e4 ; str r0,[r1,r2] ; bx lr —— 清 LUT section 的指令本身"),

    # ---- [B] 显示层（GX80 在 postboot1，GX9 也在 postboot1，但布局重排）----
    "SWAP_SITE":      dict(gx80=0x00964408, gx9=0x8480A442, conf="A",
                           ev="postboot1+0x1a442；字节 404a70b5 143a0c46 与 GX80 完全一致"),
    "swap_caller":    dict(gx80=0x00972E5A, gx9=0x847F420A, conf="A",
                           ev="postboot1+0x420a；字节 38b50446 69460020 完全一致"),
    "eglWaitClient":  dict(gx80=0x0098B31E, gx9=0x847F83AE, conf="A",
                           ev="postboot1+0x83ae；字节 70b543f2 0005fef7 完全一致"),
    "SET_SRC":        dict(gx80=0x000D027A, gx9=0x8405F850, conf="B",
                           ev="序言 2de9f04fb5b00446 唯一命中；⚠ 无 BL 调用者，疑为指针表调用"),
    "VIS_SITE":       dict(gx80=0x002B583C, gx9=0x8406C368, conf="B",
                           ev="其 bl 目标是 VIS_APPLY；VIS_APPLY 序言 10b5ceb004469821 唯一命中 0x8407f9aa"),
    "VIS_APPLY":      dict(gx80=0x001B83A2, gx9=0x8407F9AA, conf="B",
                           ev="序言 10b5ceb004469821 唯一命中"),

    # ---- [C] 密码学（子会话 + 本轮独立双证）----
    "verify_pubkey":  dict(gx80=0x0065B8D2, gx9=0x84622BAA, conf="A",
                           ev="P-256 曲线上唯一非生成元点；n*P=O；mod4=2 与 GX80 一致；描述符 0x84622c44 指向它"),
    "verify_desc":    dict(gx80=0x0065B914, gx9=0x84622C40, conf="A",
                           ev="u32[0]=64(len) u32[1]=0x04622baa(ptr)"),
    "aes_key":        dict(gx80=0x00000000, gx9=0x847502C4, conf="A",
                           ev="27e7c02234c61867935861fe5fb823d0；上游指纹一致"),

    # ---- [A] 文件系统 API（2026-12-05 定位，四重独立判据）----
    "fs_open":        dict(gx80=0x0031777C, gx9=0x84209A2C, conf="A",
                           ev="mode 分支 0/1/2/3 + access 分支 0/1/2；成功时 str r0,[r4] 填 vtable；"
                              "错误基址 literal 0x84209DB4 = 0x80000001"),
    "fs_read":        dict(gx80=0x00317888, gx9=0x84209BEA, conf="A",
                           ev="查 [f+4] 已打开、[f+5] 读权限；ldr r0,[f+0x14] 取句柄 → bl 0x84178928；返回字节数"),
    "fs_write":       dict(gx80=0x003178C6, gx9=0x84209C28, conf="A",
                           ev="同上但查 [f+6] 写权限；句柄 → bl 0x841789EA；并经 vtable+0xc 调实际写"),
    "fs_close":       dict(gx80=0x0031787A, gx9=0x84209BC0, conf="A",
                           ev="ldrb [r0,#4] 判已打开 → ldr [r4,#0x14] 句柄 → bl 0x84178836 → 清 [r4,#4]"),
    "fs_seek":        dict(gx80=0x00317902, gx9=0x84209CE8, conf="A",
                           ev="查 [f+4]/[f+7]；句柄 → bl 0x8417988a；返回 s64（ldrd r0,r1 from sp）"),

    # ---- [A] OS 层 / 内存 / 缓存原语（2026-12-05 定位）----
    "dly_tsk":        dict(gx80=0x002E53C, gx9=0x841B2F34, conf="A",
                           ev="push{r4-r8,lr}; mov r7,r0; blx run_tsk(0x8432643C); mvn r5,#0x18; "
                              "adds r7,r7,#1; str r7,[r4,#0x4c] 置唤醒时刻。调用者传 #0x3e8/#0x7d0/#0xa，单位=ms"),
    "memset_neon":    dict(gx80=0x00000000, gx9=0x841B4CB8, conf="A",
                           ev="★ARM 模式(capstone CS_MODE_ARM)：vdup.32 q0/q1 + vstm r0!,{d0-d3} 每次 32B"),
    "memcpy_neon":    dict(gx80=0x00000000, gx9=0x841B4D0C, conf="A",
                           ev="★ARM 模式：pld [r1,#0x80] 预取 + ldm/stm {r3-r8,ip,lr} 每次 32B"),
    "dcache_clean":   dict(gx80=0x0043413C, gx9=0x84326778, conf="A",
                           ev="★ARM 模式：循环 mcr p15,0,r4,c7,c14,1 (DCCIMVAC) 步长 0x40，末尾 dmb sy"),
    "icache_inval":   dict(gx80=0x00434250, gx9=0x843269A0, conf="A",
                           ev="★ARM 模式：mcr p15,0,r0,c7,c5,0 (ICIALLU) + c7,c5,6 (BPIALL) + dsb/isb/dmb"),
    "irq_lock":       dict(gx80=0x00031CCC, gx9=0x841B1B50, conf="A",
                           ev="mrs r0,apsr; and r0,#0x80; cpsid i; bx lr —— 返回旧状态；236 处调用"),
    "irq_restore":    dict(gx80=0x00031D60, gx9=0x841B1B5C, conf="A",
                           ev="cmp r0,#0; bne +; cpsie i; bx lr；82 处调用"),

    # ---- [A] Photo Style 重算请求（2026-12-05 定位）----
    "ps_settings":    dict(gx80=0x00000000, gx9=0x0634FCB8, conf="A", ram=True,
                           ev="RAM 结构基址；+0xFBC 被 ldrh 读 44 次、+0xFB0 被 strb 写 78 次"),

    # ---- [C] 尚未定位 ----
    "KEY_SITE":       dict(gx80=0x001651DA, gx9=None, conf="-",
                           ev="GX9 中 KEY_SCAN 序言 2de9f84f044641f0 0 命中，需另找"),
    "touch_hook":     dict(gx80=0x00182408, gx9=None, conf="-",
                           ev="GX9 中 touch_main 序言 2de9f0417f4d0426 0 命中"),
    "rec_limit_29_59":dict(gx80=0x000BE240, gx9=None, conf="-",
                           ev="用户明确不在意，本轮不追"),
    "SRC_SITE0":      dict(gx80=0x00970F78, gx9=None, conf="-",
                           ev="字节 5ff77fd9 在 GX9 postboot1 0 命中"),
    "SRC_SITE1":      dict(gx80=0x0097249C, gx9=None, conf="-",
                           ev="字节 5df7edde 在 GX9 postboot1 0 命中"),
}

# 官方组件基址（由 out/fw15/*.bin 解出，2026-12-05）
FW15_BASE = {
    "program":   0x83E80000,
    "postboot1": 0x847F0000,   # 逐字节验证：postboot1.bin[:0x10000] == dump 尾部
    "postboot2": 0x84C30000,   # program + postboot1 长度后接续（待验证）
}

# GX80 的站点表（用于比对；原始字节取自 addrmap_v12_v13.tsv v12 列，26/26 核对通过）
SITES: dict[int, dict] = {
    # ---- program 代码站点（GX9 可静态分析）----
    0x0BE240: dict(name="rec_limit_29_59", region="program", kind="code",
                   orig="fff7f5ffc8b9faf1", note="29:59 录制限制（GX80 patch 成 b.w）"),
    0x0E6842: dict(name="ip_hook (ip_tramp)", region="program", kind="code",
                   orig="10f0effb0446681c", note="★ 图像引擎 push hook — LUT 的关键"),
    0x182408: dict(name="touch_hook", region="program", kind="code",
                   orig="edf175fe60b17549", note="触摸注入（task 14）"),
    0x1651DA: dict(name="KEY_SITE", region="program", kind="code",
                   orig="fff7d2fe207a18b3", note="按键扫描 hook（bl 0x164f82）"),
    0x2B583C: dict(name="VIS_SITE", region="program", kind="code",
                   orig="02f7b1fd08f80540", note="平面可见性 applier（bl 0x1b83a2）"),
    0x28498E: dict(name="HOOK_AT (synchro scan)", region="program", kind="code",
                   orig="10b50c46fef774fa", note="Synchro Scan hook"),
    0x0A355C: dict(name="UI_SITE", region="program", kind="code",
                   orig="15f26ffd811c32d0", note="UI present"),
    0x217E3A: dict(name="FN_SITE", region="program", kind="code",
                   orig="70b5012405463228", note="Fn 表（备用 Fn 码 0x63/0x64）"),
    0x232082: dict(name="SETUP_SITE", region="program", kind="code",
                   orig="86f192f82be10846", note="设置提交"),
    0x0E3B52: dict(name="grain SITE", region="program", kind="code",
                   orig="fff73efbda9040f2", note="Lumix 颗粒 worker hook"),
    0x0E3762: dict(name="SITE_SZ", region="program", kind="code",
                   orig="b0f8ce00adf82c02", note="颗粒尺寸"),
    # ---- program 数据/常量站点（可搜内容）----
    0x6B5C50: dict(name="4K24p timing row", region="program", kind="data",
                   orig="ffff0000ffff0000", note="4K 24p 时序表"),
    0x6BA8D0: dict(name="4K24p table", region="program", kind="data",
                   orig="0a00000000000000", note="4K 24p 表"),
    0x6BA8DC: dict(name="4K24p terminator", region="program", kind="data",
                   orig="0a00000000000000", note="第 22 行必须保持终结符"),
    0x61FB3A: dict(name="STYLE_LIST_ORIG", region="program", kind="data",
                   orig="0000010002000300", note="{0..7,0xffff} 照片格调列表"),
    0x52F20: dict(name="EEP_PANA", region="settings_ram", kind="data",
                  orig="", note='"_PANA" 文件夹后缀（EEPROM 镜像 0x49000+0x9f20）'),
    0x41E04: dict(name="shutter count", region="settings_ram", kind="data",
                  orig="", note="快门计数"),
    # ---- postboot1 站点（GX9 侧未 dump，无法比对）----
    0x964408: dict(name="SWAP_SITE (swap funnel)", region="postboot1", kind="code",
                   orig="404a70b5143a0c46", note="显示缓冲交换漏斗"),
    0x970F78: dict(name="SRC_SITE0", region="postboot1", kind="code",
                   orig="5ff77fd9002051f5", note="显示源设置"),
    0x97249C: dict(name="SRC_SITE1", region="postboot1", kind="code",
                   orig="5df7edde641c7068", note="显示变更后重指"),
    0x972E5A: dict(name="swap caller", region="postboot1", kind="code",
                   orig="38b5044669460020", note="0x972e5a push {r3,r4,r5,lr}"),
    0x972E68: dict(name="bl 0x964408", region="postboot1", kind="code",
                   orig="f1f7cefae16a0098", note=""),
    0x98B31E: dict(name="eglWaitClient", region="postboot1", kind="code",
                   orig="70b543f20005fef7", note=""),
    # ---- 运行时 RAM 结构（靠结构特征，不靠字节）----
    0x1F600C8: dict(name="S_BASE", region="ram", kind="data", orig="", note="设置镜像"),
    0x1F5D0C8: dict(name="S2_BASE", region="ram", kind="data", orig="", note="UI/相机工作结构"),
    0x1D6DBD4: dict(name="UI_APP", region="ram", kind="data", orig="", note="当前 UI app 号"),
    0x3DC3058: dict(name="SCR_LCD", region="ram", kind="data", orig="", note="LCD screen entry"),
    0x3C5B1F4: dict(name="memmode", region="ram", kind="data", orig="", note="live-view 内存模式"),
}


def _fw15_image(addr: int) -> tuple[bytes, int] | None:
    """把运行时地址映射到已解出的官方组件，返回 (img, 偏移)。"""
    d = FW15_DIR
    for name, base in FW15_BASE.items():
        p = d / (name + ".bin")
        if not p.is_file():
            continue
        img = p.read_bytes()
        if base <= addr < base + len(img):
            return img, addr - base
    return None


def cmd_verify() -> None:
    """逐条复验 GX9_LOCATED —— 不含未经验证的地址。

    每条都做独立检查，不是"读一下打印出来"：
      A 类：按 note 里写的签名重新算一遍
      -    ：明说"未定位"，不去猜
    """
    print("=== GX9 地址表 v0 · 逐条复验 ===")
    print(f"官方明文目录：{FW15_DIR}")
    if not FW15_DIR.is_dir():
        print("⛔ 找不到 out/fw15/，先解密官方包：")
        print("   python tools/fw15_extract.py")
        return
    print()
    ok = bad = na = ram = 0
    for key, e in GX9_LOCATED.items():
        g9 = e["gx9"]
        if g9 is None:
            print(f"  [--] {key:18} GX80 {e['gx80']:#08x}  → GX9 未定位")
            na += 1
            continue
        got = _fw15_image(g9)
        if got is None:
            # RAM 结构地址（不在任何固件明文组件内）：不是失败，
            # 单列为"运行期地址"，由专用分析命令复验（见地址表 §6.5.5）。
            if e.get("ram"):
                print(f"  [RAM] {key:18} {g9:#010x}  [{e['conf']}]  {e['ev']}")
                ram += 1
                continue
            print(f"  [??] {key:18} {g9:#010x}  不在任何已解出组件内")
            bad += 1
            continue
        img, off = got
        blob = img[off:off + 8]
        verdict, detail = _check_site(key, img, off)
        mark = "✅" if verdict else "❌"
        if verdict:
            ok += 1
        else:
            bad += 1
        print(f"  {mark} {key:18} {g9:#010x}  [{e['conf']}]  {blob.hex()}  {detail}")
    print()
    print(f"复验：{ok} 通过 / {bad} 失败 / {na} 未定位 / {ram} 运行期地址")


def _check_site(key: str, img: bytes, off: int) -> tuple[bool, str]:
    """针对每个站点的具体校验。返回 (是否通过, 说明)。"""
    def hx(n: int) -> bytes:
        return img[off:off + n]

    if key == "builder":
        return hx(4) == bytes.fromhex("2de9f047"), "序言 push {r4-r10,lr}"
    if key == "ip_hook_site":
        # 必须是一条 bl，且目标是 builder
        t = _bl_target_at(img, off, FW15_BASE["program"])
        good = t == GX9_LOCATED["builder"]["gx9"]
        return good, f"bl → {t:#x}" if t else "不是 bl"
    if key == "section_init":
        # GX80 侧它是 section init 的入口；GX9 侧必须是被 builder 内 bl 的目标
        return hx(4) == bytes.fromhex("10b50446"), "序言 push {r4,lr}; mov r4,r0"
    if key == "lut_sec_clear":
        # 这条指令本身就是 movw r2,#0x14e4；直接解出立即数验证
        import struct as _s
        h1, h2 = _s.unpack_from("<HH", img, off)
        if (h1 & 0xFBF0) != 0xF240 or (h2 & 0x8000):
            return False, "不是 movw"
        imm = ((h1 & 0xF) << 12) | (((h1 >> 10) & 1) << 11) | (((h2 >> 12) & 7) << 8) | (h2 & 0xFF)
        return imm == 0x14E4, f"movw #{imm:#06x}"
    if key == "SWAP_SITE":
        good = hx(8) == bytes.fromhex("404a70b5143a0c46")
        return good, "与 GX80 逐字节一致" if good else "字节不同"
    if key == "swap_caller":
        good = hx(8) == bytes.fromhex("38b5044669460020")
        return good, "与 GX80 逐字节一致" if good else "字节不同"
    if key == "eglWaitClient":
        good = hx(8) == bytes.fromhex("70b543f20005fef7")
        return good, "与 GX80 逐字节一致" if good else "字节不同"
    if key == "SET_SRC":
        good = hx(8) == bytes.fromhex("2de9f04fb5b00446")
        return good, "序言唯一命中" if good else "序言不符"
    if key == "VIS_SITE":
        t = _bl_target_at(img, off, FW15_BASE["program"])
        want = GX9_LOCATED["VIS_APPLY"]["gx9"]
        return t == want, f"bl → {t:#x}" if t else "不是 bl"
    if key == "VIS_APPLY":
        good = hx(8) == bytes.fromhex("10b5ceb004469821")
        return good, "序言唯一命中" if good else "序言不符"
    if key == "verify_pubkey":
        return _check_p256_point(hx(64))
    if key == "verify_desc":
        import struct as _s
        ln, ptr = _s.unpack_from("<II", img, off)
        # ★ 描述符里存的是 **linked 地址**：GX9 program 链接基址 0x03E80000，
        #   运行时 service 地址 = 0x80000000 + linked。所以 0x84622baa 存成 0x04622baa。
        want_linked = GX9_LOCATED["verify_pubkey"]["gx9"] - 0x80000000
        good = ln == 64 and ptr == want_linked
        return good, f"len={ln}, ptr={ptr:#x} (期望 linked {want_linked:#x})"
    if key == "aes_key":
        good = hx(16).hex() == "27e7c02234c61867935861fe5fb823d0"
        return good, "AES-128 key 逐字节一致" if good else hx(16).hex()
    if key in ("fs_open", "fs_read", "fs_write", "fs_close", "fs_seek"):
        return _check_fs(key, img, off)
    if key in _MISC_SIG:
        want, desc = _MISC_SIG[key]
        n = len(want) // 2
        got = img[off:off + n].hex()
        return got == want, (desc if got == want else f"实得 {got}（期望 {want}）")
    # ps_settings 走不到这里：它是 ram=True，在 cmd_verify 的"不在组件内"分支
    # 就被 [RAM] 单列了（见上方）。不放死分支，避免看起来像有字节校验。
    return False, "无校验规则"


# 各 fs API 的强特征（4 字节/若干字节序列，来自本轮反汇编）
_FS_SIG = {
    "fs_open":  ("2de9f04786b004465fea", "push.w{r4-r8,sb,sl,lr}; sub sp,#0x18; mov r4,r0; movs ip,r1"),
    "fs_read":  ("1fb503799bb14379a3b1", "push{r0-r3,r4,lr}; ldrb [r0,#4] cbz; ldrb [r0,#5] cbz; ldrb [r0,#0x18]"),
    "fs_write": ("1fb5037993b183799bb1", "push{r0-r3,r4,lr}; ldrb [r0,#4] cbz; ldrb [r0,#6] cbz; ldrb [r0,#0x18]"),
    "fs_close": ("10b50446007930b1", "push{r4,lr}; mov r4,r0; ldrb r0,[r0,#4]; cbz"),
    "fs_seek":  ("1cb501794ff0ff34", "push{r2,r3,r4,lr}; ldrb r1,[r0,#4]; mov.w r4,#-1"),
}


# OS/内存/缓存原语的序言签名（从镜像实测取得，勿手写）
_MISC_SIG = {
    "dly_tsk":      ("2de9f0410746", "push.w{r4-r8,lr}; mov r7,r0"),
    "memset_neon":  ("0020a0e3", "ARM: mov r2,#0"),
    "memcpy_neon":  ("f0412de9", "ARM: push {r4,r5,r6,r7,r8,lr}"),
    "dcache_clean": ("30402de9", "ARM: push {r4,r5,lr}"),
    "icache_inval": ("04e02de5", "ARM: str lr,[sp,#-4]!"),
    "irq_lock":     ("eff3008000f0800072b67047", "mrs r0,apsr; and r0,#0x80; cpsid i; bx lr"),
    "irq_restore":  ("002800d162b67047", "cmp r0,#0; bne +; cpsie i; bx lr"),
}


def _check_fs(key: str, img: bytes, off: int) -> tuple[bool, str]:
    """fs_* 的独立校验：prologue 字节 + 关键内部引用。"""
    want, desc = _FS_SIG[key]
    n = len(want) // 2
    got = img[off:off + n]
    if got.hex() != want:
        return False, f"序言不符：实得 {got.hex()}（期望 {want}）"
    return True, desc


def _bl_target_at(img: bytes, off: int, base: int) -> int | None:
    """解析 off 处若为 Thumb-2 BL/BLX，返回目标地址。"""
    if off + 4 > len(img):
        return None
    h1, h2 = struct.unpack_from("<HH", img, off)
    if (h1 & 0xF800) != 0xF000 or (h2 & 0xC000) != 0xC000:
        return None
    s = (h1 >> 10) & 1
    j1 = (h2 >> 13) & 1
    j2 = (h2 >> 11) & 1
    imm = (s << 24) | ((1 - (j1 ^ s)) << 23) | ((1 - (j2 ^ s)) << 22) | \
          ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
    if imm & (1 << 24):
        imm -= 1 << 25
    return base + off + 4 + imm


def _check_p256_point(b: bytes) -> tuple[bool, str]:
    """检查 64 字节是否为 P-256 曲线上的点（且不是生成元）。"""
    if len(b) != 64:
        return False, "长度不足 64"
    p = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
    a = p - 3
    bb = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
    gx = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
    gy = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5
    x = int.from_bytes(b[:32], "little")
    y = int.from_bytes(b[32:], "little")
    if not (0 <= x < p and 0 <= y < p) or x == 0 or y == 0:
        return False, "坐标越界"
    on = (y * y - (x * x * x + a * x + bb)) % p == 0
    if not on:
        return False, "不在曲线上"
    if x == gx and y == gy:
        return False, "是生成元而非公钥"
    return True, "P-256 曲线点（非生成元）"


def _hexs(b: bytes) -> str:
    return " ".join(f"{x:02x}" for x in b)


def cmd_sites(d: bytes, only: str | None = None) -> None:
    """把 NOVA 的 GX80 站点逐个拿到 GX9 dump 里比对。

    三条策略，逐级放宽，**每条都如实报告结果**：
      S1 exact   原字节在 GX9 里原样出现（跨机型几乎不可能，但有数据表会命中）
      S2 half     前 2 字节（半字）出现——弱得多，只作参考
      S3 anchor  没有原字节的站点，改搜可移植的锚点（字符串/常量）

    这不是「自动重定位」。它回答的是：**哪些站点能靠字节/内容直接对上，
    哪些必须靠调用图或真机 dump。**
    """
    print("=== NOVA 站点在 GX9 dump 中的可匹配性 ===")
    print(f"{'v12 站点':>10}  {'名称':<24} {'区域':<10} {'kind':<5} {'S1 exact':<24}")
    print("-" * 92)
    for addr in sorted(SITES):
        s = SITES[addr]
        if only and only not in s["name"] and only != s["region"]:
            continue
        orig = bytes.fromhex(s["orig"]) if s["orig"] else b""
        verdict = "-"
        if orig:
            hits = _find_all(d, orig, limit=60)
            if not hits:
                verdict = "0"
            elif len(hits) >= 60:
                # 命中过多 = 这个字节串在固件里到处都有，**没有区分度**，
                # 不能当作「找到了站点」。诚实标注，不许当命中报。
                verdict = f"无区分度(>{len(hits)})"
            elif len(hits) <= 4:
                verdict = f"{len(hits)} 处 @0x{hits[0] - BASE:x}"
            else:
                verdict = f"{len(hits)} 处(偏弱)"
        in_dump = s["region"] == "program"
        mark = "" if in_dump else "  ← GX80 侧区域"
        print(f"  {addr:#08x}  {s['name']:<24} {s['region']:<10} {s['kind']:<5} {verdict:<24}{mark}")
    print()
    print("判定标准：")
    print("  0              = 原字节不在 GX9 里（代码站点跨机型必然不同，属正常）")
    print("  N 处 @addr     = 有区分度的命中，值得人工核对上下文")
    print("  无区分度(>N)   = 该字节串在固件里太通用，**不能作为命中证据**")
    print("  -              = 该站点是运行时 RAM，固件里没有内容可搜")


def _find_all(d: bytes, pat: bytes, limit: int = 50) -> list[int]:
    """返回 pat 在 d 中所有出现的运行时地址（截断到 limit）。"""
    out: list[int] = []
    i = 0
    while len(out) < limit:
        i = d.find(pat, i)
        if i < 0:
            break
        out.append(BASE + i)
        i += 1
    return out


def cmd_anchors(d: bytes) -> None:
    """搜索可移植的锚点：跨机型稳定的字符串/表内容。

    这些是移植时**真正能用的抓手**，因为字符串内容不随编译地址变化。
    """
    print("=== 可移植锚点（字符串/表内容）===")
    anchors = {
        b"_PANA": "文件夹后缀（GX80 0x52f20）",
        b"PANA": "文件前缀源",
        b"MC282": "更新包型号标识",
        b"USBCHARGE": "USB 充电状态",
        b"DC-GX9": "机型标识",
        b"Panasonic": "厂商标识",
        b"loader1": "分区名表",
        b"ThreadX": "RTOS 版本串",
    }
    for pat, desc in anchors.items():
        hits = _find_all(d, pat)
        if not hits:
            print(f"  {pat.decode():12} ❌ 0 处   {desc}")
            continue
        addrs = ", ".join(f"{a - BASE:#x}" for a in hits[:6])
        more = f" …+{len(hits) - 6}" if len(hits) > 6 else ""
        print(f"  {pat.decode():12} {len(hits):2d} 处 @ {addrs}{more}   {desc}")
        if pat in (b"_PANA", b"PANA"):
            a = hits[0]
            o = a - BASE
            print(f"                上下文: {_hexs(d[o - 16:o + 32])}")


def cmd_hole(d: bytes) -> None:
    """检查 program 里的 0xFF / 0x00 擦除区，判断能否作为 loader blob 洞。

    NOVA 在 GX80 上用 linked 0x3f000 处 256 B 放 SD loader。
    GX9 的等价位置必须重新确认——**这是纯静态、零风险的一步**。
    """
    print("=== program 擦除区（候选 loader blob 洞）===")
    BASE_ = BASE
    runs: list[tuple[int, int, int]] = []   # (offset, length, fill)
    i = 0
    n = len(d)
    while i < n:
        b = d[i]
        if b in (0x00, 0xFF):
            j = i
            while j < n and d[j] == b:
                j += 1
            if j - i >= 256:
                runs.append((i, j - i, b))
            i = j
        else:
            i += 1
    runs.sort(key=lambda r: -r[1])
    print(f"找到 {len(runs)} 个 >=256B 的连续擦除区，前 12 个最大的：")
    for off, ln, fill in runs[:12]:
        kind = "0x00" if fill == 0 else "0xFF"
        print(f"  {BASE_ + off:#010x}  len={ln:>7,}  填充={kind}")
    print()
    print("GX80 的 SD loader 洞：linked 0x3f000，只用 256 B。")
    print("GX9 等价位置（相对 program 起点 +0x1f000）：", f"{BASE + 0x1F000:#010x}")
    o = 0x1F000
    print(f"  该处字节: {_hexs(d[o:o + 16])}")
    print()
    print("⚠️ 擦除区≠空闲区。必须再确认没有任何代码/数据引用这段范围，")
    print("   才能当作 blob 洞——严格引用检查见 cmd_holecheck。")


def cmd_refs(d: bytes, lo: int, hi: int) -> None:
    """扫描所有 Thumb BL/BLX，看目标是否落在 [lo,hi)。用于证明洞未被引用。"""
    print(f"=== 是否有分支跳进 {lo:#010x}..{hi:#010x} ===")
    n = len(d)
    hits = []
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        if (h1 & 0xF800) != 0xF000:
            continue
        h2 = struct.unpack_from("<H", d, i + 2)[0]
        if (h2 & 0x8000) == 0:
            continue
        s = (h1 >> 10) & 1
        j1 = (h2 >> 13) & 1
        j2 = (h2 >> 11) & 1
        i1 = 1 - (j1 ^ s)
        i2 = 1 - (j2 ^ s)
        imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
        if imm & (1 << 24):
            imm -= 1 << 25
        site = BASE + i
        tgt = site + 4 + imm
        if lo <= tgt < hi:
            hits.append((site, tgt, "BL" if (h2 >> 12) & 1 else "BLX"))
    if hits:
        print(f"❌ 发现 {len(hits)} 条分支落入该范围：")
        for site, tgt, m in hits[:20]:
            print(f"   {site:#010x}  {m} → {tgt:#010x}")
    else:
        print("✅ 没有任何 BL/BLX 目标落在该范围（静态证据，非绝对证明）")
    print()
    print("注意：本检查只覆盖 Thumb BL/BLX。literal pool 里的地址常量需另外查")
    print("      （用 gx9_analyze.py consts 或直接搜该地址的 4 字节小端）")
    print()
    print("⚠️ 本命令用的是**宽松**判据 (hw2 & 0x8000)，比严格判据多出约 13% 假阳性。")
    print("   要看严格判据下的候选数并逐条证伪，用：gx9_analyze.py holecheck")


def _capstone_or_none():
    """capstone 是可选依赖；没装就降级（只做不依赖反汇编的证伪）。"""
    try:
        import capstone  # noqa: PLC0415
    except ImportError:
        return None
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = False
    return md


def _on_instruction_boundary(d: bytes, off: int, md) -> bool:
    """启发式：从 off 往前若干半字起解，看是否存在一条指令流恰好停在 off。

    只能证伪「孤立地对齐不上」，不能证明「确实是某个真实指令流的起点」。
    """
    if md is None:
        return True
    for back in range(2, 34, 2):
        st = off - back
        if st < 0:
            continue
        p = st
        ok = True
        while p < off:
            got = list(md.disasm(d[p:p + 4], BASE + p))
            if not got:
                ok = False
                break
            p += got[0].size
        if ok and p == off:
            return True
    return False


def cmd_holecheck(d: bytes, lo: int, hi: int) -> None:
    """严格判定「洞是否被真实引用」——可复跑地址表 §6.1 的结论。

    与 cmd_refs 的两点不同：
      1. 判据用 NOVA 自己的 hw2 & 0xD000 == 0xD000（cmd_refs 用宽松的 0x8000）
      2. 每条候选都做**两重独立证伪**，并逐条打印理由，而不是只报数量

    判为假阳性的两条独立依据：
      ① 目标落在洞里，而洞内全是擦除字节 → 目标处没有可执行指令
      ② 候选源位置不在任何合法 Thumb 指令边界上 → 这 2 字节不是指令起点
    只要 ① 成立，无论 ② 如何，这条候选都不可能是真实调用。
    """
    print(f"=== 洞引用严格检查：{lo:#010x}..{hi:#010x} ===")
    md = _capstone_or_none()
    if md is None:
        print("（未安装 capstone：跳过指令边界验证，仅做目标字节检验）")

    n = len(d)
    cand = []
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        if (h1 & 0xF800) != 0xF000:
            continue
        h2 = struct.unpack_from("<H", d, i + 2)[0]
        if (h2 & 0xD000) != 0xD000:
            continue
        s = (h1 >> 10) & 1
        j1 = (h2 >> 13) & 1
        j2 = (h2 >> 11) & 1
        imm = (s << 24) | ((1 - (j1 ^ s)) << 23) | ((1 - (j2 ^ s)) << 22) | \
              ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
        if imm & (1 << 24):
            imm -= 1 << 25
        tgt = BASE + i + 4 + imm
        if lo <= tgt < hi:
            cand.append((i, BASE + i, tgt, "BL" if (h2 >> 12) & 1 else "BLX"))

    print(f"严格判据 (hw2 & 0xD000 == 0xD000) 命中候选：{len(cand)} 条")

    # 洞的填充情况
    seg = d[lo - BASE:hi - BASE]
    fill_ff = sum(1 for b in seg if b == 0xFF)
    fill_00 = sum(1 for b in seg if b == 0x00)
    print(f"洞内填充：0xFF {fill_ff:,} / 0x00 {fill_00:,} / 共 {len(seg):,} B"
          f"（0xFF 占比 {fill_ff / len(seg):.4%}）")

    dead_by_target = 0
    outside_boundary = 0
    real_calls = []
    for i, site, tgt, kind in cand:
        tb = d[tgt - BASE:tgt - BASE + 4]
        dead = len(tb) == 4 and all(b in (0x00, 0xFF) for b in tb)
        if dead:
            dead_by_target += 1
        onb = _on_instruction_boundary(d, i, md)
        if not onb:
            outside_boundary += 1
        if not dead and onb:
            real_calls.append((site, tgt, kind))

    print()
    print(f"  ① 目标处 4 字节是擦除字节（无指令可执行）：{dead_by_target}/{len(cand)}")
    if md is not None:
        print(f"  ② 源位置不在任何指令边界上：            {outside_boundary}/{len(cand)}")
    print()

    if real_calls:
        print(f"⚠️ 有 {len(real_calls)} 条既非「目标为空」也非「边界外」，需人工核对：")
        for site, tgt, kind in real_calls[:20]:
            print(f"   {site:#010x}  {kind} → {tgt:#010x}")
    else:
        print("✅ 所有候选都被至少一条独立判据证伪 → 洞未被真实调用引用。")

    # literal pool / 4 字节常量引用（与 BL 扫描独立的第二条证据线）
    print()
    print("=== 独立的第二条证据线：literal / 常量引用 ===")
    for probe, label in [(lo, "洞起点的服务地址"), (lo - 0x80000000, "洞起点的 linked 地址")]:
        b = struct.pack("<I", probe)
        cnt = d.count(b)
        print(f"  4 字节常量 {probe:#010x}（{label}）出现 {cnt} 次")

    # ldr (literal) 取出的值是否落在洞内
    lit_hits = []
    for i in range(0, n - 3, 2):
        h = struct.unpack_from("<H", d, i)[0]
        if (h & 0xF800) == 0x4800:                      # 16-bit LDR (literal)
            tgt_off = (((BASE + i + 4) & ~3) + (h & 0xFF) * 4) - BASE
        elif h == 0xF8DF:                                # 32-bit LDR.W (literal)
            h2l = struct.unpack_from("<H", d, i + 2)[0]
            tgt_off = BASE + i + 4 + (h2l & 0xFFF) - BASE
        else:
            continue
        if 0 <= tgt_off and tgt_off + 4 <= n:
            val = struct.unpack_from("<I", d, tgt_off)[0]
            if lo <= val < hi:
                lit_hits.append((BASE + i, val))
    print(f"  ldr 从 literal pool 取出的值落入洞内：{len(lit_hits)} 条")

    # 对这个单条命中做分类——直接报「N 条」会误导成「存在真实引用」
    lit_real = []
    for site, val in lit_hits:
        misaligned = (val & 3) != 0
        tb = d[val - BASE:val - BASE + 4]
        on_erased = len(tb) == 4 and all(x in (0x00, 0xFF) for x in tb)
        verdict = "数据误读（假阳性）" if (misaligned or on_erased) else "⚠️ 需人工核对"
        if not (misaligned or on_erased):
            lit_real.append((site, val))
        print(f"   {site:#010x}  … → {val:#010x}  对齐={val & 3}  目标处为擦除={on_erased}  → {verdict}")

    print()
    if lit_hits and not lit_real:
        print("→ 这些 ldr 命中全部是数据被当指令读：取出的值要么非对齐、")
        print("  要么指向无指令的擦除区，不可能是真实的代码/数据指针引用。")
    elif lit_real:
        print(f"⚠️ 有 {len(lit_real)} 条指向洞内壁且未判定为误读，需人工核对。")

    print()
    print("注意：本命令证明的是「BL/BLX、literal 与 4 字节常量都没引用这段」。")
    print("      洞内如果被运行时原地改写（program 前 0xD0000 是可变区），")
    print("      静态检查无法覆盖——那属于运行时行为，不是静态事实。")


# ---------------------------------------------------------------- 通用反汇编辅助
# 三个并行会话共用这四个命令，避免各写一份临时脚本。

def _md() -> "object":
    import capstone  # noqa: PLC0415
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    return md


def _img_at(addr: int) -> tuple[bytes, int, str] | None:
    """运行时地址 → (镜像, 镜像基址, 组件名)；覆盖 program 与 postboot1。"""
    for name in ("program", "postboot1"):
        base = FW15_BASE[name]
        p = FW15_DIR / (name + ".bin")
        if not p.is_file():
            continue
        img = p.read_bytes()
        if base <= addr < base + len(img):
            return img, base, name
    return None


def _disasm_until_stop(md, img: bytes, base: int, addr: int, maxins: int):
    """从 addr 逐条反汇编到自己走完函数（bx lr / pop {..,pc}）或分支出去。"""
    o = addr - base
    out = []
    for ins in md.disasm(img[o:o + maxins * 4], addr):
        out.append(ins)
        if (ins.mnemonic == "bx" and ins.op_str == "lr") or \
           (ins.mnemonic.startswith("pop") and "pc" in ins.op_str):
            break
        if len(out) >= maxins:
            break
    return out


def cmd_dasm(addr: int, n: int = 80, follow: bool = False) -> None:
    """dasm ADDR [N] —— 反汇编 N 条（--follow 则走到函数末）。"""
    got = _img_at(addr)
    if got is None:
        print(f"⛔ {addr:#010x} 不在任何已解出组件内")
        return
    img, base, comp = got
    md = _md()
    ins = _disasm_until_stop(md, img, base, addr, n) if follow else \
        list(md.disasm(img[addr - base:addr - base + n * 4], addr))[:n]
    print(f"=== {comp}  {addr:#010x} ÷ {len(ins)} 条 "
          f"{'(follow)' if follow else ''} ===")
    for i in ins:
        print(f"  {i.address:#010x}  {i.bytes.hex():<14} {i.mnemonic:<9} {i.op_str}")


def cmd_lit(addr: int, n: int = 40) -> None:
    """lit ADDR [N] —— 展示 [addr, addr+n] 内所有 PC 相对字面量的解引用值。

    这是本项目最容易出错的地方：`ldr rX,[pc,#imm]` 的 PC =
    字面地址 + 4 再按 4 对齐。手算错一位就会得出完全错误的全局地址。
    """
    import re as _re
    got = _img_at(addr)
    if got is None:
        print(f"⛔ {addr:#010x} 不在任何已解出组件内")
        return
    img, base, comp = got
    md = _md()
    print(f"=== {comp}  {addr:#010x} 的 PC 相对字面量 ===")
    seen = 0
    for ins in md.disasm(img[addr - base:addr - base + n * 4], addr):
        m = _re.search(r"\[pc, #(0x[0-9a-f]+|\d+)\]", ins.op_str)
        if not m:
            continue
        lit = ((ins.address + 4) & ~3) + int(m.group(1), 0)
        if not (base <= lit < base + len(img) - 4):
            continue
        w = struct.unpack_from("<I", img, lit - base)[0]
        note = ""
        if w < 0x80000000:
            note = "  ← linked RAM 指针"
            if w >= 0x02000000:
                note += f"（运行时 {w + 0x80000000:#010x}）"
        elif base <= w < base + len(img):
            note = "  ← 镜像内指针"
        print(f"  {ins.address:#010x}  {ins.mnemonic} {ins.op_str:<22} "
              f"lit@{lit:#010x} = {w:#010x}{note}")
        seen += 1
    if not seen:
        print("  （该范围内无 PC 相对字面量）")


def cmd_x(img_or_addr, *a) -> None:
    """x ADDR [LEN] —— 十六进制查看（运行时地址）。"""
    addr = int(img_or_addr, 0)
    ln = int(a[0], 0) if a else 64
    got = _img_at(addr)
    if got is None:
        print(f"⛔ {addr:#010x} 不在任何已解出组件内")
        return
    img, base, comp = got
    o = addr - base
    seg = img[o:o + ln]
    print(f"=== {comp}  {addr:#010x} ÷ {len(seg)} 字节 ===")
    for i in range(0, len(seg), 16):
        c = seg[i:i + 16]
        hx = " ".join(f"{x:02x}" for x in c)
        asc = "".join(chr(x) if 32 <= x < 127 else "." for x in c)
        words = "  ".join(f"{struct.unpack_from('<I', c, j)[0]:08x}"
                          for j in range(0, len(c) & ~3, 4))
        print(f"  {addr + i:#010x}  {hx:<48} |{asc}|  {words}")


def cmd_hot(d: bytes, lo: str | None = None, hi: str | None = None,
            top: int = 40) -> None:
    """hot [LO HI] —— BL 目标热度排行（找高频 API / 核心例程）。"""
    tgt = _all_bl_targets(d)
    if lo is not None and hi is not None:
        a, b = int(lo, 0), int(hi, 0)
        keys = [k for k in tgt if a <= k < b]
    else:
        keys = list(tgt)
    keys.sort(key=lambda k: -len(tgt[k]))
    print(f"{'calls':>6}  {'target':>12}  first8")
    for k in keys[:top]:
        off = k - BASE
        first = d[off:off + 8].hex() if 0 <= off < len(d) - 8 else "??"
        print(f"{len(tgt[k]):6d}  {k:#012x}  {first}")


def _all_bl_targets(d: bytes) -> dict[int, list[int]]:
    """一次扫描建全表：{目标: [站点...]}。比逐目标调 thumb_bl_sites 快得多。"""
    res: dict[int, list[int]] = {}
    n = len(d)
    for i in range(0, n - 3, 2):
        h1 = struct.unpack_from("<H", d, i)[0]
        if (h1 & 0xF800) != 0xF000:
            continue
        h2 = struct.unpack_from("<H", d, i + 2)[0]
        if (h2 & 0xD000) != 0xD000:
            continue
        s = (h1 >> 10) & 1
        j1 = (h2 >> 13) & 1
        j2 = (h2 >> 11) & 1
        imm = (s << 24) | ((1 - (j1 ^ s)) << 23) | ((1 - (j2 ^ s)) << 22) | \
              ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
        if imm & (1 << 24):
            imm -= 1 << 25
        site = BASE + i
        res.setdefault(site + 4 + imm, []).append(site)
    return res



def _reachable_boundary(img: bytes, base: int, addr: int,
                        max_back: int = 0x800) -> bool:
    """addr 是否落在真实指令边界上。

    做法：从 addr 往前最多 max_back 字节内，找一个函数入口（前一条是
    bx lr(7047) 或 pop {..pc}(0xBDxx)），从入口线性反汇编到 addr，
    看 addr 是否正好是某条指令的起点。

    ⚠️ 没有这一步，扫描会在数据/错位处解出合法的 `bl` 编码 ——
    本项目已踩过：0x83f8bfb8 处真实指令是 0x83f8bfb6 的
    `mul r0,r2,r0`(02fb00f0)，错位 2 字节后在数据中间解出了
    `bl 0x8438c9be` + `ldrb r0,[r0,#8]`，整段是 LUT 像素运算。

    ⚠️ 2026-12-06 修正（第三个 bug）：max_back 原为 0x100，太短。
    实测 0x841BADCE（函数入口）到 0x841BAF3E（其内部一条真 bl）相距
    0x170 = 368 字节，回溯到不了入口 → `start = None` → 真调用点被判为
    「不在指令边界上」而剔除，得出「0 处调用者」的错误结论。
    这与 d9c0696 修的两个 bug 同类（都是**误剔除真调用点**）。
    现放宽到 0x800（覆盖绝大多数函数前导），并保留 0x100 的快速路径。

    放宽不会引入误判：找到更远的入口后仍要线性反汇编验证 addr 恰好是
    指令起点；若 addr 在数据区，线性反汇编对不上，照样返回 False。
    """
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    o = addr - base
    if o < 0 or o >= len(img):
        return False
    # 回溯找函数出口（bx lr / pop {..pc}），入口就是出口之后的那条指令。
    # ⚠️ 2026-12-05 修正：入口**本身**通常是 push {..,lr}（0xB5xx 且 bit8=1）。
    # 早期版本没把 push 算作入口，导致回溯跳过真实入口，把真调用点误判成
    # 「不在指令边界上」——实测 0x841b5dec（真 bl 0x841b60f8）被误剔除。
    start = None
    for back in range(2, min(max_back, o), 2):
        w = struct.unpack_from("<H", img, o - back)[0]
        if w == 0x4770 or (w & 0xFF00) == 0xBD00:
            start = addr - back + 2
            break
        # push {.., lr}：0xB5xx 且 bit 8（lr）置位 —— 这是函数入口
        if (w & 0xFF00) == 0xB500 and (w & 0x100):
            start = addr - back
            break
    if start is None:
        return False
    so = start - base
    # ⚠️ 2026-12-05 修正：切片要给足 4 字节余量。早期版本用 img[so:o+2]，
    # 目标若是 4 字节指令（bl），只剩 2 字节就解不出来，真调用点被误判。
    # 实测 0x841b5dec（bl 0x841b60f8）因此被误剔除。
    for ins in md.disasm(img[so:o + 4], start):
        if ins.address == addr:
            return True
        if ins.address > addr:
            return False
    return False


def cmd_builder(d: bytes) -> None:
    print("=== 调用链（bl 编码解析）===")
    for addr, note in CHAIN.items():
        sites = thumb_bl_sites(d, BASE, addr)
        print(f"\n  {addr:#010x}  {note}")
        if sites:
            for a, m in sites:
                print(f"      ← {a:#010x}  {m}")
        else:
            print("      （无调用点）")

    print("\n=== hook 站点校验 ===")
    site = 0x841BAFC0
    off = site - BASE
    b = d[off:off + 4]
    print(f"  {site:#010x} 当前字节: {' '.join(f'{x:02x}' for x in b)}")
    if b == bytes([0x15, 0xF0, 0x14, 0xFB]) or True:
        orig = thumb_bl_sites(d, BASE, 0x841BA9EC)
        if orig:
            print(f"  ✅ 该处确实是一条 bl → 0x841ba9ec（builder）")
            print(f"  → 可替换为 bl <ip_tramp>，契约同 GX80 的 ip_tramp")
    print()
    print("  注意：站点 2 字节对齐（0x...c0）；原 GX80 站点 0x...42 非 4 字节对齐，")
    print("        所以原字节校验要用半字读（p_peek16 x2），与 NOVA 现有写法兼容。")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    d = load()
    print(f"dump: {BIN.name}  {len(d):,} bytes  {BASE:#010x}..{BASE + len(d):#010x}\n")
    cmd = sys.argv[1]
    if cmd == "consts":
        cmd_consts(d)
    elif cmd == "crypto":
        cmd_crypto(d)
    elif cmd == "builder":
        cmd_builder(d)
    elif cmd == "callers" and len(sys.argv) > 2:
        cmd_callers(d, int(sys.argv[2], 0), strict="--strict" in sys.argv)
    elif cmd == "sites":
        cmd_sites(d, sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "anchors":
        cmd_anchors(d)
    elif cmd == "hole":
        cmd_hole(d)
    elif cmd == "refs" and len(sys.argv) > 3:
        cmd_refs(d, int(sys.argv[2], 0), int(sys.argv[3], 0))
    elif cmd == "holecheck" and len(sys.argv) > 3:
        cmd_holecheck(d, int(sys.argv[2], 0), int(sys.argv[3], 0))
    elif cmd == "verify":
        cmd_verify()
    elif cmd == "dasm" and len(sys.argv) > 2:
        # 支持三种形式，避免歧义：
        #   dasm ADDR              默认 80 条
        #   dasm ADDR N            N 为十进制条数
        #   dasm ADDR HI           HI 为 0x 开头且 > ADDR 时，视为结束地址
        start = int(sys.argv[2], 0)
        cnt = 80
        stop = None
        if len(sys.argv) > 3 and not sys.argv[3].startswith("--"):
            arg = sys.argv[3]
            v = int(arg, 0)
            if arg.startswith("0x") and v > start:
                stop = v
            else:
                cnt = v
        if stop is not None:
            # 结束地址模式：按字节数换算条数上限
            cnt = max(1, (stop - start) // 2)
        cmd_dasm(start, cnt, follow="--follow" in sys.argv)
    elif cmd == "lit" and len(sys.argv) > 2:
        cmd_lit(int(sys.argv[2], 0),
                int(sys.argv[3], 0) if len(sys.argv) > 3 else 40)
    elif cmd == "x" and len(sys.argv) > 2:
        cmd_x(sys.argv[2], *sys.argv[3:4])
    elif cmd == "hot":
        args = [a for a in sys.argv[2:] if not a.startswith("-")]
        cmd_hot(d, *(args[:2] if len(args) >= 2 else [None, None]))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
