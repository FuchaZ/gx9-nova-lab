# GitHub GX9 / Lumix 项目复查（2026-12-07）

> **文档状态：历史快照（2026-12-07/08）**。上游仓库状态以实时 GitHub 为准；
> 本文的价值是当时的项目清单与交叉锚点，不是“最新推荐”。
>
> **2026-12-08 后记**：按本文建议做真冷启动复测后，三键 AF 灯亮、门通过。
> 之前“三键不可用”的主要原因是 `GX9_stage1` / `GX9_auto_stage1` 把 `0x83F7905E`
> 改成了 `bl 0x84758000`（`0x84758000` = `bx lr`），不是门本身。
> 详见 `GX9-刷机路径与更正.md` §7.2、§8.2a。
>
> **2026-12-08 晚：路线补充**：一位未公开作者展示了 GX9 NOVA 热插拔/自绘 UI 进展
> （未公开 GitHub，12-09 回复）；截图指纹不在 GX9-nova 公开仓库。路线对照与离线清单见
> `out/analysis-route-split-and-offline-plan.md`。

> 只读调研：GitHub API + raw 文件 + 本仓库离线文件。**未连接相机、未刷写。**
>
> 关联：`out/analysis-github-recon.md`（2026-12-06 首次侦察）、`out/analysis-native-loader.md`、`GX9-地址表-v0.md`。
>
> 本次目的：确认昨天侦察之后上游有没有新进展、有没有漏掉的 GX9 项目，以及哪些东西可以直接用于当前卡点（三键 / 启动路径 / loader）。

---

## 0. 一句话结论

| # | 结论 |
|---|---|
| 1 | **最直接、最活跃的相似项目仍是 `flickering-star/lumix-firmware-research`**。它在 2026-12-06 发布了 **updater 0.2.16**，首次提供 **GX9 SD 插件投递**（`GX9V15.PLG` + program 内 loader），并公开了昨天还 404 的 `gx9_plugin_fixed.c`、`gx9_native_plugin_loader.c`、`gx9_lut_*` 全套源码。 |
| 2 | 该项目的 **`docs/models/gx9.md` 明确写着：日版 GX7MK3 的 MC282.upd 启动已被机主确认，组合键 = Playback + AF/AE LOCK + UP**。这正是本项目的三键。**全球版 GX9 的组合键仍未独立确认。** |
| 3 | 两边是**同一个固件**：官方包 SHA-256、`program` / `eep_fix` 明文 SHA-256、AES key 地址 `0x847502C4`、policy 地址 `0x83F1801A` 全部一致。上游的地址、补丁、loader 可以直接对照，不需要重新推导。 |
| 4 | **`iampaulc/lumix-gx9-firmware-tools`（2026-12-07 新建）没有想象中有价值**：它只做了 36 分区提取；`program` 仍是密文（flags=3），所谓 “Ghidra 12.2 C decompilation” 只反编译了 `focus_selec` 数据分区的前 6 个异常向量，产出 1.6 KB 的 `halt_baddata()`。 |
| 5 | NOVA 仍然**不支持 GX9 / GX7MK3**（对应 issue #5、#10 只是功能请求）；GX8 模拟器、G9、G97、Luminol（S5）都是方法/架构参考，不能直接搬固件或地址。 |

---

## 1. 2026-12-06 侦察之后的新变化

