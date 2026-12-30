# 刷机、回滚与救砖（现行）

> 状态：**现行**。本文合并了现行救砖决策、刷机安全规则与回滚入口；
> 旧 navv 路线的逐项操作/事故复盘已归档到
> [`archive/docs/operations/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/archive/docs/operations)（`flash-legacy.md`、`rescue-legacy.md`、
> `service-mode-flash.md`、`restore-dev-env.md`、`postmortem-2026-12-11.md`）。

## 1. 当前机身的回滚层级

| 场景 | 做法 |
|---|---|
| 本次启动回到原厂 | 拔卡，或开机时**按住 `DISP` 约 1 秒** |
| 临时停用卡载荷 | 删除/改名卡根 `GX9LDR.BIN`（先备份），或拔卡 |
| 3 次启动失败熔断 | `GX9BOOT.RUN` 连续 3 次失败自动跳过加载；排除问题后删除该文件恢复 |
| 还原卡文件 | 用电脑端备份恢复 `GX9LDR.BIN` / `NOVAUI.BIN` / `GX9CFG.BIN` / `LUTS/`（手动从电脑备份复制） |
| 彻底恢复原厂 | 用自己的 EEPROM 母版 `GX9F/A/U.TXT` 在服务菜单 `ROM BACKUP → SDALL→DSC(FORCE)` 写回，再刷回官方 v1.5 固件 |

> **绝不要使用别人的 `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT`**：内含本机独有的校准数据。
> 写回时必须三件套齐全（缺 `GX9A.TXT` / `GX9U.TXT` 会报“读取错误请检查此卡”）。

## 2. 相机异常决策树

```
相机异常
├─ 有显示？
│  ├─ 否（黑屏）/ USB 不枚举 / 按键全无效
│  │   → program 可能已死：拔电池 ≥2 分钟 → 卡根放回滚包 → 先插卡
│  │     → 按住 PLAYBACK + Q.MENU 上电 → 回放模式 → 更新确认
│  │     → 仍不行：官方售后 / 编程器（最后手段）
│  └─ 是（能开机、能取景、只是某功能崩）
│      ├─ 插卡崩、拔卡正常
│      │   → 换空卡确认；按住回放键（▶）开机进入回放/更新流程刷回（旧三键 ↑ 仅历史记录）
│      ├─ 更新到 25% 弹“请关闭相机然后重新打开”
│      │   → 重启提示，不是失败；重启后只读核对
│      └─ 更新卡 30% 不动
│          → 公钥/policy 不在 RAM：重进 service mode 写公钥，不关机拔线
└─ 判断不了 → service mode（04DA:2370）只读核对
```

> 黑屏救回里的 `PLAYBACK + Q.MENU` 是**异常态紧急流程**，与正常刷机（只按住回放键 ▶ 开机）不同；两者不要混用。

> **按键口径（现行）**：进入 service mode 用「右方向键（WB）+ 回放键（▶）+ AF/AE LOCK」开机，随后按 `MENU/SET` 打开服务菜单（第一屏是信息页，不是菜单；`ROM BACKUP` 在扳手（设置）页最后一页 4/4，备份选 `DSC→SD`，写回选 `SDALL→DSC(FORCE)`）；进入刷机 / 固件更新只按住回放键（▶）开机。旧记录中的 `AF/AE LOCK + MENU/SET + 左方向键` 是循环切页（诊断）组合，不是进入服务菜单的必需步骤。

详细只读核对值、字段与逐项步骤见归档文档：
[`firmware-identity.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/firmware-identity.md) ·
[`flash-legacy.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/flash-legacy.md) ·
[`service-mode-flash.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/service-mode-flash.md) ·
[`restore-dev-env.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/restore-dev-env.md) ·
[`postmortem-2026-12-11.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/postmortem-2026-12-11.md)。

## 3. 刷机规则（修改版引导固件）

