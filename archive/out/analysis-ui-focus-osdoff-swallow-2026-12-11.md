# UI 焦点 / OSDOFF / 吞键副作用（2026-12-11 晚，真机记录）

> **状态：部分通过，带一个必须处理的副作用与一个新问题。**
> 载荷 `5c0492ab…`（231,548 B）+ `NOVALANG adbf9eac…` + CFG `OSDOFF=1 SWALLOW=0`。

---

## 1. 本次验证结果

| 项 | 结果 |
|---|---|
| **进入编辑的焦点** | ✅ 立即出现（`st.repaint=1` 让 swap 下一帧整页 recompose） |
| **OSDOFF** | ✅ 菜单内水准仪/直方图消失；**呼出后未再覆盖菜单**（`nav_reopen` 已补装） |
| **开关机** | ✅ 菜单下关机正常 |
| **吞键副作用** | ❌ 菜单操作同时被相机接收（`SWALLOW=0` 的预期代价） |
| **关机后再开机** | ❌ **花屏**；拔卡重启恢复正常 |

## 2. 根因与修法

### 2.1 首次绘制不生效

`nav_redraw_edit()` 里有 `g_band()` + `present_rect()` 才把 band 缓冲提交到 LCD；
直接在 `nav_enter_edit()` 里调 `ui_draw_row/ui_draw_preview` 只画到 band 缓冲，**没有提交**。

修法：进入/确认编辑时置 `st.repaint = 1`，由 **swap funnel 在下一帧整页 recompose**（带焦点）。
比直接重绘安全：不占按键任务栈，也不破坏 store 的写入路径。

### 2.2 OSDOFF 呼出后失效

`nav_release()` 会 `osd_off_disarm(1)` 恢复 OSD；`nav_reopen()` 只重装 SWALLOW，**不重装 OSDOFF**。

修法：`nav_reopen()` 里补 `osd_off_install()`。
> ⚠️ 这是首次在**按键任务上下文**调用 `osd_off_install()`；本次真机呼出后正常。

### 2.3 吞键副作用（`SWALLOW=3` → `0`）

`keyswallow` 的机制是**整体 mute 按键发布**（`0x041B4EE4` 直接返回“已发布”），
电源键也走这条路，所以 `SWALLOW=3` 时开关机失效。

本次改 `SWALLOW=0` 恢复了开关机，但**相机同时接收菜单按键**（方向键/MENU 会触发相机自己的界面）。

**根治方向**：按码过滤——只吞 `UP/DOWN/SET/BACK/AE`，放行电源/快门。
`keyswallow.h` 记录过记录码 `4 / 8 / 0x10 / 0x400`，但写码的位置未定位，需要再逆向一轮。

### 2.4 菜单下关机 → 再开机花屏（新问题）

**现象**：NOVA 菜单打开时关机 → 再开机画面花屏 → 拔卡重启恢复。

**原因（推断，待验证）**：GX9 电源为软开关，**关机不清 RAM**（对方 issue #14 也确认过），
载荷与 swap hook 残留；下次开机时钩子先于显示初始化接管，用旧的 front/back/stride
去 compose → 画面错位/花屏。拔卡后载荷不加载，固件正常初始化，所以恢复。

**临时规避**：
- 关机前先按 **Fn2 退出菜单**（`nav_release` 会恢复 swap 与 OSD）；
- 或开机前拔卡。

**根治方向（未做）**：
- 开机首次 swap 时检测 `st.front/stride` 是否已就绪，未就绪则**先放行一帧**再冻结；
- 或在 `nav_release`/关机路径显式清理共享状态（注意：不能依赖关机清 RAM）。

## 3. 待办

| # | 事项 | 优先级 |
|---|---|---|
| 1 | 按码过滤，恢复菜单吞键 + 放行电源/快门 | P0 |
| 2 | 花屏：首次 swap 的就绪检测或关机清理 | P0 |
| 3 | 快门半按隐藏菜单（需先确认半按在 key record 里的码） | P1 |
| 4 | `edit` 套件 6 项断言随 `st.repaint` 更新（进入/确认各多一次整页 compose） | P2 |

## 4. 产物

| 文件 | sha256 |
|---|---|
| `GX9LDR.BIN` | `5c0492ab0b8dff7fcbe2ab2166e023226c5a74dd15f99c7b5abca761e447d3e8` |
| `NOVALANG.BIN` | `adbf9eac8094db94986c536ba62bcb2896c865176c5201d9215a31b1fc4c520e` |
| `NOVAHOLD.CFG` | `OSDOFF=1`、`SWALLOW=0`、`PERSIST=1`、`LUTAPPLY=2` |
