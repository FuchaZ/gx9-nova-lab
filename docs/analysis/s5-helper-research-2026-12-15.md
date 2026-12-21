# S5 助手 3.2.2 只读研究报告 —— 兼 DC-GX9（NOVA GX9 / novax9）傻瓜式部署工具方案

> 研究性质：只读静态分析。未执行被研究目录内任何 .exe / 脚本，未写 SD 卡，未连接相机，未修改任何仓库文件。
> 研究对象：`D:\LUMIXs5\S5助手3.2.2`（508.7 MiB / 1313 个文件）
> 对照项目：`D:\1Agents\LUMIX\gx9-nova-lab`（DC-GX9 / MC282 / 官方 1.5 / nova-gx9 基座）
> 报告编写日期：2026-12-15
> **归档注（同日更晚定稿）**：项目随后确定“LUT 上限 **64**、所有 LUT（自带 56 条 + 用户）统一为 SD 卡 S5L 文件
> `A:\LUTS\1..64.S5L`”。本报告中涉及的旧槽位/旧构建数值（如 16 槽、`0092f0b0`）以
> `docs/status.md` 与 `docs/analysis/lut-float-nova-gx9.md` §7.7 为准。

---

## 0. 摘要（先看这里）

| 问题 | 结论 |
|---|---|
| 它是什么？ | 初代 Panasonic LUMIX **DC-S5** 的 Windows x64 便携版定制部署工具，**带完整源码**：WPF / .NET Framework 4.8 桌面前端 + 随包 Python 3.12 后端 + 内嵌 Node 24（仅验证脚本）+ pyusb/libusb + 随包 Zadig 2.9。解压即用，不是安装程序。 |
| 它怎么工作？ | ① 服务模式 USB（VID 04DA / PID 2370，WinUSB）只读探测机身双版本 → ② 通过服务模式**只读备份** 512 KiB EEPROM 与校准区 → ③ 读卡器（MSC）**事务式写卡**并全量读回核验 → ④ 在**同一 USB 会话**内对 13 个 RAM 半字做「写前快照 → 读改写 → 即时读回 → 最终整体读回」的**临时 RAM 解锁**（不改 NAND、不自动刷机）→ ⑤ 让**用户在相机菜单里手动确认**固件更新。 |
| 写卡怎么保证安全？ | `preview`（预览改动清单）→ 用户确认 → 电脑端事务备份（`data/card_transactions/.../before/` + `transaction.json` + `.sha256`）→ 卡根 marker（`S5CARD.TMP`）→ 暂存目录 ＋ `os.rename/os.replace` → 全量读回逐项比对 → 成功清 marker；失败**自动回滚**，回滚失败则隔离核心（`RX.../CORE.BAK`）并保留证据。支持「预览还原」回到这张卡的最近一次事务前。 |
| 最值得借鉴的是什么？ | 只读先行；按状态分流入口；**两段式写卡（preview→confirm）+ 明确改动清单**；卡身份绑定（卷标/序列/容量/文件系统）多次复检；**电脑端事务备份 + 卡上 marker + 自动回滚 + 预览还原**；白名单路径 + 拒绝符号链接/重解析点；发行清单自校验（逐文件 sha256）；**危险动作永不自动化**（`automatic_firmware_flash: False`）；按失败阶段给出可操作指引；"完成判据 = 读回结果态，不是进度条/弹窗"。 |
| 绝不能照搬的是什么？ | ① **S5 专属的 RAM 地址/门控位/菜单指令**（S5 MC801 v2.90 专属，GX9 不可套用）；② **RAM 解锁与刷机自动化**（GX9 的 EEPROM policy 写回与刷引导固件风险更高，只能由用户在相机上操作）；③ **代码与素材**（S5 助手桌面代码在包内没有明确许可声明；gallery 的 210 款 LUT 与样张"不授予再分发许可"；`Payload/` 含修改版 90 MB 固件）；④ 过重依赖（508.7 MiB 整包）；⑤ 固定口令式确认（可复制粘贴，对普通用户并不友好）；⑥ 其"未做真机验证"的自述状态（GX9 工具应以本仓库真机结论为准）。 |
| 建议做成什么形态？ | **Python 标准库 + tkinter 单进程向导**（`tools/gx9_deploy/`，CLI 同源），**读卡器专用、默认不连相机、不联网、不自动化刷机**；复用 `tools/bake_s5l_gx9.py` 做 LUT 烘焙；把「首次安装 6 步」「升级/清理」「回滚」「LUT 烘焙」做成向导页；所有写卡走「预览→确认→事务→读回」；分 6 个阶段（P0–P5）落地。 |

---

## 1. 对象盘点

### 1.1 顶层结构与体积（只读统计）

总计 **508.7 MiB / 1313 文件**。

| 顶层 | 体积 | 文件数 | 内容与判断 |
|---|---:|---:|---|
| `gallery/` | 173.18 MiB | 842 | 210 款 LUMIX Lab LUT 的卡文件 `gallery/card/lut_0001..0210.S5L`（每个 146,756 B，33³）、210 张 431,244 B 预览表 `gallery/tables/lut_XXXX.rgb`、420 张作者样张 `gallery/examples/lut_XXXX-before/after.jpg`、`gallery/index.json`（123,365 B）、`gallery/examples.json`（114,035 B） |
| `Payload/` | 87.82 MiB | 51 | `Payload/S5___V29_DEVKIT_NET.bin` 90,238,464 B（NET 底座，sha256 `626cb3fe…`，`physical_camera_tested: false` 的修改版固件）、`Payload/S5_DK.BIN` 85,024 B（v3 核心）、`Payload/MODS/*.s5p` 15 个插件、`Payload/LUT/*.S5L` 4 个默认 LUT（各 22,660 B）、`Payload/SPK/` 29 个 SpektraFilm 文件（`CORE.SPK` + `F01..F20.SPF` + `P01..P08.SPP`） |
| `runtime/` | 87.64 MiB | 25 | 随包运行时：`runtime/S5_DK.BIN` + `runtime/MODS/`（15 插件）+ `runtime/manifest.json`（5,136 B，`manifest.sha256` 66 B）+ `runtime/node/node.exe` 91,011,912 B（Node 24，仅验证脚本用）+ `runtime/usb/libusb-1.0.dll` 246,863 B + 许可证 |
| `Official/` | 86.06 MiB | 1 | `Official/S5___V29.bin` 90,238,464 B（官方 2.9 原厂包，sha256 `b2ec4aee…`） |
| `python/` | 35.87 MiB | 177 | 便携 Python 3.12（`python.exe` 104,952 B、`python312.dll` 6,945,272 B、`python312.zip` 3,835,482 B）；`Lib/site-packages/` 仅 `PIL`/Pillow 13.0.0 与 `pyusb 1.3.1`（`usb/` 纯 Python） |
| `Fonts/` | 24.05 MiB | 5 | Noto Sans SC Regular/Medium/Bold（约 8.3–8.5 MB 各一）+ `OFL.txt` + `UNICODE-LICENSE.txt` |
| `Software/` | 5.09 MiB | 1 | `Software/Zadig/zadig-2.9.exe` 5,334,088 B（手动安装 WinUSB 的第三方工具，随包） |
| `(root)` | 2.54 MiB | 10 | `S5助手.exe` 2,133,504 B；`S5助手3.2_使用指南.html` 47,066 B；`BUNDLE_SHA256.json` 与 `package.json` 均为 210,189 B 且 sha256 相同（`f4514318de8b1ebd…`）；`使用说明.txt` 26,361 B；`LUT转换说明.txt` 8,502 B；`NET与LUMIXLab使用说明.txt` 2,099 B；`恢复卡使用说明.txt` 2,927 B；`软件更新日志.txt` 20,937 B；`第三方许可与源码说明.txt` 3,701 B |
| `Source/` | 2.36 MiB | 42 | **完整源码**：`Source/Desktop/`（C# WPF，21 个文件）、`Source/Luminol/`（上游 Luminol 的 `tools/bake_s5l.py`、`deploy_sd.py`、`s5_usb_deploy.py`、`safe-updater/tools/verify_s5_v29_flash_safety.mjs`、`LOCAL_ADAPTATIONS.json`、`LICENSE`）、`Source/Tests/`（C# + Python 共 12 个测试） |
| `assets/` | 1.34 MiB | 33 | `assets/LUT/` 4 × 22,660 B、`assets/SPK/` 29 个 |
| `data/` | 1.02 MiB | 64 | `data/card_transactions/`（2 条真实事务目录，各含 `before/`、`transaction.json`、`transaction.sha256`、`result.json`；时间戳 20261213T060735 / 061033）、`data/gui_logs/`（8 个日志）、`data/lut-folders.json` |
| `app/` | 0.85 MiB | 16 | 14 个 Python 模块 + `catalog.json` 7,085 B + `initials.json` 461,119 B（Unicode Unihan 拼音首字母） |
| `资料/` | 0.65 MiB | 36 | 第三方许可文本、`资料/验证记录/`（20 个 JSON 验证记录 + 1 个旧版指南 HTML）、`资料/个人LUT来源.json`、`资料/开发附加插件/`、`资料/Zadig/libwdi-1.5.1.zip` |
| `tools/` | 0.22 MiB | 10 | 9 个 Python 工具 + `zadig/`：`build_support.py` 30,961 B、`first_install.py` 13,749 B、`gui_backend.py` 37,147 B、`kit_menu.py` 36,489 B、`lut_converter.py` 678 B、`plugin_manager.py` 19,768 B、`project_updater.py` 31,866 B、`runtime_card_updater.py` 29,827 B、`runtime_validation.py` 6,128 B、`unlock_diagnostics.py` 22,206 B |

### 1.2 关键文件 SHA-256（前 16 位，只读计算）

| 文件 | 大小 | SHA-256 前 16 位 |
|---|---:|---|
| `S5助手.exe` | 2,133,504 B | `c5664d971dd71109` |
| `BUNDLE_SHA256.json` = `package.json` | 210,189 B | `f4514318de8b1ebd`（两份相同） |
| `app/card_backend.py` | 51,456 B | `990f531749731756` |
| `tools/gui_backend.py` | 37,147 B | `8123e1ede6c5e802` |
| `tools/first_install.py` | 13,749 B | `68cff7b738d70f54` |
| `app/bridge.py` | 21,661 B | `6649dd67e982c061` |
| `Payload/S5___V29_DEVKIT_NET.bin` | 90,238,464 B | `626cb3fe6ff1abd0`（与 `runtime/manifest.json` 的 `net_firmware_sha256` 一致） |
| `Official/S5___V29.bin` | 90,238,464 B | `b2ec4aeec209693b` |
| `Payload/S5_DK.BIN` | 85,024 B | `34538f5e92f1b9b1` |
| `runtime/manifest.json` | 5,136 B | `1a273ca5852e2102` |
| `软件更新日志.txt` | 20,937 B | `1be89b533c93aa26` |
| `使用说明.txt` | 26,361 B | `c534569c45e8d074` |

### 1.3 性质判定：源码包 + 运行包（不是安装器）

