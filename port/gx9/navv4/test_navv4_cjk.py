#!/usr/bin/env python3
"""test_navv4_cjk.py -- offline regression for the CJK language pack (no MCU, no unicorn).

Why this exists (2026-12-11): the card's Chinese menu came out with missing strokes / half
characters / blank boxes.  The cause was NOT the encoding or a glyph-index mix-up -- the pack's
glyphs matched a reference raster of the same face at 343/343 -- it was the FONT WEIGHT:
NotoSansSC-VF.ttf is a variable font whose fvar wght axis DEFAULTS to 100 (Thin), and the build
never touched the axis, so every ideograph was rasterised as a thin face.  At 13..27 px the thin
strokes quantise to 4-bit coverage with entire strokes dropping to zero.

This test pins that down at three levels, so a regression cannot silently come back:

  C1  the pack is loadable at all: NLNG v1, one zh block, block bytes <= the payload's LANG_MAX
      (navv4 compiles i18n_pack.c with -DLANG_MAX=(80u*1024u): a bigger block is rejected whole and
      the UI would fall back to English).
  C2  the block structure is sound: LBLK, sorted+unique string ids, sorted+unique code points per
      pack, every glyph's blob offset inside the blob, every non-empty glyph decodes to w*h values.
  C3  text is correct UTF-8: every id equals FNV-1a of its English source line (en.txt), every
      translation decodes as UTF-8 and equals the zh.txt line that produced it -- i.e. what the
      camera will draw is exactly what the translation file says.
  C4  every character of every translated string is present in every font pack that string is drawn
      with (the @font groups of zh.txt).  A missing glyph would paint gfx.c's '?' fallback.
  C5  stroke weight: each pack's median ink ratio must stay near the pinned Light-weight value.  The
      thin (wght=100) pack scores ~0.34 on F_ROW; the pinned wght=300 pack scores ~0.42.  The thresholds
      sit between the two, so a build that forgets NOVA_CJK_WGHT / the fvar default fails here.

usage: python port/gx9/navv4/test_navv4_cjk.py [--pack out/NOVALANG.BIN]
                                               [--zh  port/gx9/cjk/lang/zh.txt]
                                               [--en  port/gx9/cjk/lang/en.txt]
                                               [--lang-max 65536]
exit 0 = every assertion passed.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]                     # the gx9-nova-menu work tree
DEFAULT_PACK = HERE / "out" / "NOVALANG.BIN"
DEFAULT_ZH = ROOT / "port" / "gx9" / "cjk" / "lang" / "zh.txt"
DEFAULT_EN = ROOT / "port" / "gx9" / "cjk" / "lang" / "en.txt"

PACKS = ["F_XS", "F_SM", "F_MD", "F_MDB", "F_LG", "F_ROW", "F_XL", "F_S9L"]
FONT_SIZE = {"F_XS": 13, "F_SM": 16, "F_MD": 20, "F_MDB": 20, "F_LG": 27, "F_ROW": 24, "F_XL": 50}
# fonts mklang.py never packs: i18n_pack.c borrows F_MD for F_MDB and F_LG for F_XL, F_S9L is never
# drawn by this page.  An empty pack here is CORRECT, not a failure.
NEVER_PACKED = {"F_MDB", "F_XL", "F_S9L"}
# median ink floor per pack.  Reference values: shipped wght=300 -> F_XS .545 F_SM .480 F_MD .408
# F_LG .381 F_ROW .419 ; the thin wght=100 pack (the 2026-12-10 regression) -> .490 .433 .353 .321 .343.
# The floors sit between the two, so a build that loses the weight pin and falls back to the VF's fvar
# default (100 = Thin) fails here.
# 2026-12-11: the LUT-page help moved into F_SM (9 more glyphs, incl. the low-ink full-width
# semicolon), so the w300 median dropped .480 -> .449.  Floor .440 still sits above the w100
# reference (.433) and therefore still catches a lost weight pin.
INK_FLOOR = {"F_XS": 0.52, "F_SM": 0.440, "F_MD": 0.385, "F_LG": 0.355, "F_ROW": 0.395, "F_S9L": 0.30}

FAILS = []


def ck(cond, what, detail=""):
    if cond:
        print("  ok   %s" % what)
    else:
        print("  FAIL %s  %s" % (what, detail))
        FAILS.append(what)


def fnv(text: str) -> int:
    h = 0x811c9dc5
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def is_cjk(ch: str) -> bool:
    c = ord(ch)
    return (0x3000 <= c <= 0x303F or 0x3400 <= c <= 0x4DBF or 0x4E00 <= c <= 0x9FFF
            or 0xFF00 <= c <= 0xFFEF or 0x20000 <= c <= 0x2FA1F)


def rle_decode(blob: bytes, off: int, w: int, h: int) -> list[int]:
    vals: list[int] = []
    p = off
    n = w * h
    while len(vals) < n:
        if p >= len(blob):
            raise ValueError("RLE ran past the blob at %d (%dx%d)" % (off, w, h))
        b = blob[p]
        p += 1
        if b & 0x80:
            vals.extend([0] * ((b & 0x7F) + 1))
        else:
            vals.extend([b & 0x0F] * ((b >> 4) + 1))
    return vals


def read_en(path: Path) -> list[str]:
    out = []
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if line and not line.startswith("#"):
            out.append(line.replace("\\n", "\n").replace("\\\\", "\\"))
    return out


def read_zh(path: Path) -> tuple[str, dict[str, tuple[str, frozenset | None]]]:
    """-> (@name, {english: (translation, font set or None)}), mirroring mklang.py's parser."""
    meta = {}
    tr = {}
    key = None
    fonts = key_fonts = None
    for lineno, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.rstrip("\n")
        if not line.strip():
            key = None
            continue
        if line.startswith("#"):
            continue
        if line.startswith("@"):
            k, _, v = line[1:].partition(" ")
            if k == "font":
                names = v.split()
                fonts = frozenset(names) if names else None
                continue
            meta[k] = v.strip()
            continue
        if line.startswith("= ") or line.startswith("=? "):
            if key is None:
                raise SystemExit("%s:%d: translation without an English line" % (path, lineno))
            t = line.split(" ", 1)[1].replace("\\n", "\n").replace("\\\\", "\\")
            if t:
                tr[key] = (t, key_fonts)
            key = None
            continue
        key = line.replace("\\n", "\n").replace("\\\\", "\\")
        key_fonts = fonts
    return meta.get("name", ""), tr


