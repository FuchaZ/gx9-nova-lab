# 主动呼出调研与 AWAY 失败复盘（2026-12-09 深夜）

> 目标：菜单退出后，能否不拔插卡、按一个键再呼出。
> 结论：上游 NOVA 有成熟模型（常驻按键钩子 + 长按呼出）；GX9 navv10 没有；我们的
> `AWAY=1` 是近似实现，但 BACK→AWAY 的试验会卡住菜单，已回退。
>
> **2026-12-10 补记**：本文推荐的常驻按键钩子已由 N12 实现并上机通过
> （`reopen=4`、`reopenf=0`）；AWAY 已退役。最新状态见 README §2 / PROGRESS §12。

## 1. 上游 NOVA（GX80）

- 菜单开关**与载荷启动解耦**：卡插入只启动任务；按键钩子 `key_after`（站点
  `0x1651da`，原字 `0xfed2f7ff`）在 bring-up 时安装一次，**退出菜单不拆除**。
- 呼出：长按 **MENU / DISP / Fn1** 约 0.55 s（`COMBO_KEY`、`HOLD_SCANS 55`），
  入队 `0x80000000` → `menu_open()`；没有专用物理键。
- 退出：半按快门 / Fn2 / ✕；`menu_close()` 只清 `S.open`，不卸载钩子。
- 再呼出：再长按同一组合键即可，**不需要拔插卡**。
- 因此 NOVA 的“主动呼出”本质是**常驻按键钩子 + 菜单开/关状态机**，不是交换钩子常驻。

## 2. 兄弟 navv10 / navv9

- **没有主动呼出**：菜单由卡挂载一次性触发；退出 `unhook()` 恢复交换漏斗；
  `hook_swap()` 是唯一读键的地方，unhook 后没有代码读键。
- 没有 `AWAY`/常驻/呼出键配置；`MUTEKEY` 是静音/过滤，不是呼出。
- 再次打开只能重新插卡/重启。

## 3. 我们的 AWAY=1（navv4）

- 只在 **HOLD/FRAMES 预算到点** 时进入隐藏态；hidden 期间保留 swap hook、每帧读一次键字，
  `AWAYKEY` 命中后 `compose()` 重画。
- 默认 `AWAYKEY=0x408` 注释写错：`0x408 = AF/AE LOCK(0x400) | UP(0x08)`，不是
  `AF/AE|BACK`（那应是 `0x480`）。
- `AWAYMAX=0` 是“立即离开”，不是无上限；上限 3600000 ms。
- 未上机；无专项测试；共享 CFG 校验器不认识 AWAY 键。

### 本次试验（2026-12-09 23:38）

- v5 载荷 `e5c12b76…` 把 **Fn2/BACK 退出也改成进入 AWAY**，卡 `out/card-away1/`
  （`AWAY=1 / AWAYKEY=0x400 / AWAYMAX=120000 / HOLD=15000`，LUT 关闭）。
- 真机症状：菜单自动弹出、输入被屏蔽；按 Fn2 后：
  - `lut_release_all()` 先解除 SWALLOW/触摸屏蔽；
  - 进入 AWAY，但**冻结的菜单帧没有真正换下去**；
  - Fn2（0x80）不在 `AWAYKEY=0x400` 里，唤不醒；
  - 结果：菜单留在屏幕上、输入却恢复，无法关闭（只能拔电池）。
- 日志是入口日志（`when=install`、`awayn=0`），隐藏期间不写日志，所以看不到后续计数。
- **处理**：回退 BACK→AWAY；<SD卡> 恢复为 v4 已知正常卡 `42da7011…`（菜单+LUT，Fn2 正常退出）；
  失败卡改名为 `out/card-away1-bad/` 并加警告。根因是 AWAY 的两处缺失：
  1. 隐藏时没有请求/触发固件重绘，冻结帧留在屏上；
  2. 隐藏期间释放了输入屏蔽、且唤醒键不含 Fn2，形成“关不掉”的死局。

