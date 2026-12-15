# 当前未解问题（唯一清单）

> 状态：**现行**（2026-12-15 深夜更新）。这是“现在还卡在哪”的唯一入口；
> [`status.md`](status.md) 只写状态摘要，细节与判据在这里。
>
> 更新规则：每解决一项就把状态改成 ✅ 并附证据（日志字段或报告链接），不删行；
> 新问题按 `O<编号>` 追加。**外部项目（参考实现/同类型/社区分享）的结论不能直接进“✅ 已验证”**。
>
> **2026-12-15 深夜**：项目已迁到 `nova-gx9` 基座（见 `status.md` §0）。O18/O19 及下表
> navv 路线条目**已归档**，不再作为现行路线待办；现行路线的未解/待观察项见紧接的
> “现行路线（nova-gx9 基座）”小节（N1–N7）。

## 现行路线（nova-gx9 基座，2026-12-15 起）

> 现行基座 = `xwx-maker/nova` 的 `nova-gx9` v12.0（应用层）+ `hoangphi01/novax9` 引导层；
> 我们的 LUT 浮窗 v2 已真机通过（[`analysis/lut-float-nova-gx9.md`](analysis/lut-float-nova-gx9.md) §7.6）。
> 旧 navv 的 O1–O19、B1–B9 表在下方保留为历史。

| ID | 问题 | 现状 | 下一步 / 判据 |
|---|---|---|---|
| **N1** | **BSS 余量紧** | v2（真机）：`__image=0x04758000..0x04773630`，`__bss=0x04773630..0x047ded68`，距 `0x047df000` 仅 **664 B**（距 `0x047e0000` 4,760 B）。**2026-12-15 统一 S5L 构建**：`GX9LDR.BIN` 113,404 B / `1c1fb91e…`，`__image=0x04758000..0x04773afc`，`__bss=0x04773afc..0x047de3a8`，距 `0x047df000` 余 **3,160 B**（距 `0x047e0000` 7,256 B；`MAX_LUTS 96→64` + 复用 `g_nlut_raw_buf`/删 `g_cube_tmp_table`，`g_cube_paths` 扩至 64 槽）。约束 `__bss_end ≤ 0x047df000`、image ≤ 224 KiB。**2026-12-16 纯自定义 + 浮窗/HUD + 水印中文回退构建（真机验证通过）**：`GX9LDR.BIN` 106,592 B / `c55b8ddd…`，`__image=0x04758000..0x04772060`，`__bss=0x04772060..0x047dc708`（距 `0x047df000` 余 **10,488 B**、距 `0x047e0000` 余 14,584 B） | 后续加功能前先评估/压缩；保持 `verify_gxld.py` 通过 |
| **N2** | **EVF/HDMI 非 1:1 不显示浮窗** | `gx9_get_disp_geom().is_1to1 == 0` 时 gate 掉：仍可长按唤起/按键/退出，只是不绘制 | 需要时按卡片矩形做缩放 blit（不能整带缩放 blit） |
| **N3** | **stock Live View 退出清理的边角** | 关闭时清两片 OSD 卡片矩形（会抹掉矩形内原生 OSD，等固件重绘）；task 清 front 与 present 有理论竞态；v2 真机“无残留”已过，未在 EVF/高速场景专项压测 | 若出现残影：评估退出后前几帧在 hook 内清；对照 custom HUD 开/关 |
| **N4** | **结合 luminol 的软件层移植** | 下一路线，尚未开始；12-15 已有 M1–M6 缺口盘点（[`analysis/luminol-gaps-2026-12-15.md`](analysis/luminol-gaps-2026-12-15.md)）；旧 navv 的 B 路线经验已归档 | 按 [`roadmap.md`](roadmap.md) §2 选可移植模式在 nova-gx9 上做；真机结论进 `status.md` |
| **N5** | **自动亮度下菜单微闪（外部反馈）** | novax9 作者在 issue #3 报告：方向键/拨盘切菜单时轻微闪烁，固定手动亮度不闪；属**外部参考、未在本机复验**。我们现行 nova-gx9 路线尚未做受控观测 | 记录为待观察；如在本机复现，先固定亮度对照，再定位背光/亮度例程（未验证前不写寄存器） |
| **N6** | **原生叠加层清理（外部分享）** | novax9 issue #3 分享“过缓冲屏（按键 replay MENU/Q.Menu/Photo Style）让固件自己卸掉 AF 框/水平仪/直方图”：零显示寄存器写、LCD/EVF 兼容、按 `screen-id` 闭环；属**外部参考、未在本机复验**。现行 nova-gx9 菜单打开时已有原厂叠加层屏蔽逻辑，浮窗走 OSD 叠加，不依赖 OSDOFF | 如后续在 stock Live View 下需要更干净地清原生 AF 框，可在本机复验该方案（未复验前只写“参考”） |
| **N7** | **统一 SD 卡 S5L LUT（上限 64）** | ✅ **已闭环（2026-12-15 真机复测：用户“本轮完全正常”）**。LUT 上限 **64**；所有 LUT 统一为 `A:\LUTS\1..64.S5L`（`NOVALUTS.BIN`/`.cube` 仅无 S5L 时回退）；自带 56 条由 `tools/nova_builtin_to_s5l.py` 导出为 `1.S5L..56.S5L`（C 读取器 `ok=56 fail=0`）；`gx9_s5l.c/.h` 移植 + UI（★收藏 + 我的 LUT）；构建 `113,404 B / 1c1fb91e…`、`__bss_end=0x047de3a8`（余 3,160 B）；提交 `3365315`。首测（`0989925c…`）切表后浮窗自隐藏 → 旧 S5L 逐行小读超 3 s 看门狗 → 17³ 大块读取修复（备份 `../_backups/_card_pre_s5l_fastread_20261215/`、快照 `out/card-s5l-unified-20261215/`）；**复测通过** | —（保留：单槽缓存 A→B→A 重读约 22.6 KB；4 槽缓存需再腾约 8.7 KiB BSS，暂缓） |