- **`S5助手.exe` 静态 PE 检查**（只读）：`MZ` / `PE\0\0`，machine `0x8664`（x64），optional magic `0x20b`（PE32+），2 个节；COM descriptor 目录非零（0x2000 / 0x48，存在 .NET 元数据）；二进制内含 ASCII 字符串 `PresentationFramework`、`PresentationCore`、`WindowsBase`、`v4.0.30319` → **WPF / .NET Framework 4.8 程序集**（2.1 MB，不是自解压壳）。
- **是否压缩包/安装包**：目录为**完整解压后的目录**；`Source/Desktop/README.md` 说明"在 Windows x64 上完整解压后，双击根目录的 `S5助手.exe`"。没有安装向导、无注册表写入逻辑的迹象。
- **语言/框架**：C# 5（WPF 桌面前端，`Source/Desktop/*.cs`）；Python 3.12（`app/`、`tools/`、`Source/Luminol/tools/`）；Node 24（仅 `Source/Luminol/safe-updater/tools/verify_s5_v29_flash_safety.mjs` 58,949 B 验证脚本）；上游固件/核心为 C（源码不在本包内，只在 `Payload/` 给出二进制）。
- **是否有文档/脚本**：有——面向用户的 `使用说明.txt`、`S5助手3.2_使用指南.html`、`LUT转换说明.txt`、`NET与LUMIXLab使用说明.txt`、`恢复卡使用说明.txt`、`软件更新日志.txt`、`第三方许可与源码说明.txt`；面向开发者的 `Source/Desktop/README.md`、`Source/Luminol/运行脚本说明.txt`、`资料/验证记录/*.json`。
- **自述验证边界**（重要）：`runtime/manifest.json` 与 `BUNDLE_SHA256.json` 均 `physical_camera_tested: false`；`LOCAL_ADAPTATIONS.json` 同；`使用说明.txt` 末尾"本次验证限于电脑端和离线检查，未在真实相机、存储卡或手机上验证刷写、恢复、拍摄与互联"；`恢复卡使用说明.txt`"本次未做真机恢复测试"；`软件更新日志.txt` 3.2.x 各条"本次只更新电脑端……实机升级未经本次硬件验证"。

### 1.4 依赖与运行时清单

- `python/python312._pth`（45 B）→ 便携嵌入式 Python；`python/Lib/site-packages/` 只有 `PIL`（Pillow 13.0.0，含 `_imaging`、`_imagingcms`、`_avif` 等 .pyd）与 `usb`（pyusb 1.3.1：`core.py`、`backend/libusb1.py` 等）。
- `runtime/node/node.exe` 91,011,912 B；`runtime/usb/libusb-1.0.dll` 246,863 B + `PYUSB-LICENSE.txt` + `COPYING.LGPL-2.1.txt` + `QEMU-ARCHIVE-PROVENANCE.json`。
- `runtime/manifest.json`（完整读取）：`version_id: 292e96e3ca043db365a645f96f7a3e82d4d6d6c6`、`profile: net-lumixlab-v3`、`release_version: 3.0.0`、`runtime_revision: 292e96e3-main-v3-r1`、`upstream_base_commit: 292e96e3…`、`plugin_abi: 3`、`max_plugin_count: 24`、`net_firmware_sha256: 626cb3fe…`、`physical_camera_tested: false`；`files[]` 为 `S5_DK.BIN` + 15 个 `MODS/*.s5p`（逐项 bytes + sha256）；`plugins[]` 15 项默认启用 3 项：`lut17.s5p`、`v_patch.s5p`、`lumixlab.s5p`；`spktr.s5p`（胶片模拟 Beta，与 LUT 互斥）与 `hdrgm.s5p` 标 `experimental: true`。
- `Source/Luminol/LOCAL_ADAPTATIONS.json`：`source_commit: 292e96e3…`，`modified_upstream_files: ["tools/deploy_sd.py","tools/s5_usb_deploy.py"]`，`usb_service_backend_modified: true`，`usb_algorithm_unchanged: false`，`firmware_profile: NET`，`firmware_file: ../../Payload/S5___V29_DEVKIT_NET.bin`，`firmware_sha256: 626cb3fe…`，`firmware_bytes: 90238464`，`safe_updater_mode: strict; rootfs1 exception bound to exact NET SHA256 and size`，`physical_camera_tested: false`，`usb_online_policy: {name: usb-online-gate6-v1, issue: …/LumiMod/Luminol/issues/92, dynamic_mask: 0x0300, accepted_masked_values: [0x0000, 0x0100], gate6_written: false, other_12_checks_strict: true, physical_camera_tested: false}`。

---

## 2. 工作原理（静态分析）

### 2.1 总体架构与进程模型

```
S5助手.exe (WPF / .NET Framework 4.8，C# 5)
   │  Backend.cs：每次操作启动独立本地进程，UTF-8 JSON Lines（stdin/stdout）
   ├──► python/python.exe -B -X utf8  app/bridge.py        （运行卡/素材/备份/转换/画廊/读取）
   └──► python/python.exe -B -X utf8  tools/gui_backend.py （首次安装/分步安装/服务模式任务/恢复卡/更新器）
          │
          ├─ app/card_backend.py      写卡事务核心（卷身份/快照/预览/提交/回滚/还原）
          ├─ app/backup_library.py    离线备份校验与另存副本
          ├─ app/camera_read.py + app/usb_status.py   服务模式读取 + Windows PnP 驱动只读状态
          ├─ app/body_info.py         本地照片 EXIF 只读解析（明确非"当前固件检测"）
          ├─ app/bake_s5l.py + app/lut_converter.py   CUBE→S5L 烘焙/转换/校验
          ├─ app/gallery_card.py / media_backend.py / official_card.py / stock_card.py
          ├─ tools/first_install.py  一键首次准备编排（check→backup→card→unlock）
          ├─ tools/unlock_diagnostics.py  解锁调用观测（包装上游函数，不做额外设备 I/O）
          ├─ tools/kit_menu.py       旧版前端核心（stage_card / verify_first_flash_card / choose_card …）
          └─ Source/Luminol/tools/   s5_usb_deploy.py（USB 服务模式传输 + 13 项 RAM 解锁）
                                     deploy_sd.py（SD 卡部署）、bake_s5l.py（S5L 烘焙）
```

证据要点：
- `Source/Desktop/Backend.cs`（16,711 B）顶部注释："Both Python entry points speak UTF-8 JSON Lines. Each invocation owns one worker from start through preview, confirmation, readback and clean exit."；`app/bridge.py`（21,661 B）docstring："One local GUI operation per process. A card preview lives until confirmation."
- `Source/Desktop/README.md`："`Backend.cs` 每次操作启动独立的本地进程……写卡预览与确认在同一后端进程中进行。临时解锁的成功条件由后端和桌面端分别核验。"
- `app/bridge.py` 的 `verify_package()`：先比对 `package.json` 与 `BUNDLE_SHA256.json` 完全一致、`upstream_commit` 匹配（`COMMIT = "292e96e3…"`），再逐文件核对存在性、大小与 sha256；`seal.py` 生成这两份清单（见 §2.9）。
- 版本：3.2.2（2026-12-13）；上游固定 Luminol commit `292e96e3ca043db365a645f96f7a3e82d4d6d6c6`。

### 2.2 相机识别与通信

**（a）服务模式 USB（唯一会"连相机"的通道）** —— `Source/Luminol/tools/s5_usb_deploy.py`（53,962 B）：

| 项 | 值（S5 专属，**GX9 不可照搬**） |
|---|---|
| USB ID | `VID 0x04DA` / `PID 0x2370`，Interface 0 alt 0，Bulk OUT `0x01` / IN `0x82`（pyusb → libusb → Windows 上需 WinUSB） |
| 协议 opcode | `0x5C`（1 KiB 块读，要求地址 1 KiB 对齐、长度 1024）、`0x9B`、`0x9C`（写）；`READ_OPCODES = {0x35, 0x38, 0x5C, 0x75, 0x9B}`；`checksum = sum(frame[1:-2]) & 0xFF` |
| 双版本字段 | `0x863B0000` / `0x863B0002`；另有 `0x863B0012`（min ver）、`0x863181E2`（eep_fix ver 0x0290） |
| 机身版本 | `EXPECTED_BODY_VER = 0x0290`（原厂 2.9） |
| 其它 | 也支持离线 QEMU 服务套接字（`--qemu-svc` / `S5_QEMU_SVC`），`tools/kit_menu.py` 会 `os.environ.pop('S5_QEMU_SVC', None)` 防误用 |
| 只读/写边界 | docstring："Strictly read-only by default: `exchange()` refuses opcode 0x9C unless explicitly called via `exchange_write()`. Never flashes NAND, never injects/executes foreign ARM payloads in camera RAM." |

**（b）只读探测**：
- `tools/gui_backend.py` 的 `Application.read_probe()`（344 行起）docstring："Shared read-only transport. No installation checks or persistent probe records here."；`usb_module()` 先 `verify_files()` → `setup_usb()` → 加载 `s5_usb_deploy`；`with module.UsbServiceTransport() as service: info = module.probe_camera(service)`。
- 上游 `open()` "requires exactly one 04DA:2370 device BEFORE claiming an interface. No serial override or arbitrary first-device selection."
- `app/camera_read.py`（5,539 B）：`service_result()` 校验 `transport == "usb-04da:2370"`、`body_ver_0`/`body_ver_1` 形如 `0x[0-9]{4}` 且非 `0x0000`、二者必须相等、解析后显示值（`f"{int(v[2:4])}.{v[4:].rstrip('0') or '0'}"`）必须与原始值一致，否则 `inconsistent` / `invalid_version` 并停止；`read_body()` 先查 PnP 状态，`absent` 时才查 Windows 便携设备（WPD），但"PnP is a hint. Even with a stale/absent node we try the real service transport before accepting a WPD miss or an empty version."
- `app/camera_read.service_failure()` 把异常映射成可操作文案：`driver_needed`（"Windows 已发现相机服务接口 04DA:2370，尚未装好驱动。请按驱动指南安装 WinUSB。"）、`device_error`、`busy`、`driver_check`、`transfer_failed`、`ambiguous`（"检测到多台服务模式相机，请只连接一台"）。

**（c）Windows PnP 驱动状态（只读）** —— `app/usb_status.py`（4,502 B）：
- 用 `cfgmgr32.dll` 的 `CM_Get_Device_ID_ListW`、`CM_Locate_DevNodeW`、`CM_Get_Parent`、`CM_Get_DevNode_Status`、`CM_Get_DevNode_Registry_PropertyW` 只读查询 `USB\VID_04DA&PID_2370(?:&MI_00)?\...`；优先 MI_00 接口绑定；"Never return instance IDs or serials."。
- 分类：`ready`（winusb 且已启动）、`missing_driver`、`other_driver`（如 usbccgp 复合父节点→ `unknown`，绝不建议替换）、`device_error`、`absent`、`multiple`、`unknown`。

**（d）读卡器（MSC）**：`app/card_backend.py` 的 `WindowsCards`（113 行起）做 `identity(root)`（label/filesystem/serial/total/free）、`enumerate()`（D:–Z: 可移动盘）；`card_identity()` 要求文件系统为 `FAT32`/`EXFAT` 且 free/total 为 int；`safe_path()` 拒绝符号链接/重解析点与越界（详见 §2.5）。

**（e）照片只读识别** —— `app/body_info.py`（14,872 B）：仅解析本地 JPG/TIFF/RW2 的 EXIF/MakerNote，docstring 明确"deliberately NOT a current-body firmware detector"、"旧照片、改写过的元数据均不能证明当前版本"；返回 `status`、`photo_firmware_version`、`notices` 等。

**对本项目的直接含义**：GX9 的 service mode 同为 `04DA:2370`（本仓库 `usb/` 已有工具），但上面的地址、门控位与 opcode 用法是 **S5 MC801 v2.90 专属**；GX9 工具不需要、也不应该照搬这套解锁。

### 2.3 首次安装编排：`tools/first_install.py` 的 `prepare()`（四阶段）

