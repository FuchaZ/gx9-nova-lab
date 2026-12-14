#!/usr/bin/env python3
"""test_navv4_fhook.py -- the navv25 present-before trampoline (FHOOK), under unicorn.

WHAT IT PROVES
  K1  FHOOK=1 installs the shared trampoline: both present sites become the B.W to
      0x03E9F0E4, the 28-byte stub is copied there with a Thumb hook literal, and the log
      says fhook=1 fhst=0.
  K2  The release path puts BOTH original BL words back (and leaves the trampoline bytes
      alone -- the hook executes through them, the next install rewrites the literal).
  K3  FHOOK=0 (the default) writes not one byte at either site.
  K4  Fail-closed: if site A does not hold its original BL word, install refuses with
      fhst=0x29 and writes neither site.

usage: python port/gx9/navv4/test_navv4_fhook.py [-v]
       (needs out/navv4.bin + out/stubp.bin, i.e. one build)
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
STUBP = (HERE / "out" / "stubp.bin").read_bytes()

PRESENT_A = 0x047F3314
PRESENT_B = 0x047F3454
PRESENT_A_ORIG = 0xFF79F000
PRESENT_B_ORIG = 0xFED9F000
PRESENT_A_BW = 0x9EE6F6AB
PRESENT_B_BW = 0x9E46F6AB
PRESENT_STUB = 0x03E9F0E4
STUB_LEN = 28
HOOK_OFF = 0x18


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


def base_cfg(**kw) -> bytes:
    base = {"HOOK": 1, "FRAMES": 1, "HOLD": 0, "SETTLE": 0, "PROBE": 0, "DRAW": 1,
            "INTACT": 0, "RERENDER": 0, "PIXGUARD": 0, "FUSE": 0, "SAFE": 0, "IDGATE": 0,
            "FHOOK": 1, "FHDRAW": 0}
    base.update(kw)
    return ("".join(f"{k}={v}\n" for k, v in base.items())).encode()


def machine(cfg: bytes, site_a=PRESENT_A_ORIG, site_b=PRESENT_B_ORIG):
    m = H.Machine(PAYLOAD, cfg)
    m.uc.mem_write(PRESENT_A, struct.pack("<I", site_a))
    m.uc.mem_write(PRESENT_B, struct.pack("<I", site_b))
    return m


def f1_install() -> None:
    print("K1 FHOOK installs the shared trampoline")
    m = machine(base_cfg())
    m.entry()
    ck(m.error is None, "K1 entry runs without a fault", m.error or "")
    ck(m.u32(PRESENT_A) == PRESENT_A_BW, "K1 site A holds the B.W", hex(m.u32(PRESENT_A)))
    ck(m.u32(PRESENT_B) == PRESENT_B_BW, "K1 site B holds the B.W", hex(m.u32(PRESENT_B)))
    stub = m.rd(PRESENT_STUB, STUB_LEN)
    ck(len(STUBP) == STUB_LEN, "K1 stubp.bin is 28 B", str(len(STUBP)))
    ck(stub[:HOOK_OFF] == STUBP[:HOOK_OFF], "K1 trampoline bytes 0..0x18 match stubp.bin",
       stub[:8].hex())
    hook = m.u32(PRESENT_STUB + HOOK_OFF)
    ck(hook != 0 and (hook & 1) == 1, "K1 hook literal is non-zero and Thumb", hex(hook))
    ck(kv(m.log(), "fhook") == "1", "K1 log fhook=1", kv(m.log(), "fhook") or "")
    ck(kv(m.log(), "fhst") == "0", "K1 log fhst=0", kv(m.log(), "fhst") or "")


def f2_release() -> None:
    print("K2 release restores both sites")
    m = machine(base_cfg())
    m.entry()
    # the release condition is `frames > cfg.frames` (navanav.c:1996), so FRAMES=1 needs the
    # second exchange: the first suppresses (frames=1), the second sees 2 > 1 and releases.
    m.wrapper()
    m.wrapper()
    ck(m.error is None, "K2 one exchange runs without a fault", m.error or "")
    ck(m.u32(PRESENT_A) == PRESENT_A_ORIG, "K2 site A is back", hex(m.u32(PRESENT_A)))
    ck(m.u32(PRESENT_B) == PRESENT_B_ORIG, "K2 site B is back", hex(m.u32(PRESENT_B)))
    ck(kv(m.log(), "fhst") == "0", "K2 log fhst=0", kv(m.log(), "fhst") or "")


def f3_off() -> None:
    print("K3 FHOOK=0 writes nothing")
    m = machine(base_cfg(FHOOK=0))
    m.entry()
    ck(m.error is None, "K3 entry runs without a fault", m.error or "")
    ck(m.u32(PRESENT_A) == PRESENT_A_ORIG, "K3 site A untouched", hex(m.u32(PRESENT_A)))
    ck(m.u32(PRESENT_B) == PRESENT_B_ORIG, "K3 site B untouched", hex(m.u32(PRESENT_B)))
    ck(kv(m.log(), "fhook") == "0", "K3 log fhook=0", kv(m.log(), "fhook") or "")


def f4_refuse() -> None:
    print("K4 a wrong site A refuses and writes neither site")
    m = machine(base_cfg(), site_a=0x00000000)
    m.entry()
    ck(m.error is None, "K4 entry still runs", m.error or "")
    ck(m.u32(PRESENT_A) == 0x00000000, "K4 site A is not overwritten", hex(m.u32(PRESENT_A)))
    ck(m.u32(PRESENT_B) == PRESENT_B_ORIG, "K4 site B is not overwritten", hex(m.u32(PRESENT_B)))
    ck(kv(m.log(), "fhst") == "41", "K4 log fhst=0x29 (WHY_PRESENT_A)", kv(m.log(), "fhst") or "")


def main() -> int:
    f1_install()
    f2_release()
    f3_off()
    f4_refuse()
    print(f"{CHECKS} checks, {len(FAILED)} failed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
