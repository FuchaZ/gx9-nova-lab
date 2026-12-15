#!/bin/sh
# build_navv4.sh -- one command for the GX9 navv4 payload: navv3 (interactive page + the
# persistent settings + 4-page model + live accent) + the documented navv4..navv8 changes, all
# recorded in navv4/v4-edits.patch:
#   A. page keys move the focus column (L1 -> L2 -> list); SET descends and, in the list,
#      activates the row (navv8: the Luminol confirm model -- value cycles and applies at once)
#   B. first-load store semantics: page values are adopted as the store baseline, so an empty card
#      writes nothing until a value actually changes
#   C. menu content: pages 4 Video (8 rows) and 5 Overlays (3) from repo/developer/src/pages.c --
#      eleven pages / 48 rows / 402 values; navv8 gives every ordinary page real L2 row groups
# Artefact: out/GX9LDR_NAVV4.BIN.
#
#   sh port/gx9/navv4/build_navv4.sh
#
# HARD CONSTRAINT: navv2/, navv3/, novahold/, novanav/, hookdraw/, repo/ and the released BINs are
# INPUTS.  This script hashes them before it starts, re-checks them before it exits, and writes
# out/GX9LDR_NAVV4.BIN only.
#
# Notes for this box: include paths stay RELATIVE (this Windows clang does not resolve -I/d/...
# paths), every command is on ONE line (a stray CRLF would break a continuation), sources are LF.
# PYTHONDONTWRITEBYTECODE / -B: importing port/gx9/novanav/test_novanav_keys.py must not create or
# update a __pycache__ inside a protected directory (those are read-only inputs).
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
GX9=$(cd "$HERE/.." && pwd)
NOVA=$(cd "$GX9/../.." && pwd)
. "$NOVA/tools/env.sh"
export PYTHONIOENCODING=utf-8
export PYTHONDONTWRITEBYTECODE=1
PY=${PY:-python}
FAST=${FAST:-0}
# FAST=1 skips the three heavy UI/page Unicorn suites and OSDOFF while iterating on LUT/image
# code; the static check, store suite and novahold regression still run.  Always do a full build
# (FAST unset) before writing a card.
run_heavy() {
  if [ "$FAST" = "1" ]; then echo "  SKIP (FAST=1): $1"; return 0; fi
  shift
  "$@"
}
SRC="$NOVA/repo/developer/src"
FINAL="$NOVA/out/GX9LDR_NAVV4.BIN"
GUARD_BINS="$NOVA/out/GX9LDR_NOVAHOLD_ZH.BIN $NOVA/out/GX9LDR_NOVANAV_EDIT.BIN $NOVA/out/GX9LDR_NAVV2.BIN $NOVA/out/GX9LDR_NAVV3.BIN"
PROTECTED_DIRS="port/gx9/navv2 port/gx9/navv3 port/gx9/novahold port/gx9/novanav port/gx9/hookdraw repo"

cd "$HERE"
OUT=out
mkdir -p "$OUT"

# same protected-directory file list/mtime manifest the baseline was taken with
# (out/protected-before.txt).  Root files owned by the lead (_todo.json / CURRENT.md /
# verify_all.sh) are deliberately NOT in the gate: the lead updates them while this payload is
# being built, and this script must not mistake that for its own change.
manifest() {
  cd "$NOVA"
  # 只保护**源码输入**与已发布的 BIN；各载荷自己的 out/ 是构建产物，门禁里别的构建会刷新它们，
  # 把它们算进基线会让 navv4 在整套门禁里必然失败（2026-12-08 实测）。
  for d in $PROTECTED_DIRS; do
    # 剪掉任何 out* 目录（out/、out_zh/ ……）与 __pycache__：它们是**构建产物**，
    # 整套门禁会先跑别的构建把它们刷新，算进基线就会让 navv4 在 verify_all 里必然失败。
    find "$d" \( -name 'out*' -o -name '__pycache__' \) -prune -o \
         -type f -printf '%p\t%s\t%T@\n'
  done | sort
}

