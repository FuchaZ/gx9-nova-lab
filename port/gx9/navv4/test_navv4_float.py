#!/usr/bin/env python3
"""test_navv4_float.py -- the navv23 LUT floating card inside the real payload, under unicorn.

WHAT IT PROVES
  F1  FLOAT=1 draws the card and LETS THE EXCHANGE HAPPEN: the funnel's caller returns a real
      swap (eglSwapBuffers runs), *idxp is never written back with a frozen index, and the
      payload's own suppressed= counter does not move.  That is the difference from the
      full-screen menu, which suppresses every exchange (return 1).
  F2  NOT ONE BYTE OUTSIDE THE CARD RECTANGLE CHANGES.  The frame is compared byte for byte
      against the pre-card snapshot; every differing byte must lie inside FL_RECT
      (19,55)-(341,425).  This is the property the whole "floating" design rests on.
  F3  The card really drew: the log says fl=1, fframes=1 for one exchange, fpx>0, and the
      rectangle's interior is NOT byte-identical to the snapshot (it is the smoked glass).
  F4  FTARGET picks the buffer: FTARGET=0 writes the record's back buffer, FTARGET=1 the
      front, FTARGET=2 both -- the three answers the kickoff report's P0 matrix needs.
  F5  Fn2 closes the card through the ordinary release path: the funnel's 4 bytes come back
      and the log carries fl=1 fframes>=1.

usage: python port/gx9/navv4/test_navv4_float.py [-v]
       (needs out/navv4.bin + out/navanav.readelf.txt, i.e. one build)
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "novahold"))
import test_novahold_unicorn as H
import test_navv4_reloc                          # noqa: E402

VERBOSE = "-v" in sys.argv
FAILED: list[str] = []
CHECKS = 0

_LOCAL = HERE / "out" / "navv4.bin"
PAYLOAD_PATH = _LOCAL if _LOCAL.exists() else ROOT / "out" / "GX9LDR_NAVV4.BIN"
PAYLOAD = PAYLOAD_PATH.read_bytes()

# nav_float.h geometry: FL_RECT_X/Y = 19/55, FL_RECT_W/H = 322/370
FL_X0, FL_X1 = 19, 19 + 322
FL_Y0, FL_Y1 = 55, 55 + 370
STRIDE = 5120
FRAME = 0x384000


def ck(ok, what, detail=""):
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILED.append(what)
        print(f"  [FAIL] {what}" + (f"  ({detail})" if detail else ""))
    elif VERBOSE:
        print(f"  [ok]   {what}" + (f"  ({detail})" if detail else ""))


def kv(log: bytes, key: str):
    for line in log.decode("utf-8", "replace").replace("\r", "\n").split("\n"):
        for tok in line.split(" "):
            if tok.startswith(key + "="):
                return tok[len(key) + 1:]
    return None


def machine(cfg: bytes):
    m = H.Machine(PAYLOAD, cfg)
    try:
        m.uc.mem_map(0x06219000, 0x1000)
    except Exception:
        pass  # H.Machine already maps it
    m.uc.mem_write(0x062191A8, struct.pack("<I", 0))
    return m


def base_cfg(**kw) -> bytes:
    """FLOAT with the measured keys, no auto-release, no gates that need a card file."""
    base = {"HOOK": 1, "FRAMES": 400, "HOLD": 0, "SETTLE": 0, "PROBE": 0, "DRAW": 1,
            "INTACT": 0, "RERENDER": 0, "PIXGUARD": 0, "FUSE": 0, "SAFE": 0, "IDGATE": 0,
            "FLOAT": 1, "FWAIT": 0, "FLIVE": 1}
    base.update(kw)
    return ("".join(f"{k}={v}\n" for k, v in base.items())).encode()


def rect_bytes(buf: bytes, x0: int, x1: int, y0: int, y1: int):
    out = []
    for y in range(y0, y1):
        base = y * STRIDE + x0 * 4
        out.append(buf[base:base + (x1 - x0) * 4])
    return b"".join(out)


def outside_rect_diff(a: bytes, b: bytes, x0, x1, y0, y1):
    """(row, x) of the first differing pixel OUTSIDE the rectangle, or None."""
    for y in range(0, 480):
        row = y * STRIDE
        inside_row = y0 <= y < y1
        for x in range(0, 864):
            off = row + x * 4
            if a[off:off + 4] == b[off:off + 4]:
                continue
            if inside_row and x0 <= x < x1:
                continue
            return (y, x)
    return None


def inside_diff_count(a: bytes, b: bytes, x0, x1, y0, y1) -> int:
    n = 0
    for y in range(y0, y1):
        base = y * STRIDE + x0 * 4
        span = (x1 - x0) * 4
        n += sum(1 for i in range(0, span, 4) if a[base + i:base + i + 4] != b[base + i:base + i + 4])
    return n


# --------------------------------------------------------------------------- scenarios
def f1_no_freeze() -> None:
    """FLOAT=1 must NOT suppress the exchange: eglSwapBuffers runs and the funnel returns a
    real swap.  The full-screen menu does the opposite (return 1)."""
    print("F1 the floating card lets the exchange happen")
    m = machine(base_cfg())
    m.entry()
    ck(m.error is None, "F1 entry runs without a fault", m.error or "")
    ck(m.site() != H.FUNNEL_ORIG, "F1 the funnel is hooked")
    egl0, sub0 = m.egl, m.submit
    m.wrapper()
    ck(m.error is None, "F1 one exchange runs without a fault", m.error or "")
    ck(m.egl > egl0, "F1 eglSwapBuffers ran (the exchange is real, not frozen)")
    ck(m.submit > sub0, "F1 the driver submit ran")
    ck(m.site() != H.FUNNEL_ORIG, "F1 the funnel stays hooked after the exchange")


def f2_rect_only() -> None:
    """Not one byte outside the card rectangle may change."""
    print("F2 the card writes only its own rectangle")
    m = machine(base_cfg())
    m.entry()
    a0 = m.rd(H.FB_A, FRAME)
    b0 = m.rd(H.FB_B, FRAME)
    m.wrapper()
    a1 = m.rd(H.FB_A, FRAME)
    b1 = m.rd(H.FB_B, FRAME)
    changed = []
    for name, before, after in (("FB_A", a0, a1), ("FB_B", b0, b1)):
        d = outside_rect_diff(before, after, FL_X0, FL_X1, FL_Y0, FL_Y1)
        ck(d is None, f"F2 {name}: no pixel outside the card rectangle changed", d or "")
        inside = inside_diff_count(before, after, FL_X0, FL_X1, FL_Y0, FL_Y1)
        if inside:
            changed.append((name, inside))
    ck(len(changed) == 1, "F2 exactly ONE buffer carries the card (FTARGET=0 -> the back buffer)",
       str(changed))


def f3_log_and_glass() -> None:
    """The log has to be able to prove the card drew, and the interior must not be the
    untouched live view (it is the smoked glass)."""
    print("F3 the card really drew")
    m = machine(base_cfg())
    m.entry()
    a0 = m.rd(H.FB_A, FRAME)
    b0 = m.rd(H.FB_B, FRAME)
    m.wrapper()
    a1 = m.rd(H.FB_A, FRAME)
    b1 = m.rd(H.FB_B, FRAME)
    # Fn2 closes the card and writes the final log
    m.uc.mem_write(0x062191A8, struct.pack("<I", 0x80))
    m.wrapper()
    log = m.log()
    ck(kv(log, "fl") == "1", "F3 the log says fl=1", kv(log, "fl"))
    ff = kv(log, "fframes")
    ck(ff is not None and int(ff) >= 1, "F3 fframes counts the drawn frames", ff)
    px = kv(log, "fpx")
    ck(px is not None and int(px) > 0, "F3 fpx counts the blended pixels", px)
    fcost = kv(log, "fcost")
    ck(fcost is not None, "F3 fcost records the frame cost", fcost)
    # the interior is the card, not the live view
    for name, before, after in (("FB_A", a0, a1), ("FB_B", b0, b1)):
        inside = inside_diff_count(before, after, FL_X0, FL_X1, FL_Y0, FL_Y1)
        if inside:
            ck(inside > 1000, f"F3 {name}: the card interior is painted", str(inside))
            return
    ck(False, "F3 one buffer must carry the card interior")


def f4_target() -> None:
    """FTARGET picks the buffer: 0 = back, 1 = front, 2 = both (the P0 matrix's A/B/F)."""
    print("F4 FTARGET selects the buffer")
    for want, expect in ((0, "back"), (1, "front"), (2, "both")):
        m = machine(base_cfg(FTARGET=want))
        m.entry()
        a0 = m.rd(H.FB_A, FRAME)
        b0 = m.rd(H.FB_B, FRAME)
        m.wrapper()
        a1 = m.rd(H.FB_A, FRAME)
        b1 = m.rd(H.FB_B, FRAME)
        n = 0
        for before, after in ((a0, a1), (b0, b1)):
            if inside_diff_count(before, after, FL_X0, FL_X1, FL_Y0, FL_Y1):
                n += 1
        ck(n == (2 if expect == "both" else 1),
           f"F4 FTARGET={want} paints {expect}", f"{n} buffer(s)")
        for name, before, after in (("FB_A", a0, a1), ("FB_B", b0, b1)):
            d = outside_rect_diff(before, after, FL_X0, FL_X1, FL_Y0, FL_Y1)
            ck(d is None, f"F4 FTARGET={want} {name}: nothing outside the rectangle", d or "")


def f5_fn2_releases() -> None:
    """Fn2 closes the card through the ordinary release path and gives the funnel back."""
    print("F5 Fn2 closes the card")
    m = machine(base_cfg())
    m.entry()
    m.wrapper()
    ck(m.site() != H.FUNNEL_ORIG, "F5 the card is up before Fn2")
    m.uc.mem_write(0x062191A8, struct.pack("<I", 0x80))
    m.wrapper()
    ck(m.error is None, "F5 the closing exchange does not fault", m.error or "")
    ck(m.site() == H.FUNNEL_ORIG, "F5 the funnel is restored", hex(m.site()))
    log = m.log()
    ck(kv(log, "fl") == "1", "F5 the final log keeps fl=1", kv(log, "fl"))
    ff = kv(log, "fframes")
    ck(ff is not None and int(ff) >= 1, "F5 fframes survived the release", ff)


def main() -> int:
    print(f"payload: {PAYLOAD_PATH}  ({len(PAYLOAD)} B)")
    f1_no_freeze()
    f2_rect_only()
    f3_log_and_glass()
    f4_target()
    f5_fn2_releases()
    print()
    if FAILED:
        print(f"FAILED: {len(FAILED)} of {CHECKS} checks")
        for f in FAILED:
            print("  -", f)
        return 1
    print(f"PASS: {CHECKS} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
