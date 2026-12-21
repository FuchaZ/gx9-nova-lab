# 构建 GX9LDR.BIN（现行）

> 状态：**现行**。当前分支 `feat/v15.2-port`（NOVA GX9 v15.2 移植 + 直接 `.cube` LUT + LUT 浮窗 v2；
> 加载器机型白名单接受 `DC-GX9` 与日版 `DC-GX7MK3`，见 `gx9-studio/src/gx9_model.h`）。
> 旧 navv 路线构建说明已归档到 [`archive/docs/operations/build-navv-legacy.md`](../../archive/docs/operations/build-navv-legacy.md)。

## 1. 获取源码

```bash
git clone -b feat/v15.2-port <仓库地址> gx9-nova-gx9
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
- 当前构建（v15.2 移植 + 浮窗 v2 + 直接 `.cube`）：**118,372 B**，SHA-256
  `26f1ac3529943251f060b0502775925f7a260db5d84f678873acbc2e95f068b9`（host / 模拟通过，**待真机复测**；
  上一版 v15.0.1 为 `97a8f208…` / 120,736 B，2026-12-17 真机验证通过）。
- 链接约束：固定链接 `0x04758000`；image ≤ 224 KiB（`0x38000`）；`__bss_end < 0x047df000`；
  `__image=0x04758000..0x04774e64`（115.6 KiB），`__bss=0x04774e68..0x047c86f0`（距 `0x047df000` 余 **92,432 B**、距 `0x047e0000` 余 96,528 B）；
  0 FPU/NEON（`-mfloat-abi=soft`）。
- `build.sh` 使用 `-Oz`，末尾自动执行 `tools/verify_gxld.py`：GXLD 头、内存边界、零 FPU、11 个跳板范围。
- 说明：`GX9_EXPERIMENT` 仍默认开启（`build.sh` 默认 `-DGX9_EXPERIMENT`）。

host 测试（在 `gx9-studio/` 下，可用 `clang` 编译；Windows/Git Bash 同样适用）：

```bash
# 通用编译参数：-O2 -DGX9_HOST_TEST -DGX9_EXPERIMENT -Isdk -Isrc
test_host    # 机型白名单 / cube 9^3+UTF-8 TITLE / S5L / 水印中文回退 / HUD / 浮窗
test_float   # LUT 浮窗（需同时编译 src/gx9_float.c；DISP 微调 / DEL 回浮窗）
test_color   # 色彩密度 / 三向色轮
test_edge    # HUD 边缘水平仪
test_effects # 高光滚降/三向色轮/HDF/仅色度降噪/动态颗粒/场景 EV/连拍保护
test_level   # 原厂水平仪 11 处补丁（需 out/fw15/postboot1.bin 或等价固件解包）
test_vfmt    # slot-90 双图标隐藏（需 postboot1.bin）
test_catalog # 目录枚举 / exFAT raw / 64 槽上限 / 排序
sim_ui       # UI 模拟（v15.2 新页渲染 + 触控；输入 out/NOVAUI.BIN）
python tools/check_v14.py ..  # 20 个原始站点字 + NOVAUI 全源码字形覆盖（本机 out/fw15 可用）
python tools/emu_vfmt.py ../out/fw15/postboot1.bin
python tools/emu_edge.py ../out/fw15/postboot1.bin <test_level 输出切片>
python ../../tools/test_repack_novaui.py
python ../../tools/test_rebuild_novaui_misans.py
```

> `test_host` 的 NOVALUTS 参数可传 `dist/NOVALUTS.BIN`（兼容性用）；`test_float` 需把 `out/NOVAUI.BIN` 作为第 1 参数。
> `test_level` 输出切片后可用 `emu_edge.py` 跑 240 组无缝对照。

## 3. 配套资源

- `NOVAUI.BIN`：使用 `out/NOVAUI.BIN` 或 `../out/novaui-opt/NOVAUI_M.BIN`（单一大字库 M，135,022 B /
  `ea9d8d8e…`，MiSans-Medium 629 汉字 / 737 字形，2-bit AA，F0=F1=F2）；
  重建：`python tools/rebuild_novaui_misans.py --in out/novaui-opt/NOVAUI_C.BIN --extra-chars-file out/novaui-opt/misans_extra_chars.txt --out out/novaui-opt/NOVAUI_M.BIN [--lut-dir <LUT目录>] [--update-extra-file]`（默认单字库）。
- LUT：直接把 3D `.cube` 放进卡根 `LUTS/`（任意文件名，≤64 个，推荐 `LUT_3D_SIZE 9`；17³ 可用；33³/65³ 慢；含 `LUT_1D_SIZE` 或 `.vlt` 不支持）；旧 `N.S5L` 与旧 `tools/bake_s5l_gx9.py` 仅兼容保留。
- 引导固件文件名按机型区分：DC-GX9 用 `GX9__V15.bin`（两条下划线），日版 DC-GX7MK3 用同一文件改名的 `GX7M3V15.bin`（无下划线）；运行时文件仍固定为 `GX9LDR.BIN` / `NOVAUI.BIN`。
- 手动部署与卡片布局见 [`install.md`](install.md)；当前卡上状态见 [`../status.md`](../status.md)。
- 安装工具（`gx9-win/` / `gx9-mac/`）本轮未修改，待专项优化。
