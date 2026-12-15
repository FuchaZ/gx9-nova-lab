# -*- coding: utf-8 -*-
"""高层编排（CLI 与 GUI 共用）：资产解析、升级计划、LUT 写入、清理、恢复。

所有写卡都经过 ``card.build_plan``（只读预览）→ 用户确认 → ``card.commit``（备份/暂存/读回/回滚）。
"""

from __future__ import annotations

import hashlib
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import assets, card, lut, policy, winvol
from .errors import Gx9ToolError, SafetyError
from .logutil import NullLogger, default_backup_root

__all__ = [
    "REPO_ROOT",
    "AssetPaths",
    "guess_default_assets",
    "resolve_assets",
    "verify_assets",
    "asset_report_text",
    "load_card",
    "build_upgrade_plan",
    "build_clean_legacy_plan",
    "build_lut_plan",
    "preview_plan",
    "apply_plan",
    "cleanup_plan",
    "restore_last",
    "inspect_restore",
]

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass
class AssetPaths:
    ldr: Optional[Path] = None
    ui: Optional[Path] = None
    luts: Optional[Path] = None
    bootfw: Optional[Path] = None
    luts_dir: Optional[Path] = None
    policy_script: Optional[Path] = None
    official_fw: Optional[Path] = None

    def to_dict(self) -> dict:
        return {k: (str(v) if v else None) for k, v in self.__dict__.items()}


def _latest_dir(parent: Path, prefix: str) -> Optional[Path]:
    if not parent.is_dir():
        return None
    cands = sorted([p for p in parent.iterdir() if p.is_dir() and p.name.startswith(prefix)],
                   key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0] if cands else None


def guess_default_assets(repo_root: Optional[str | Path] = None) -> AssetPaths:
    """按仓库本地已知位置探测默认资产（全部可选；不存在则留空）。"""
    repo = Path(repo_root) if repo_root else REPO_ROOT
    ap = AssetPaths()
    unified = repo / "out" / "card-s5l-unified-20261215"
    ldr_candidates = [
        unified / "GX9LDR.BIN",
        repo.parent / "gx9-nova-gx9" / "gx9-studio" / "out" / "GX9LDR.BIN",
        repo / "out" / "card-lut-float-20261215" / "GX9LDR.BIN",
        repo / "out" / "card-nova-gx9-v12" / "GX9LDR.BIN",
    ]
    for c in ldr_candidates:
        if c.is_file():
            ap.ldr = c
            break
    for name, attr in (
        (repo / "out" / "card-nova-gx9-v12" / "NOVAUI.BIN", "ui"),
        (repo / "out" / "card-nova-gx9-v12" / "NOVALUTS.BIN", "luts"),
        (repo / "out" / "packages" / "nova-gx9" / "GX9__V15.bin", "bootfw"),
        (repo / "firmware" / "GX9__V15.bin", "official_fw"),
    ):
        if name.is_file():
            setattr(ap, attr, name)
    luts_dir = unified / "LUTS"
    if not luts_dir.is_dir():
        latest = _latest_dir(repo / "out", "card-s5l-")
        if latest is not None and (latest / "LUTS").is_dir():
            luts_dir = latest / "LUTS"
    if luts_dir.is_dir():
        ap.luts_dir = luts_dir
    ap.policy_script = policy.find_policy_script(repo)
    return ap


def _abs(p: Optional[str | Path]) -> Optional[Path]:
    return Path(p).expanduser().resolve() if p else None