| 项目 | 昨天（12-06）的记录 | 今天（12-07）确认的事实 | 对本项目的意义 |
|---|---|---|---|
| `flickering-star/lumix-firmware-research` | “未维护、无支持”；`gx9-sd-boot.md` / `gx9-plugin-resident.md` / `research/gx9_native_plugin_loader.c` 在公开仓库和 3 个 fork 里都 404 | **12-06 16:19Z 发布 updater 0.2.16**，提交信息：`Release updater 0.2.16 with GX9 plugin delivery and previous GM5 LUT target`；`research/code/patches/gx9-luts/` 下已有 `gx9_plugin_fixed.c` / `gx9_native_plugin_loader.c` / `gx9_lut_*` 完整源码；`docs/models/gx9.md` 已更新 | 上游没有停更，GX9 插件方案已从“文档描述”变成“已发布产物 + 源码” |
| 同上 | 只做到“原生代码走通 + 参数/路径正确”，没有真机按键/SD 启动 | **`docs/models/gx9.md`：日版 GX7MK3 startup UPD owner-confirmed，Playback + AF/AE LOCK + UP while powering on**；`docs/guides/known-issues.md` 第 14 行重复确认；全球版 GX9 chord 仍未确认 | 直接回答本项目待办 #2/#3：三键路径在日版 GX7MK3 上确实可用（国行 GX9 同组，2026-12-08 实测），问题很可能在**按键时序/电源状态**，而不是门本身 |
| 同上 | 没有公开 GX9 插件二进制 | `apps/lumix_updater/patches/gx9/GX9V15.PLG`（36,564 B）、`plugin-program.lxdp`、`plugin-eep_fix.lxdp`、`catalog.json` 全部在仓库里 | 可以离线分析其 64 B 头、4 KiB 入口、落点 `0x04773000`、原生 API 用法 |
| `iampaulc` 系列 | `open-camera-firmware` 的 `brands/lumix.mjs` 里没有 GX9 定义 | 新增 **`iampaulc/lumix-gx9-firmware-tools`**（12-07 08:56Z 创建，09:12Z 推送）；`open-camera-firmware` 的 `models.json` 新增 `lumix-dc-gx9`，支持级别 **READ-ONLY info/unpack，NO CFW** | 只能拿它的分区表/IV/flash 地址做交叉校验；**不能拿它当反编译结果** |
| `LumiMod` 组织 | 只记录了 `s5-emulator` / `lumix-s5-v29-firmware` | `LumiMod/Luminol` ★257（12-06 更新）是 S5 的“一次刷底座 + SD 插件热插拔 + 拔卡回原厂”完整套件；`LumiMod/Lumix_Tool` ★110（S5 工具箱）；两者仓库里 **0 个 GX9 文件** | 架构参考价值高于代码复用价值；尤其“SD 插件热加载 + 安全模式”正是本项目想要的方向 |
| `frxncyyy/nova` | GX80/GX85/GX7 Mark II 的 SD 卡 mod | 12-07 仍在更新；issue **#5 “Any plan to support gx9?”**、**#10 “gx9 please”** 均 open，官方未支持 | GX9 的 NOVA 移植没有上游可抄，需要本项目自己做；NOVA 只提供 GX80 的架构参考 |
| `gavenomix/lumix-gx8-emulator` | ★★★★★ 相关性（当时记录） | ★2，12-04 更新；README 明确：模拟真实 GX8 固件、启动链、SD 卡、按键、service mode、ROM BACKUP，**不含固件/key/刷写工具** | “先模拟、再上机”的方法参考；GX8 ≠ GX9，不能直接跑 GX9 固件 |
| `flwrgirl/lumix-g9-firmware` | ★★★ | 12-07 更新；49 组件解码、签名验证、QEMU/Unicorn；明确“**没有验证过的硬砖恢复方法**” | G9 ≠ GX9；方法参考 |
| `HNGSeries/lumix-g97-reverse` | ★★★ | 12-04 更新；service USB 入口 = `DISP + AF/AE LOCK`；CAMERA INFO = `Playback + AF/AE LOCK` → `Playback + MENU/SET` + Left×2（info-only，无 USB） | 同代按键/服务模式交叉参考，见 §4.2 |

---

## 2. 项目清单（按与本项目的相关性排序）

### A. GX9 直接相关

| 仓库 | ★ | 最近更新 | 能提供什么 | 局限 |
|---|---:|---|---|---|
| **`flickering-star/lumix-firmware-research`** | 13 | 12-06 | GX9/GX7MK3 1.5 的容器/认证/策略/SD 更新路由/USB 原生协议；**GX9 SD 插件加载器 + LUT 全套源码**；updater 0.2.16 的 GX9 baked/plugin/restore 三种投递；日版 GX7MK3 三键启动确认 | **无完整刷写/恢复方案**（README 明确“No complete physically validated host procedure”）；GX9 两种投递都可能 power-cycle 后间歇失效；Quick Menu 闪烁；全球版 GX9 组合键未确认；仓库自述“AI slop warning” |
| **`hoangphi01/GX9-nova`** | 1 | 12-07 | **NOVA 的 GX9 移植 fork**：GX9 loader/payload/PC 模拟器/注入工具；`GX9-SERVICE-MODE.md`（真实 GX9 硬件确认）、`GX9-BOOTSTRAP.md`（启动 chord/policy）、`GX9-MVP.md`（原生 Photo Style/Quick Menu hook）；模拟器四阶段通过（LUT core、menu-from-real-RAM、lut9→native、SD-boot path） | **WIP，不是可安装发布**；卡在 first-install bootstrap（policy=1 持久化；USB `04da:2370` 只能写 RAM，不能 commit/flash；service mode 下 imaging pipeline idle）；README 截图仍是 GX80；需真实 GX9 验证 |
| **（未公开）GX9 NOVA 热插拔项目** | — | 12-08 | 真机载荷从卡启动、冻结交换/864×480 UI、按键选行、1 分钟热迭代、`verify_all.sh` | 未公开 GitHub；作者 12-09 回复；截图指纹与 GX9-nova 公开 main 不符；**不要根据截图安装** |
| **`iampaulc/lumix-gx9-firmware-tools`** | 0 | 12-07 | 36 个分区的文件偏移/大小/flash 地址/IV/明文 digest 的 `partitions.json`；官方 `GX9__V15.bin` 原包 | 只读；`program` 仍是密文；Ghidra 导出只有 `focus_selec` 的 6 个异常向量；README 的 “decompilation” 名不副实 |

### B. 同代 / 同平台（GX 系列、G9、G97、GX7）