| 阶段 | 工具做什么 | 护栏 / 判据 |
|---|---|---|
| `check` | `selected_card_path(drive)` 只接受 `[D-Zd-z]:[\\/]?`；`preflight_card(core, root)`；`module.probe_camera(service)`；`core.check_stock(pre)`；`protocol.prompt("FIRST_INSTALL_CONFIRM", {display, drive, confirm_token, card, camera})` 弹出确认（展示：目标卡盘符/卷标/格式/容量/剩余/卷序列号 + 相机双版本 + 后续步骤 + "不会格式化、删除用户文件或自动发起相机固件更新"）；确认后复核 `IDENTITY_KEYS = ("serial","filesystem","label","total")` 未变；`lock_selected_card` + `assert_card` + 再 probe；写 `confirmed_plan.json` | `free > 110_000_000`（约 110 MB）；`assert_no_runtime_transaction(root)`；卡根不得有 `mc801.upd`/`mc801e.upd`/`s5_dk.bin`/`mods`/`s5___*.bin`（"不会删除、覆盖或格式化"）；`LUT/`、`SPK/` 同名文件只能"不存在或内容一致"；`check_stock(pre)` 要求原厂 2.9 |
| `backup` | `call_upstream(module, ["backup-eeprom","--out-dir",backup], backup, "backup_result")`；`verify_snapshot_backup(core, module, backup, pre)`；`core.verify_backup(backup, module)`；写 `verified.json`（`status: PASS`、`six_files_verified: true`、`probe_and_backup_same_session: true`、`usable_for_first_unlock: true`） | 上游未 `ok` 即停止；"尚未修改相机 RAM"；进度回调（`read_progress` 包装 `service.read_bytes`） |
| `card` | `stage_card(root, continue_to_unlock=True)` → `verify_first_flash_card(root)`；写 `card_verified.json` | 未报告 `verified` 不进入解锁 |
| `unlock` | `verify_snapshot_backup` 再次核对；`read_bytes(0x862E0000, 128 KiB)` 与备份 `eep_adj_128k.bin` **逐字节相等**（`calibration_match.json`）；`assert_card(root)` + `verify_files()`；`diagnostic.observe(module, service, usb_online_policy=True)` 包裹 `call_upstream([... "unlock-flash", "--backup-dir", backup, "--snapshot", unlock_snapshot.json, "--confirm", <token>, "--usb-online-gate6"])`；`validate_result`；`usb_close` | 不同 USB 会话/校准不匹配/卡身份变化/工具包变化均不写；`diagnostic.operation_succeeded = True` + 持久化成功才算完成 |
| 失败处理 | `except BaseException`：写 `failure.json`（`failed_stage`、`card_verified`、`final_post_passed`、`final_preparation_passed`、各目录、`error_type`、`error`）；`safely()` 写记录不掩盖原错误；`KeyboardInterrupt` 继续上抛；`PreparationError` 文案区分"已停止后续操作；不要进入机内固件更新" vs "准备检查已通过但记录/输出未完成；不要因此重复解锁，先检查日志" | 不自动重试；不掩盖原始异常 |
| 成功后的 `NEXT_STEPS`（原文） | 1) 保持相机开机和电池供电，不要关机或重启。2) 先拔掉相机 USB；再从 Windows 安全弹出读卡器里的 SD 卡，把已核验的卡插入卡槽 1。3) 相机：设置 → 其他 → 版本显示 → 固件更新；核对 3.0 提示，由你手动确认。4) 固件更新开始后，不可关机、拔卡或拔电池，等待自动重启。 | `automatic_firmware_flash: False`（结果字典硬编码） |

### 2.4 临时 RAM 解锁：`UNLOCK_OPS`（13 项，S5 专属地址）

来源：`Source/Luminol/tools/s5_usb_deploy.py` 109–123 行；`tools/unlock_diagnostics.py` 的 `LABELS` 1–19 行。

| key | 地址 | 掩码 | 目标 | 说明 |
|---|---|---|---|---|
| `sig_skip_switch` | `0x8631801A` | `0xFFFF` | `0x0001` | Volatile RAM ECDSA bypass (first flash only) |
| `ver_skip_switch` | `0x8631801C` | `0xFFFF` | `0x0001` | 官方菜单版本门控覆盖（与 `S5___V30.BIN` 配套） |
| `gate1_usb_service` | `0x88AA0DE4` | `0x00FF` | `0x0000` | Gate 1（`0x06475082`）USB/service-mode lock byte |
| `gate2_flag_2c` | `0x88CC0DCC` | `0x00FF` | `0x0000` | Gate 2（`0x06692508`） |
| `gate3_flag_2b` | `0x88CC0DCA` | `0xFF00` | `0x0000` | Gate 3（`0x06692510`） |
| `gate4_wifi_lo` / `_hi` | `0x88CC1C80` / `0x88CC1C82` | `0xFFFF` | `0x0000` | Gate 4（Wi-Fi 状态） |
| `gate5_bt_lo` / `_hi` | `0x88CC1C7C` / `0x88CC1C7E` | `0xFFFF` | `0x0000` | Gate 5（蓝牙状态） |
| `gate6_status_bits` | `0x88CA96AC` | `0x0300` | `0x0000` | Gate 6（`0x066419C2`）；**3.0.1 起只读观测（`observe_only`）** |
| `gate7_flag_da0` | `0x88CC1DA0` | `0x00FF` | `0x0000` | Gate 7（`0x06692542`） |
| `menu_item_state` | `0x88A749BE` | `0x00FF` | `0x0004` | 固件更新菜单项状态（2=grey → 4=enabled） |
| `menu_default_insn` | `0x866924F4` | `0xFFFF` | `0x2104` | `movs r1,#2`（`0x2102`）→ `movs r1,#4`（`0x2104`） |

机制与护栏（docstring + `unlock_diagnostics.py` + `Backend.cs`）：
- **准入**：精确 `--confirm` 口令（源码内固定常量，本报告不复述）；校验通过的 512 KiB live EEPROM 备份 manifest；机身 `0x863B0000/02 == 0x0290`；菜单指令为 `0x2102` 或已 `0x2104`。**从不刷 NAND、不注入外来 ARM payload**。
- **每项写**：2 字节对齐 read-modify-write（保留 `bit_mask` 之外的同半字位）；**必做即时读回**（`write_readback`）；写前保存 `unlock_snapshot.json`（13 个半字原值，可 `restore-ram` 逐字节回退，无需重启）。
- **`usb-online-gate6-v1`（3.0.1 修复）**：gate6 bits[9:8] 在 USB 在线时可能回写动态值，因此只读观测——仅接受 `0x0000`/`0x0100`，`0x0200`/`0x0300` 仍拒绝；其余 12 项严格 RMW；`ready_to_disconnect_usb` 不等于 `all_unlocked`（不伪造全通过）。
- **端点双重核验**：`Source/Desktop/Backend.cs` 的 `Ready()`（59–96 行）逐字段检查：`policy == "usb-online-gate6-v1"`、`transport == "usb-04da:2370"`、`body_ver == "0x0290"`、`unlock_status == "ready_to_disconnect_usb"`、`ok`、`ready_to_disconnect_usb`、`critical_checks_passed`、`usb_disconnect_required`、`operations_complete`、`snapshot_saved`、`snapshot_path` 非空、`validation_errors` 与 `failed_checks` 为空；`applied` 必须正好 13 条且 key 唯一，其中 gate6 必须 `operation == "observe_only"` 且 `changed == false`，其余必须 `operation == "rmw"`；首次安装还要求 `card_verified`、`same_usb_session`、`calibration_matched`、`automatic_firmware_flash == false`、`card == Drive(root) + "\"`；最后解析 `gate6_raw` 的掩码 ∈ {0x0000, 0x0100} 且与 `gate6_state`/`all_unlocked` 一致。
- `tools/unlock_diagnostics.py`（22,206 B）：不新增设备 I/O，仅包装 `probe_camera` / `rmw_halfword` / `read_halfword` / `write_halfword`（每个包装恰好委派一次、异常也恢复）；记录 `prewrite_reads`、`gate6_observations`（地址 `0x88CA96AC`）、`rmw[]`、`writes[]`、`same_session`；20 个 `STAGES` 标签；`validate_result()` 核对结果与 `unlock_snapshot.json`；`persist()` 存记录；`short_error()` 给出简短错误。
- `资料/验证记录/3.0.1-发行校验.json`：`desktop_tests: 150`、`ui_checks: 107`、`runtime_unchanged_from: 3.0.0`、`physical_camera_tested: false`；USB 策略 16 项测试（`gate6_no_rmw_no_0x9c_and_raw9654_not_accessed`、`other_12_operations_exact_order_mask_target_and_immediate_readback`、`pre_snapshot_and_final_0200_0300_refused`、`missing_or_forged_probe_metadata_refused`、`final_timeout_and_truncated_reply_refused` 等）。

### 2.5 SD 卡写入事务：`app/card_backend.py`

**（1）预览 `preview(action, root, options)`**（action ∈ `update` / `rebuild` / `plugins` / `media` / `restore`）
- `_guard(root, allow_marker, allow_legacy)`：卡根不得存在 `(?:MC801.*\.UPD|S5___.*\.BIN|MC801\.TMP|S5CARD\.TMP)`（`rebuild` 例外允许旧 `S5___V30.BIN`）；`S5CARD.TMP`（marker）存在时拒绝（除非 `allow_marker`）——"卡上有未完成操作，请先恢复上次备份。"
- `_snapshot(root, paths)`：对将被触及的每个路径读 bytes + sha256 + 大小（`descriptor`），上限 `MAX_BATCH`。
- `_new_plan()`：`card_identity` → `_guard` → 只把 `before != descriptor(目标)` 的写进 `targets`（**内容相同自动跳过**）→ `staging_space(changed)` 估算所需空间 → `assert_identity(root, identity, required)` → 生成 `plan`（含 `identity`、`paths`、`before`、`required_space`、`notes`、`package_sha256`）。
- `_publish(plan)`：生成 `preview_id = uuid4().hex`，`changes = [{path, operation: 新增|替换, bytes, sha256}]`，存 `self._previews[preview_id]`；返回 `identity`、`version_id`、`changes`、`notes`、`enabled_plugins`/`disabled_plugins`、`arena_bytes`、`camera_accessed: False`。

**（2）提交 `commit(preview_id, confirmed=True)`**
- `require(confirmed is True, "尚未明确确认；存储卡未修改。")`；`preview_id` 必须在 `_previews`（一次性弹出）；`_check_snapshot(plan)` 重新校验：卷身份 + `_guard` + `_snapshot(before)` 逐项相等（"预览后卡上的相关文件发生变化，请重新预览。"）+ `guards`（原生 LUT 同名 S5L/缓存不存在）；`verify_runtime()` 清单哈希与预览时一致（"预览后内置运行版本发生变化。"）。
- `changes` 为空 → 直接返回 `{"verified": True, "changed": False, ...}`（不写）。
- `_record(plan)`：在 `data/card_transactions/<UTC 时间>_<uuid12>/` 下写 `before/<原相对路径>`（逐字节 + 校验与 before 一致）、`transaction.json`（schema 2：id/action/version_id/created_at_ns/identity/before/after/paths/full_runtime/stage=`RU<6hex>`）、`transaction.sha256`；再用 `_load_record()` 读回自检（清单结构、路径白名单、before 备份逐项 sha256 匹配、总量 ≤ MAX_BATCH）。
- `_marker()`：先写临时文件 `RM<6hex>.TMP`，`os.rename` 成卡根 `S5CARD.TMP`，内容 = `{transaction: <记录名>, sha256: <transaction.json 的 sha256>}`；已存在则拒绝（"已有未完成事务，未开始写入。"）。
- `_install(plan, targets, delete, stage_name)`：
  1. 跳过与 before 相同的 targets；
  2. 在卡根建暂存目录 `RU<6hex>`（或传入的 `stage_name`）；
  3. 先把全部目标写入暂存并逐一 `descriptor` 校验（`write_new` 带 fsync + 读回）；
  4. `_check_snapshot` 复核 before；
  5. `full_runtime` 且旧核心存在：校验旧核心未变 → `os.rename(core → stage/OLDCORE.BAK)` 先把旧核心移走（保证不会出现"可运行核心 + 不完整插件集"的状态）；
  6. 删除 `delete` 项（先 `_assert_unchanged`）；
  7. 逐项移入：before 为 `None`（新增）用 `os.rename`（Windows 拒绝覆盖新到文件）；否则先 `_assert_unchanged` 再 `os.replace`（替换）；
  8. 放回/替换核心（`s5_dk.bin` 永远最后落地）；
  9. `require(self._snapshot(root, plan["paths"], plan["full_runtime"]) == expected, "写入后的全量读回结果不符。")` → `_guard(root, True, ...)` → `assert_identity`。
- 成功：写 `result.json` → `_remove_marker()`（要求 marker 内容与记录匹配）→ `_clean_stage()`（只删本进程的暂存文件/空目录，不扫描、不递归删）。