echo "build_navv4.sh: hard constraint -- navv2/navv3/novahold/novanav/hookdraw/repo are inputs"
GUARD_BEFORE=$(sha256sum $GUARD_BINS | awk '{print $1}' | tr '\n' ' ')
echo "build_navv4.sh: protected BIN sha256 before = $GUARD_BEFORE"
if [ ! -f "$OUT/protected-before.txt" ]; then
  echo "build_navv4.sh: missing $OUT/protected-before.txt (the pre-work source manifest)" >&2
  exit 1
fi
if ! manifest | cmp -s - "$OUT/protected-before.txt"; then
  echo "build_navv4.sh: a protected source/BIN changed BEFORE this build -- refusing" >&2
  manifest | diff -u "$OUT/protected-before.txt" - | head -20 >&2 || true
  exit 1
fi
echo "build_navv4.sh: protected source tree matches the pre-work manifest"
case "$FINAL" in
  *NOVAHOLD*|*NOVANAV*|*NAVV2*|*NAVV3*)
    echo "build_navv4.sh: refusing to write $FINAL (a protected artefact name)" >&2; exit 1 ;;
esac

CF="--target=armv7a-none-eabi -march=armv7a -mthumb -O1 -ffreestanding -nostdlib -fPIC -fno-builtin -fno-inline -mfloat-abi=soft -mno-unaligned-access -fno-asynchronous-unwind-tables -ffunction-sections -fdata-sections -I../sdk -I. -I../../../repo/developer/src -Wall -Wextra -Wno-unused-parameter -Wno-unused-const-variable -Wno-unused-variable -Wno-missing-field-initializers"

