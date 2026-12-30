#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建独立的 LUT 转换工具 exe（PyInstaller onefile，无控制台）。

内嵌 Python 运行时、tkinter 与 tools/bake_s5l_gx9.py，不依赖本机 Python 或 gx9-tool。

用法：
    python lut-tool/build_exe.py
    python lut-tool/build_exe.py --name LUT转换工具
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve().parent
    repo_root = here.parent
    entry = here / "lut_tool.py"
    bake_script = repo_root / "tools" / "bake_s5l_gx9.py"
    ap = argparse.ArgumentParser(description="构建 LUT 转换工具 exe")
    ap.add_argument("--name", default="LUT转换工具", help="exe 文件名（不含 .exe；默认 LUT转换工具）")
    args = ap.parse_args()

    if not entry.is_file():
        raise SystemExit(f"找不到入口：{entry}")
    if not bake_script.is_file():
        raise SystemExit(f"找不到转换核心：{bake_script}")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit("缺少 PyInstaller：请先 `python -m pip install pyinstaller`")

    dist_dir = here / "dist"
    work_dir = here / "build" / "exe"
    dist_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", args.name,
        "--distpath", str(dist_dir),
        "--workpath", str(work_dir),
        "--specpath", str(work_dir),
        "--paths", str(here),
        "--add-data", f"{bake_script}{os.pathsep}tools",
        str(entry),
    ]
    print("[build_exe] " + " ".join(cmd))
    proc = subprocess.run(cmd, cwd=str(here))
    if proc.returncode != 0:
        raise SystemExit(f"PyInstaller 失败，退出码 {proc.returncode}")
    exe = dist_dir / f"{args.name}.exe"
    if not exe.is_file():
        raise SystemExit(f"未找到产物：{exe}")
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    print(f"\n[OK] {exe}")
    print(f"     size = {exe.stat().st_size:,} B  sha256 = {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