## 历史：旧 navv 路线（已归档，2026-12-15）

| ID | 问题 | 现状 | 下一步 / 判据 | 归属 |
|---|---|---|---|---|
| **O1** | **上一趟遗留的钩子能不能自愈** | ✅ 已闭环（留档）。判据改成 `stale=` / `prevopen=`：带卡开机时 `left` 必然是 0，因为旧钩子在 entry 之前就自己让位了。证据 2026-12-13 02:07 flight 18：`when=install stale=1 prevopen=1 left=0 fail=0`，且菜单/键/LUT 正常 | — | 本线 |
| **O2** | **疑似串键** | 已定位到默认 `MUTE_MASK` 与组 B 拨盘位冲突（`0x8` 既是 `K_UP` 又是转盘 2 的负方向），已在 `0015` 修正（组 B 不再清拨盘 nibble），**真机未复核** | `KEYFILTER=1` 下拨后盘左右各 10 档：两个方向都响应；日志 `kffired` 涨而 **`kfcleared` 不随拨盘涨** | 本线 |
| **O3** | **菜单内重启白屏** | ✅ **已修复（留档）**。根因：菜单开着关机后上一趟的 OSD 钩子留到下一次开机，并在载荷重新进入之前动了显示路径（[报告](../archive/out/analysis-white-screen-osd-leftover-2026-12-13.md)）。修复 `f741f9e0`（`0017`，新开机守卫）。证据：十份异常日志九份 `apst=-1`；只把 `OSDOFF` 改成 0 后 4/4 不白屏、原版 1/1 白屏；白屏时拍的照片正常；修复后八趟不白屏，其中 flight 18 捕到守卫触发（`prevopen=1 stale=1 left=0`，取景正常） | 仍待分辨：是"开机期间 armed 的过滤器改记录"还是"第一次交换重放旧记录"——两者被一起删掉，不影响结论 | 本线 |
| **O4** | **唤回（AF/AE）后 OSDOFF 不重装** | **有意**：`nav_reopen` 在按键任务里装 OSD builder 有锁 0x13 死锁风险，所以唤回后 `osdst=255`，相机的水平仪/直方图会回来，直到下次插卡 | 若必须"唤回也保持 OSD 关闭"，要改成非按键任务路径（待设计） | 本线（取舍） |
| **O5** | **`119daf95` 未上机** | ✅ 已闭环（留档）。相对上机通过的 `a5a1f433` 多的两处（`rbad` 只审计本趟装过的站点、CFG 超长闸门）已随 `f741f9e0` 上机：2026-12-13 01:51 的日志 `rbad=0`、`cfgover=0`、`fail=0` | — | 本线 |
| **O6** | **LUT 多表切换** | ✅ **已闭环（用户 2026-12-13 反馈“一切生效”）。** 0027 的 4 个 S5L 槽可切换； `navv10` 日志 `lutn=5`（1 条 GR-HI + 4 个 cube 槽）、菜单切到 `lutsel=2`，说明列表/选择链路正常；但 `apst=-5 apcalls=0 apwrite=0`——安装时 prepare 判成 0，apply 钩子没装，切换只改内存。`0026` 已修：钩子即使没表也先装 + entry 重试；`0027` 的 S5L 槽同样走这条选择链路；真机已确认。 | 真机已确认：`apprep=0`、`apwrite` 增长、画面按 S5L 变化 | 本线 |
| **O13** | **LUT 选择持久化（`NOVAUI.CFG` 不更新）** | ✅ **已闭环（用户确认“一切生效”）。** 卡上 `NOVAUI.LUT` 已保持 `LUTSEL=5`；store `NOVAUI.CFG` 仍失败，另见 O17。 2026-12-13 上机：`lutsel=2` 但 `NOVAUI.CFG` 仍 `LUT_IDX=1`；同趟 `NOVAUI.LUT` 的 `LUTSTR=4` 写入成功。`0026` 把选择同时写进 `NOVAUI.LUT`（`LUTSEL=`，启动优先读它），store 写入加一次重试并新增 `nsave/nfail/npend/nofile` 诊断 | 真机已确认 `LUTSEL=5` 保持；store `NOVAUI.CFG` 失败另见 O17 | 本线 |
| **O14** | **LUT 切换卡顿（33³ `.cube` 同步解析）** | ✅ **已闭环（用户确认 S5L 切换生效）。** 每次切到 `.cube` 在菜单/显示钩子里同步读 1 MB、解析 35,937 行；单槽缓存使 A→B→A 重读 A。`0027` 改为 S5L1 17³（22,660 B：64 B 头 + 19,652 B Direct-YCbCr 表，取 729 点）+ 4 槽缓存；S5L 标题进菜单。GX9-delta 烘焙与现行 9³ 表 maxdiff=1。卡上当前 `00a8b62f…` + `LUT00..03.S5L`（回滚 `_card_pre_cold2_20261213/`） | 首次切某张只短暂读 ~20 KB；A→B→A 无读卡；`luterr=0`；菜单显示 GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600 | 本线 |
| **O15** | **Fn2 退出同时唤起相机 Q.MENU** | ✅ **已闭环（用户 2026-12-13 确认修复）。** keyfilter 原来在 `nav_release_all()` 里立即恢复，相机可能看到同一次 Fn2；现在退出时缩窄为只清 Fn2 并保持到键松开 +150 ms，由驻留键钩释放；group D 也只清 Fn2（功率/快门不动）。日志新增 `kfg=` | 退出菜单不再弹 Q.MENU；`kfg=1` 短暂出现后回 0；新按 Fn2 仍能正常开 Q.MENU | 本线 |
| **O16** | **首次插卡冷启动无法唤起（0028 未解决）/ 偶发死机** | ✅ **已闭环（2026-12-14 navv29 真机确认）：冷启动后长按 AF/AE 即唤出 LUT 浮窗与菜单；日志 `when=install verdict=QUIET-READY`（无 `when=badseal`）。** 真因：冷启动首读后 trailer 40 B 不在 RAM（`when=badseal v=1 av=258996 sz=258956 t=1`）→ 旧代码静默 `return 0`；`navv29` 在 `vrc==NO_TRAILER && avail==gx[1]+40` 时用 `p_file_read` 重读一次镜像再 verify。`test_navv4_gate.py` 加 G7 → 37/0；静态 562/0；镜像 259,008 B `9bac30be…`。现场 `out/hwlogs/20261214-navv29-flight/` | 已闭环；保留 `G7` 回归 | 本线 |
| **O17** | **`NOVAUI.CFG` store 读/写失败** | 2026-12-13 日志 `nofile=1 nfail=8 npend=1`；`0028` 卡上 `NOVAUI.CFG` 仍 `LUT_IDX=1`（MANIFEST-post 20:04）。LUT 选择靠 `NOVAUI.LUT` 的 `LUTSEL=` 保持；接口页四个设置暂无可靠持久化 | 只读复现 `read_card` 的 EOF/短读语义；不要 fork navlib 的写文件 | 本线 |
| **O18** | **Wi-Fi 连接卡死/自动重启** | **根因已定位（2026-12-15，行为 A / 机制 B）：payload 运行时内存 `0x00A13000` 在 Wi-Fi 启动后不可安全执行。** 同一条 keyhook 调用链放在 `0x04758040` 尾部正常，放在 payload C 代码（即使禁用回调、无 BSS 访问、同栈）就卡死/重启；loader 读卡、entry 首次运行、keyhook 回调、relay 地址、额外栈均已排除。`0x00A13000` 是 UPD 段表空洞，运行期（program BSS/堆、Wi-Fi/APU）归属从未验证（`memplan.py` U1/U3、`addresses.md` §6.0）。完整证据矩阵见 [`analysis/o18-payload-region.md`](analysis/o18-payload-region.md)。**canary 探针已实现（navv31，`CANARY=1`，只改卡）**：尾部 stub 每次 key scan 读四个 payload 字并记录 `cnryc/cnryg/cnryst`，把“覆盖 vs 读到旧值 vs 读 fault”分开。 | **真机（2026-12-15）**：navv32 自搬运（VMA `0x04770000`）在**无 LUT 文件**时正常（`frames=29 fframes=28 kh_n=1064`，`out/hwlogs/20261215-navv32-flight/`）；**加 LUT 文件后开机未按键即重启（见 O19）**。**待选路线**：① ✅ **navv32 自搬运已实现（待真机）**：VMA `0x04770000`（512 KiB，LMA 仍在 `0x00A13000`）；`boot.S` 在 Wi-Fi 前拷贝/清 BSS/跳 VMA；不改 loader、不重刷固件；image 261,372 B，`_end=0x047E10C8`（余 61,240 B）。待一次真机：Wi-Fi 后不重启 + 菜单可唤起；“插件区覆盖”非官方行为（C 级），建议后续把 canary 扩到 `0x04770000` 首/中/尾升 A；② `PERSIST=0` Wi-Fi 安全模式；③ ✅ **canary 工具已实现（navv31），待 1 趟真机**；④ 改走 xwx/novax9 路线（ABI/固件链不兼容，不保证）。 | 本线 |
| **O19** | **navv32/navv33 自搬运 + LUT 文件 → 开机重启** | navv32（VMA `0x04770000`）在无 LUT 文件时正常；加 `NOVALUTS.BIN`/`LUT00..03.S5L`/`NOVAUI.LUT`/`NOVAUI.CFG` 后，开机未按键即重启（entry 写完日志 `when=install verdict=QUIET-READY lutn=12 lutsel=5` 后）。已排除：apply 钩子写 section（`LUTAPPLY=0` 也重启）、entry 栈深（navv33 栈 176→160 B 也重启）、语言包（navv29 同包正常）、S5L 流式（Unicorn entry 0 次调用）、exFAT（相机格式化后仍重启）。**navv29 `9bac30be…` + 同一套卡文件正常**（`frames=156 apcalls=689`）。证据 `out/hwlogs/20261215-lut-reboot/`；分析 [`analysis/lut-boot-reboot-2026-12-15.md`](analysis/lut-boot-reboot-2026-12-15.md)。**navv34 DIAG（2026-12-15）**：`0x047580C0..` 尾部 RAM 记 stage（1..6）与心跳（`+0x30` keyhook wraps、`+0x34` apply probes），下次 entry 读出 `cnryc/cnryg/cnryst`。旧序构建日志 `out/hwlogs/20261215-navv34-diag/`：`when=install verdict=QUIET-READY`，`cnryc=1` 为自污染假值（写记录在 `canary_prev()` 前）→ 本趟实写 stage 5、F0=3、F4=2；**读数据表明 entry 已跑完 quiet 分支并写日志，重启点在 `return V_QUIET` 之后**。已修并重建 **navv34b `1d7b2e50…`（261,420 B，已写卡）**：读前/写后顺序修正 + quiet 返回前补 `stage=6`；**首趟已飞（`out/hwlogs/20261215-navv34b-flight/`）**：仍重启（entry 再次到 quiet 分支 `log_entry()`），`cnry*` 全零 = 上轮流程拔电池 ≥ 10 s 清掉 RAM 后 `canary_prev()` 的 dead record（magic 不符 → 全零）。**第二趟（不拔电池/软关机，`out/hwlogs/20261215-navv34b-soft/`）**：仍重启（`apcalls=4 apbl=4`），`cnry*` 仍全零 = dead record → 尾部 RAM 记录不跨重启/软关机保留（RAM 记录方案作废）。下一步：卡上 CFG 已改 **`FLOAT=0`**（O19 二分①，跳过浮窗预读 8 次 `nav_lut_table`，镜像仍 navv34b），待飞：不重启 → 浮窗预读嫌疑；仍重启 → 排除。**FLOAT=0 已飞（`out/hwlogs/20261215-float0-flight/`）**：仍重启，`NOVAHOLD.LOG` = **0 字节**（`p_file_write(LOG_PATH)` 截断打开后没写完；FLOAT=1 时都写完 4871 B）→ 死点移到写 LOG 中途。已写卡 **navv34c `a62f35e9…`（261,468 B，CFG 保持 `FLOAT=0`）**：每 stage `dbg_stage()` 覆盖写 1 字节 `a:\NOVADBG.TXT`（卡上 breadcrumb，跨重启保留）。**navv34c 已飞（`out/hwlogs/20261215-navv34c-flight/`）**：`NOVADBG.TXT='6'`、日志 4871 B（`fl=0`、`lutn=12 lutsel=5`、`apcalls=3`）→ entry 走完 stage 1→6 后重启；同 `FLOAT=0` 上趟 0 字节 vs 这趟 4871 B → 重启是**时序竞态**。已排除浮窗预读。**已写卡 navv35 `8b251539…`（261,468 B，VMA 移到 `0x04759000`，CFG 回 `FLOAT=1`）**；**navv35 已飞（`out/hwlogs/20261215-navv35-flight/`）**：仍重启，`NOVADBG.TXT='4'`（stage4 后、stage5 前）、`NOVAHOLD.LOG` 0 字节 → **VMA 移位不修好**（地址段假说削弱），仍是 entry 中段被异步重启（时序竞态）。已排除：浮窗预读、apply 写路径、entry 栈深、语言包、exFAT、VMA 段（`0x04770000` vs `0x04759000`）。下一步待定。 | 未测二分：① `FLOAT=0`（跳过浮窗预读 8 次 `nav_lut_table`）；② 还原压缩项（S5L 流式 / `BAND_H` 48）；③ 换 VMA 到 `0x04758000`；④ ~~entry 内加 breadcrumb~~ 已做（navv34）；现聚焦 `entry` 返回后路径。 | 本线 |
| **O7** | **相机页 0/9 真读真写不在本线** | 明确边界：那是参考实现 navv10/11 起的特性，本仓库**未复验**，`navv4` 不含写入相机的路径 | 若要：从参考实现做特性级移植 + 用我们的门禁证明 | 边界 |
| **O8** | **pix_guard 的边角** | 唤回路径直接 `latch()`、AWAY 唤醒时 `composed` 仍为 1 ⇒ 两处不采样；`PIXRETRY` 默认 300 > `PG_FORCE_AFTER` 8 ⇒ fail-closed 分支不可达 | 观察 `pix=`/`pixt=`/`pixf=`；若要 fail-closed 生效需把 `PIXRETRY` ≤ 8 | 本线 P3 |
| **O9** | **死代码/未接线** | `nav_camset.c` 不在链接行（全部 `verified 0`）；`code_patch.c` 无调用者；`CODE_PATCH_ALL_CORE_ICACHE 0`（只刷本核 I-cache） | 清理或接上；接上前不要把它算作能力 | 本线 P3 |
| **O10** | **语言包余量** | 包 62,256 B / 上限 65,536（**95% 满**）；其中约 **17.8 KB 是不可达译文**（22 条），且加载器只做头级校验、未校验 pool/glyph 内部偏移 | 删死译文可降到 ~69% 并允许 wght 400；loader 内部偏移校验需要一份损坏包做负控 | 本线 P3 |
| **O11** | **卡卫生（环境，不是代码）** | exFAT 报 `Full Repair Needed` / 相机挂载卡死（写卡符号常转 + 画面冻结）已有先例（参考实现 12-12 20:15 记录） | 拔卡前**安全弹出**；卡在相机里重新格式化；卡死时 关机 → 拔电池 → 拔卡 | 环境 |
| **O12** | 参考实现 navv41 的 CFG 截断 | **已闭环**：我们的缓冲 1024（可用 1023），卡上 370 B；`0016` 加了超长闸门 | — | 记录 |

