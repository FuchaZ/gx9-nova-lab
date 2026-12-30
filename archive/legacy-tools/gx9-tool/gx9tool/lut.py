# -*- coding: utf-8 -*-
"""LUT 烘焙适配：调用仓库 ``tools/bake_s5l_gx9.py``（不改动该脚本）+ S5L1 校验。

当前模型（2026-12-15 纯自定义 LUT）：
  * 卡上 ``A:\\LUTS\\1.S5L .. 64.S5L``（总数上限 64，全部为自定义 LUT，槽位从 1 起自动找空位）；
  * 本模块只负责“烘到本地目录 / 校验 / 选槽 / 生成清单”；写卡由 ``service.py`` 走 card 事务。
"""

from __future__ import annotations

import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from . import assets, paths
from .errors import ExternalToolError, Gx9ToolError, SafetyError

__all__ = [
    "S5L17_SIZE",
    "S5L33_SIZE",
    "MAX_SLOTS",
    "S5LInfo",
    "BakedFile",
    "BakeResult",
    "validate_s5l",
    "find_bake_script",
    "bake_batch",
    "existing_slots",
    "plan_slots",
    "render_manifest",
    "collect_luts_dir",
    "ui_font_chars",
    "missing_title_chars",
]

S5L_MAGIC = 0x314C3553
S5L_VERSION = 1
S5L_HEADER = 64
S5L_BEEF = 2944
S5L17_SIZE = 22660      # 64 + 2944 + 17^3 * 4
S5L33_SIZE = 146756     # 64 + 2944 + 33^3 * 4
S5L_FLAG_BEEF9 = 0x01
S5L_FLAG_YCBCR17 = 0x02
S5L_FLAG_YCBCR33 = 0x04
MAX_SLOTS = 64

_SLOT_FILE_RE = re.compile(r"^([1-9]|[1-5][0-9]|6[0-4])\.S5L$", re.IGNORECASE)


@dataclass(frozen=True)
class S5LInfo:
    path: Path
    size: int
    sha256: str
    grid: int
    flags: int
    title: str
    style: int


def validate_s5l(path: str | Path) -> S5LInfo:
    """校验一个 S5L1 文件（大小 / magic / version / flags / CRC32）。失败抛 SafetyError。"""
    p = Path(path)
    if not p.is_file():
        raise SafetyError(f"找不到 LUT 文件：{p}")
    raw = p.read_bytes()
    if len(raw) not in (S5L17_SIZE, S5L33_SIZE):
        raise SafetyError(f"{p.name}: 不是有效的 LUT 文件（大小不对）")
    magic, ver, flags, crc, title_b, reserved = struct.unpack_from("<4I24s24s", raw, 0)
    grid = 17 if len(raw) == S5L17_SIZE else 33
    want_flag = S5L_FLAG_YCBCR17 if grid == 17 else S5L_FLAG_YCBCR33
    if magic != S5L_MAGIC:
        raise SafetyError(f"{p.name}: 不是有效的 LUT 文件（文件头不对）")
    if ver != S5L_VERSION:
        raise SafetyError(f"{p.name}: 不是有效的 LUT 文件（版本不对）")
    if (flags & (S5L_FLAG_BEEF9 | want_flag)) != (S5L_FLAG_BEEF9 | want_flag):
        raise SafetyError(f"{p.name}: 不是有效的 LUT 文件（格式不对）")
    calc = zlib.crc32(raw[S5L_HEADER:]) & 0xFFFFFFFF
    if calc != crc:
        raise SafetyError(f"{p.name}: LUT 文件内容损坏（校验不一致）")
    title = title_b.split(b"\x00", 1)[0].decode("utf-8", errors="replace")
    return S5LInfo(path=p, size=len(raw), sha256=assets.sha256_file(p), grid=grid, flags=flags,
                   title=title, style=reserved[23])


NOVAUI_MAGIC = 0x4955564E


def ui_font_chars(ui_path: str | Path) -> Optional[set[str]]:
    """Return every codepoint with a glyph in a NOVAUI.BIN v4 pack (union of f0/f1/f2).

    Pure stdlib; returns ``None`` when the file is missing or is not a NOVAUI v4 pack.
    """
    try:
        raw = Path(ui_path).read_bytes()
    except OSError:
        return None
    if len(raw) < 108:
        return None
    magic, ver, _total = struct.unpack_from("<III", raw, 0)
    if magic != NOVAUI_MAGIC or ver != 4:
        return None
    chars: set[str] = set()
    for i in range(3):
        off = struct.unpack_from("<I", raw, 12 + 4 * i)[0]
        if off + 8 > len(raw):
            return None
        _line_h, _pad, cnt, _pad2 = struct.unpack_from("<HHHH", raw, off)
        if off + 8 + cnt * 12 > len(raw):
            return None
        for j in range(cnt):
            cp = struct.unpack_from("<H", raw, off + 8 + j * 12 + 4)[0]
            if cp:
                chars.add(chr(cp))
    return chars


