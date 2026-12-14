# GX9 · NOVA 移植交接文档

> **归档说明**：本文是 2026-12-06 ～ 12-08 的交接原文，保留作为历史参考。
> 现行状态与接手入口见 [`../docs/status/GX9-交接文档-当前状态.md`](docs/status/GX9-交接文档-当前状态.md)。


> 2026-12-05 · **给接手工作的会话**。读完这一份就能开工，不用重扫全部历史。
> 详细技术数据在 [`GX9-地址表-v0.md`](../docs/analysis/addresses.md)，总体判断在 [`GX9-总纲.md`](docs/analysis/GX9-总纲.md)，
> 文档地图与状态见 [`docs/INDEX.md`](../docs/README.md)。

---

## ✅ 2026-12-11 傍晚当前状态（先读）

- **相机 = 开发基线**：flash 为 `GX9_minimal_v154_signed`（`0x0154`，`669ca9d4…`）：
  `0x8407D030 = 21f6e6ff`（卡钩子）+ `0x03E9F000` 152 B stub；`0x8407CF9A` / `0x84758000` /
  `0x83F79020` 均官方；公钥块官方。service mode 只读 8/8 通过。
- **卡 = `88bac8f7…` + w300 中文**（`out/card-n12-lut-cjk-2026-12-11/`）：N12 键钩子 +
  LUT apply + 安全闸门；GR-HI 单表。真机：菜单呼出/隐藏 ✅、LUT ✅。
- **触发**：`0x8407D030` 只在媒体 type 0/2 触发 → **插卡后要拍照一张**才出菜单；
  这是落点行为，不是失败。
- **刚关闭的事故**：hookmsg（`0x8407CF9A`）插卡必崩 → 已救回官方 → 已恢复基线。
  复盘：[`../rescue/POSTMORTEM-2026-12-11.md`](../docs/operations/postmortem-2026-12-11.md)。
- **恢复步骤**：[`../flash/RESTORE-DEV-ENV.md`](../docs/operations/restore-dev-env.md)（从官方 6 步回到基线）。
- 现行完整状态以 [README.md](../README.md) §2 与 [PROGRESS.md](progress/PROGRESS-2026-12-14-full.md) §20–§21 为准；
  下文 2026-12-08 块保留为菜单真机成功记录。

---

## ✅ 2026-12-08：NOVA 中文菜单真机成功（先读）

> **结果：国行 DC-GX9 上跑出了满屏中文 NOVA 界面，交互全部正常。**
> ↑/↓ 选行、MENU/SET 进编辑、←/→ 翻页、Fn2 或 AF/AE LOCK 退出——全部真机验证通过。
>
> **成功的关键**：`policy=1`（`0x83F1801A`）写入 RAM 后**不重启、不切模式，直接拔 USB 线**，
> 再进回放模式刷 `0x0152` 全零签名包。之前所有卡 30% 都是因为 policy 在切模式时复位成了 0。
> 完整流程、包哈希、日志证据见 [`GX9-刷机成功记录-2026-12-08.md`](docs/flash/GX9-刷机成功记录-2026-12-08.md)。
>
> **当前可用卡包（2026-12-09 更新）**：
>
> | 卡包 | 载荷 / 大小 / sha256 | 页 / 行 | 状态 |
> |---|---|---|---|
> | `out/card-nova-v5/` | **`NAVV5` 211,692 B `e4cef720…`** + CFG(`KEY_PREV=0x40`,`KEY_NEXT=0x20`,`SWALLOW=0`) + 52,660 B 语言包 | **12 / 61** | ✅ **真机十二页跑通**（2026-12-09）：`pages=12`、`pagesw=19`、`page=9`、`edits=7`、`keys=50`，`verdict=HOOKED-THEN-RELEASED why=0`；中文标题/标签正常 |
> | `out/card-nova-v5-s3/` | 同上，CFG `SWALLOW=3`（菜单内静音相机按键+触摸） | 12 / 61 | ✅ 真机（2026-12-09）：按键隔离成功、矩阵键串键消失（`kswinst=1`、`kswq=1`、`kswl=0`）；触摸构造器签名后来修好（2026-12-09 晚 `kswst=0`），AF 框行为待复验 |
> | `out/card-nova-v3/` | `NAVV3` 204,448 B `d8b45b77…` + CFG(`KEY_PREV=0x40`,`KEY_NEXT=0x20`) + 37,512 B 语言包 | 4 / 17 | ✅ **真机四页跑通**（界面/图像质量/曝光/对焦），←/→ 翻页、↑/↓ 选行、SET 编辑、Fn2 退出 |
> | `out/card-nova-zh/` | `NOVAHOLD_ZH` 196,404 B `7a5a43b3…` | 1 / 4 | ✅ 真机（单页「界面」，最小基线） |
> | `out/card-novanav-edit/` 对应 | `NOVANAV-EDIT` 199,236 B `104b0b9a…` | 1 / 4 | ✅ 真机（单页编辑版） |
>
> **旧结论更正**：早前记录的「`NOVAHOLD_ZH` 有 `WHY_BLOB` bug / `NAVV3` 会崩溃重启，都不要用」
> 是旧包与 CFG 组合的问题；2026-12-09 在同一台相机上实测 `NAVV3` 四页稳定显示。
> 若再遇 `REFUSE`，先看 `NOVAHOLD.LOG` 的 `why=`（`0x16` = 前缓冲像素守卫，通常是插卡过早/屏幕全黑）。
>
> **v4（6 页 / 28 行 / 121 值）**：在 `gx9-nova-menu` 构建通过（`ee57f176…`，与作者记录一致），
> 329 项静态检查 + edit/store/pages 套件全过，**尚未真机**。
>
> **已知限制**：**串键 / 串触摸**——Nova 只冻结显示，固件按键与触摸照常生效；
> 在 Nova 里按方向键会同时触发相机快捷键（↓ 可能打开自拍/驱动模式），点屏幕会改对焦区域。
> 另有：相机页的值只改显示、不写相机；菜单默认只保持 60 秒，退出后需拔插重触发
> （`AWAY=1` 可常驻并按 `AWAYKEY` 唤起，默认关、未真机）。

---

## ✅ 2026-12-08：三键入口已恢复（历史记录）

> 当前 flash = `GX9_auto_stage1_3key.bin`（sha256 `f9a08331…`）：
> 项目公钥 + `0x83F79020` auto 转发桩保留，`0x83F7905E` 恢复官方 `bl 0x83F7BF94`，
> `0x84758000` 清回官方 FF。
>
> **真机结果**：拔电池 ≥ 2 分钟冷启动 + P 档 + 按住 `Playback + AF/AE LOCK + ↑` 上电，
> AF 灯亮/闪，三键门通过。之前“三键再也没触发”的直接原因是旧包把
> `0x83F7905E` 改成 `bl 0x84758000`（`0x84758000` 是 `bx lr`），不是门本身。
>
> **完整官方包三键测试（2026-12-08）**：AF 灯闪几下 → 常亮 10–20 秒 → 进回放，
> 不弹更新确认。读包/校验已完整走通；不弹确认是版本/签名判定
> （内部 `0x0151` = 官方包，且项目公钥拒绝官方签名），不是三键失败。
>
> **注意**：待机唤醒（只拨电源开关）可能仍不触发；`out/analysis-gate-trace-result.md`
> 的 ADC 全 0 trace 就是待机唤醒下测的。黑屏事故态仍首选 `PLAYBACK + Q.MENU` + 插卡。
>
> 下一步：用完整官方包改名 `MC282.upd`（项目公钥会拒绝，不会真刷）复现
> “AF 灯闪几下 → 常亮几十秒 → 更新确认”。不要把项目签名包放根目录当 `MC282.upd`。
>
> **区域差异（2026-12-08 更正机型）**：**本机是国行 GX9（DC-GX9，中国大陆销售版）**，不是日版 GX7MK3。
> `0x508` 的物理键按区域不同：**国行 GX9 实测 = `Playback + AF/AE LOCK + UP`**（真冷启动 + P 档）；
> 上游 owner-confirmed 的日版 GX7MK3 也是同一组 → **国行与日版在这条上一致**，不是日版专属。
> 全球 GX9 = `UP + DELETE + MOVIE`（`hoangphi01/GX9-nova` 从键名表 `0x045563c4` 推导，
> 未在硬件确认；且至少不适用于国行）。
> service mode 也可能是 `AF + Playback + WB` → `AF + MENU/SET + Left`。
> 详见 `out/analysis-github-recon-2.md` §3.5。
>
> **路线对照（2026-12-08 更新，2026-12-09 复查）**：另一路线走热插拔/显示接管
> （回信原件在 `archive/collab/`，本地保留、不入库；交叉验证见
> [`out/analysis-collab-crosscheck-2026-12-08.md`](analysis/analysis-collab-crosscheck-2026-12-08.md)）；
> 我们走“刷入式 + 安装/恢复底座”。两条路互补，离线清单见
> [`out/analysis-route-split-and-offline-plan.md`](out/analysis-route-split-and-offline-plan.md)（历史）。
>
> **2026-12-08 交叉验证（已完成）**：对方给的 4 条锚点在官方明文上**全部命中**，
> 其中 3 条逐字节一致——卡加载点 `0x8407D030`（`bl 0x8407C8EE`）、
> 统计交换漏斗 `0x8480A442`（= 本表 §3 `SWAP_SITE`）、验签公钥 `0x84622BAA`。
> **`0x0407D030` 是我们此前没有的卡加载点**，落在事件回调 `0x8407CF78` 内，
> 不是启动早期路径；它可能替掉现有「早期 hook + 两段式读卡」的设计。
> 已落盘地址表 §3.2，详见
> [`out/analysis-collab-crosscheck-2026-12-08.md`](analysis/analysis-collab-crosscheck-2026-12-08.md)。