echo "build_navv4.sh: gfx_wide.c (upstream gfx.c compiled at SCR_W=864) sha256=$(sha256sum "$SRC/gfx.c" | cut -d' ' -f1)"
echo "build_navv4.sh: assets.c (upstream fonts,    unchanged) sha256=$(sha256sum "$SRC/assets.c" | cut -d' ' -f1)"
echo "build_navv4.sh: nav_pages_v4.c base (navlib/nav_pages.c, read-only input) sha256=$(sha256sum ../navlib/nav_pages.c | cut -d' ' -f1)"
echo "build_navv4.sh: nav_store_v4.c wraps (navlib/nav_store.c, read-only input) sha256=$(sha256sum ../navlib/nav_store.c | cut -d' ' -f1)"
echo "build_navv4.sh: assembling the near stub (copied to 0x03E9F098 at run time)"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c stub.S -o "$OUT/stub.o"
llvm-objcopy -O binary --only-section=.stubh "$OUT/stub.o" "$OUT/stubh.bin"
echo "build_navv4.sh: stub bytes = $(wc -c < "$OUT/stubh.bin" | tr -d ' ') (slot has 104)"
echo "build_navv4.sh: assembling the visibility trampoline at 0x03E9F0C8 (OSDOFF)"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c stubv.S -o "$OUT/stubv.o"
ld.lld -T osd_stub.ld "$OUT/stubv.o" -o "$OUT/stubv.elf"
llvm-objcopy -O binary --only-section=.stubv "$OUT/stubv.elf" "$OUT/stubv.bin"
echo "build_navv4.sh: visibility stub bytes = $(wc -c < "$OUT/stubv.bin" | tr -d ' ') (slot has 104, swap stub 48)"
echo "build_navv4.sh: assembling the O18 canary stub (copied to 0x04758040 at install)"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c canary_stub.S -o "$OUT/canary_stub.o"
llvm-objcopy -O binary --only-section=.canary_stub "$OUT/canary_stub.o" "$OUT/canary_stub.bin"
echo "build_navv4.sh: canary stub bytes = $(wc -c < "$OUT/canary_stub.bin" | tr -d ' ') (slot has 128)"
echo "build_navv4.sh: assembling the self-relocation boot stub (LMA 0x00A13008 -> body VMA)"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c boot.S -o "$OUT/boot.o"
echo "build_navv4.sh: boot stub bytes = $(llvm-size "$OUT/boot.o" | tail -1 | awk '{print $1}')"
echo "build_navv4.sh: assembling the present trampoline at 0x03E9F0E4 (FHOOK)"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c stubp.S -o "$OUT/stubp.o"
ld.lld -T pr_stub.ld "$OUT/stubp.o" -o "$OUT/stubp.elf"
llvm-objcopy -O binary --only-section=.stubp "$OUT/stubp.elf" "$OUT/stubp.bin"
echo "build_navv4.sh: present stub bytes = $(wc -c < "$OUT/stubp.bin" | tr -d ' ') (slot tail has 28)"
echo "build_navv4.sh: compiling upstream gfx.c/assets.c + platform + i18n + page model + OSD + payload"
clang $CF -fstack-usage -c gfx_wide.c -o "$OUT/gfx.o"
clang $CF -fstack-usage -c "$SRC/assets.c" -o "$OUT/assets.o"
clang $CF -fstack-usage -c plat_gx9.c -o "$OUT/plat_gx9.o"
clang $CF -fstack-usage -c native_gx9.c -o "$OUT/native_gx9.o"
clang $CF -fstack-usage -c ../nova_ui/i18n_pack.c -o "$OUT/i18n_pack.o"
clang $CF -fstack-usage -c ui.c -o "$OUT/ui.o"
clang $CF -fstack-usage -c navanav.c -o "$OUT/navanav.o"
clang $CF -fstack-usage -c nav_vg_state.c -o "$OUT/nav_vg_state.o"
clang $CF -fstack-usage -c fuse.c -o "$OUT/fuse.o"
clang $CF -fstack-usage -c idgate.c -o "$OUT/idgate.o"
clang $CF -DPAYLOAD_VERIFY_NO_SELFTEST -fstack-usage -c payload_verify.c -o "$OUT/payload_verify.o"
clang $CF -fstack-usage -c nav_pages_v4.c -o "$OUT/nav_pages_v4.o"
clang $CF -fstack-usage -c nav_store_v4.c -o "$OUT/nav_store_v4.o"
clang $CF -fstack-usage -c nav_lut.c -o "$OUT/nav_lut.o"
clang $CF -fstack-usage -c nav_lut_cube.c -o "$OUT/nav_lut_cube.o"
clang $CF -fstack-usage -c nav_lut_s5l.c -o "$OUT/nav_lut_s5l.o"
clang $CF -fstack-usage -c nav_lut_img.c -o "$OUT/nav_lut_img.o"
clang $CF -fstack-usage -c lut3d_exp/lut3d_lite.c -o "$OUT/lut3d_lite.o"
clang $CF -fstack-usage -c lut3d_exp/lut_hook.c -o "$OUT/lut_hook.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c nav_lut_tramp.S -o "$OUT/nav_lut_tramp.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c nav_lut_lookup_tramp.S -o "$OUT/nav_lut_lookup_tramp.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c nav_lut_apply_tramp.S -o "$OUT/nav_lut_apply_tramp.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c smp_cache.S -o "$OUT/smp_cache.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c keyfilter.S -o "$OUT/keyfilter_asm.o"
clang $CF -fstack-usage -c osd_off.c -o "$OUT/osd_off.o"
clang $CF -fstack-usage -c keyswallow.c -o "$OUT/keyswallow.o"
clang $CF -fstack-usage -c keyfilter.c -o "$OUT/keyfilter.o"
clang $CF -fstack-usage -c nav_float.c -o "$OUT/nav_float.o"
clang $CF -fstack-usage -c ../luminol/s5_fw_api_gx9.c -o "$OUT/s5_fw_api_gx9.o"
echo "build_navv4.sh: FDL GX9 draft ARM compile check (not linked; shapes await FDLPROBE)"
clang $CF -I../luminol -fstack-usage -c ../luminol/s5_fw_fdl_gx9.c -o "$OUT/s5_fw_fdl_gx9.o"
clang $CF -fstack-usage -c pix_guard.c -o "$OUT/pix_guard.o"
clang $CF -fstack-usage -c canary.c -o "$OUT/canary.o"
clang $CF -fstack-usage -c keyhook.c -o "$OUT/keyhook.o"
clang $CF -fstack-usage -c code_patch.c -o "$OUT/code_patch.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c blob.S -o "$OUT/blob.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c blobp.S -o "$OUT/blobp.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c blobv.S -o "$OUT/blobv.o"
clang --target=armv7a-none-eabi -march=armv7a -mthumb -c canary_blob.S -o "$OUT/canary_blob.o"