> O16 已由 navv29 闭环；调研原文归档在
> [`archive/docs/analysis/O16-首次插卡冷启动菜单调研.md`](../archive/docs/analysis/O16-首次插卡冷启动菜单调研.md)。

## B 路线（OpenVG）增补（2026-12-14）

> 详见 [`analysis/OpenVG路线-总览-2026-12-14.md`](analysis/openvg.md) 与
> [`analysis/FHOOK-FDLPROBE-飞行说明-2026-12-14.md`](analysis/flight-fhook.md)。
> 以下为新增项；原 O1–O17 的状态不变。

| ID | 问题 | 现状 | 下一步 / 判据 |
|---|---|---|---|
| **B1** | **闪烁（P1）** | **静态已定位一层**：present 在 flip 等待（`0x847F3454` 的 `bl 0x847F420A`）之后还有两次 `bl 0x847F2ED6`（`0x847F3468`、`0x847F34B8`），把行数据 blit 进同一 surface 的 `[surf+0x2c]`。挂在 `0x847F3454` 之前的 FHOOK 可能被这两次 blit 覆盖 | 下一趟 B2 既验证 P1，也验证这条静态结论：带稳定 → `[surf+0x2c]` 不是 front；带消失/闪 → 站点移到 `0x847F34C8` 之后，或钩 `0x847F2ED6` 调用点。另：`blitms=7` 已证 VGMIX 是慢拷贝 |
| **B2** | **对焦框消失（P2）** | **静态否证“VG 状态”假设**：AF 框走 `0x847F2F3E`（浮点 2D 引擎 + `0x8480A3C6`），反汇编里**没有 EGL/VG 入口**；`nav_vg_state` 的 13+4+2 与它看不到因果链。新嫌疑：`OSDOFF=1`（关 OSD 平面）或 `VGMIX` 覆盖 240 行。**真机 12-14 D 趟**：菜单弹出 ✅，但操作者报告 OSDOFF 疑似失效、菜单内触摸对焦与原机按键仍生效——需 `osdst/osdarm/kfmask/kffired` 判读 | 先读 D 趟日志：`osdst=0 && osdoff=1` 说明装上了，失效是 applier 被固件重放覆盖；`osdst!=0` 是安装失败。按键若只涉及 Q.MENU/DISP/PLAY，属默认 `MUTE_MASK` 不覆盖（设计），不是回归 |
| **B3** | `eglQuerySurface` 返回 0/0（P3） | ✅ **已解（静态，A 级）**：`0x847F8104` **不是** querySurface（2 参数、销毁类）；真正 4 参数实现在 **`0x847F818C`**（`EGL_WIDTH 0x3057`→`[surf+0x30]`，`EGL_HEIGHT 0x3056`→`[surf+0x2c]`）。两者都要求 `dpy ∈ {1,2}`，真机传 `dpy=0` 必然被拒 | 改用 `0x847F818C` + `dpy=1`；或继续用 record 的 `w/h/stride`（不阻塞） |
| **B4** | alpha<255 合成（P4） | 只在 alpha=255 验证 | `VGSOLID=1` 对照；或接受不透明卡片 |
| **B5** | **测试债**：页面测试旧模型 | ✅ **已清（2026-12-14）**：`test_navv4_pages.py` 重写为 12 数据页 / 7 rail / 行组 / Colour 子页，**198/0**；`test_navv5_pages.py` 重写，**114/0**；完整构建 **EXIT=0**。novahold 的 unicorn 像素 oracle 仍固定 pre-Luminol 720×480 页面，已从 navv4 门禁移出（新 `test_navv4_novahold_nonpixel.py` 只跑 repair/idxflip，2/2） | — |
| **B6** | FDL 接口 | layout/draw 已逆向，三个全局已定位；**草案封装已写**：`port/gx9/luminol/s5_fw_fdl_gx9.{c,h}` + host **55/0**，50 B 上限、RAM-only probe（拒绝 `0x0F000000+`），**未链接镜像**；参数形状仍为 [C] | 配置 A 读 `fg1/fg2/fg3` 定型；再决定链接 |
| **B7** | **FHOOK 与 KEYFILTER 槽位冲突（阻塞 B2）** | **A 级**：`PRESENT_STUB = 0x03E9F0E4`（28 B，`stubp.S`）与 `KF_THUNK = 0x03E9F0E4`（8 B，keyfilter）**完全重叠**；entry 安装顺序是 `fhook_install()`（3881）先、`keyfilter_install()`（3896）后，keyfilter 的 8 B 会覆盖 stubp 的前 8 B —— present 站点会跳进 `kf_entry`/`record_writer`，行为错乱。反过来 keyfilter 先装则被 28 B 覆盖 | **B2 在修好前不能飞**：给 FHOOK 找新槽（`sites.h` 提到 104 B 新槽，需 `holecheck`），或让 keyfilter thunk 迁址；两者必须互斥检查（安装前断言对方未占用） |
| **B8** | **相机按键仍被消费（KEYFILTER 边界）** | **已用全掩码规避**：`kf_filter()` 对 group A/C 清全掩码、group B 去拨盘位、group D 只清 Fn2；实测“只按方向键相机也动”排除 group D 假设，而 `MUTE_MASK=0xFFFFFFFF` 能完全屏蔽（`kfcleared=155`，操作者确认）。浮窗配置已改用全掩码 | 代价：浮窗打开期间快门半按也被屏蔽（`Fn2` 退出后恢复）。若要精确最小掩码，需找出相机方向键消费者额外依赖的那一位（可能不在 `KF_K_*` 表里） |
| **B9** | **浮窗触发键与 3 秒看门狗** | ✅ **两项均已处理（2026-12-14）**：① 3 秒自动关闭已修——`hook_swap()` 的 navv9 看门狗排在 `float_frame` 之前，浮窗不 compose 被误判为“未合成”，条件已加 `!cfg.flt && !cfg.fprobe`；② 触发键已换回 **AF/AE**（`WAKEKEY=0x400`）：DISP 短按会先执行相机显示切换，AF/AE 短按只是锁焦，副作用更小 | 浮窗内 AF/AE 仍是“LUT 开关切换”，与长按唤出不冲突。若以后要换键，先看日志 `khkw` 实测键位再改 `WAKEKEY` |