def resolve_assets(
    *,
    assets_dir: Optional[str | Path] = None,
    ldr: Optional[str | Path] = None,
    ui: Optional[str | Path] = None,
    luts: Optional[str | Path] = None,
    bootfw: Optional[str | Path] = None,
    luts_dir: Optional[str | Path] = None,
    policy_script: Optional[str | Path] = None,
    official_fw: Optional[str | Path] = None,
    repo_root: Optional[str | Path] = None,
) -> AssetPaths:
    """合并默认探测 / 资产目录 / 显式单文件路径（显式优先）。"""
    ap = guess_default_assets(repo_root)
    if assets_dir:
        d = Path(assets_dir).expanduser().resolve()
        ap.ldr = d / "GX9LDR.BIN"
        ap.ui = d / "NOVAUI.BIN"
        ap.luts = (d / "NOVALUTS.BIN") if (d / "NOVALUTS.BIN").is_file() else None
        ap.bootfw = d / "GX9__V15.bin"
        ap.luts_dir = (d / "LUTS") if (d / "LUTS").is_dir() else None
        ap.policy_script = (d / policy.POLICY_SCRIPT_NAME) if (d / policy.POLICY_SCRIPT_NAME).is_file() else ap.policy_script
        if (d / "GX9__V15.official.bin").is_file():
            ap.official_fw = d / "GX9__V15.official.bin"
    for value, attr in ((ldr, "ldr"), (ui, "ui"), (luts, "luts"), (bootfw, "bootfw"),
                        (luts_dir, "luts_dir"), (policy_script, "policy_script"), (official_fw, "official_fw")):
        if value:
            setattr(ap, attr, _abs(value))
    return ap


def verify_assets(ap: AssetPaths, catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG) -> dict:
    """逐项校验资产。返回含 ``checks``（AssetCheck 对象）与 ``items``（字典）的报告。"""
    checks = {
        "GX9LDR.BIN": assets.check_file("GX9LDR.BIN", ap.ldr, catalog),
        "NOVAUI.BIN": assets.check_file("NOVAUI.BIN", ap.ui, catalog),
        "NOVALUTS.BIN": assets.check_file("NOVALUTS.BIN", ap.luts, catalog),
        "GX9__V15.bin": assets.check_file("GX9__V15.bin", ap.bootfw, catalog),
        policy.POLICY_SCRIPT_NAME: assets.check_file(policy.POLICY_SCRIPT_NAME, ap.policy_script, catalog),
    }
    overall = checks["GX9LDR.BIN"].ok and checks["NOVAUI.BIN"].ok
    ldr_anchor = checks["GX9LDR.BIN"].anchor
    if checks["GX9LDR.BIN"].ok and ldr_anchor is not None:
        overall = overall and (checks["NOVALUTS.BIN"].ok or not ldr_anchor.requires_novaluts)
    report = {
        "overall_runtime_ok": overall,
        "items": {k: v.to_dict() for k, v in checks.items()},
        "checks": checks,
        "luts_dir": str(ap.luts_dir) if ap.luts_dir else None,
        "official_fw": str(ap.official_fw) if ap.official_fw else None,
        "paths": ap.to_dict(),
    }
    return report


def asset_report_text(report: dict) -> str:
    lines = []
    for k, item in report["items"].items():
        status = item["status"].upper()
        if item["status"] == "missing" and k == "NOVALUTS.BIN":
            status = "可选/未提供"
        size = f"{item['size']:,} B" if item.get("size") is not None else "—"
        sha = (item.get("sha256") or "—")[:16]
        lines.append(f"  {k:<22} {status:<8} {size:<16} {sha}…  {item.get('label') or item.get('message', '')}")
        if item.get("status") == "unknown" and item.get("sha256"):
            lines.append(f"      ⚠ 实际 SHA-256：{item['sha256']}")
    if report.get("luts_dir"):
        lines.append(f"  预热 LUTS 目录          {report['luts_dir']}")
    lines.append(f"  运行时资产是否可写卡：{'是' if report['overall_runtime_ok'] else '否'}")
    return "\n".join(lines)