echo "build_navv4.sh: linking at 0x00A13000 (INCLUDE ../nova_payload_gx9.ld)"
ld.lld -T navanav.ld --entry=entry --no-undefined --gc-sections "$OUT/navanav.o" "$OUT/nav_pages_v4.o" "$OUT/nav_store_v4.o" "$OUT/nav_lut.o" "$OUT/nav_lut_cube.o" "$OUT/nav_lut_s5l.o" "$OUT/nav_lut_img.o" "$OUT/lut3d_lite.o" "$OUT/lut_hook.o" "$OUT/nav_lut_tramp.o" "$OUT/nav_lut_lookup_tramp.o" "$OUT/nav_lut_apply_tramp.o" "$OUT/smp_cache.o" "$OUT/osd_off.o" "$OUT/keyswallow.o" "$OUT/keyfilter.o" "$OUT/keyfilter_asm.o" "$OUT/nav_float.o" "$OUT/s5_fw_api_gx9.o" "$OUT/pix_guard.o" "$OUT/keyhook.o" "$OUT/code_patch.o" "$OUT/fuse.o" "$OUT/idgate.o" "$OUT/payload_verify.o" "$OUT/ui.o" "$OUT/i18n_pack.o" "$OUT/plat_gx9.o" "$OUT/native_gx9.o" "$OUT/gfx.o" "$OUT/assets.o" "$OUT/blob.o" "$OUT/blobv.o" "$OUT/blobp.o" "$OUT/nav_vg_state.o" "$OUT/canary.o" "$OUT/canary_blob.o" "$OUT/boot.o" -o "$OUT/navv4.elf"
llvm-objcopy -O binary "$OUT/navv4.elf" "$OUT/navv4.raw.bin"
"$PY" -B - "$OUT/navv4.raw.bin" "$OUT/navv4.bin" <<'EOF'
import struct, sys
raw = open(sys.argv[1], "rb").read()
if raw[:4] != b"GXLD":
    sys.exit("raw image does not start with GXLD -- linker layout drifted")
want = struct.unpack_from("<I", raw, 4)[0]
gap = want - len(raw)
if not 0 <= gap <= 3:
    sys.exit("size word %d vs raw %d: .text/.data alignment changed" % (want, len(raw)))
open(sys.argv[2], "wb").write(raw + b"\0" * gap)
print("  image %d B + %d pad = %d B (GXLD size word)" % (len(raw), gap, want))
EOF
echo "build_navv4.sh: image $(wc -c < "$OUT/navv4.bin" | tr -d ' ') B"
echo "build_navv4.sh: determinism -- a SECOND independent link of the same objects"
ld.lld -T navanav.ld --entry=entry --no-undefined --gc-sections "$OUT/navanav.o" "$OUT/nav_pages_v4.o" "$OUT/nav_store_v4.o" "$OUT/nav_lut.o" "$OUT/nav_lut_cube.o" "$OUT/nav_lut_s5l.o" "$OUT/nav_lut_img.o" "$OUT/lut3d_lite.o" "$OUT/lut_hook.o" "$OUT/nav_lut_tramp.o" "$OUT/nav_lut_lookup_tramp.o" "$OUT/nav_lut_apply_tramp.o" "$OUT/smp_cache.o" "$OUT/osd_off.o" "$OUT/keyswallow.o" "$OUT/keyfilter.o" "$OUT/keyfilter_asm.o" "$OUT/nav_float.o" "$OUT/s5_fw_api_gx9.o" "$OUT/pix_guard.o" "$OUT/keyhook.o" "$OUT/code_patch.o" "$OUT/fuse.o" "$OUT/idgate.o" "$OUT/payload_verify.o" "$OUT/ui.o" "$OUT/i18n_pack.o" "$OUT/plat_gx9.o" "$OUT/native_gx9.o" "$OUT/gfx.o" "$OUT/assets.o" "$OUT/blob.o" "$OUT/blobv.o" "$OUT/blobp.o" "$OUT/nav_vg_state.o" "$OUT/canary.o" "$OUT/canary_blob.o" "$OUT/boot.o" -o "$OUT/navv4-b.elf"
llvm-objcopy -O binary "$OUT/navv4-b.elf" "$OUT/navv4-b.raw.bin"
"$PY" -B - "$OUT/navv4-b.raw.bin" "$OUT/navv4-b.bin" <<'EOF'
import struct, sys
raw = open(sys.argv[1], "rb").read()
if raw[:4] != b"GXLD":
    sys.exit("raw image does not start with GXLD -- linker layout drifted")
