# -*- coding: utf-8 -*-
"""写卡安全层：卷身份绑定、只读写入前检查、事务自动备份/回滚/恢复、路径白名单。

行为对齐 gx9-win/src/Core/Safety.cs：
  * 写卡前不向 SD 卡写任何探测文件；
  * 每次写入/删除前自动把旧文件备份到「文稿/NOVA-GX9 备份/自动备份」；
  * 逐项读回 SHA-256 校验，失败自动回滚；
  * 只允许白名单路径，拒绝 SD 卡根以外的路径。
"""

from __future__ import annotations

import os
import re
import shutil
import time
from pathlib import Path

from . import consts, lut
from . import volumes
from .fsutil import (
    ToolError, copy_verify, documents_new, ensure_dir, equals_hash, safe_name,
    sha256_bytes, sha256_file, stamp,
)

_WHITELIST_ROOT = {
    "GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9__V15.BIN", "GX7M3V15.BIN",
    "GX9F.TXT", "GX9A.TXT", "GX9U.TXT", "GX9CFG.BIN",
}
_WHITELIST_ROOT |= {x.upper() for x in consts.LEGACY_FILES}
_LUT_NAME_RE = re.compile(r"^([1-9]|[1-5][0-9]|6[0-4])\.S5L$", re.IGNORECASE)


class VolumeIdentity:
    """可写 SD 卡的身份（UUID / 文件系统 / 容量 / 是否可移动）。"""

    def __init__(self, root="", label="", fs_type="", uuid="", total=0, removable=True, device="", bus=""):
        self.root = root
        self.label = label
        self.fs_type = fs_type
        self.uuid = uuid or ""
        self.total = int(total or 0)
        self.removable = bool(removable)
        self.device = device or ""
        self.bus = bus or ""

    @classmethod
    def from_volume(cls, v: volumes.VolumeInfo) -> "VolumeIdentity":
        return cls(root=v.root, label=v.label, fs_type=v.fs_type, uuid=v.uuid,
                   total=v.total, removable=v.removable, device=v.device, bus=v.bus)

    @classmethod
    def read(cls, path: str | Path):
        v = volumes.probe(path)
        return cls.from_volume(v) if v is not None else None

    def matches(self, other: "VolumeIdentity | None") -> bool:
        if other is None:
            return False
        if self.uuid and other.uuid and self.uuid.lower() != other.uuid.lower():
            return False
        if (self.fs_type or "").upper() != (other.fs_type or "").upper():
            return False
        if self.total and other.total and self.total != other.total:
            return False
        if bool(self.removable) != bool(other.removable):
            return False
        return True

    def assert_still(self, path: str | Path) -> None:
        cur = VolumeIdentity.read(path)
        if cur is None or not self.matches(cur):
            raise ToolError("SD 卡身份发生变化（卷标识/格式/容量不一致），已停止写卡。")


class CardGuard:
    """完全只读的写卡前检查：不向 SD 卡写任何探测文件。"""

    @staticmethod
    def can_write(root: str | Path) -> tuple[bool, str]:
        try:
            if not os.path.isdir(str(root)):
                return False, "读不到 SD 卡根目录。"
            vol, reason = volumes.probe_with_reason(root)
            if vol is None:
                return False, reason or "只接受 FAT32/exFAT 的可移动 SD 卡（拒绝固定硬盘、系统盘或其他格式）。"
            if volumes.is_readonly_mount(root):
                return False, "SD 卡当前是只读的（可能写保护或未正确挂载）。"
            if volumes.free_bytes(root) < 5 * 1024 * 1024:
                return False, "SD 卡剩余空间不足 5 MB。"
            return True, ""
        except Exception as ex:  # noqa: BLE001
            return False, str(ex)


class TxEntry:
    def __init__(self, rel="", existed=False, size=0, sha="", backup_file=""):
        self.rel = rel
        self.existed = existed
        self.size = size
        self.sha = sha
        self.backup_file = backup_file


_TX_ROOT_OVERRIDE = ""


def set_tx_root_override(path: str | Path | None) -> None:
    """离线自测时把事务备份目录改到临时目录；传 None 恢复默认。"""
    global _TX_ROOT_OVERRIDE
    _TX_ROOT_OVERRIDE = str(path) if path else ""


