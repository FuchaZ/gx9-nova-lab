# 自搬运（self-relocation）：把 payload 从 `0x00A13000` 搬到运行时安全区

> 状态：**已实现并真机部分验证（navv32/33，2026-12-15）**：无 LUT 文件时真机通过；
> 加 LUT 文件后开机重启（未解，见 [`lut-boot-reboot-2026-12-15.md`](lut-boot-reboot-2026-12-15.md)）。
> navv33 = navv32 + `entry` 栈帧 176→160 B（canary 局部变量改为 `init_mem()` 后直接写 `st.cn_*`）。
>
> 边界事实源：[`firmware-hooks.md`](../../../../docs/analysis/firmware-hooks.md) §1 · 洞枚举：[`ram-holes-2026-12-15.md`](../../../../docs/analysis/ram-holes-2026-12-15.md)。
> 问题：`O18`。

## 0. 为什么不是“改 loader 重刷”

用户约束：**只刷一次基座，之后全部从 SD 卡更新**。所以 loader 的
`PAYLOAD_BASE=0x00A13000`、读取上限 1 MiB、跳 `+8` 全部保持不动；payload 自己在
Wi-Fi 启动前把自己拷到新地址。唯一需要改的是镜像内部的链接布局与一段 boot 段。

## 1. 机制：LMA / VMA 分离（已实现）

```text
卡上 GX9LDR.BIN（loader 读到 0x00A13000，LMA 不变）
├─ .hdr      LMA 0x00A13000  VMA 0x00A13000   GXLD + size（LMA extent，loader 只认这里）
├─ .boot     LMA 0x00A13008  VMA 0x00A13008   boot.S 110 B，在旧区执行（Wi-Fi 前，安全）
└─ body      LMA 0x00A1307C  VMA 0x04770000   .text/.rodata/.data/.bss
```

boot 段（`port/gx9/navv4/boot.S`，110 B）做四件事，然后跳 body：

1. 保存 `r0`（`loader_status`，entry 的入参）到 r7；
2. `memcpy(body LMA → body VMA, __body_len=260,952)`（按 `__body_len` 截断，不拷尾部 padding）；
3. 清 `.bss`（VMA 区，4 B/次）；`dcache_clean(VMA, len)` + `icache_invalidate_all()`
   （固件 `0x0432688C` / `0x043269A0`，ARM 模式）；
4. 恢复 `r0`，`orr r3,#1` 强制 Thumb 位后 `bx entry`（VMA `0x04770000`）。

boot 段只引用 LMA/VMA 常量（链接脚本 `.word`），不访问任何 body 符号；旧区
（`0x00A13000..`）保留为 loader 读缓冲，不再执行。

### 1.1 为什么 boot 段必须在旧区执行

loader 跳的是 `base+8`（`0x00A13008`）。如果 `.boot` 链接到目标 VMA，loader 会跳到旧区里
一段“以为自己在目标区”的代码——PC 相对指令还能跑，但任何绝对 literal 都会指向目标区
（尚未搬运）。所以 boot 段的 VMA = LMA = 旧区，body 才改 VMA。

### 1.2 size word 与 trailer

- `.hdr` 第二字仍是 **LMA extent**（loader 用它做 `dcache_clean(base,len)`）；
- 40 B `GX9S` trailer 仍在 LMA 区镜像末尾，entry 自校验逻辑不变；
- boot 段搬的是 body 的 **LMA 内容**（含 `.data` 初始值）。

## 2. 目标 VMA（已选 `0x04770000`）

| 候选 | 大小 | 证据 | 结论 |
|---|---:|---|---|
| `0x04758000..0x04770000` | 96 KiB | 全 FF + 零引用 + Wi-Fi 下 stub/relay 稳定（A） | 放不下整 payload；只适合 stub |
| **`0x04770000..0x047F0000`** | **512 KiB** | 全 FF（service 读）+ 静态零引用（A）；非官方插件语义（见下） | **已选**（实压后余 61,240 B） |
| `0x04760000..0x047F0000` | 576 KiB | 64 KiB 对齐子区，同上 | 备选（宽 64 KiB） |
| program/postboot1 内其他洞 | — | 无第二个 ≥512 KiB 独立空白区；postboot1 尾最大 429.7 KiB | 不用 |
| `0x00A13000` 洞内换偏移 | 2.4 MB | 同一 UPD 空洞；Wi-Fi 后整段失效（A） | 不可用 |