| 仓库 | ★ | 最近更新 | 能提供什么 | 局限 |
|---|---:|---|---|---|
| **`frxncyyy/nova`** | 82 | 12-07 | GX80/GX85/GX7 Mark II 的 SD 卡启动 mod、S9 风格菜单、LUT/胶片模拟、PC 模拟器；本仓库 `.nova-src` 就是它 | **不支持 GX9 / GX7MK3**（MC262 ≠ MC282）；issue #5/#10 只是请求 |
| **`gavenomix/lumix-gx8-emulator`** | 2 | 12-04 | 真实 GX8 v2.2 固件的四核 ARM 模拟器；启动链、SD 卡、按键、service mode、官方更新流程；可点击的浏览器界面 | GX8 ≠ GX9；自带固件/key；不提供刷写/恢复 |
| **`flwrgirl/lumix-g9-firmware`** | 13 | 12-07 | G9 2.7（MC471）49 组件解码、5 轮 AES、ECDSA、QEMU/Unicorn、恢复/打包文档 | G9 ≠ GX9；明确无硬砖恢复 |
| **`HNGSeries/lumix-g97-reverse`** | 2 | 12-04 | G97（MC3241）service USB 完整协议、0x9b/0x5c/0x9c 帧、GX9 协议模板、硬件恢复选项 | G97 ≠ GX9；无 GX9 新地址 |
| **`iampaulc/lumix-gx7-firmware-tools`** | 0 | 12-07 | GX7（不是 GX7MK3）只读容器分析；同一批自动生成仓库 | 与 GX9 无直接关系 |

### C. 架构 / 方法参考（其他 Lumix 机型）

| 仓库 | ★ | 最近更新 | 能提供什么 | 局限 |
|---|---:|---|---|---|
| **`LumiMod/Luminol`** | 257 | 12-06 | S5 的“刷一次轻量底座 + SD 卡插件热插拔 + 拔卡 100% 回原厂 + 异常重启熔断 + 离线救砖”；实时 LUT、6K Open Gate、提示音、菜单壁纸等 | **只支持 DC-S5 / S5D（V2.90）**；仓库 0 个 GX9 文件 |
| **`LumiMod/Lumix_Tool`** | 110 | 12-06 | S5 的本地离线工具箱：LUT、音效、6K 开锁、内存诊断、USB 连接引导；USB 连接提示“按住回放 + AF-ON 再拨电源” | 只支持 S5；对 GX9 只能参考其按键时序和 USB 工具形态 |
| **`LumiMod/s5-emulator` / `s5-update-bypass` / `s5-autofocus-research`** | 1–3 | 11 月底 | S5 的 QEMU 模拟、service-mode RAM 工具（关闭更新 ECDSA 校验）、AF 研究 | S5 ≠ GX9 |
| **`iampaulc/open-camera-firmware`** | 74 | 12-07 | 零依赖容器解析/解包工具包，135 个已验证机型；`models.json` 里有 `lumix-dc-gx9` | GX9 只读、NO CFW；`brands/lumix.mjs` 没有 GX9 专门实现 |
| `ShaoCI-Hz/lumix-fullframe-reverse`、`doubleloves/lumix-s5m2x-research`、`Rzbck/OpenGH5`、`d3n3m4/yipeng-gh5s` 等 | 3–24 | 12 月 | S5M2X/GH5 的 UPD 容器、签名、任意 RAM 写、恢复风险 | 与本项目无直接代码复用 |

### D. 搜索到但无关

`gx9` 关键词的 57 个结果里绝大多数是用户名/课程/游戏/公司仓库；`MC282` 只有 `MC2820005/MC2820005`（个人 profile 仓库）；`gx7mk3` 为 0 个结果。**没有第三个完整的 GX9 固件项目；`hoangphi01/GX9-nova` 是 NOVA 的 GX9 移植 WIP（见上表）。**

---

## 3. 与本项目的逐项对照（可复现的硬证据）

### 3.1 固件同一性

| 项 | 本项目 | 上游 `flickering-star` | 结论 |
|---|---|---|---|
| 官方包 SHA-256 | `c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801` | `models.py`：`bin_sha='c08354c91d...f2f5b801'` | **完全相同** |
| `program` 明文 SHA-256 | `72f1c9063ed462c6105f1f7ddfadef582d7c832a6aa394ce1e87a1790b03c65c` | `catalog.json`：`program.source_sha256` 同值 | **完全相同** |
| `eep_fix` 明文 SHA-256 | `e1a6a8d65902cdc8755aa38562411e9b33e4c2234c028182881883e1b4bf3fa2` | `catalog.json`：`eep_fix.source_sha256` 同值 | **完全相同** |
| AES key | `0x847502C4` | `key_page=0x84750000`、`key_offset=0x2c4` | **相同** |
| policy 半字 | `0x83F1801A`（= `program+0x9801A`） | `policy_ram=0x83f18000`、`policy_ram_offset=0x1a` | **相同** |
| 组件数 | 35 个非空（官方 36 条目录记录） | 36 条目录记录、35 个非空 | **相同** |
| 官方文件名 | `GX9__V15.bin`（日版回放名 `GX7M3V15.bin`） | 同 | **相同** |

