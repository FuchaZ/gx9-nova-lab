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
from typing import Iterable, Optional

from . import assets, card, lut, paths, policy, winvol
from .errors import Gx9ToolError, SafetyError
from .logutil import NullLogger, default_backup_root

__all__ = [
    "REPO_ROOT",
    "AssetPaths",
    "guess_default_assets",
    "import_share_package",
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

REPO_ROOT = paths.repo_root()


@dataclass
class AssetPaths:
    ldr: Optional[Path] = None
    ui: Optional[Path] = None
    luts: Optional[Path] = None
    bootfw: Optional[Path] = None
    luts_dir: Optional[Path] = None
    policy_script: Optional[Path] = None
    official_fw: Optional[Path] = None
    cubes_dir: Optional[Path] = None

    def to_dict(self) -> dict:
        return {k: (str(v) if v else None) for k, v in self.__dict__.items()}


def _latest_dir(parent: Path, prefix: str) -> Optional[Path]:
    if not parent.is_dir():
        return None
    cands = sorted([p for p in parent.iterdir() if p.is_dir() and p.name.startswith(prefix)],
                   key=lambda p: p.stat().st_mtime, reverse=True)
    return cands[0] if cands else None


def _is_share_root(p: Path) -> bool:
    """判断目录是不是「gx9nova所需文件分享」这种分发包根目录。"""
    if not p.is_dir():
        return False
    return ((p / "GX9LDR.BIN").is_file() or (p / "NOVAUI.BIN").is_file()
            or (p / "首次安装-引导层").is_dir()
            or (p / "官方固件-v1.5-原厂（仅相机低于v1.5时需要）").is_dir())


def _find_share_root(base: str | Path) -> Optional[Path]:
    """从给定目录 / 父目录附近定位分享包根目录。"""
    b = Path(base).expanduser()
    cands = [b, b / "gx9nova所需文件分享", b.parent / "gx9nova所需文件分享", b.parent]
    seen: set[Path] = set()
    for c in cands:
        try:
            rc = c.resolve()
        except OSError:
            continue
        if rc in seen:
            continue
        seen.add(rc)
        if _is_share_root(rc):
            return rc
    return None


def import_share_package(folder: str | Path) -> AssetPaths:
    """从「gx9nova所需文件分享」目录结构一次性识别全部文件。

    识别项：根目录 GX9LDR.BIN / NOVAUI.BIN、首次安装-引导层/（修改版引导固件
    GX9__V15.bin 与解锁脚本）、官方固件-v1.5-原厂…/GX9__V15.bin、以及包含 .cube
    的胶片 LUT 文件夹。找不到的项保持 None。
    """
    base = Path(folder).expanduser()
    if not base.is_dir():
        raise Gx9ToolError(f"文件夹不存在：{base}")
    root = _find_share_root(base) or base.resolve()
    ap = AssetPaths()
    for name, attr in (("GX9LDR.BIN", "ldr"), ("NOVAUI.BIN", "ui")):
        p = root / name
        if p.is_file():
            setattr(ap, attr, p)
    if (root / "LUTS").is_dir():
        ap.luts_dir = root / "LUTS"

    cube_candidates: list[tuple[int, Path]] = []
    try:
        children = list(root.iterdir())
    except OSError as exc:
        raise Gx9ToolError(f"无法读取文件夹：{exc}") from exc
    for d in children:
        if not d.is_dir():
            continue
        name = d.name
        boot = d / "GX9__V15.bin"
        pol = d / policy.POLICY_SCRIPT_NAME
        if ("首次安装" in name or "引导层" in name) and ap.bootfw is None and boot.is_file():
            ap.bootfw = boot
        if ("首次安装" in name or "引导层" in name) and ap.policy_script is None and pol.is_file():
            ap.policy_script = pol
        if ("官方固件" in name or "原厂" in name) and ap.official_fw is None and boot.is_file():
            ap.official_fw = boot
        try:
            n_cube = sum(1 for x in d.iterdir() if x.is_file() and x.suffix.lower() == ".cube")
        except OSError:
            n_cube = 0
        if n_cube:
            cube_candidates.append((n_cube, d))
    if cube_candidates:
        cube_candidates.sort(key=lambda t: (-t[0], str(t[1]).lower()))
        ap.cubes_dir = cube_candidates[0][1]
    if ap.policy_script is None and (root / policy.POLICY_SCRIPT_NAME).is_file():
        ap.policy_script = root / policy.POLICY_SCRIPT_NAME
    return ap


def guess_default_assets(repo_root: Optional[str | Path] = None) -> AssetPaths:
    """按仓库本地已知位置探测默认资产（全部可选；不存在则留空）。

    当前部署流程（v14.1 纯自定义 LUT 构建）优先使用 ``out/card-v14.1-port-*`` 快照；
    更早的构建仅作为回退候选。纯自定义构建不需要 NOVALUTS.BIN（仅在显式指定时使用）。
    同时会识别分享包目录结构（gx9nova所需文件分享），方便把 exe 与分享包放在一起直接运行。
    """
    repo = Path(repo_root) if repo_root else REPO_ROOT
    ap = AssetPaths()
    current_dirs: list[Path] = []
    latest = _latest_dir(repo / "out", "card-v14.1-port-")
    if latest is not None:
        current_dirs.append(latest)
    current_dirs += [
        repo / "out" / "card-v14.1-port-20261216",
        repo / "out" / "card-custom-lut-only-20261215",
        repo / "out" / "card-s5l-unified-20261215",
        repo / "out" / "card-lut-float-20261215",
        repo / "out" / "card-nova-gx9-v12",
    ]
    for d in current_dirs:
        if (d / "GX9LDR.BIN").is_file():
            ap.ldr = d / "GX9LDR.BIN"
            break
    if ap.ldr is None:
        sibling = repo.parent / "gx9-nova-gx9" / "gx9-studio" / "out" / "GX9LDR.BIN"
        if sibling.is_file():
            ap.ldr = sibling
    if ap.ldr is not None and (ap.ldr.parent / "NOVAUI.BIN").is_file():
        ap.ui = ap.ldr.parent / "NOVAUI.BIN"
    if ap.ui is None:
        for c in (repo / "out" / "novaui-opt" / "NOVAUI_M.BIN",
                  repo / "out" / "card-v14.1-port-20261216" / "NOVAUI.BIN",
                  repo / "out" / "card-custom-lut-only-20261215" / "NOVAUI.BIN",
                  repo / "out" / "card-nova-gx9-v12" / "NOVAUI.BIN"):
            if c.is_file():
                ap.ui = c
                break
    for name, attr in (
        (repo / "out" / "packages" / "nova-gx9" / "GX9__V15.bin", "bootfw"),
        (repo / "firmware" / "GX9__V15.bin", "official_fw"),
    ):
        if name.is_file():
            setattr(ap, attr, name)
    # 纯自定义 LUT 构建：LUTS 与主程序同目录优先（当前快照），旧统一卡包仅作回退
    luts_dir = None
    if ap.ldr is not None and (ap.ldr.parent / "LUTS").is_dir():
        luts_dir = ap.ldr.parent / "LUTS"
    if luts_dir is None:
        for d in current_dirs:
            if (d / "LUTS").is_dir():
                luts_dir = d / "LUTS"
                break
    if luts_dir is None:
        latest_lut = _latest_dir(repo / "out", "card-custom-lut-")
        if latest_lut is not None and (latest_lut / "LUTS").is_dir():
            luts_dir = latest_lut / "LUTS"
    if luts_dir is not None:
        ap.luts_dir = luts_dir
    ap.policy_script = policy.find_policy_script(repo)

    # 分享包目录自动识别：repo 本身就是分享包时优先采用分享包字段；
    # 否则只补齐仓库探测不到的字段（例如 LUT 源文件夹）。
    try:
        share_root = _find_share_root(repo)
        if share_root is not None:
            share_ap = import_share_package(share_root)
            prefer_share = _is_share_root(repo)
            for attr in ("ldr", "ui", "luts", "bootfw", "luts_dir",
                         "policy_script", "official_fw", "cubes_dir"):
                val = getattr(share_ap, attr)
                if val is None:
                    continue
                if prefer_share or getattr(ap, attr) is None:
                    setattr(ap, attr, val)
            # 仓库/兄弟工作树里可能残留旧版解锁脚本；分享包里有已知锚点版本时优先用分享包
            if share_ap.policy_script is not None:
                cur = ap.policy_script
                if cur is None or not assets.check_file(policy.POLICY_SCRIPT_NAME, cur).ok:
                    ap.policy_script = share_ap.policy_script
    except Exception:
        pass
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
    cubes_dir: Optional[str | Path] = None,
    share_dir: Optional[str | Path] = None,
    repo_root: Optional[str | Path] = None,
) -> AssetPaths:
    """合并默认探测 / 资产目录 / 显式单文件路径（显式优先）。"""
    ap = guess_default_assets(repo_root)
    if share_dir:
        share_ap = import_share_package(share_dir)
        ap = share_ap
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
                        (luts_dir, "luts_dir"), (policy_script, "policy_script"),
                        (official_fw, "official_fw"), (cubes_dir, "cubes_dir")):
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
    boot_check = checks["GX9__V15.bin"]
    policy_check = checks[policy.POLICY_SCRIPT_NAME]
    boot_ok = bool(boot_check.ok and boot_check.anchor is not None and boot_check.anchor.kind == "boot")
    policy_ok = bool(policy_check.status == "ok")
    first_install_ready = bool(overall and boot_ok and policy_ok)
    report = {
        "overall_runtime_ok": overall,
        "items": {k: v.to_dict() for k, v in checks.items()},
        "checks": checks,
        "luts_dir": str(ap.luts_dir) if ap.luts_dir else None,
        "official_fw": str(ap.official_fw) if ap.official_fw else None,
        "cubes_dir": str(ap.cubes_dir) if ap.cubes_dir else None,
        "paths": ap.to_dict(),
        "first_install": {
            "runtime_ok": bool(overall),
            "bootfw_ok": boot_ok,
            "policy_ok": policy_ok,
            "bootfw_kind": (boot_check.anchor.kind if boot_check.anchor is not None else None),
            "ready": first_install_ready,
        },
    }
    return report