**（3）失败自动回滚与隔离**
- `commit()` except → 若已落 marker：`_restore_plan(plan, record, transaction)`：
  - 校验 marker 与电脑记录匹配；
  - 当前卡文件只能是 `before` 或 `after` 的值；有其他改动 → 拒绝覆盖（`accept_damaged` 才允许，由还原流程显式批准）；
  - 用 `record/before/` 还原旧文件、删除本次新增（`delete = before 中为 None 的键`），走同一套 `_install`（暂存 + 读回）；
  - 移除 marker → 清理两边的 stage。
- 回滚失败 → `_quarantine()`：把当前核心 `S5_DK.BIN` 复制一份到本地 `FAILED_CORE_<hex>.BIN`，再把卡上核心移进卡根 `RX<6hex>/CORE.BAK`；写 `FAILED.json`（`error`、`restored`、`recovery_error`）。
- 错误文案：`"操作失败：…。已恢复操作前文件。备份：…"` 或 `"…请保留此卡和电脑备份，不要插回相机；使用恢复功能。备份：…"`。

**（4）还原 `preview("restore")` / `_preview_restore()` / `_commit_restore()`**
- 在 `data/card_transactions` 中找**卷身份相同**（`same_volume(identity, value["identity"])`）且有效的记录；marker 存在时只保留 marker 指向的那条；按 `created_at_ns` 倒序；若最近两份时间相同 → 拒绝（"无法可靠判断先后"）。
- 若 marker 存在但当前卡与事务 `before` 完全一致 → "确认后将核验并清除未完成标记"。
- 只恢复该事务涉及的文件、只删除该事务新增的文件；`notes`："只恢复这次文件事务的旧文件，不恢复照片或机内设置。"
- 确认后 `_commit_restore()`：**先再做一次完整本地安全备份**（保护用户批准覆盖的"损坏字节"）→ `_restore_plan(accept_damaged=bool(plan["damaged"]))` → 失败则 `_quarantine`。

**（5）白名单与路径安全**
- `safe_path(root, path)`（69 行）：路径必须在 root 内；逐级检查祖先，拒绝符号链接与重解析点（`st_file_attributes & 0x400`）。
- `RUNTIME`（`S5_DK.BIN`、`MODS/<1-8 位>.s5p`、`MODS/LIST.TXT`，大小写不敏感）；`MEDIA`（`LUT/`、`SPK/`、`CUSTOM...` 等，正则白名单）；`NATIVE_LUT`（`LUT/<N>.S5L` 或 `LUT/CACHE/<N>C.S5L` 等）。
- 大小写去重：`_runtime_paths()` 用 `lower()` 作为 key，检测"核心文件名大小写重复"；`_guard` 拒绝 `S5___*.BIN` 等升级/恢复包混在运行卡里。

**（6）插件与运行包校验**
- `verify_runtime()`：`runtime/manifest.json` 的 sha256 必须等于 `runtime/manifest.sha256`；`version_id`/`profile` 必须与常量匹配；逐文件 bytes+sha256；`validate_core` / `validate_plugin`（S5P3 结构校验）；默认启用插件集合必须恰好 `{lut17.s5p, v_patch.s5p, lumixlab.s5p}`；总大小 ≤ 16 MiB。
- 插件规则：`spktr` 与 `lut17` 互斥（选一个自动取消另一个）；`hdrgm` 必须排在 `lut17` 前面；`disable_unavailable` 必须显式布尔同意才允许停用"本版不包含的已启用插件"；`fit_plugins()` 估算 arena 容量；`LIST.TXT` 重写时保留注释行并追加 `# Disabled during migration: <name>`。
- 素材（`app/media_backend.py` 37,943 B）：`prepare_asset(kind, source, slot, options)` → `card_backend.preview_files('media', root, asset.files, asset.notes)` → 确认后 `commit(preview_id, confirmed=True)`；"CardBackend owns identity binding, backups, concurrent-change checks and rollback. This module never imports or executes user/upstream Python and never changes LIST/KV."
- 官方卡/恢复卡（`app/official_card.py` 16,597 B）：`ZIP_SHA256`、`ZIP_BYTES` 固定；`S5CARD.TMP` 标记；`card_write_lock` 卷互斥；恢复卡 `MC801.upd` 需勾选确认 + 输入 `MAKE_RESCUE_V29`，先写 `MC801.TMP` → 读回核验 → `rename` 为 `MC801.upd` → 复验；"卡上已有一致的文件时仅复验，不覆盖不同内容的同名文件"。

### 2.6 备份 / 恢复 / 回滚（四条线）

1. **EEPROM 校准备份**（`data/backups/`）：`app/backup_library.py` 的 `FILES` 表——`eep_live_512k.bin` 524,288 B、`eep_ow_a_128k.bin` 131,072 B、`eep_ow_b_128k.bin` 131,072 B、`eep_adj_128k.bin` 131,072 B、`eep_fix_128k.bin` 131,072 B、`eep_act_4k.bin` 4,096 B，外加 `eeprom_backup_manifest.json`（`schema_version`、`files` 逐项 filename/size_bytes/sha256、`body_ver_0/1`、`is_mc801_v29`）与可选 `pre_probe.json`、`verified.json`。`backup_library` 的 `LIMITATION`："这里只核验电脑上已有文件及其旧记录，不认证原厂固件、当前机身状态或恢复适用性。"
2. **离线备份校验与另存副本**（`BackupLibrary._snapshot()` / `save_copy()`）：
   - 逐项校验：清单 schema、恰好 6 文件、filename/size/sha256 格式、读回长度与 sha256、四分区（ow_a+ow_b+adj+fix）拼接 == 完整镜像、`eep_adj`/`eep_fix` 不得为全 0/255 空白；
   - `WindowsLocalFiles.validate_local()`：`GetDriveTypeW(anchor) == 3`（只允许本地固定磁盘），"不能使用存储卡、可移动盘或网络目录"；
   - `plain()`：拒绝符号链接与重解析点；`json_document()` 拒绝重复键；
   - `save_copy()`：输出目录不得在源目录内；先写 `S5_BACKUP_<UTC>_<uuid12>.partial/`（每个文件 `xb` + `fsync` + 读回），再对副本 `_snapshot` 验证指纹一致、对源再验一次（防复制期间源被改），写 `offline_verification.json` + `.sha256`，`os.rename` 成最终目录，再读回校验；
   - `classify()` 分为 `first_install_record` / `v29_record_only` / `current_state_only` / `unknown_state` / `inconsistent_record`；每条结论都附局限说明（"分类依据旧工具保存的准入状态记录……不是原厂真实性或当前机身状态证明"）。
3. **卡事务还原**：见 §2.5(4)；证据：`data/card_transactions/20261213T060735_44852a094edf/`（含 `before/MODS/*.s5p`、`S5_DK.BIN`、`result.json`、`transaction.json` 9,615 B、`transaction.sha256`）。
4. **恢复卡 / 运行卡回退**：`app/official_card.py` 的 `OfficialRecoveryCard`（`MC801.upd`）；`tools/runtime_card_updater.py`（29,827 B）的 `update_card` / `restore_card`，独立事务标记 `RTFAIL.TXT`，`restore_transaction()`、`quarantine_core()`、`load_transaction()`、`verify_state()`；`恢复卡使用说明.txt` 明示"仅用于明确匹配的旧版 Luminol 底座……本次未做真机恢复测试"。
5. **文档内的回滚/恢复约定**（`使用说明.txt` §10、§16）："「原厂 2.9 更新卡」将官方文件 `S5___V29.bin` 写入空闲卡，用于相机正常菜单更新。""「专用恢复卡」仅用于明确匹配的旧版 Luminol 底座应急恢复，目标文件为 `MC801.upd`。请先点击「阅读恢复卡说明」，核对旧底座适用条件。写入前须勾选确认并输入指定口令。"

### 2.7 交互设计（面向普通用户）

- **页面结构**（`Source/Desktop/Pages.cs`、`Shell.cs`、使用说明）：工作台 / 安装向导 / 存储卡 / 插件管理 / 备份与恢复 / 工具与日志 / LUT 转换 / 素材导入 / LUT 画廊；`Ctrl+1..8` 切页、`Ctrl+9` 打开 LUT 画廊、`F1` 离线指南、`F5` 刷新存储卡；顶部统一选卡（右上角列表），多卡时提示"核对盘符、卷标和容量"。
- **入口分流**（`使用说明.txt` 01、"根据机身状态选入口"）：原厂 2.9 首次安装 → 安装向导；原厂低于 2.9 → 原厂更新卡；已安装旧 NET 底座 → 旧 NET 底座升级 → 制作安装卡；已装 NET 3.0 → 直接用存储卡/插件管理/素材导入；并提醒"原厂 2.0 和装过 NET 底座后显示的 2.0 对应不同流程……无法确定时先查看记录，暂缓更新。"
- **一键首次准备的五阶段进度**：check → backup → card → unlock → done；`stage()` 把 `{type:"stage", stage, status: running/done/error, text}` 推给前端；完成页明确"12 项必要检查已通过"再按下一节操作；分步操作折叠区供高级用户单独检查/备份/制卡/解锁（"独立临时解锁仅用于已有本机备份的原厂 2.9"）。
- **写卡确认对话框**（`Source/Desktop/Operations.cs` 81–150 行）：
  - 显示目标卡摘要（`CardName + filesystem + 可用 GB`）与改动行："新增/替换 + `path` + bytes + sha256"，或"移除本事务新增文件"；
  - 恢复卡：勾选框"已核对备用卡，了解此卡仅用于机身恢复" + 文本框"输入 `MAKE_RESCUE_V29` 确认制作恢复卡"；校验未过时对话框内提示错误、不关闭；
  - 折叠"完整写入计划"（可复制）；有停用插件时出现"同意停用本版缺少的插件"勾选；有进阶/实验插件时显示"本次配置含进阶或实验插件 spktr、hdrgm"提示；`notes` 里关于 `S5___V30.BIN`/原厂/来源的提示用橙色显示；
  - 确认后进度区："正在写入并核验 / 请保持读卡器连接，完成后再安全弹出。"
  - `FIRST_INSTALL_CONFIRM`/`CARD_CONFIRM` 的 `Prompt()` 会 `CheckTarget(card, drive, ...)` 再次校验卡身份，若卡变了抛"存储卡已变化，请重新选择目标卡。"
- **失败按阶段处理**（`使用说明.txt` §16）：
  - 检查或备份失败 → 排查机身版本、连接、本地磁盘空间；首次准备尚未进入临时解锁；
  - 制卡或读回失败 → 保留日志、检查读卡器和卡、必要时换空闲卡；"不要用未核验通过的卡更新机身"；
  - 临时解锁或最终核验失败 → 暂停机内更新、检查完整记录、避免直接重复解锁；
  - "如果相机已经开始固件更新，请保持供电并保留存储卡，不要强制关机。"
  - 两个版本值不同 → 保留读数、重新连接同一台相机再检查；仍不一致 → 暂停首次安装，查看操作记录。
- **驱动指南**（`Source/Desktop/Camera.cs`）：`DriverLabel()` 7 种状态文案（absent / ready / missing_driver / other_driver / device_error / multiple / checking / default"暂时无法判断驱动状态。可直接检查连接。"）；`DriverInstructions()` 四步 + USB ID 框（`04DA / 2370`、`Interface 0`）+ 橙色警告"找不到这个 ID 就先重新连接。不要选择读卡器、普通相机接口或 USB 复合设备父项。"；"Zadig 文件 SHA-256 固定校验通过才 `Process.Start`（`VerifiedZadig()`+`ZadigSha`），失败提示重新解压；只启动工具，驱动由用户在 Zadig 里手动确认安装"；`DriverGuide()` 每次重新创建文本块，避免旧视觉树复用。
- **日志与隐私**：`data/gui_logs`（`studio_YYYYMMDD_HHMMSS_*.log`）、`data/first_install`、`data/backups`、`data/card_transactions`；`使用说明.txt` §16 提醒"分享日志前请检查其中的设备信息和个人路径"；`资料/验证记录` 的 JSON 中含构建机本地路径（本报告不复述）。
- **文档自述范围**（使用说明 §17）："桌面版沿用 3.0.1 的 USB 在线处理，保留 13 项写前快照和最终读数，逐项核验 12 个必要项……本次验证限于电脑端和离线检查，未在真实相机、存储卡或手机上验证刷写、恢复、拍摄与互联。"

