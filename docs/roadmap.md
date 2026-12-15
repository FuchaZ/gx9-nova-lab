# 路线与下一步

> 状态：**现行**（2026-12-15）。本文只排顺序；问题细节与判据见
> [`open-issues.md`](open-issues.md)，现状见 [`status.md`](status.md)。

## 1. 已完成（不再作为待办）

| 里程碑 | 结果 | 证据 |
|---|---|---|
| 卡载荷启动与安全闸门 | FUSE / SAFE / IDGATE；从 SD 卡启动 | 真机 |
| Luminol 风 UI | 7 个 L1 / 48 行 / 409 值；三级焦点；中文 | 真机；pages 198/0 |
| LUT 数据链 | 冷启动生效；S5L 17³ 四槽；强度 11 档；持久化 | 真机 |
| A 路线浮窗 | 8 行 × 34 px、玻璃 alpha、长按连续、`Fn2` 退出 | 真机 2026-12-14 |
| **LUT 浮窗（nova-gx9 v2）** | 长按 AF/AE 唤起、当前类别+OFF、选择即生效、±10% 强度、Fn2/DEL/Q.MENU 退出、SET 应用并收起 | 真机 2026-12-15（用户：完全符合预期） |
| **统一 SD 卡 S5L LUT（上限 64）** | 自带 56 条也为 S5L；浮窗上下/拨盘切表、强度/开关正常；首测自隐藏经 17³ 大块读取修复 | 真机 2026-12-15（用户：本轮完全正常；N7） |
| Fn2 退出 / 白屏守卫 | 不再弹 Q.MENU；菜单内重启不白屏 | 真机 + 守卫日志 |
| 冷启动唤起（O16） | navv29 在 entry 内重读 trailer；冷启动长按即可唤起 | 真机 2026-12-14 |
| 测试债 | pages 198/0、navv5 114/0、完整构建 EXIT=0 | 离线 |
| OpenVG P3 | 真 `eglQuerySurface` = `0x847F818C`，`dpy ∈ {1,2}` | 静态 A 级 |

## 2. 新路线（2026-12-15 深夜 迁移后）

**现行基座**：`xwx-maker/nova` 的 `nova-gx9` 分支 v12.0（`0x04758000` 固定链接、无自搬运；真机
NOVA GX9 v12.0，测试无 bug）。代码 worktree `../gx9-nova-gx9`（分支 `feat/lut-float`）。

**后续路线：在 nova-gx9 基座上结合 luminol**（2026-12-15 用户定）：