want = struct.unpack_from("<I", raw, 4)[0]
gap = want - len(raw)
if not 0 <= gap <= 3:
    sys.exit("size word %d vs raw %d: .text/.data alignment changed" % (want, len(raw)))
open(sys.argv[2], "wb").write(raw + b"\0" * gap)
EOF
cmp "$OUT/navv4.bin" "$OUT/navv4-b.bin"
echo "build_navv4.sh: the two links are byte-identical ($(sha256sum "$OUT/navv4.bin" | cut -d' ' -f1))"

llvm-objdump -d --triple=thumbv7a-none-eabi "$OUT/navv4.elf" > "$OUT/navanav.disasm.txt"
llvm-readelf -s -S -l "$OUT/navv4.elf" > "$OUT/navanav.readelf.txt"
llvm-nm "$OUT/navv4.elf" | sort > "$OUT/navanav.nm.txt"
llvm-size "$OUT/navv4.elf" > "$OUT/navanav.size.txt"

echo "build_navv4.sh: static checks (card ABI, provenance, defects, stack budget, CJK keys)"
"$PY" -B check_navv4.py --elf "$OUT/navv4.elf" --bin "$OUT/navv4.bin" --disasm "$OUT/navanav.disasm.txt" --su "$OUT/navanav.su" --su-pages "$OUT/nav_pages_v4.su" --su-gfx "$OUT/gfx.su" --su-ui "$OUT/ui.su" --su-plat "$OUT/plat_gx9.su" --su-osd "$OUT/osd_off.su"

echo "build_navv4.sh: OpenVG state bracket host test (save 35 / restore 22, strict reverse)"
VGST_TEST="$OUT/test_nav_vg_state"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) VGST_TEST="$VGST_TEST.exe" ;; esac
clang -O1 -DNAV_VG_STATE_HOST -DS5_FW_HOST -I. -I../luminol test_nav_vg_state.c nav_vg_state.c ../luminol/s5_fw_api_gx9.c -o "$VGST_TEST"
"$VGST_TEST"

echo "build_navv4.sh: A3 float-card geometry host test (Luminol 0.85 scale, no renderer)"
GEOM_TEST="$OUT/test_nav_float_geom"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) GEOM_TEST="$GEOM_TEST.exe" ;; esac
clang -O1 -I. test_nav_float_geom.c nav_float_geom.c -o "$GEOM_TEST"
"$GEOM_TEST"
echo "build_navv4.sh: A3 geometry ARM compile check (freestanding, no libc/division helpers)"
clang $CF -fstack-usage -c nav_float_geom.c -o "$OUT/nav_float_geom.o"

echo "build_navv4.sh: LUT pack host test (parser / record mapping / cache / selection / strength)"
LUT_TEST="$OUT/test_nav_lut_pack"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) LUT_TEST="$LUT_TEST.exe" ;; esac
clang -O1 -DNAV_LUT_HOST -DNAV_LUT_HOST_FS -I. test_nav_lut_pack.c nav_lut.c nav_lut_cube.c nav_lut_s5l.c -o "$LUT_TEST"
"$LUT_TEST"

echo "build_navv4.sh: .cube parser host test (identity N^3, constant, error codes)"
CUBE_TEST="$OUT/test_nav_lut_cube"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) CUBE_TEST="$CUBE_TEST.exe" ;; esac
clang -O1 -DNAV_LUT_HOST -DNAV_LUT_HOST_FS -I. test_nav_lut_cube.c nav_lut_cube.c -o "$CUBE_TEST"
"$CUBE_TEST"

