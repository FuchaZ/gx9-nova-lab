#!/usr/bin/env python3
"""Parse a GX9 factory ROM-BACKUP EEPROM dump file and locate the signature-policy word.

Read-only / PC-side only. These files are produced BY THE CAMERA, by the factory service
menu ROM BACKUP -> DSC-SD (see ../../docs/GX9-ROMBACKUP-DUMP.md). This tool never talks to
the camera and never writes flash. The one write mode it has (--emit-edited) only produces a
candidate file ON DISK for a FUTURE, separately-authorised, brick-risk SDALL-DSC(FORCE) step;
it does NOT perform that step.

File format (pinned down by flickering-star/lumix-firmware-research eeprom_inspect.py +
eeprom.md; GX9 area codes from our own firmware RE):
  line 0 : ###### EEPROM DATA INFORMATION ######
  line 1 : #@1:<2hex> : AREA          : <name>       (GX9 codes: 10=UPDATE, 22=FIX, 21=ADJUST, 40=UNKNOWN;
                                                       GM bodies use 20="FIX ADJUST")
  line 2 : #@2:00     : TYPE          : ROM
  line 3 : #@3:<hex>  : START ADDRESS : 0x<hex>h     (WORD coordinate, area-relative)
  line 4 : #@4:<hex>  : DATA  SIZE    : 0x<hex>h     (COUNT IN 16-BIT WORDS, not bytes)
  line 5 : #####################################
  line 6 : L0 L1 L2 ... Lf                           (16 column labels)
  line 7+: H<row> w,w,w,...,w,                        (16 comma-sep 4-hex 16-bit words, trailing comma)
  word index = int(row,16)*16 + col ; byte offset in area = 2 * word index.
  Words are little-endian 16-bit on-wire; each text token reads as the natural 16-bit value.
  THERE IS NO CHECKSUM/FOOTER -- integrity is structural only.

Area -> flash base (firmware area-descriptor pointers, postboot2 @ base 0x04c30000):
  UPDATE=0x03ea0000, FIX=0x03f00000, ADJUST=0x03ee0000.
Policy: flash 0x03f1801a = FIX base + byte 0x1801a = FIX word index 0xc00d (low byte);
halfword 0x0000 = enforce ECDSA (factory), 0x0001 = accept unsigned.

Usage:
    python3 -I gx9_eeprom.py --parse         /abs/EEPROM01.txt
    python3 -I gx9_eeprom.py --locate-policy  /abs/EEPROM0?.txt
    python3 -I gx9_eeprom.py --verify        /abs/EEPROM01.txt
    python3 -I gx9_eeprom.py --emit-edited   /abs/EEPROM01.txt /abs/EEPROM01_policy1.txt   # PREP ONLY
    python3 -I gx9_eeprom.py --selftest
"""
import sys, re, argparse

AREA_CODES = {0x10: "UPDATE", 0x20: "FIX ADJUST", 0x21: "ADJUST", 0x22: "FIX", 0x40: "UNKNOWN"}
AREA_BASE  = {"UPDATE": 0x03ea0000, "FIX": 0x03f00000, "FIX ADJUST": 0x03f00000, "ADJUST": 0x03ee0000}
POLICY_FLASH = 0x03f1801a          # FIX base + byte 0x1801a ; halfword 1 = accept unsigned
POLICY_AREA  = "FIX"

HDR0 = "###### EEPROM DATA INFORMATION ######"
ROW_RE = re.compile(r"^H([0-9A-Fa-f]{1,4})\s+((?:[0-9A-Fa-f]{4},){1,16})\s*$")
WORD_RE = re.compile(r"[0-9A-Fa-f]{4}")