> 结论：上游的补丁 delta、loader、PLG、证据文件都是针对**同一份 1.5 明文**，地址可直接对照。唯一要注意的是：上游 `apps/lumix_updater/gx9.py` 里的 `program` 是 9,895,936 B 明文，与其 `source_sha256` 一致；本项目 `out/fw15/program.bin` 也是同一明文。

### 3.2 方案差异

| 项 | 本项目 | 上游 0.2.16 |
|---|---|---|
| 允许未签名更新的手段 | **换验签公钥**（`0x84622BAA` 写入项目公钥），自签名包 | **policy 1**（`eep_fix+0x1801A = 1`）跳过 ECDSA；改 `program` + `eep_fix`，包头版本改成 `0x0152`，重算 CRC |
| 代码投递 | `GX9_auto.bin`：把 10,705 B cube loader 打进 program，hook `0x83F79020`（或 `0x83F7901E`） | `plugin-program.lxdp`：把轻量 loader 打进 program；SD 根目录 `GX9V15.PLG` 提供 LUT 功能 |
| 插件格式 | 自定义 24 B 头 `GX9P`：magic/version/load/entry/size/crc | 64 B 头 `GX9SD001`：magic/version/header/payload/entry/…/crc/flags/dst |
| 插件落点 | `0x84770000`（loader 预留 `0x84770000..0x847F0000`，512 KiB） | `0x04773000`（运行时 `0x84773000`）——**正好落在本项目预留区内的 `+0x3000` 处** |
| 插件入口 | `0x84770020`（24 B 头之后） | `image + entry`，`entry=0`、`flags=1` → `0x84773001`（Thumb） |
| 已知结果 | `GX9_auto_stage1` 正常；`GX9_auto` v1–v6 均未达成读卡/LUT 目标；v6 黑屏已用 `PLAYBACK + Q.MENU` 救回 | 日版 GX7MK3 启动 UPD 确认；GX9 插件可加载但有 Quick Menu 闪烁 / power-cycle 间歇失效；无完整 USB 刷写流程 |

> 两条路线不是互斥的：上游的 policy1 是“让官方更新器接受改包”，本项目的换公钥是更彻底的“让官方更新器信任我们的签名”。上游的缓存/守卫哈希、组件 source/target 哈希可以直接用于本项目的构建自检。

### 3.3 上游 GX9 插件（`GX9V15.PLG`）实测结构

从 raw 文件下载后离线解析（36,564 B）：

| 偏移 | 值 | 含义 |
|---|---|---|
| 0 | `47 58 39 53 44 30 30 31` | ASCII `GX9SD001` |
| 8 | `02 00 00 00` | version 2 |
| 12 | `40 00 00 00` | 头长 64 |
| 16 | `00 10 00 00` | 加载 payload = **4096 B**（CRC 只覆盖这 4 KiB） |
| 20 | `00 00 00 00` | entry offset 0 |
| 24 | `05 01 00 00` | `0x105` = `GX9_SD_PLUGIN_PROFILE_15`（固件 profile，型号/版本绑定） |
| 28 | `47 58 39 00` | ASCII `GX9\0` 型号标签 |
| 40 | `ef 83 91 1c` | payload CRC32（与 `zlib.crc32(d[64:64+4096])` 一致） |
| 44 | `01 00 00 00` | flags=1 → Thumb |
| 48 | `00 30 77 04` | 期望加载地址 `0x04773000` |
| 52–63 | 0 | 保留 |

- 入口代码从 `0x40` 开始，是标准 Thumb 序言（`f0 b5 03 af ...`）。
- 文件尾部 32 KB 不是 loader 直接加载的 payload（本次未展开其用途）；LUT 库代码还会通过 `A:\GX9V15.LU0`、`A:\GX9V15.LU1`、`A:\GX9V15.LUT` 读取数据（见 `gx9_lut_sd_read.c`）。
- `gx9_plugin_fixed.c` 的路径常量拼出来是 **`A:\GX9V15.PLG`**，与 `catalog.json` 的 “Keep GX9V15.PLG at the SD root” 一致。**`gx9_plugin_fixed.c` 才是 0.2.16 实际使用的加载器**；`gx9_native_plugin_loader.c` 是更早的通用版，路径为 `A:\LUMIX\PLG.BIN`，且 header 校验规则不同（见 §3.4），不要按它放文件。

### 3.4 上游 loader 的原生 API（与本项目一致）

| 操作 | linked | 运行时 | 本项目记录 |
|---|---|---|---|
| path parser | `0x040ebb49` | `0x840ebb48`（`&~1`） | 同（`out/analysis-native-loader.md` §2） |
| open | `0x0409a0a5` | `0x8409a0a4` | 同 |
| read | `0x03fef621` | `0x83fef620` | 同 |
| close | `0x04098137` | `0x84098136` | 同 |

