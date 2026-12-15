# -*- coding: utf-8 -*-
"""SD 卡写卡事务引擎（只通过明确的 ``VolumeTarget`` 操作；离线可用假卷测试）。

护栏（与 README 一致）：
  * 只接受可移动磁盘（D:–Z:、FAT32/exFAT），拒绝固定盘/系统盘/网络盘；
  * 只允许白名单路径：卡根运行文件、EEPROM 三件套、引导/官方固件包名、
    ``LUTS/<1..64>.S5L``、``LUTS/S5L.TXT`` 与旧 navv 清理名单；拒绝符号链接/junction/重解析点；
  * 写前把将被覆盖/删除的卡文件备份到电脑端（本地固定磁盘、不能在目标卡内），并在卡根放
    ``GX9TOOL.TMP`` 事务标记；写后全量读回校验；任何失败自动回滚；
  * 卷身份（盘符/卷标/文件系统/序列号/总容量）在写前、每次改动前、读回前复核。

卡根内部临时名（FAT 8.3 合法）：事务标记 ``GX9TOOL.TMP``、暂存目录 ``GX9TMP``。
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from . import assets, winvol
from .errors import ConfirmationError, Gx9ToolError, SafetyError
from .logutil import NullLogger, utc_stamp

__all__ = [
    "MARKER_NAME",
    "STAGE_DIR_NAME",
    "ROOT_WRITABLE",
    "LEGACY_CLEANUP",
    "EEPROM_TRIO",
    "PRESERVED",
    "LUTS_RE",
    "LUTS_NAME_RE",
    "LUTS_MANIFEST",
    "VolumeTarget",
    "FileState",
    "FileAction",
    "PreviewRow",
    "CardPlan",
    "TransactionResult",
    "normalize_rel",
    "is_writable_rel",
    "is_deletable_rel",
    "assert_writable_rel",
    "assert_deletable_rel",
    "target_path",
    "snapshot",
    "candidate_rels",
    "build_plan",
    "preview_plan",
    "commit",
    "restore_from_backup",
    "latest_backup_dir",
    "list_backup_dirs",
    "load_transaction",
]

MARKER_NAME = "GX9TOOL.TMP"
STAGE_DIR_NAME = "GX9TMP"
BACKUP_BEFORE_DIR = "before"

ROOT_WRITABLE = frozenset({
    "GX9LDR.BIN", "NOVAUI.BIN", "NOVALUTS.BIN", "GX9__V15.bin",
    "GX9F.TXT", "GX9A.TXT", "GX9U.TXT",
})
LEGACY_CLEANUP = (
    "NOVAHOLD.CFG", "NOVAHOLD.LOG", "NOVALANG.BIN",
    "NOVAUI.CFG", "NOVAUI.LUT", "GX9BOOT.RUN", "NOVADBG.TXT",
)
EEPROM_TRIO = ("GX9F.TXT", "GX9A.TXT", "GX9U.TXT")
PRESERVED = ("GX9CFG.BIN",)

LUTS_MANIFEST = "LUTS/S5L.TXT"
LUTS_NAME_RE = re.compile(r"^(?:[1-9]|[1-5][0-9]|6[0-4])\.S5L$")
LUTS_RE = re.compile(r"^LUTS/(?:[1-9]|[1-5][0-9]|6[0-4])\.S5L$")

_LEGACY_UPPER = {n.upper(): n for n in LEGACY_CLEANUP}
_ROOT_CANDIDATE_UPPER = {
    n.upper(): n for n in (set(ROOT_WRITABLE) | set(LEGACY_CLEANUP) | set(EEPROM_TRIO) | set(PRESERVED))
}
_RESERVED_DOS = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_REPARSE_POINT_ATTR = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
_NULL_LOG = NullLogger()


# --------------------------------------------------------------------------- 卷目标


@dataclass
class VolumeTarget:
    """一个可写卡目标。``probe`` 用于写前/写中/写后复核卷身份（测试可注入假探测函数）。"""

    info: winvol.VolumeInfo
    probe: Optional[Callable[[str], Optional[winvol.VolumeInfo]]] = None

    def __post_init__(self) -> None:
        if self.probe is None:
            self.probe = winvol.probe_root

    @property
    def root(self) -> Path:
        return Path(self.info.root)

    def reprobe(self) -> winvol.VolumeInfo:
        cur = self.probe(self.info.root)  # type: ignore[misc]
        if cur is None:
            raise SafetyError("目标卷不可读（SD 卡被拔出、读卡器断开或盘符已变化），已中止")
        if cur.identity() != self.info.identity():
            raise SafetyError("目标卡身份发生变化（盘符/卷标/文件系统/序列号/容量不一致），已中止")
        return cur


# --------------------------------------------------------------------------- 路径与白名单


def normalize_rel(rel: str) -> str:
    """规范化卡内相对路径并拒绝越界/非法名。只返回正斜杠相对路径。"""
    if not isinstance(rel, str) or not rel.strip():
        raise SafetyError("空路径不在白名单内")
    r = rel.replace("\\", "/")
    if r.startswith("/") or re.match(r"^[A-Za-z]:", r):
        raise SafetyError(f"只允许 SD 卡根下的相对路径：{rel!r}")
    out: list[str] = []
    for part in r.split("/"):
        if part in ("", ".", ".."):
            raise SafetyError(f"路径包含越界/空组件：{rel!r}")
        if any(ch in part for ch in '<>:"|?*') or any(ord(ch) < 32 for ch in part):
            raise SafetyError(f"路径包含非法字符：{rel!r}")
        if part != part.rstrip(" ."):
            raise SafetyError(f"路径以空格或点结尾：{rel!r}")
        stem = part.split(".", 1)[0].upper()
        if stem in _RESERVED_DOS:
            raise SafetyError(f"路径是 Windows 保留设备名：{rel!r}")
        out.append(part)
    return "/".join(out)


def is_writable_rel(rel: str) -> bool:
    try:
        r = normalize_rel(rel)
    except SafetyError:
        return False
    return r in ROOT_WRITABLE or bool(LUTS_RE.match(r)) or r == LUTS_MANIFEST


def is_deletable_rel(rel: str) -> bool:
    try:
        r = normalize_rel(rel)
    except SafetyError:
        return False
    return (
        r.upper() in _LEGACY_UPPER
        or r in EEPROM_TRIO
        or r == "GX9__V15.bin"
        or bool(LUTS_RE.match(r))
        or r == LUTS_MANIFEST
    )


def assert_writable_rel(rel: str) -> str:
    r = normalize_rel(rel)
    if not is_writable_rel(r):
        raise SafetyError(f"不在可写白名单内：{rel!r}")
    return r


def assert_deletable_rel(rel: str) -> str:
    r = normalize_rel(rel)
    if not is_deletable_rel(r):
        raise SafetyError(f"不在可删除白名单内：{rel!r}")
    return r


def _is_reparse_stat(st: os.stat_result) -> bool:
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & _REPARSE_POINT_ATTR)


def _is_reparse_path(path: Path) -> bool:
    try:
        return _is_reparse_stat(os.lstat(path))
    except OSError:
        return False


def target_path(root: str | Path, rel: str) -> Path:
    """把白名单相对路径解析为卡内绝对路径；沿途拒绝符号链接/junction/重解析点。"""
    r = normalize_rel(rel)
    rootp = Path(root)
    cur = rootp
    parts = r.split("/")
    for idx, part in enumerate(parts):
        cur = cur / part
        if os.path.lexists(cur):
            try:
                st = os.lstat(cur)
            except OSError as exc:
                raise SafetyError(f"无法检查路径组件 {r!r}：{exc}") from exc
            if _is_reparse_stat(st):
                raise SafetyError(f"拒绝符号链接/junction/重解析点：{r!r}")
        else:
            break
    abs_root = os.path.abspath(str(rootp))
    abs_out = os.path.abspath(str(rootp.joinpath(*parts)))
    try:
        if os.path.normcase(os.path.commonpath([abs_root, abs_out])) != os.path.normcase(abs_root):
            raise SafetyError(f"路径越界：{rel!r}")
    except ValueError as exc:
        raise SafetyError(f"路径越界：{rel!r}") from exc
    return rootp.joinpath(*parts)


def _is_under(parent: str | Path, child: str | Path) -> bool:
    p = os.path.abspath(str(parent))
    c = os.path.abspath(str(child))
    try:
        return os.path.normcase(os.path.commonpath([p, c])) == os.path.normcase(p)
    except ValueError:
        return False


# --------------------------------------------------------------------------- 快照


@dataclass(frozen=True)
class FileState:
    exists: bool
    size: Optional[int] = None
    sha256: Optional[str] = None


@dataclass
class FileAction:
    rel: str
    kind: str                       # "write" | "delete"
    source: Optional[Path] = None   # write 的本地源文件
    sha256: Optional[str] = None    # write 后期望哈希
    size: Optional[int] = None
    reason: str = ""


@dataclass
class PreviewRow:
    rel: str
    kind: str                       # write | delete
    operation: str                  # 新增 | 替换 | 删除
    size: Optional[int]
    sha256: Optional[str]
    old_size: Optional[int]
    old_sha256: Optional[str]
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "rel": self.rel, "kind": self.kind, "operation": self.operation,
            "size": self.size, "sha256": self.sha256,
            "old_size": self.old_size, "old_sha256": self.old_sha256,
            "reason": self.reason,
        }


@dataclass
class CardPlan:
    target: VolumeTarget
    actions: list[FileAction] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_noop(self) -> bool:
        return not self.actions


@dataclass
class TransactionResult:
    ok: bool
    stage: str
    message: str
    backup_dir: Optional[Path] = None
    tx_id: str = ""
    rolled_back: bool = False
    card_untouched: bool = True
    error: str = ""
    rollback_errors: list[str] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)
    restore_of: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "stage": self.stage,
            "message": self.message,
            "backup_dir": str(self.backup_dir) if self.backup_dir else None,
            "tx_id": self.tx_id,
            "rolled_back": self.rolled_back,
            "card_untouched": self.card_untouched,
            "error": self.error,
            "rollback_errors": list(self.rollback_errors),
            "actions": list(self.actions),
            "restore_of": self.restore_of,
        }


def _file_state(path: Path) -> FileState:
    try:
        if not path.exists() or not path.is_file():
            return FileState(False)
        size = path.stat().st_size
        return FileState(True, size, assets.sha256_file(path))
    except OSError:
        return FileState(False)


def candidate_rels(root: str | Path) -> list[str]:
    """列出卡上所有与白名单/保留名单相关的文件（规范名）；供快照与读回校验。"""
    rootp = Path(root)
    out: list[str] = []
    try:
        entries = list(rootp.iterdir())
    except OSError:
        return out
    for p in entries:
        if _is_reparse_path(p):
            continue
        if p.is_file():
            canon = _ROOT_CANDIDATE_UPPER.get(p.name.upper())
            if canon:
                out.append(canon)
    luts = rootp / "LUTS"
    if luts.is_dir() and not _is_reparse_path(luts):
        try:
            for p in luts.iterdir():
                if _is_reparse_path(p) or not p.is_file():
                    continue
                u = p.name.upper()
                if u == "S5L.TXT":
                    out.append(LUTS_MANIFEST)
                elif LUTS_NAME_RE.match(u):
                    out.append("LUTS/" + u)
        except OSError:
            pass
    return sorted(set(out))


def snapshot(root: str | Path, rels: Iterable[str]) -> dict[str, FileState]:
    out: dict[str, FileState] = {}
    for rel in rels:
        try:
            p = target_path(root, rel)
        except SafetyError:
            out[normalize_rel(rel)] = FileState(False)
            continue
        out[normalize_rel(rel)] = _file_state(p)
    return out


# --------------------------------------------------------------------------- 计划


def _assert_backup_root(backup_root: Path, target: VolumeTarget) -> None:
    winvol.assert_local_fixed_path(backup_root)
    if _is_under(target.root, backup_root):
        raise SafetyError("备份目录不能放在目标 SD 卡内，请选电脑本地固定磁盘上的目录")
    bdrive = winvol.drive_of_path(backup_root)
    if bdrive and target.info.drive and bdrive.upper() == target.info.drive.upper():
        raise SafetyError(f"备份目录与目标卡在同一盘符（{bdrive}），请换到电脑本地固定磁盘")


def build_plan(
    target: VolumeTarget,
    writes: Optional[dict[str, Path]] = None,
    deletes: Optional[Iterable[str]] = None,
    *,
    notes: Optional[Iterable[str]] = None,
    warnings: Optional[Iterable[str]] = None,
    internal_restore: bool = False,
    allow_existing_marker: bool = False,
) -> CardPlan:
    """构建写卡计划（只读）：校验白名单、卷、源文件哈希、卡上差异和剩余空间。

    内容已一致的文件/本就不存在的删除项会被跳过并记入 ``notes``。
    """
    winvol.assert_writable_volume(target.info)
    root = target.root
    target.reprobe()
    marker = target_path(root, MARKER_NAME)
    if marker.exists() and not allow_existing_marker:
        raise SafetyError(
            f"卡根存在未完成的写卡事务标记 {MARKER_NAME}；请先用 restore-last 从备份恢复，"
            "或手工核对备份目录后再操作"
        )
    notes_l = list(notes or [])
    warnings_l = list(warnings or [])
    actions: list[FileAction] = []
    seen: set[str] = set()

    for raw_rel, src in (writes or {}).items():
        if internal_restore:
            rel = normalize_rel(raw_rel)
            if not (is_writable_rel(rel) or is_deletable_rel(rel)):
                raise SafetyError(f"不在可写白名单内：{raw_rel!r}")
        else:
            rel = assert_writable_rel(raw_rel)
        if rel in seen:
            raise SafetyError(f"写卡计划中路径重复：{rel}")
        seen.add(rel)
        src_p = Path(src)
        if not src_p.is_file():
            raise SafetyError(f"源文件不存在或不是普通文件：{src_p}")
        if _is_under(root, src_p):
            raise SafetyError(f"源文件不能来自目标 SD 卡自身：{src_p}")
        size = src_p.stat().st_size
        digest = assets.sha256_file(src_p)
        tp = target_path(root, rel)
        cur = _file_state(tp)
        if cur.exists and cur.size == size and cur.sha256 == digest:
            notes_l.append(f"{rel}: 卡上内容已一致，跳过")
            continue
        actions.append(FileAction(rel=rel, kind="write", source=src_p, sha256=digest, size=size,
                                  reason="写入/替换"))

    for raw_rel in (deletes or []):
        rel = normalize_rel(raw_rel)
        if not (is_deletable_rel(rel) or (internal_restore and is_writable_rel(rel))):
            raise SafetyError(f"不在可删除白名单内：{raw_rel!r}")
        if rel in seen:
            raise SafetyError(f"同一路径既写入又删除：{rel}")
        seen.add(rel)
        tp = target_path(root, rel)
        cur = _file_state(tp)
        if not cur.exists:
            notes_l.append(f"{rel}: 卡上不存在，跳过删除")
            continue
        actions.append(FileAction(rel=rel, kind="delete", reason="删除/清理"))

    total_new = sum((a.size or 0) for a in actions if a.kind == "write")
    need = total_new + 2 * 1024 * 1024  # 暂存副本 + 余量
    if target.info.free_bytes < need:
        raise SafetyError(
            f"SD 卡剩余空间不足：需要约 {need:,} B（新文件 {total_new:,} B + 2 MiB 余量），"
            f"当前剩余 {target.info.free_bytes:,} B"
        )
    return CardPlan(target=target, actions=actions, notes=notes_l, warnings=warnings_l)


def preview_plan(plan: CardPlan) -> tuple[list[PreviewRow], dict]:
    """只读预览：返回逐文件改动清单与卷信息。"""
    target = plan.target
    winvol.assert_writable_volume(target.info)
    target.reprobe()
    root = target.root
    rows: list[PreviewRow] = []
    for a in plan.actions:
        cur = _file_state(target_path(root, a.rel))
        if a.kind == "write":
            op = "替换" if cur.exists else "新增"
            rows.append(PreviewRow(rel=a.rel, kind="write", operation=op, size=a.size, sha256=a.sha256,
                                   old_size=cur.size if cur.exists else None,
                                   old_sha256=cur.sha256 if cur.exists else None, reason=a.reason))
        else:
            rows.append(PreviewRow(rel=a.rel, kind="delete", operation="删除", size=None, sha256=None,
                                   old_size=cur.size if cur.exists else None,
                                   old_sha256=cur.sha256 if cur.exists else None, reason=a.reason))
    return rows, target.info.public()


# --------------------------------------------------------------------------- 事务实现


def _copy_verified(src: Path, dst: Path, expected_sha: Optional[str] = None) -> tuple[int, str]:
    """流式复制并同时计算 SHA-256（写到 .part 再替换，避免半截文件）。"""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    h = hashlib.sha256()
    size = 0
    try:
        with open(src, "rb") as fi, open(tmp, "wb") as fo:
            while True:
                chunk = fi.read(1 << 20)
                if not chunk:
                    break
                fo.write(chunk)
                h.update(chunk)
                size += len(chunk)
            fo.flush()
            os.fsync(fo.fileno())
        digest = h.hexdigest()
        if expected_sha is not None and digest != expected_sha.lower():
            raise Gx9ToolError(f"复制校验失败：{src}（期望 {expected_sha[:16]}…，实际 {digest[:16]}…）")
        os.replace(tmp, dst)
        return size, digest
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def _rmtree_quiet(path: Path) -> None:
    try:
        if path.is_dir() and not _is_reparse_path(path):
            shutil.rmtree(path)
    except OSError:
        pass


def _unlink_quiet(path: Path) -> None:
    try:
        if path.exists() and path.is_file():
            path.unlink()
    except OSError:
        pass


def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _manifest_rows(plan: CardPlan, pre: dict[str, FileState], backup_dir: Path) -> list[dict]:
    rows: list[dict] = []
    for a in plan.actions:
        st = pre.get(a.rel, FileState(False))
        rows.append({
            "rel": a.rel,
            "kind": a.kind,
            "sha256": a.sha256,
            "size": a.size,
            "existed_before": st.exists,
            "before_sha256": st.sha256,
            "before_size": st.size,
            "reason": a.reason,
        })
    return rows


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
                    encoding="utf-8", newline="\n")


def _call_hook(hooks: Optional[dict], name: str, *args) -> None:
    if hooks and hooks.get(name):
        hooks[name](*args)


def _verify_after(plan: CardPlan, pre_snapshot: dict[str, FileState]) -> list[str]:
    root = plan.target.root
    action_map = {a.rel: a for a in plan.actions}
    cur = snapshot(root, candidate_rels(root))
    errors: list[str] = []
    for a in plan.actions:
        st = cur.get(a.rel, FileState(False))
        if a.kind == "write":
            if not st.exists:
                errors.append(f"{a.rel}: 读回时文件不存在")
            elif st.size != a.size or st.sha256 != a.sha256:
                errors.append(
                    f"{a.rel}: 读回不一致（期望 {a.size} B / {(a.sha256 or '')[:16]}…，"
                    f"实际 {st.size} B / {(st.sha256 or '')[:16]}…）"
                )
        else:
            if st.exists:
                errors.append(f"{a.rel}: 删除后仍存在")
    for rel, before in pre_snapshot.items():
        if rel in action_map:
            continue
        st = cur.get(rel, FileState(False))
        if (st.exists, st.size, st.sha256) != (before.exists, before.size, before.sha256):
            errors.append(f"未计划改动的文件发生了变化：{rel}")
    return errors


def _rollback(
    plan: CardPlan,
    pre_snapshot: dict[str, FileState],
    backup_dir: Path,
    stage_dir: Path,
    created_dirs: list[Path],
) -> tuple[bool, list[str]]:
    target = plan.target
    root = target.root
    errors: list[str] = []
    for a in reversed(plan.actions):
        before = pre_snapshot.get(a.rel, FileState(False))
        try:
            tp = target_path(root, a.rel)
            if before.exists:
                src = backup_dir / BACKUP_BEFORE_DIR / Path(*a.rel.split("/"))
                if not src.is_file():
                    raise Gx9ToolError(f"备份中缺少原始文件：{a.rel}")
                d = assets.sha256_file(src)
                if d != before.sha256:
                    raise Gx9ToolError(f"备份原始文件哈希不符：{a.rel}")
                stage_dir.mkdir(parents=True, exist_ok=True)
                tmp = stage_dir / Path(*a.rel.split("/"))
                _copy_verified(src, tmp, before.sha256)
                tp.parent.mkdir(parents=True, exist_ok=True)
                os.replace(tmp, tp)
            else:
                if tp.exists():
                    if tp.is_dir():
                        raise Gx9ToolError(f"目标路径是目录，无法删除：{a.rel}")
                    tp.unlink()
        except Exception as exc:  # 回滚要尽量继续处理其余文件
            errors.append(f"{a.rel}: {exc}")
    for d in reversed(created_dirs):
        try:
            if d.exists() and d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        except OSError:
            pass
    _rmtree_quiet(stage_dir)
    try:
        cur = snapshot(root, candidate_rels(root))
        for rel, before in pre_snapshot.items():
            st = cur.get(rel, FileState(False))
            if (st.exists, st.size, st.sha256) != (before.exists, before.size, before.sha256):
                errors.append(f"回滚后状态不一致：{rel}")
    except Exception as exc:
        errors.append(f"回滚后快照失败：{exc}")
    return (not errors), errors


def commit(
    plan: CardPlan,
    *,
    backup_root: str | Path,
    confirmed: bool,
    logger=None,
    allow_existing_marker: bool = False,
    hooks: Optional[dict] = None,
    tx_kind: str = "commit",
    restore_of: Optional[str] = None,
) -> TransactionResult:
    """执行写卡事务。``confirmed`` 必须为 ``True``（调用方负责取得用户明确确认）。

    失败不会抛出（除非确认缺失/护栏拒绝发生在任何写卡之前）；返回的 ``TransactionResult``
    会说明失败阶段、是否已自动回滚、备份目录位置。
    """
    if confirmed is not True:
        raise ConfirmationError("写卡需要用户明确确认（未确认，SD 卡未改动）")
    log = logger or _NULL_LOG
    target = plan.target
    info = target.info
    root = target.root
    winvol.assert_writable_volume(info)
    if not plan.actions:
        return TransactionResult(ok=True, stage="noop", message="卡上内容已一致，无需改动（未写卡）",
                                 backup_dir=None, tx_id="", rolled_back=False, card_untouched=True)

    # ---- 写前只读复核（尚未改动卡） ----
    marker = target_path(root, MARKER_NAME)
    stage_dir = target_path(root, STAGE_DIR_NAME)
    if marker.exists() and not allow_existing_marker:
        raise SafetyError(f"卡根存在未完成的写卡事务标记 {MARKER_NAME}；请先用 restore-last 恢复")
    if marker.exists() and marker.is_dir():
        raise SafetyError(f"卡根 {MARKER_NAME} 是目录，无法作为事务标记；请人工检查 SD 卡")
    for a in plan.actions:
        if a.kind == "write":
            if a.source is None or not Path(a.source).is_file():
                raise SafetyError(f"源文件不存在：{a.source}")
            digest = assets.sha256_file(Path(a.source))
            if a.sha256 is None or digest != a.sha256:
                raise SafetyError(
                    f"源文件在预览后发生变化：{Path(a.source).name}（期望 {(a.sha256 or '')[:16]}…，"
                    f"实际 {digest[:16]}…），请重新预览"
                )
            target_path(root, a.rel)  # 重解析点/白名单复核
        else:
            target_path(root, a.rel)
    target.reprobe()

    backup_root_p = Path(backup_root)
    _assert_backup_root(backup_root_p, target)

    stamp = utc_stamp()
    backup_root_p.mkdir(parents=True, exist_ok=True)
    base = f"{stamp}_{info.serial_text}"
    backup_dir = backup_root_p / base
    n = 1
    while backup_dir.exists():
        backup_dir = backup_root_p / f"{base}-{n}"
        n += 1
    (backup_dir / BACKUP_BEFORE_DIR).mkdir(parents=True, exist_ok=True)
    tx_id = backup_dir.name

    pre_snapshot = snapshot(root, candidate_rels(root))
    action_map = {a.rel: a for a in plan.actions}
    manifest_rows = _manifest_rows(plan, pre_snapshot, backup_dir)

    backup_written = False
    marker_written = False
    card_mutated = False
    created_dirs: list[Path] = []
    stage_name = "backup"

    def _write_result(data: dict) -> None:
        try:
            _write_json(backup_dir / "result.json", data)
        except OSError:
            pass

    try:
        # ---- 1) 电脑端备份（将被覆盖/删除的文件 + GX9CFG.BIN 附加备份） ----
        for a in plan.actions:
            before = pre_snapshot.get(a.rel, FileState(False))
            if before.exists:
                src = target_path(root, a.rel)
                dst = backup_dir / BACKUP_BEFORE_DIR / Path(*a.rel.split("/"))
                _copy_verified(src, dst, before.sha256)
        extra_backups: list[dict] = []
        for rel in PRESERVED:
            before = pre_snapshot.get(rel, FileState(False))
            if before.exists and rel not in action_map:
                src = target_path(root, rel)
                dst = backup_dir / BACKUP_BEFORE_DIR / Path(*rel.split("/"))
                _copy_verified(src, dst, before.sha256)
                extra_backups.append({"rel": rel, "existed": True, "size": before.size, "sha256": before.sha256})
        manifest = {
            "tool": "gx9工具",
            "tool_version": "0.1.0",
            "kind": tx_kind,
            "tx_id": tx_id,
            "created_utc": _now_iso(),
            "restore_of": restore_of,
            "volume": {
                "drive": info.drive,
                "label": info.label,
                "fs_type": info.fs_type,
                "serial": info.serial_text,
                "total_bytes": info.total_bytes,
            },
            "actions": manifest_rows,
            "extra_backups": extra_backups,
        }
        tj = backup_dir / "transaction.json"
        _write_json(tj, manifest)
        tj_bytes = tj.read_bytes()
        (backup_dir / "transaction.sha256").write_text(
            f"{hashlib.sha256(tj_bytes).hexdigest()}  transaction.json\n", encoding="ascii", newline="\n")
        backup_written = True
        log.info(f"写卡事务 {tx_id}：已备份 {len(manifest_rows)} 项计划到 {backup_dir}")
        _call_hook(hooks, "on_backup_done")

        # ---- 2) 卡根事务标记 ----
        stage_name = "marker"
        marker_content = f"GX9TOOL TX\n{tx_id}\nstage=in-progress\n"
        marker.write_text(marker_content, encoding="utf-8", newline="\n")
        if marker.read_text(encoding="utf-8") != marker_content:
            raise Gx9ToolError("事务标记写入后读回不一致")
        marker_written = True

        # ---- 3) 暂存目录 ----
        stage_name = "stage"
        _rmtree_quiet(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)
        for a in plan.actions:
            if a.kind != "write":
                continue
            staged = stage_dir / Path(*a.rel.split("/"))
            _copy_verified(Path(a.source), staged, a.sha256)  # type: ignore[arg-type]
        _call_hook(hooks, "after_stage")

        # ---- 4) 逐项替换/删除（每次改动前复核卷身份） ----
        stage_name = "install"
        for idx, a in enumerate(plan.actions):
            _call_hook(hooks, "before_action", idx, a)
            target.reprobe()
            tp = target_path(root, a.rel)
            if a.kind == "write":
                if not tp.parent.exists():
                    tp.parent.mkdir(parents=True, exist_ok=True)
                    created_dirs.append(tp.parent)
                staged = stage_dir / Path(*a.rel.split("/"))
                if not staged.is_file():
                    raise Gx9ToolError(f"暂存文件缺失：{a.rel}")
                os.replace(staged, tp)
                card_mutated = True
            else:
                if tp.exists():
                    if tp.is_dir():
                        raise Gx9ToolError(f"目标路径是目录，无法删除：{a.rel}")
                    tp.unlink()
                    card_mutated = True
            _call_hook(hooks, "after_action", idx, a)

        # ---- 5) 全量读回校验 ----
        stage_name = "readback"
        errors = _verify_after(plan, pre_snapshot)
        if errors:
            raise Gx9ToolError("；".join(errors))
        _call_hook(hooks, "after_install")

        # ---- 6) 提交 ----
        stage_name = "finalize"
        target.reprobe()
        _unlink_quiet(marker)
        _rmtree_quiet(stage_dir)
        result = TransactionResult(
            ok=True, stage="done",
            message=f"写卡完成，已读回校验（{len(plan.actions)} 项改动）",
            backup_dir=backup_dir, tx_id=tx_id, rolled_back=False, card_untouched=False,
            actions=manifest_rows, restore_of=restore_of,
        )
        _write_result(result.to_dict())
        log.info(f"写卡事务 {tx_id}：成功（{len(plan.actions)} 项改动，读回一致）")
        return result

    except Exception as exc:  # noqa: BLE001 —— 需要捕获一切以回滚
        err_msg = str(exc) or exc.__class__.__name__
        log.error(f"写卡事务 {tx_id} 在阶段 {stage_name} 失败：{err_msg}")
        if not marker_written and not card_mutated:
            # 尚未触碰卡
            _write_result({
                "ok": False, "tx_id": tx_id, "stage": stage_name, "error": err_msg,
                "rolled_back": False, "card_untouched": True, "backup_dir": str(backup_dir),
            })
            return TransactionResult(
                ok=False, stage=stage_name,
                message=f"写卡前失败（阶段：{stage_name}），SD 卡未被改动：{err_msg}",
                backup_dir=backup_dir, tx_id=tx_id, rolled_back=False, card_untouched=True,
                error=err_msg, actions=manifest_rows, restore_of=restore_of,
            )

        rb_ok, rb_errors = _rollback(plan, pre_snapshot, backup_dir, stage_dir, created_dirs)
        if rb_ok:
            _unlink_quiet(marker)
            _rmtree_quiet(stage_dir)
            res = TransactionResult(
                ok=False, stage=stage_name,
                message=f"写卡失败（阶段：{stage_name}），已自动回滚到写前状态：{err_msg}",
                backup_dir=backup_dir, tx_id=tx_id, rolled_back=True,
                card_untouched=(not card_mutated), error=err_msg, actions=manifest_rows,
                restore_of=restore_of,
            )
            _write_result(res.to_dict())
            log.warn(f"写卡事务 {tx_id}：已自动回滚成功")
            return res

        res = TransactionResult(
            ok=False, stage="rollback_failed",
            message=("写卡失败且自动回滚未完全成功。请保留此 SD 卡和电脑备份，不要插回相机；"
                     f"可用恢复功能从备份还原。失败原因：{err_msg}"),
            backup_dir=backup_dir, tx_id=tx_id, rolled_back=False, card_untouched=False,
            error=err_msg, rollback_errors=rb_errors, actions=manifest_rows, restore_of=restore_of,
        )
        _write_result(res.to_dict())
        log.error(f"写卡事务 {tx_id}：自动回滚未完全成功：{rb_errors}")
        return res


# --------------------------------------------------------------------------- 备份与恢复


def list_backup_dirs(backup_root: str | Path) -> list[Path]:
    root = Path(backup_root)
    if not root.is_dir():
        return []
    out = []
    try:
        for p in root.iterdir():
            if p.is_dir() and (p / "transaction.json").is_file():
                out.append(p)
    except OSError:
        return []
    return sorted(out, key=lambda p: p.name)


def latest_backup_dir(backup_root: str | Path) -> Optional[Path]:
    dirs = list_backup_dirs(backup_root)
    return dirs[-1] if dirs else None


def load_transaction(backup_tx_dir: str | Path) -> dict:
    d = Path(backup_tx_dir)
    tj = d / "transaction.json"
    sh = d / "transaction.sha256"
    if not tj.is_file() or not sh.is_file():
        raise SafetyError("备份目录缺少 transaction.json / transaction.sha256，无法恢复")
    raw = tj.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    try:
        expected = sh.read_text(encoding="utf-8").split()[0].strip().lower()
    except (OSError, IndexError) as exc:
        raise SafetyError(f"transaction.sha256 无法读取：{exc}") from exc
    if actual != expected:
        raise SafetyError("transaction.json 校验失败（备份清单可能被修改或损坏），拒绝恢复")
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise SafetyError(f"transaction.json 无法解析：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("actions"), list):
        raise SafetyError("transaction.json 结构不合法，拒绝恢复")
    return data


def restore_from_backup(
    backup_tx_dir: str | Path,
    target: VolumeTarget,
    *,
    backup_root: str | Path,
    confirmed: bool,
    logger=None,
    hooks: Optional[dict] = None,
) -> TransactionResult:
    """用某次事务的电脑端备份还原 SD 卡内容。

    安全规则：
      * 备份卷身份必须与当前卡一致；
      * ``transaction.json`` 必须与其 ``transaction.sha256`` 匹配；
      * 若卡上没有未完成事务标记，当前卡内容必须等于那次事务完成后的状态，否则拒绝（防止覆盖后续改动）；
      * 恢复本身也走完整事务（先备份当前卡状态、暂存、读回、失败回滚）。
    """
    if confirmed is not True:
        raise ConfirmationError("恢复写卡需要用户明确确认（未确认，SD 卡未改动）")
    log = logger or _NULL_LOG
    backup_dir = Path(backup_tx_dir)
    data = load_transaction(backup_dir)
    cur = target.info
    vol = data.get("volume") or {}
    try:
        same = (
            str(vol.get("drive", "")).upper() == cur.drive.upper()
            and str(vol.get("label", "")) == cur.label
            and str(vol.get("fs_type", "")).upper() == cur.fs_type.upper()
            and int(str(vol.get("serial", "0")), 16) == (cur.serial & 0xFFFFFFFF)
            and int(vol.get("total_bytes", -1)) == cur.total_bytes
        )
    except (TypeError, ValueError):
        same = False
    if not same:
        raise SafetyError("该备份不属于当前这张卡（卷身份不一致），拒绝恢复")

    root = target.root
    marker_present = (root / MARKER_NAME).exists()
    writes: dict[str, Path] = {}
    deletes: list[str] = []
    post_ok = True
    pre_ok = True
    before_root = backup_dir / BACKUP_BEFORE_DIR
    for a in data["actions"]:
        rel = normalize_rel(str(a.get("rel", "")))
        kind = a.get("kind")
        existed = bool(a.get("existed_before"))
        if existed:
            src = before_root / Path(*rel.split("/"))
            if not src.is_file():
                raise SafetyError(f"备份中缺少原始文件，拒绝恢复：{rel}")
            d = assets.sha256_file(src)
            if d != str(a.get("before_sha256", "")).lower():
                raise SafetyError(f"备份中的原始文件哈希不符：{rel}")
            writes[rel] = src
        elif kind == "write":
            deletes.append(rel)
        tp = target_path(root, rel)
        st = _file_state(tp)
        if kind == "write":
            if not (st.exists and st.sha256 == a.get("sha256")):
                post_ok = False
        elif kind == "delete":
            if st.exists:
                post_ok = False
        if existed:
            if not (st.exists and st.sha256 == str(a.get("before_sha256", "")).lower()):
                pre_ok = False
        else:
            if st.exists:
                pre_ok = False

    if not marker_present and not post_ok:
        if pre_ok:
            return TransactionResult(
                ok=True, stage="noop", message="SD 卡内容已经是那次写卡前的状态，无需恢复",
                backup_dir=None, tx_id="", rolled_back=False, card_untouched=True,
                restore_of=backup_dir.name,
            )
        raise SafetyError(
            "SD 卡当前内容与那次写卡事务完成后的状态不一致（可能被相机或其他工具改过），"
            "拒绝自动恢复；请先人工核对备份目录"
        )

    plan = build_plan(
        target, writes=writes, deletes=deletes, internal_restore=True, allow_existing_marker=True,
        notes=[f"从备份恢复：{backup_dir.name}"],
    )
    if plan.is_noop:
        return TransactionResult(
            ok=True, stage="noop", message="SD 卡当前内容已与备份一致，无需恢复",
            backup_dir=None, tx_id="", rolled_back=False, card_untouched=True,
            restore_of=backup_dir.name,
        )
    return commit(plan, backup_root=backup_root, confirmed=True, logger=log,
                  allow_existing_marker=True, hooks=hooks, tx_kind="restore",
                  restore_of=backup_dir.name)