---

## ⚠️ 2026-12-06 深夜：先读这个

> **✅ 2026-12-06 深夜：相机已救回（v6 事故），正常工作。**
> `GX9_auto.bin` v6 把 hook 挂到 `0x8405056C`（取 image，**开机早期就会执行**）并在 hook 里读卡，
> 刷入后相机**黑屏、USB 不枚举、电源键与 AF/MF 拨杆无效，但 OIS/AF 在工作**。
>
> **救回方法（唯一有效路径）**：
> ```
> 插卡（卡上放回滚包 GX9__V15.bin）+ 按住【回放键 PLAYBACK + Q.MENU】开机
> → 屏幕亮 → 进回放模式 → 更新确认 → 选是 → 刷入 GX9_auto_stage1.bin
> ```
> 完整排查过程（8 次实测 + 反汇编取证）见
> **[`GX9-变砖诊断与挽回评估.md`](v6-black-screen-2026-12-06/GX9-变砖诊断与挽回评估.md)**。
>
> **v6 产物已删除（2026-12-10）**；sha256 `8f737048…` 仅作事故记录。
> 正确路线：先只装 hook、**不读卡**，用 `ST_IMG` 验证 tramp
> 确实被执行，再把读卡改成「启动完成后的两段式」。
>
> **🚑 已验证的救砖组合（文档此前没有）**：`PLAYBACK + Q.MENU` + 插卡。
> 它比三键路径（`0x508`/`0x510`/`0x520`）有效得多 —— 后者全部依赖
> `0x841E7E40` 那道门或键状态结构，在事故态下全部失效。
> 来源：dpreview「Hidden Service Menus for Panasonic Lumix G system, Revealed」。
>
> **「无记忆卡」界面出现 = 显示通路完好的信号**：不插卡时按该组合能亮屏显示此警告，
> 随后熄灭；**插卡**流程可继续走到回放模式。

**自定义固件已刷入过相机，「更新入口永久失效」的结论不成立。**
完整事实见 [`GX9-刷机路径与更正.md`](../docs/operations/flash.md)，与本文冲突时以它为准。

> ⚠️ 本表是 **2026-12-08 14:10 的快照**；当前 flash 已是 `GX9_auto_stage1_3key.bin`
> （见本文开头与 README §2），不要把本表的“官方 1.5 原样”当现行状态。

| 项 | 现状（2026-12-08 14:10） |
|---|---|
| **相机** | ✅ **正常工作，已刷回完全官方 1.5** |
| flash 里的固件 | **官方 1.5 原样**（`identical_v153` 刷入；公钥官方、三键官方、无自制桩） |
| 上一版（可回滚） | `GX9_auto_stage1_3key.bin`（项目签名，可再刷） |
| v6 产物 | 已删除（2026-12-10；sha256 `8f737048…` 仅作事故记录） |
| ⛔ 已失败 | **全零签名 + 纯官方 program 包**（弹确认但卡 30%，未写入；见 `out/analysis-ecdsa-sigzero-2026-12-08.md`） |
| 刷写能力 | ✅ 回放模式可用；官方包恢复可刷 |
| 信任链 | **官方公钥**（官方签名包可刷；项目签名包被拒） |
| 三键路径 | ✅ 官方原样（`0x83F7905E = bl 0x83F7BF94`） |
| 黑屏救砖 | ✅ `PLAYBACK + Q.MENU` + 插卡 |
| 各版本真机结果 | v1 读卡失败 → v2–v5 点不执行 → **v6 黑屏**（已救回）；见 `GX9-刷机路径与更正.md` §8.2–§8.10 |

**v6 死因修正**：「读卡卡死」**已被证伪** —— 反汇编 `0x84759000` 确认 tramp 读卡是
**有条件**的（`g_ready==0 && g_ip_tried==0`）且失败后**无条件放行**；
三个 `.CUB` 路径全不存在时 tramp 必然放行。**真实死因未定位**，疑点在
blob 区 11,089 B 在**启动早期**是否被固件覆盖（**从未验证过**）。

下面 §0 是 2026-12-06 中午的原文，保留作追溯。其中「永久失效」「刷机能力丧失」「任何固件都刷不进去」
→「EEPROM 已回到原始值」「被 I-cache 封死」这几条已被推翻或未经证实。其它章节里写错的行已就地更正。

---

## 0. 一句话

**目标是把 NOVA（`github.com/frxncyyy/nova`）完整移植到 Lumix DC-GX9 固件 1.5。**
用户在 GX9 上已有的能力（高码率 MP4、Cinelike 等）**跳过不做**。

> **当时状态（2026-12-06 中午，已被当晚实测推翻，仅作追溯）：⛔ 三键更新入口失效，刷机能力一度被认为丧失。**

### ⛔ 最重要的事故（必读，别重犯）

**2026-12-06：`ROM BACKUP → SDALL→DSC(FORCE)` 导致「按键触发固件更新」的入口失效（当时判断为永久，后被推翻）。**

```
相机本身        ✅ 完好：拍照/录像/菜单/回放正常
program 固件    ✅ 原厂 1.5，与官方包 0 字节差异（service mode 实测）
EEPROM          ✅ 已回到原始值，本地有完整备份
刷机能力        ⛔ 丧失：官方包、自制包都刷不进去
```

> ⚠️ 代码块中的「EEPROM 已回到原始值」「刷机能力丧失」已被当晚实测推翻：
> 官方更新路径正常，`GX9_stage1.bin` 已刷入。这里只保留当时的事故记录。

**恢复尝试全部失败**（详见 `out/analysis-rom-backup.md` §6 / §11）：

| 路线 | 结果 |
|---|---|
| 回滚 EEPROM 三区（10:18 原始） | ❌ |
| 恢复出厂设置 / 格式化 SD 卡 | ❌ |
| 改 policy / `H140` / `0xb068` | ❌ |
| **RAM hot-patch `0x841E7E40`（gate 恒返回 1）+ `0x83F79034`（nop）** | ❌ 未生效（I-cache 解释未经实验证实） |

> **RAM patch 的细节**：用 `0x9c` 写 RAM 成功、读回确认、关机不丢（GX9 关机是待机），
> 但按三键仍秒开机。当时的解释是 `0x9c` 不刷 I-cache、CPU 执行缓存里的旧指令；
> **该解释未经实验证实**。后续真机实测表明三道条件在稳态下本来都放行，拦点只存在于
> 开机检查的一瞬间（见 `GX9-刷机路径与更正.md` §7）。
>
> **唯一未完成的测试**：让相机正常使用几分钟，让 I-cache 行被自然替换，再按三键。
> 零成本，但本轮未做；此后也未再执行。

- 事故细节、全部恢复尝试、未解之谜 → **[`out/analysis-rom-backup.md`](analysis/analysis-rom-backup.md)**
- **后来人不要再碰 `ROM BACKUP` 的 `SDALL→DSC(FORCE)` / `SDUSER→DSC` / `ADJFLAG` / `WBADJ`**
- 改 EEPROM 单字应该用 USB `0x34`（单字写）+ `0x38`（单字读回验证），**不要整体回写**