class Dump:
    """One parsed ROM-BACKUP area file. words[] is indexed by ABSOLUTE word index."""
    def __init__(self, path):
        self.path = path
        self.raw = open(path, "r", errors="replace").read()
        self.area_code = None
        self.area_name = None
        self.type = None
        self.start = 0           # word coordinate
        self.size = None         # word count (declared)
        self.words = {}          # abs_word_index -> 16-bit value
        self.row_order = []      # (row_int, [w0..w15]) preserving file order for rewrite
        self.structural_ok = True
        self.notes = []
        self._parse()

    def _parse(self):
        lines = self.raw.splitlines()
        for ln in lines:
            s = ln.strip()
            if s.startswith("#"):
                m = re.search(r"#@1:([0-9A-Fa-f]{2}).*AREA\s*:\s*([A-Z ]+)", s)
                if m:
                    self.area_code = int(m.group(1), 16)
                    self.area_name = AREA_CODES.get(self.area_code, m.group(2).strip())
                m = re.search(r"#@2:.*TYPE\s*:\s*(\w+)", s)
                if m:
                    self.type = m.group(1)
                m = re.search(r"#@3:.*START ADDRESS\s*:\s*0x([0-9A-Fa-f]+)", s)
                if m:
                    self.start = int(m.group(1), 16)
                m = re.search(r"#@4:.*DATA\s*SIZE\s*:\s*0x([0-9A-Fa-f]+)", s)
                if m:
                    self.size = int(m.group(1), 16)
                continue
            m = ROW_RE.match(ln.strip())
            if m:
                row = int(m.group(1), 16)
                ws = [int(t, 16) for t in WORD_RE.findall(m.group(2))]
                self.row_order.append((row, ws))
                for col, w in enumerate(ws):
                    self.words[row * 16 + col] = w
        if not self.row_order:
            # fall back: flat token scan (format differs from expectation -> flag it)
            self.structural_ok = False
            self.notes.append("no H<row> data rows found; using flat token scan (format differs from spec)")
            flat = [int(t, 16) for ln in lines if not ln.strip().startswith("#")
                    for t in WORD_RE.findall(ln) if not ln.strip().startswith("L")]
            for i, w in enumerate(flat):
                self.words[self.start + i] = w
        # structural checks (words, not bytes)
        if self.size is not None and len(self.words) != self.size:
            self.notes.append(f"word count {len(self.words):#x} != declared DATA SIZE {self.size:#x}")

    def image_bytes(self):
        """Dense little-endian byte image of the area (word i -> 2 bytes). Requires a gap-free dump."""
        if not self.words:
            return b""
        n = max(self.words) + 1
        out = bytearray(n * 2)
        for i, w in self.words.items():
            out[2 * i] = w & 0xFF
            out[2 * i + 1] = (w >> 8) & 0xFF
        return bytes(out)

    def flash_base(self):
        return AREA_BASE.get(self.area_name)

    def word_indices(self):
        return sorted(self.words)

    def covers(self, flash_addr):
        base = self.flash_base()
        if base is None:
            return None
        off = flash_addr - base
        if off < 0 or off & 1:
            widx = None if off < 0 else (off >> 1)
        else:
            widx = off >> 1
        if widx is not None and widx in self.words:
            return (widx, off & 1)
        return None

    def byte_value(self, flash_addr):
        hit = self.covers(flash_addr)
        if hit is None:
            return None
        widx, bsel = hit
        w = self.words[widx]
        return (w & 0xFF) if bsel == 0 else ((w >> 8) & 0xFF)

    def covered_range(self):
        if not self.words:
            return None
        base = self.flash_base()
        lo = min(self.words); hi = max(self.words)
        if base is None:
            return (lo, hi, None, None)
        return (lo, hi, base + lo * 2, base + hi * 2 + 2)

    def summary(self):
        base = self.flash_base()
        cr = self.covered_range()
        out = [f"file          : {self.path}",
               f"area          : {self.area_name} (code {self.area_code:#04x})" if self.area_code is not None
               else f"area          : {self.area_name}",
               f"type          : {self.type}",
               f"start / size  : {self.start:#x} / {self.size:#x} words (declared)" if self.size is not None
               else f"start         : {self.start:#x} words",
               f"words parsed  : {len(self.words):#x} (= {len(self.words)*2:#x} bytes)"]
        if cr and base is not None:
            out.append(f"flash range   : {cr[2]:#010x}..{cr[3]:#010x}  (word {cr[0]:#x}..{cr[1]:#x})")
        for n in self.notes:
            out.append(f"NOTE          : {n}")
        return "\n".join(out)


def cmd_parse(path):
    d = Dump(path)
    print(d.summary())
    if d.row_order:
        r0 = d.row_order[0]
        print(f"first row     : H{r0[0]:x} " + ",".join("%04x" % w for w in r0[1][:6]) + ",...")