def asset_report_text(report: dict) -> str:
    lines = []
    for k, item in report["items"].items():
        st = item.get("status")
        if st == "ok":
            word = "通过"
        elif st == "unknown":
            word = "不是已知版本"
        elif st == "missing":
            word = "未提供（可选）" if k == "NOVALUTS.BIN" else "未提供"
        else:
            word = "读不出来"
        msg = "" if st == "ok" else (item.get("message") or "")
        lines.append(f"  {k:<22} {word}" + (f"  {msg}" if msg else ""))
        if st == "unknown" and item.get("sha256"):
            lines.append(f"      SHA-256：{item['sha256']}")
    if report.get("luts_dir"):
        lines.append(f"  已选择的 LUT 文件夹：{report['luts_dir']}")
    lines.append(f"  程序文件是否齐全：{'是' if report['overall_runtime_ok'] else '否'}")
    return chr(10).join(lines)


def load_card(drive: str) -> card.VolumeTarget:
    """按盘符打开真实可移动卡（只读探测；校验可移动盘与文件系统）。"""
    d = winvol.normalize_drive(drive)
    info = winvol.probe_root(d + "\\")
    if info is None:
        raise Gx9ToolError(f"找不到盘符 {d}，请确认读卡器插好、盘符正确。")
    winvol.assert_writable_volume(info)
    return card.VolumeTarget(info=info, probe=winvol.probe_root)


