#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gx9工具 入口：无子命令启动 GUI，有子命令走同源 CLI。

用法：
    python gx9-tool/gx9_tool.py                 # 图形界面
    python gx9-tool/gx9_tool.py --help          # 命令行帮助
    python gx9-tool/gx9_tool.py selftest        # 离线自检
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from gx9tool.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