def cmd_locate(paths):
    print(f"looking for policy word at flash {POLICY_FLASH:#010x} "
          f"(FIX word {((POLICY_FLASH-AREA_BASE['FIX'])>>1):#x}; halfword 1 = accept unsigned)\n")
    found = False
    for p in paths:
        d = Dump(p)
        hit = d.covers(POLICY_FLASH)
        if hit is not None:
            widx, bsel = hit
            w = d.words[widx]
            val = d.byte_value(POLICY_FLASH)
            print(f"  FOUND in {p}")
            print(f"    area        : {d.area_name}")
            print(f"    word index  : {widx:#x}  (halfword value {w:#06x})")
            print(f"    policy byte : {val:#04x}  "
                  f"{'(factory, enforce ECDSA)' if val == 0 else '(1 = accept unsigned)' if val == 1 else '(unexpected)'}")
            found = True
        else:
            base = d.flash_base()
            cr = d.covered_range()
            if base is not None and cr and cr[3] is not None and POLICY_FLASH >= cr[3] and d.area_name in ("FIX", "FIX ADJUST"):
                print(f"  {p}: {d.area_name} ends at {cr[3]:#010x}; policy {POLICY_FLASH:#010x} is "
                      f"{POLICY_FLASH - cr[3]:#x} bytes BEYOND this dump -> NOT covered.")
            else:
                print(f"  {p}: area {d.area_name} does not include the policy address.")
    if not found:
        print("\nVERDICT: policy word is NOT covered by the supplied dump files.")
        print("         The ROM-BACKUP export does not reach 0x03f1801a (FIX word 0xc00d), so a flip via")
        print("         these files would not work. Check the FIX file's DATA SIZE (in WORDS): if it is")
        print("         < 0xc00e the export is a small window, not the full eep_fix bank. (No write done.)")
    else:
        print("\nVERDICT: policy word located. --emit-edited can set it to 1 ON DISK, but writing it back")
        print("         (ROM BACKUP -> SDALL-DSC FORCE) is a SEPARATE, GATED, brick-risk step.")


def cmd_verify(path):
    d = Dump(path)
    ok = d.structural_ok and not any("!=" in n for n in d.notes)
    print(f"file          : {path}")
    print(f"structural    : {'H<row> format, ' + hex(len(d.row_order)) + ' rows' if d.row_order else 'NON-STANDARD (flat scan)'}")
    print(f"words parsed  : {len(d.words):#x}" + (f"  declared {d.size:#x}" if d.size is not None else ""))
    print(f"indices dense : {'yes' if d.words and (max(d.words)-min(d.words)+1 == len(d.words)) else 'NO (gaps)'}")
    for n in d.notes:
        print(f"NOTE          : {n}")
    print("no checksum exists for this file type (integrity is structural only)")
    print(f"verify        : {'PASS' if ok else 'CHECK NOTES'}")
    return ok


def cmd_emit_edited(src, dst):
    d = Dump(src)
    hit = d.covers(POLICY_FLASH)
    if hit is None:
        sys.exit("refusing: policy word is not within this file's area; nothing to edit "
                 "(run --locate-policy across all dump files first).")
    widx, _ = hit
    old = d.words[widx]
    if old not in (0x0000, 0x0001):
        print(f"  WARNING: unexpected current value {old:#06x} (expected 0x0000); double-check the dump.")
    target_row, target_col = widx // 16, widx % 16
    # BYTE-LEVEL edit: preserve every original byte (incl CRLF) except the one token's 4 ASCII chars.
    raw = open(src, "rb").read()
    tag3 = ("H%03x " % target_row).encode()
    tag4 = ("H%04x " % target_row).encode()
    base = -1
    for tag in (tag3, tag4):
        if raw.startswith(tag):
            base = 0; used = tag; break
        k = raw.find(b"\n" + tag)
        if k >= 0:
            base = k + 1; used = tag; break
    if base < 0:
        sys.exit(f"refusing: could not find data row for word {widx:#x} (row {target_row:#x}) in {src}")
    tokpos = base + len(used) + target_col * 5          # each token = 4 hex + 1 comma
    cur = raw[tokpos:tokpos + 4]
    if not re.fullmatch(rb"[0-9A-Fa-f]{4}", cur):
        sys.exit(f"refusing: token at computed offset {tokpos:#x} is {cur!r}, not a 4-hex word; aborting.")
    if int(cur, 16) != old:
        sys.exit(f"refusing: token {cur!r} ({int(cur,16):#06x}) != parsed word {old:#06x}; layout mismatch, aborting.")
    new = raw[:tokpos] + b"0001" + raw[tokpos + 4:]
    print(f"policy word[{widx:#x}] (row H{target_row:03x}, col {target_col}): {old:#06x} -> 0x0001")
    with open(dst, "wb") as f:
        f.write(new)
    # self-checks: same length, only the differing bytes are within the one token, policy re-reads as 1
    ndiff = sum(1 for a, b in zip(raw, new) if a != b)
    chk = Dump(dst)
    assert len(new) == len(raw), "length changed"
    assert chk.byte_value(POLICY_FLASH) == 1, "edit did not land on the policy byte"
    assert ndiff <= 4, f"too many bytes changed ({ndiff})"
    print(f"wrote candidate: {dst}  ({ndiff} byte(s) changed; CRLF/all other bytes preserved; policy re-reads 0x01)")
    print("\n*** PREP ONLY ***  This file is a candidate for a FUTURE operator-authorised")
    print("ROM BACKUP -> SDALL-DSC(FORCE) write. That write modifies flash on a camera with NO")
    print("recovery mode (brick-risk) and is NOT performed by this tool. Do not proceed without an")
    print("explicit go-ahead and a verified known-good backup of the original dump.")


