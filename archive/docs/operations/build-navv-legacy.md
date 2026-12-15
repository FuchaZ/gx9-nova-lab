# 构建卡载荷

> 状态：**历史**（旧 navv 路线，2026-12-15 归档）。现行 nova-gx9 构建见
> [`../../README.md`](../../../README.md) §3（`../gx9-nova-gx9/gx9-studio/build.sh` → `out/GX9LDR.BIN`
> + `tools/verify_gxld.py`）与 [`../analysis/lut-float-nova-gx9.md`](../../../docs/analysis/lut-float-nova-gx9.md) §7。
>
> 以下为旧 navv 路线（源码基线 `port/gx9/navv4/`，产物 `out/GX9LDR_NAVV4.BIN`）的构建说明
> （原状态 2026-12-14 现行），仅作历史参考。当前镜像与门禁结果见 [`../status.md`](../../../docs/status.md)。

## 1. 前置条件

| 项 | 要求 |
|---|---|
| Shell | Windows + Git Bash（脚本用 GNU `find` / `sha256sum`），或等价的 Linux 环境 |
| 编译器 | 支持 `--target=armv7a-none-eabi` 的 clang（脚本内固定 `-march=armv7a -mthumb -mfloat-abi=soft`） |
| Python | 3.13；Windows 上显式 `PY=py`（本机没有 `python`） |
| 字体 | `port/gx9/cjk/fonts/NotoSansSC-VF.ttf`（`NOVA_CJK_FONT` 指到它） |
| 输入 | `port/gx9/navv2/`、`navv3/`、`novahold/`、`novanav/`、`hookdraw/`、`repo/` 为只读输入 |
| 保护清单 | `port/gx9/navv4/out/protected-before.txt` 必须存在且匹配 |

脚本从自身位置推导仓库根（`port/gx9/navv4/../../..`），不依赖盘符；
`tools/env.sh` 负责工具链环境。

## 2. 日常构建（FAST=1）

```bash
cd <repo>
FAST=1 PY=py \
  NOVA_CJK_FONT="$PWD/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh port/gx9/navv4/build_navv4_local.sh
```

PowerShell 等价写法：

```powershell
$env:FAST="1"; $env:PY="py"
$env:NOVA_CJK_FONT="$PWD/port/gx9/cjk/fonts/NotoSansSC-VF.ttf"
sh port/gx9/navv4/build_navv4_local.sh
```

- `FAST=1` 跳过四个单线程 Unicorn 套件（`test_navv4_edit.py`、`test_navv4_pages.py`、
  `test_navv5_pages.py`、OSDOFF），保留静态检查、host 测试与 novahold 非像素回归；
- 约 32 秒；产物与全量构建**逐字节一致**。

## 3. 出卡前全量构建

去掉 `FAST=1`：

```bash
PY=py NOVA_CJK_FONT="$PWD/port/gx9/cjk/fonts/NotoSansSC-VF.ttf" \
  sh port/gx9/navv4/build_navv4_local.sh
```

全量套件（2026-12-14 基线）：

| 套件 | 结果 |
|---|---|
| 静态检查 | 562/0 |
| pages / navv5 | 198/0 · 114/0 |
| A3 几何 / FDL 草案 | 71/0 · 55/0 |
| edit / store / order / quiet | 19/0 · 37/0 · 28/0 · 19/0 |
| gate / FHOOK | 37/0 · 20/0 |
| novahold 非像素 | 2/2 |
| OSDOFF | 缺 `out/ramdump/A1-liveview.BIN` 与 `out/loader_gx9.bin` 时明确 SKIP |

完整构建必须 **EXIT=0**。任一失败都先修门禁，不要靠 `FAST=1` 绕过。

## 4. 产物与校验

| 项 | 值 |
|---|---|
| 路径 | `out/GX9LDR_NAVV4.BIN` |
| 结构 | 裸包 + 40 B `GX9S` trailer（fmt/abi/fw_ver/len/crc32/flags） |
| 大小 | 以 `status.md` 的当前值为准（navv29 为 259,008 B） |
| 校验 | `sha256sum out/GX9LDR_NAVV4.BIN`；写卡后回读再比一次 |
| 证据 | `port/gx9/navv4/out/build-info.txt`、`navanav.disasm.txt`、`navanav.readelf.txt` |

## 5. 常见坑

1. **必须 `PY=py`**：没有显式指定时，镜像 size-word/封尾步骤可能失败，
   `out/GX9LDR_NAVV4.BIN` 仍是上一次的旧文件，hash 看起来“对”其实没重建。
2. **`FAST=1` 只用于迭代**：出卡前必须跑全量。
3. **保护目录**：`navv2/`、`navv3/`、`novahold/`、`novanav/`、`hookdraw/`、`repo/`
   是输入，构建前后各校验一次；改动它们会让脚本拒绝出包。
4. **不要在显示钩子里加卡 I/O**：这是插卡即重启的已知根因（见 `open-issues.md` C3）。
5. **写卡前备份**：卡上 `GX9LDR.BIN`、`NOVAHOLD.CFG`、`NOVAHOLD.LOG` 先复制到
   `<项目区>/_backups/`。

## 6. 相关文档

- 当前镜像/门禁：[`../status.md`](../../../docs/status.md)
- 验证矩阵与判据：[`../open-issues.md`](../../../docs/open-issues.md)
- 变更经过：[`../../CHANGELOG.md`](../../../CHANGELOG.md)
- 载荷模块说明：[`../../port/gx9/navv4/README.md`](../../legacy/port/gx9/navv4/README.md)