echo "build_navv4.sh: S5L 17^3/33^3 -> GX9 9^3 host test (subset, title, CRC, short file)"
S5L_TEST="$OUT/test_nav_lut_s5l"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) S5L_TEST="$S5L_TEST.exe" ;; esac
clang -O1 -DNAV_LUT_HOST -DNAV_LUT_HOST_FS -I. test_nav_lut_s5l.c nav_lut_s5l.c -o "$S5L_TEST"
"$S5L_TEST"

echo "build_navv4.sh: FDL GX9 draft host test (addresses / args / 50-byte cap / RAM-only probe)"
FDL_TEST="$OUT/test_fdl_gx9"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) FDL_TEST="$FDL_TEST.exe" ;; esac
clang -O1 -DS5_FW_HOST -I../luminol ../luminol/test_fdl_gx9.c ../luminol/s5_fw_fdl_gx9.c -o "$FDL_TEST"
"$FDL_TEST"

echo "build_navv4.sh: language pack from port/gx9/cjk/lang (the new pages' Chinese titles/labels)"
( cd "$GX9/cjk" && "$PY" -B mklang.py "../navv4/out/NOVALANG.BIN" )
echo "build_navv4.sh: pack $(wc -c < "$OUT/NOVALANG.BIN" | tr -d ' ') B sha256=$(sha256sum "$OUT/NOVALANG.BIN" | cut -d' ' -f1)"
echo "build_navv4.sh: CJK pack regression (UTF-8 ids, per-font coverage, stroke weight)"
NOVA_CJK_WGHT="${NOVA_CJK_WGHT:-300}" "$PY" -B test_navv4_cjk.py --pack "$OUT/NOVALANG.BIN" --lang-max 81920

echo "build_navv4.sh: unicorn execution test (interaction + EDIT contract incl. defect A E13)"
run_heavy "test_navv4_edit.py" "$PY" -B test_navv4_edit.py --bin "$OUT/navv4.bin" --readelf "$OUT/navanav.readelf.txt"
echo "build_navv4.sh: persistence suite (S1-S5 + defect B S6/S7/S8)"
"$PY" -B test_navv4_store.py
echo "build_navv4.sh: rail order (LUT first, both-end clamp, per-page row memory)"
"$PY" -B test_navv4_order.py
echo "build_navv4.sh: quiet trigger (navv9: silent load + AF/AE summon)"
"$PY" -B test_navv4_quiet.py
echo "build_navv4.sh: entry gate (navv28: RAM-resident quiet payload; tick-free repeat; CFG/image change -> full entry)"
"$PY" -B test_navv4_gate.py
echo "build_navv4.sh: present hook (FHOOK install / restore / refuse)"
"$PY" -B test_navv4_fhook.py
echo "build_navv4.sh: pages + accent + twelve-page + CJK contract (P1-P6)"
run_heavy "test_navv4_pages.py" "$PY" -B test_navv4_pages.py --bin "$OUT/navv4.bin" --readelf "$OUT/navanav.readelf.txt" --pack "$OUT/NOVALANG.BIN"
echo "build_navv4.sh: navv5 pages 6..11 (Looks / Tone tuner / Colour mixer / Hue per colour / Tools / About)"
run_heavy "test_navv5_pages.py" "$PY" -B test_navv5_pages.py --bin "$OUT/navv4.bin" --readelf "$OUT/navanav.readelf.txt" --pack "$OUT/NOVALANG.BIN"

echo "build_navv4.sh: OSDOFF contract against the real builder/applier (O0-O4)"
if [ "$FAST" = "1" ]; then
  echo "  SKIP (FAST=1): OSDOFF"
elif [ -f "$NOVA/out/ramdump/A1-liveview.BIN" ] && [ -f "$NOVA/out/loader_gx9.bin" ]; then
  "$PY" -B test_navv4_osdoff.py --bin "$OUT/navv4.bin" --readelf "$OUT/navanav.readelf.txt"
