# -*- coding: utf-8 -*-
"""工具内部异常类型。"""

from __future__ import annotations


class Gx9ToolError(Exception):
    """可预期的、面向用户的错误。"""


class SafetyError(Gx9ToolError):
    """被安全护栏拒绝（卷不合法、路径越界、缺少确认、校验不通过等）。"""


class ConfirmationError(Gx9ToolError):
    """缺少用户明确确认（危险操作未被确认）。"""


class ExternalToolError(Gx9ToolError):
    """外部辅助脚本（bake_s5l_gx9.py / gx9_setpolicy.py）失败。"""

    def __init__(self, message: str, *, stage: str = "", detail: str = ""):
        super().__init__(message)
        self.stage = stage
        self.detail = detail
