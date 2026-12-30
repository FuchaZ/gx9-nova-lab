# 固件挂载点总表（2026-12-15）

> 目的：把“payload 能挂在哪里、每个挂点怎么验证、搬到新址后 BL 够不够得着”放在一张表里，
> 作为自搬运搬迁的施工图。**每条都标证据等级**（A = 逐字节/真机；B = 结构吻合；C = 推断）。
>
> 现行入口：[`../open-issues.md`](../open-issues.md) · [`o18-payload-region.md`](../../archive/docs/analysis/navv-legacy/o18-payload-region.md)。
> 地址常量的事实源仍是 `archive/legacy/port/gx9/navv4/sites.h` 与各模块头文件；本文只汇总与搬迁相关的部分。

## 1. 内存布局（含 2026-12-15 修正）

| 区 | linked 地址 | 运行地址 | 大小 | 状态 | 证据 |
|---|---|---:|---:|---|---|
| `program` | `0x03E80000` | `0x83E80000` | 9,895,936 B | 固件代码/数据 | A（官方明文） |
| **payload 当前落点** | `0x00A13000` | `0x80A13000` | 1 MiB 读入 | **Wi-Fi 后不可执行（O18）** | A |
| NF 尾区（小洞） | `0x04758000` | `0x84758000` | **98,304 B（96 KiB）** | 全 FF、静态零引用；Wi-Fi 下已验证（stub/relay） | A（service+真机） |
| **program 尾 FF 区（原“插件预留区”）** | `0x04770000` | `0x84770000` | **524,288 B（512 KiB）** | 全 FF + 静态零引用；“会被 `a:\GX9.PLG` 覆盖”非官方行为（原型/上游 loader 的说法）——**条件可用（C）** | A（FF/引用）/ C（运行期） |
| `postboot1` | `0x047F0000` | `0x847F0000` | 4,456,448 B | 显示/EGL/VG/FDL 都在这 | A（dump 尾部逐字节相同） |
| `postboot2` | `0x04C30000`（推算） | `0x84C30000` | 7,602,176 B | **无证据** | C |

### 1.1 修正：`0x04758000..0x047E0000` 不是 557 KB 可用窗口

O18 报告与 roadmap 早先写的“尾部窗口 0x04758000..0x047E0000 = 557,056 B”把
**插件预留区 0x04770000..0x047F0000** 算进去了：

- `0x84758000..0x84770000` = **98,304 B**，是真正“既全 FF、又静态零引用、又不在插件区”的洞；
- `0x84770000..0x847F0000` = 512 KiB，曾被称作**固件 loader 的插件预留区**——该说法源自本项目原型
  loader（`archive/analysis/analysis-native-loader.md` §3：`a:\GX9.PLG` → `0x84770000`）与上游注入式
  loader，**不是官方固件行为**：2026-12-15 并行分析在官方 `program`/`postboot1` 明文里没有
  `GX9.PLG` / `.PLG` 字符串，也没有指向 `0x84770000` 的真实引用（C 级：无 P 模式/Wi-Fi 后证据）；
- `0x847E0000` 是 novax9 自己放的 352 B loader，**不是边界**。

因此“把整个 payload 搬到 0x04758000”在 96 KiB 内**放不下**（当前 image 260,940 B + `.bss`
458,564 B = 719,504 B）。搬迁要么改用插件区 512 KiB（接受“卡上不能有 GX9.PLG”的约束），
要么另找更大的运行时洞。两条路都需要新的真机证据。

## 2. 挂载点总表

### 2.1 显示 / 合成

| ID | 站点 | 原始字 | 模块 | 触发上下文 | 等级 |
|---|---|---|---|---|---|
| swap funnel | `0x0480A442` | `0xB5704A40` | `stub.S` / `hook_swap` | `eglSwapBuffers` 漏斗入口 | A |
| present A | `0x047F3314` | `0xFF79F000` | `stubp.S` / `fhook` | `bl 0x047F420A`（present 前） | A |
| present B | `0x047F3454` | `0xFED9F000` | `stubp.S` / `fhook` | 同上，第二站点 | A |
| OSD applier | `0x0407F9AA` | `0xB0CEB510` | `osd_off.c` | 可见性 applier（OSDOFF） | A |
| UI recv site | `0x03F6D5B4` | `0xFC2FF2AD` | `native_gx9.c` | UI 任务 `msg_recv`（UIHOOK） | A |
| plane table | `0x05F8D890` | — | `navanav.c` | 读 plane 槽（只读） | A |
| screen record | `0x07F98248` | — | `navanav.c` | 读 LCD 屏幕记录（只读） | A |

### 2.2 输入

| ID | 站点 | 原始字 | 模块 | 触发上下文 | 等级 |
|---|---|---|---|---|---|
| key scan | `0x041B5C12` | `0xFE48F7FF` | `keyhook.c` / `canary.c` | `bl 0x041B58A6`（唯一调用点，每 tick ~5 次） | A |
| key publisher | `0x041B4EE4` | `0xB085B530` | `keyswallow.c` | 按键记录发布（SWALLOW/KEYFILTER） | A |
| record writer | `0x041B4F6C` | `0x41F0E92D` | `keyfilter.c` | 记录写入入口 | A |
| touch ctor | `0x041F8A8A` | `0x4FF7E92D` | `keyswallow.c` | 触摸事件构造（只读探针） | A |

