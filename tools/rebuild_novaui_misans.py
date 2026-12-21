#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rebuild_novaui_misans.py -- rebuild a repacked NOVAUI.BIN with MiSans-Medium CJK glyphs.

Input: an already repacked 2-bit NOVAUI.BIN (level A/B/C output with can_count=1, e.g.
``out/novaui-opt/NOVAUI_C.BIN``).  Every CJK glyph (U+4E00..U+9FFF) in f0/f1/f2 is
replaced by a freshly rasterised glyph from the given MiSans TTF; ASCII glyphs (Barlow) and
the 13 non-CJK symbol glyphs are kept byte-for-byte (MiSans has no U+25B6/U+25C0, and the
Barlow ASCII face is part of the UI design).  Non-font segments (badge/home/can0/wm/m43)
are copied verbatim, the pack layout is the same as the repack tool's output (2-bit AA,
tight glyph tables, can_count=1, header 108 B).

Extra CJK characters listed in ``--extra-chars-file`` are added as well (one UTF-8
character per occurrence, ``#`` comment lines ignored; every extra must be a CJK codepoint
and must exist in the font's cmap).  All three fonts share the union of the base CJK set
and the extra set, so f2 (which originally carried only a subset) gets every glyph too.

Rasterisation rules (matched to the existing fonts' metrics):
  * pixel size = the font's CJK advance width (f0=17, f1=21, f2=25)
  * advance is kept (17/21/25) so UI text widths do not change
  * horizontal offset bx = (adv - w) // 2
  * vertical offset by = baseline - h, where baseline = max(by+h) of the base CJK glyphs
    (f0=20, f1=25, f2=32)
  * alpha quantised like the 4-bit -> 2-bit conversion: q4 = round(a/17), q2 = (q4*3+7)//15
  * 2-bit packing: (w+3)>>2 bytes per row, 4 pixels per byte MSB-first, flags bit0 = 0

Requires Pillow (PIL) and fontTools (cmap coverage check); standard library otherwise.

Usage:
  python tools/rebuild_novaui_misans.py --in out/novaui-opt/NOVAUI_C.BIN \
      --font "C:/Users/<user>/AppData/Roaming/misyrup/fonts/MiSans-Medium.ttf" \
      --extra-chars-file out/novaui-opt/misans_extra_chars.txt \
      --out out/novaui-opt/NOVAUI_M.BIN
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import repack_novaui as R  # noqa: E402

NOVAUI_MAX_SZ = 221184  # firmware gx9_ui.h: max A:\NOVAUI.BIN size
CJK_LO, CJK_HI = 0x4E00, 0x9FFF
ALPHA_THRESHOLD = 16


def is_cjk(cp: int) -> bool:
    return CJK_LO <= cp <= CJK_HI


@dataclass(frozen=True)
class FontMetrics:
    index: int
    adv: int      # CJK advance in this font
    baseline: int  # glyph bottom row (by + h)
    size: int     # raster pixel size (em)


def plan_metrics(index: int, font: R.Font) -> FontMetrics:
    cjk = [g for g in font.glyphs if is_cjk(g.cp) and not g.is_empty]
    if not cjk:
        raise R.RepackError(f"font{index}: no CJK glyphs to derive metrics from")
    adv = Counter(g.adv for g in cjk).most_common(1)[0][0]
    baseline = max(g.by + g.h for g in cjk)
    return FontMetrics(index=index, adv=adv, baseline=baseline, size=adv)


class Rasterizer:
    """MiSans rasteriser producing NOVAUI 2-bit glyphs."""

    def __init__(self, font_path: Path):
        try:
            from PIL import Image, ImageDraw, ImageFont
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise R.RepackError("Pillow is required (pip install pillow)") from exc
        self._Image = Image
        self._ImageDraw = ImageDraw
        self._ImageFont = ImageFont
        self.font_path = str(font_path)
        self._fonts: dict[int, object] = {}

    def _font(self, size: int):
        if size not in self._fonts:
            self._fonts[size] = self._ImageFont.truetype(self.font_path, size)
        return self._fonts[size]

    def _raster_alpha(self, ch: str, size: int):
        Image, ImageDraw = self._Image, self._ImageDraw
        font = self._font(size)
        pad = size * 2
        img = Image.new("L", (pad * 2, pad * 2), 0)
        ImageDraw.Draw(img).text((pad, pad), ch, font=font, fill=255)
        img = img.point(lambda v: v if v >= ALPHA_THRESHOLD else 0)
        bbox = img.getbbox()
        if bbox is None:
            return None, 0, 0
        crop = img.crop(bbox)
        return crop, crop.width, crop.height

    def glyph(self, ch: str, m: FontMetrics, line_h: int) -> R.Glyph:
        cp = ord(ch)
        size = m.size
        crop, w, h = self._raster_alpha(ch, size)
        # Shrink the raster size if the tight bitmap would exceed the advance / line box.
        while crop is not None and (w > m.adv or h > m.baseline) and size > 8:
            size -= 1
            crop, w, h = self._raster_alpha(ch, size)
        if crop is None or w == 0 or h == 0:
            raise R.RepackError(f"U+{cp:04X} ({ch}): empty raster")
        if w > 255 or h > 255:
            raise R.RepackError(f"U+{cp:04X} ({ch}): raster {w}x{h} too large")
        bx = max(0, (m.adv - w) // 2)
        by = m.baseline - h
        if by < 0:
            by = 0
        if by + h > line_h:
            raise R.RepackError(f"U+{cp:04X} ({ch}): glyph box {by}+{h} exceeds line_h {line_h}")
        pixels = crop.tobytes()
        rb2 = (w + 3) >> 2
        data = bytearray(rb2 * h)
        for y in range(h):
            row = pixels[y * w:(y + 1) * w]
            base = y * rb2
            for x, a in enumerate(row):
                q4 = min(15, (a + 8) // 17)
                q2 = (q4 * 3 + 7) // 15
                if q2:
                    data[base + (x >> 2)] |= q2 << (6 - ((x & 3) << 1))
        return R.Glyph(cp=cp, bx=bx, by=by, w=w, h=h, adv=m.adv, flags=0, data=bytes(data))


def load_extra_chars(path: Path) -> set[int]:
    cps: set[int] = set()
    for ln, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        for ch in s:
            cp = ord(ch)
            if cp <= 0x7F:
                raise R.RepackError(f"{path}:{ln}: ASCII character {ch!r} in extra charset")
            if not is_cjk(cp):
                raise R.RepackError(f"{path}:{ln}: non-CJK character U+{cp:04X} ({ch}) in extra charset")
            cps.add(cp)
    return cps


def _decode_s5l_title(path: Path) -> str:
    """Read the UTF-8 title field of an S5L1 file (header bytes 16..39)."""
    try:
        with path.open("rb") as fh:
            head = fh.read(40)
    except OSError:
        return ""
    if len(head) < 40:
        return ""
    return head[16:40].split(b"\x00", 1)[0].decode("utf-8", errors="ignore")


def _decode_cube_title(path: Path) -> str:
    """Read a .cube/.CUB TITLE header (same rule as tools/bake_s5l_gx9.py; else file stem)."""
    title = path.stem
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            for raw in fh:
                s = raw.lstrip("\ufeff").strip()
                if not s or s.startswith("#"):
                    continue
                parts = s.split()
                key = parts[0].upper()
                if key == "TITLE":
                    title = s[5:].strip().strip('"').strip("'")
                elif key in ("LUT_3D_SIZE", "LUT_1D_SIZE", "DOMAIN_MIN", "DOMAIN_MAX",
                             "LUT_3D_INPUT_RANGE", "LUT_1D_INPUT_RANGE"):
                    continue
                else:
                    try:
                        float(parts[0])
                        break
                    except (ValueError, IndexError):
                        continue
    except OSError:
        pass
    return title


def scan_lut_title_chars(paths: Iterable[str | Path]) -> tuple[set[int], list[str], int]:
    """Collect CJK codepoints from LUT titles under *paths* (.S5L/.cube/.CUB, recursive).

    Returns (cjk_codepoints, ignored_non_cjk_non_ascii_chars, files_scanned).
    A directory is scanned recursively; a single file is accepted as well.
    """
    cps: set[int] = set()
    ignored: set[str] = set()
    seen: set[Path] = set()
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            raise R.RepackError(f"LUT path not found: {p}")
        entries = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in entries:
            try:
                f = f.resolve()
            except OSError:
                pass
            if f in seen:
                continue
            suf = f.suffix.lower()
            if suf not in (".s5l", ".cube", ".cub"):
                continue
            seen.add(f)
            title = _decode_s5l_title(f) if suf == ".s5l" else _decode_cube_title(f)
            for ch in title:
                cp = ord(ch)
                if is_cjk(cp):
                    cps.add(cp)
                elif cp > 0x7F:
                    ignored.add(ch)
    return cps, sorted(ignored), len(seen)


def append_extra_chars(path: Path, cps: Iterable[int]) -> list[int]:
    """Append CJK codepoints that are not yet present in *path*; returns added codepoints."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig") if path.is_file() else ""
    existing: set[int] = set()
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        for ch in s:
            if is_cjk(ord(ch)):
                existing.add(ord(ch))
    new = sorted(cp for cp in set(cps) if is_cjk(cp) and cp not in existing)
    if not new:
        return []
    if text and not text.endswith("\n"):
        text += "\n"
    text += "".join(chr(c) for c in new) + "\n"
    path.write_text(text, encoding="utf-8")
    return new


def font_cmap(path: Path) -> set[int]:
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:  # pragma: no cover
        raise R.RepackError("fontTools is required for cmap coverage check (pip install fonttools)") from exc
    tt = TTFont(str(path))
    return set(tt.getBestCmap().keys())


def rebuild(base: R.Pack, raster: Rasterizer, extra: set[int],
            single_font: bool = False) -> tuple[bytes, list[dict]]:
    if base.can_count != 1 or len(base.cans) != 1:
        raise R.RepackError("base pack must be a repacked level A/B/C output (can_count=1)")
    new_fonts: list[R.Font] = []
    stats: list[dict] = []
    all_cjk: set[int] = set(extra)
    for font in base.fonts:
        all_cjk |= {g.cp for g in font.glyphs if is_cjk(g.cp)}
    for i, font in enumerate(base.fonts):
        m = plan_metrics(i, font)
        base_cjk = {g.cp for g in font.glyphs if is_cjk(g.cp)}
        final_cjk = all_cjk
        glyphs: list[R.Glyph] = []
        replaced = 0
        for g in font.glyphs:
            if is_cjk(g.cp):
                glyphs.append(raster.glyph(chr(g.cp), m, font.line_h))
                replaced += 1
            else:
                glyphs.append(g)
        added = 0
        for cp in sorted(final_cjk - base_cjk):
            glyphs.append(raster.glyph(chr(cp), m, font.line_h))
            added += 1
        glyphs.sort(key=lambda g: g.cp)
        if len({g.cp for g in glyphs}) != len(glyphs):
            raise R.RepackError(f"font{i}: duplicate code points after rebuild")
        new_fonts.append(R.Font(line_h=font.line_h, pad=font.pad, pad2=font.pad2, glyphs=glyphs))
        stats.append({"font": i, "cjk_old": len(base_cjk), "cjk_new": len(final_cjk),
                      "replaced": replaced, "added": added, "metrics": m})
    pack = R.Pack(header=base.header, fonts=new_fonts, badge=base.badge,
                  homes=list(base.homes), cans=[base.cans[0]], wm=base.wm, m43=base.m43,
                  layout=[], can_count=1, single_font=single_font)
    blob = R.build_pack(pack, "B", single_font=single_font)
    return blob, stats


def verify(blob: bytes, base: R.Pack, extra: set[int], cmap: set[int],
           single_font: bool = False) -> list[str]:
    problems = list(R.selfcheck_structure(blob))
    if problems:
        return problems
    out = R.parse_pack(blob, "output")
    if len(blob) > NOVAUI_MAX_SZ:
        problems.append(f"size {len(blob)} exceeds NOVAUI_MAX_SZ {NOVAUI_MAX_SZ}")
    if out.can_count != 1 or len(out.cans) != 1:
        problems.append("can_count is not 1")
    for name in ("badge", "wm", "m43"):
        if getattr(out, name) != getattr(base, name):
            problems.append(f"{name} segment changed")
    for i in range(3):
        if out.homes[i] != base.homes[i]:
            problems.append(f"home{i} segment changed")
    if out.cans[0] != base.cans[0]:
        problems.append("can0 segment changed")
    all_base_cjk: set[int] = set(extra)
    for f in base.fonts:
        all_base_cjk |= {g.cp for g in f.glyphs if is_cjk(g.cp)}
    for i in range(3):
        if single_font:
            sf, of = base.fonts[2], out.fonts[0]
        else:
            sf, of = base.fonts[i], out.fonts[i]
        if (of.line_h, of.pad, of.pad2) != (sf.line_h, sf.pad, sf.pad2):
            problems.append(f"font{i}: header fields changed")
        s_map = {g.cp: g for g in sf.glyphs}
        o_map = {g.cp: g for g in of.glyphs}
        exp_cjk = all_base_cjk
        got_cjk = {cp for cp in o_map if is_cjk(cp)}
        if got_cjk != exp_cjk:
            problems.append(f"font{i}: CJK set mismatch (got {len(got_cjk)}, want {len(exp_cjk)})")
        # non-CJK glyphs must be byte-identical to the base
        for cp, sg in s_map.items():
            if is_cjk(cp):
                continue
            og = o_map.get(cp)
            if og is None or (og.bx, og.by, og.w, og.h, og.adv, og.flags, og.data) != (
                    sg.bx, sg.by, sg.w, sg.h, sg.adv, sg.flags, sg.data):
                problems.append(f"font{i}: non-CJK U+{cp:04X} changed")
        for cp in exp_cjk:
            g = o_map.get(cp)
            if g is None:
                problems.append(f"font{i}: missing CJK U+{cp:04X}")
                continue
            if g.flags & 1:
                problems.append(f"font{i}: U+{cp:04X} not 2-bit")
            if g.is_empty or len(g.data) != g.glyph_size() or not any(g.data):
                problems.append(f"font{i}: U+{cp:04X} has empty/bad glyph data")
        for cp in sorted(extra):
            if cp not in cmap:
                problems.append(f"MiSans missing extra U+{cp:04X}")
    for cp in (0x7406, 0x8D1F):  # 理, 负 -- the two chars needed by the Ricoh LUT names
        for i in range(3):
            if cp not in {g.cp for g in out.fonts[i].glyphs}:
                problems.append(f"font{i}: required U+{cp:04X} missing")
    return problems


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Rebuild NOVAUI.BIN with MiSans-Medium CJK glyphs (+ extra charset).")
    ap.add_argument("--in", dest="in_path", required=True, help="base NOVAUI.BIN (level C / 2-bit output)")
    ap.add_argument("--font", help="MiSans TTF/OTF path (default: %%APPDATA%%/misyrup/fonts/MiSans-Medium.ttf)")
    ap.add_argument("--extra-chars-file", required=True, help="UTF-8 text with extra CJK characters")
    ap.add_argument("--out", required=True, help="output NOVAUI.BIN path")
    ap.add_argument("--lut-dir", action="append", default=[], dest="lut_dirs", metavar="PATH",
                    help="scan LUT titles (.S5L/.cube/.CUB) under PATH for CJK chars (repeatable)")
    ap.add_argument("--update-extra-file", action="store_true",
                    help="after a successful rebuild, append newly scanned LUT chars to --extra-chars-file")
    ap.add_argument("--single-font", action="store_true", default=True,
                    help="output a single-master-font pack (F0=F1=F2 all point to the 24.5pt F2 font; default)")
    ap.add_argument("--multi-font", action="store_true",
                    help="output the legacy 3-font noise (exceeds current NOVAUI_MAX_SZ with MiSans glyph set)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if args.multi_font:
        args.single_font = False

    in_path = Path(args.in_path)
    font_path: Optional[Path] = None
    if args.font:
        font_path = Path(args.font)
    else:
        for env_name in ("APPDATA", "LOCALAPPDATA"):
            base = os.environ.get(env_name, "")
            if not base:
                continue
            cand = Path(base) / "misyrup" / "fonts" / "MiSans-Medium.ttf"
            if cand.is_file():
                font_path = cand
                break
        if font_path is None:
            cand = Path.home() / "AppData" / "Roaming" / "misyrup" / "fonts" / "MiSans-Medium.ttf"
            if cand.is_file():
                font_path = cand
    if font_path is None:
        ap.error("--font is required (no default MiSans-Medium.ttf found)")
    out_path = Path(args.out)
    extra_path = Path(args.extra_chars_file)
    try:
        data = in_path.read_bytes()
        base = R.parse_pack(data, str(in_path))
        if not font_path.is_file():
            raise R.RepackError(f"font file not found: {font_path}")
        extra = load_extra_chars(extra_path)
        if not extra:
            raise R.RepackError("extra charset is empty")
        base_cjk: set[int] = set()
        for f in base.fonts:
            base_cjk |= {g.cp for g in f.glyphs if is_cjk(g.cp)}
        lut_cps: set[int] = set()
        ignored_lut: list[str] = []
        lut_files = 0
        newly_added: list[int] = []
        if args.lut_dirs:
            lut_cps, ignored_lut, lut_files = scan_lut_title_chars(args.lut_dirs)
            newly_added = sorted(cp for cp in lut_cps if cp not in extra and cp not in base_cjk)
            extra |= lut_cps
        cmap = font_cmap(font_path)
        missing = sorted(cp for cp in extra if cp not in cmap)
        if missing:
            raise R.RepackError("MiSans lacks chars: " + "".join(chr(c) for c in missing))
        missing_base = sorted(cp for cp in base_cjk if cp not in cmap)
        if missing_base:
            raise R.RepackError("MiSans lacks base CJK chars: " + "".join(chr(c) for c in missing_base))
        raster = Rasterizer(font_path)
        blob, stats = rebuild(base, raster, extra, single_font=args.single_font)
    except R.RepackError as exc:
        print(f"rebuild_novaui_misans: {exc}", file=sys.stderr)
        return 1

    problems = verify(blob, base, extra, cmap, single_font=args.single_font)
    if problems:
        print(f"rebuild_novaui_misans: self-check FAILED ({len(problems)}); {out_path} not written:",
              file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(blob)
        on_disk = out_path.read_bytes()
    except OSError as exc:
        print(f"rebuild_novaui_misans: cannot write {out_path}: {exc}", file=sys.stderr)
        return 1
    if on_disk != blob or verify(on_disk, base, extra, cmap, single_font=args.single_font):
        print("rebuild_novaui_misans: on-disk verification failed", file=sys.stderr)
        return 1

    extra_appended: list[int] = []
    if args.update_extra_file and newly_added:
        try:
            extra_appended = append_extra_chars(extra_path, newly_added)
        except OSError as exc:
            print(f"rebuild_novaui_misans: cannot update {extra_path}: {exc}", file=sys.stderr)
            return 1

    if not args.quiet:
        out_pack = R.parse_pack(on_disk, "output")
        print(f"input : {in_path}  {len(data)} B  sha256 {hashlib.sha256(data).hexdigest()}")
        print(f"font  : {font_path}")
        if args.lut_dirs:
            print(f"luts  : {lut_files} files scanned under {', '.join(str(p) for p in args.lut_dirs)}; "
                  f"{len(lut_cps)} CJK chars found; {len(newly_added)} new"
                  + (f" ({''.join(chr(c) for c in newly_added)})" if newly_added else ""))
            if ignored_lut:
                print("luts  : ignored non-CJK non-ASCII chars: " + "".join(ignored_lut))
        if args.update_extra_file and newly_added:
            print(f"extra-file: appended {len(extra_appended)} chars to {extra_path}: "
                  + "".join(chr(c) for c in extra_appended))
        print(f"extra : {len(extra)} chars ({args.extra_chars_file})")
        print(f"output: {out_path}  {len(on_disk)} B  sha256 {hashlib.sha256(on_disk).hexdigest()}  "
              f"({len(on_disk) - len(data):+,} B), budget left {NOVAUI_MAX_SZ - len(on_disk):,} B "
              f"of {NOVAUI_MAX_SZ:,}" + ("  [single-font]" if args.single_font else ""))
        sizes = {n: s for n, _, s in out_pack.layout}
        for st in stats:
            i = st["font"]
            if args.single_font and i != 2:
                continue
            m: FontMetrics = st["metrics"]
            seg_name = "font0" if args.single_font else f"font{i}"
            print(f"  font{i}: CJK {st['cjk_old']} -> {st['cjk_new']} "
                  f"(replaced {st['replaced']}, added {st['added']}); "
                  f"adv={m.adv} baseline={m.baseline} size={m.size}; segment {sizes[seg_name]} B")
        print("selfcheck: PASS (structure, 2-bit fonts, MiSans CJK set, Barlow/symbols untouched, "
              "per-font ascending tables, <= NOVAUI_MAX_SZ)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
