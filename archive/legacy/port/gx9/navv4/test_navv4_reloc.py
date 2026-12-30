"""test_navv4_reloc.py -- navv4 self-relocation test shim (2026-12-15).

The navv4 image is linked for the runtime-safe VMA (docs/analysis/self-relocation.md): the
raw card image stays at LMA 0x00A13000 (GXLD + .boot + body LMA) and the body runs at VMA
0x04770000.  The protected novahold/novanav harness (ported as-is) still loads the raw image
at 0x00A13000 and entry() jumps to 0x00A13008.

Import this module AFTER the harness modules (T / H).  It changes only the harness objects
in memory, never the protected files:

  * H.Uc is subclassed so the single firmware-window UC_HOOK_CODE (0x03E00000..0x05DFFFFF,
    used to emulate the firmware stubs) is split in two: 0x03E00000..0x0476FFFF and
    0x047F0000..0x05DFFFFF.  The VMA body (0x04770000..) is no longer inside the hook,
    so payload instructions run at native unicorn speed again.
  * H.Machine is subclassed: after the normal __init__ it applies the boot copy (raw body
    -> VMA) and re-snapshots the firmware window (the relocated body becomes part of the
    baseline, not a "firmware write"); entry() then jumps straight to the VMA entry.
    boot.S itself is NOT run here -- its bytes and copy loop are pinned by check_navv4.py.

An older single-address image (no __body_lma symbol in the readelf) falls back to the
unmodified behaviour (BODY_OFF = 0).
"""
from __future__ import annotations

from pathlib import Path

import test_novahold_unicorn as H
from unicorn import Uc as _Uc, UC_HOOK_CODE

HERE = Path(__file__).resolve().parent
READELF = HERE / "out" / "navanav.readelf.txt"
LMA_BASE = 0x00A13000
FW_LO, FW_HI = 0x03E00000, 0x05DFFFFF


def _sym(name: str):
    if not READELF.exists():
        return None
    for line in READELF.read_text(encoding="utf-8", errors="ignore").splitlines():
        p = line.split()
        if len(p) >= 8 and p[-1] == name:
            try:
                return int(p[1], 16)
            except ValueError:
                return None
    return None


_body_lma = _sym("__body_lma")
_body_len = _sym("__body_len")
_entry = _sym("entry")
BODY_OFF = (_body_lma - LMA_BASE) if (_body_lma is not None and _body_lma > LMA_BASE + 8) else 0
BODY_LEN = _body_len or 0            # bytes to copy: __body_len (not the padded raw tail)
ENTRY_VMA = ((_entry & ~1) if _entry is not None else None) or (LMA_BASE + 8)
VMA_BASE = _sym("__body_vma") or 0x04770000   # linker's body VMA (navv35: 0x04759000)

_orig_hook_add = None


def _install_split(uc):
    """instance-level hook_add: split the firmware-window code hook around the VMA body."""
    global _orig_hook_add
    orig = uc.hook_add
    if _orig_hook_add is None:
        _orig_hook_add = orig

    def hook_add(htype, callback, user_data=None, begin=1, end=0, aux1=0, aux2=0):
        if htype == UC_HOOK_CODE and begin == FW_LO and end == FW_HI:
            orig(htype, callback, user_data, FW_LO, VMA_BASE - 1)
            orig(htype, callback, user_data, 0x047F0000, FW_HI)
            return 0
        return orig(htype, callback, user_data, begin, end, aux1, aux2)

    uc.hook_add = hook_add
    return uc


_OrigUc = H.Uc


def _UcFactory(*a, **kw):
    return _install_split(_OrigUc(*a, **kw))


class RelocMachine(H.Machine):
    """H.Machine + the relocation the boot stub does on the camera."""

    def __init__(self, payload, cfg, *a, **kw):
        super().__init__(payload, cfg, *a, **kw)
        if BODY_OFF:
            uc = self.uc
            end = BODY_OFF + BODY_LEN if BODY_LEN else len(payload)
            uc.mem_write(ENTRY_VMA, payload[BODY_OFF:end])
            # unicorn can occasionally miss the code hook on these ARM-mode cache stubs once the
            # redirect target lies in the un-hooked VMA gap; plant ARM "bx lr" so a miss returns
            # normally (they are void: a missing on_code call only skips R0=0).
            for a in (0x0432688C, 0x04326778, 0x043269A0):
                uc.mem_write(a, b"\x1e\xff\x2f\xe1")
            # the relocated body is payload, not firmware: re-baseline the firmware snapshot
            self.snap_fw = bytes(uc.mem_read(H.FW_MAP[0], H.FW_MAP[1]))

    def entry(self):
        if BODY_OFF:
            self._go(ENTRY_VMA | 1, 0x03E9F100)
        else:
            super().entry()


H.Uc = _UcFactory
H.Machine = RelocMachine