### 当时还有什么（2026-12-06 中午的原文，刷写能力已被当晚实测恢复）

| 项 | 状态 |
|---|---|
| 相机日常功能 | ✅ 正常（~~⚠️ 不能刷固件~~ → 当晚已恢复） |
| 造包链 | ✅ 全通 |
| `out/packages/GX9_lut.bin` | ✅ 链路验证包，已造好 |
| `out/packages/GX9_cube.bin` | ✅ 读卡 `.cube` 最终形态，已造好 |
| `GX9_cube.bin` 等价性测试 | ✅ 恒等 LUT 逐字节一致，非恒等 ±1 LSB |
| `port/gx9_plat.h/.c`、`tools/gx9_cbuild.py` | ✅ NDK clang 构建链可用 |
| **刷写能力** | ✅ **已恢复**（回放模式官方更新路径；见 `GX9-刷机路径与更正.md` §4） |

### 当时的下一步（已被当晚实测替代）

| # | 任务 | 说明 |
|---|---|---|
| 1 | ~~寻找恢复更新入口的方法~~ | ✅ 已解决：官方更新路径（回放模式）一直正常；三键路径仍未恢复 |
| 2 | 若无法恢复：项目转向「不依赖刷机的目标」 | ❌ 不再需要；刷写链已通。当前下一步见 §6.4 |

> **不要再用静态分析重复回答**：event 0x304 何时发生、写 hook 后 icache 是否生效、
> LUT 轴序。这三条已确认挖尽（地址表 §8.1b），且现在**没有入口可以验证**。


---

## 1. 工作区地图

| 路径 | 作用 |
|---|---|
| **`GX9-刷机路径与更正.md`** | **最新事实**：两条更新路径、版本常量、刷写流程、USB 协议更正、三键诊断。**与其它文档冲突时以它为准** |
| `usb/gx9_gate_diag.py` | 只读：三键路径相关的 RAM 镜像和按键原始值 |
| `usb/gx9_postflash_check.py` | 只读：版本区和 4 个 EEPROM 区，与官方默认、既有导出逐字比较 |
| `usb/gx9_gate_patch.py` | 字面量补丁，让两道硬件位门恒通过。默认 dry-run，**从未发送** |
| `GX9-总纲.md` | 总体判断、目标、风险、三条路线。**先读 §0** |
| `GX9-地址表-v0.md` | **技术核心**：所有已定位地址 + 可信度。§6.5 是 Photo Style，§6.6 是 SD 通路 |
| `GX9-造包链验证报告.md` | 造包/验签已通 |
| `gx9_analyze.py` | 静态分析工具（`verify` / `consts` / `builder` / `hole` / `holecheck` / `sites` / `anchors` / `dasm` / `lit` / `x` / `hot`） |
| **`GX9-SD卡hook方案-交付说明.md`** | **方案交付文档**：产物清单、验证结果、刷前必做检查 |
| **`port/gx9_keys.h`** | 按键轮询实现（替代 key_hook，未真机验证） |
| **`port/gx9_lut.h`** | **LUT / tone / Photo Style 层**（59 行表 + 打包 + 触发，2026-12-06 新） |
| **`port/gx9_ip_trampoline.s`** | **图像管线 trampoline 源码**（GX9 契约，2026-12-06 新） |
| **`port/gx9_loader_blob.s`** | loader blob 的汇编源码（可读形式） |
| **`tools/gx9_tramp.py`** | **生成 trampoline 字节**（逐指令自校验，`check` / `emit`） |
| **`out/analysis-ps-request.md`** | **`+0xFBC` 位语义完整实测**（72 处引用分类，2026-12-06） |
| **`out/analysis-lut-section.md`** | **LUT section 字段布局逐项实测**（2026-12-06） |
| **`out/analysis-rom-backup.md`** | ⛔ **ROM BACKUP 实测 + 更新入口丢失事故复盘**（2026-12-06，必读 §1/§6） |
| **`out/eep_dump/`** | **相机 EEPROM 三区导出备份**（`GX9A/F/U.TXT` + `latest/` + `GX9U.reset.TXT`） |
| **`out/analysis-ui-sites.md`** | **ui_hook / fn_hook / setup / touch 站点分析**（ThreadX 更正，2026-12-06） |
| **`out/analysis-cube-loader.md`** | 读卡 `.cube` 载荷的设计与验证（2026-12-06） |
| **`out/analysis-auto-trigger.md`** | **auto 触发方案（`0x83F79020`）的实现、验证与风险**（2026-12-06） |
| **`out/analysis-auto-loader-safety.md`** | **auto loader（10,705 B）离线安全评估：无条件尾调 / 寄存器保全 / cache 序列**（2026-12-06） |
| **`out/analysis-boot-recovery.md`** | **启动链、变砖风险与 `0x83F79020` 交叉验证**（2026-12-06，520 行） |
| **`out/analysis-github-recon.md`** | **GitHub GX9/Lumix 项目侦察与复用建议**（2026-12-06） |
| **`out/analysis-github-recon-2.md`** | **2026-12-07 复查 + 2026-12-08 后记；含 `hoangphi01/GX9-nova`、区域组合键差异** |
| **`out/analysis-route-split-and-offline-plan.md`** | **热插拔 vs 刷入式路线对照；离线研究清单 A–H（不连相机）** |
| **`out/analysis-native-loader.md`** | **493 B 原生插件 loader 原型与 API 签名**（2026-12-06） |
| **`out/analysis-gate-crosscheck.md`** | **三键门控 1.4↔1.5 交叉验证与 ADC/media 模拟**（2026-12-06，458 行） |
| **`out/analysis-gate-trace.md`** | **三键门五值 RAM-only trace 工具与判读**（2026-12-06） |
| **`out/analysis-gate-trace-result.md`** | **三键门 trace 真机结果：ADC 未采样，2 秒无效**（2026-12-06）。**§6 必读：`--restore` 不彻底，收尾要拔电池**。2026-12-08 复测：恢复官方 `0x83F7905E` 后，真冷启动三键 AF 灯亮、读包/校验走通 |
| **`out/analysis-trace-crosscheck.md`** | **trace blob 的 Thumb 解释器独立验证与源地址修正**（2026-12-06，277 行） |
| **`port/gx9_gate_trace.c` / `usb/gx9_gate_trace.py`** | 98 B trace blob + USB 工具（未发送） |
| **`port/gx9_min_loader.c` / `tools/gx9_minbuild.py`** | 最小 loader 与离线构建器（原型，未刷） |
| **`port/gx9_plat.h` / `.c`** | **GX9 固件 API 绑定**（fs_* / memcpy / cache，2026-12-06） |
| **`port/gx9_cube.c`** | **读卡 `.cube` 载荷**（A 站点读卡 + B 站点 ip_edit） |
| **`tools/gx9_cbuild.py`** | **NDK clang 构建链**（C 源码 → blob，6 道自校验） |
| **`tools/gx9_cube_test.py`** | cube 等价性测试（wasm32 对拍 numpy） |
| **`usb/gx9_pubkey.py`** | 写项目公钥到 RAM（仅内存，断电恢复） |
| **`tools/gx9_patch.py`** | **造改造包**（解密→打补丁→重加密→重签） |
| **`tools/gx9_loader_blob.py`** | 生成 loader blob（手工编码 + 逐指令自校验） |
| `out/packages/GX9_full.bin` | **完整改造包**（102 MB，未入库，可重建） |
| `out/packages/GX9_stage1.bin` | 第一步验证包（blob 只有 `bx lr`） |
| `out/GX9LDR.bin` | loader blob（184 字节，拷到卡根目录） |
| `usb/gx9_loader_probe.py` | **真机读内存**（带白名单防护） |
| `usb/gx9_sdcheck.py` | 只读判定：marker / hole / version |
| `usb/gx9_blobscan.py` | 批量验证擦除区运行期是否被写（已跑：`0x84758000` 可用） |
| `usb/gx9_tickprobe.py` | `sys_ticks` 单调性验证（已跑，未找到） |
| `tools/fw15_extract.py` | 解官方包 → `out/fw15/*.bin`（35 个组件） |
| `tools/gx9_build.py` | 造包/验签（`trust` / `identical` / `verify`） |
| `out/fw15/program.bin` | **主分析对象**（9.9 MB，官方明文） |
| `.nova-src/` | NOVA 上游源码克隆（15.5k 行） |
| `archive/GX9-交接文档.md` | 历史记录，§3.2 有区域解锁失败的完整记录 |

