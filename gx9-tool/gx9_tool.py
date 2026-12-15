#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gx9工具 入口：无子命令启动 GUI，有子命令走同源 CLI。

用法：
    python gx9-tool/gx9_tool.py                 # 图形界面
    python gx9-tool/gx9_tool.py --help          # 命令行帮助
    python gx9-tool/gx9_tool.py selftest        # 离线自检
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

if __name__ == "__main__":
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