def missing_title_chars(titles: Iterable[str], ui_path: str | Path) -> list[tuple[str, str]]:
    """Return ``[(title, missing_chars)]`` for LUT titles whose non-ASCII chars are absent from NOVAUI."""
    covered = ui_font_chars(ui_path)
    if covered is None:
        return []
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for title in titles:
        t = title or ""
        if not t or t in seen:
            continue
        seen.add(t)
        miss = "".join(dict.fromkeys(ch for ch in t if ord(ch) > 0x7F and ch not in covered))
        if miss:
            out.append((t, miss))
    return out


@dataclass
class BakedFile:
    slot: int
    name: str
    path: Path
    size: int
    sha256: str
    title: str
    grid: int
    style: int

    def to_dict(self) -> dict:
        return {"slot": self.slot, "name": self.name, "path": str(self.path), "size": self.size,
                "sha256": self.sha256, "title": self.title, "grid": self.grid, "style": self.style}


@dataclass
class BakeResult:
    ok: bool
    message: str
    outputs: list[BakedFile] = field(default_factory=list)
    summary: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"ok": self.ok, "message": self.message,
                "outputs": [o.to_dict() for o in self.outputs], "summary": list(self.summary)}


def find_bake_script(repo_root: Optional[str | Path] = None) -> Path:
    cands: list[Path] = []
    if getattr(sys, "frozen", False):
        cands.append(paths.bundle_dir() / "tools" / "bake_s5l_gx9.py")
    root = Path(repo_root) if repo_root else paths.repo_root()
    cands.append(root / "tools" / "bake_s5l_gx9.py")
    for p in cands:
        if p.is_file():
            return p
    raise ExternalToolError(f"找不到 LUT 转换工具（tools/bake_s5l_gx9.py）：{cands[0]}", stage="bake")


_SUPPORTS_START_CACHE: dict[str, bool] = {}


def _supports_start(script: Path) -> bool:
    key = str(script)
    if key in _SUPPORTS_START_CACHE:
        return _SUPPORTS_START_CACHE[key]
    try:
        proc = subprocess.run(paths.script_command(script, ["--help"]), capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60)
        supported = "--start" in (proc.stdout or "")
    except Exception:
        supported = False
    _SUPPORTS_START_CACHE[key] = supported
    return supported