**环境**：Windows + MSYS2 bash。Python 3.13，已装 `capstone 5.0.7`。
libusb 在 `<本机路径>/Users\FuChaZ\AppData\Local\Programs\Escrcpy\resources\extra\win\scrcpy\libusb-1.0.dll`（脚本已自动找）。

---

## 2. 已经确定的事实（可直接用，别重复验证）

### 2.1 内存布局

| 组件 | 地址 | 大小 |
|---|---|---|
| `program` | `0x83E80000` | 9,895,936 B（linked 基址 `0x03E80000`） |
| `postboot1` | `0x847F0000` | 4,456,448 B |
| `loader3` | `0x80000000` | 40,960 B 明文 |
| Photo Style 表 | `0x844CB6B4` | 59 行 × `0x18` |

### 2.2 核心地址（全部实测/反汇编确认）

| 用途 | 地址 | 说明 |
|---|---|---|
| LUT hook 点（**移植选错**） | `0x841BAFC0` | `bl 0x841BA9EC`，原字节 `ff f7 14 fd`；**这是 builder 调用，不是 GX80 那个点** |
| LUT builder | `0x841BA9EC` | 字段基址 `r4 = r0 + 0xd8`（**不是 `r0+4`**） |
| **GX80 的对应函数**（不是 hook 点） | **`0x8405056C(kind, idx)`** | GX80 的 `ip_tramp` hook 的是 `bl 0xf7024`（**取 image 指针**，每次取都生效）；GX9 的等价函数是 `0x8405056C`。地址表把 `0x841BAFC0` 标成"GX80 的 0xe6842"是**错的**：`0xe6842` 是 `bl 0xf7024`，而 `0x841BAFC0` 是 `bl 0x841BA9EC`。**`0x8405056C` 有 28 个调用者，不能钩入口。** |
| **真正的 LUT apply 调用点（2026-12-09）** | **`0x8403F31E bl` / `0x8403F7B6 b.w`** | 两者都调用 `0x8403E990(image+0x14E4)`；正式方案只钩这两条 4 字节分支 |
| LUT 目标 kind | `kind=0 → 0x0738D028`(8 槽) / `kind=1 → 0x0739D888`(164 槽) | `lut3d.h` 的 **unit 0 = live view、unit 1 = stills** 是 section 字段；`kind` 是 `0x8405056C` 的参数，两者不是同一概念。kind=1 是 builder 自己的 dst |
| **image 取法** | **`0x8405056C(1, idx)`** | `idx = [[struct+0xd8]+0x2e8]`；`kind=1 → 0x0739D888 + idx*0x210C`（stride **= image 大小**，`2026-12-06` 复核） |
| LUT section 清零 | `0x8403EB42` | `movw r2,#0x14e4` / `str r0,[r1,r2]` / `bx lr` |
| **LUT section 结束** | **`0x2104`** | `= 0x14E4 + 0xC20`，固件用 `movw #0x2104` 收尾（**布局决定性证据**） |
| builder 尾调用 | `0x840DAD78` | `0x841BAAB8 b.w`（`2026-12-06 新`） |
| `memset` 桩 | `0x8417E3AC` | `b.w 0x841B4CB4`（**⚠️ 曾是"送硬件"，已勘误**） |
| **Photo Style 表** | `0x844CB6B4` | 59 行，`word0 == 行号` |
| **Photo Style 读表函数** | `0x84003B50` | = NOVA `pstyle_row_ptrs`，序言 `70b5`，逻辑一致 |
| Photo Style 主入口 | `0x84003120` | `(style, src, dst)`，调读表 + 填参数块 |
| **Photo Style 重算封装** | **`0x84003AB2`** | `void(style_row, param_block)`，内部调 `0x84003BF4` + `0x84003120`（`2026-12-06 新`） |
| tone record 数据区 | `0x844CAEFE` | 42 字节格式（14B 窄条 + 28B 增量），**每行 2 槽、行距 `0x54`** |
| tone section | `0x5C` / `0x68` | 宽度 `+0x6C`、bank1 `+0xA4`、bank2 `+0xDC`，结束 `0x114`（**自洽验证过**） |
| settings 结构 | `0x0634FCB8` | 参数工作区 `+0x5B0` / `+0xFBC` |
| **SD 通路 hook 候选** | `0x83F7901E` | 被 `0x83F78E28` 无条件调用；是**三键维修路径**的入口，只读 `MC282*.upd`。官方更新走回放模式（任务 `0x83F6DAA6`） |
| **更新检查函数** | `0x83F7BF94` | 读 `a:\MC282e.upd` / `a:\MC282.upd`；只有 1 个调用者 `0x83F7905E`。更新器核心 `0x84014F80` 另有回放路径的调用者 `0x83F6DCC2` |
| **更新条件：硬件位 1** | `0x7F093080` bit5 | 必须为 0；`0x83F79032 lsls #0x1a; bmi` |
| **更新条件：按键** | `0x841B5DE6` | `0x508` = AF/AE(0x400) + PLAY(0x100) + ↑(0x008) |
| **更新条件：硬件位 2** | `0xFF088010` bit2 | **卡点**：`0x841E7E40` 轮询连续 10 次为 0；service mode 不查这一条 |
| `0x841E7E40` | — | 轮询 `0xFF088010` bit2；通过后调 `0x841E7DE0` 置 `0x85ECA8D0` bit0、触发事件 `0x400` |
| **USB `0x38` 读设置区** | 处理函数 `0x853FBA3E` | `area=0x22` 固定区 / `0x21` ADJUST 已实测；`index = 偏移/2`；`0xc00d` = policy。反汇编里另有 `0x10` / `0x11` / `0x20` 分支，未发过 |
| **USB `0x34` 写设置区** | 处理函数 `0x853FBAF4` | **单字写**（写的是设置区的 RAM 影像），改 policy 应该用这个，不要整体回写 |
| **USB `0x35` 读设置区影像** | 处理函数 `0x853FB9B6` | 接受区号 `0x10` / `0x11` / `0x21` / `0x22`。帧格式见 `GX9-刷机路径与更正.md` §5 |
| **policy 位置** | `eep_fix + 0x1801a` = `0x83F1801A` | 实测 `0000`，改 `0001` **不能**恢复更新入口 |
| **blob 落点** | **`0x84758000`** | 608 KiB，逐 KiB 全读全 FF，64 KiB 对齐（**新，见地址表 §6.0**） |
| **auto 触发点** | **`0x83F79020`** | `bl 0x841B5DBC`，原字节 `3cf2ccfe`；每次开机 |
| **auto 原函数** | **`0x841B5DBC`** | 尾调 `0x841B5886`，最终 `bx lr` 回 `0x83F79024` |
| **trampoline 落点** | **`0x84759000`** | 同区，与 loader blob 错开 4 KiB（`2026-12-06 新`） |
| **`fs_open`** | **`0x84209A2C`** | 读 `(f,path,2,0)`，返回 0 成功（**新，见 §6.7**） |
| **`fs_read`** | **`0x84209BEA`** | 成功返回字节数，失败 `0x8000xxxx` |
| **`fs_write`** | **`0x84209C28`** | — |
| **`fs_close`** | **`0x84209BC0`** | — |
| **`fs_seek`** | **`0x84209CE8`** | — |
| **PS 重算请求字** | **`settings+0xFBC`** | `0x0634FCB8+0xFBC`，**u16 位标志**（非 u32 计数） |
| **PS 重算位** | **`+0xFBC` bit6 = `0x0040`** | 固件 PS 模块 `0x84003CA8` 用 `ubfx #6,#1` 自读（**2026-12-06 更正，原为 bit1**） |
| 服务键判定 | `0x841B5DE6` | `0x508` = AF/AE+PLAY+**↑** → 固件更新 |
| 服务键判定 | `0x841B5E1A` | `0x520` = AF/AE+PLAY+**→** → 进 service mode |
| 区域码表 | `0x8436FE5A..FF1A` | `GK=0x08`（国行） |
| 验签公钥 | `0x84622BAA` | P-256，linked `0x04622BAA`。**相机里现在是项目公钥**（stage1 已刷入） |
| **版本常量** | **`0x03F60000`** | `program+0xE0000`，官方 1.5 为 `0x0151`。是程序常量，不随刷写变化 |
| AES key | `0x847502C4` | `27e7c02234c61867935861fe5fb823d0` |

