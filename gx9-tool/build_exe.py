#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建 gx9工具 的单文件 Windows exe（PyInstaller onefile）。

默认同时产出两个单文件 exe：
  * dist/gx9工具.exe      —— 无控制台（windowed）GUI 版：双击只打开界面，没有黑框；
  * dist/gx9工具-cli.exe  —— 控制台版：用于命令行（--help / selftest / scan 等）。

两者都内嵌 Python 运行时、tkinter 与 tools/bake_s5l_gx9.py（LUT 烘焙无需外部 Python）。
固件/UI/LUT/驱动等资产不内嵌，默认从 exe 所在目录向上查找仓库 out/
（或使用 --assets-dir / --ui / --luts-dir / 环境变量 GX9TOOL_REPO_ROOT）。

用法：
    python gx9-tool/build_exe.py               # 无控制台 GUI 版 + 控制台 CLI 版
    python gx9-tool/build_exe.py --no-cli      # 只构建无控制台 GUI 版
    python gx9-tool/build_exe.py --name gx9-tool --cli-name gx9-tool-cli
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path


def _build_one(label: str, entry: Path, bake_script: Path, here: Path, dist_dir: Path,
               name: str, windowed: bool) -> Path:
    work_dir = here / "build" / ("gui" if windowed else "cli")
    work_dir.mkdir(parents=True, exist_ok=True)
    mode_flag = "--windowed" if windowed else "--console"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", mode_flag,
        "--name", name,
        "--distpath", str(dist_dir),
        "--workpath", str(work_dir),
        "--specpath", str(work_dir),
        "--paths", str(here),
        "--collect-submodules", "gx9tool",
        "--add-data", f"{bake_script}{os.pathsep}tools",
        str(entry),
    ]
    print(f"[build_exe] ({label}) " + " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(here))
    if proc.returncode != 0:
        raise SystemExit(f"PyInstaller 失败（{label}），退出码 {proc.returncode}")
    exe = dist_dir / f"{name}.exe"
    if not exe.is_file():
        raise SystemExit(f"未找到产物（{label}）：{exe}")
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    print(f"\n[OK] {label}: {exe}")
    print(f"     size = {exe.stat().st_size:,} B  sha256 = {digest}")
    return exe


def main() -> int:
    here = Path(__file__).resolve().parent
    repo_root = here.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--name", default="gx9工具", help="无控制台 GUI 版文件名（不含 .exe；默认 gx9工具）")
    ap.add_argument("--cli-name", default="gx9工具-cli", help="控制台 CLI 版文件名（不含 .exe；默认 gx9工具-cli）")
    ap.add_argument("--no-cli", action="store_true", help="只构建无控制台 GUI 版，不构建控制台 CLI 版")
    args = ap.parse_args()

    entry = here / "gx9_tool.py"
    bake_script = repo_root / "tools" / "bake_s5l_gx9.py"
    if not entry.is_file():
        raise SystemExit(f"找不到入口：{entry}")
    if not bake_script.is_file():
        raise SystemExit(f"找不到烘焙脚本：{bake_script}")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit("缺少 PyInstaller：请先 `python -m pip install pyinstaller`")

    dist_dir = here / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    products: list[Path] = []
    products.append(_build_one("无控制台 GUI 版", entry, bake_script, here, dist_dir, args.name, True))
    if not args.no_cli:
        products.append(_build_one("控制台 CLI 版", entry, bake_script, here, dist_dir, args.cli_name, False))

    print("\n==== 构建完成 ====")
    for exe in products:
        digest = hashlib.sha256(exe.read_bytes()).hexdigest()
        print(f"{exe.name}: {exe.stat().st_size:,} B  sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
