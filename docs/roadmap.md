# 路线与下一步

> 状态：**现行**（2026-12-14）。本文只排顺序；问题细节与判据见
> [`open-issues.md`](open-issues.md)，现状见 [`status.md`](status.md)。

## 1. 已完成（不再作为待办）

| 里程碑 | 结果 | 证据 |
|---|---|---|
| 卡载荷启动与安全闸门 | FUSE / SAFE / IDGATE；从 SD 卡启动 | 真机 |
| Luminol 风 UI | 7 个 L1 / 48 行 / 409 值；三级焦点；中文 | 真机；pages 198/0 |
| LUT 数据链 | 冷启动生效；S5L 17³ 四槽；强度 11 档；持久化 | 真机 |
| A 路线浮窗 | 8 行 × 34 px、玻璃 alpha、长按连续、`Fn2` 退出 | 真机 2026-12-14 |
| Fn2 退出 / 白屏守卫 | 不再弹 Q.MENU；菜单内重启不白屏 | 真机 + 守卫日志 |
| 冷启动唤起（O16） | navv29 在 entry 内重读 trailer；冷启动长按即可唤起 | 真机 2026-12-14 |
| 测试债 | pages 198/0、navv5 114/0、完整构建 EXIT=0 | 离线 |
| OpenVG P3 | 真 `eglQuerySurface` = `0x847F818C`，`dpy ∈ {1,2}` | 静态 A 级 |

## 2. 现在（按优先级）

### P0 · O18：Wi-Fi 连接复位

目标：一刀切开“载荷/loader”与“固件/Wi-Fi 栈”。

1. **脱载荷对照**：`GX9LDR.BIN` 改名（或拔卡）+ 拔电池 ≥10 s → 冷启动 → 连 Wi-Fi。
   - 仍重启 → 与载荷无关（固件 1.54 / Wi-Fi 栈 / 卡本身）；
   - 不重启 → 嫌疑收敛到 loader 的 `fs_read` 1 MiB。
2. **navv30 `LDRONCE=1`**：entry 成功后把 `0x0407D030` 恢复 stock `bl 0x0407C8EE`，
   媒体回调不再走 loader；载荷仍 RAM 常驻；日志读 `ldrdis=`。
3. 若仍重启：读 `bprev=`（= 上一趟 `user[1]`）判断 repeat 闸门是否在 Wi-Fi 时命中；
   再分别关 `PERSIST` / `KEYFILTER` / `HOOK` 做对照。

判据与已排除项见 [`open-issues.md`](open-issues.md) O18 与
[`analysis/navv28-resident-payload.md`](analysis/navv28-resident-payload.md)。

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
| 商业分发 | NOVA 上游 MIT + Commons Clause，禁止销售 |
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