else
  echo "  SKIP OSDOFF: out/ramdump/A1-liveview.BIN or out/loader_gx9.bin missing (never published)"
fi

echo "build_navv4.sh: novahold non-pixel regression (repair + idxflip; the pixel oracle pins the pre-Luminol 720x480 page)"
if [ "${SKIP_NOVAHOLD:-0}" = "1" ]; then
  echo "  SKIP (SKIP_NOVAHOLD=1): neither page-agnostic suite runs"
else
  "$PY" -B test_navv4_novahold_nonpixel.py --bin "$OUT/navv4.bin"
fi

echo "build_navv4.sh: sealing the image with the 40 B GX9S trailer (payload_verify)"
"$PY" -B ../../../tools/payload_seal.py seal "$OUT/navv4.bin" "$FINAL" --flags 0
END=$(grep -E ' [TtBbDd] _end$' "$OUT/navanav.nm.txt" | cut -d' ' -f1)
SHA=$("$PY" -B -c "import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$FINAL")
{
  echo "payload=NOVA-GX9 NAVV4 -- navv3 + defect A + defect B + pages 4 Video / 5 Overlays"
  echo "provenance=port/gx9/navv4/navanav.c|ui.c|ui.h = port/gx9/navv3/ + v4-edits.patch; nav_pages_v4.c|h = port/gx9/navlib/nav_pages.c|h + v4-edits.patch; nav_store_v4.c includes port/gx9/navlib/nav_store.c verbatim"
  echo "file=$FINAL"
  echo "size=$(wc -c < "$FINAL" | tr -d ' ')"
  echo "sha256=$SHA"
  echo "gfx_c_sha256=$(sha256sum "$SRC/gfx.c" | cut -d' ' -f1)"
  echo "assets_c_sha256=$(sha256sum "$SRC/assets.c" | cut -d' ' -f1)"
  echo "nav_pages_c_sha256=$(sha256sum ../navlib/nav_pages.c | cut -d' ' -f1)"
  echo "nav_store_c_sha256=$(sha256sum ../navlib/nav_store.c | cut -d' ' -f1)"
  echo "entry=0x00A13009 (GXLD +8, Thumb)"
  echo "seal=GX9S 40 B trailer, CRC32; flags=0 (no fw-exact pin; the live camera is 1.51 or 1.54)"
  echo "gates=FUSE=1 SAFE=1 IDGATE=1 by default; FUSE writes a:\\GX9BOOT.RUN (64 B); SAFE reads a:\\GX9SAFE.TXT; IDGATE checks 0x03F60002/0x03F1C020/0x0407D030 + the sites this flight patches"
  echo "hook_site=0x0480A442 (swap funnel; 40 4a 70 b5 unique in postboot1)"
  echo "stub_bytes=$(wc -c < "$OUT/stubh.bin" | tr -d ' ') at 0x03E9F098 (104 B padding of the loader slot)"
  echo "_end=0x$END"
  echo "sizes=$(tail -1 "$OUT/navanav.size.txt")"
  echo "pages=7 rail entries (LUT first, navv7): LUT(2) / Interface(4) / Image Quality(1) / Video(8) / Colour[Overlays(2) Looks(6) Tone tuner(6) Colour mixer(8) Hue per colour(8)] / Tools(2) / About(1) = 48 rows, 402 values (the LUT page row 0 takes its values from the card pack at run time)"
  echo "new_pages=Video (pages.c:270 pg_video, rows pages.c:186-196, values pages.c:174-179,221) / Overlays (pages.c:273 pg_over, rows pages.c:202-204, values pages.c:198-200)"
  echo "new_pages_navv5=Looks (pages.c:269, rows pages.c:154-172) / Tone tuner (pages.c:118, rows pages.c:110-116) / Colour mixer (pages.c:137, rows pages.c:135) / Hue per colour (pages.c:134, rows pages.c:133) / Tools (pages.c:275, rows pages.c:256-257) / About (pages.c:276, row pages.c:265)"
  echo "defect_A=KEY_PREV/KEY_NEXT are decoded but nav_page_step() returns early in EDIT (pageblocked=); the same masks flip in NAV"
  echo "defect_B=on a card without NOVAUI.CFG the page values are adopted as the store baseline (not dirty); SET confirm commits them, so SET->SET writes LANG_IDX=1 and an accent-only edit never writes the old 0"
  echo "osdoff=CFG OSDOFF=0/1 (default 0); 1 patches the visibility applier via the 28 B stub at 0x03E9F0C8 and clears v[8] on LCD only (0x05EE5DE4+0x1CC bit0), never v[7]/v[1..3]/v[9]; capture+replay at arm, replay+restore at release"
  echo "osd_stub_bytes=$(wc -c < "$OUT/stubv.bin" | tr -d ' ') at 0x03E9F0C8 (after the 48 B swap stub; 104 B slot total)"
  echo "page_keys=KEY_PREV/KEY_NEXT are CFG bit masks, default 0 = OFF (the GX9 left/right masks are not measured); PAGE= opens on a page"
  echo "accent=pages.c:254-255 acc[] {Lumix yellow, Leica red, Teal, Mono}; the Accent colour row (Interface page row 3) selects it"
  echo "framebuffer=the surface record's front, and ONLY the measured pair {0x09DB0800,0x09A2C800}"
  echo "config=a:\\\\NOVAHOLD.CFG (fallback a:\\\\HOOKDRAW.CFG) -- the novahold card contract, unchanged"
  echo "store=a:\\\\NOVAUI.CFG (LANG_IDX / MENU_STYLE / S9_GUIDE / ACCENT; foreign keys preserved)"
  echo "log=a:\\\\NOVAHOLD.LOG (novahold's name on purpose: its suites read it for the regression)"
  echo "keys=KEYADDR=0x062191A8 KEY_UP=8 KEY_DOWN=10 KEY_SET=1000 KEY_BACK=80 KEY_AFAE=400 (measured 2026-12-07) KEY_PREV=0 KEY_NEXT=0"
  echo "mode=NAV default; SET enters EDIT (row locked, UP/DOWN cycle its value); SET confirms; BACK cancels; BACK in NAV exits; page keys are ignored in EDIT"
  echo "render=page flip = recompose; list-window scroll = recompose; selection move = two rows; value step = row + card"
  echo "language=port/gx9/cjk/lang/zh.txt carries the new titles/labels (appended, 13 entries for navv4 + 31 for navv5; pack out/NOVALANG.BIN $(wc -c < "$OUT/NOVALANG.BIN" | tr -d ' ') B)"
  echo "regression=novahold's three suites pass with KEYADDR=0; navv3's K1-K10/E0-E12 run unchanged (E13 added); P1 still equals navv2"
  echo "built=$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
} > "$OUT/build-info.txt"