def _check_runtime_assets(ap: AssetPaths, catalog: assets.AssetCatalog, allow_unknown_runtime: bool,
                          warnings: list[str]) -> tuple[assets.AssetCheck, assets.AssetCheck, bool, bool]:
    ldr_chk = assets.check_file("GX9LDR.BIN", ap.ldr, catalog)
    ui_chk = assets.check_file("NOVAUI.BIN", ap.ui, catalog)
    if ldr_chk.status == "missing":
        raise SafetyError("没有找到主程序 GX9LDR.BIN，请点“修改文件…”选择它的位置。")
    if ldr_chk.status == "unreadable":
        raise SafetyError(f"GX9LDR.BIN 读不出来：{ldr_chk.message}")
    if ldr_chk.status == "unknown" and not allow_unknown_runtime:
        raise SafetyError(
            f"无法识别 GX9LDR.BIN 的版本（不在已知列表中，实际 {ldr_chk.size} B，SHA-256 {ldr_chk.sha256}）。"
            "如果这是你自己编译的版本，可以确认后继续写入。"
        )
    if ldr_chk.status == "unknown":
        warnings.append(f"⚠ 正在写入未识别的 GX9LDR.BIN 版本（{ldr_chk.size} B，SHA-256 {ldr_chk.sha256}），请确认这是你自己编译的版本。")
    if ui_chk.status == "missing":
        raise SafetyError("没有找到界面文件 NOVAUI.BIN，请点“修改文件…”选择它的位置。")
    if not ui_chk.ok:
        raise SafetyError(f"界面文件 NOVAUI.BIN 不是正确的版本（{ui_chk.message}），请换回正确的文件。")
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


