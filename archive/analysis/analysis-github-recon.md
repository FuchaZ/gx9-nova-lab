# GitHub GX9 / Lumix 项目侦察

> **文档状态：历史快照（2026-12-06）**。上游状态以实时 GitHub 为准；后续复查见
> [`analysis-github-recon-2.md`](analysis-github-recon-2.md)。
>
> **2026-12-07 复查**：见 [`analysis-github-recon-2.md`](analysis-github-recon-2.md)。
> 上游已发布 updater 0.2.16（GX9 SD 插件），并确认日版 GX7MK3 三键启动；本文部分“404/未维护”结论已被更新。

> 2026-12-06 · 只读调研（不连接相机、不改固件）
>
> 目的：为当前卡点找外部参考——三键触发、启动链、恢复手段、LUT/插件加载。

---

## 0. 结论

| # | 结论 | 证据 |
|---|---|---|
| 1 | 最相关的是 **`flickering-star/lumix-firmware-research`**：18 篇 GX9 文档，覆盖 1.4/1.5 全组件解密、policy、SD 更新路由、USB 原生协议、Linux 运行时、LumiMod 参考 | 仓库 `docs/gx9-*.md` |
| 2 | 它**也没有解决物理三键/任意 SD 代码启动**。原文：`The physical button names corresponding to those channels have not been established`、`does not demonstrate arbitrary code booting from an SD card` | `docs/gx9-sd-update-route.md` |
| 3 | 但它已经做出 **GX9 原生插件加载器**：1,316 B Thumb、无 text relocation/globals/string pool；使用 ThreadX 原生 path/open/read/close；resident integration 1,286 B + 44 B post-UPD wrapper | `docs/gx9-lumimod-reference.md` |
| 4 | Linux 恢复被证伪：`inittab` 有 ttyAMA getty，但 live log 报告打不开；rootfs 没有 sshd/dropbear/telnetd/inetd；`psm` 的内部 `NET_EVT_LINUX_CMD`（event 60 → `system()`）没有外部入口 | `docs/gx9-linux-runtime.md`、`docs/gx9-linux-command.md` |
| 5 | policy one（`eep_fix+0x1801a = 1`）会跳过 ECDSA；这是“允许未签名更新”的开关，不是恢复入口，且要写 `eep_fix`，风险高 | `docs/gx9-update-authentication.md`、`docs/gx9-flashing-research.md` |
| 6 | 社区“GX9 是 Linux 上跑的，所以比 GX80 更不容易变砖”**不成立**；`program` 是 ThreadX 本体兼 Linux bootloader | 本仓库 `out/analysis-boot-recovery.md` |

---

## 1. 项目清单

| 仓库 | 与 GX9 的相关性 | 可用内容 | 局限 |
|---|---|---|---|
| **`flickering-star/lumix-firmware-research`** | ★★★★★ | GX9 1.4/1.5 解密、policy、SD 更新路由、USB 原生协议、Linux 运行时、LumiMod 参考；GX9 原生插件加载器文档 | **未维护、无支持**；`gx9-sd-boot.md` / `gx9-plugin-resident.md` / `research/gx9_native_plugin_loader.c` 在公开仓库/3 个 fork 里都 404，提交历史也查不到 |
| **`gavenomix/lumix-gx8-emulator`** | ★★★★ | 真实 GX8 固件的四核模拟器；启动链、SD mod loader（在模拟器里端到端）、Photo Style 16 方向色相引擎、RAM-only 代码注入 | GX8 ≠ GX9；需要自己的 NAND 镜像；SD loader 代码尚未公开 |
| **`flwrgirl/lumix-g9-firmware`** | ★★★ | G9（同代 Venus Engine）全 49 组件解码、5 轮 AES、签名验证、QEMU/Unicorn 控制、恢复/打包/刷写风险文档 | G9 ≠ GX9；明确“没有验证过的硬砖恢复方法” |
| **`HNGSeries/lumix-g97-reverse`** | ★★★ | G97 的 `04da:2370` service USB 协议、0x9b/0x5c/0x9c 帧、GX9 协议模板、硬件恢复选项清单 | G97 ≠ GX9；无 GX9 新地址 |
| **`iampaulc/open-camera-firmware`** | ★★ | 多品牌逆向工具包，126 verified models | `brands/lumix.mjs` 里没有 GX9/GX7MK3 具体定义；低针对性 |
| **`LumiMod/s5-emulator` / `lumix-s5-v29-firmware`** | ★★ | S5 模拟器、LUT/UI/插件参考；GX9 文档引用了它们 | S5 ≠ GX9；地址/格式不可直接搬 |
| `Lucas-Qh-Lai/lumix-s5-all-in-one`、`ybh8341/lumix-s5-v29-firmware` | ★ | S5 自定义固件/LUT | 与 GX9 无直接关系 |
| `Rzbck/OpenGH5`、`d3n3m4/yipeng-gh5s`、`ShaoCI-Hz/lumix-fullframe-reverse` | ★ | 其他 Lumix 机型的逆向/开源固件 | 仅方法参考 |

