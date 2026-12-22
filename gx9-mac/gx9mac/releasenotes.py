# -*- coding: utf-8 -*-
"""内置更新日志资源：按 "## 版本 · 标题" 分块，供工具箱/说明窗口按版本查看。"""

from __future__ import annotations

from . import assets

MISSING_TEXT = "内置更新日志资源缺失，请重新下载完整的应用。"


def load_raw() -> str:
    try:
        return assets.asset_bytes("changelog.txt").decode("utf-8-sig", errors="replace")
    except Exception:  # noqa: BLE001
        return ""


def _fallback() -> dict:
    return {"version": "更新日志", "heading": "NOVA GX9 更新日志", "body": MISSING_TEXT,
            "text": "NOVA GX9 更新日志\n" + MISSING_TEXT}


def read_intro() -> tuple[str, list[dict]]:
    entries: list[dict] = []
    raw = load_raw()
    if not raw:
        entries.append(_fallback())
        return "NOVA GX9 版本更新日志", entries
    intro_lines: list[str] = []
    current = None
    body: list[str] = []
    for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        trim = line.strip()
        if trim.startswith("## "):
            if current is not None:
                current["body"] = "\n".join(body).strip()
                current["text"] = current["heading"] + "\n" + current["body"]
                entries.append(current)
            current = {"heading": trim[3:].strip(), "version": "", "body": "", "text": ""}
            dot = current["heading"].find(" · ")
            current["version"] = current["heading"][:dot] if dot > 0 else current["heading"]
            body = []
        elif current is None:
            if trim:
                intro_lines.append(trim)
        else:
            if body or trim:
                body.append(line)
    if current is not None:
        current["body"] = "\n".join(body).strip()
        current["text"] = current["heading"] + "\n" + current["body"]
        entries.append(current)
    if not entries:
        entries.append(_fallback())
    return "\n".join(intro_lines).strip(), entries


def all_entries() -> list[dict]:
    _intro, entries = read_intro()
    return entries
