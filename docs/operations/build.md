# 构建 GX9LDR.BIN（现行）

> 状态：**现行**（2026-12-23）。当前分支 `main`（上游 `nova-gx9-v15.4` + 96 槽 + 包状态修复）。

## 1. 获取源码并构建

```bash
cd gx9-studio
sh build.sh
```

需要：`arm-none-eabi-gcc` 工具链（`toolchain/arm-gnu-toolchain-*/bin` 或 `PATH`）、Python 3、类 Unix shell（Linux/macOS/WSL/Git Bash/MSYS2）。
`build.sh` 默认开启 `GX9_EXPERIMENT`，末尾自动运行 `tools/verify_gxld.py`。

## 2. 当前产物

- `gx9-studio/out/GX9LDR.BIN`（发布副本在 `gx9-studio/dist/GX9LDR.BIN`）
- **149,492 B** / SHA-256 `ce195dbfcc83fecc52087f97daa2a879199d902271b8d97200f5ea8227991c3f`
- 布局：`__image=0x04758000..0x0477c7f4`，`__bss=0x0477c7f8..0x047db660`；距 `0x047df000` 14,752 B、距 `0x047e0000` 18,848 B；0 FPU/NEON，11 跳板通过。
- `NOVAUI.BIN`：`gx9-studio/dist/NOVAUI.BIN`（219,808 B / `c6ecfb51…`，519 字形，0 缺字）。
- `NOVALUTS.BIN`：可选，721,120 B / `bd14acf9…`。

## 3. Host 测试

在 `gx9-studio/` 下（`clang` 可用；Windows/Git Bash 同样适用）：

```bash
# 基础模块
for n in rc model color edge catalog; do
  clang -O2 -Isdk -Isrc -fsanitize=address,undefined tools/test_$n.c -o out/test_$n && out/test_$n
done

# host / UI 模拟
clang -O2 -DGX9_EXPERIMENT -fsanitize=address -Isdk -Isrc tools/test_host.c -o out/test_host && out/test_host out/NOVALUTS.BIN
clang -O2 -DGX9_HOST_TEST -DGX9_EXPERIMENT -fsanitize=address -Isdk -Isrc tools/sim_ui.c -o out/sim && out/sim out/NOVAUI.BIN out/NOVALUTS.BIN

# 配置 / 路由 / 快捷键
python tools/rc_config.py && clang -O2 -fsanitize=address -DGX9_EXPERIMENT -Isdk -Isrc out/config.c -o out/testcfg && out/testcfg
python tools/route_rc2.py && clang -O2 -fsanitize=address,undefined -Isdk -Isrc out/route.c -o out/route && out/route
python tools/check_keys154.py && clang -O2 -Isdk -Isrc out/keytest.c -o out/keytest && out/keytest
```

`test_card` 可用生成的 `.cube` 运行；`test_thumb` 需要真实 JPEG；`test_effects`/`test_level`/`test_vfmt` 需要外部参考或固件解包文件（按需运行）。

## 4. 安装助手构建/测试

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File gx9-win\build.ps1
```

```bash
cd gx9-win
MSYS_NO_PATHCONV=1 "./out/NOVA GX9 固件刷入助手.exe" /selftest
MSYS_NO_PATHCONV=1 "./out/NOVA GX9 固件刷入助手.exe" /uitest
# 诊断命令：/payloadinfo [lite|max]、/updatecheck [lite|max]、/updatedl [lite|max]
```

### macOS 安装助手构建/测试

```bash
# 离线核心自测 + 假卡 UI 冒烟（任意平台，需要 Tkinter；uitest 截图另需 Pillow）
python gx9-mac/gx9_mac.py --selftest out/mac-selftest
python gx9-mac/gx9_mac.py --uitest   out/mac-uitest
# 诊断：--payloadinfo / --updatecheck / --updatedl [lite|max]、--bootdl、--hash、--policy

# 在 macOS 上打包 .app（PyInstaller；GitHub Actions 见 .github/workflows/build-mac.yml）
PYTHON=/Library/Frameworks/Python.framework/Versions/3.12/bin/python3 bash gx9-mac/build-mac.sh
```