def cmd_selftest():
    """Build a synthetic FIX dump in the exact H<row>/L-header format, then parse/verify/locate/edit it."""
    import tempfile, os
    nwords = 0x10000                     # full eep_fix bank = 0x10000 words (covers policy word 0xc00d)
    words = [(i & 0xFFFF) for i in range(nwords)]
    words[0xc00d] = 0x0000               # policy halfword, factory
    lines = [HDR0,
             "#@1:22     : AREA          : FIX ONLY ",
             "#@2:00     : TYPE          : ROM ",
             "#@3:0000   : START ADDRESS : 0x0000h ",
             f"#@4:{nwords:05x}  : DATA  SIZE    : 0x{nwords:05x}h ",
             "#####################################",
             "     " + "  ".join("L%x" % i for i in range(16)) + "  "]
    for row in range(nwords // 16):                       # 3-hex row tags + trailing comma, like the camera
        lines.append("H%03x " % row + "".join("%04x," % words[row * 16 + c] for c in range(16)))
    fd, path = tempfile.mkstemp(suffix=".txt"); os.close(fd)
    open(path, "wb").write(("\r\n".join(lines) + "\r\n").encode())   # CRLF, like the real dump
    print("== selftest on synthetic FIX dump (0x10000 words) ==")
    cmd_parse(path); print()
    ok = cmd_verify(path); print()
    cmd_locate([path]); print()
    edited = path + ".edit"
    cmd_emit_edited(path, edited)
    # confirm exactly one word differs
    a = open(path).read().split("\n"); b = open(edited).read().split("\n")
    diffs = sum(1 for x, y in zip(a, b) if x != y)
    os.unlink(path); os.unlink(edited)
    print(f"\nlines changed by edit: {diffs} (expect 1)")
    print("selftest:", "PASS" if ok and diffs == 1 else "FAIL")


def main():
    ap = argparse.ArgumentParser(add_help=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--parse", metavar="FILE")
    g.add_argument("--locate-policy", nargs="+", metavar="FILE")
    g.add_argument("--verify", metavar="FILE")
    g.add_argument("--emit-edited", nargs=2, metavar=("SRC", "DST"))
    g.add_argument("--to-bin", nargs=2, metavar=("SRC", "DST"),
                   help="write the dense little-endian byte image of a dump (for builder back-fill)")
    g.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.parse:
        cmd_parse(a.parse)
    elif a.locate_policy:
        cmd_locate(a.locate_policy)
    elif a.verify:
        cmd_verify(a.verify)
    elif a.emit_edited:
        cmd_emit_edited(a.emit_edited[0], a.emit_edited[1])
    elif a.to_bin:
        d = Dump(a.to_bin[0]); img = d.image_bytes()
        open(a.to_bin[1], "wb").write(img)
        print(f"wrote {len(img):#x} bytes ({d.area_name}) -> {a.to_bin[1]}")
    elif a.selftest:
        cmd_selftest()


if __name__ == "__main__":
    main()