### 2.8 代码地图（一句话职责）

| 路径 | 大小 | 职责 |
|---|---:|---|
| `app/bridge.py` | 21,661 B | GUI 后端 JSON Lines 入口（每进程一个操作）；`verify_package()`；`run()` 分发 |
| `app/card_backend.py` | 51,456 B | 写卡事务核心（身份/快照/预览/提交/回滚/还原） |
| `app/backup_library.py` | 13,756 B | 离线备份校验与另存副本 |
| `app/body_info.py` | 14,872 B | 本地照片 EXIF 只读（非固件检测） |
| `app/camera_read.py` | 5,539 B | 服务模式 + WPD 读取与版本一致性校验 |
| `app/usb_status.py` | 4,502 B | Windows PnP 驱动状态只读 |
| `app/lut_converter.py` | 23,835 B | `.cube` → `.S5L` 转换（命名、截短、格调、CRC 校验） |
| `app/bake_s5l.py` | 29,124 B | S5L 烘焙器（与 `Source/Luminol/tools/bake_s5l.py` 同尺寸，疑为同一文件） |
| `app/gallery_card.py` | 6,891 B | 画廊固定编号 LUT → 普通 media 事务（`LUT/LL0001..LL0210.S5L`） |
| `app/media_backend.py` | 37,943 B | 素材准备（壁纸/提示音/原生 LUT/已转换 LUT） |
| `app/official_card.py` | 16,597 B | 官方更新卡（`S5___V29.bin`）与专用恢复卡（`MC801.upd`） |
| `app/stock_card.py` | 15,050 B | 原厂卡工具 |
| `app/lut_photo_style.py` | 2,731 B | 格调标签映射 |
| `app/catalog.json` / `initials.json` | 7,085 / 461,119 B | 画廊目录 / 中文缩写表 |
| `tools/gui_backend.py` | 37,147 B | `Application`（probe/backup/rescue/repair/convert/plugins/first_install/…）+ `Protocol`（`send`/`log`/`prompt`） |
| `tools/first_install.py` | 13,749 B | 一键首次准备编排（§2.3） |
| `tools/unlock_diagnostics.py` | 22,206 B | 解锁观测与结果验证（§2.4） |
| `tools/kit_menu.py` | 36,489 B | 旧版前端核心（`stage_card`/`verify_first_flash_card`/`choose_card`/`invalidate_card_records` 等仍被 gui_backend 调用） |
| `tools/runtime_card_updater.py` | 29,827 B | 运行卡更新/回退（`RTFAIL.TXT` 事务） |
| `tools/plugin_manager.py` | 19,768 B | 插件启停与顺序 |
| `tools/project_updater.py` | 31,866 B | 上游查询（GitHub commit/zip 约束，不执行下载代码） |
| `tools/build_support.py` | 30,961 B | 便携 host 构建配方（`LOCKED_FILES` 逐文件 sha256） |
| `tools/runtime_validation.py` | 6,128 B | 运行布局校验（`AE_RECIPE`、内存段） |
| `tools/lut_converter.py` | 678 B | 转发到 `app/lut_converter.py` |
| `Source/Desktop/*.cs` | 约 180 KB | `Shell.cs`、`Pages.cs`、`Operations.cs`、`Backend.cs`、`Camera.cs`、`Lut.cs`、`LutFolder.cs`、`Gallery.cs`、`Library.cs`、`Proof.cs`、`ColorEngine.cs`、`Motion.cs`、`Controls.cs`、`Theme.xaml`、`build.ps1`、`seal.py`、`collect_examples.py`、`compile_gallery.py`、`fetch_typography.py`、`base.json` |
| `Source/Luminol/tools/s5_usb_deploy.py` | 53,962 B | S5 USB 服务模式传输 + 13 项 RAM 解锁 + 备份清单校验 + `restore-ram` |
| `Source/Luminol/tools/deploy_sd.py` | 40,376 B | 上游 SD 卡部署（被本地适配） |
| `Source/Luminol/safe-updater/tools/verify_s5_v29_flash_safety.mjs` | 58,949 B | 刷写安全验证器（Node） |

### 2.9 发行完整性与测试

- `Source/Desktop/seal.py`（5,919 B）：按 `base.json` 收集文件、核对 296 个基线文件的汇总哈希、验证 `gallery/index.json` 与 `gallery/examples.json` 的固定 SHA-256、逐一核对 210 张预览表、210 个机内文件、420 张 JPEG；通过后生成 `package.json` 与 `BUNDLE_SHA256.json`；`--zip` 读回校验。
- `Source/Desktop/build.ps1`（3,031 B）：调用系统 .NET Framework 编译器（C# 5）编译；`-Screens` 编译离线 UI 测试（输出 `Preview322`，模拟设备状态、**不写物理 SD 卡**）；`-SkipSeal` 调试用。
- `Source/Tests/`（12 个）：`test_card_transactions.py` 10,116 B、`test_media_and_backups.py` 12,785 B、`test_camera_read.py` 11,851 B、`test_gallery_card.py` 10,413 B、`test_desktop.py` 8,703 B、`test_backend.py` 4,654 B、`test_usb_status.py` 4,691 B、`test_lut_names.py` 3,958 B、`test_color_engine.py` 3,083 B、`ColorEngineTests.cs`、`ProtocolTests.cs`、`Screens.cs`。
- `资料/验证记录/`（20 个）：`3.0.1-发行校验.json`（`desktop_tests: 150`、`ui_checks: 107`、`status: PASS_WITH_DOCUMENTED_LIMITATIONS`）、`3.0.1-usb-policy-validation.json`（16 项）、`3.0.1-backend-policy-validation.json`、`3.0.1-backend-independent-review.json`、`0.3.1` 等；`artifact-manifest.json`、`partition-audit.json`、`qemu-suite-report.json`、`rootfs-built-artifacts-match.json`、`便携版自检.json`、`3.0固件基线验证.json`、`3.0.0`（旧）等；全部自述未做真机（`physical_camera_tested: false` / `physical_hardware_accessed: false`）。

---

## 3. 可复用 vs 不应照搬

### 3.1 可直接复用的设计（15 条，附出处与 GX9 用法）

| # | 设计 | S5 出处 | 在 GX9 工具里怎么用 |
|---|---|---|---|
| 1 | **按状态分流入口** | `使用说明.txt` 01；`Pages.cs` | 开场只读扫卡/资产 → 推荐"首次安装 / 升级 / 回滚 / 仅 LUT"路径 |
| 2 | **只读优先、单一探测** | `camera_read.py`、`gui_backend.read_probe()` docstring | `--check` 只读阶段：不写卡、不连相机、不改任何东西 |
| 3 | **双版本值一致性校验，不确定即停** | `camera_read.service_result()` | 若未来做 USB 只读核对，同样要求两个字段一致；不一致就停 |
| 4 | **卷身份绑定 + 多次复检** | `card_backend.assert_identity()`；`Operations.CheckTarget()` | 写前/写中/写后核对 serial/label/total/filesystem |
| 5 | **两段式写卡：preview → confirm + 改动清单** | `card_backend._publish()`；`Operations.Prompt()` | 每次写卡前弹窗显示目标卡 + 每个文件的 新增/替换/bytes/sha256 |
| 6 | **电脑端事务备份 + 卡上 marker + 自动回滚 + 预览还原** | `card_backend`（`_record`/`_marker`/`_install`/`_restore_plan`/`_preview_restore`） | 覆盖卡根旧文件前先备份；写失败可还原；支持 `--restore-last` |
| 7 | **写后全量读回** | `_install()` 末尾 `require(self._snapshot(...) == expected, ...)` | 逐字节（或 sha256）复核每个写入文件 |
| 8 | **白名单路径 + 拒绝链接/重解析点 + 越界** | `safe_path()`、`backup_library.plain()` | 只允许固定文件名与 `LUTS/` 等目录；拒绝 symlink/junction |
| 9 | **运行包/资产清单自校验** | `bridge.verify_package()`、`card_backend.verify_runtime()`、`runtime/manifest.sha256` | 内置 GX9 资产哈希锚点表，启动先校验 |
| 10 | **危险动作永不自动化** | `first_install.py` 的 `automatic_firmware_flash: False` + `NEXT_STEPS` | 刷引导固件 / EEPROM 写回全部只给步骤与完成判据 |
| 11 | **完成判据 = 读回/结果态，不是进度条/弹窗** | `Backend.Ready()`；`recovery.md` 硬规则 | 判据引本仓库 `docs/status.md`/`hwlogs` 的真机结论 |
| 12 | **按阶段失败记录 + 可操作下一步** | `first_install.py` except 分支；`使用说明.txt` §16 | 写 `deploy_log.json`（stage/error/目录），给"不要重复/不要插卡回相机"等指引 |
| 13 | **离线备份分类 + 局限性声明** | `backup_library.classify()` + `LIMITATION` | GX9 `GX9F/GX9A/GX9U` 母版校验，明确"仅核验文件，不证明当前机身" |
| 14 | **本地固定磁盘限制** | `WindowsLocalFiles.validate_local()`（`GetDriveTypeW==3`） | 备份必须放电脑本地固定盘，不能放 SD 卡/网络盘 |
| 15 | **校验与确认在同一后端进程（preview_id 绑定，防 TOCTOU）** | `bridge.py` docstring + `commit()` 重新 `_check_snapshot()` | 单进程 Python 天然满足；预览后仍要重新核对卡与文件未变 |
| 16 | （可选）驱动/状态引导文案 | `usb_status.py` 分类 + `Camera.cs` `DriverLabel()` | 若加 USB 只读诊断，用同样"状态→人话"的方式 |

### 3.2 风险点 / 不应照搬

1. **许可证边界**：
   - `Source/Luminol/LICENSE` = **MIT**（"Copyright (c) 2026 LumiMod"），上游 Luminol 固定 commit `292e96e3…`；
   - `资料/SpektraFilm-LICENSE.txt` 35,149 B（GPL 类长文本），`Fonts/OFL.txt` OFL 1.1，`python/LICENSE.txt`、`runtime/node/LICENSE`（MIT）、`runtime/usb/PYUSB-LICENSE.txt`、`runtime/usb/COPYING.LGPL-2.1.txt`、Zadig/libwdi 各自许可；
   - **S5 助手自身的桌面代码与说明没有明确许可声明**（`第三方许可与源码说明.txt` 只列第三方）→ 不能复制其 C#/Python 代码或文档文字；只能借鉴设计思想、独立实现。