def load_card(drive: str) -> card.VolumeTarget:
    """按盘符打开真实可移动卡（只读探测；校验可移动盘与文件系统）。"""
    d = winvol.normalize_drive(drive)
    info = winvol.probe_root(d + "\\")
    if info is None:
        raise Gx9ToolError(f"找不到盘符 {d} 对应的卷（请确认读卡器已插入、盘符正确）")
    winvol.assert_writable_volume(info)
    return card.VolumeTarget(info=info, probe=winvol.probe_root)


def _check_runtime_assets(ap: AssetPaths, catalog: assets.AssetCatalog, allow_unknown_runtime: bool,
                          warnings: list[str]) -> tuple[assets.AssetCheck, assets.AssetCheck, bool, bool]:
    ldr_chk = assets.check_file("GX9LDR.BIN", ap.ldr, catalog)
    ui_chk = assets.check_file("NOVAUI.BIN", ap.ui, catalog)
    if ldr_chk.status == "missing":
        raise SafetyError("未找到 GX9LDR.BIN（请用 --assets-dir 或 --ldr 指定资产）")
    if ldr_chk.status == "unreadable":
        raise SafetyError(f"GX9LDR.BIN 无法读取：{ldr_chk.message}")
    if ldr_chk.status == "unknown" and not allow_unknown_runtime:
        raise SafetyError(
            f"GX9LDR.BIN 不在已知哈希锚点表内（实际 {ldr_chk.size} B / {ldr_chk.sha256}）；"
            "如确认要写入未知构建，请显式允许（CLI: --allow-unknown-runtime；GUI 会二次确认）"
        )
    if ldr_chk.status == "unknown":
        warnings.append(f"⚠ 写入未知 GX9LDR.BIN 构建：{ldr_chk.size} B / SHA-256 {ldr_chk.sha256}（不在锚点表内，已由用户显式允许）")
    if ui_chk.status == "missing":
        raise SafetyError("未找到 NOVAUI.BIN（UI 资源，运行时必需）")
    if not ui_chk.ok:
        raise SafetyError(f"NOVAUI.BIN 校验失败：{ui_chk.message}（实际 SHA-256 {ui_chk.sha256}）")
    luts_optional = False
    if ldr_chk.anchor is not None:
        requires_novaluts = ldr_chk.anchor.requires_novaluts
    else:
        requires_novaluts = True
    return ldr_chk, ui_chk, requires_novaluts, luts_optional


def _existing_slot_titles(root: Path) -> dict[int, tuple[str, str]]:
    out: dict[int, tuple[str, str]] = {}
    for slot, p in lut.existing_slots(root).items():
        title = ""
        try:
            with open(p, "rb") as fh:
                head = fh.read(64)
            if len(head) >= 40:
                title = head[16:40].split(b"\x00", 1)[0].decode("utf-8", errors="replace")
        except OSError:
            pass
        out[slot] = (f"{slot}.S5L", title)
    return out


def _write_manifest_temp(final_entries: dict[int, tuple[str, str]]) -> tuple[Path, Path]:
    d = Path(tempfile.mkdtemp(prefix="gx9tool-manifest-"))
    p = d / "S5L.TXT"
    p.write_text(lut.render_manifest(final_entries), encoding="utf-8", newline="\n")
    return p, d


def cleanup_plan(plan: card.CardPlan) -> None:
    """清理计划附带的临时烘焙/清单目录（不触碰 SD 卡与用户源文件）。"""
    for d in list(getattr(plan, "_temp_dirs", []) or []):
        try:
            shutil.rmtree(d)
        except OSError:
            pass
    try:
        plan._temp_dirs = []  # type: ignore[attr-defined]
    except Exception:
        pass


