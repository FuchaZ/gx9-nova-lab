# 卡包与配置

> 状态：**历史**（旧 navv 路线，2026-12-15 归档）。现行 nova-gx9 用卡见
> [`nova-gx9-migration.md`](nova-gx9-migration-2026-12-15.md) §2（卡根 `GX9LDR.BIN` + `NOVAUI.BIN` +
> `NOVALUTS.BIN` + `LUTS/`，拔电池 30 s 冷启动，长按 `MENU/SET`；LUT 浮窗长按 `AF/AE`）。
> 当前卡上值见 [`../status.md`](../../../docs/status.md)。
>
> 以下为旧 navv 路线（`NOVAHOLD.CFG`、`NOVALANG.BIN` 等）的原始说明（原状态 2026-12-14 现行），
> 仅作历史参考；键的完整解析以 `port/gx9/navv4/navanav.c` 为准。

## 1. 卡根最少文件

```
GX9LDR.BIN       载荷镜像（带 GX9S trailer）
NOVALANG.BIN     语言包（中文 / English）
NOVAHOLD.CFG     启动配置（键值，每行 KEY=VALUE）
```

LUT 卡再加：

```
NOVALUTS.BIN     LUT 记录表（当前 8 条）
LUT00..03.S5L    4 个 S5L 17³ 表（各 22,660 B）
NOVAUI.CFG       界面持久设置（store；O17 仍失败）
NOVAUI.LUT       LUT 选择/强度（LUTSEL= / LUTPCT=）
```

## 2. 常用配置

| 键 | 常用值 | 作用 |
|---|---|---|
| `QUIET` | `1` | 插卡不弹菜单，静默加载；长按 `WAKEKEY` 唤出 |
| `LUTAPPLY` | `2` | 安装 LUT apply 钩子；`0` 关闭 |
| `LUTKEEP` | `1` | LUT 常驻；需要拔电池 ≥10 s 才清除 |
| `LUT` | `0/1` | LUT 开关 |
| `FLOAT` | `1` | 启用 A 路线 LUT 浮窗 |
| `FTARGET` | `1` | 画到 front；GX9 不交换 buffer，`0` 画进 back 不可见 |
| `FGLASS` | `148` | 玻璃 alpha（148 ≈ 旧 `0xD4` 的 70%） |
| `WAKEKEY` | `0x400` | 唤出键：AF/AE；DISP 为 `0x800`（会先触发相机显示切换） |
| `AFLHOLD` | `600` | 长按唤醒阈值（ms） |
| `MUTE_MASK` | `0xFFFFFFFF` | 浮窗打开期间屏蔽相机按键（含快门半按；`Fn2` 退出后恢复） |
| `PERSIST` | `1` | 常驻键钩子；软关机后仍可唤回 |
| `KEYFILTER` | `1` | 按码过滤；O2 串键待复核 |
| `OSDOFF` | `0/1` | 关闭相机 OSD 平面（AF 网格/四箭头）；唤回后不重装（O4） |
| `FUSE` / `SAFE` / `IDGATE` | 默认 `1` | 安全闸门；全 `0` 回到旧行为 |
| `FHOOK` | `0/1` | B 路线 present 前跳板，默认 0（待飞） |
| `FHDRAW` | `0..N` | FHOOK 每帧画顶部 48 行琥珀带；`0` 只计数 |
| `FDLPROBE` | `0/1` | 只读 FDL 三个全局，默认 0 |
| `GAPIPROBE` / `GAPIVG` / `GAPISURF` | `0/1` | OpenVG API/像素探针 |
| `VGMIX` | `0/1` | back → front CPU 搬运（A 路线另用 `FTARGET`） |
| `GPXPROBE` / `VGSOLID` | `0/1` | 像素采样 / 不透明对照 |

> 完整键表与语义见 `port/gx9/navv4/README.md` 与源码 `navanav.c` 的 cfg 解析；
> 不要凭记忆写键名——写错会被当成未知键忽略。

## 3. 使用流程

1. **写卡**：把上述文件放到卡根；安全弹出后再插相机。
2. **启动**：`P/取景` 插卡，等 3–10 秒。`QUIET=1` 下不弹菜单；
   长按 `AF/AE` 约 0.6 s 唤出浮窗。
3. **菜单**：`←/→` 翻 L1/L2，`↑/↓` 选行，`MENU/SET` 激活（`+1`），`AF/AE` 反向（`-1`），
   `Fn2` 退出。
4. **浮窗**：`↑/↓` 选表，`SET` 烧录，`←/→` 调强度（10% 一档），`Fn2` 退出。
5. **冷却**：浮窗打开期间 `MUTE_MASK=0xFFFFFFFF` 会屏蔽相机按键（含快门半按）；
   退出即恢复。

## 4. 回滚与恢复

| 场景 | 做法 |
|---|---|
| 想回到上一版载荷 | 把 `_backups/_card_pre_*/` 里的 `GX9LDR.BIN` + CFG 复制回卡根 |
| 想彻底停用载荷 | 拔卡，或把 `GX9LDR.BIN` 改名；`LUTKEEP=1` / AWAY 钩子需拔电池 ≥10 s |
| 相机异常/黑屏 | 拔电池 ≥2 分钟 → 卡根放回滚包 → 先插卡 → `PLAYBACK + Q.MENU` 上电 |
| 卡报 `Full Repair Needed` | 拔卡前安全弹出；在相机里重新格式化；卡死时关机 → 拔电池 → 拔卡 |

## 5. 注意

- **不要在相机写卡时拔卡**：媒体写事件是载荷入口，也是日志写入时机。
- **换 `NOVALUTS.BIN` / S5L / `NOVAUI.CFG` 不会自动重读**：闸门只比 `NOVAHOLD.CFG`。
  要同时改 CFG（或换镜像/拔电池）才会跑完整 entry。
- **备份要包含 CFG 与 LOG**：只换 BIN 无法复现同一趟的配置。
- 实验卡在 `out/card-*`，日常不要用（AWAY 卡会清相机 OSD 信息）。
