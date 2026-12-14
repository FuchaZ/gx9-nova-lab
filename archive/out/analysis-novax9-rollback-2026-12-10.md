# novax9 回滚与当前状态（2026-12-10 晚）

> 本文只记录已经发生的事实和已复验的字节；未复现的部分单独标为“未决”。
> 上游 `hoangphi01/novax9` 没有固件回滚方案；本次回滚使用的是本项目的自制恢复包。

---

## 0. 一句话

novax9 1.6 已成功刷入并实机试用，随后用本项目的 `0x0170` 恢复包回到
**1.5 / program 0x0153 / 项目公钥 / auto 桩 / 0x8407D030 卡钩子**；
当前新问题是 NOVA 菜单载荷不出现，且最新几次测试没有写出 `NOVAHOLD.LOG` 或
`GX9BOOT.RUN`，与相机间歇性报“重新插入 SD 卡/换一张卡”的挂载失败混在一起，尚未定因。

---

## 1. 上游 novax9 的回滚结论（A）

- `install.html` 第 4 步明确写：firmware flash 是 **“the one step you cannot undo”**。
- `Uninstall and revert` 只覆盖：
  1. 拔卡/删除 `GX9LDR.BIN`、`NOVALUTS.BIN` → 相机行为像 stock；
  2. service mode `ROM BACKUP (SD → DSC)` 写回 `GX9F.TXT` → 恢复 EEPROM 设置。
- 它**不提供**把 1.6 固件刷回 1.5 的包或步骤；README/FAQ 的 “reversible / card out = stock”
  只是运行时旁路，不是固件版本回退。
- 仓库当前 0 个 issue；`rollback`、`revert`、`downgrade`、`1.5`、`brick` 搜索均为 0 命中。

结论：回 1.5 必须走本项目自己的恢复链，不能等上游。

---

## 2. novax9 实机结果（用户观察）

- 2026-12-10 首次用 `GX9__V15.bin` `19d928fd…`（program 0x0151）在约 25% 中断；
  之后用 `be9bc7f3…`（program/header 0x0160）+ service mode 写项目公钥与
  `policy=1` 后刷入成功，设置显示 **1.6**。
- 实机试用发现两个问题（用户观察，未做独立代码归因）：
  1. 半按快门时取景会畸变/抽搐；
  2. LUT 没有真正写进照片文件。
- 这些现象与 novax9 的运行时载荷/兼容性有关；本项目随后转向回滚。

---

## 3. 本项目的回滚包与刷入结果（A）

### 3.1 恢复包

文件：`out/packages/GX9_minimal_v153_auto_card_v170.bin`

| 项 | 值 |
|---|---|
| 大小 | 102,538,240 B |
| SHA-256 | `8fa2d10184e6c9ffbd869c074013a7a3d5750f3f6778e1ca94e8c4c32be085eb` |
| 包头版本 | `0x0170`（高于 novax9 的 0x0160） |
| program 版本 | `0x0153`（`51 01 53 01`） |
| program 明文 SHA-256 | `9b4d579c5a023f5adfc4529380a9770f99ae0b60987a31a51ef90a00ad46a6a9` |
| 基包 | `out/packages/GX9_minimal_v153.bin` |

相对基包只改 76 B：

- `0x84622BAA`：官方公钥 → 项目公钥（64 B）
- `0x83F79020`：`3cf2ccfe` → `dff3eef7`（auto hook）
- `0x84759000`：FF → `10b55cf6dbf610bd`（8 B auto 桩）

保留基包的 `0x8407D030` 卡钩子（`21f6e6ff`）和 `0x03E9F000` 152 B loader stub。
其余 program 明文逐字节一致；目录 SHA、包头 CRC、项目 ECDSA 签名均通过。

### 3.2 刷入与回读

刷入时在 service mode 写入项目公钥 + `policy=1`（仅 RAM），随后回放模式选 Yes；
刷入成功。service mode 回读：

| 地址/项 | 读回 |
|---|---|
| `0x03F60000` | `51 01 53 01`（0x0153） |
| `0x83F79020` | `df f3 ee f7` |
| `0x84759000` | `10 b5 5c f6 db f6 10 bd` |
| `0x8407D030` | `21 f6 e6 ff` |
| `0x03E9F000` | `7f b5 88 b0 21 4c 22 4e …`（152 B stub） |
| 公钥 `0x84622BAA` | `a5 17 81 16 …`（项目公钥） |
| `eep_fix+0x1801A` | `0` |

这些值与 novax9 前的项目工作底包应有的形态一致：**program 0x0153 + 项目公钥 +
auto hook/桩 + 卡钩子/stub**。

---

## 4. 当前阻塞（未决）

### 4.1 NOVA 菜单不出现

- 恢复后测试 `out/card-safety-gates-2026-12-10/`（`1cda2a30…`，FUSE/SAFE/IDGATE 全开）
  以及同一载荷的 gates-off 变体，均未出现菜单。