> **🟡 2026-12-09 晚事实更新：AVIO 路径已定位，但写入尚未生效。**
>
> `0x83F6FA42/0x83F6FB14`（AVIO 任务）→ `0x8403D77A` → `0x8403E042` →
> `0x8403EE68(channel, idx, aux, 1)` → 先查 `table[idx] @ 0x86357f08`（8×u32）；
> `table[idx] != 0` 才走 `0x8405056C(channel, idx)` → `0x8403E990(image+0x14E4)`
> （LUT apply）→ `0x8403E87E` → `0x84040D18` → `0x84046828`（全局表 `0x85EEE9FC`）。
> AVIO 结构 `0x86357328`：`+0x13c` = idx，`+0x140` = aux。
>
> 真机 `AVPROBE=1`：`avtab` 8 槽全 1、`avtab2=0E/07..0D`、`avid=0`；
> kind=0 槽 0（`0x0738D028`）unit=0 / section mode=0 / 签名非零；
> kind=1 槽 0（`0x0739D888`）unit=`0x3776FB70` / section mode=`0xFF5FFCE1`；
> 全局表 `0x85EEE9FC` 全 0。
>
> `LUTWRITE=1` 写 kind=0 槽 0：`lw=1`、`lwmode=7`，但写入后 `lwavg` 仍全 0、
> `lwavm1`/`lwd1u` 未变；手动白平衡下退出菜单看取景，**没有 LUT**。
> `LUTWRITE=2`（退出后复制 kind=0 模板到 kind=1 + 写 LUT section）已构建到卡上，
> **尚未上机**。详见 `PROGRESS.md` §1.5/§4。
>
> **仍然不要** hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽。
>
> **✅ 2026-12-09 复查（以此为准；上面这段保留为历史）**
>
> 完整推导见 [`out/analysis-route-review-2026-12-09.md`](out/analysis-route-review-2026-12-09.md)。
>
> 1. **apply 只有两个调用点**：`0x8403F31E bl 0x8403E990`（`avio+0x138 != 0xFF`）与
>    `0x8403F7B6 b.w 0x8403E990`（`avio+0x138 == 0xFF`）。正式方案只钩这两条 4 字节分支。
> 2. **真正的激活门是 `avio+0x138`**：`0x8403E042` 先读它；`== 0xFF` 时走 `0x8403F71E`
>    的固定图像路径（LCD `0x06359748` / HDMI `0x0635B854`），该路径每次用 `0x8403F5BC`
>    把 flags/value/mode 清零 ⇒ **一次性写槽活不过一帧**。
> 3. **`table[idx]` 不是 AVIO 的门**：`0x8403EE6C movs r5,r0` + `0x8403EE78 bne` 表示
>    channel≠0 时直接跳过检查；AVIO 通道 0x22/0x23 根本不查 `0x06357F08`。
> 4. **stride = `0x843×4 = 0x210C`**，不是 `0x20CC`；section 写到 `0x2104` 仍在槽内。
> 5. `flags` 用 **0x07**（nova 在 GX80 实测：0x05 只出色度，0x07 才是完整 LUT，取景+JPEG）。
>
> `LUTWRITE=2` 如果上机，先确认 `avio+0x138`；若为 0xFF，它写 kind=1 槽 0 就是写错对象。
>
> **⛔ 2026-12-09 历史结论（当晚已重新打开）：旧的三个 hook 点不要再碰。**
>
> | # | 做法 | 真机结果 |
> |---|---|---|
> | 1 | hook `0x841BAFC0`（builder）| `lutcalls=0`，菜单期间从不触发 |
> | 2a | 从 swap hook 每帧直写 kind=1 槽 | **菜单没起来**（未走到 `log_final`）；写槽可能致命 |
> | 2b | 改为只读探针（前 8 槽）| `lutrb=0xFF57ECE1`、`lutfind=0xFFFFFFFF`；地址可读，前 8 槽无合法 mode（kind=1 共 164 槽）|
> | 3a | hook `0x8405056C`，trampoline 调 C | **读卡结束后相机自己关机** |
> | 3b | 同上，trampoline 纯汇编计数（不调 C；仍有 16 B `push/pop` + 一个静态计数）| **读卡过程中死机**（拔电池恢复）|
>
> 3a/3b 排除了"C 统计函数"这个变量：3b 不调用 C，仍然死机。**入口替换是主要嫌疑**
> （该函数被多任务、很可能还有中断上下文共用）。但 3b 仍有 16 B 栈使用和一个静态变量写，
> 也仍经过 `0x84758000` 的 12 字节 relay，这两条没有排除。中继桩的 **8 字节**转发桩在
> 正常 P 模式完整启动后已被证明可写，但 **12 字节 relay 的运行时可写性**只做过写入回读，
> 没有验证执行时不被覆盖。
>
> **保留**：LUT 页（11 页菜单的一部分）可浏览、可选、可存 `NOVAUI.CFG`，**不作用于画面**。
> **不要再**对 `0x8405056C` / `0x841BAFC0` / image 槽做写入或挂钩。

### 2.3 被推翻的旧结论（**别再重复犯错**）

| 旧结论 | 现状 |
|---|---|
| V-Log L 不可能 | ❌ **错**。NOVA 走 tone record 改表，不经 cam.cgi。**可行** |
| blob 洞 `0x83E80160` 可用 | ❌ **错**。真机三次读，是内存管理空闲链表节点 |
| GX9 可按键解锁区域 | ❌ **错**。真机失败；`INITIAL SETTINGS`/`ROM BACKUP` 在固件里 0 处 |
| **PS 重算位是 bit1**（2026-12-05） | ❌ **错**。本轮实测为 **bit6**：固件 PS 模块 `0x84003CA8` 自己 `ubfx #6,#1` 读它 |
| **`0x8417E3AC` 是"送硬件"** | ❌ **错**。它是 `b.w 0x841B4CB4`，即 ARM `memset` 的 interworking 桩；参数 `(r6, 0xA28, 0)` |
| **hook 点之后 r6 是 image** | ❌ **错**。r6 是 2600 字节缓冲，被上面那条 memset 清零；image 是 0x210C 字节，另有其处 |
| **`+0xFBC` 有 3 处"可能属本结构"的写点** | ❌ **错**。三处逐一解出，**全部**属 `0x06126B28` / `0x06137C90` / 动态数组 |
| **「每行槽 0 就是本行原厂记录」** | ❌ **错**。实测 19 行共享 `0x044CAEFE`，恢复必须用原表常量 |
| **「GX9 没有菜单式更新入口，只有三键这一条」** | ❌ **错**。官方更新走回放模式（任务 `0x83F6DAA6`），更新器核心有 2 个调用者 |
| **「更新入口永久失效，任何固件都刷不进去」** | ❌ **错**。失效的只是三键路径；`GX9_stage1.bin` 已刷入 |
| **「三键路径读卡上的 `GX9_*.bin`」** | ❌ **错**。三键路径只读 `a:\MC282e.upd` / `MC282.upd` |
| **「AF 灯常亮几十秒 = 读包成功」** | ❌ 不能这么判断。点灯调用在文件检查之前 |
| **「刷完同一个包不再弹确认 = 成功」** | ❌ **错**。版本是程序常量，会一直弹 |
| **「`0x35` 格式不存在」** | ❌ **错**。见 `GX9-刷机路径与更正.md` §5 |
| **「`0x85E50C00` 起 RAM 未映射」** | ❌ **错**。读 RAM 数据要用低位地址 |
| **「RAM patch 被 I-cache 封死」** | ⚠️ **部分证实（2026-12-06 深夜）**：`0x9c` 写入在「该行从未执行过」时被采纳（`--send` 后 `magic=GXT1`），但在「已执行过」后**撤销不生效**（`--restore` 后开机仍跑 blob、慢 2 秒）。结论：**patch 开机路径指令不可靠，收尾必须拔电池**。见 `out/analysis-gate-trace-result.md` §6 |
| **「EEPROM 已回到原始值」** | ⚠️ 只对 ADJUST 和 FIX 成立 |

---

## 3. 当前缺口（这就是要做的事）

### 3.1 纯静态（不需要相机）

