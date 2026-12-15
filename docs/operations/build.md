# 构建 GX9LDR.BIN（现行）

> 状态：**现行**。现行代码分支为 `feat/custom-lut-only`（纯自定义 LUT + LUT 浮窗 v2）；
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
- 当前验证版本：**106,592 B**，SHA-256 `c55b8ddddd818b2f3c76a21e5336bb358c28ebf5f9655ee42515703ad2f6cbcd`
- 链接约束：固定链接 `0x04758000`；image ≤ 224 KiB（`0x38000`）；`__bss_end ≤ 0x047df000`；
  `__image=0x04758000..0x04772060`，`__bss=0x04772060..0x047dc708`（距上限余 10,488 B）；
  0 FPU/NEON（`-mfloat-abi=soft`）。
- `build.sh` 末尾自动执行 `tools/verify_gxld.py`：GXLD 头、内存边界、零 FPU、跳板范围。

host 测试（在 `gx9-studio/tools/`）：

```bash
# 按 build.sh 环境编译后运行
test_host      # 主逻辑 / S5L / 水印中文回退
test_float     # LUT 浮窗
sim_ui         # UI 渲染模拟（14 张 PPM）
```

## 3. 配套资源

- `NOVAUI.BIN`：优先用 [GitHub Releases](https://github.com/FuchaZ/gx9-nova-lab/releases/latest) 的
  `NOVAUI.BIN`（M 版，254,326 B / `fbc83da5…`）或 `main` 分支 `out/novaui-opt/NOVAUI_M.BIN`；
  也可用 `tools/repack_novaui.py` / `tools/rebuild_novaui_misans.py` 从上游原版重建。
- LUT：`tools/bake_s5l_gx9.py` 把 `.cube` 烘焙为 `A:\LUTS\1..64.S5L`（17³，22,660 B/张，上限 64）。
- 手动部署与卡片布局见 [`install.md`](install.md)；当前卡上状态见 [`../status.md`](../status.md)。
