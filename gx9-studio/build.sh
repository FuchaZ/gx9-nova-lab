#!/bin/sh
set -eu

ROOT="$(cd "$(dirname "$0")" && pwd)"
PY="${PY:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then PY=python; fi
TC_BIN="$(echo "$ROOT"/toolchain/arm-gnu-toolchain-*/bin)"
if [ ! -x "$TC_BIN/arm-none-eabi-gcc" ]; then
    TC_BIN="$(dirname "$(command -v arm-none-eabi-gcc)")"
fi
CC="$TC_BIN/arm-none-eabi-gcc"
OBJCOPY="$TC_BIN/arm-none-eabi-objcopy"
OBJDUMP="$TC_BIN/arm-none-eabi-objdump"
NM="$TC_BIN/arm-none-eabi-nm"
SIZE="$TC_BIN/arm-none-eabi-size"

mkdir -p "$ROOT/out"

EXP_DEF=""
if [ "${GX9_EXPERIMENT:-1}" != "0" ]; then
    EXP_DEF="-DGX9_EXPERIMENT"
fi
CFLAGS_BASE="-mcpu=cortex-a7 -mthumb -mfloat-abi=soft -ffreestanding -nostdlib -fno-builtin -fno-common -ffunction-sections -fdata-sections -Wall -Wextra -Wno-unused-function $EXP_DEF -I$ROOT/sdk -I$ROOT/src"
CFLAGS_SZ="$CFLAGS_BASE -Oz"
CFLAGS_HOT="$CFLAGS_BASE -O2"
LDFLAGS="-T $ROOT/src/novax9_ldr.ld -nostdlib -Wl,--gc-sections -Wl,-Map=$ROOT/out/GX9LDR.map"

echo "[1/3] Compiling NOVA GX9 v15.2 port (custom LUTs + float card) for DC-GX9 / DC-GX7MK3 v1.5..."
"$CC" $CFLAGS_HOT -c "$ROOT/src/gx9_grain.c" -o "$ROOT/out/gx9_grain.o"
"$CC" $CFLAGS_SZ -c "$ROOT/src/gx9_post.c"  -o "$ROOT/out/gx9_post.o"
"$CC" $CFLAGS_SZ -c "$ROOT/src/gx9_hud.c"   -o "$ROOT/out/gx9_hud.o"
"$CC" $CFLAGS_SZ -c "$ROOT/src/gx9_float.c" -o "$ROOT/out/gx9_float.o"
"$CC" $CFLAGS_SZ $LDFLAGS \
    "$ROOT/src/novax9_entry.S" \
    "$ROOT/src/gx9_tramp.S" \
    "$ROOT/src/gx9_ldr.c" \
    "$ROOT/src/gx9_isp.c" \
    "$ROOT/src/gx9_cube.c" \
    "$ROOT/src/gx9_s5l.c" \
    "$ROOT/src/gx9_grade.c" \
    "$ROOT/src/gx9_ui.c" \
    "$ROOT/out/gx9_hud.o" \
    "$ROOT/out/gx9_float.o" \
    "$ROOT/out/gx9_grain.o" \
    "$ROOT/out/gx9_post.o" \
    -lgcc \
    -o "$ROOT/out/GX9LDR.elf"

echo "[2/3] Generating flat binary out/GX9LDR.BIN..."
"$OBJCOPY" -O binary "$ROOT/out/GX9LDR.elf" "$ROOT/out/GX9LDR.BIN"
"$SIZE" "$ROOT/out/GX9LDR.elf"
"$NM" -n "$ROOT/out/GX9LDR.elf" > "$ROOT/out/GX9LDR.sym"
"$OBJDUMP" -d "$ROOT/out/GX9LDR.elf" > "$ROOT/out/GX9LDR.dis"

echo "[3/3] Running strict GXLD header / memory / zero-FPU safety verification..."
"$PY" "$ROOT/tools/verify_gxld.py" "$ROOT/out/GX9LDR.BIN" "$ROOT/out/GX9LDR.sym" "$ROOT/out/GX9LDR.dis"
