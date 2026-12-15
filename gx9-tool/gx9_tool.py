#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gx9工具 入口：无子命令启动 GUI，有子命令走同源 CLI。

用法：
    python gx9-tool/gx9_tool.py                 # 图形界面
    python gx9-tool/gx9_tool.py --help          # 命令行帮助
    python gx9-tool/gx9_tool.py selftest        # 离线自检

冻结 exe 说明：
    * dist/gx9工具.exe      —— 无控制台 GUI 版（双击只打开界面，没有黑框）；
    * dist/gx9工具-cli.exe  —— 控制台版（命令行使用：--help / selftest / scan 等）。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))


def _ensure_std_streams() -> None:
    """无控制台（PyInstaller windowed）模式下 sys.stdout/sys.stderr 可能是 None。

    * 若从命令行/父进程启动，先尝试附到父控制台，让命令行输出可见；
    * 否则（双击 GUI）重定向到空设备，避免 print 或子进程脚本因 None 报错。
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    if os.name == "nt":
        try:
            import ctypes

            if ctypes.windll.kernel32.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
                if sys.stdout is None:
                    sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
                if sys.stderr is None:
                    sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        except Exception:
            pass
    if sys.stdout is None:
        try:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        except Exception:
            pass
    if sys.stderr is None:
        try:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")
        except Exception:
            pass


if __name__ == "__main__":
    _ensure_std_streams()
    # PyInstaller 冻结 exe 内执行外部脚本（bake_s5l_gx9.py / policy 脚本）的内部入口：
    #   gx9工具.exe --internal-run-script <script.py> [args...]
    if len(sys.argv) >= 3 and sys.argv[1] == "--internal-run-script":
        import runpy

        _script = Path(sys.argv[2]).resolve()
        sys.argv = [str(_script), *sys.argv[3:]]
        _sp = str(_script.parent)
        if _sp not in sys.path:
            sys.path.insert(0, _sp)
        runpy.run_path(str(_script), run_name="__main__")
        sys.exit(0)
    from gx9tool.cli import main

    sys.exit(main())