2. **素材再分发限制**：`gallery/` 的 210 款 LUT 与 420 张样张来自 Panasonic LUMIX Lab 官方目录，`第三方许可与源码说明.txt` 明说"LUT、照片及相关作品的权利归各自权利人。上述署名和离线缓存不代表获得再分发许可"；`Payload/S5___V29_DEVKIT_NET.bin` 是修改版固件（90 MB）。→ GX9 工具**不打包**第三方 LUT/样片/厂商固件；资产由用户自备并校验哈希（与本仓库 README"引导层资产不随本仓库分发"一致）。
3. **S5 专属地址与协议不可移植**：`0x8631801A`、`0x88AA0DE4`、`0x866924F4`、13 项门控、`0x5C/0x9B/0x9C` 细节都是 S5 MC801 v2.90 的；**GX9（MC282）绝不套用**；GX9 的 service mode 只读核对用本仓库 `usb/` 工具。
4. **RAM 解锁自动化不可模仿**：S5 的一键流程会自动改写相机 RAM（签名/版本门控位）并打开固件更新菜单（只是最后刷机由用户确认）。GX9 的持久改动（EEPROM policy 1 字节 + 引导固件刷写）风险更高，**不提供自动化**，只做向导 + 文件准备 + 校验 + 指引。
5. **固定口令不是好的安全护栏**：`MAKE_RESCUE_V29`、`FIRST_INSTALL_CONFIRM` 的 token 防误触有效，但可复制粘贴绕过；GX9 用"勾选 + 醒目危险说明 + 让用户手动输入机型词（如 `GX9`）或确认词"即可，不必照搬其文案。
6. **过重依赖**：508.7 MiB 包含 Python 35.9 MB、Node 91 MB（只给验证脚本用）、两个 90 MB 固件、173 MB gallery。GX9 工具只依赖系统 Python + tkinter，几十 KB～几 MB。
7. **"未做真机验证"的自述**：S5 多处 `physical_camera_tested: false`。GX9 工具的判据以本仓库**真机验证过的事实**为准（`docs/status.md`、`docs/operations/install.md`、`out/hwlogs/…`），不要把未经本机验证的步骤写进向导。
8. **隐私**：`GX9F.TXT/GX9A.TXT/GX9U.TXT` 是每台机身唯一校准数据（README/迁移文档明示不可用别人的）；工具日志不记录 EEPROM 内容；备份目录不入 git（本仓库 `.gitignore` 已有 `out/` 等排除）。

---

## 4. 面向 DC-GX9（nova-gx9）的傻瓜式部署工具方案

### 4.1 目标与体验原则

- 目标用户：只会在 Windows 上点按钮、插读卡器的普通用户；不懂命令行、不懂哈希。
- 原则：**只读先行** → **状态分流** → **一次一屏** → **说人话** → **危险步骤不代劳** → **任何写操作可预览、可撤销** → **失败可还原**。
- 现有部署链（本仓库 README / `docs/operations/install.md`）：原厂 GX9 v1.5 → 服务菜单 `ROM BACKUP → DSC→SD` 备份 `GX9F/GX9A/GX9U.TXT` → `gx9_setpolicy.py` 把 `0xc00d` policy word 从 `0x0000` 改为 `0x0001` → 卡根放解锁版 `GX9F.TXT` + 原版 `GX9A.TXT` + `GX9U.TXT`（三件套齐全）→ 服务菜单 `ROM BACKUP → SDALL→DSC(FORCE)` 写回 → 删卡上 TXT → 卡根放 `GX9__V15.bin`（Ver 1.6，`e74d9bc9…`）→ **按住回放键 ▶ 开机** → 屏幕提示 Ver 1.6 更新 → 约 2 分钟 → 自动重启（菜单仍显示 1.5 正常）→ 删卡上 `GX9__V15.bin` → 卡根放 `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN`（+ `LUTS/`）→ **拔电池约 30 秒冷启动** → 长按 `MENU/SET` ≥ 0.5 秒；长按 `AF/AE` ≥ 0.6 秒。回滚：原厂母版 `GX9F.TXT` 写回 + 刷回官方 v1.5。

### 4.2 形态与平台（建议）

**推荐：单仓库 Python 工具包 `tools/gx9_deploy/` + 入口 `tools/gx9_deploy.py`，单进程，tkinter 向导（默认）+ CLI 子命令（同源）。**

- 仅依赖 **Python 3.10+ 标准库**（`tkinter`、`hashlib`、`json`、`ctypes`、`pathlib`、`uuid`、`datetime`）——无需 pip、无需 Node、无需 Zadig、无需 pyusb。
- 不打包 exe（与仓库风格一致；如用户需要可另用 PyInstaller，但不作为默认交付）。
- 不联网、不连相机（默认）、不格式化、不删除照片。
- 备选（可由用户拍板）：纯 CLI（`--cli` 已包含在方案里）；Web/Electron 不建议（本地端口、浏览器兼容、体积都更差）。
- 为什么不选 C# WPF（S5 助手形态）：GX9 工具不需要 500 MB 包，也不需要 .NET 编译链；Python 与仓库 `tools/` 同语言，贡献与维护成本最低。

### 4.3 资产模型（`tools/gx9_deploy/assets.py`）

资产表以 README §files 与 `docs/status.md` 为锚点（**只记录哈希，不随工具分发二进制**）：

| 资产 | 大小 | SHA-256 锚点（前 16 位） | 来源 |
|---|---:|---|---|
| 引导固件 `GX9__V15.bin`（Ver 1.6 / `0x0160`） | 102,538,240 B（97.8 MiB） | `e74d9bc906cd3903…`（完整 `e74d9bc906cd3903207fbefec05dc2f759d2cf3f8c65ae8a55c831ad836cc918`） | `hoangphi01/novax9` v0.1.0 release；用户自备 |
| `gx9_setpolicy.py` | 15 KB | `0b182759bd1b5629…` | novax9 release；用户自备（工具只调用） |
| `GX9LDR.BIN`（本仓库 LUT 浮窗 v2） | 112,176 B | `8448c9ae5fbaaa18…` | 本仓库 `feat/lut-float` 构建 |
| `GX9LDR.BIN`（基础 v12.0） | 105,868 B | `e3e71b60755095c5…` | `xwx-maker/nova` v12.0 release |
| `GX9LDR.BIN`（S5L 离线新构建，未上机） | 113,356 B | `0092f0b0…` | 本仓库 worktree 离线构建 |
| `NOVAUI.BIN` | 321,924 B | `209808f15dab6429…` | `xwx-maker/nova` v12.0 release |
| `NOVALUTS.BIN` | 721,120 B | `bd14acf9eec5be24…` | `xwx-maker/nova` v12.0 release |
| 官方固件 `firmware/GX9__V15.bin`（官方 1.5 明文） | — | `c08354c9…` | 回滚/造包用（仓库 `firmware/` 本地目录） |
| `GX9F.TXT` / `GX9A.TXT` / `GX9U.TXT` | — | 由用户机身备份产生 | 用户自己的服务菜单 `ROM BACKUP → DSC→SD` 导出；**不得用别人的** |

规则：默认只接受哈希锚点内的资产；用户提供自定义构建时允许写入但必须显示其 SHA-256 并二次确认（"不在已知列表内的 GX9LDR.BIN，已记录哈希 `…`，是否继续？"）；`--verify-assets` 输出逐项 PASS/FAIL 表。

### 4.4 卡状态机与自动分流（`tools/gx9_deploy/scan.py`）

`scan_card(root)` 只读输出：卷信息（盘符/卷标/文件系统/容量/剩余/序列号）、卡根文件清单（名字/大小/sha256 前 12 位）、`LUTS/` 统计、关键状态位。

| 扫描发现 | 推荐路径（state） |
|---|---|
| 卡根有 `GX9LDR.BIN`（且哈希匹配锚点） | **升级/更新模式**（已解锁机身）：换卡根文件 + 清旧 navv + 冷启动 |
| 卡根有 `GX9F.TXT`+`GX9A.TXT`+`GX9U.TXT` | **EEPROM 步骤卡**：提示这是 policy 备份/写回用卡；可进入"生成解锁版/写回"子向导或先恢复原厂 |
| 卡根有 `GX9__V15.bin` | **固件包残留**：若哈希 = `e74d9bc9…` 提示"刷完后立刻删除"；若 = 官方 `c08354c9…` 提示回滚流程；否则"未知固件包，请勿用于刷机" |
| 卡根有 `NOVAHOLD.CFG`、`NOVAHOLD.LOG`、`NOVALANG.BIN`、`NOVAUI.CFG`、`NOVAUI.LUT`、`GX9BOOT.RUN`、`NOVADBG.TXT` | **需清理旧 navv 文件**（先备份，再确认清理；`GX9CFG.BIN` 保留） |
| 只有 `LUTS/` 或空卡 | **首次安装 / 仅写 LUT** |

### 4.5 首次安装向导（6 步 + 检查点；工具只做文件准备与指引）

| 步骤 | 工具做什么（自动） | 用户做什么（相机/电脑） | 完成判据 |
|---|---|---|---|
| 1 核对机身 | 显示检查清单与确认按钮；记录 `firmware=1.5` 为"已由用户确认" | 相机菜单 **设置 → 版本显示**：确认官方固件严格 **Ver. 1.5**；电池满电（3 格）；先把卡在相机内格式化；模式转盘拨到 **P** | 用户点"已确认" |
| 2 备份 EEPROM | 读卡器检测 `GX9F.TXT`/`GX9A.TXT`/`GX9U.TXT` 三件套是否齐全、大小是否合理；复制到电脑备份目录（`_backups/gx9-eeprom/<UTC>_<serial>/`）并记录 SHA-256；**永久母版** | 关机插卡，转盘拨到 P；按住 **右方向键（WB）+ 回放键（▶）+ AF/AE LOCK** 不放，拨电源开关开机（service mode 黑屏正常）；开机后松开按键，按 MENU/SET 打开服务菜单（第一屏不是菜单），翻到扳手（设置）页最后一页（4/4），选 **`ROM BACKUP → DSC→SD`**；关机取卡插读卡器 | 三文件齐全 + 已复制备份（哈希记录） |
| 3 生成解锁版 `GX9F.TXT` | 调用用户的 `gx9_setpolicy.py`：`--verify 备份/GX9F.TXT`（期望 policy `0x0000`）→ `--emit-edited 备份/GX9F.TXT 备份/GX9F_policy1.txt` → `--verify GX9F_policy1.txt`（期望 `0x0001`）→ `--locate-policy`；把 `GX9F_policy1.txt` 以 `GX9F.TXT` 名字事务写入卡根（同时确保原版 `GX9A.TXT`/`GX9U.TXT` 在卡根——三件套齐全） | 确认电脑上的永久母版已被安全保存 | `--locate-policy` 输出包含 `0x01`；三件套在卡根 |
| 4 写回 policy | 写卡前预览；写入后提示；可选代删卡根三件套（需确认） | 满电插卡，再按第 2 步方法进服务菜单；选 **`ROM BACKUP → SDALL→DSC(FORCE)`**，等写回完成；关机取卡 | 用户点"写回完成"；工具确认卡上三件套已删除 |
| 5 刷引导固件 `GX9__V15.bin` | 校验 `GX9__V15.bin` 哈希 = `e74d9bc9…`；写卡到卡根（预览确认；若卡根还有别的 `.bin`/`.upd` 列出并提示先移走）；刷完后提示并代删卡上 `GX9__V15.bin` | **关机、满电插卡，按住回放键（▶）不放再拨电源开关开机**；屏幕提示 **Ver. 1.6** 更新 → 确认；等约 2 分钟（禁止断电/关机/拔卡/按键）；自动重启后菜单「版本显示」仍显示 **1.5** 属正常；关机取卡 | 用户确认更新完成；工具删除卡上 `GX9__V15.bin` |
| 6 写运行卡 | 写 `GX9LDR.BIN`（默认 LUT 浮窗 v2 `8448c9ae…`；可选基础 v12.0 或自定义构建）+ `NOVAUI.BIN` + `NOVALUTS.BIN` 到卡根；可选 `LUTS/`（支持烘焙接入）；事务写 + 全量读回 | 插卡；**拔掉电池等约 30 秒**再装回电池开机（冷启动）；取景约 1 秒后**长按 `MENU/SET` ≥ 0.5 秒**；**长按 `AF/AE` ≥ 0.6 秒**唤出 LUT 浮窗 | 读回校验 PASS + 用户确认看到菜单/浮窗 |

- 工具在步骤 2–5 只**给步骤 + 记录检查点**，绝不连相机、绝不代刷、绝不写 EEPROM；步骤 3、5、6 的写卡走统一事务引擎。
- 每一步可"上一步/跳过/我已完成"；结束时给出 `deploy_log.json` 路径（含每步时间、用户确认、文件哈希、卡身份）。

### 4.6 升级模式（已解锁机身，约 30 秒）