def bake_batch(cubes_dir: str | Path, out_dir: str | Path, *, size: int = 17, start: Optional[int] = None,
               repo_root: Optional[str | Path] = None, script: Optional[str | Path] = None,
               timeout: int = 600) -> BakeResult:
    """批量烘焙 ``cubes_dir`` 里的 .cube 到 ``out_dir``（nova 槽命名 ``N.S5L``）。

    ``start`` 为 None 时用脚本默认（1）；脚本不支持 ``--start`` 时只允许 start=None/1。
    返回前逐个校验 S5L1 头与 CRC32。
    """
    if size not in (17, 33):
        raise Gx9ToolError("LUT 精度只能是 17 或 33。")
    src_dir = Path(cubes_dir)
    if not src_dir.is_dir():
        raise Gx9ToolError(f"文件夹不存在：{src_dir}")
    dst_dir = Path(out_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    bake_script = Path(script) if script else find_bake_script(repo_root)

    entries = [p for p in src_dir.iterdir() if p.is_file() and p.suffix.lower() in (".cube", ".vlt")]
    if not entries:
        raise Gx9ToolError("这个文件夹里没有 .cube 文件。")
    if any(p.suffix.lower() == ".vlt" for p in entries):
        raise ExternalToolError("目前只支持 .cube 文件，还不支持 .vlt；请先把 .VLT 转成 .cube。", stage="bake")
    count = len(entries)
    start_slot = 1 if start is None else int(start)
    if start_slot < 1 or start_slot + count - 1 > MAX_SLOTS:
        raise SafetyError(f"最多只能放 64 个 LUT：现在从第 {start_slot} 个开始放 {count} 个，超出了范围。")
    supports_start = _supports_start(bake_script)
    if start_slot != 1 and not supports_start:
        raise ExternalToolError("当前 LUT 转换工具版本较旧，不支持指定位置；请更新工具，或者把新 LUT 放到前面空位。",
                                stage="bake")

    cmd = paths.script_command(bake_script, [
        "--batch", str(src_dir), "--out-dir", str(dst_dir),
        "--nova-slots", "--size", str(size),
    ])
    if supports_start:
        cmd += ["--start", str(start_slot)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise ExternalToolError(f"转换 LUT 超时（超过 {timeout} 秒）", stage="bake") from exc
    except OSError as exc:
        raise ExternalToolError(f"无法运行 LUT 转换工具：{exc}", stage="bake") from exc
    summary = [ln.strip() for ln in (proc.stdout or "").splitlines()
               if ln.strip().startswith(("[BAKED]", "[WARN]"))][:64]
    if proc.returncode != 0:
        err_tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
        raise ExternalToolError("转换 LUT 失败（退出码 %d）：%s" % (proc.returncode, " | ".join(err_tail)),
                                stage="bake", detail="\n".join(summary))

    outputs: list[BakedFile] = []
    for slot in range(start_slot, start_slot + count):
        name = f"{slot}.S5L"
        p = dst_dir / name
        if not p.is_file():
            raise ExternalToolError(f"转换后没有找到预期的 LUT 文件：{name}", stage="verify")
        info = validate_s5l(p)
        outputs.append(BakedFile(slot=slot, name=name, path=p, size=info.size, sha256=info.sha256,
                                 title=info.title, grid=info.grid, style=info.style))
    return BakeResult(ok=True, message=f"已转换 {len(outputs)} 个 LUT（放到第 {start_slot} 到 {start_slot + count - 1} 个位置）",
                      outputs=outputs, summary=summary)


def existing_slots(root: str | Path) -> dict[int, Path]:
    """读取卡上 ``LUTS/<n>.S5L`` 的占用情况（只读）。"""
    luts = Path(root) / "LUTS"
    out: dict[int, Path] = {}
    if not luts.is_dir():
        return out
    try:
        for p in luts.iterdir():
            m = _SLOT_FILE_RE.match(p.name)
            if m and p.is_file():
                out[int(m.group(1))] = p
    except OSError:
        return out
    return out


def plan_slots(occupied: Iterable[int], count: int, *, start: Optional[int] = None,
               overwrite: bool = False) -> int:
    """选择连续槽位起始号。默认自动找第一段连续空闲槽；显式 start 时检查冲突/上限。"""
    if count <= 0:
        raise Gx9ToolError("没有要写入的 LUT。")
    occupied_set = {int(x) for x in occupied}
    if start is not None:
        s = int(start)
        if s < 1 or s + count - 1 > MAX_SLOTS:
            raise SafetyError(f"位置超出范围：从第 {s} 个开始放 {count} 个，最多只能有 64 个。")
        conflicts = [n for n in range(s, s + count) if n in occupied_set]
        if conflicts and not overwrite:
            raise SafetyError(
                "LUT 位置冲突：LUTS/" + "、".join(f"{n}.S5L" for n in conflicts) +
                " 已经有内容不同的文件；请换一个位置，或者允许覆盖（会先备份旧文件）。"
            )
        return s
    for s in range(1, MAX_SLOTS - count + 2):
        if all(n not in occupied_set for n in range(s, s + count)):
            return s
    raise SafetyError(f"64 个 LUT 位置都满了，放不下连续的 {count} 个；"
                      "请指定要替换哪个位置，并允许覆盖（会先备份旧文件）。")


def render_manifest(entries: dict[int, tuple[str, str]]) -> str:
    """生成 ``LUTS/S5L.TXT`` 清单文本。``entries``: slot -> (文件名, 标题)。"""
    lines = ["# LUTS manifest (1..64.S5L; generated by gx9工具)"]
    for slot in sorted(entries):
        name, title = entries[slot]
        title = (title or "").replace("\t", " ").strip()
        lines.append(f"{name}\t{title}" if title else name)
    return "\n".join(lines) + "\n"


def collect_luts_dir(luts_dir: str | Path) -> tuple[list[BakedFile], Optional[str]]:
    """读取并校验一个预烘焙 LUTS 目录（例如 ``out/card-s5l-unified-20261215/LUTS``）。

    返回 (文件列表, 目录中的 S5L.TXT 文本或 None)。只接受 ``1.S5L..64.S5L``。
    """
    d = Path(luts_dir)
    if not d.is_dir():
        raise Gx9ToolError(f"找不到 LUT 文件夹：{d}")
    out: list[BakedFile] = []
    for p in sorted(d.iterdir(), key=lambda x: x.name):
        if not p.is_file():
            continue
        m = _SLOT_FILE_RE.match(p.name)
        if not m:
            continue
        info = validate_s5l(p)
        out.append(BakedFile(slot=int(m.group(1)), name=f"{int(m.group(1))}.S5L", path=p, size=info.size,
                             sha256=info.sha256, title=info.title, grid=info.grid, style=info.style))
    if not out:
        raise Gx9ToolError(f"这个文件夹里没有可用的 LUT 文件：{d}")
    manifest_p = d / "S5L.TXT"
    manifest = manifest_p.read_text(encoding="utf-8", errors="replace") if manifest_p.is_file() else None
    return out, manifest


def make_temp_dir(prefix: str = "gx9tool-lut-") -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix))


def copy_to_dir(src: Path, dst_dir: Path, name: str) -> Path:
    dst_dir.mkdir(parents=True, exist_ok=True)
    out = dst_dir / name
    shutil.copyfile(src, out)
    return out