上游有**两个** loader，必须区分：

| 文件 | 路径 | 头校验 | 用途 |
|---|---|---|---|
| **`gx9_plugin_fixed.c`** | `A:\GX9V15.PLG` | magic `GX9SD001`、version 2、header 64、payload、entry、flags、**offset 24 == 0x105**、**offset 28 == `"GX9\0"`**、offset 32/36 == 0、CRC、offset 48 == `GX9_FIXED_STAGE` | **0.2.16 实际加载器**（model/version 绑定） |
| `gx9_native_plugin_loader.c` | `A:\LUMIX\PLG.BIN` | 同上，但要求 offset 24/28/32/36 **全部为 0** | 早期/通用原型；**不能加载 0.2.16 的 `GX9V15.PLG`** |

`gx9_plugin_fixed.c` 的完整流程：
`media check 0x040ebc85(0)` → `0x04177b0f(drive,1)` 检查 drive 是否就绪 → 需要时 `0x04179d07(&drive,0,0)` prepare → `parse_path("A:\GX9V15.PLG")` → `open(flags 0x0401)` → 读 64 B 头 → 校验上述字段 → 分块读 payload（每块 `dma_sync` 前后各一次）→ CRC32 → `close` → 重建插件 API（`abi/bytes/firmware_profile/flags/image_address/image_bytes/workspace`）→ `code_sync` → 调 `entry | flags` → 返回后再 `0x04179e73(prepared_drive)` release。

要点：
- **`close` 必须在调用插件入口之前完成**（上游注释：`Never leave a file open across plugin entry`）。
- 任何一步失败都 `close` 后返回 0，**不会阻塞开机**。这正是本项目 493 B loader 想达到的“失败必返回”语义。
- 它额外用了 4 个原生 API：`0x040ebc85`、`0x04177b0f`、`0x04179d07`、`0x04179e73`；本项目 493 B loader 目前只有 path/open/read/close，若要对齐 0.2.16 行为需要补齐。
- `read` 的 `0xA006` 是 FAT 正常 EOF 细节，仍要求 result=0 且 count 精确；对应本项目 `read` 语义待确认项。

### 3.5 三键 / 启动路径

上游 `docs/models/gx9.md` 原文：

> Japanese GX7MK3 startup UPD is owner-confirmed with **Playback + AF/AE LOCK + UP while powering on**. Global GX9 activation remains independently unconfirmed.

上游 `research/evidence/firmware/gx9-sd-update-route.json` 的硬件门模型：

| 项 | 值 |
|---|---|
| 外层入口 | `0x03f7901e` → 调用选择器 `0x03f7905e` |
| 选择器入口 | `0x03f7bf94` |
| updater checkpoint | `0x04014f80` |
| 文件名顺序 | `a:\MC282e.upd` → `a:\MC282.upd` |
| 键码门 | `0x041b5de2`，要求掩码 **`0x508`** |
| 掩码分解 | `0x500` + `0x8` → **AF/AE LOCK + PLAYBACK + UP** |
| raw ADC | `0x0621935a` 三个半字：`0x0` / `0x183` / `0xb8`（通道 0/1/2 缺一即失败） |
| 外层附加条件 | `0x7F093080` bit5 为 0 + media/GPIO predicate `0x041e7e3c` 为真 |
| 证据限制 | “No physical button combination has been established from decoded mask 0x508.”（验证器内；但 `docs/models/gx9.md` 的 owner-confirm 是独立信息） |

> 与本项目 `GX9-地址表-v0.md` §6.6 完全吻合：`0x841B5DE6` 的 `bics r1,r0,#0x508`，`0x508 = 0x400|0x100|0x008 = AF/AE LOCK|PLAYBACK|UP`。
>
> 差异只在**操作时序**：上游写的是 “while powering on”（**按住三键再拨电源**）；本项目此前 trace 的失败场景是“开机瞬间按”，并观察到 ADC 未采样。这与 GX8/G97/Luminol 文档里的“先按住回放 + AF/AE LOCK，再把电源拨到 ON”一致。**这是当前最值得做的一次零成本真机复测。**

> **⚠️ 区域差异（2026-12-08 新增）**：`0x508` 的位是确定的，但**物理键名按区域/键名表不同**。
>
> | 区域/机型 | 启动更新组合 | 依据 |
> |---|---|---|
> | **国行 GX9（本机）** | **Playback + AF/AE LOCK + UP** | 真冷启动实测 AF 灯亮、读包/校验走通 |
> | 日版 GX7MK3 | 同一组 | `flickering-star` owner-confirmed（国行与日版一致） |
> | 全球 GX9 | **UP + DELETE + MOVIE** | `hoangphi01/GX9-nova` 从 key-name table `0x045563c4` 推导：`0x008=UP`、`0x100=DELETE`、`0x400=MOVIE`；`0x508` 正好是这三位；待硬件低风险确认 |
>
> 两套组合不要混用。先确认机器区域/键名表，再用对应组合。GX9-nova 的 `GX9-SERVICE-MODE.md` 还给出另一套 service mode 组合：`AF + Playback + WB` 开机，然后 `AF + MENU/SET + Left`（真实 GX9 硬件确认）；与本项目此前用的 `P 档 + Playback + AF/AE LOCK + →` 不同，值得零成本对照。