| 任务 | 状态 |
|---|---|
| **`fs_open` / `fs_read` / `fs_write` / `fs_close` / `fs_seek`** | ✅ **已全部定位**（地址表 §6.7） |
| **`dly_tsk` / `os_sleep_ms`** | ✅ **已定位 `0x841B2F34`，单位 = 毫秒**（§6.8.1） |
| **`memcpy` / `memset`** | ✅ **已定位 `0x841B4D0C` / `0x841B4CB8`**，**ARM 模式 + NEON**（§6.8.2） |
| **cache 维护 + irq 开关** | ✅ **已全部定位**（§6.8.3） |
| **`msg_recv` / `msg_snd`** | ✅ **已定位 `0x8421AE16` / `0x8421ACF4`**（2026-12-06 更正：旧记的 `0x841AB1A0` / `0x841AB0CA` 是事件标志**清除/置位**，§6.8.4b） |
| **`PS_REQUEST`（重算触发）** | ✅ **结构与触发值都有**：`+0xFB0`=style 索引，`+0xFBC` 位图 bit1/2/8/12，**PS 重算位为 bit6**（§6.5.5b–d）。触发组合待真机确认 |
| **`sys_ticks`** | ❌ **仍未定位**。8 种判据全未收敛，见地址表 §8.1 |
| **`acre_tsk` / `get_pri` / `chg_pri`** | ❌ 未定位，优先级低（SD hook 可直接在既有上下文运行，不必新建任务） |

### 3.2 NOVA hook 站点

| 站点 | 状态 |
|---|---|
| **`ui_hook`** | 🔶 **旧候选 `0x8430C092` 作废（C）**（2026-12-06：`0x841AB1A0` 实测是**事件标志清除**，不是 `msg_recv`）；**新候选 `0x8419EDEC`（B）**，见地址表 §6.8.4c |
| **`KEY_SITE`** | ✅ **不适用，已用轮询替代且代码落地**：实测 `keys+0x1E/+0x20/+0x22` **无任何 CPU 侧写入者**（三种途径穷举 0 命中）→ 键状态由**硬件**写入。替代实现在 **`port/gx9_keys.h`**（§6.8.4f）|
| **图像管线 hook（`0x841BAFC0`）** | ✅ **已定位且触发链追到顶**（2026-12-06）：**不是每帧**，是消息 `0x5B` 驱动的 `event 0x304` 分支。详见地址表 §2.3 |
| `touch_hook` | ❌ 未定位（2026-12-06 又否证 2 条判据，见地址表 §6.8.4h） |
| `fn_hook` | ✅ **候选 `0x841715A2`（B 级）**（2026-12-06）：功能码在 `0x85ECE344+0x1D`，`0x62` = 「无操作」，与 GX80 `NV_FN_CODE` 一致，见地址表 §6.8.4g |
| `setup_hook` | ❌ 未定位（2 条判据）；2026-12-06 查明「菜单项表」思路对 GX9 系统性无效（无 handler 指针表），见地址表 §6.8.4h |

> **图像管线 hook 的触发链（地址表 §2.3）**：
> `0x841BAFC0` ⊂ 独立函数 `0x841BAFA6..0x841BB01A`
> → 唯一调用者 `0x841BAF3E` → `0x841D8970`（**event 0x304**）
> → 事件分派器 `0x841D894A`（12 项 tbb；0x303 / 0x305–0x308 直接退出）
> → `0x840D0588` 按区间分派 → `0x840D0A2E` 的 `msg_recv(0x5B)` 循环。
>
> **对 trampoline 无影响**：它挂在 builder 上，builder 跑一次就改写一次 image，
> 不需要知道频率。但影响「什么时候能看到 LUT 生效」的预期。
> 未定位：msg `0x5B` 的发送方、event 0x304 的语义。

> `setup_hook` 的锚点法失效有一个明确原因：**"Online Manual" 字符串在 GX9 固件里 0 处**
> （本机是国行 DC-GX9，菜单措辞与 GX80 不同）。

### 3.3 需要真机（只读）

| 任务 | 状态 |
|---|---|
| **blob 候选区运行期验证** | ✅ **已完成**：`0x84758000` 可用；`0x83F20000` 排除。**正常 P 模式已复核**（2026-12-06 晚：`GX9_auto_stage1.bin` 刷入后，`0x84759000` 的 8 B 转发桩在完整启动后逐字节完好） |
| **PS 重算触发组合** | ❌ 需真机：置 `+0xFB0` 与 `+0xFBC\|=2` 后看画面是否立即变化 |
| **`0x83F7901E` 是否每次开机执行** | ❌ 仍需真机确认 |
| **`sys_ticks` 单调性** | ❌ 建议真机读两次看单调（只读、判据决定性） |
| **三键路径** | ✅ **入口已恢复（2026-12-08）**：`0x83F7905E` 曾为 stage1 桩；恢复官方后，真冷启动 + P 档 + 国行实测组合 AF 灯亮、读包/校验走通。待机唤醒仍秒开机（ADC 未采样）。见 `GX9-刷机路径与更正.md` §7.2 |

### 3.3b 已经实测过的真机结论（2026-12-06，别重复）

| 结论 | 依据 |
|---|---|
| 正常 P 模式**只有** `04DA:2372`（U 盘），**没有** `2370` | Windows 设备列表实测 |
| service mode 下 `program` 与本地官方包 **0 字节差异** | `0x83E80000` / `0x83F18000` / `0x83F19000` 逐块读 |
| `eep_fix` 的 policy/校准/`0xb068` 全部与官方一致 | USB `0x38` 单字读（`area=0x22`） |
| `eep_adj`（`area=0x21`）正常 | 同上 |
| `DSC→SD` 导出安全，但会清 `GX9U[0x2800]` 并临时关闭 service mode 入口 | 导出对比 + 断电 10 秒恢复 |
| `SDALL→DSC(FORCE)` **不要碰** | 之后失效的是三键路径，官方更新路径不受影响。见 `GX9-刷机路径与更正.md` |
| **回放模式刷入项目签名的包** | ✅ **已验证两次**（2026-12-06 晚）。流程见 `GX9-刷机路径与更正.md` §4 |

### 3.4 SD 卡 hook 方案：包已造好（三键入口已恢复；旧包仍不要直接刷）

> **2026-12-08 更新**：三键入口已恢复（`GX9_auto_stage1_3key.bin`，`0x83F7905E` 回官方）；
> 真冷启动 + P 档 + **国行实测组合** AF 灯亮、读包/校验走通。待机唤醒仍不触发。
> 但 `GX9_lut` / `GX9_full` 仍基于旧的 stage1 三键桩，**不要直接刷**；功能触发用 `0x83F79020` auto。
> `GX9_stage1.bin` 已刷入（历史）。
>
> `GX9_auto.bin` 是例外：它把 `0x83F79020` 的 `bl 0x841B5DBC` 改成 loader，
> **每次开机自动执行**，不依赖三键；同样未刷，风险见 `out/analysis-auto-trigger.md` §7。

**这是用户选定的路线，交付物在 [`GX9-SD卡hook方案-交付说明.md`](docs/analysis/GX9-SD卡hook方案-交付说明.md)。**

改造内容（3 处，共 **250 字节**）：

| # | 位置（linked 偏移） | 内容 |
|---|---|---|
| 1 | `program+0x7A2BAA` | 官方公钥 → 项目公钥（64 B） |
| 2 | `program+0x0F905E` | `bl 0x83F7BF94` → `bl 0x84758000`（4 B；Thumb 入口指针 `0x84758001`） |
| 3 | `program+0x8D8000` | loader blob（184 B） |

产物与验证：

```
out/packages/GX9_full.bin   完整改造包   102,538,240 B
out/packages/GX9_stage1.bin 第一步验证包（blob 只有 bx lr）
out/GX9LDR.bin              loader blob  184 字节 → 拷到卡根目录
out/packages/GX9_auto.bin   auto 触发包   公钥 + 0x83F79020 hook + 10,705 B loader（未刷）
out/GX9AUTO.bin             auto loader blob 10,705 字节
out/packages/GX9_auto_stage1.bin  auto 第一步：等价转发桩（6 块/83 B，未刷）

✅ CRC 一致    ✅ 签名（项目公钥）通过    ✅ 版本号 0x0151→0x0152
✅ 解密后目录 SHA-256 一致
✅ 与官方明文只差 250 字节（正好 3 段，即上表三处）
```

### 3.5 关键障碍（**只剩一个**）

**原「blob 洞没了」已解除** —— `0x84758000`（608 KiB，镜像尾部未用空间）可用。

**现在唯一真正的障碍：**

```
program 区写坏之后，loader3 还能不能启动？
```

- 换公钥后 **官方固件包不能再刷**（updater 会拒）→ 刷坏后无官方包可回退
- `program` 是 Linux 的 bootloader；`loader3` 直接跳 `0x03E80004`，未见校验，不是安全网（`out/analysis-boot-recovery.md` §2）
- **只能靠真机验证，而验证方式就是实际刷一次**

