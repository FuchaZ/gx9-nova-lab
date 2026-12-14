# 架构：固件、加载链与卡载荷

> 状态：**现行**（2026-12-14）。本文只描述结构；当前值见 [`status.md`](status.md)，
> 地址的字节级证据见 [`analysis/addresses.md`](analysis/addresses.md)。

## 1. 三层结构

```
┌─────────────────────────────────────────────────────────────┐
│ 相机固件                                                     │
│  官方 GX9 1.5 明文 → 项目最小改动 0x0154                       │
│  0x8407D030 卡钩子（原 bl 0x8407C8EE）                         │
│  0x03E9F000 152 B stub                                       │
├─────────────────────────────────────────────────────────────┤
│ 加载链                                                       │
│  SD 卡 a:\GX9LDR.BIN → fs_read 到 0x00A13000                  │
│  GX9S trailer 校验（CRC）→ entry()                            │
│  介质写事件（type 0/2）触发，时机由固件决定                     │
├─────────────────────────────────────────────────────────────┤
│ 卡载荷（RAM only）                                            │
│  entry → gate（同 boot / 静默常驻）→ 安装                        │
│  keyhook / keyfilter / 显示钩子 / LUT apply 钩子 / FHOOK        │
│  UI 菜单 · LUT 引擎 · LUT 浮窗 · OpenVG（B 路线）              │
└─────────────────────────────────────────────────────────────┘
```

载荷**只改 RAM，不改固件**；异常时拔卡、拔电池即可回到原厂行为。需要持久化的只有
SD 卡根目录的配置与数据文件。

## 2. 加载链

| 阶段 | 位置 | 行为 |
|---|---|---|
| UPD 包 | `firmware/GX9__V15.bin` | 官方 1.5；解密后逐组件验 SHA-256 |
| 项目固件 | `0x0154` | `0x8407D030` 改为卡钩子；`0x03E9F000` 放 152 B stub |
| 触发 | 介质写事件 type 0/2 | 插卡后拍照/写卡才触发；不是每次开机都触发 |
| loader | `0x00A13000` | 读 `a:\GX9LDR.BIN`（1 MiB 上限），校验 `GX9S` trailer；`0x84758000` 是尾部 relay/跳板区 |
| entry | 载荷 `.text` | `payload_verify()` → 闸门 → `install()`；失败静默 `return 0` |
| 闸门 | `loader_status.user[]` | 同 build id + 同 CFG + 静默 `.bss` 存活 → repeat，不重复安装 |
| 驻留 | `.bss` 约 1.1 MiB | 静默载荷常驻；`QUIET=1` 下不弹菜单，按键唤出 |

关键约束：

- 显示钩子里**不做卡 I/O**（曾导致插卡即重启）。
- 写卡只发生在安全的 entry 上下文；拍照写卡事件会截断日志，重复日志不写卡。
- 冷启动首读可能丢 40 B trailer；`navv29` 在 `PV_NO_TRAILER` 时重读一次镜像。

## 3. 载荷模块

| 层 | 文件（`port/gx9/navv4/` 为主） | 职责 |
|---|---|---|
| 入口/闸门 | `navanav.c`、`loader_gx9.S`、`loader_pass.S` | entry、payload verify、tick 无关闸门、安装/卸载 |
| 菜单/UI | `nav_pages_v4.c`、`nav_menu.c`、`ui.c`、`ui_i18n.c`、`theme2.c` | 7 个 L1 项、48 行、409 值；Luminol 风三级焦点 |
| LUT | `lut3d.c`、`lutc.c`、`nav_lut*.c`、`lutgroups.h` | 3D LUT section、Cb/Cr 轴序、S5L 17³ 四槽、强度 11 档 |
| 浮窗（A） | `nav_float.c`、`nav_float_geom.c` | CPU raster 卡片、8 行 × 34 px、玻璃 alpha、`return 0` |
| OpenVG（B） | `nav_vg_state.c`、`stubp.S`、`s5_fw_fdl_gx9.c`（草案） | VG 状态括号、present 前 FHOOK、FDL 探针/封装 |
| 输入 | keyhook / keyfilter / keyswallow 相关文件 | 常驻键钩、按码过滤、组掩码 |
| 安全 | FUSE / SAFE / IDGATE、开机守卫、pix_guard | 固件身份白名单、站点自检、白屏防护 |
| 生成 | `port/gx9/cjk/`、`tools/` | 语言包、字体子集、LUT 打包、固件造包 |