---

## 2. `flickering-star` 的 GX9 文档要点

### 2.1 `gx9-sd-update-route.md`

- `0x03f7bf94` 选择 `a:\MC282.upd` / `a:\MC282e.upd`；`MC282e.upd` 优先，updater caller 参数 3；只有 `MC282.upd` 时参数 2。
- 入口 `0x03f7901e` → `0x03f7905e`（我们的 `0x83F7901E` / `0x83F7905E`，差 `0x80000000`）。
- 检查：`0x7f093080` bit5、key predicate `0x041b5de2`（要求 `0x508`）、media/GPIO predicate `0x041e7e3c`。
- **物理按键名称未建立**；他们只做到“原生代码走通 + 参数/路径正确”，没有真机按键/SD 启动。
- 这与我们的结论一致：三键门的关键在 `0x841E7E40`（对应 `0x041e7e3c`）和 `0x508`；我们比他们多知道 `0x508` = AF/AE LOCK + PLAYBACK + ↑。
  **2026-12-08 更正**：“开机瞬间不过门”的直接原因是 stage1 把 `0x83F7905E` 换成了 `bx lr` 空桩；恢复官方入口后，真冷启动三键 AF 灯亮。全球 GX9 的物理键可能是 `UP + DELETE + MOVIE`（GX9-nova 推导）。

### 2.2 `gx9-lumimod-reference.md`

- **GX9 原生插件加载器**：1,316 B Thumb，无 text relocation/globals/string pool；`GX9SD001` 插件格式。
- 原生文件 API（linked 地址 → 运行时 + `0x80000000`）：

| 操作 | linked | 运行时 |
|---|---|---|
| path parser | `0x040ebb49` | `0x840ebb49` |
| open | `0x0409a0a5` | `0x8409a0a5` |
| read | `0x03fef621` | `0x83fef621` |
| close | `0x04098137` | `0x84098137` |

- resident integration 1,286 B（含 156 B hook/cache support）；另有 **422 B native adapter + 44 B post-UPD wrapper**。
- 它明确说：文件 open/read/close 和 cache callback 在模拟里是**显式模型**，没有证明真实早期卡挂载/DMA/cache 一致性；`gx9-sd-boot.md` / `gx9-plugin-resident.md` 是进一步文档，但**公开仓库里没有**。
- 这段最有价值：它证明“GX9 上存在一条 1–2 KB 的原生读卡插件加载路径”，比我们现在的 10,705 B cube loader 小一个数量级，可能更适合早期启动上下文。

### 2.3 `gx9-update-authentication.md`

- 1.4/1.5 官方签名都用 1.4 program 里的公钥验过；P-256，签名 64 B @ `0x220`，签名范围从 `0x2A0` 起 `0x4C + 36×0x5C = 0xD3C` 字节。
- policy 半字在 `eep_fix + 0x1801a`（`program + 0x9801a`）：0 = 走 ECDSA，1 = 跳过 ECDSA。
- updater 核心 `0x04014f80`；认证 `0x04027830`（SHA-256）、`0x0402784a`（ECDSA）、`0x0402afd2` / `0x0402b82a`。
- 结论：policy one 是“允许未签名更新”的候选，但**不是恢复入口**；要写 `eep_fix`，风险高于我们已做的换公钥。

### 2.4 `gx9-linux-runtime.md` / `gx9-linux-command.md`

- Linux 3.18.18，Buildroot 2017.02，47 MiB，rootfs 4 MiB + 9 MiB，947 entries / 538 regular files。
- `inittab` 启动 ttyAMA getty，但 live log 报 **ttyAMA 打不开**；kernel symbols 里没有 UART/PL011/8250 驱动名；rootfs 没有 sshd/dropbear/telnetd/inetd。
- `psm` 有 `NET_EVT_LINUX_CMD`（event 60 → `system()`），但外部 USB/Wi-Fi 入口未打通；`cam.fcgi` 的 `event=60` 也被改回 `0x6000`。
- **所以 Linux 侧没有可用的串口/网络 shell，不能作为 `program` 写坏后的恢复通道。**

### 2.5 `gx9-ram-write.md` / `gx9-usb-native-protocol.md`

- `0x9c` 绝对半字写：`08 00 ff 9c <addr32 LE> <data16> 00 00 00 00 <sum> 00`；成功 ACK `08 00 ff 01 ...`；已在 `0x85370020`（postboot3 padding）做写/读回/恢复。
- `0x34` 写 settings RAM shadow 一个字；`0x35` 读；`0x38` 装载 bank 后读；`0x9c` 绝对半字写。
- 固定 bank 是 area `0x22`，policy 是 word index `0xc00d`（`0x83f1801a`）。
- 这与我们的 `gx9_gate_patch.py` / `gx9_pubkey.py` / `gx9_postflash_check.py` 一致；可作为帧格式/回读的交叉验证。

