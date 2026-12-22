#!/usr/bin/env bash
# 在 macOS 上构建「NOVA GX9 固件刷入助手.app」（PyInstaller）。
# 需要自带 Tk 的 Python 3.9+：推荐 python.org 官方 Python 3.12（包含 Tcl/Tk 8.6）。
#
# 用法：
#   bash gx9-mac/build-mac.sh              # 用 python3 构建
#   PYTHON=/path/to/python3 bash gx9-mac/build-mac.sh
#   SKIP_SELFTEST=1 bash gx9-mac/build-mac.sh

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1 && [ ! -x "$PY" ]; then
  echo "找不到 Python：$PY" >&2
  echo "请安装 python.org 的官方 Python 3.12（自带 Tkinter），或用 PYTHON=... 指定。" >&2
  exit 1
fi
if ! "$PY" -c "import tkinter" >/dev/null 2>&1; then
  echo "当前 Python 没有可用的 tkinter：$PY" >&2
  echo "请安装 python.org 官方 Python 3.12（自带 Tcl/Tk），不要用缺少 python-tk 的 Homebrew Python。" >&2
  exit 1
fi
if ! "$PY" -m PyInstaller --version >/dev/null 2>&1; then
  echo "安装 PyInstaller …"
  "$PY" -m pip install --upgrade pyinstaller
fi

cd "$HERE"
rm -rf build/pyinstaller dist
mkdir -p build/pyinstaller

# ---- 图标（从 app-256.png 生成 app.icns；没有 iconutil 时跳过） ----
ICON_ARGS=()
if command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1 && [ -f app-256.png ]; then
  ICONSET="build/icon.iconset"
  rm -rf "$ICONSET"
  mkdir -p "$ICONSET"
  make_icon() {
    sips -z "$1" "$1" app-256.png --out "$ICONSET/$2" >/dev/null
  }
  make_icon 16 icon_16x16.png
  make_icon 32 icon_16x16@2x.png
  make_icon 32 icon_32x32.png
  make_icon 64 icon_32x32@2x.png
  make_icon 128 icon_128x128.png
  make_icon 256 icon_128x128@2x.png
  make_icon 256 icon_256x256.png
  make_icon 512 icon_256x256@2x.png
  make_icon 512 icon_512x512.png
  make_icon 1024 icon_512x512@2x.png
  if iconutil -c icns "$ICONSET" -o "$HERE/app.icns" 2>/dev/null; then
    ICON_ARGS=(--icon "$HERE/app.icns")
  fi
fi

APP_NAME="NOVA GX9 固件刷入助手"
ARCH_ARGS=()
if [ -n "${TARGET_ARCH:-}" ]; then
  ARCH_ARGS=(--target-arch "$TARGET_ARCH")
  echo "Target architecture: $TARGET_ARCH"
fi
EXTRA_ARGS=()
if "$PY" -c "import certifi" >/dev/null 2>&1; then
  EXTRA_ARGS+=(--collect-data certifi)
fi
echo "Building $APP_NAME.app with $("$PY" --version 2>&1) …"
"$PY" -m PyInstaller \
  --noconfirm --clean --windowed \
  --name "$APP_NAME" \
  --osx-bundle-identifier "com.fuchaz.novagx9-mac" \
  --distpath "$HERE/dist" \
  --workpath "$HERE/build/pyinstaller" \
  --specpath "$HERE/build/pyinstaller" \
  --add-data "$HERE/res:res" \
  --exclude-module PIL \
  --exclude-module pytest \
  "${ARCH_ARGS[@]}" \
  "${EXTRA_ARGS[@]}" \
  "${ICON_ARGS[@]}" \
  "$HERE/gx9_mac.py"

APP="dist/$APP_NAME.app"
BIN="$APP/Contents/MacOS/$APP_NAME"
if [ ! -x "$BIN" ]; then
  echo "构建失败：找不到 $BIN" >&2
  exit 1
fi

# 无开发者证书：做 ad-hoc 签名（Apple Silicon 必需），不是公证签名。
if command -v codesign >/dev/null 2>&1; then
  codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true
  codesign --verify --deep --strict "$APP" >/dev/null 2>&1 || true
fi

if [ "${SKIP_SELFTEST:-0}" != "1" ]; then
  echo "Running self-test on built app …"
  "$BIN" --selftest "build/selftest"
fi

# ---- 打包 zip（app + 使用说明） ----
if [ "${TARGET_ARCH:-}" = "universal2" ]; then
  ARCH_LABEL="universal2"
else
  ARCH_LABEL="$(uname -m)"
  if [ "$ARCH_LABEL" = "x86_64" ]; then ARCH_LABEL="x64"; fi
fi
STAGE="dist/NOVA-GX9-Assistant-macOS-$ARCH_LABEL"
ZIP="$STAGE.zip"
rm -rf "$STAGE" "$ZIP"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
if [ -f "MACOS-使用说明.txt" ]; then
  cp "MACOS-使用说明.txt" "$STAGE/"
fi
if command -v ditto >/dev/null 2>&1; then
  ditto -c -k --sequesterRsrc --keepParent "$STAGE" "$ZIP"
  rm -rf "$STAGE"
fi

echo "OK  $APP"
[ -f "$ZIP" ] && echo "ZIP $ZIP"