### 3.6 上游已知问题（不要误以为它已经“解决 GX9”）

`docs/guides/known-issues.md`：

| 项 | 状态 |
|---|---|
| GX9 baked LUTs | Quick Menu 切换在 LCD/EVF 上闪烁，连原生风格也会 |
| GX9 activation | 两种投递都可能 power-cycle 后间歇失效；SD 插件不是持久化修复 |
| GX9 app validation | Mac/Windows app 有机主测试；**未覆盖 Mac 上的 GX9 工作流，也未覆盖“新刷 app 生成的插件输出”** |
| GX9 startup UPD | **GX7MK3 UP chord 机主确认；全球 GX9 chord 仍未独立确认** |
| USB firmware flashing | 没有完整、物理验证过的主机流程 |
| Dual I.S. 2 | 没有验证过的 GX9 升级 |
| Full camera/LCD emulator | 未实现 |
| Whole-firmware C rebuild | 未完成 |

README 还挂着：

> **AI slop warning:** All original project code was written by a chatbot. Flashing Panasonic cameras is risky because recovery options are limited. No independent GM1/GM5 processor-ROM recovery procedure is validated here; a bad update can leave a camera unusable.

---

## 4. 可以直接借鉴的东西（按价值排序）

### 4.1 三键操作的时序（零成本，最高优先级）

**不要刷任何东西**，先做一次真机复测：

1. 满电电池，SD 卡根目录只放 `MC282.upd`（日版 GX7MK3 启动路径；国际版 GX9 可试 `MC282e.upd`，注意选择器优先 `MC282e.upd`）。
2. **先按住 Playback + AF/AE LOCK + UP 不放**，再把电源开关拨到 ON（不是等开机后再按，也不是拔电池冷启动）。
3. 观察：AF 灯、屏幕、是否进入更新确认。
4. 对照组：不插卡，按住同样三键上电；再对照组：`PLAYBACK + Q.MENU` + 插卡（本项目已验证的救砖组合）。

如果这次能进更新确认，本项目待办 #2（三键路径）就从“未解”变成“时序问题”，且不需要动 `0x841E7E40` 门。若仍失败，再考虑上游的 raw ADC 模型（`0x0621935a` 三通道）和 `0x7F093080` bit5。

### 4.2 `PLAYBACK + Q.MENU` 的机制旁证

G97 的 README 给出同代机型的按键地图：

- service USB：`DISP + AF/AE LOCK`（模式盘 P、插卡、先关机，再按住上电）。
- **CAMERA INFO（只读诊断，无 USB）：`Playback + AF/AE LOCK` → 再按住 `Playback + MENU/SET` + Left×2。**

GX9 的 `PLAYBACK + Q.MENU` 很可能对应类似的“回放/诊断”路径，而不是更新路径。这解释了它为什么能在 v6 黑屏态救砖：显示/键扫描已部分工作，回放路径不依赖 `0x841E7E40` 的 media/GPIO 门。建议在本项目里静态定位 `Q.MENU` 键码与回放任务入口，和 G97 的 CAMERA INFO 路径对照。

### 4.3 上游 loader / 插件源码（离线对照，不刷）

优先读这几个文件（都是 raw 文本，不需要编译）：

| 文件 | 用途 |
|---|---|
| `research/code/patches/gx9-luts/gx9_plugin_fixed.c` | **0.2.16 实际 loader**：`A:\GX9V15.PLG`、header profile `0x105` + model `GX9`、drive prepare/release、CRC、`close` 顺序 |
| `research/code/patches/gx9-luts/gx9_native_plugin_loader.c` | 早期/通用 loader 原型（header 24/28 必须为 0，**不能**加载 0.2.16 的 PLG） |
| `research/scripts/patches/gx9_plugin_format.py` | `GX9V15.PLG` 的 header 24/28 字段定义（profile 0x105、model tag `"GX9\0"`） |
| `research/code/patches/gx9-luts/gx9_plugin_platform.c` | 四个原生 API 的绑定（`parse_path=0x040ebb49` 等） |
| `research/code/patches/gx9-luts/gx9_sd_boot_router.h` | SD boot ABI（stock/Linux/plugin/standalone 四种路由） |
| `research/code/patches/gx9-luts/gx9_lut_sd_read.c` / `gx9_lut_install_sd.c` | `A:\GX9V15.LU0/.LU1/.LUT` 的读/装 |
| `apps/lumix_updater/gx9.py` | policy1 的完整读写/回滚/校验流程；36 组件目录解析；baked/plugin/restore 三种 build |
| `apps/lumix_updater/patches/gx9/catalog.json` | 每种选择的 source/target SHA-256、`write_bytes`、`extra_files`（PLG 的 sha256） |