echo "build_navv4.sh: hard constraint re-check (protected BINs + source manifest)"
GUARD_AFTER=$(sha256sum $GUARD_BINS | awk '{print $1}' | tr '\n' ' ')
if [ "$GUARD_BEFORE" != "$GUARD_AFTER" ]; then
  echo "build_navv4.sh: a protected BIN changed during this build -- refusing" >&2
  exit 1
fi
if ! manifest | cmp -s - "$OUT/protected-before.txt"; then
  echo "build_navv4.sh: a protected source file changed during this build -- refusing" >&2
  manifest | diff -u "$OUT/protected-before.txt" - | head -20 >&2 || true
  exit 1
fi
echo "build_navv4.sh: protected BIN sha256 unchanged ($GUARD_AFTER)"
echo "build_navv4.sh: protected source manifest unchanged"

echo
echo "build_navv4.sh: PASS"
echo "  artefact : $FINAL ($(wc -c < "$FINAL" | tr -d ' ') B, sha256 $SHA)"
echo "  evidence : $OUT/build-info.txt $OUT/navanav.disasm.txt $OUT/navanav.readelf.txt"
echo "  next     : card root a:\\\\GX9LDR.BIN + a:\\\\NOVAHOLD.CFG + a:\\\\NOVALANG.BIN (navv4 pack)"