- 最新几次测试卡根**没有** `NOVAHOLD.LOG`，也没有 `GX9BOOT.RUN`，说明载荷没有进入
  FUSE 闸门；不能据此判断菜单/显示层代码。
- 早期在 `GX9_minimal_v153` 底包上，canary 曾写出 `GX9TRIG.TXT`，证明
  卡挂载回调、stub、payload entry 在“挂载成功”时是通的。

### 4.2 卡挂载间歇失败

- 相机第一次插入时常报“重新插入 SD 卡/换一张卡”，重新插入后才正常；小概率但会直接
  导致本轮测试没有日志。
- 已在相机内格式化这张 128 GB 卡为 exFAT；格式化后第一次仍出现同类提示，故**排除单纯
  文件系统问题**，优先怀疑：
  - microSD + SD 卡套接触；
  - SD 卡金手指/写保护锁片；
  - 相机卡座触点。
- 卡上照片已备份到
  `<项目区>\_card_backup_2026-12-10`：
  72 个文件，955,285,122 B。

### 4.3 canary 版本

- 本次用 `gx9-nova-menu/port/gx9/payload_canary.c` 重新构建：
  `out/canary-build/canary.bin`，2,132 B，
  SHA-256 `9b810793eb6fec553b41979a9c5ec1946171f2f41aee75d838d9e0a1b258505e`。
- 文档曾记录 147 B；本次因共享 linker 的 0x800 对齐得到 2,132 B，但 GXLD 头/entry 正确，
  且在 `GX9_minimal_v153` 底包上写出了 `GX9TRIG.TXT`。

### 4.4 loader status canary（2026-12-10 晚）

- 为验证 `navv4` entry 的第一段 GX9S trailer 校验，另建
  `gx9-nova-menu/out/canary-build/status.bin`：2,180 B，
  SHA-256 `8e4266c1dad72a018ce61b7d64bee257ef8ce313e752d16df92fdd1945628017`。
- 实际写出的 `GX9STAT.TXT`：

  ```
  STATUS 03E9F100 00000000 00000884 00000000 00000001 00000000 00000000 00000000 00000000
  GXLD 00000884
  ```

  即 `fs_open=0`、`bytes_read=0x884`（2,180，实际文件长度）、`fs_close=0`、`ret=1`。
- 结论：当前 loader 的 `loader_status` 和 GXLD size 是正确的；`payload_verify` 的 `avail`
  不会因 status 为 1 MiB/0 而失败。`1cda2a30` 没有日志不是 GX9S trailer 的 `avail`
  问题，而是 entry 通过 seal 之后，在 `init_mem`/UI/data/显示初始化阶段崩或返回。

### 4.5 DISPHOLD read-only 探针（2026-12-10 晚）

- 载荷：`gx9-nova-menu/artifacts/GX9LDR_DISPHOLD.BIN` 11,060 B，
  SHA-256 `1f176e3baf0cbf7645b3986abc62b82c78dc3758d50706753c920ee24674ccfb`。
- 配置：`HOOK=0 / PROBE=1 / DRAW=0`，只读。
- 卡上 `HOOKDRAW.LOG`：

  ```
  NOVA-GX9 DISPHOLD v1 ... verdict=PROBEONLY why=0x00000000 cfg=9 site=0x0480A442 slot=0x03E9F098 stub=0 ...
  rec=0x07F98198 surf=0x0977A200 ... w=1280 h=720 stride=5120 ...
  PL0 out=0 sel=6 addr=0x19DB0800 sq=0x00000050 w=864 h=480
  ```

- 结论：`init_mem()`、CFG 解析、显示记录读取、`PL0` 几何全部正常；显示平面/记录不是
  当前失败点。剩余范围收敛到菜单载荷的 UI/数据初始化、install/近桩或 compose。

### 4.6 DISPHOLD hook 测试（洋红，2026-12-10 晚）

- 配置：`HOOK=1 / DRAW=1 / PATTERN=1 / HOLD=5000`；屏幕变成洋红并停住。
- `HOOKDRAW.LOG` 关键字段：

  ```
  when=install verdict=REFUSE why=0x00000021 cfg=11 site=0x0480A442 slot=0x03E9F098 stub=48
  frames=74 suppressed=1 passed=73 ... PL0 864x480
  ```

- `why=0x21` = `WHY_FUNNEL`（漏斗/字面量/邻居字节不符）。`stub=48`、`frames=74` 说明
  近桩已写入且钩子至少抑制过一帧；洋红是显示接管确实生效的证据。
- 当前最可能：上一个菜单载荷在 RAM 里留下了 funnel hook/近桩，DISPHOLD 的 install
  再检查时看到漏斗已改；必须拔电池 ≥10 s 清 RAM 后复测，不能只关电源/换卡。
- 若冷启动复测仍报 `why=0x21`，再进 service mode 读 `0x0480A442`、`0x0480A544` 和
  邻居字，确认 postboot1 漏斗字节是否与工作底包一致。