def build_upgrade_plan(
    target: card.VolumeTarget,
    ap: AssetPaths,
    *,
    clean_legacy: bool = True,
    include_prebaked_luts: bool = True,
    overwrite_luts: bool = False,
    allow_unknown_runtime: bool = False,
    catalog: assets.AssetCatalog = assets.DEFAULT_CATALOG,
    logger=None,
) -> card.CardPlan:
    """构建“升级 / 写运行卡”计划（只读预览；不写卡）。"""
    log = logger or NullLogger()
    winvol.assert_writable_volume(target.info)
    root = target.root
    target.reprobe()
    if (root / card.MARKER_NAME).exists():
        raise SafetyError(f"卡根存在未完成的写卡事务标记 {card.MARKER_NAME}；请先用 restore-last 恢复")
    notes: list[str] = []
    warnings: list[str] = []
    writes: dict[str, Path] = {}
    temp_dirs: list[Path] = []

    ldr_chk, ui_chk, requires_novaluts, _ = _check_runtime_assets(ap, catalog, allow_unknown_runtime, warnings)
    writes["GX9LDR.BIN"] = Path(ap.ldr)  # type: ignore[arg-type]
    writes["NOVAUI.BIN"] = Path(ap.ui)   # type: ignore[arg-type]

    luts_chk = assets.check_file("NOVALUTS.BIN", ap.luts, catalog)
    if requires_novaluts and ldr_chk.anchor is not None:
        if luts_chk.status == "missing":
            raise SafetyError("当前 GX9LDR.BIN 构建需要 NOVALUTS.BIN，但未提供（请用 --luts 或 --assets-dir 指定）")
        if not luts_chk.ok:
            raise SafetyError(f"NOVALUTS.BIN 校验失败：{luts_chk.message}（实际 SHA-256 {luts_chk.sha256}）")
        writes["NOVALUTS.BIN"] = Path(ap.luts)  # type: ignore[arg-type]
    elif ldr_chk.anchor is None:
        # 未知构建：无法判断它是否需要 NOVALUTS.BIN，不强制但明确警告
        if luts_chk.ok and luts_chk.path is not None:
            writes["NOVALUTS.BIN"] = Path(luts_chk.path)
            notes.append("NOVALUTS.BIN 已提供且校验通过（未知构建下将一并写入）")
        elif luts_chk.status == "unknown":
            warnings.append(f"NOVALUTS.BIN 哈希未知，已忽略（实际 {luts_chk.sha256}）")
        else:
            warnings.append("未知 GX9LDR.BIN 构建：无法判断是否需要 NOVALUTS.BIN；如该构建需要内置 LUT，请一并提供")
    else:
        if luts_chk.ok and luts_chk.path is not None:
            writes["NOVALUTS.BIN"] = Path(luts_chk.path)
            notes.append("NOVALUTS.BIN 已提供且校验通过（统一 S5L 模型下仅作回退）")
        elif luts_chk.status == "unknown":
            warnings.append(f"NOVALUTS.BIN 哈希未知，已忽略（实际 {luts_chk.sha256}）")
        else:
            notes.append("统一 S5L 模型构建不需要 NOVALUTS.BIN（仅回退用），已省略")

    # 预烘焙 LUTS 目录（例如统一资产包的 1..56.S5L + S5L.TXT）
    final_entries = _existing_slot_titles(root)
    luts_added = 0
    if include_prebaked_luts and ap.luts_dir and Path(ap.luts_dir).is_dir():
        pre = lut.collect_luts_dir(ap.luts_dir)[0]
        existing_paths = lut.existing_slots(root)
        conflicts: list[str] = []
        for o in pre:
            cur = existing_paths.get(o.slot)
            if cur is not None and cur.is_file():
                if assets.sha256_file(cur) == o.sha256:
                    # 内容一致：仍交给 build_plan 跳过；但清单需要保留它的标题
                    final_entries[o.slot] = (o.name, o.title)
                    continue
                if not overwrite_luts:
                    conflicts.append(f"LUTS/{o.name}")
                    continue
            writes[f"LUTS/{o.name}"] = o.path
            final_entries[o.slot] = (o.name, o.title)
            luts_added += 1
        if conflicts:
            raise SafetyError(
                "预烘焙 LUTS 目录与卡上槽位冲突（内容不同）：" + "、".join(conflicts[:8]) +
                (f" 等 {len(conflicts)} 项" if len(conflicts) > 8 else "") +
                "；如确认覆盖请显式允许覆盖 LUT 槽位（会先备份旧文件），或换用空卡"
            )
        if luts_added:
            notes.append(f"将写入预烘焙 LUTS：{luts_added} 个 S5L 文件（槽位 {min(o.slot for o in pre)}..{max(o.slot for o in pre)}）")
    elif requires_novaluts is False:
        has_any = bool(final_entries)
        if not has_any:
            warnings.append(
                "统一 S5L 模型构建：卡上 LUTS/ 没有 S5L 文件，且未提供预烘焙 LUTS 目录；"
                "自带 56 条 LUT 不会显示。可用 --luts-dir 指定统一资产包的 LUTS/ 目录，或之后用 bake-lut 写入。"
            )

    # 清单（只在有 S5L 且内容会变化时写；build_plan 会自动跳过内容一致的）
    if final_entries:
        manifest_path, manifest_dir = _write_manifest_temp(final_entries)
        temp_dirs.append(manifest_dir)
        writes[card.LUTS_MANIFEST] = manifest_path
    else:
        notes.append("卡上 LUTS/ 为空；未生成 S5L.TXT 清单")

    deletes: list[str] = []
    if clean_legacy:
        present_legacy = []
        try:
            for p in root.iterdir():
                if p.is_file() and not card._is_reparse_path(p):
                    u = p.name.upper()
                    canon = card._LEGACY_UPPER.get(u)
                    if canon:
                        present_legacy.append(canon)
        except OSError:
            present_legacy = []
        deletes = sorted(set(present_legacy))
        if deletes:
            notes.append("将清理旧 navv 文件（先备份）：" + "、".join(deletes))
    else:
        present_legacy = [n for n in card.LEGACY_CLEANUP
                          if any(p.name.upper() == n.upper() and p.is_file() for p in root.iterdir())]
        if present_legacy:
            notes.append("按设置未清理旧 navv 文件：" + "、".join(sorted(present_legacy)))

    notes.append("保留：GX9CFG.BIN、LUTS 中未被替换的文件、卡上其他用户文件（本工具不格式化、不删除照片）")
    if ldr_chk.anchor is not None:
        notes.append(f"GX9LDR.BIN 构建：{ldr_chk.anchor.label}")
    notes.append("写入后请：安全弹出 SD 卡 → 插回相机 → 拔掉电池约 30 秒再装回开机（冷启动）→ "
                 "取景约 1 秒后长按 MENU/SET ≥ 0.5 秒；长按 AF/AE ≥ 0.6 秒唤出 LUT 浮窗。")

    try:
        plan = card.build_plan(target, writes=writes, deletes=deletes, notes=notes, warnings=warnings)
    except Exception:
        for d in temp_dirs:
            shutil.rmtree(d, ignore_errors=True)
        raise
    plan._temp_dirs = temp_dirs  # type: ignore[attr-defined]
    log.info(f"升级计划：{len(plan.actions)} 项改动（{sum(1 for a in plan.actions if a.kind == 'write')} 写 / "
             f"{sum(1 for a in plan.actions if a.kind == 'delete')} 删）")
    return plan


