# 当前未解问题（唯一清单）

> 状态：**现行**（2026-12-13 晚）。这是"我们现在还卡在哪"的**唯一入口**；
> README §2/§3 只写状态摘要，细节与判据在这里。
>
> 更新规则：每解决一项就把状态改成 ✅ 并附证据（`out/` 报告或卡上日志字段），
> 不删行；新问题按 `O<编号>` 追加。**外部项目（参考实现/同类型）的结论不能直接进"✅ 已验证"**。

| ID | 问题 | 现状 | 下一步 / 判据 | 归属 |
|---|---|---|---|---|
| **O1** | **上一趟遗留的钩子能不能自愈** | ✅ 已闭环（留档）。判据改成 `stale=` / `prevopen=`：带卡开机时 `left` 必然是 0，因为旧钩子在 entry 之前就自己让位了。证据 2026-12-13 02:07 flight 18：`when=install stale=1 prevopen=1 left=0 fail=0`，且菜单/键/LUT 正常 | — | 本线 |
| **O2** | **疑似串键** | 已定位到默认 `MUTE_MASK` 与组 B 拨盘位冲突（`0x8` 既是 `K_UP` 又是转盘 2 的负方向），已在 `0015` 修正（组 B 不再清拨盘 nibble），**真机未复核** | `KEYFILTER=1` 下拨后盘左右各 10 档：两个方向都响应；日志 `kffired` 涨而 **`kfcleared` 不随拨盘涨** | 本线 |
| **O3** | **菜单内重启白屏** | ✅ **已修复（留档）**。根因：菜单开着关机后上一趟的 OSD 钩子留到下一次开机，并在载荷重新进入之前动了显示路径（[报告](../out/analysis-white-screen-osd-leftover-2026-12-13.md)）。修复 `f741f9e0`（`0017`，新开机守卫）。证据：十份异常日志九份 `apst=-1`；只把 `OSDOFF` 改成 0 后 4/4 不白屏、原版 1/1 白屏；白屏时拍的照片正常；修复后八趟不白屏，其中 flight 18 捕到守卫触发（`prevopen=1 stale=1 left=0`，取景正常） | 仍待分辨：是"开机期间 armed 的过滤器改记录"还是"第一次交换重放旧记录"——两者被一起删掉，不影响结论 | 本线 |
| **O4** | **唤回（AF/AE）后 OSDOFF 不重装** | **有意**：`nav_reopen` 在按键任务里装 OSD builder 有锁 0x13 死锁风险，所以唤回后 `osdst=255`，相机的水平仪/直方图会回来，直到下次插卡 | 若必须"唤回也保持 OSD 关闭"，要改成非按键任务路径（待设计） | 本线（取舍） |
| **O5** | **`119daf95` 未上机** | ✅ 已闭环（留档）。相对上机通过的 `a5a1f433` 多的两处（`rbad` 只审计本趟装过的站点、CFG 超长闸门）已随 `f741f9e0` 上机：2026-12-13 01:51 的日志 `rbad=0`、`cfgover=0`、`fail=0` | — | 本线 |
| **O6** | **LUT 多表切换** | ✅ **已闭环（用户 2026-12-13 反馈“一切生效”）。** 0027 的 4 个 S5L 槽可切换； `navv10` 日志 `lutn=5`（1 条 GR-HI + 4 个 cube 槽）、菜单切到 `lutsel=2`，说明列表/选择链路正常；但 `apst=-5 apcalls=0 apwrite=0`——安装时 prepare 判成 0，apply 钩子没装，切换只改内存。`0026` 已修：钩子即使没表也先装 + entry 重试；`0027` 的 S5L 槽同样走这条选择链路；真机已确认。 | 真机已确认：`apprep=0`、`apwrite` 增长、画面按 S5L 变化 | 本线 |
| **O13** | **LUT 选择持久化（`NOVAUI.CFG` 不更新）** | ✅ **已闭环（用户确认“一切生效”）。** 卡上 `NOVAUI.LUT` 已保持 `LUTSEL=5`；store `NOVAUI.CFG` 仍失败，另见 O17。 2026-12-13 上机：`lutsel=2` 但 `NOVAUI.CFG` 仍 `LUT_IDX=1`；同趟 `NOVAUI.LUT` 的 `LUTSTR=4` 写入成功。`0026` 把选择同时写进 `NOVAUI.LUT`（`LUTSEL=`，启动优先读它），store 写入加一次重试并新增 `nsave/nfail/npend/nofile` 诊断 | 真机已确认 `LUTSEL=5` 保持；store `NOVAUI.CFG` 失败另见 O17 | 本线 |
| **O14** | **LUT 切换卡顿（33³ `.cube` 同步解析）** | ✅ **已闭环（用户确认 S5L 切换生效）。** 每次切到 `.cube` 在菜单/显示钩子里同步读 1 MB、解析 35,937 行；单槽缓存使 A→B→A 重读 A。`0027` 改为 S5L1 17³（22,660 B：64 B 头 + 19,652 B Direct-YCbCr 表，取 729 点）+ 4 槽缓存；S5L 标题进菜单。GX9-delta 烘焙与现行 9³ 表 maxdiff=1。卡上当前 `00a8b62f…` + `LUT00..03.S5L`（回滚 `_card_pre_cold2_20261213/`） | 首次切某张只短暂读 ~20 KB；A→B→A 无读卡；`luterr=0`；菜单显示 GL200 / Kodak 2383 / HASSELBLAD Blue / Polaroid 600 | 本线 |
| **O15** | **Fn2 退出同时唤起相机 Q.MENU** | ✅ **已闭环（用户 2026-12-13 确认修复）。** keyfilter 原来在 `nav_release_all()` 里立即恢复，相机可能看到同一次 Fn2；现在退出时缩窄为只清 Fn2 并保持到键松开 +150 ms，由驻留键钩释放；group D 也只清 Fn2（功率/快门不动）。日志新增 `kfg=` | 退出菜单不再弹 Q.MENU；`kfg=1` 短暂出现后回 0；新按 Fn2 仍能正常开 Q.MENU | 本线 |
| **O16** | **首次插卡冷启动无法唤起（0028 未解决）/ 偶发死机** | **未闭环（2026-12-13 晚，0028 上机后；Fn2 已闭环）。** 首次插卡冷启动仍无法唤起；热启动后才行。 首次冷启动：干净 entry 直接武装键钩；AFL 阈值先 `rec_load`，未就绪挂起并在 100 ms×10/2.5 s 内重试；上一趟 `pkh_*` 进日志。`nav_reopen` 3 s 内未 compose 就看门狗交还相机（`rwd=1`），避免 `st.done=0` 隐形会话吞掉后续 AF/AE；新增 `when=boot-lut` / `when=boot-key` 定位死机停点。首次死机若发生在 `boot`/`boot-lut`/`boot-key` 之间的卡 I/O，仍需该日志继续定位。**参考**：navv51 用 boot guard + RAM fuse 解了同类 reset loop（未复验，见文末「参考线索」） | 读取首次冷启动后热启动日志：`pkh_n/pkh0/pkha/pkhh/pkh_rc/pdone` + `when=*`。`pkh_n=0` → 键钩未运行；`pkhh>0 & pkh_rc!=0` → reopen 失败；`pdone=0` → 隐形会话 | 本线 |
| **O17** | **`NOVAUI.CFG` store 读/写失败** | 2026-12-13 日志 `nofile=1 nfail=8 npend=1`；`0028` 卡上 `NOVAUI.CFG` 仍 `LUT_IDX=1`（MANIFEST-post 20:04）。LUT 选择靠 `NOVAUI.LUT` 的 `LUTSEL=` 保持；接口页四个设置暂无可靠持久化 | 只读复现 `read_card` 的 EOF/短读语义；不要 fork navlib 的写文件 | 本线 |
| **O7** | **相机页 0/9 真读真写不在本线** | 明确边界：那是参考实现 navv10/11 起的特性，本仓库**未复验**，`navv4` 不含写入相机的路径 | 若要：从参考实现做特性级移植 + 用我们的门禁证明 | 边界 |
| **O8** | **pix_guard 的边角** | 唤回路径直接 `latch()`、AWAY 唤醒时 `composed` 仍为 1 ⇒ 两处不采样；`PIXRETRY` 默认 300 > `PG_FORCE_AFTER` 8 ⇒ fail-closed 分支不可达 | 观察 `pix=`/`pixt=`/`pixf=`；若要 fail-closed 生效需把 `PIXRETRY` ≤ 8 | 本线 P3 |
| **O9** | **死代码/未接线** | `nav_camset.c` 不在链接行（全部 `verified 0`）；`code_patch.c` 无调用者；`CODE_PATCH_ALL_CORE_ICACHE 0`（只刷本核 I-cache） | 清理或接上；接上前不要把它算作能力 | 本线 P3 |
| **O10** | **语言包余量** | 包 62,256 B / 上限 65,536（**95% 满**）；其中约 **17.8 KB 是不可达译文**（22 条），且加载器只做头级校验、未校验 pool/glyph 内部偏移 | 删死译文可降到 ~69% 并允许 wght 400；loader 内部偏移校验需要一份损坏包做负控 | 本线 P3 |
| **O11** | **卡卫生（环境，不是代码）** | exFAT 报 `Full Repair Needed` / 相机挂载卡死（写卡符号常转 + 画面冻结）已有先例（参考实现 12-12 20:15 记录） | 拔卡前**安全弹出**；卡在相机里重新格式化；卡死时 关机 → 拔电池 → 拔卡 | 环境 |
| **O12** | 参考实现 navv41 的 CFG 截断 | **已闭环**：我们的缓冲 1024（可用 1023），卡上 370 B；`0016` 加了超长闸门 | — | 记录 |