### 4.7 DISPHOLD 冷启动复测（成功，2026-12-10 晚）

- 拔电池 ≥10 s 后，用同一 DISPHOLD `HOOK=1/DRAW=1/PATTERN=1/HOLD=5000` 卡复测：

  ```
  when=final verdict=HOOKED-THEN-RELEASED why=0x00000000 cfg=11 site=0x0480A442 slot=0x03E9F098 stub=48
  frames=131 suppressed=130 passed=1 ... held_ms=5093
  ```

- 显示接管、近桩、compose、自动释放全部通过；洋红在约 5.09 s 后自行恢复。
- **4.6 的 `why=0x21` 是上一个载荷残留的 RAM funnel hook**，不是当前底包的永久问题。
- 证据：`out/hwlogs/20261210/DISPHOLD-HOOKED-THEN-RELEASED-2026-12-10T18-05-45.HOOKDRAW.LOG`
  （670 B，SHA-256 `6be929fcfb1d02257f067caf8fc294adec2b068a3f62ab3ffd09195ba3826740`）。

### 4.8 E1-only / E1B 缺失：卡写入异常（2026-12-10 晚）

- debug 包 `GX9LDR_NAVV4_DEBUG.BIN`（231,440 B / `92c9d542…`）在 entry 写出了
  `GX9E1.TXT`，但 `GX9E1B.TXT`（seal 后、`init_mem` 前）和 `GX9E2.TXT` 都没有写出。
- 离线 `payload_seal.py verify` 对 debug 包和原 `1cda2a30` 都返回 **PASS**：
  GXLD/GX9S、fmt/abi、长度、CRC 全部匹配；`loader_status` 定义（`sdk/gx9.h`）也确认
  `{open_rc, bytes_read, ret, tries, user[4]}`，`bytes_read` 在 +4，字段没有错位。
- 同一轮相机第一次插卡报 **“卡已满”**，拔出重插才正常；卡在 PC 上是 exFAT、127.9 GB
  可用、健康状态 OK。这个“卡满”与容量不符，和此前的“重新插入 SD 卡/换一张卡”一起，
  说明卡/卡套/卡座写入/挂载不可靠。
- 卡的实际形态是 **128 GB TF（microSD）+ SD 卡套**；卡是新的，用户没有备用 SD 卡。
  这是目前最可能、且成本最低的故障点：先换/重插卡套、直接读 microSD，再考虑卡或卡座。
- 因此 E1-only 不能作为“seal 失败”或“init_mem 崩溃”的可靠结论；后续 marker 可能只是
  写卡失败。**在该卡稳定写入之前，停止用 marker/菜单结果判断载荷。**
- 暂停状态下的下一步：重插/更换 TF 卡套、清洁金手指/卡座、直接读 microSD；若仍报
  “卡满/重新插入”，在本卡上做 2 GB 写读校验，或经用户确认后重分区成 32 GB FAT32；
  稳定后再写 canary/status，最后测 `1cda2a30`。

---

## 5. 当前卡与待测

当前卡（暂停时）：相机格式化后的 128 GB exFAT，**TF + SD 卡套**；卡上有
`GX9LDR.BIN` debug 231,440 B + 语言包/LUT/CFG，以及 `GX9E1.TXT`。
该卡被判定为写入/挂载不可靠，**项目暂停在此，不再做硬件/载荷测试**。

待做顺序：

已完成：hybrid 固件回读、canary/status、DISPHOLD read-only/hook 冷启动、debug E1-only
与离线 seal 复验。当前阻塞不是载荷代码，而是 TF/SD 卡套的写入/挂载可靠性。

暂停后的恢复顺序（未执行）：

1. 重插/更换 TF 卡套，清洁金手指和卡座，直接读 microSD。
2. 相机内格式化；先连续写 canary/status，确认多个小文件都能落地。
3. 仍报“卡满/重新插入” → 2 GB 写读校验，或经确认重分区 32 GB FAT32；否则换卡/修卡座。
4. 卡稳定后再测 gates-off `1cda2a30`；若仍无菜单/无日志，再用 marker 包定位。

---

## 6. 证据与文件

| 路径 | 内容 |
|---|---|
| `out/packages/GX9_minimal_v153_auto_card_v170.bin` | 本次回滚恢复包 |
| `out/packages/GX9_minimal_v153.bin` | 基包 |
| `out/card-safety-gates-2026-12-10/` | `1cda2a30…` 安全闸门卡 |
| `gx9-nova-menu/out/canary-build/canary.bin` | 本次重建 canary |
| `<项目区>\_card_backup_2026-12-10` | 卡上照片备份 |
| `_recon/novax9-v0.1.0/` | novax9 发布物与静态分析 |
| `out/analysis-novax9-2026-12-10.md` | novax9 原始调研（历史） |

> 本文不把“菜单不出现”归因于单一原因；当前已排除的是“loader 完全不存在”和
> “当前固件仍是 novax9 1.6”。剩余变量是卡挂载可靠性与菜单载荷/底包兼容性。