def build_clean_legacy_plan(target: card.VolumeTarget) -> card.CardPlan:
    """只清理旧 navv 文件（先备份，删后读回校验）。"""
    winvol.assert_writable_volume(target.info)
    root = target.root
    target.reprobe()
    deletes = []
    for p in root.iterdir():
        if p.is_file() and not card._is_reparse_path(p):
            canon = card._LEGACY_UPPER.get(p.name.upper())
            if canon:
                deletes.append(canon)
    notes = [f"GX9CFG.BIN、LUTS/ 与用户照片不受影响；清理名单：{'、'.join(card.LEGACY_CLEANUP)}"]
    return card.build_plan(target, writes={}, deletes=sorted(set(deletes)), notes=notes)


def build_lut_plan(
    target: card.VolumeTarget,
    *,
    cubes_dir: Optional[str | Path] = None,
    luts_dir: Optional[str | Path] = None,
    size: int = 17,
    start: Optional[int] = None,
    overwrite: bool = False,
    repo_root: Optional[str | Path] = None,
    logger=None,
) -> card.CardPlan:
    """构建 LUT 写卡计划（.cube 批量烘焙 或 预烘焙 LUTS 目录）。"""
    log = logger or NullLogger()
    if bool(cubes_dir) == bool(luts_dir):
        raise Gx9ToolError("必须在 .cube 目录（--input）与预烘焙 LUTS 目录之间二选一")
    winvol.assert_writable_volume(target.info)
    root = target.root
    target.reprobe()
    if (root / card.MARKER_NAME).exists():
        raise SafetyError(f"卡根存在未完成的写卡事务标记 {card.MARKER_NAME}；请先用 restore-last 恢复")
    occupied = lut.existing_slots(root)
    existing_titles = _existing_slot_titles(root)
    writes: dict[str, Path] = {}
    temp_dirs: list[Path] = []
    notes: list[str] = []
    warnings: list[str] = []
    outputs: list[lut.BakedFile] = []

    if cubes_dir:
        src_dir = Path(cubes_dir)
        if not src_dir.is_dir():
            raise Gx9ToolError(f".cube 目录不存在：{src_dir}")
        entries = [p for p in src_dir.iterdir() if p.is_file() and p.suffix.lower() in (".cube", ".vlt")]
        if not entries:
            raise Gx9ToolError("目录里没有 .cube 文件")
        if any(p.suffix.lower() == ".vlt" for p in entries):
            raise Gx9ToolError("当前烘焙脚本不支持 .vlt；请先把 .VLT 转成 .cube")
        count = len(entries)
        try:
            start_slot = lut.plan_slots(occupied.keys(), count, start=start, overwrite=overwrite)
        except SafetyError:
            raise
        bake_dir = Path(tempfile.mkdtemp(prefix="gx9tool-bake-"))
        temp_dirs.append(bake_dir)
        try:
            res = lut.bake_batch(src_dir, bake_dir, size=size, start=start_slot, repo_root=repo_root)
        except Exception:
            shutil.rmtree(bake_dir, ignore_errors=True)
            raise
        outputs = res.outputs
        for o in outputs:
            writes[f"LUTS/{o.name}"] = o.path
        notes.append(f"烘焙 {len(outputs)} 个 .cube → 槽位 {start_slot}..{start_slot + len(outputs) - 1}（{size}³ S5L）")
        if start_slot + len(outputs) - 1 > 56 and 57 not in occupied:
            notes.append("提示：自带 56 条 LUT 通常占 1..56.S5L；新 LUT 默认从 57 起（若你要覆盖自带槽位请用 --start）。")
    else:
        pre = lut.collect_luts_dir(luts_dir)[0]  # type: ignore[arg-type]
        conflicts = []
        for o in pre:
            cur = occupied.get(o.slot)
            if cur is not None and cur.is_file():
                if assets.sha256_file(cur) == o.sha256:
                    continue
                if not overwrite:
                    conflicts.append(f"LUTS/{o.name}")
                    continue
            writes[f"LUTS/{o.name}"] = o.path
        if conflicts:
            raise SafetyError("LUT 槽位冲突（内容不同）：" + "、".join(conflicts[:8]) +
                              "；如确认覆盖请显式允许覆盖（会先备份旧文件）")
        outputs = pre
        notes.append(f"预烘焙 LUTS：{len(pre)} 个 S5L（槽位 {min(o.slot for o in pre)}..{max(o.slot for o in pre)}）")

    final_entries = dict(existing_titles)
    for o in outputs:
        final_entries[o.slot] = (o.name, o.title)
    if final_entries:
        manifest_path, manifest_dir = _write_manifest_temp(final_entries)
        temp_dirs.append(manifest_dir)
        writes[card.LUTS_MANIFEST] = manifest_path
        notes.append(f"LUTS/S5L.TXT 清单将按卡上槽位重新生成（共 {len(final_entries)} 条）")
    notes.append("保留：其他槽位的 LUTS/*.S5L、GX9CFG.BIN 与用户文件；写卡走事务（备份/读回/失败回滚）")

    try:
        plan = card.build_plan(target, writes=writes, deletes=[], notes=notes, warnings=warnings)
    except Exception:
        for d in temp_dirs:
            shutil.rmtree(d, ignore_errors=True)
        raise
    plan._temp_dirs = temp_dirs  # type: ignore[attr-defined]
    log.info(f"LUT 计划：{len(plan.actions)} 项写卡改动")
    return plan