### 2.3 LUT / 图像

| ID | 站点 | 原始字 | 模块 | 触发上下文 | 等级 |
|---|---|---|---|---|---|
| LUT apply call | `0x0403F31E` | `0xFB37F7FF` | `lut_hook.c` | `bl 0x0403E990`（apply 前） | A |
| LUT apply body | `0x0403E990` | — | `lut_hook.c` | 固件 LUT apply | A |
| IP builder | `0x041BAFC0` | — | `lut3d_exp` | IP builder（非每帧） | A |
| kind0 table | `0x0738D028` | — | `nav_lut_*.c` | 8 槽 LUT 图像 | A |
| kind1 table | `0x0739D888` | — | `nav_lut_*.c` | 164 槽 LUT 图像 | A |

### 2.4 loader / boot

| ID | 站点 | 原始字 | 模块 | 触发上下文 | 等级 |
|---|---|---|---|---|---|
| loader hook | `0x0407D030` | `0xFFE6F621`（钩子）/ `0xFC5DF7FF`（原厂） | `loader_gx9.S` | 媒体写事件（type 0/2）→ `bl 0x03E9F000` | A |
| loader stub | `0x03E9F000` | — | `loader_gx9.S` | 读卡 1 MiB → `0x00A13000` → 跳 `+8` | A |
| loader status | `0x03E9F100` | — | `loader_gx9.S` | `{open_rc, bytes_read, ret, tries, user[4]}` | A |
| fd/stub 洞 | `0x03E9F098` | — | `stub.S` | 104 B 交换跳板 | A |
| present stub 洞 | `0x03E9F0E4` | — | `stubp.S` / `keyfilter.c` | 28 B；**与 KEYFILTER thunk 重叠（B7）** | A |

### 2.5 尾部 relay 槽（96 KiB 区）

| 槽 | 用途 | 模块 | 状态 |
|---|---|---|---|
| `0x04758000` | LUT/图像 relay | `nav_lut_img.c` | A |
| `0x04758010` | LUT apply relay | `nav_lut_*.c` | A |
| `0x04758020` | UI relay | `native_gx9.c` | A |
| `0x04758030` | key relay（12 B） | `keyhook.c` | A |
| `0x04758040` | canary stub（116 B） | `canary.c` | A（离线） |
| `0x047580C0` | canary 记录 | `canary.c` | A（离线） |

## 3. 搬到新址后 BL 够不够得着

Thumb-2 `BL` 范围 ±16 MiB。以插件区 `0x04770000` 为 VMA 估算：

| 站点 | 距离 | 结论 |
|---|---:|---|
| `0x041B5C12`（key scan） | ≈ 6.0 MiB | 可直接 BL，relay 可去 |
| `0x041B4F6C`（record writer） | ≈ 6.0 MiB | 可直接 BL |
| `0x041B4EE4`（publisher） | ≈ 6.0 MiB | 可直接 BL |
| `0x041F8A8A`（touch） | ≈ 5.8 MiB | 可直接 BL |
| `0x0403F31E`（LUT apply） | ≈ 7.3 MiB | 可直接 BL |
| `0x0407D030`（loader） | ≈ 6.9 MiB | 可直接 BL |
| `0x0480A442`（funnel） | ≈ 0.6 MiB | 可直接 BL |
| `0x047F3314/3454`（present） | ≈ 0.8 MiB | 可直接 BL |

结论：搬到插件区后，**所有 relay 都可以去掉**；`stub.S`/`stubp.S` 仍可保留（它们解决的是
“站点只有 2/4 B、需要位移 + 失败关闭”的问题，不是距离问题）。

## 4. 下一步的硬约束

1. **96 KiB 洞只能放 stub/relay**，放不下整个 payload（719,504 B）。
2. **512 KiB 窗口 + 压缩已实施（navv32）**：`band_buf` 48→16 行（-110,592）、`s_s5l_body`
   33³ 整表→流式（-146,304）；image+bss = 463,204 B，`_end=0x047E10C8`，余 **61,240 B**
   （见 [`self-relocation.md`](../../archive/docs/analysis/navv-legacy/self-relocation.md)）。
3. **“会被 `a:\GX9.PLG` 覆盖”不是官方行为**（见 §1.1），判定为条件可用（C 级）；卡上不要放
   第三方 `.PLG` / 注入 loader，仍建议用一次 canary 式飞行升 A。
4. **新区在 Wi-Fi 后的稳定性仍没有真机证据**：`0x04758040` 只证明 96 KiB 区内的 stub 稳定，
   不能外推到 `0x04770000`。
5. 搬迁的验收必须包含一次真机：Wi-Fi 连接后不重启，且长按 AF/AE 仍能唤起菜单/浮窗。

> 本文只做汇总与边界修正，不含未验证的结论。搬迁代码可以离线写，但“新区在 Wi-Fi 后
> 可用”必须再由本仓库门禁 + 真机复验。