1. **LUT 浮窗**（先做）：读 `gx9-studio/src/gx9_ldr.c`（主循环/钩子）、`gx9_hud.c`/`gx9_ovl.c`
   （OSD 绘制）、`gx9_ui.c`（输入/菜单）→ 定接入点；参考 `port/gx9/navv4/nav_float.c`（8 行×34 px、
   `FGLASS`、10% 强度档、长按连续、Fn2 退出）。约束 image ≤ 224 KiB、`__bss_end ≤ 0x047df000`
   （v12 基线实测 6,240 B 距 `0x047df000`、10,336 B 距 `0x047e0000`；v2 实现后距 `0x047df000` 余 664 B）。
   - **接入点已定（2026-12-15）**：[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md)。
     渲染 = `gx9_hud_before()` 的 Live View 分支（custom HUD 带内叠加 / stock 按卡片矩形局部 blit，
     写 `incoming` OSD 层，不冻结交换）；按键 = `gx9_key_after`（长按唤起 / 吞 Fn2）+ `gx9_ldr_step`
     队列动作；LUT 数据 = `gx9_apply_lut_slot` / `gx9_step_film` / `g_cur_rec.strength` +
     `gx9_mark_recipe_edited` / `g_ldr.lut_enabled` + `gx9_sync_isp_state`；新增 `gx9_float.c/.h`。
     默认按 §6 推荐（长按 AF/AE 唤起、当前类别+OFF、选择即生效、(52,56) 卡片）。
   - **已实现并首测 → v2 修复（2026-12-15）**：v1（`10230b64…`，112,064 B）真机首测功能符合预期，但 `Fn2` 退出无效；
     v2 `GX9LDR.BIN` **112,176 B / `8448c9ae…`**，`__bss_end=0x047ded68`（距 `0x047df000` 余 664 B）——
     增 `DELETE/Q_MENU/PLAY` 与命令键 group D 退出 + 吞键到松开，`SET` 应用后自动收起；**v2 真机复核通过
     （2026-12-15 用户：完全符合预期）**。host `test_float` / `test_host` 与 `verify_gxld.py` PASS。记录
     [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) §7.6、
     [`out/hwlogs/20261215-lut-float-test1/README.md`](../out/hwlogs/20261215-lut-float-test1/README.md)。
   - **统一 SD 卡 S5L LUT（上限 64，2026-12-15 真机复测通过）**：借鉴旧路线 O14，LUT 统一为
     `A:\LUTS\1..64.S5L`（`NOVALUTS.BIN`/`.cube` 只作回退）；自带 56 条由
     `tools/nova_builtin_to_s5l.py` 导出为 `1.S5L..56.S5L`（每张 22,660 B；C 读取器逐条校验 56/56）。
     `gx9_s5l.c/.h` + `gx9_ldr.c` 统一扫描（UI 为 ★收藏 + 我的 LUT）；构建 `GX9LDR.BIN` 113,404 B /
     `1c1fb91e…`，`__bss_end=0x047de3a8`（余 3,160 B）；代码提交 `3365315`；首测自隐藏经 17³ 大块读取修复；
     **真机复测通过（2026-12-15 用户：本轮完全正常；N7 已闭环）**。详见
     [`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) §7.7。
2. **结合 luminol**：读 `analysis/luminol*.md` 的结论，判断 nova-gx9 基座上可移植的 luminol
   软件层模式。
3. 构建/真机：`gx9-studio/build.sh`（arm-none-eabi-gcc）+ `tools/verify_gxld.py`；SD 卡冷启动验证。

## 2b. 旧 navv 路线待办（已归档，2026-12-15 迁 nova-gx9 后不再执行）

### P0 · O18：Wi-Fi 连接卡死/复位

**状态（2026-12-15）**：根因已定位到 **payload 运行区**，不是 loader/keyhook 写法。同一条
keyhook 调用链放在 `0x04758040` 尾部正常；放在 payload C 代码（无回调/无 BSS/同栈）就重启。
`0x00A13000` 是 UPD 段表空洞，运行期（program BSS/堆、Wi-Fi/APU）归属未验证。完整矩阵见
[`analysis/o18-payload-region.md`](analysis/o18-payload-region.md)。

后续路线（待选）：

1. **A 根治：自搬运到运行时安全区 —— 已实现并真机部分验证（navv32/33，2026-12-15）**。VMA
   `0x04770000`（512 KiB）；`boot.S` 在 `0x00A13008` 拷贝 body / 清 BSS / 刷 cache / 跳 entry；
   **不改 loader、不重刷固件**。
   - **无 LUT 文件**：真机通过（`when=final frames=29 fframes=28 kh_n=1064`，
     `out/hwlogs/20261215-navv32-flight/`）。
   - **加 LUT 文件**：开机未按键即重启 —— **O19，未解**（`out/hwlogs/20261215-lut-reboot/`、
     [`analysis/lut-boot-reboot-2026-12-15.md`](analysis/lut-boot-reboot-2026-12-15.md)）。
     navv29 + 同一套文件正常（`frames=156 apcalls=689`）。已排除：apply 写路径（`LUTAPPLY=0` 仍重启）、
     entry 栈深（navv33 栈 176→160 仍重启）、语言包、S5L 流式（entry 内 0 次调用）、exFAT（格式化后仍重启）。
   - 未测二分：`FLOAT=0`（跳过浮窗预读）；还原压缩项（S5L 流式 / `BAND_H`）；换 VMA 到 `0x04758000`；
     entry 内 breadcrumb。
   - 镜像：navv33 `cda844d5…`（261,372 B）；navv34b DIAG `1d7b2e50…`（261,420 B，卡上现行）；
     卡包 `out/card-reloc-lut-20261215/`、`out/card-navv34-diag-20261215/`。
   - navv34 DIAG 已飞（`out/hwlogs/20261215-navv34-diag/`）：entry 完整到 quiet 分支末尾并写日志
     → 重启点在 `return V_QUIET` 之后；旧序 `cnryc=1` 为自污染假值。
   - navv34b 首趟（`out/hwlogs/20261215-navv34b-flight/`）：**仍重启**（entry 再次到 quiet 分支
     `log_entry()`）；`cnry*` 全零 = 拔电池 ≥ 10 s 清掉 RAM 后的 dead record。
   - navv34b 第二趟（不拔电池/软关机，`out/hwlogs/20261215-navv34b-soft/`）：**仍重启**；
     `cnry*` **仍全零** → 尾部 RAM 记录不跨重启/软关机保留（方案作废）。**下一步：卡上 CFG 已改
     `FLOAT=0`**（O19 二分①，跳过浮窗预读 8 次 `nav_lut_table`；镜像仍 navv34b）：不重启 → 浮窗
     预读嫌疑；仍重启 → 排除，转二分②/③。
   - FLOAT=0 趟（`out/hwlogs/20261215-float0-flight/`）：**仍重启**；`NOVAHOLD.LOG` **0 字节**
     （`p_file_write(LOG_PATH)` 截断后没写完；FLOAT=1 时都写完 4871 B）→ 死点移到写 LOG 中途。
     已写卡 navv34c `a62f35e9…`（261,468 B，CFG 保持 `FLOAT=0`；+ `dbg_stage()` 写
     `a:\NOVADBG.TXT` 卡 breadcrumb，跨重启保留）待飞定位 stage（'4'/'5'/'6'）。
   - navv34c 趟（`out/hwlogs/20261215-navv34c-flight/`）：`NOVADBG.TXT='6'`、日志 4871 B（`fl=0`、
     `lutn=12 lutsel=5`、`apcalls=3`）→ entry 走完 stage 1→6 后重启；同 `FLOAT=0` 上趟 0 字节 vs
     这趟 4871 B → **时序竞态**。排除浮窗预读。**已写卡 navv35 `8b251539…`（VMA 移到
     `0x04759000`，CFG 回 `FLOAT=1`；改 `nova_payload_gx9.ld`/`check_navv4.py`/`test_navv4_reloc.py`）**
     待飞：不重启 → 地址段假设成立；仍重启 → 排除该段，转还原压缩项。
   - navv35 趟（`out/hwlogs/20261215-navv35-flight/`）：**仍重启**；`NOVADBG.TXT='4'`（stage4 后、
     stage5 前）、`NOVAHOLD.LOG` 0 字节 → **VMA 移到 `0x04759000` 不修好**（地址段假说削弱）；死点
     在 entry 中段且随趟变化（时序竞态）。下一步待用户选择：回 navv29 基线 / 最短 entry CFG /
     还原压缩项 / 转 luminol 其它部分。
   - **2026-12-15 决定（用户）**：换实现 —— 迁到 `xwx-maker/nova` 的 **`nova-gx9`** 基座
     （loader 直载 `0x04758000`、无自搬运），再在其上做我们的 LUT 浮窗。迁移清单见
     [`operations/nova-gx9-migration.md`](operations/nova-gx9-migration.md)；本地已备
     `GX9__V15.bin`（e74d9bc9…）、SD 包（`out/card-nova-gx9-v12/`）、`GX9F_policy1.txt`。
2. **B 临时：Wi-Fi 安全模式**。`PERSIST=0`、不装常驻钩子；已验证 Wi-Fi 正常。
   代价：菜单 / AF-AE 唤回 / LUT 常驻功能受限，只能连 Wi-Fi 前使用。
3. **C 已实现（navv31，待 1 趟）**：`CANARY=1` 的尾部 stub 每次 key scan 读四个 payload
   字并记录 `cnryc/cnryg/cnryst`。`cnryg>0` = 覆盖（机制升 A）；`cnryc>0 && cnryg=0` =
   未被覆盖；`cnryst=1` = 读本身 fault。只改卡。
4. **D 外部路线（2026-12-15 更新：已有现成 GX9 实现）**：`xwx-maker/nova` 的 **`nova-gx9` 分支**
   （release v9.0 / v12.0）是 GX9 v1.5 的 NOVA 菜单，走 `hoangphi01/novax9` 的持久化引导 loader
   （`0x047e0000`）：读 `A:\GX9LDR.BIN` → `0x04758000`、12 字节 GXLD 头、跳 +0x0C；**无自搬运**
   （payload 105,868 B，UI/LUT 在卡上 NOVAUI.BIN / NOVALUTS.BIN）。首次需 EEPROM policy 解锁 +
   刷 `GX9__V15.bin`。详见 [`analysis/nova-gx9.md`](analysis/nova-gx9.md)。与我们的 ABI/安装链不兼容。

判据：修复后 **Wi-Fi 连接不卡死/不重启，且菜单/LUT 钩子仍可用**；每次只改一个维度。

### P1 · B 路线飞行准备

1. **先修 B7**：FHOOK 跳板（`0x03E9F0E4`，28 B）与 KEYFILTER thunk（同址，8 B）重叠。
   给 FHOOK 找新槽或让 keyfilter 迁址；安装前断言对方未占用。
2. **配置 A**：`GAPIPROBE=1 GAPIVG=1 GAPISURF=1 VGCLEAR=1 VGSOLID=1 GPXPROBE=1
   VGMIX=1 FDLPROBE=1 FHOOK=0` —— 看对焦框是否恢复、`blitms`、`fg1/fg2/fg3`。
3. **配置 B**：`FHOOK=1 FHDRAW=180` —— 顶部 48 行琥珀带是否稳定；`fhf/fhr/fhp`。
4. **配置 C**：`FHOOK=1 FHDRAW=0` —— 钩子活着但画面不变（基线）。

飞行说明与回退：[`analysis/flight-fhook.md`](analysis/flight-fhook.md)。

### P2 · B 路线收口

| 顺序 | 任务 | 判据 |
|---|---|---|
| 1 | 解决 P1 闪烁 | present 前写 front 稳定；或站点后移到二次 blit 之后 |
| 2 | 解决 P2 对焦框 | 读 `osdst/osdarm`；`OSDOFF=0` 与 `=1` 对照 |
| 3 | FDL 封装链接 | FDLPROBE 定型参数形状后链接 `s5_fw_fdl_gx9.c` |
| 4 | 卡片 VG 图元化 | 把 `nav_float_draw` 的 CPU raster 换成 VG 图元（M2） |
| 5 | alpha<255 | `VGSOLID=1` 对照；或接受不透明卡片 |
| 6 | 第二 OSD 平面（可选） | 若 FHOOK 仍闪，做只读探针 |

### P3 · 债务与边界

- O2 串键真机复核（`KEYFILTER=1` 拨盘两方向）。
- O17 `NOVAUI.CFG` store 失败：按短读/EOF 语义复现，不 fork navlib 写文件。
- O9 死代码：`nav_camset.c` 未链接、`code_patch.c` 无调用者；清理或接上。
- O10 语言包 95% 满：删 22 条不可达译文可降到 ~69%。

## 3. 明确不做

| 不做 | 原因 |
|---|---|
| 相机页 0/9 真读真写 | 参考实现的特性，本仓库未复验；需要时单独做特性级移植 |
| 写 NAND / `0x0F000000+` | 禁区，可能变砖 |
| 把参考实现的结论当“已验证” | 只作参考/据称，必须用本机门禁复验 |
| 商业分发 | 上游 `frxncyyy/nova` 为 MIT + Commons Clause（禁止销售）；本仓库与 `nova-gx9` 分支为 AGPL-3.0 |
| 一键刷机工具 | 风险不可控；本仓库只提供可复验步骤 |

## 4. 决策原则

1. **先切开变量，再做修复**：一次只改一个维度（载荷有无 / CFG 一键 / 固件版本）。
2. **显示钩子里不做卡 I/O**：既有事故教训（插卡即重启）。
3. **失败关闭**：站点原字校验、槽自检、读回；失败只记录，不把相机带下水。
4. **A 路线可用就不阻塞**：B 路线是升级项，不牺牲当前可用的浮窗。
5. **结论分级**：A（逐字节/真机）、B（结构吻合）、C（推断）；C 不进 `status.md` 的已验证表。

## 5. 下一趟上机清单（模板）

```text
[ ] 备份卡上 GX9LDR.BIN / NOVAHOLD.CFG / NOVAHOLD.LOG
[ ] 写新镜像后回读 sha256
[ ] 拔电池 ≥10 s（需要冷启动语义时）
[ ] 记录：开机方式、是否冷启动、是否连 Wi-Fi、菜单/浮窗动作
[ ] 取回 out/hwlogs/<日期>-<批次>/ 并写 README
[ ] 更新 status.md / open-issues.md / CHANGELOG.md
```
