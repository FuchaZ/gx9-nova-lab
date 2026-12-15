# -*- coding: utf-8 -*-
"""日志与脱敏。

约定（见 README 安全护栏）：
  * 日志只记录文件名 / 大小 / SHA-256 / 阶段 / 结果，绝不记录 EEPROM 备份或三件套 TXT 的内容；
  * 路径中的 Windows 用户名脱敏为 ``<user>``；
  * 任何看起来像 EEPROM 数据行的文本在写入日志前被替换为占位符；
  * 默认日志目录在用户缓存（%LOCALAPPDATA%\\gx9tool\\logs），不写进仓库。
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import threading
from pathlib import Path
from typing import Callable, Optional

__all__ = [
    "NullLogger",
    "ToolLogger",
    "default_data_dir",
    "default_log_dir",
    "default_backup_root",
    "redact",
    "sanitize_eeprom_text",
    "utc_stamp",
    "make_logger",
]

_LOCK = threading.Lock()

_USER_PATH_RE = re.compile(r"(?i)([a-z]:[\\/]+users[\\/]+)([^\\/\s\"']+)")
_HOME_PATH_RE = re.compile(r"(?i)(/home/)([^/\s\"']+)")
_EEPROM_ROW_RE = re.compile(r"^\s*H[0-9A-Fa-f]{1,4}\s+(?:[0-9A-Fa-f]{4}\s*,\s*){4,}")
_LABEL_ROW_RE = re.compile(r"^\s*L0\s+L1\s+L2\s+L3\b")


def sanitize_eeprom_text(text: str) -> str:
    """把任何像 EEPROM dump 的数据行替换掉（只保留非数据行）。"""
    if not text:
        return ""
    out: list[str] = []
    for line in str(text).splitlines():
        if _EEPROM_ROW_RE.match(line) or _LABEL_ROW_RE.match(line):
            out.append("[EEPROM 数据行已脱敏]")
        else:
            out.append(line)
    return "\n".join(out)


def redact(text: str) -> str:
    """日志脱敏：用户名路径 + EEPROM 数据行。SHA-256 会保留（校验需要）。"""
    if text is None:
        return ""
    s = str(text)
    s = _USER_PATH_RE.sub(lambda m: m.group(1) + "<user>", s)
    s = _HOME_PATH_RE.sub(lambda m: m.group(1) + "<user>", s)
    s = sanitize_eeprom_text(s)
    return s


def utc_stamp(when: Optional[_dt.datetime] = None) -> str:
    d = when or _dt.datetime.now(_dt.timezone.utc)
    return d.astimezone(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _env_dir(var: str, fallback: Path) -> Path:
    v = os.environ.get(var, "").strip()
    return Path(v) if v else fallback


def default_data_dir() -> Path:
    """用户级数据目录（不写仓库）。GX9TOOL_DATA_DIR 可覆盖。"""
    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        return _env_dir("GX9TOOL_DATA_DIR", Path(local) / "gx9tool")
    base = os.environ.get("XDG_DATA_HOME", "").strip()
    if base:
        return _env_dir("GX9TOOL_DATA_DIR", Path(base) / "gx9tool")
    return _env_dir("GX9TOOL_DATA_DIR", Path.home() / ".local" / "share" / "gx9tool")


def default_log_dir() -> Path:
    return _env_dir("GX9TOOL_LOG_DIR", default_data_dir() / "logs")


def default_backup_root() -> Path:
    """电脑端事务备份/母版备份根目录。GX9TOOL_BACKUP_ROOT 可覆盖（GUI/CLI 也可显式传）。"""
    return _env_dir("GX9TOOL_BACKUP_ROOT", default_data_dir() / "backups")


class NullLogger:
    """空日志器（测试/静默用）。"""

    def info(self, msg: str) -> None:  # noqa: D401
        return None

    def warn(self, msg: str) -> None:
        return None

    def error(self, msg: str) -> None:
        return None


class ToolLogger(NullLogger):
    """文件日志 + 可选回调（GUI 日志页 / CLI 输出）。

    线程安全：内部用锁串行写文件。文件按天一个：gx9tool-YYYYMMDD.log。
    """

    def __init__(self, log_dir: Optional[Path] = None, sink: Optional[Callable[[str, str], None]] = None):
        self.log_dir = Path(log_dir) if log_dir is not None else default_log_dir()
        self.sink = sink
        self._fh = None
        self._path: Optional[Path] = None
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            day = _dt.datetime.now().strftime("%Y%m%d")
            self._path = self.log_dir / f"gx9tool-{day}.log"
            self._fh = open(self._path, "a", encoding="utf-8", newline="\n")
        except OSError:
            self._fh = None

    @property
    def path(self) -> Optional[Path]:
        return self._path

    def _emit(self, level: str, msg: str) -> None:
        line = redact(msg)
        rec = f"{_dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} [{level}] {line}"
        with _LOCK:
            if self._fh is not None:
                try:
                    self._fh.write(rec + "\n")
                    self._fh.flush()
                except OSError:
                    pass
        if self.sink is not None:
            try:
                self.sink(level, line)
            except Exception:  # GUI 回调异常不能影响主流程
                pass

    def info(self, msg: str) -> None:
        self._emit("信息", msg)

    def warn(self, msg: str) -> None:
        self._emit("警告", msg)

    def error(self, msg: str) -> None:
        self._emit("错误", msg)

    def close(self) -> None:
        with _LOCK:
            if self._fh is not None:
                try:
                    self._fh.close()
                finally:
                    self._fh = None


def make_logger(log_dir: Optional[Path] = None, sink: Optional[Callable[[str, str], None]] = None,
                enabled: bool = True):
    if not enabled:
        return NullLogger()
    try:
        return ToolLogger(log_dir=log_dir, sink=sink)
    except Exception:
        return NullLogger()