- 仅适用于 **DC-GX9 / GX7 Mark III（`MC282`）官方固件 v1.5（`0x0151`）**；不要跨机型/跨版本。
- 引导固件文件名按机型严格区分：DC-GX9 用 `GX9__V15.bin`（**两条下划线**）；日版 DC-GX7MK3 用同一文件原样改名的 `GX7M3V15.bin`（无下划线，二进制/哈希不变）。来源 `hoangphi01/novax9` v0.1.0 release（`e74d9bc9…`）；首次安装必须先完成 EEPROM policy 解锁。
- **进入刷机 / 固件更新**：关机、满电插卡，**只按住回放键（▶）不放，再拨电源开关开机** →
  屏幕提示 Ver. 1.6 更新 → 确认；约 2 分钟，全程禁止断电/关机/拔卡/按键；自动重启。
  菜单「版本显示」仍显示 1.5 是正常现象。刷完立刻删除卡根对应的引导固件文件（`GX9__V15.bin` 或日版 `GX7M3V15.bin`）。
- **进入 service mode**：关机、插卡、模式转盘 `P`，按住 **右方向键（WB）+ 回放键（▶）+ AF/AE LOCK** 不放，
  再拨电源开关开机；开机后松开按键。service mode 屏幕为黑屏，USB 枚举为 `04DA:2370`。
- **打开服务菜单**：按 `MENU/SET`（第一屏是信息页，不是菜单）；翻到扳手（设置）页最后一页（4/4），
  选 `ROM BACKUP`：备份选 `DSC→SD`，写回选 `SDALL→DSC(FORCE)`（不要选只校验、不写入的 `SDALL→DSC(ID CHECK)`）。
- **不要混用**：刷机只按住回放键（▶）开机；旧归档中的「三键 ↑」「AF/AE LOCK + PLAYBACK + ↑」
  属于旧开发路线记录，不作为现行操作口径；历史详情见归档 `flash-legacy.md`。

## 4. 快速判断表

| 现象 | 最可能 | 先做什么 |
|---|---|---|
| 黑屏、USB 不枚举、按键无效 | program 已死 / 坏 hook | 拔电池 ≥2 min → 卡根放回滚包 → 先插卡 → `PLAYBACK + Q.MENU` 上电 |
| 插卡即重启，拔卡正常 | flash 里的 hook 在 FS 未就绪时读卡 | 换空卡确认；按住回放键（▶）开机进入回放/更新流程刷回；旧三键记录仅历史 |
| 更新 25% 弹“请关闭相机…” | 重启提示 | 重启 → service mode 只读核对 |
| 更新 30% 不动 | 公钥/policy 不在 RAM | service mode 写公钥 → 手动关机 → 拔线 → 重来 |
| 能开机但菜单/浮窗失效 | 载荷/CFG/闸门 | 拔电池 ≥10 s → 检查卡根文件/哈希 → 换回滚 BIN |
| 卡报 `Full Repair Needed` / 挂载卡死 | 卡卫生 | 安全弹出；相机内格式化；关机 → 拔电池 → 拔卡 |
| 反复重启 + 连续“咔哒”异响 | IBIS 反复通电 | **立刻同时拔出电池与 SD 卡**，静置 20 秒后仅装电池开机 |

## 5. 绝对不要做

| 禁止 | 原因 |
|---|---|
| 写 EEPROM 校准区 / `ADJFLAG` / `WBADJ`，或把未核对/别人的三件套用 `ROM BACKUP → SDALL→DSC(FORCE)` 写回 | 破坏校准 / 永久关闭更新入口 |
| 刷官方签名包到已刷项目固件的机身 / 跨机型刷写 | 更新会被拒或变砖 |
| 刷写/写回中途断电、拔卡、开卡仓 | program 写坏后无安全 recovery |
| 把 service mode 组合键或旧三键 ↑ 当刷机/救命兜底 | 用途不同；旧记录已过时，program 已死时也不可靠 |
| 使用别人的 EEPROM 备份 | 含本机唯一校准数据 |

**硬规则**：先分类再操作；只按结果态（只读核对）判定成功；救回后先核对再决定下一步；
不要在未知状态下反复刷写。更完整的旧路线事故分析见
[`archive/docs/operations/postmortem-2026-12-11.md`](https://github.com/FuchaZ/gx9-nova-lab/blob/docs-archive/archive/docs/operations/postmortem-2026-12-11.md)
与 [`archive/v6-black-screen-2026-12-06/`](https://github.com/FuchaZ/gx9-nova-lab/tree/docs-archive/archive/v6-black-screen-2026-12-06)。
