# -*- coding: utf-8 -*-
"""运行期路径与子进程脚本适配（源码运行 / PyInstaller onefile exe 共用）。

冻结（PyInstaller）时的差异：
  * 资源（例如 tools/bake_s5l_gx9.py）被解包在 ``sys._MEIPASS``；
  * ``sys.executable`` 是 exe 本身，不能直接 ``python -I script.py``；
    这时用 ``script_command()`` 生成 ``exe --internal-run-script script.py ...``，
    由 ``gx9_tool.py`` 的入口调用 runpy 执行。
  * 仓库根（用来探测 ``out/`` 资产与兄弟工作树）优先从 exe 所在目录向上查找，
    其次可用 ``GX9TOOL_REPO_ROOT`` 指定。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

__all__ = ["bundle_dir", "repo_root", "script_command"]


def bundle_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        return Path(meipass) if meipass else Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def repo_root() -> Path:
    env = os.environ.get("GX9TOOL_REPO_ROOT", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        for cand in (exe_dir, *exe_dir.parents):
            if (cand / "out").is_dir() or (cand / "tools" / "bake_s5l_gx9.py").is_file():
                return cand
        return exe_dir
    return Path(__file__).resolve().parents[2]


def script_command(script: str | Path, args: list[str] | tuple[str, ...] = ()) -> list[str]:
    """构建执行外部 Python 脚本的命令（冻结 exe 中经内部 runner）。"""
    script_s = str(Path(script))
    tail = [str(a) for a in args]
    if getattr(sys, "frozen", False):
        return [sys.executable, "--internal-run-script", script_s, *tail]
    return [sys.executable, "-I", script_s, *tail]