**因此刷写必须分两步走**（把风险拆开）：

```
第一步：刷 GX9_stage1.bin（blob 只有 bx lr，什么都不做）
        → 验证「改包能刷进去、能启动」
        → 即使失败，改动只涉及 68 字节，blob 区实质还是空的

第二步：确认能正常开机后，再刷 GX9_full.bin
```

**其余缺口都不阻断主链**：

| 缺口 | 影响 |
|---|---|
| `sys_ticks` 未定位 | ✅ 已用 `dly_tsk`（单位=毫秒）+ 自维护计数替代 |
| `KEY_SITE` | ✅ 已用轮询替代（`port/gx9_keys.h`） |
| `touch_hook` / `fn_hook` / `setup_hook` | 影响 NOVA 部分 UI，**不影响 V-Log L / LUT 主链** |
| 触发是否需按键组合 | 需真机确认；最坏情况是每次开机按 `0x508` |
| 正常 P 模式下 blob 区是否为空 | 需真机复核（service mode 已验） |

### 3.5 本轮确立的方法论（避免重复踩坑）

1. **ARM 模式函数必须用 `capstone CS_MODE_ARM` 反汇编**，Thumb 视角只会看到垃圾指令
   （`memcpy`/`memset`/cache/irq 全部是 ARM）。**调用时绝不能 `addr | 1`。**
2. **搜内存字段不能只看字面量**。`addw rX,rY,#imm12` 常用来从结构基址合成字段地址，
   此时字段地址**永远不以字面量出现**（`settings+0xFBC` 就是这样，按字面量统计会得出
   「0 个写入点」的错误结论）。
3. **`callers` 必须加 `--strict`**：会剔除指令边界上的错位误读。裸扫描曾在 LUT 像素运算
   的数据中间解出「完美符合 GX80 KEY_SITE 字节形态」的假指令。
   ⚠️ **`--strict` 自己修过三个 bug**：
   - 2026-12-05（提交 `d9c0696`）：没把 `push {..,lr}` 当函数入口、反汇编切片只留 2 字节余量。
   - **2026-12-06：`max_back = 0x100` 太短**。实测 `0x841BADCE`（入口）到 `0x841BAF3E`
     （其内部真 `bl`）相距 **0x170 = 368 B**，回溯不到入口 → `start=None` → 真调用点被剔除，
     得出「0 处调用者」的错误结论。**已放宽到 `0x800`**（放宽不会引入误判，仍要线性反汇编
     验证 addr 恰是指令起点）。
   **教训：任何「某函数无调用者」的结论，都要先手工验证一条已知调用点能否被工具找到。**
4. **搜结构字段有两个陷阱**（本轮都踩过）：
   - `addw rX,rY,#imm12` 从结构基址**合成**字段地址 → 字段地址不以字面量出现
     （`settings+0xFBC` 就是这样，按字面量统计会得出「0 个写入点」）
   - **载入后立即减常量**：`ldr r0,[pc]→0x0621933C` 紧跟 `subs r0,#0x90`，
     真基址是 `0x062192AC`。按 `0x0621933C` 找所有偏移**全错**
5. ~~**「1 MiB 步长采样点可读」≠「整段连续可读」**：RAM 到处是空洞，
   连续扫描必挂 USB 链路（两次事故，§8.0）。RAM 段只允许**定点读**。~~
   **更正（2026-12-06 晚）**：那两次事故是用了高位地址（`+0x80000000`）造成的。
   固件访问 RAM 数据用的是字面量里的低位地址；用低位地址读了 `0x03EA0000` 起的四个 128 KiB 区
   和 `0x03F60000` 的 4 KiB，共 516 KiB，没有一处失败。外设寄存器区（`0x7C320000` 等）仍然不能读。

---

## 4. 真机操作要点（务必遵守）

### 4.1 进 service mode

```
拨盘 → P
按住 PLAYBACK + AF/AE LOCK + →（右），三个键
保持按住，拨 ON
启动完成后松开 → 屏幕显示工程信息
```

### 4.2 ⚠️ 4 分钟自动关机

**service mode 的休眠计时器不被 USB 读取重置。**
测试时必须**每 1–2 分钟点一下触摸屏保活**，否则相机会断开（上一轮就是这样断的）。

### 4.3 绝对不要做

| 禁止 | 原因 |
|---|---|
| 读 `0x40000000` | 冻结相机（MN103 基址） |
| 读 `0x70000000..0x80000000` | 冻结相机（外设寄存器区），**已实测踩过** |
| 按 Fn1 + Fn2 开机 | 写 EEPROM 校准数据，产线治具专用 |
| **`ROM BACKUP` → `SDALL→DSC(FORCE)`** | ⛔ **不要碰**：之后三键路径失效（2026-12-06 事故）。官方更新路径不受影响，但这不是碰它的理由 |
| `ROM BACKUP` → `SDUSER→DSC` / `ADJFLAG` / `WBADJ` | 破坏校准数据，未测试 |
| 刷带实质代码改动的自制固件 | 刷得进去（回放模式），但起不来就是砖。`stage1` 已刷；`GX9_lut` / `GX9_full` 暂缓 |

**`ROM BACKUP` 的细化（2026-12-06 实测）：**

| 项 | 是否真写 | 后果 |
|---|---|---|
| `DSC→SD` | ❌ 只读导出 | 安全；但会清 `GX9U[0x2800]`、临时关闭 service mode 入口（断电 10 秒恢复） |
| `SDALL→DSC(ID CHECK)` | ❌ 只校验 | 显示「复制成功完成」，实际不写 |
| `SDALL→DSC(FORCE)` | ✅ 真写 | **永久关闭更新入口** |

白名单（`usb/gx9_loader_probe.py`）：只有 `0x80000000..0x84800000` 与 `0x90000000..0x94000000` 可读。

**写 EEPROM 单字的正确方式**：USB `0x34`（写）+ `0x38`（读回验证），`area=0x22` 固定区，`index = 偏移/2`。**不要整体回写。**

### 4.4 区域解锁：已确认做不到

GX85 社区方法、GX80 服务手册序列**在 GX9 上都不成立**（2026-12-05 实测）。
固件层面：`AF/AE + PLAY + ↑`（`0x508`）在 GX9 里绑定的是**固件更新**，不是区域解锁。
详见 `archive/GX9-交接文档.md` §3.2。**别再试了。**

> ⚠️ 2026-12-06 补充：这个**三键**更新入口**现在也已失效**（事故），
> 按 `AF/AE LOCK`+`PLAYBACK`+`↑` 只会秒开机，不读包。
> 官方更新路径（回放模式）不受影响，见 `GX9-刷机路径与更正.md` §1。

---

## 5. 上游 NOVA 的关键情报

| 项 | 值 |
|---|---|
| 仓库 | `https://github.com/frxncyyy/nova`（MIT + Commons Clause，**不可转售**） |
| 支持机型 | 仅 GX80 / GX85 / GX7MkII，固件 1.2/1.3。**GX9 零命中** |
| 最新提交 | `a9cc1b0e` 2026-11-24 |
| 移植工具链 | `developer/tools/port13/`（v1.2→v1.3 的机械重写工具，**方法论可借鉴**） |
| V-Log L 实现 | `.nova-src/developer/src/looks.c` + `gen/mklooks.py`（42 字节 tone record） |
| Photo Style 改写 | `.nova-src/developer/src/pstyle.c`（`pstyle_install_curve`） |
| GX80 loader hook | `installer/project/loader/loader_v6_final.json` → `addr 0x1A8020`，`old fff781fc` |

**上游没有的东西**（GX9 必须自己想）：
- GX9 的任何地址
- GX9 的「挂载即执行」通路（GX80 有，GX9 未证实）

---

## 6. 接手后该做什么

### 6.1 先确认环境（1 分钟）

```bash
python gx9_analyze.py verify    # 应 25 通过 / 0 失败 / 5 未定位 / 1 运行期地址
python gx9_analyze.py consts    # 四个常量应全中
python tools/gx9_build.py trust # 验签信任链应通
```

### 6.2 重造产物（如果 `out/packages/` 为空）

```bash
# 旧路线（从卡读 loader）：
python tools/gx9_loader_blob.py emit out/GX9LDR.bin      # 184 字节 blob
python tools/gx9_patch.py build --stage1 --out out/packages/GX9_stage1.bin
python tools/gx9_patch.py build --blob out/GX9LDR.bin --out out/packages/GX9_full.bin

# 当前路线（链路验证包，一条命令全造 + 自校验）：
python tools/gx9_chain.py stage2        # → out/GX9CHAIN.bin + out/packages/GX9_lut.bin

# 验签
python tools/gx9_build.py verify out/packages/GX9_lut.bin
```