def parse_pack(data: bytes, diroff: int, size: int) -> dict:
    b = data[diroff:diroff + size]
    if b[:4] != b"LBLK":
        raise SystemExit("block is not LBLK")
    nstr, npacks, textbytes = struct.unpack_from("<III", b, 4)
    p = 16
    ents = [struct.unpack_from("<II", b, p + 8 * i) for i in range(nstr)]
    p += 8 * nstr
    pool = b[p:p + textbytes]
    p += (textbytes + 3) & ~3
    packs = []
    for _i in range(npacks):
        n, blobbytes = struct.unpack_from("<II", b, p)
        p += 8
        cps = list(struct.unpack_from("<%dH" % n, b, p)) if n else []
        p += (2 * n + 3) & ~3
        glyphs = []
        for j in range(n):
            goff, bx, by, w, h, adv16 = struct.unpack_from("<IbbBBH", b, p + 12 * j)
            glyphs.append(dict(off=goff, bx=bx, by=by, w=w, h=h, adv16=adv16))
        p += 12 * n
        blob = b[p:p + blobbytes]
        p += (blobbytes + 3) & ~3
        packs.append(dict(n=n, blob=blob, cps=cps, glyphs=glyphs))
    if p > size:
        raise SystemExit("block overran its declared size: %d > %d" % (p, size))
    return dict(nstr=nstr, ents=ents, pool=pool, packs=packs)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default=str(DEFAULT_PACK))
    ap.add_argument("--zh", default=str(DEFAULT_ZH))
    ap.add_argument("--en", default=str(DEFAULT_EN))
    ap.add_argument("--lang-max", type=int, default=81920, help="must equal the payload's LANG_MAX")
    args = ap.parse_args()

    pack_path = Path(args.pack)
    lang_max = args.lang_max
    print("CJK language pack regression")
    print("  pack     %s" % pack_path)
    print("  zh       %s" % args.zh)
    print("  LANG_MAX %d B" % lang_max)

    # ---- C1: file + directory ----
    print("\nC1 pack loads and fits the payload's buffer")
    if not pack_path.exists():
        ck(False, "language pack exists", str(pack_path))
        return 1
    data = pack_path.read_bytes()
    ck(data[:4] == b"NLNG", "magic is NLNG", repr(data[:4]))
    ver, nblocks = struct.unpack_from("<HH", data, 4)
    ck(ver == 1, "NLNG version 1", str(ver))
    ck(nblocks >= 1, "at least one language block", str(nblocks))
    entries = []
    for i in range(nblocks):
        o = 8 + 44 * i
        code = data[o:o + 4].split(b"\0")[0].decode("ascii")
        off, size = struct.unpack_from("<II", data, o + 4)
        entries.append((code, off, size))
    codes = [c for c, _, _ in entries]
    ck("zh" in codes, "carries a zh block", str(codes))
    zh_off, zh_size = next((o, s) for c, o, s in entries if c == "zh")
    ck(zh_size <= lang_max, "zh block fits LANG_MAX", "%d B > %d B" % (zh_size, lang_max))
    blk = parse_pack(data, zh_off, zh_size)

    # ---- C2: structure ----
    print("\nC2 block structure")
    ids = [e[0] for e in blk["ents"]]
    ck(ids == sorted(ids), "string ids sorted")
    ck(len(set(ids)) == len(ids), "string ids unique", "%d ids, %d distinct" % (len(ids), len(set(ids))))
    for pi, pk in enumerate(blk["packs"]):
        name = PACKS[pi] if pi < len(PACKS) else "pack%d" % pi
        cps = pk["cps"]
        ck(cps == sorted(cps), "%s code points sorted" % name)
        ck(len(set(cps)) == len(cps), "%s code points unique" % name)
        bad = [g for g in pk["glyphs"] if g["off"] > len(pk["blob"])]
        ck(not bad, "%s glyph offsets inside the blob" % name,
           "%d bad, first off=%d blob=%d" % (len(bad), bad[0]["off"], len(pk["blob"])) if bad else "")
        broken = 0
        for g in pk["glyphs"]:
            if g["w"] and g["h"]:
                try:
                    if len(rle_decode(pk["blob"], g["off"], g["w"], g["h"])) != g["w"] * g["h"]:
                        broken += 1
                except ValueError:
                    broken += 1
        ck(broken == 0, "%s every glyph decodes to w*h coverage" % name, "%d broken" % broken)
        if name in NEVER_PACKED:
            ck(pk["n"] == 0, "%s is deliberately empty (borrowed / never drawn)" % name, "%d glyphs" % pk["n"])
        else:
            ck(pk["n"] > 0, "%s carries glyphs" % name, "%d" % pk["n"])

    # ---- C3: text table is the translation file ----
    print("\nC3 text table is exact UTF-8 of the source lines")
    en = read_en(Path(args.en))
    en_by_id = {fnv(s): s for s in en}
    if len(en_by_id) != len(en):
        # same text repeated -> same id -> one entry; en.txt lists "Live LUT" twice (LUT page).  Harmless.
        dups = sorted({s for s in en if en.count(s) > 1})
        print("  note %d duplicate English line(s), same id, harmless: %r" % (len(en) - len(en_by_id), dups))
    zh_name, zh_tr = read_zh(Path(args.zh))
    texts = {}
    for sid, off in blk["ents"]:
        end = blk["pool"].find(b"\0", off)
        ck(end >= 0, "id %08x text is NUL terminated" % sid)
        if end < 0:
            continue
        raw = blk["pool"][off:end]
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            ck(False, "id %08x is valid UTF-8" % sid, str(e))
            continue
        ck(sid in en_by_id, "id %08x is a real en.txt id" % sid)
        if sid in en_by_id:
            ck(fnv(en_by_id[sid]) == sid, "id %08x matches its English line" % sid)
            texts[en_by_id[sid]] = txt
    ck(len(texts) == blk["nstr"], "every entry resolved to an English line",
       "%d texts, %d entries" % (len(texts), blk["nstr"]))
    missing = [k for k in zh_tr if k not in texts]
    wrong = [k for k in zh_tr if k in texts and texts[k] != zh_tr[k][0]]
    ck(not missing, "every zh.txt translation reached the block", repr(missing[:4]))
    ck(not wrong, "every block text equals its zh.txt line", repr(wrong[:4]))
    ck(len(texts) == len(zh_tr), "no extra block strings", "%d block vs %d zh" % (len(texts), len(zh_tr)))

    # ---- C4: coverage where the string is drawn ----
    print("\nC4 every character exists in the packs its string is drawn with")
    pack_cps = {PACKS[i]: set(pk["cps"]) for i, pk in enumerate(blk["packs"]) if i < len(PACKS)}
    holes = {}
    for key_, (txt, fonts) in zh_tr.items():
        if key_ not in texts:
            continue
        wanted = fonts or frozenset(n for n in PACKS if n not in NEVER_PACKED)
        for fname in wanted:
            if fname in NEVER_PACKED:
                continue
            avail = pack_cps.get(fname, set())
            for ch in txt:
                if is_cjk(ch) and ord(ch) not in avail:
                    holes.setdefault(fname, set()).add(ch)
    for fname in sorted(pack_cps):
        h = holes.get(fname, set())
        ck(not h, "%s covers every drawn character" % fname, "missing %r" % sorted(h) if h else "")
    # @name is drawn in F_ROW by i18n.c can_draw()
    name_holes = {ch for ch in zh_name if is_cjk(ch) and ord(ch) not in pack_cps.get("F_ROW", set())}
    ck(not name_holes, "@name glyphs exist in F_ROW (the Language row)", repr(sorted(name_holes)))

    # ---- C5: stroke weight did not fall back to the VF's thin default ----
    print("\nC5 stroke weight is a real text weight (not the VF's fvar default 100)")
    for pi, pk in enumerate(blk["packs"]):
        name = PACKS[pi] if pi < len(PACKS) else "pack%d" % pi
        floor = INK_FLOOR.get(name)
        if floor is None or pk["n"] == 0:
            continue
        inks = []
        for j, cp in enumerate(pk["cps"]):
            g = pk["glyphs"][j]
            if not g["w"] or not g["h"]:
                continue
            cov = rle_decode(pk["blob"], g["off"], g["w"], g["h"])
            inks.append(sum(1 for v in cov if v) / float(len(cov)))
        inks.sort()
        med = inks[len(inks) // 2]
        ck(med >= floor, "%s median ink %.3f >= %.2f" % (name, med, floor),
           "glyphs look THIN -- did the CJK face lose its weight pin?")
    # explicit configuration check, independent of the pixels: if the face is a variable font, the
    # weight the build pins must not be the fvar default (that default is 100 = Thin)
    face = os.environ.get("NOVA_CJK_FONT")
    if face and Path(face).exists():
        try:
            from fontTools.ttLib import TTFont
            f = TTFont(face, lazy=True)
            if "fvar" in f:
                axes = {a.axisTag: a.defaultValue for a in f["fvar"].axes}
                want = int(os.environ.get("NOVA_CJK_WGHT") or 400)
                ck("wght" not in axes or axes["wght"] != want or want != 100,
                   "variable face is pinned away from its fvar default",
                   "wght default %.0f, pin %d" % (axes.get("wght", 400), want))
                ck(want >= 300, "pinned wght >= 300 (at least Light)", str(want))
        except ImportError:
            print("  skip variable-font check (fontTools not installed)")
    else:
        print("  skip variable-font check (NOVA_CJK_FONT not set or missing)")

    print()
    if FAILS:
        print("FAILED: %d assertion(s)" % len(FAILS))
        return 1
    print("PASS: %d strings, %d glyphs, every assertion holds" % (blk["nstr"], sum(p["n"] for p in blk["packs"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
