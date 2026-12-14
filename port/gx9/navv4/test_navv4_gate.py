#!/usr/bin/env python3
"""test_navv4_gate.py -- the navv28 entry gate: a quiet payload is RAM-resident.

Why this file exists
--------------------
The loader re-reads a:\\GX9LDR.BIN and calls entry() on EVERY card-writing media event
(0x0407D030, media type 0/2).  navv26/27 called an entry a repeat only when p_ticks() had not
gone backwards -- but the tick (0x05ED1BF4) is an ordinary RAM word (0x03F6FDF4 zeroes it,
0x0428EAAC sets it), so a tick that went backwards during the Wi-Fi handshake failed the gate
OPEN and ran a FULL entry in the middle of the handshake.

navv28 makes the quiet payload RAM-resident: a call is a repeat when the image that just arrived
is the same build that owns this RAM (loader_status.user[3] == image_build_id()), the previous
quiet flight's .bss is alive (st.magic, st.quiet==1) and the card CFG still hashes to cfg_stamp.
A repeat runs on the stock path: no init_mem, no card write, no patch.  A changed CFG, a changed
image / a dead .bss falls through to a full entry.

    G1 first quiet entry commits the gate (user[] magic / count / build id; the log is the entry log)
    G2 tick goes BACKWARDS (clock reset) + same image + same CFG -> STILL a repeat, no card write
    G3 forward tick, same everything -> repeat as well (count climbs)
    G4 card CFG edited -> full entry (the new CFG is read; count restarts)
    G5 build id changed (new image committed) -> full entry

usage: python port/gx9/navv4/test_navv4_gate.py [-v]
       (needs out/navv4.bin + out/navanav.readelf.txt, i.e. one build)
"""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "novanav"))
sys.path.insert(0, str(HERE))
import test_novanav_keys as T
import test_navv4_reloc                             # noqa: E402
import test_navv4_quiet as Q                              # noqa: E402

H = T.H
VERBOSE = "-v" in sys.argv
FAILED: list[str] = []
CHECKS = 0

PAYLOAD = Q.PAYLOAD
USER0 = 0x03E9F110                                       # loader_status.user[0..3]
BG_MAGIC = 0x31304742
NOVA_CFG = b"a:\\NOVAHOLD.CFG"


def ck(ok, what, detail=""):
    global CHECKS
    CHECKS += 1
    if not ok:
        print(f"  [FAIL] {what}  {detail}")
        FAILED.append(what)
    elif VERBOSE:
        print(f"  [PASS] {what}  {detail}")
    return ok


def user(m, i):
    return m.u32(USER0 + 4 * i)


def build_id_of(payload: bytes) -> int:
    sz = struct.unpack_from("<I", payload, 4)[0]
    bid = sz
    if sz >= 12 and sz <= 0xFFFF0 and payload[sz:sz + 4] == b"GX9S":
        bid ^= struct.unpack_from("<I", payload, sz + 0x10)[0]
    return bid


def quiet_machine():
    cfg = T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400", FRAMES=300, HOLD=60000)
    m = T.machine(PAYLOAD, cfg)
    Q.plant_key_sites(m)
    T.write_key(m, 0)
    return m, cfg


def g1_commit():
    print("G1: the first quiet entry commits the gate")
    m, _ = quiet_machine()
    m.entry()
    lg = m.log()
    ck(m.error in (None, ""), "first entry finished without a fault", str(m.error))
    ck(b"verdict=QUIET-READY" in lg, "the first entry is a full quiet entry (entry log present)")
    ck(user(m, 0) == BG_MAGIC, "user[0] == BG magic", hex(user(m, 0)))
    ck(user(m, 1) == 1, "user[1] == 1 (one entry this session)", str(user(m, 1)))
    ck(user(m, 3) == build_id_of(PAYLOAD),
       "user[3] == image_build_id (GXLD size ^ GX9S trailer crc)", hex(user(m, 3)))
    return m