### 6.3 产物对照（**先看清刷哪个**）

| 包 | blob 内容 | 改动量 | 用途 |
|---|---|---|---|
| `GX9_stage1.bin` | 2 字节 `bx lr` | 68 B | 只验证「改包能刷能启动」 |
| **`GX9_lut.bin`** | **链路 7,600 B** | 7,668 B | **验证 hook→trampoline→image 通不通** |
| `GX9_full.bin` | 旧读卡 loader 184 B | 252 B | 从卡读 `a:\GX9LDR.BIN` |

> `GX9_lut.bin` 与 `GX9_full.bin` **互斥**（都改同一 A 站点）。

### 6.4 真正待办（2026-12-06 修订）

| # | 任务 | 需要相机 | 状态 |
|---|---|---|---|
| 1 | **三键入口已恢复；待机唤醒原因仍待查** | ✅ | 2026-12-08 恢复官方 `0x83F7905E` 后真冷启动 AF 灯亮；待机唤醒仍 ADC 未采样。见 `GX9-刷机路径与更正.md` §7.2 |
| 2 | ~~刷 `GX9_lut.bin` 验证链路~~ | — | 刷得进去，但它靠三键触发，目前不生效。**暂缓** |
| 2b | **auto 包：每次开机自动触发** | — | ✅ 已造好（`GX9_auto.bin`），**未刷**；见 `out/analysis-auto-trigger.md` |
| 3 | ~~载荷改成从卡读 `.cube`~~ | — | ✅ **已完成**（`GX9_cube.bin` + 等价性测试） |
| 4 | `fn_hook` | ❌ 纯静态 | ✅ 候选 `0x841715A2`（B 级，地址表 §6.8.4g） |
| 5 | `ui_hook` | ❌ 纯静态 | ✅ 新候选 `0x8419EDEC`（B 级，地址表 §6.8.4c） |
| 6 | `touch_hook` / `setup_hook` | ❌ 纯静态 | ❌ 未定位，判据见地址表 §6.8.4h |
| 7 | **新卡加载点 `0x8407D030` 的真机验证** | ✅（需真机） | ✅ **离线包已造 + 审计通过**：`GX9_ldrhook_stage1.bin`（转发桩）/ `GX9_ldrhook.bin`（204 B loader），均过项目公钥验签；差异只落在公钥/hook/桩或 blob。见 `out/analysis-ldrhook-p0.md`。待真机两步 |
| 8 | **显示冻结探针（P2）** | ✅（构建） / ⚠️（真机） | ✅ 离线构建通过（NDK clang，blob 1212 B，静态断言全过）：`port/gx9_swapprobe.c` + `.ld` + `tools/gx9_swapprobe_build.py`；⚠️ 最大风险：`0x843269A0` 只失效本核 icache，四核下换核可能仍跳桩。见 `out/analysis-swap-probe-plan.md` |
| 9 | **「签名全 0 被接受」复核** | ✅（已真机） | ✅ **调用链已定位**：回放 `0x83F6DCC2` / 三键 `0x83F7C072` → `0x84014F80` → `0x84027A6A` →（尾调用 `b`）`0x840275DA` → policy/SHA/ECDSA。**2026-12-08 真机：全零签名 + `0x0153` 实验包弹更新确认（未按是）**。两条分流线索（`size<0x200`、`r4[0]==0`）见 `archive/collab/回信-4.md` §1（本地）；**不据此恢复官方公钥**（单向门）。**2026-12-09 更正：ECDSA 失败是致命的；全零签名走 unsigned gate（`sig[0]==0 && [sl+0x68]!=0`）；`policy==1` 是另一条旁路。见 `out/analysis-ecdsa-sigzero-2026-12-08.md`** |

> 刷写入口已经有了（回放模式）。三键入口已于 2026-12-08 恢复
> （`GX9_auto_stage1_3key.bin`；`0x83F7905E` 回到官方 `bl 0x83F7BF94`；
> 真冷启动 + P 档 + **国行实测组合** AF 灯亮，读包/校验走通）。
> auto 包（`GX9_auto.bin`，hook 在 `0x83F79020`，**未刷**）仍是不依赖按键的功能触发方案。
> 项目当前状态：**刷写链路已通；三键入口已恢复；下一步是把 auto loader 做成启动完成后的两段式**。

**三键路径仍需解释的细节（入口已恢复；以下主要是待机唤醒/早期 ADC 的问题）**（详见 `GX9-刷机路径与更正.md` §7）：

1. `0x7F093080` bit5 和 `0x7F088010` bit2 各是什么信号。稳态下都是 0（放行），但读不到开机瞬间的值
2. 是否与 OW 区的事故残留有关（刷固件不会清掉这些残留）
3. `usb/gx9_gate_patch.py` 的字面量补丁能否绕过（从未发送过）

> 若还想做只读验证：`python usb/gx9_loader_probe.py probe` 确认链路，
> 读 RAM 数据请用**字面量里的低位地址**（不加 `0x80000000`）。此前用高位地址扫描撞上的「空洞」
> 是别名现象，连续扫描会挂 USB，两次事故见地址表 §8.0。
> **service mode 4 分钟自动关机，每 1–2 分钟点一下触摸屏保活。**

### 6.5 静态分析已挖尽的部分（别重复）

| 问题 | 状态 |
|---|---|
| event 0x304 何时发生 | ❌ 静态无法回答（msg `0x5B` 发送方未定位） |
| 写 hook 后 icache 是否生效 | ❌ 只能真机（刷得进去，但三键触发不了，暂时验不了） |
| LUT 轴序（a=Y?） | ❌ 四条判据全灭，见地址表 §8.1b |

### 6.6 每个发现都要落到地址表

更新 `GX9-地址表-v0.md` 时标注可信度（A/B/C），**不填猜测值**。
不可信的结论宁可写「未定位 + 已试过哪些判据」。

---

## 7. 用户偏好（重要）

- 用户要的是**完整 NOVA**，不是「只做 LUT」
- 已明确：**GX9 已有的功能跳过**
- 用户自己用，**不需要再提许可证**
- 用户要**结论和下一步**，不要反复问「要不要做」
- 说话直接，承认错误（本项目已有多处旧结论被推翻，用户会质疑）

---

## 8. 已验证可复跑的命令

```bash
# ---- 通用反汇编辅助（并行会话共用，别各写临时脚本）----
python gx9_analyze.py dasm 0xADDR [N] [--follow]  # 反汇编；--follow 走到函数末
python gx9_analyze.py lit 0xADDR [N]              # ★ 该范围所有 PC 相对字面量解引用值
python gx9_analyze.py x 0xADDR [LEN]              # 十六进制查看（带 u32 列）
python gx9_analyze.py hot [LO HI] [N]             # BL 目标热度排行（找高频 API）

python gx9_analyze.py verify                    # 地址表复验
python gx9_analyze.py consts                    # LUT 结构常量
python gx9_analyze.py builder                   # 调用链
python gx9_analyze.py holecheck 0x83E80160 0x83EA0000   # 洞引用证伪
python gx9_analyze.py sites                     # GX80 站点可匹配性
python tools/gx9_build.py trust                 # 验签信任链
python tools/gx9_build.py selftest              # 造包链自检
python usb/gx9_sdcheck.py hole                  # 洞运行期检查（需相机）
python usb/gx9_blobscan.py                      # blob 候选扫描（需相机）
python usb/gx9_gate_diag.py --send              # 三键路径只读诊断（需相机 service mode）
python usb/gx9_postflash_check.py --send        # 刷后只读核对：版本区 + 4 个 EEPROM 区（需相机 service mode）
python usb/gx9_pubkey.py --inspect              # 只读：当前验签公钥是官方还是项目（需相机 service mode）
```

### ⚠️ 最容易犯的错：PC 相对字面量手算错一位

`ldr rX,[pc,#imm]` 的字面地址 = **`(指令地址 + 4)` 按 4 对齐**，再加 `imm`。
手算错 2 字节就会得出完全错误的全局地址，进而把「无关结构」当成目标（本项目已发生过：
把 `0x06126B28+0xFBC` 误当成 `settings+0xFBC`）。

**一律用 `python gx9_analyze.py lit 0xADDR` 取值，不要手算。**