### 2.6 缺失的公开文件

- `docs/gx9-sd-boot.md`、`docs/gx9-plugin-resident.md`、`research/gx9_native_plugin_loader.c`、`research/gx9_sd_plugin.h` 在主仓库和 3 个 fork 里都 404；commits API 也没有历史。
- 这意味着**无法直接复用**上游的启动绑定/加载器源码，只能按文档中的 API 地址/尺寸自行复现。

---

## 3. 对其他项目的判断

| 项目 | 能帮什么 | 不能帮什么 |
|---|---|---|
| **GX8 emulator** | 离线跑真实 GX8 固件；SD mod loader 在模拟器里端到端；RAM-only 注入；可作为“先模拟再上机”的方法参考 | GX8 固件/地址/硬件模型不能直接用于 GX9；需要自己的 NAND 镜像；SD loader 代码未公开 |
| **GX9 G97 reverse** | 确认 `04da:2370` 帧格式、0x9b/0x5c/0x9c、服务 dispatcher 的行为；GX9 协议模板 | G97 的地址/key/policy 不迁移；没有 GX9 新入口 |
| **G9 firmware** | 同代 Venus Engine 的 UPD/5 轮 AES/签名/打包/恢复文档；QEMU/Unicorn 方法 | G9 ≠ GX9；明确没有验证过硬砖恢复 |
| **open-camera-firmware** | 多品牌容器/解密/工具链 | 没有 GX9 具体模型；低针对性 |
| **LumiMod S5** | LUT/UI/插件参考；GX9 文档引用 | S5 地址/格式不可直接搬 |
| **S5/GH5 其他项目** | 方法参考 | 与 GX9 无直接关系 |

---

## 4. 推荐下一步（按优先级）

### A. 复现上游的 GX9 原生插件加载器（纯离线，最推荐）

1. 在我们自己的 `out/fw15/program.bin` 里反汇编并确认四个原生 API：
   `0x840EBB49`（path）、`0x8409A0A5`（open）、`0x83FEF621`（read）、`0x84098137`（close）。
2. 写一个 **1–2 KB** 的 loader：读 `a:\GX9.CUB` → 校验 → 调 B 站点 hook；失败就原样返回。
3. 用 `gx9_cbuild.py` 的 6 道自校验 + `pkgdiff` 验证；先不刷。
4. 与现在的 10,705 B cube loader 对比：栈用量、读卡时机、返回路径、是否更容易放到更安全的 hook 点。

**收益**：loader 小一个数量级，降低早期启动的栈/耗时风险；可能允许把 hook 从 `0x83F7901E`（四条维护路径总入口）移到更安全的启动绑定。
**风险**：上游源码缺失，需要自行复现；四个原生 API 的调用约定必须用我们自己的 1.5 反汇编确认。

> **2026-12-06 原型结果**：已实现 `port/gx9_min_loader.c` + `tools/gx9_minbuild.py`，
> **493 B loader + 26 B dummy 插件**，离线校验全过。见 `out/analysis-native-loader.md`。

### B. 用上游 native verifier 交叉验证三键门（纯离线）

- 上游有 `tools/gx9_sd_update_route_verify.py` 和 evidence；需要 Unicorn 2.1.4。
- 它可以执行 `0x03f7901e` → `0x03f7905e` 的原生路径，验证 `0x508`、bit5、media predicate `0x041e7e3c`。
- 我们的 `0x841E7E40` / `0x7F088010` 诊断可以和它对齐，判断“开机瞬间拦点”是否就是 media/GPIO predicate。
- 如果确认，`gx9_gate_patch.py` 的方向更有依据；如果对不上，说明我们的按键映射或门模型有误。

### C. 真机低风险实验（需要用户操作）

- 拔电池冷启动 vs 电源开关待机，按三键看 AF 灯；判断“待机唤醒不执行开机入口”是否让此前测试无效。
- 这一步零成本、可逆；在刷任何新包之前先做。

### D. 不建议先做

- **Linux 恢复**：上游已证伪（ttyAMA getty 打不开、无 sshd/telnetd、event 60 外部入口未打通）。
- **policy one 作为第一步**：要写 `eep_fix`，风险高于换公钥；只适合作为“允许未签名更新”的后备。
- **继续在 `0x83F79020` 上盲目刷**：hook 位于四条维护路径总入口，blob 跑飞会让退路一起失效。

---

## 5. 参考链接

- https://github.com/flickering-star/lumix-firmware-research
- https://github.com/gavenomix/lumix-gx8-emulator
- https://github.com/flwrgirl/lumix-g9-firmware
- https://github.com/HNGSeries/lumix-g97-reverse
- https://github.com/iampaulc/open-camera-firmware
- https://github.com/frxncyyy/nova