def g2_tick_backwards(m):
    print("G2: a tick that went BACKWARDS is still a repeat (the navv27 hole), no card write")
    before = m.log()
    cnt = user(m, 1)
    m.clock = 1                                         # as if 0x05ED1BF4 had been reset mid-session
    m.entry()
    ck(m.error in (None, ""), "repeat entry finished without a fault", str(m.error))
    ck(user(m, 1) == cnt + 1, "the repeat is counted (user[1]++)", str(user(m, 1)))
    ck(m.log() == before, "a repeat writes NOTHING to the card log (still the entry log)")
    ck(b"when=boot" not in m.log(), "no boot breadcrumb was written by the repeat",
       m.log()[:40].decode("latin1", "replace"))


def g3_forward_tick(m):
    print("G3: a forward tick with the same build / live bss / same CFG is a repeat too")
    before = m.log()
    cnt = user(m, 1)
    m.clock += 1000
    m.entry()
    ck(m.error in (None, ""), "no fault", str(m.error))
    ck(user(m, 1) == cnt + 1, "counted", str(user(m, 1)))
    ck(m.log() == before, "no card write")


def g4_cfg_changed(m, cfg):
    print("G4: the operator edited NOVAHOLD.CFG -> the next entry is a FULL entry")
    edited = cfg.replace(b"HOLD=60000", b"HOLD=50000")
    assert edited != cfg
    m.files[NOVA_CFG] = bytearray(edited)
    m.entry()
    lg = m.log()
    ck(m.error in (None, ""), "no fault", str(m.error))
    ck(b"verdict=QUIET-READY" in lg and b"when=boot" not in lg[:32],
       "the full entry ran (entry log written again, not a repeat)")
    ck(b" when=boot-lo" in lg or b"verdict=QUIET-READY" in lg, "entry log present")
    ck(user(m, 1) == 1, "the repeat count restarted at 1", str(user(m, 1)))
    ck(user(m, 3) == build_id_of(PAYLOAD), "the build id was committed again", hex(user(m, 3)))


def g5_build_changed():
    print("G5: a different image id (new build committed) -> full entry")
    m, _ = quiet_machine()
    m.entry()
    cnt = user(m, 1)
    m.uc.mem_write(USER0 + 12, struct.pack("<I", user(m, 3) ^ 0xDEADBEEF))
    m.files[NOVA_CFG] = bytearray(T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400",
                                              FRAMES=300, HOLD=60000))
    m.entry()
    ck(m.error in (None, ""), "no fault", str(m.error))
    ck(user(m, 1) == 1 and cnt == 1, "a full entry ran (count back to 1)", str(user(m, 1)))
    ck(b"verdict=QUIET-READY" in m.log(), "the entry log is back")
    ck(user(m, 3) == build_id_of(PAYLOAD), "the build id was committed again", hex(user(m, 3)))


def g6_soft_reboot_summon():
    print("G6: soft power cycle (tick reset, NO entry re-run) -> the resident quiet payload summons")
    cfg = T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400", FRAMES=400, HOLD=0,
                      FLOAT=1, FTARGET=1, FWAIT=0, FLIVE=1)
    m = T.machine(PAYLOAD, cfg)
    Q.plant_key_sites(m)
    T.write_key(m, 0)
    m.entry()
    ck(m.error in (None, ""), "quiet entry ok", str(m.error))
    ck(m.site() == H.FUNNEL_ORIG, "quiet entry leaves the funnel alone")
    # a soft power cycle: sys_ticks restarts from zero, and navv28 keeps entry a repeat
    m.clock = 5
    m.entry()
    ck(m.error in (None, ""), "the repeat entry ran without a fault", str(m.error))
    ck(user(m, 1) == 2, "the loader re-entry is a repeat (no init_mem, no full entry)",
       str(user(m, 1)))
    ck(m.site() == H.FUNNEL_ORIG, "the repeat left the funnel alone")
    # the operator long-presses AF/AE: the summon must work on the resident state even though
    # st.t0 still belongs to the previous power-on (tick < t0)
    Q.summon(m, hold_ms=600)
    ck(m.error in (None, ""), "summon ran without a fault", str(m.error))
    ck(m.site() != H.FUNNEL_ORIG,
       "the summon installed the swap hook (not undone by the later-boot guard)")
    m.wrapper()
    ck(m.error in (None, ""), "the exchange ran without a fault", str(m.error))
    ck(m.site() != H.FUNNEL_ORIG, "the exchange kept the hook (the guard did NOT unhook it)")
    ck(m.fb_after() != m.snap_fb, "the exchange drew the float card into the scanned buffer")
    return m