与本项目 `out/analysis-native-loader.md` 的 493 B loader 对照，重点看三件事：

1. **头格式**：上游 64 B `GX9SD001` vs 本项目 24 B `GX9P`。如果想让本项目 loader 能直接吃上游 `GX9V15.PLG`，需要支持 64 B 头、校验 `0x105`/`"GX9"`/CRC，并把 `dst=0x04773000` 纳入允许落点；否则维持 `GX9P` 即可。
2. **API 语义**：上游 `read` 用 `status[2]`、`dma_sync` 前后各一次、`close` 必须在插件入口前完成；这比本项目 493 B 原型更完整，可直接补上 `dma_sync`/`code_sync` 和 `0xA006` EOF 处理。`gx9_plugin_fixed.c` 还多了 drive prepare/release（`0x04177b0f` / `0x04179d07` / `0x04179e73`）和 media check（`0x040ebc85`）。
3. **失败路径**：上游任何失败都 `close` 后返回 0；本项目 loader 的“失败调原函数”语义一致，但要把 `close` 放在跳转之前（上游注释明确“Never leave a file open across plugin entry”）。

### 4.4 分区表 / 构建自检

`iampaulc/lumix-gx9-firmware-tools/decrypted_partitions/partitions.json` 提供 36 条记录：

- `fileOffsetHex`、`size`、`flashAddrHex`、`flags`、`encrypted`、`digestHex`（明文 SHA-256）、`ivHex`。
- `program`：`fileOffset=0x14000`、`size=9,895,936`、`flashAddr=0x00080000`、`flags=3`、`encrypted=true`、`digest=72f1c906…`。
- 其余 `loader1/2/3`、`postboot1..5`、`eep_*`、`rootfs1/2`、`zimage`、`dtb` 等与 `out/fw15/` 一一对应。

用途：
1. 交叉校验 `tools/fw15_extract.py` 的偏移/IV/明文 digest；
2. 给 `pkgdiff` / 造包链增加一组独立来源的期望值；
3. 注意：**`03_program.bin` 只是从容器切出的密文**，不要拿它当明文反汇编；它的 `digestHex` 才是明文哈希。

### 4.5 架构参考：Luminol（S5）与 GX8 模拟器

- **Luminol**：一次刷“防变砖底座”，之后所有功能是 SD 卡插件；编辑 `MODS\LIST.TXT` 启停；拔卡 100% 回原厂；异常重启熔断；离线救砖。它与本项目“GX9 auto loader + SD 插件”的目标形态最接近，虽然 CPU/固件不同。可借鉴的是**产品结构**（底座最小化、插件热插拔、失败回退、安全模式），不是代码。
- **GX8 emulator**：真实固件四核模拟、启动链、SD 卡、按键、service mode、官方更新流程。它证明了“先在模拟器里把启动/按键/更新跑通，再上真机”的方法；本项目目前只有静态反汇编 + 真机，缺一个可执行模型。若后续要验证三键/loader，这是可参考的路线（但 GX8 的固件/key/硬件模型不能直接用于 GX9）。

---

## 5. 不要照搬 / 风险

| 项 | 原因 |
|---|---|
| 直接刷上游的 `plugin-program.lxdp` / `GX9V15.PLG` | 上游包针对**官方 1.5 + policy1**，本项目已换公钥、自签名；直接刷会破坏现有验签链，且上游自己说全球 GX9 未确认、插件间歇失效 |
| 把 `iampaulc` 的 `03_program.bin` 当明文 | `flags=3`、`encrypted=true`；它只是密文切片。Ghidra 导出只处理了 `focus_selec` 数据分区，产出是异常向量，不是 program 的反编译 |
| 用 `gx9_native_plugin_loader.c` 里的 `A:\LUMIX\PLG.BIN` 或它的 header 校验 | 那是早期通用版；0.2.16 实际用 `gx9_plugin_fixed.c` + `A:\GX9V15.PLG`（header 24/28 = `0x105` / `"GX9"`） |
| 把 `0x04773000` 当成本项目已验证的落点 | 上游选它，但本项目未在真机验证该区间是否被 program 使用；本项目已验证的是 `0x84758000`（blob）和 `0x84770000..0x847F0000`（loader 预留插件区）。`0x84773000` 落在预留区内，可作为候选，但上真机前要先确认 |
| 把 Luminol/Lumix_Tool 当 GX9 工具 | 两者仓库里 0 个 GX9 文件，只支持 S5 |
| 把 GX8 模拟器当 GX9 模拟器 | GX8 固件/key/硬件模型与 GX9 不同；仓库明确不提供固件/key |
| 期待上游提供硬砖恢复 | 上游 README/known-issues 明确：无完整 USB 刷写流程、无 GX9 备份/恢复、无完整模拟器 |
| 直接安装 `hoangphi01/GX9-nova` 的任何产物 | WIP、不是可安装发布；first-install bootstrap（policy=1 持久化）未解决；README 截图仍是 GX80；需要真实 GX9 验证 |

