# -*- coding: utf-8 -*-
"""向导运行期状态（对齐 gx9-win AppState）。"""

from __future__ import annotations

from . import consts
from .volumes import VolumeInfo


class InstallMode:
    UNSET = 0
    UPGRADE = 1
    FIRST_INSTALL = 2
    PROBE = 3
    RESTORE = 4

    LABELS = {
        UNSET: "未选择",
        UPGRADE: "已解锁机身升级",
        FIRST_INSTALL: "首次安装（原厂未解锁机身）",
        PROBE: "安全探测（按已解锁处理）",
        RESTORE: "恢复原厂（卸载 NOVA）",
    }


class AppState:
    def __init__(self):
        self.mode = InstallMode.UNSET
        self.include_luts = False
        self.disclaimer = False
        self.preview = False

        self.card: VolumeInfo | None = None
        self.backup_dir = ""
        self.last_tx_dir = ""
        self.master_dir = ""
        self.backup_done = False
        self.backup_skipped = False

        self.runtime_written = False
        self.written: list[dict] = []

        self.eeprom_copied = False
        self.policy_verified = False
        self.policy_emitted = False
        self.policy_on_card = False
        self.policy_removed = False

        self.firmware_copied = False
        self.firmware_flashed = False
        self.boot_firmware_path = ""
        self.japan_model = False
        self.firmware_target_name = ""

        self.luts: list[dict] = []

        self.verify_menu = False
        self.verify_lut = False
        self.verify_hud = False

        self.report_path = ""

    @property
    def card_root(self) -> str:
        return self.card.root if self.card is not None else ""

    def add_written(self, path: str, sha: str, name: str | None = None, size: int | None = None) -> None:
        from pathlib import Path
        p = Path(path)
        try:
            st_size = p.stat().st_size if size is None else size
        except OSError:
            st_size = size or 0
        w = {"name": name or p.name, "path": str(path), "size": st_size, "sha": sha}
        for i, old in enumerate(self.written):
            if old["path"].lower() == str(path).lower():
                self.written[i] = w
                return
        self.written.append(w)

    def luts_done(self) -> int:
        return len(self.luts)