## 已关闭（留档）

| ID | 问题 | 关闭依据 |
|---|---|---|
| C1 | LUT "Off" 被强改成表 1 并落盘 | `0015`（`nav_lut_apply_prepare` 不再强制）；待 O6 之外的真机复核 |
| C2 | LUT 首次开机不生效（`apst=-5`、`apsel=0`） | `a5a1f433` 真机通过（`apcalls=1008 apwrite=1003 apwmode=7`）；根因 = 装表时选择为 0，`0015` 修 |
| C3 | 插卡即重启（`896881c1`） | 根因 = READY 写在 `hook_swap`（显示钩子内卡 I/O）；已回退并在 `check_navv4` 钉死"`st.ready` 不得出现" |
| C4 | `rbad=1` 误报（审计了没装的站点） | `0016` 改成只审计本趟装过的站点 |
| C5 | 协作信散在项目区根、未版本化 | `§27`：移入 `archive/collab/`（正文不入库，只留索引） |
| C6 | 两个兄弟工作树并存、易改错 | `§25`：`gx9-main` worktree 退休（分支/提交保留在 `archive/*` tag） |
| C7 | 菜单内重启白屏 | `f741f9e0`（`0017` 新开机守卫）。flight 18 的 `prevopen=1 stale=1 left=0 fail=0` + 取景正常；八趟不白屏。报告 `out/analysis-white-screen-osd-leftover-2026-12-13.md` |