class CardTx:
    """写卡事务：写前自动备份旧文件、逐项读回校验、失败自动回滚；保留可恢复清单。"""

    def __init__(self, root, tx_dir, purpose, volume: VolumeIdentity):
        self.root = str(root)
        self.dir = tx_dir
        self.purpose = purpose
        self.volume = volume
        self.entries: list[TxEntry] = []
        self.committed = False
        self.rolled_back = False

    # ---------------------------------------------------------------- 静态工具

    @staticmethod
    def tx_root() -> Path:
        if _TX_ROOT_OVERRIDE:
            return Path(_TX_ROOT_OVERRIDE)
        return documents_new() / "自动备份"

    @staticmethod
    def is_whitelisted(rel: str) -> bool:
        if not rel:
            return False
        r = str(rel).replace("\\", "/").strip()
        if r.startswith("/") or ".." in r or ":" in r:
            return False
        parts = r.split("/")
        if len(parts) == 1:
            return parts[0].upper() in _WHITELIST_ROOT
        if len(parts) == 2 and parts[0].upper() == "LUTS":
            name = parts[1]
            if name.lower() == "s5l.txt":
                return True
            # 旧 .S5L 仅用于历史自动备份的恢复（固件仍兼容读取，但新写入只生成 .cube）。
            if _LUT_NAME_RE.match(name):
                return True
            # 直接 .cube：任意文件名（固件规则：最长 55 字节、非隐藏、以 .cube/.CUB 结尾）。
            return lut.is_valid_card_name(name)
        return False

    @staticmethod
    def _normalize_rel(rel: str) -> str:
        r = (rel or "").replace("\\", "/").strip()
        while r.startswith("/"):
            r = r[1:]
        return r

    def _resolve(self, rel: str) -> Path:
        norm = self._normalize_rel(rel)
        if not self.is_whitelisted(norm):
            raise ToolError("拒绝写入不在白名单内的路径：" + str(rel))
        root_p = Path(self.root).resolve()
        dest = (root_p / norm).resolve()
        try:
            common = os.path.commonpath([str(root_p), str(dest)])
        except ValueError:
            common = ""
        if common != str(root_p):
            raise ToolError("拒绝写入 SD 卡根目录之外的路径：" + str(rel))
        return root_p / norm

    @staticmethod
    def begin(root: str | Path, purpose: str) -> "CardTx":
        if not os.path.isdir(str(root)):
            raise ToolError("读不到 SD 卡根目录：%s" % root)
        vol = volumes.probe(root)
        if vol is None:
            _v, reason = volumes.probe_with_reason(root)
            raise ToolError(reason or "只接受 FAT32/exFAT 的可移动 SD 卡（拒绝固定硬盘、系统盘或其他格式）。")
        tx_dir = CardTx.tx_root() / (stamp() + "-" + os.urandom(2).hex() + " " + safe_name(purpose))
        ensure_dir(tx_dir)
        tx = CardTx(root, str(tx_dir), purpose, VolumeIdentity.from_volume(vol))
        tx.save("open")
        return tx

    # ---------------------------------------------------------------- 清单

    @property
    def _manifest_path(self) -> Path:
        return Path(self.dir) / "tx.txt"

    def save(self, state: str) -> None:
        try:
            ensure_dir(self.dir)
            lines = [
                "version=1",
                "platform=mac",
                "state=" + state,
                "purpose=" + self.purpose.replace("\r", " ").replace("\n", " "),
                "created=" + time.strftime("%Y-%m-%d %H:%M:%S"),
                "root=" + self.root,
                "serial=" + (self.volume.uuid or ""),
                "device=" + (self.volume.device or ""),
                "label=" + (self.volume.label or ""),
                "format=" + (self.volume.fs_type or ""),
                "total=%d" % self.volume.total,
                "removable=" + ("1" if self.volume.removable else "0"),
            ]
            for e in self.entries:
                lines.append("entry=%s|%d|%s|%s|%s" % (
                    "1" if e.existed else "0", e.size, e.sha, e.backup_file, e.rel))
            Path(self._manifest_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass

    # ---------------------------------------------------------------- 写前备份 / 写入 / 删除

    def backup_for(self, rel: str) -> None:
        norm = self._normalize_rel(rel)
        if not self.is_whitelisted(norm):
            raise ToolError("拒绝备份/写入不在白名单内的路径：" + str(rel))
        for old in self.entries:
            if old.rel.lower() == norm.lower():
                return
        self.volume.assert_still(self.root)
        dest = self._resolve(norm)
        e = TxEntry(rel=norm)
        if dest.is_file():
            e.existed = True
            e.size = dest.stat().st_size
            e.sha = sha256_file(dest)
            e.backup_file = "%03d_%s" % (len(self.entries), dest.name)
            copy_verify(dest, Path(self.dir) / e.backup_file)
        self.entries.append(e)
        self.save("open")

    def write_bytes(self, rel: str, data: bytes) -> bool:
        norm = self._normalize_rel(rel)
        dest = self._resolve(norm)
        sha = sha256_bytes(data)
        if dest.is_file() and dest.stat().st_size == len(data) and equals_hash(sha256_file(dest), sha):
            return False
        self.backup_for(norm)
        self.volume.assert_still(self.root)
        ensure_dir(dest.parent)
        with open(dest, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        self.volume.assert_still(self.root)
        back = sha256_file(dest)
        if not equals_hash(back, sha):
            raise ToolError("写入后校验不一致：" + norm)
        return True

    def write_file(self, rel: str, source_path: str | Path, progress=None) -> str:
        norm = self._normalize_rel(rel)
        src = Path(source_path)
        if not src.is_file():
            raise ToolError("找不到要写入的源文件：%s" % source_path)
        dest = self._resolve(norm)
        src_sha = sha256_file(src)
        if dest.is_file() and equals_hash(sha256_file(dest), src_sha):
            return src_sha
        self.backup_for(norm)
        self.volume.assert_still(self.root)
        sha = copy_verify(src, dest, progress)
        self.volume.assert_still(self.root)
        if not equals_hash(sha, src_sha):
            raise ToolError("写入后校验不一致：" + norm)
        return sha

    def delete(self, rel: str) -> bool:
        norm = self._normalize_rel(rel)
        dest = self._resolve(norm)
        if not dest.is_file():
            return False
        self.backup_for(norm)
        self.volume.assert_still(self.root)
        dest.unlink()
        if dest.exists():
            raise ToolError("删除失败：" + norm)
        self.volume.assert_still(self.root)
        return True

    def commit(self) -> None:
        self.volume.assert_still(self.root)
        self.committed = True
        self.save("committed")

    def rollback(self) -> list[str]:
        errors: list[str] = []
        for e in reversed(self.entries):
            try:
                dest = self._resolve(e.rel)
                if e.existed:
                    bk = Path(self.dir) / e.backup_file
                    if not bk.is_file():
                        raise ToolError("找不到备份文件：" + e.backup_file)
                    copy_verify(bk, dest)
                elif dest.exists():
                    dest.unlink()
            except Exception as ex:  # noqa: BLE001
                errors.append("%s：%s" % (e.rel, ex))
        try:
            self.volume.assert_still(self.root)
        except Exception as ex:  # noqa: BLE001
            errors.append(str(ex))
        self.rolled_back = True
        self.save("rolledback" if not errors else "rollback_failed")
        return errors

    # ---------------------------------------------------------------- 读取 / 恢复

    @staticmethod
    def _read_key_values(manifest: Path):
        entries: list[str] = []
        kv: dict[str, str] = {}
        if not manifest.is_file():
            return kv, entries
        for raw in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
            if not raw:
                continue
            if raw.startswith("entry="):
                entries.append(raw[len("entry="):])
                continue
            if "=" in raw:
                k, v = raw.split("=", 1)
                if k:
                    kv[k.strip().lower()] = v
        return kv, entries

    @staticmethod
    def _read_info(tx_dir: str | Path) -> dict | None:
        mf = Path(tx_dir) / "tx.txt"
        if not mf.is_file():
            return None
        kv, entries = CardTx._read_key_values(mf)
        if "state" not in kv:
            return None
        return {
            "dir": str(tx_dir),
            "purpose": kv.get("purpose", ""),
            "state": kv.get("state", ""),
            "created": kv.get("created", ""),
            "root": kv.get("root", ""),
            "uuid": kv.get("serial", ""),
            "device": kv.get("device", ""),
            "fmt": kv.get("format", ""),
            "total": int(kv.get("total", "0") or 0) if kv.get("total", "0").lstrip("-").isdigit() else 0,
            "removable": kv.get("removable", "1") != "0",
            "label": kv.get("label", ""),
            "entry_count": len(entries),
            "platform": kv.get("platform", "win"),
        }

    @staticmethod
    def list_all() -> list[dict]:
        root = CardTx.tx_root()
        out: list[dict] = []
        try:
            if not root.is_dir():
                return out
            dirs = sorted([p for p in root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)
            for d in dirs:
                info = CardTx._read_info(d)
                if info is not None:
                    out.append(info)
        except OSError:
            pass
        return out

    @staticmethod
    def restore(tx_dir: str | Path, card_root: str | Path) -> tuple[bool, str]:
        mf = Path(tx_dir) / "tx.txt"
        if not mf.is_file():
            raise ToolError("备份清单不存在：%s" % mf)
        kv, entry_lines = CardTx._read_key_values(mf)
        saved = VolumeIdentity(
            root=kv.get("root", ""), uuid=kv.get("serial", ""), fs_type=kv.get("format", ""),
            total=int(kv["total"]) if kv.get("total", "").isdigit() else 0,
            removable=kv.get("removable", "1") != "0", label=kv.get("label", ""),
            device=kv.get("device", ""),
        )
        cur_vol = volumes.probe(card_root)
        cur = VolumeIdentity.from_volume(cur_vol) if cur_vol is not None else None
        if cur is None or not saved.matches(cur):
            raise ToolError("当前选择的 SD 卡不是这次备份时的同一张卡（卷标识/格式/容量不一致），已拒绝恢复。")
        entries: list[TxEntry] = []
        for line in entry_lines:
            parts = line.split("|", 4)
            if len(parts) < 5:
                continue
            e = TxEntry(rel=parts[4], existed=(parts[0] == "1"), size=int(parts[1] or 0),
                        sha=parts[2], backup_file=parts[3])
            if not CardTx.is_whitelisted(e.rel):
                raise ToolError("备份清单包含不在白名单内的路径：" + e.rel)
            entries.append(e)
        if not entries:
            return True, "这次备份没有文件改动，无需恢复。"
        # 恢复前先自动备份当前卡内容，避免恢复操作本身不可逆
        try:
            safety = CardTx.begin(card_root, "恢复前自动备份")
            for e in entries:
                safety.backup_for(e.rel)
            safety.commit()
        except Exception as ex:  # noqa: BLE001
            return False, "恢复前自动备份失败，已停止：%s" % ex
        restored = 0
        root_p = Path(card_root).resolve()
        for i in range(len(entries) - 1, -1, -1):
            e = entries[i]
            dest = root_p / e.rel
            try:
                vol_now = volumes.probe(card_root)
                identity_now = VolumeIdentity.from_volume(vol_now) if vol_now is not None else None
                if identity_now is None or not cur.matches(identity_now):
                    raise ToolError("SD 卡身份发生变化，已停止恢复。")
                if e.existed:
                    bk = Path(tx_dir) / e.backup_file
                    if not bk.is_file():
                        raise ToolError("找不到备份文件：" + e.backup_file)
                    ensure_dir(dest.parent)
                    copy_verify(bk, dest)
                    if not equals_hash(sha256_file(dest), e.sha):
                        raise ToolError("恢复后校验不一致：" + e.rel)
                elif dest.exists():
                    dest.unlink()
                restored += 1
            except Exception as ex:  # noqa: BLE001
                return False, ("恢复到第 %d 项失败（%s）：%s\n已恢复 %d 项；恢复前内容已备份到：%s"
                               % (i + 1, e.rel, ex, restored, safety.dir))
        return True, "已恢复 %d 项到 SD 卡：%s\n恢复前内容已备份到：%s" % (restored, card_root, safety.dir)
