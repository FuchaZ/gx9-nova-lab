# 构建 GX9LDR.BIN（现行）

> 状态：**现行**。现行代码分支为 `feat/custom-lut-only`（已合并上游 `nova-gx9-v14.1`；纯自定义 LUT + LUT 浮窗 v2）；
> 旧 navv 路线构建说明已归档到
> [`archive/docs/operations/build-navv-legacy.md`](../../archive/docs/operations/build-navv-legacy.md)。

## 1. 获取源码

```bash
git clone -b feat/custom-lut-only <仓库地址> gx9-nova-gx9
cd gx9-nova-gx9/gx9-studio
./build.sh
```

需要：

- `arm-none-eabi-gcc` 工具链（`arm-none-eabi-gcc` / `objcopy` / `nm` / `objdump` / `size`），
  在 `gx9-studio/toolchain/arm-gnu-toolchain-*/bin` 或 `PATH` 中；
- Python 3（构建末尾运行 `tools/verify_gxld.py`）；
- 能运行 `build.sh` 的类 Unix shell（Linux / macOS / WSL / Git Bash / MSYS2）。

## 2. 产物与校验

- 产物：`gx9-studio/out/GX9LDR.BIN`
- 当前构建（v14.1 移植版，**真机验证通过 2026-12-16**）：**109,884 B**，SHA-256 `355bb137cf51589a68ec117d344a132dc36b2bb1b8147436dadae279d38f2a45`
  （上一真机验证版 `c55b8ddddd818b2f3c76a21e5336bb358c28ebf5f9655ee42515703ad2f6cbcd` / 106,592 B）
- 链接约束：固定链接 `0x04758000`；image ≤ 224 KiB（`0x38000`）；`__bss_end < 0x047df000`；
  `__image=0x04758000..0x04772d3c`，`__bss=0x04772d3c..0x047d9b44`（距 `0x047df000` 余 **21,692 B**、距 `0x047e0000` 余 25,788 B）；
  0 FPU/NEON（`-mfloat-abi=soft`）。
- `build.sh` 末尾自动执行 `tools/verify_gxld.py`：GXLD 头、内存边界、零 FPU、跳板范围。

host 测试（在 `gx9-studio/tools/`）：

```bash
# 按 build.sh 环境编译后运行（host 侧 GCC/Clang，定义 GX9_HOST_TEST 的测试自带宏）
test_host      # 主逻辑 / S5L / 水印中文回退 / v14.1 HUD+测光+720×52 预览条（DISP 入口）
test_float     # LUT 浮窗
test_level     # 水平仪 RAM 补丁 1151 失配 / 6 跳转 / 部分唤醒恢复（需 postboot1.bin）
sim_ui         # UI 渲染模拟（14 张 PPM，含 v14.1 720×52 预览条 / Home / Adjust）
python tools/check_v14.py <worktree>  # 19 个原始站点字 + NOVAUI 字形覆盖
```

## 3. 配套资源

- `NOVAUI.BIN`：优先用 [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 的
  `NOVAUI.BIN`（M 版，254,326 B / `fbc83da5…`）或 `main` 分支 `out/novaui-opt/NOVAUI_M.BIN`；
  也可用 `tools/repack_novaui.py` / `tools/rebuild_novaui_misans.py` 从上游原版重建。
- LUT：`tools/bake_s5l_gx9.py` 把 `.cube` 烘焙为 `A:\LUTS\1..64.S5L`（17³，22,660 B/张，上限 64）。
- 手动部署与卡片布局见 [`install.md`](install.md)；当前卡上状态见 [`../status.md`](../status.md)（卡上为 v14.1 移植构建 `355bb137…`，真机验证通过 2026-12-16）。