def _sealed(payload):
    sz = struct.unpack_from("<I", payload, 4)[0]
    if len(payload) == sz + 40 and payload[sz:sz + 4] == b"GX9S":
        return payload
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    tr = b"GX9S" + struct.pack("<HHIIIIII", 1, 1, 0x0151, sz, crc, 0, 0, 0) + b"\x00" * 8
    assert len(tr) == 40
    return payload + tr


def g7_cold_boot_missing_trailer():
    print("G7: a cold-boot first read that lost the trailer in RAM is rescued by the re-read (navv29)")
    cfg = T.keyed_cfg(PERSIST=1, QUIET=1, KEY_AFAE="0x400", FRAMES=400, HOLD=0)
    sealed = _sealed(PAYLOAD)
    sz = struct.unpack_from("<I", sealed, 4)[0]
    ldr_name = b"a:" + bytes([92]) + b"GX9LDR.BIN"
    # control: the fake card has no GX9LDR.BIN -> the re-read cannot help -> when=badseal v=1
    m = T.machine(sealed, cfg)
    Q.plant_key_sites(m)
    T.write_key(m, 0)
    m.uc.mem_write(H.PAYLOAD_BASE + sz, b"\x00" * 40)
    m.entry()
    lg = m.log()
    ck(m.error in (None, ""), "control: entry returned without a fault", str(m.error))
    ck(b"when=badseal v=1" in lg, "control: no card image to re-read -> when=badseal v=1",
       lg[:80].decode("latin1", "replace"))
    ck(m.site() == H.FUNNEL_ORIG, "control: no hook was installed")
    # rescue: the card has the image -> p_file_read puts the trailer back -> entry runs
    m2 = T.machine(sealed, cfg)
    Q.plant_key_sites(m2)
    T.write_key(m2, 0)
    m2.files[ldr_name] = bytearray(sealed)
    m2.uc.mem_write(H.PAYLOAD_BASE + sz, b"\x00" * 40)
    m2.entry()
    lg2 = m2.log()
    ck(m2.error in (None, ""), "rescue: entry ran without a fault", str(m2.error))
    ck(b"verdict=QUIET-READY" in lg2, "rescue: the full quiet entry ran after the re-read")
    ck(b"badseal" not in lg2, "rescue: no when=badseal line")
    return m2


def main() -> int:
    readelf = HERE / "out" / "navanav.readelf.txt"
    if not readelf.exists():
        raise SystemExit(f"missing {readelf} -- run sh port/gx9/navv4/build_navv4_local.sh first")
    T.SYMS = T.load_syms(readelf)
    print(f"payload {len(PAYLOAD):,} B  ({Q.PAYLOAD_PATH})\n")
    m = g1_commit()
    _, cfg = quiet_machine()
    g2_tick_backwards(m)
    g3_forward_tick(m)
    g4_cfg_changed(m, cfg)
    g5_build_changed()
    g6_soft_reboot_summon()
    g7_cold_boot_missing_trailer()
    print()
    print(f"{CHECKS} checks, {len(FAILED)} failed")
    if FAILED:
        print(f"FAIL ({len(FAILED)} failure(s))")
        for f in FAILED:
            print(f"  - {f}")
        return 1
    print("PASS -- a quiet payload is RAM-resident: the repeat test is tick-free (same build id + "
          "live quiet .bss + same card CFG) and a repeat writes nothing; a changed CFG/image "
          "gets a full entry")
    return 0


if __name__ == "__main__":
    sys.exit(main())