> O16 的调研归档：[`analysis/O16-首次插卡冷启动菜单调研.md`](analysis/O16-首次插卡冷启动菜单调研.md)
> （结论：保留 O16，未闭环）。

## B 路线（OpenVG）增补（2026-12-14）

> 详见 [`analysis/OpenVG路线-总览-2026-12-14.md`](analysis/OpenVG路线-总览-2026-12-14.md) 与
> [`analysis/FHOOK-FDLPROBE-飞行说明-2026-12-14.md`](analysis/FHOOK-FDLPROBE-飞行说明-2026-12-14.md)。
> 以下为新增项；原 O1–O17 的状态不变。

| ID | 问题 | 现状 | 下一步 / 判据 |
|---|---|---|---|
| **B1** | **闪烁（P1）** | 拷贝只存活于「funnel 返回 → 固件重绘 front」的窗口 | `FHOOK` 在 present 前写 front；配置 B 看顶部 48 行琥珀带是否稳定；仍闪转第二 OSD 平面 |
| **B2** | **对焦框消失（P2）** | **已修，待飞**：`nav_vg_state` 补到 13 标量 + 4 矩阵 + 2 paint | 配置 A 看对焦框/触摸对焦是否恢复 |
| **B3** | `eglQuerySurface` 返回 0/0（P3） | 未解；尺寸只能从 record/采样反推 | 不依赖 querySurface；用 record 的 w/h/stride |
| **B4** | alpha<255 合成（P4） | 只在 alpha=255 验证 | `VGSOLID=1` 对照；或接受不透明卡片 |
| **B5** | **测试债**：`test_navv4_pages.py` 旧模型 | 完整构建在 P2/oracle 处失败（当前 7-rail + Colour 子页） | 重写该测试；日常用 `FAST=1` 门禁 |
| **B6** | FDL 接口 | layout/draw 已逆向，三个全局已定位；`FDLPROBE` 待飞 | 配置 A 读 `fg1/fg2/fg3`；再写 GX9 封装 |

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