> 具体文件与编译行以 `port/gx9/navv4/build_navv4_local.sh` 为准；模块说明见
> [`analysis/luminol.md`](analysis/luminol.md) 与 `port/gx9/navv4/README.md`。

## 4. 目录职责

| 目录 | 职责 | 是否入库 |
|---|---|---|
| `docs/` | 全部现行文档（唯一入口 `docs/README.md`） | ✅ |
| `tools/` | 固件解包、造包、验签、审计、LUT 打包 | ✅ |
| `port/gx9/` | 载荷源码（`navv4/` 为现行基线；`navv2/3/…` 为只读输入与回归） | ✅ |
| `usb/` | service mode 工具（会连相机，慎用） | ✅ |
| `patches/` | 从参考实现迁入前的历史补丁集（`0001..0028`） | ✅ |
| `p1-touch/`、`p2/` | 触摸/按键探针与回归 | ✅ |
| `out/` | 卡包、真机日志、实验产物（大二进制不入库） | 部分 |
| `archive/` | 历史过程、已闭环事故、旧文档 | ✅ |
| `repo/` | 上游 NOVA 快照（与 `.nova-src/` 同源） | ❌ 本地只读 |
| `.nova-src/` | 上游 NOVA 克隆（只读） | ❌ |
| `firmware/` | 官方固件包（102.5 MiB，SHA-256 锚定） | ❌ |

## 5. 构建与产物

- 构建脚本：`port/gx9/navv4/build_navv4_local.sh`；
- 日常迭代 `FAST=1`（约 32 s，跳过四个单线程 Unicorn 套件，产物与全量逐字节一致）；
- 出卡前去掉 `FAST=1` 跑全量（约 3–4 分钟，pages / navv5 / A3 / FDL / store / gate 等）；
- 产物：`out/GX9LDR_NAVV4.BIN`（载荷镜像，带 `GX9S` trailer）；
- 卡根最少：`GX9LDR.BIN` + `NOVALANG.BIN` + `NOVAHOLD.CFG`。

完整命令与校验见 [`operations/build.md`](operations/build.md)。

## 6. 运行时数据流

```
SD 卡根
  GX9LDR.BIN      载荷镜像（GX9S trailer：size + CRC）
  NOVAHOLD.CFG    启动配置（QUIET / LUTAPPLY / LUTKEEP / FLOAT / WAKEKEY …）
  NOVALANG.BIN    语言包（中文/English）
  NOVALUTS.BIN    LUT 记录表（8 条）
  LUT00..03.S5L   4 个 S5L 17³ 表
  NOVAUI.CFG      界面持久设置（store；O17 仍失败）
  NOVAUI.LUT      LUT 选择/强度（LUTSEL= / LUTPCT=）
        │
        ▼
loader → entry → gate → install
        │
        ├─ keyhook：长按 AF/AE 唤出，Fn2 退出
        ├─ 菜单：页/行/值 → 相机 setter 或 LUT 选择
        ├─ LUT：apply 钩子（0x8403E990）+ LUTKEEP
        └─ 浮窗：hook_swap 内画 front（A）/ present 前 FHOOK（B）
```

## 7. 安全边界

- **可读**：`0x80000000..0x84800000`、`0x90000000..0x94000000`；
- **绝对不读**：`0x40000000`、`0x70000000..0x80000000`（会冻结相机）；
- **绝不写**：`0x0F000000+`（NAND/字体区）、`0x8405056C` 函数入口、`0x841BAFC0`、
  `0x8407CF9A`、`0x83F79020`、EEPROM 校准区；
- **刷机风险**：三键在 program 已死时无效；唯一可靠救回是
  `PLAYBACK + Q.MENU` + 回滚包，详见 [`operations/rescue.md`](operations/rescue.md)。

## 8. 延伸阅读

- 地址与字节：[`analysis/addresses.md`](analysis/addresses.md)
- OpenVG/EGL/FDL：[`analysis/openvg-addresses.md`](analysis/openvg-addresses.md) ·
  [`analysis/fdl.md`](analysis/fdl.md)
- 门禁与构建：[`operations/build.md`](operations/build.md)
- 变更时间线：[`../CHANGELOG.md`](../CHANGELOG.md)