1. `scan` 只读 + `verify_assets`；
2. 预览：将**替换/新增**的卡根文件（`GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`）；将**删除**的旧 navv 文件（逐个列出，需勾选确认，可跳过清理）；将**保留**的 `GX9CFG.BIN`、`LUTS/`（不改动）；
3. 备份现有卡根对应文件 + `GX9CFG.BIN` → `_backups/gx9-deployer/<UTC>_<serial>/`（含 `manifest.json`、每文件 sha256）；
4. 事务写（卡根 marker `GX9DEP.TMP`；暂存目录 `GXR<6hex>`）→ 全量读回 → 删 marker；
5. 提示冷启动（拔电池约 30 秒）+ 长按 MENU/SET ≥ 0.5 秒 + 长按 AF/AE ≥ 0.6 秒；
6. 写 `deploy_log.json`（可 `--restore-last` 还原）。

### 4.7 回滚模式

| 级别 | 做法 | 工具角色 |
|---|---|---|
| A 临时停用（不写卡） | 拔卡，或删/改名卡根 `GX9LDR.BIN`；或开机时按住 `DISP` 1 秒跳过本次加载 | 只显示步骤 |
| B 卡内容还原 | 用电脑端最近事务记录还原（`--restore-last`） | 复用 §4.9 事务还原（先预览，再确认） |
| C 彻底恢复原厂 | 用户自己的原厂母版 `GX9F.TXT`（+ `GX9A.TXT`/`GX9U.TXT`）→ 服务菜单 `ROM BACKUP → SDALL→DSC(FORCE)` 写回 EEPROM → 刷回官方 v1.5 固件（`firmware/GX9__V15.bin`，哈希 `c08354c9…`，用户自备、命名 `GX9__V15.bin` 放卡根 → 回放键更新） | 只做文件准备 + 校验 + 指引；**永不**使用别人的 EEPROM 文本；对未知哈希的固件包直接拒绝 |
| 变砖/异常 | 引用 `docs/operations/recovery.md` 决策树：拔电池 ≥ 2 分钟 → 卡根放回滚包 → **先插卡** → 按住 `PLAYBACK + Q.MENU` 上电 → 回放模式 → 更新确认；提醒旧三键口径已过时（现行按键区分见 docs/operations/install.md） | 显示指引 + 链接到文档 |

### 4.8 LUT 烘焙（`tools/gx9_deploy/lut.py`）

- 复用 `tools/bake_s5l_gx9.py`（本仓库已有）：
  - 单条：`python tools/bake_s5l_gx9.py --input film.cube --out <out>/1.S5L --title "Name" --size 17`
  - 批量 nova 槽：`python tools/bake_s5l_gx9.py --batch cubes/ --out-dir <卡>/LUTS --nova-slots --size 17`（→ `LUTS/1.S5L..16.S5L`，`A:\LUTS\` 优先槽）
  - 旧路线可选：`--gx9-slots`（`LUT00..03.S5L`）；卡根 `CUSTOM1..8.S5L` 槽。
- 校验：S5L1 头（magic `0x314C3553`、version 1、flags 0x03（17³）/0x05（33³）、头内 CRC32）、标题 ≤ 23 UTF-8 字节、`photo_style` 0..16（`+0x3F`）。
- 写卡：放入事务（`LUTS/` 白名单路径）；若 `LUTS/<n>.S5L` 已存在且内容不同 → 冲突提示（先备份或换号），相同则跳过（与 S5 助手的"同名不同内容停止导入"一致）。
- 也可先烘到本地目录（用户可选），再以"写卡"动作进入事务。

### 4.9 模块划分与现有 `usb/`、`tools/` 的关系

新增（不改动现有文件）：
```
tools/gx9_deploy.py            # 入口：--check / --scan / --verify-assets / --apply / --restore-last
                               #        / --bake-lut / --first-install / --rollback / --gui（默认）