---

## 6. 建议下一步（按优先级）

| # | 动作 | 成本 | 预期收益 |
|---|---|---|---|
| 1 | **零成本真机复测三键时序**：先按住 Playback + AF/AE LOCK + UP，再拨电源；SD 根目录只放 `MC282.upd`（日版）/`MC282e.upd`（国际版） | 低，可逆 | 直接验证上游 owner-confirmed 的路径是否适用于本项目；若成功，待办 #2 解决 |
| 2 | **离线对拍上游 loader**：把 `out/analysis-native-loader.md` 的 493 B loader 与 `gx9_plugin_fixed.c`（0.2.16 实际）为主、`gx9_native_plugin_loader.c`（通用原型）为辅逐项对照（64 B 头、CRC、`dma_sync`、`close` 顺序、`0xA006` EOF、落点、drive prepare/release） | 低，纯离线 | 补上 API 语义和失败路径；决定是否兼容 `GX9SD001` 格式 |
| 3 | **用 `partitions.json` 交叉校验 `out/fw15/`**：偏移/IV/明文 digest/36 条目录记录 | 低，纯离线 | 给造包链增加独立来源的自检；确认 `fw15_extract.py` 无偏差 |
| 4 | **静态定位 `PLAYBACK + Q.MENU` 路径**：Q.MENU 键码 → 回放/诊断任务 → 与 G97 CAMERA INFO 路径对照 | 中，纯离线 | 解释 v6 救砖机制；可能找到比 `0x83F79020` 更安全的 hook 点 |
| 5 | **若要追功能，优先 SD 插件而不是 baked LUT**：参考上游 `GX9V15.PLG` 的 64 B 头 + 4 KiB 入口 + 外部 `.LU0/.LU1/.LUT` 数据 | 中 | 避免每次改 LUT 都重刷；但先在自己的 loader 上验证，不要直接刷上游包 |
| 6 | **监控上游 releases**：0.2.17+、`research/code/patches/gx9-luts/`、`docs/models/gx9.md` | 低 | 上游仍在活跃（12-06/12-07），全球 GX9 chord / 间歇失效可能后续更新 |
| 7 | **读 `hoangphi01/GX9-nova` 的 GX9 文档**：`GX9-SERVICE-MODE.md`（`AF+Playback+WB` → `AF+MENU/SET+Left`）、`GX9-BOOTSTRAP.md`（`UP+DELETE+MOVIE`、policy=1、`MC282.upd`）、`GX9-MVP.md`（Photo Style/Quick Menu hook） | 低，纯离线/零成本真机 | 区域组合键/service mode 对照；其 NOVA 移植代码可作为本项目 Phase 3+ 参考 |

---

## 7. 链接

- https://github.com/flickering-star/lumix-firmware-research
  - `docs/models/gx9.md`
  - `docs/guides/known-issues.md`
  - `apps/lumix_updater/gx9.py`
  - `apps/lumix_updater/patches/gx9/catalog.json`
  - `research/code/patches/gx9-luts/`
  - `research/evidence/firmware/gx9-sd-update-route.json`
- https://github.com/iampaulc/lumix-gx9-firmware-tools
- https://github.com/iampaulc/open-camera-firmware
- https://github.com/iampaulc/lumix-gx7-firmware-tools
- https://github.com/frxncyyy/nova
- https://github.com/gavenomix/lumix-gx8-emulator
- https://github.com/flwrgirl/lumix-g9-firmware
- https://github.com/HNGSeries/lumix-g97-reverse
- https://github.com/LumiMod/Luminol
- https://github.com/LumiMod/Lumix_Tool
- https://github.com/LumiMod/s5-update-bypass
- https://github.com/LumiMod/s5-emulator

---

## 8. 本次核查方法（可复现）

```text
GitHub Search API:
  q=gx9 / "lumix gx9" / "lumix firmware" / "panasonic lumix reverse"
  q=gx7mk3 / MC282 / "DC-GX9 firmware" / "lumix gx7"
GitHub Repos API:
  /repos/{owner}/{repo}, /git/trees/HEAD?recursive=1, /commits, /issues
raw.githubusercontent.com:
  逐个读取 README、docs/models/gx9.md、catalog.json、gx9.py、
  gx9-luts/*.c/.h、gx9-sd-update-route.json、GX9V15.PLG
本地离线:
  sha256(out/fw15/program.bin) == 72f1c906…（与上游 catalog 一致）
  sha256(out/fw15/eep_fix.bin) == e1a6a8d6…（与上游 catalog 一致）
  zlib.crc32(GX9V15.PLG[64:64+4096]) == 0x1c9183ef（与 PLG 头一致）
全程未连接相机、未写任何设备。
```
