# 构建 GX9LDR.BIN（现行）

> 状态：**现行**。现行代码分支为 `feat/custom-lut-only`（已合并上游 `nova-gx9-v15.0`；纯自定义 LUT + LUT 浮窗 v2；
> 2026-12-18 起加载器机型白名单同时接受 `DC-GX9` 与日版 `DC-GX7MK3`，见 `gx9-studio/src/gx9_model.h`）；
> 旧 navv 路线构建说明已归档到
> [`archive/docs/operations/build-navv-legacy.md`](../../archive/docs/operations/build-navv-legacy.md)。

## 1. 获取源码

```bash
git clone -b feat/custom-lut-only <仓库地址> gx9-nova-gx9
cd gx9-nova-gx9/gx9-studio
./build.sh
```

> 说明：`main` 分支自 2026-12-18 起也已合并同一份源码（仓库根 `gx9-studio/`、`developer/` 等），可直接使用；
> 后续源码开发仍以 `feat/custom-lut-only` 为源分支。

需要：

- `arm-none-eabi-gcc` 工具链（`arm-none-eabi-gcc` / `objcopy` / `nm` / `objdump` / `size`），
  在 `gx9-studio/toolchain/arm-gnu-toolchain-*/bin` 或 `PATH` 中；
- Python 3（构建末尾运行 `tools/verify_gxld.py`）；
- 能运行 `build.sh` 的类 Unix shell（Linux / macOS / WSL / Git Bash / MSYS2）。

## 2. 产物与校验

- 产物：`gx9-studio/out/GX9LDR.BIN`
- 当前构建（v15.0 移植版 + GX7MK3 兼容修复）：**120,736 B**，SHA-256 `97a8f208774b23c13a290039b6d8ae869a5d6f3bf4daebaba960efadcaf49aff`
  （基座 v15.0 移植版 `2658e807…` / 120,676 B 于 2026-12-17 在国行 DC-GX9 真机验证通过；
  GX7MK3 兼容修复已于 issue #4 真机验证等价补丁，本仓库新载荷的 GX7MK3 真机复测待做；
  上一验证版 `c55b8ddd…` / 106,592 B）
- 链接约束：固定链接 `0x04758000`；image ≤ 224 KiB（`0x38000`）；`__bss_end < 0x047df000`；
  `__image=0x04758000..0x047757a0`（117.9 KiB），`__bss=0x047757a0..0x047dc520`（距 `0x047df000` 余 **10,976 B**、距 `0x047e0000` 余 15,072 B）；
  0 FPU/NEON（`-mfloat-abi=soft`）。
- `build.sh` 末尾自动执行 `tools/verify_gxld.py`：GXLD 头、内存边界、零 FPU、跳板范围。

host 测试（在 `gx9-studio/tools/`）：

```bash
# 按 build.sh 环境编译后运行（host 侧 GCC/Clang，定义 GX9_HOST_TEST 的测试自带宏）
test_host      # 机型白名单（DC-GX9 / DC-GX7MK3 接受，其他拒绝）/ 主逻辑 / S5L / 水印中文回退 / v15.0 HUD / Halation / 720×52 预览条等
test_float     # LUT 浮窗（含 DISP 微调页 / DEL 回浮窗）
test_level     # 水平仪 RAM 补丁 1151 失配 / 6 跳转 / 部分唤醒恢复（需 postboot1.bin）
sim_ui         # UI 渲染模拟（含 v15.0 HUD 纵向浮窗 / Home / Adjust）
python tools/check_v14.py <worktree>  # 19 个原始站点字 + NOVAUI 字形覆盖
```

## 3. 配套资源

- `NOVAUI.BIN`：优先用 [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 的
  `NOVAUI.BIN`（M 版，261,146 B / `1d4d341d…`）或 `main` 分支 `out/novaui-opt/NOVAUI_M.BIN`；
  也可用 `tools/repack_novaui.py` / `tools/rebuild_novaui_misans.py` 从上游原版重建。
- LUT：`tools/bake_s5l_gx9.py` 把 `.cube` 烘焙为 `A:\LUTS\1..64.S5L`（17³，22,660 B/张，上限 64）。
- 引导固件文件名按机型区分：DC-GX9 用 `GX9__V15.bin`（两条下划线），日版 DC-GX7MK3 用同一文件改名的 `GX7M3V15.bin`（无下划线）；运行时文件仍固定为 `GX9LDR.BIN` / `NOVAUI.BIN`。
- 手动部署与卡片布局见 [`install.md`](install.md)；当前卡上状态见 [`../status.md`](../status.md)（v15.0 移植构建 `97a8f208…`，含 GX7MK3 兼容修复；基座于 2026-12-17 在国行 GX9 真机验证通过）。