## 4. 下一步（二选一或都做）

**A. 常驻按键钩子（上游模型，产品级）**
- 在 GX9 键发布者/扫描站点装一个常驻钩子（不随菜单退出拆除），长按组合键 → 置
  `want_open` → 下一次交换安装 swap hook + compose。
- 菜单关闭只清状态，交换钩子可拆（由常驻键钩子再召唤）；需要 resident 载荷内存/任务模型，
  工作量较大，但不依赖 AWAY 的交换 pass-through。

**B. 修 AWAY（快速试验）**
- 隐藏时保持/恢复 SWALLOW 与 OSD 所有权，并请求一次固件重绘（GX9 等价 `FW_REDRAW` 待定位）；
- 唤醒键包含 Fn2+AF/AE（`AWAYKEY=0x480`）；
- 增加“彻底退出”路径（例如二次长按/专用键），避免 BACK→AWAY 死循环；
- 先做 auto-hide（不按 BACK）单变量测试。

**优先级**：先做 SMP 缓存同步修复（P0，issue #1 评论），再做 A 或 B；多表实时切换和
navv11 守卫移植随后。

## 5. v7 修复（2026-12-10 凌晨）

- **隐藏清屏**：AWAY 进入时先 `blank_osd(r.front, r.stride)` 把 OSD 平面的菜单页清成透明黑，
  再放行交换；取景画面回来。
- **唤醒重装**：`away_tick` 命中 AWAYKEY 后重新 `keyswallow_install(cfg.kswallow)` 与
  `osd_off_install()`，避免“菜单回来了但输入未屏蔽”。
- **BACK 保持正常退出**：Fn2/BACK 仍然 `unhook()`，不接 AWAY；避免上次的死局。
- 载荷 **223,364 B / `1640e453…`**；卡包 `out/card-away2/`，已写入 <SD卡>。
- 限制：只覆盖“HOLD 自动隐藏 → AF/AE 呼出”；Fn2 退出后仍需插卡或常驻键钩子（上游模型）。

### v8 结果（2026-12-10 00:13）

- 可见 Fn2/AF-AE → 隐藏（`blank_osd` 清 OSD）；隐藏 AF/AE → 呼出；隐藏 Fn2 → 彻底退出。
- 日志：`when=final`、`awayn=2`、`awake=1`、`awayf=758`、`awaydead=0`、`cfg=28`；
  `out/hwlogs/20261210/AWAY8-6beb341f.NOVAHOLD.LOG`。
- **已知问题**：
  1. `blank_osd` 清整块 OSD 平面，相机边缘信息（曝光/直方图）在隐藏态消失；
     隐藏 Fn2 彻底退出后信息恢复。
  2. 隐藏 Fn2 是完整 `unhook()`，之后 AF/AE 不能再呼出；与“Fn2 退出后仍可呼出”不符。
  3. 正确解是常驻按键钩子（上游 `key_after` 模型），不再依赖 AWAY/交换钩子。
- <SD卡> 已恢复为 v4 `42da7011…`；实验卡 `card-away1-bad/`、`card-away2/`、`card-away3/` 不要日常用。

### v7 首测（2026-12-10 00:05）

- 日志：`when=final`、`verdict=HOOKED-THEN-RELEASED`、`held_ms=8668`、
  `awayn=0`、`awake=0`、`awayf=0`、`cfg=28`。
- 用户在 8.7 秒时按 Fn2 完整退出（HOLD=15000 未到），所以 **AWAY 根本没进入**；
  BACK 是 `unhook()`，之后 AF/AE 无钩子可唤。这不是 AF/AE 唤醒失败。
- 同时确认：菜单 + LUT 选择 + 拍照 + Fn2 正常退出全部成功（`composed=1`、`intact=24/24`）。
- 下一次测试：插卡后**不要按 Fn2**，等 15 秒自动隐藏，再按 AF/AE；判据
  `awayn=1`、`awake=1`、`awayf>0`。