def preview_plan(plan: card.CardPlan) -> dict:
    rows, vol = card.preview_plan(plan)
    return {
        "volume": vol,
        "rows": [r.to_dict() for r in rows],
        "notes": list(plan.notes),
        "warnings": list(plan.warnings),
        "is_noop": plan.is_noop,
        "target_root": str(plan.target.root),
    }


def apply_plan(plan: card.CardPlan, *, confirmed: bool, backup_root: Optional[str | Path] = None,
               logger=None) -> card.TransactionResult:
    br = Path(backup_root) if backup_root else default_backup_root()
    return card.commit(plan, backup_root=br, confirmed=confirmed, logger=logger)


def inspect_restore(backup_tx_dir: str | Path, target: card.VolumeTarget) -> dict:
    """只读预览某次备份的恢复内容（不写卡）。"""
    backup_dir = Path(backup_tx_dir)
    data = card.load_transaction(backup_dir)
    cur = target.info
    vol = data.get("volume") or {}
    same = (
        str(vol.get("drive", "")).upper() == cur.drive.upper()
        and str(vol.get("fs_type", "")).upper() == cur.fs_type.upper()
        and str(vol.get("serial", "")).upper() == cur.serial_text.upper()
        and int(vol.get("total_bytes", -1)) == cur.total_bytes
    )
    rows = []
    for a in data["actions"]:
        rel = str(a["rel"])
        existed = bool(a.get("existed_before"))
        if existed:
            op = "还原"
        else:
            op = "删除（该事务新增）"
        rows.append({
            "rel": rel, "kind": a.get("kind"), "operation": op,
            "size": a.get("before_size"), "sha256": a.get("before_sha256"),
            "old_size": a.get("size"), "old_sha256": a.get("sha256"),
        })
    marker_present = (target.root / card.MARKER_NAME).exists()
    return {
        "backup_dir": str(backup_dir),
        "tx_id": data.get("tx_id"),
        "created_utc": data.get("created_utc"),
        "volume_matches": same,
        "marker_present": marker_present,
        "rows": rows,
        "notes": (["检测到未完成事务标记；恢复将允许从部分写入状态还原"] if marker_present else
                  ["将先核对卡当前状态是否等于那次事务完成后的状态"]),
        "extra_backups": data.get("extra_backups") or [],
    }


def restore_last(target: card.VolumeTarget, *, backup_root: Optional[str | Path] = None,
                 backup_dir: Optional[str | Path] = None, confirmed: bool,
                 logger=None) -> card.TransactionResult:
    br = Path(backup_root) if backup_root else default_backup_root()
    bd = Path(backup_dir) if backup_dir else card.latest_backup_dir(br)
    if bd is None:
        raise Gx9ToolError(f"在 {br} 下没有找到任何写卡事务备份")
    return card.restore_from_backup(bd, target, backup_root=br, confirmed=confirmed, logger=logger)
