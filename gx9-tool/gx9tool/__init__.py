# -*- coding: utf-8 -*-
"""gx9工具 —— DC-GX9 / GX7 Mark III（MC282）NOVA GX9 部署助手（初版）。

只依赖 Python 3.10+ 标准库（tkinter 仅 GUI 需要）。
"""

APP_NAME = "gx9工具"
APP_TITLE = "gx9工具 — GX9 NOVA 部署助手（初版）"
VERSION = "0.1.0"

#: 本工具只面向的机型与官方固件基线（见仓库 README / docs/operations/nova-gx9-migration.md）
TARGET_MODEL = "DC-GX9 / GX7 Mark III (MC282)"
TARGET_FIRMWARE = "官方固件 v1.5 (0x0151)"

__all__ = ["APP_NAME", "APP_TITLE", "VERSION", "TARGET_MODEL", "TARGET_FIRMWARE"]