tools/gx9_deploy/__init__.py
tools/gx9_deploy/assets.py     # 资产锚点表 + 哈希校验
tools/gx9_deploy/card.py       # 可移动盘枚举、卷身份、safe_path、白名单、snapshot、preview/commit、读回、回滚
tools/gx9_deploy/backup.py     # 电脑端备份目录 + 事务记录 + 还原（与 card.py 事务配套）
tools/gx9_deploy/scan.py       # 卡状态扫描 + 路径推荐（§4.4）
tools/gx9_deploy/lut.py        # 调用 tools/bake_s5l_gx9.py + S5L 结构校验
tools/gx9_deploy/policy.py     # 调用 gx9_setpolicy.py（外部脚本，仅包装与结果转录）
tools/gx9_deploy/guide.py      # 首次安装/回滚向导文案、步骤状态机、检查点
tools/gx9_deploy/gui.py        # tkinter 向导（状态页 / 路径选择 / 预览确认 / 进度 / 完成或失败）
tools/gx9_deploy/tests/        # 合成目录 + FakeCards 平台注入的单元测试
```

- **复用（不改）**：`tools/bake_s5l_gx9.py`（烘焙）；`tools/check_docs_links.py`（文档链接检查）；`tools/gx9_audit_pkg.py` / `gx9_pkgdiff.py` / `fw15_extract.py`（离线验固件包，可选）。
- **`usb/` 的位置**：`usb/gx9_usb_read.py`、`usb/gx9_postflash_check.py` 等会连相机，**不进入主流程**；如需要，只作为"专家模式 → 只读核对"入口，并在界面明确"会连接相机（service mode 04DA:2370）"。
- **备份/日志目录**：默认 `../_backups/gx9-deployer/<UTC>_<serial>/`（与现有 `../_backups/_card_pre_*` 命名风格一致，不入 git）；日志 `deploy_logs/<UTC>.json`；用户可选目录时强制校验为本地固定磁盘（参考 S5 的 `GetDriveTypeW==3`）。

### 4.10 安全边界与确认步骤（清单）

1. **盘符与卷**：只接受可移动磁盘（`GetDriveTypeW == 2`）与 `D:–Z:`；要求 FAT32/exFAT；读不到卷信息 → 拒绝。
2. **卷身份绑定**：`serial / label / total / filesystem` 写前、写中（每次 rename 前）、写后各核对一次；期间变化即中止并保留备份。
3. **白名单**：允许写的目标仅 `GX9LDR.BIN`、`NOVAUI.BIN`、`NOVALUTS.BIN`、`GX9__V15.bin`、`GX9F.TXT`/`GX9A.TXT`/`GX9U.TXT`、`LUTS/*.S5L`、`CUSTOM1..8.S5L`；允许删除的仅 `GX9__V15.bin`（刷完）、三件套（写回后）、旧 navv 清理名单（`NOVAHOLD.CFG`、`NOVAHOLD.LOG`、`NOVALANG.BIN`、`NOVAUI.CFG`、`NOVAUI.LUT`、`GX9BOOT.RUN`、`NOVADBG.TXT`）；`GX9CFG.BIN` 仅备份/保留，不删。
4. **路径安全**：拒绝符号链接、junction/重解析点、`..` 越界、大小写冲突；所有路径必须相对卡根。
5. **不做的事**：不格式化卡；不删除用户照片；不写 EEPROM；不连相机（默认）；不联网；不自动触发相机更新。
6. **确认层级**：
   - 普通写卡 / 升级：预览清单（路径 + 操作 + bytes + sha256）+ 一次确认；
   - 清理旧 navv 文件：预览 + 勾选"我已了解这些旧文件会被删除"；
   - 写 `GX9__V15.bin`：预览 + 明确提示"这是刷机文件，刷完必须删除"；
   - 首次安装中的 policy / 写回 EEPROM / 刷固件：只给步骤与完成判据，**不代劳**。
7. **写事务**：`transaction` 目录（电脑端 `before/` + `transaction.json` + `.sha256`）→ 卡根 marker `GX9DEP.TMP` → 暂存目录 → 逐项 rename/replace → 全量读回 → 成功删 marker / 清理暂存；任何失败自动回滚；回滚失败保留证据并提示"不要插回相机，使用 `--restore-last` 或查看备份"。
8. **失败文案**：按阶段（卡身份变了 / 空间不足 / 哈希不符 / 读回不一致 / 事务未完成）给出下一步；提供 `--restore-last`。
9. **隐私**：日志只记文件名/大小/哈希，不记 EEPROM 内容；提示"`GX9F.TXT` 等是每台机身唯一校准数据，不要公开/不要用别人的"。

### 4.11 分阶段实施路线（建议）

| 阶段 | 内容 | 估时 |
|---|---|---|
| **P0 只读骨架** | `assets.py`（锚点表 + `--verify-assets`）、`scan.py`（卡状态扫描 + 分流）、`card.py` 的枚举与卷身份、`--check` 子命令、`tests/` 用临时目录跑 | 0.5–1 天 |
| **P1 事务核心** | `preview / commit / 自动回滚 / restore-last`、电脑端备份、marker、读回校验；合成目录的故障注入测试（并发改动、临时拔卡、读回不一致） | 1–2 天 |
| **P2 升级 + 清理 + LUT** | 升级模式（§4.6）、旧 navv 清理、`lut.py` 接 `bake_s5l_gx9.py --nova-slots`、冲突规则 | 1 天 |
| **P3 首次安装 / 回滚向导** | `guide.py` 状态机、`policy.py` 包装 `gx9_setpolicy.py`、三件套校验、步骤检查点、回滚指引 | 1–2 天 |
| **P4 GUI** | tkinter 向导（状态页 → 路径选择 → 预览对话框 → 进度 → 完成/失败 + 复制日志）、`--gui` 可用性自检 | 1–2 天 |
| **P5 文档与验收** | `docs/operations/gx9-deployer.md`（简化版，含截图可选）、README 入口、`tools/check_docs_links.py`、回归测试、备用卡真机验收（由用户执行） | 0.5–1 天 |

### 4.12 验收标准

- 无卡 / 错卡 / 系统盘 / 网络盘 / 非 FAT32|exFAT → 拒绝且文案清楚；
- 任一资产被改 → 拒绝并指出文件名与期望/实际哈希；
- 写卡中途拔卡或外部改文件 → 事务中止、`--restore-last` 能还原；
- 旧 navv 清理前先备份、预览明确列出；
- 所有危险相机操作（EEPROM 写回、刷引导固件）在工具里只有"步骤 + 判据"，没有任何自动执行；
- 断网可用；Windows 10/11 + 官方 Python 3.10+ 即可运行；`python -m unittest` 全绿；`tools/check_docs_links.py` 通过。

---

## 5. 证据索引

| 路径（`D:\LUMIXs5\S5助手3.2.2\` 下） | 大小 | 要点 |
|---|---:|---|
| `使用说明.txt` | 26,361 B | 17 节用户指南；入口分流、首次安装准备、WinUSB/Zadig、机内更新、旧 NET 升级、存储卡维护、插件、LUT 画廊、LUT 转换、素材、备份/恢复卡、故障排查 |
| `LUT转换说明.txt` / `NET与LUMIXLab使用说明.txt` / `恢复卡使用说明.txt` | 8,502 / 2,099 / 2,927 B | LUT 画廊与转换；NET 与 LUMIX Lab；恢复卡（仅旧 Luminol 底座，`MC801.upd`，本次未做真机恢复测试） |
| `第三方许可与源码说明.txt` | 3,701 B | Luminol MIT；Python/Node/libusb/PyUSB、SpektraFilm、Zadig/libwdi、字体 OFL/Unicode；画廊"离线缓存不授予再分发许可" |
| `软件更新日志.txt` | 20,937 B | 3.2.2→3.2.0→3.1.0→3.0.1→3.0.0→2.0.9→… 的演进（USB 在线 gate6 策略、150 项测试等） |
| `app/camera_read.py` | 5,539 B | 服务模式读取 + WPD 回退 + 版本双值一致性 + 错误映射 |
| `app/usb_status.py` | 4,502 B | cfgmgr32 只读 PnP 驱动状态（不返回序列号） |
| `app/body_info.py` | 14,872 B | 照片 EXIF 只读（非固件检测） |
| `tools/first_install.py` | 13,749 B | 四阶段首次准备（check/backup/card/unlock）+ 失败记录 + `NEXT_STEPS` + `automatic_firmware_flash: False` |
| `app/card_backend.py` | 51,456 B | 写卡事务核心（`_new_plan`/`_publish`/`_record`/`_marker`/`_install`/`_restore_plan`/`_quarantine`/`commit`/`_preview_restore`/`_commit_restore`） |
| `app/backup_library.py` | 13,756 B | 6 文件备份清单校验 + 拼接一致性 + 本地固定磁盘限制 + 另存副本读回 + 分类局限声明 |
| `app/lut_converter.py` / `app/bake_s5l.py` | 23,835 / 29,124 B | CUBE→S5L 命名/截短/格调/校验；S5L1 容器（64 B 头 + 2,944 B 0xBEEF + 17³/33³ YCbCr） |
| `app/gallery_card.py` / `app/media_backend.py` / `app/official_card.py` | 6,891 / 37,943 / 16,597 B | 画廊写卡；素材准备；官方更新卡 + 恢复卡（`MAKE_RESCUE_V29`） |
| `tools/gui_backend.py` | 37,147 B | `Application` + `Protocol`（JSON Lines 的 `send`/`log`/`prompt`）；`read_probe`；`dispatch` 动作表 |
| `tools/unlock_diagnostics.py` | 22,206 B | 解锁观测（13 个 LABELS、20 个 STAGES、包装委托一次、`validate_result`） |
| `tools/kit_menu.py` | 36,489 B | 旧版前端核心（`stage_card`、`verify_first_flash_card`、`choose_card`、`invalidate_card_records`） |
| `tools/runtime_card_updater.py` | 29,827 B | 运行卡更新/回退（`RTFAIL.TXT` 事务） |
| `tools/project_updater.py` | 31,866 B | 上游 GitHub 查询（zip 体积/条目/哈希约束，不执行下载代码） |
| `tools/build_support.py` | 30,961 B | 便携 host 构建配方（`LOCKED_FILES` 逐文件 sha256） |
| `Source/Luminol/tools/s5_usb_deploy.py` | 53,962 B | 服务模式 USB 传输（04DA:2370、0x5C/0x9B/0x9C）+ `UNLOCK_OPS` 13 项 + 备份清单校验 + `restore-ram` + `usb-online-gate6-v1` |
| `Source/Luminol/tools/deploy_sd.py` / `bake_s5l.py` | 40,376 / 29,124 B | 上游 SD 部署与烘焙（本地适配版） |
| `Source/Luminol/LOCAL_ADAPTATIONS.json` / `LICENSE` | 1,979 / 1,064 B | 适配记录（仅改 `deploy_sd.py`、`s5_usb_deploy.py`）；MIT |
| `Source/Desktop/Operations.cs` | 20,678 B | 预览确认对话框、恢复卡口令、`FIRST_INSTALL_CONFIRM`/`CARD_CONFIRM`、卡身份 `CheckTarget` |
| `Source/Desktop/Camera.cs` | 9,961 B | 驱动状态 7 种文案 + Zadig 指南 + 启动前 `VerifiedZadig()` SHA-256 校验 |
| `Source/Desktop/Backend.cs` | 16,711 B | JSON Lines 进程调用 + `Ready()` 逐字段判定 |
| `Source/Desktop/README.md` | 8,141 B | 架构、构建/测试命令、模块分工、发布 `seal.py --zip` |
| `runtime/manifest.json` | 5,136 B | `net-lumixlab-v3`、`release_version 3.0.0`、`plugin_abi 3`、15 插件与默认 3 项、`physical_camera_tested: false` |
| `BUNDLE_SHA256.json` = `package.json` | 210,189 B | 3.2.2 发行文件清单（逐文件 bytes + sha256） |
| `data/card_transactions/20261213T*` | — | 真实事务记录（`before/`、`transaction.json`、`transaction.sha256`、`result.json`） |
| `资料/验证记录/*.json` | 约 180 KB | 150 项桌面测试、107 项 UI 检查、16 项 USB 策略测试、发行校验、分区审计、QEMU 套件（全部自述未做真机） |

本仓库证据（`D:\1Agents\LUMIX\gx9-nova-lab\`）：

| 路径 | 要点 |
|---|---|
| `README.md` | 部署链、文件清单与 SHA-256 锚点、首次安装 6 步、更新/回滚、安全与恢复、许可（MIT + Commons Clause） |
| `docs/status.md` | 当前状态（nova-gx9 v12.0、LUT 浮窗 v2 真机通过、S5L 离线构建、卡文件） |
| `docs/architecture.md` | 三层结构（flash / loader 0x047e0000 / 卡载荷）、目录职责、安全边界 |
| `docs/operations/install.md` | 迁移 6 步（回官方 v1.5 → EEPROM 备份 → policy 解锁 1 字节 → 写回 → 刷 `GX9__V15.bin` → 卡运行时文件） |
| `docs/operations/recovery.md` / `recovery.md` | 刷机路径与救砖决策树、"绝对不要做"清单 |
| `tools/README.md` / `tools/bake_s5l_gx9.py` | 离线工具清单；`--nova-slots` → `A:\LUTS\1..16.S5L`、`--gx9-slots` → `LUT00..03.S5L`；S5L1 容器说明 |
| `usb/README.md` | service mode 工具（会连相机，慎用；`gx9_usb_read.py` 等） |
| `out/README.md` | 实验产物与真机日志索引（`out/hwlogs/…`、`out/card-*` 不入库） |

---

## 6. 附录 A：S5 助手（DC-S5）vs GX9 现行流程（nova-gx9）对照

| 维度 | S5 助手 3.2.2（DC-S5） | GX9 现行（nova-gx9） | 对工具设计的含义 |
|---|---|---|---|
| 机型 / 基线 | DC-S5（`MC801`），原厂 2.9（`0x0290`） | DC-GX9 / GX7 Mark III（`MC282`），官方 1.5（`0x0151`） | 资产、哈希、判据完全不同 |
| 相机通信 | 服务模式 USB 04DA:2370（pyusb + libusb + WinUSB/Zadig） | 本仓库 `usb/` 有 service mode 只读工具；**主流程用服务菜单 + 读卡器** | GX9 工具默认读卡器-only |
| 持久改动 | 无（RAM 临时解锁 + 卡上运行包；用户手动刷 `S5___V30.BIN` 安装 NET 底座） | EEPROM policy 1 字节 + 刷 `GX9__V15.bin`（一次性，有风险） | GX9 首次安装必须由用户在相机上完成 |
| 卡载荷 | `S5_DK.BIN` + `MODS/*.s5p` + `LUT/` + `SPK/` + `MODS/LIST.TXT` | `GX9LDR.BIN` + `NOVAUI.BIN` + `NOVALUTS.BIN` + `LUTS/` + `GX9CFG.BIN` | 白名单不同 |
| 写卡 | 事务：preview/backup/marker/readback/rollback/restore | 现状：手工复制 | 直接借鉴事务 |
| 更新触发 | 相机菜单 → 版本显示 → 固件更新（用户确认） | 回放键 + `GX9__V15.bin`（用户确认）+ 刷完删包；冷启动拔电池 30 秒 | 同样"人确认 + 删除残留 + 冷启动" |
| 回滚 | 备份库 + 恢复卡 `MC801.upd` + 运行卡回退（`RTFAIL.TXT`） | 拔卡 / 开机按住 DISP = 原厂；彻底回滚 = 原版 `GX9F.TXT` 写回 + 官方 1.5 | GX9 必须有原厂母版；工具提示不得用别人的 |
| LUT | S5L 22,660 B（17³）/ 146,756 B（33³），`lut17` 两卡 256 上限 | 本仓库 `bake_s5l_gx9.py --nova-slots` → `LUTS/1..16.S5L`（17³ 22,660 B）；`CUSTOM1..8.S5L` | 烘焙复用本仓库脚本 |
| 验证状态 | 自述未做真机（`physical_camera_tested: false`） | 真机验证（`docs/status.md`、`out/hwlogs/…`） | 以本仓库结论为准 |

---

## 7. 附录 B：关键片段摘录（短引用，仅作证据）

- `tools/first_install.py`：`core.require(answer == CONFIRM_TOKEN, "已取消一键首次准备，未备份、写卡或修改相机 RAM。")`；`automatic_firmware_flash: False`；`NEXT_STEPS` 四条（保持开机 → 拔 USB + 安全弹卡 → 相机"设置 → 其他 → 版本显示 → 固件更新"手动确认 → 更新中不可断电）。
- `app/card_backend.py`：`require(confirmed is True, "尚未明确确认；存储卡未修改。")`；`_install` 末尾 `require(self._snapshot(root, plan["paths"], plan["full_runtime"], progress=progress) == expected, "写入后的全量读回结果不符。")`；`_guard`："请先另行保存卡上的升级或恢复包，再使用纯运行卡功能"；`commit` 失败文案"请保留此卡和电脑备份，不要插回相机；使用恢复功能。"
- `Source/Luminol/tools/s5_usb_deploy.py` docstring：`Strictly read-only by default`；`Never flashes NAND, never injects/executes foreign ARM payloads in camera RAM.`；`Saves pre-unlock original halfwords to unlock_snapshot.json so restore-ram can revert volatile RAM byte-for-byte without rebooting.`
- `app/camera_read.py`：`if pair[0] != pair[1] or a != b: return _result("inconsistent", "已连接 DC-S5，两个版本值不一致…")`。
- `Source/Desktop/Operations.cs`：`"完整写入计划"`、`"输入 MAKE_RESCUE_V29 确认制作恢复卡"`、`"已核对备用卡，了解此卡仅用于机身恢复"`。
- `Source/Desktop/Backend.cs`：`Ready()` 对 `applied` 的 13 条逐项校验（gate6 必须 `observe_only` 且 `changed == false`，其余 `rmw`）。
- `使用说明.txt` §16："如果相机已经开始固件更新，请保持供电并保留存储卡，不要强制关机。"
- `第三方许可与源码说明.txt`："LUT、照片及相关作品的权利归各自权利人。上述署名和离线缓存不代表获得再分发许可。"
- `SOURCE/Luminol/LOCAL_ADAPTATIONS.json`：`usb_online_policy: usb-online-gate6-v1`（`dynamic_mask 0x0300`、`accepted_masked_values [0x0000, 0x0100]`、`gate6_written: false`、`other_12_checks_strict: true`）。

---

## 8. 结论与下一步建议

1. **S5 助手 3.2.2 是源码级可审计的成熟参考实现**。它的价值不在"能做什么"，而在**怎么保证不把用户搞坏**：只读先行、状态分流、预览确认、卡身份绑定、事务备份、写后读回、失败自动回滚、危险动作不自动化、清单自校验、按阶段失败记录。
2. **只能借鉴设计，不能搬运代码/素材**：S5 助手桌面端无明确许可声明；`gallery/` 素材不授予再分发许可；`Payload/` 含修改版 90 MB 固件；S5 的 RAM 地址/门控位是机型专属；它的多处"未做真机验证"自述也不应被带入 GX9 工具。
3. **GX9 工具应当是"小巧、只读优先、读卡器专用、规则明确"的向导**：Python 标准库 + tkinter 单进程；默认不连相机、不联网；首次安装 6 步中只有"写卡"由工具做（事务化），policy/EEPROM 写回/刷固件全部交给用户在相机上按步骤完成；升级与回滚沿用本仓库真机验证过的流程；LUT 复用 `tools/bake_s5l_gx9.py`。
4. **立刻可做的第一步（P0）**：`tools/gx9_deploy/assets.py`（哈希锚点表 + `--verify-assets`）、`tools/gx9_deploy/scan.py`（卡状态扫描 + 路径推荐）、`tools/gx9_deploy/card.py` 的只读卷枚举与身份；`--check` 子命令 + 合成目录测试。随后 P1 事务核心。
5. **建议在实施前由用户拍板的三件事**：① 形态（tkinter 向导 + CLI 是否接受；还是只要 CLI）；② 首次安装向导是否做"分步确认 + 检查点"（推荐做）还是只给一份离线图文；③ 工具默认备份目录（`../_backups/gx9-deployer/` 还是用户自选）。