**关于“插件区会被 GX9.PLG 覆盖”**（2026-12-15 并行分析核实）：官方 `program`/`postboot1`
明文里没有 `GX9.PLG` / `.PLG` 字符串，也没有指向 `0x84770000` 的真实引用；该说法源自本项目
早期原型 loader（`archive/analysis/analysis-native-loader.md`）与上游注入式 loader。
判定：**条件可用**——没有 P 模式 / Wi-Fi 后的直接证据（C 级），所以需要一次目标区 canary
（建议把 `CANARY=1` 的思路扩到 `0x04770000` 首/中/尾）才能升 A。卡上不要放第三方 `.PLG`。

### 2.1 压缩账（实际）

当前 image 261,372 B + `.bss` 201,832 B = **463,204 B**；`_end = 0x047E10C8`，距
`0x047F0000` 余 **61,240 B**。

| 项 | 原 | 现 | 省 |
|---|---:|---:|---:|
| `band_buf`（`BAND_H` 48→16，`BANDS` 10→30） | 165,888 | 55,296 | 110,592 |
| `s_s5l_body`（33³ 整表缓冲 → 流式 132 B 行 + 256 B 块） | 146,692 | 388 | 146,304 |
| **合计** | | | **256,896** |

- `test_nav_lut_s5l.c` 的 “33^3 S5L parses” 仍过（流式两遍：CRC 分块 + 逐行提取 9³ 网格）。
- 没有动 `langbuf`。没有用 17³-only 的退化方案。

## 3. relay 去留（本次未动，后续可去）

一切站点到 VMA 都 <16 MiB（`firmware-hooks.md` §3），`keyhook`/`keyfilter`/`LUT`/`UI` 的
12 B relay 都可以改成直接 BL；`stub.S`/`stubp.S` 保留（它们解决 2/4 B 位移 + 失败关闭）。
B7（`FHOOK` 与 `KEYFILTER` 共用 `0x03E9F0E4`）可在后续重新分配槽位时顺带解除。

## 4. 实现清单（已落盘）

1. `port/gx9/nova_payload_gx9.ld`：LMA/VMA 分离；`.boot` 段；`__body_lma/__body_vma/__body_len/
   __bss_start/__bss_end/__entry_vma` 符号；ASSERT `_end <= 0x047F0000`。
2. `port/gx9/navv4/boot.S`：110 B（`push.w {r4-r8,lr}`、保存 r0、拷贝循环、清 bss、两个 cache
   调用、恢复 r0、`bx entry|1`）。
3. 构建：`build_navv4_local.sh` 汇编 `boot.S` 并链接 `boot.o`（两处 link 都加）。
4. 门禁 `check_navv4.py`：`LMA_BASE=0x00A13000` / `VMA_BASE=0x04770000`；`ELF entry == VMA+1`、
   `entry == VMA`、`size word == LMA extent`、phdr 两个 LMA≠VMA LOAD 段（text/data，boot 是
   LMA==VMA）、VMA 符号在 raw 里的偏移带 `__body_lma-LMA_BASE`、`band_buf` 55,296 B、
   entry 唯一性排除 `__` 链接符号；`v4-edits.patch` hunk pin 44。
5. Unicorn 测试适配（不改保护库 `novahold`/`novanav`）：新增 `port/gx9/navv4/test_navv4_reloc.py`
   shim——拆 `FW_MAP` code hook 排除 VMA（否则逐指令 Python 回调极慢）、`RelocMachine` 预拷
   body（截断到 `__body_len`）并重拍 `snap_fw`、`entry()` 直跳 VMA、为 ARM cache stub 预置
   `bx lr` 兜底；11 个 unicorn 测试 import 它。
6. `navanav.c`：`BAND_H 48→16`（`BANDS` 30）；`nav_lut_s5l.c`：流式（`s_s5l_row`/`s_s5l_blk`）。
7. 卡包：`out/card-reloc-20261215/`（镜像 `3f31938d…` + navv29 CFG + 语言包 + README）。

## 5. 验收

| # | 判据 | 状态 |
|---|---|---|
| 1 | 离线：完整构建 EXIT=0，门禁 570/0、pages 198/0、navv5 114/0、edit 19/0 等全绿 | ✅ |
| 2a | 真机（**无 LUT 文件**，navv32）：开机正常、浮窗可唤（`frames=29 fframes=28`）、keyhook `kh_n=1064` | ✅ 2026-12-15 |
| 2b | 真机（**有 LUT 文件**）：开机未按键即重启（navv32、navv33 均如此；`LUTAPPLY=0` 也如此） | ❌ 未解（O19） |
| 3 | 回滚：换回旧 `GX9LDR.BIN` 即可，固件/loader 不动 | ✅（结构保证） |

> 2b：`out/hwlogs/20261215-lut-reboot/`；navv29 + 同一套卡文件正常（`frames=156 apcalls=689`）。
> 真机证据见 `out/hwlogs/20261215-navv32-flight/`。