def _lut_glyph_warnings(titles: Iterable[str], ui_path: Optional[Path]) -> list[str]:
    """Warn when LUT titles contain non-ASCII characters the NOVAUI font pack cannot draw."""
    if ui_path is None:
        return []
    p = Path(ui_path)
    if not p.is_file():
        return []
    missing = lut.missing_title_chars(titles, p)
    if not missing:
        return []
    detail = "；".join(f"「{t}」缺 {m}" for t, m in missing[:8])
    more = f" 等共 {len(missing)} 个" if len(missing) > 8 else ""
    return [
        "LUT 名称含当前 NOVAUI.BIN 字库没有的字符（相机菜单/浮窗/水印上不会显示）：" + detail + more +
        "。请运行 tools/rebuild_novaui_misans.py 并加 --lut-dir <LUT 文件夹> --update-extra-file "
        "自动补字重建 NOVAUI_M.BIN（详见 tools/README.md），更新锚点后再写卡。"
    ]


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
        raise SafetyError(f"SD 卡上有上次没写完的标记 {card.MARKER_NAME}。请先用“恢复到最近一次写卡前”。")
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
            raise SafetyError("这个主程序版本还需要 NOVALUTS.BIN，请点“修改文件…”选择它的位置。")
        if not luts_chk.ok:
            raise SafetyError(f"NOVALUTS.BIN 不是正确的版本（{luts_chk.message}），请换回正确的文件。")
        writes["NOVALUTS.BIN"] = Path(ap.luts)  # type: ignore[arg-type]
    elif ldr_chk.anchor is None:
        # 未知构建：无法判断它是否需要 NOVALUTS.BIN，不强制但明确警告
        if luts_chk.ok and luts_chk.path is not None:
            writes["NOVALUTS.BIN"] = Path(luts_chk.path)
            notes.append("已选择 NOVALUTS.BIN，会一起写入 SD 卡。")
        elif luts_chk.status == "unknown":
            warnings.append("NOVALUTS.BIN 不是已知版本，已忽略。")
        else:
            warnings.append("认不出主程序版本，无法判断是否需要 NOVALUTS.BIN；需要的话请一起选择。")
    else:
        if luts_chk.ok and luts_chk.path is not None:
            writes["NOVALUTS.BIN"] = Path(luts_chk.path)
            notes.append("已选择 NOVALUTS.BIN，会一起写入 SD 卡。")
        elif luts_chk.status == "unknown":
            warnings.append(f"NOVALUTS.BIN 哈希未知，已忽略（实际 {luts_chk.sha256}）")
        else:
            notes.append("新版本主程序不需要 NOVALUTS.BIN，已省略。")

    # 预烘焙 LUTS 目录（1..64.S5L + S5L.TXT）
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
                "LUT 位置冲突：卡上已有内容不同的 " + "、".join(conflicts[:8]) +
                (f" 等 {len(conflicts)} 个文件" if len(conflicts) > 8 else "") +
                "。如果确认覆盖，请允许覆盖（会先备份旧文件），或者换一张空卡。"
            )
        if luts_added:
            notes.append(f"将写入已经转换好的 LUT：{luts_added} 个文件。")
    elif requires_novaluts is False:
        has_any = bool(final_entries)
        if not has_any:
            warnings.append(
                "SD 卡的 LUTS 文件夹是空的，相机的“我的 LUT”列表会是空的。"
                "请点“修改文件…”选择要写入的 LUT 文件夹一起写入，或者之后在“管理 LUT”里添加。"
            )

    # 清单（只在有 S5L 且内容会变化时写；build_plan 会自动跳过内容一致的）
    if final_entries:
        manifest_path, manifest_dir = _write_manifest_temp(final_entries)
        temp_dirs.append(manifest_dir)
        writes[card.LUTS_MANIFEST] = manifest_path
    else:
        notes.append("SD 卡上没有 LUT 文件。")

    warnings.extend(_lut_glyph_warnings(
        [t for _n, t in final_entries.values()], Path(ap.ui) if ap.ui else None))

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
            notes.append("会先备份，再清理旧版遗留文件：" + "、".join(deletes))
    else:
        present_legacy = [n for n in card.LEGACY_CLEANUP
                          if any(p.name.upper() == n.upper() and p.is_file() for p in root.iterdir())]
        if present_legacy:
            notes.append("按你的选择，保留这些旧版遗留文件：" + "、".join(sorted(present_legacy)))

    notes.append("相机设置 GX9CFG.BIN、其他 LUT 和 SD 卡上的照片都不会被改动。")
    if ldr_chk.anchor is not None:
        notes.append("主程序文件已核对。")
    notes.append("写完后请：安全弹出 SD 卡，插回相机，拔掉电池等约 30 秒再装回开机。"
                 "进入取景画面约 1 秒后，长按 MENU/SET 半秒以上进入 NOVA GX9；长按 AF/AE 约 0.6 秒打开 LUT 浮窗。")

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
    notes = ["相机设置、其他 LUT 和照片不会受影响。会清理这些旧版遗留文件：" + "、".join(card.LEGACY_CLEANUP)]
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
        raise Gx9ToolError("请选择 .cube 文件夹或已经转换好的 LUT 文件夹。")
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
            raise Gx9ToolError(f"文件夹不存在：{src_dir}")
        entries = [p for p in src_dir.iterdir() if p.is_file() and p.suffix.lower() in (".cube", ".vlt")]
        if not entries:
            raise Gx9ToolError("这个文件夹里没有 .cube 文件。")
        if any(p.suffix.lower() == ".vlt" for p in entries):
            raise Gx9ToolError("目前只支持 .cube 文件，还不支持 .vlt；请先把 .VLT 转成 .cube。")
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
        notes.append(f"已把 {len(outputs)} 个 .cube 文件转换成 LUT（放到第 {start_slot} 到 {start_slot + len(outputs) - 1} 个位置）。")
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
            raise SafetyError("LUT 位置冲突（内容不同）：" + "、".join(conflicts[:8]) +
                              "。如果确认覆盖，请允许覆盖（会先备份旧文件）。")
        outputs = pre
        notes.append(f"已选择好的 LUT：{len(pre)} 个文件。")

    final_entries = dict(existing_titles)
    for o in outputs:
        final_entries[o.slot] = (o.name, o.title)
    if final_entries:
        manifest_path, manifest_dir = _write_manifest_temp(final_entries)
        temp_dirs.append(manifest_dir)
        writes[card.LUTS_MANIFEST] = manifest_path
        notes.append("会自动更新 SD 卡上的 LUT 清单，让相机显示正确的名称。")
    notes.append("相机设置、其他 LUT 和照片都不会被改动。写入前会备份，写完会核对，失败会自动还原。")

    ui_check = root / "NOVAUI.BIN"
    if not ui_check.is_file():
        guess_ui = guess_default_assets().ui
        if guess_ui is not None:
            ui_check = guess_ui
    warnings.extend(_lut_glyph_warnings([t for _n, t in final_entries.values()], ui_check))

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
            op = "删除（这次写卡新增的文件）"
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
        "notes": (["检测到上次写卡没有完成的标记，会按备份还原。"] if marker_present else
                  ["会先核对 SD 卡当前内容，防止还原错卡。"]),
        "extra_backups": data.get("extra_backups") or [],
    }


def restore_last(target: card.VolumeTarget, *, backup_root: Optional[str | Path] = None,
                 backup_dir: Optional[str | Path] = None, confirmed: bool,
                 logger=None) -> card.TransactionResult:
    br = Path(backup_root) if backup_root else default_backup_root()
    bd = Path(backup_dir) if backup_dir else card.latest_backup_dir(br)
    if bd is None:
        raise Gx9ToolError(f"在 {br} 里没有找到写卡前的自动备份。")
    return card.restore_from_backup(bd, target, backup_root=br, confirmed=confirmed, logger=logger)