## 参考线索（外部项目，未在本机复验；**不得当作已验证**）

> 来源：`angelevil-code/gx9-nova-menu` `origin/main` @ `d7ad69a`（navv51 / stage 2，2026-12-13 17:04）。
> 他们跑通了真机菜单，并记录了与 O16 / O4 同构的根因；我们只做特性级参考，未移植、未复验。

- **reset loop / 冷启动**：他们的解法是 **boot guard + RAM fuse**；此前的 reset 根因是看门狗优先级
  从 200 提到 120 后，首 tick 在卡挂载 worker 仍持锁 `0x19` 时做文件 I/O。
- **OSD**：整场关闭 OSD 平面（`osd0=0x10001C40`）消除了 AF 叠加框——与 O4（唤回后 OSDOFF 不重装）
  同方向，可作为“把 OSD 关闭放到安全上下文”的参考。
- **CFG 截断**：他们 511 B 缓冲截断 616 B 卡、丢掉 `AWAY=1`；我们 1024 B 缓冲 + `cfgover` 闸门已覆盖。
- **film 页 SET**：他们仍在显示回调里读卡（`filmpend=0`），是他们的下一步——与我们“显示钩子里不做
  卡 I/O”的既有教训一致。

### novax9 issue #3（2026-12-15，hoangphi01）

> 来源：<https://github.com/FuchaZ/gx9-nova-lab/issues/3>（分享与讨论帖；**外部参考，未在本机复验**）。
> 维护者的回复见该 issue 评论。

- **零寄存器写入的过缓冲屏 replay 去叠加层**：进入任何非实时取景界面（状态面板、`MENU 0x7xxx`、
  Photo Style 等）时固件会自己卸载实时取景叠加层（AF 框、水平仪、直方图）；在打开自定义菜单前
  replay 一次 `MENU`（或 `Q.Menu` / `Photo Style`）按键即可借用固件原生逻辑清叠加层，
  **不写显示层使能位**；按 `screen-id` 闭环（`== 0x1001` 为实时取景），LCD 与 EVF 天然兼容。
  对方称在 novax9 上真机稳定。对应我们的 N6。
- **自动亮度下的菜单微闪**：对方报告方向键/拨盘切菜单时轻微闪烁，固定手动亮度预设时完全不闪；
  猜测与相机内置自动亮度调节有关，询问是否可临时锁定当前背光/亮度增益。对应我们的 N5。
  我们现行 nova-gx9 路线尚未做受控观测，也没有已验证的亮度锁定方案可分享。
