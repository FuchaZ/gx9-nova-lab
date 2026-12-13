#!/bin/sh
# tools/env.sh -- put an LLVM toolchain (clang, ld.lld, llvm-*) on PATH for the GX9 builds.
#
# The author's box keeps llvm-mingw under tools/llvm; a clean clone has nothing, so this
# script looks for the usual Windows installs.  The build uses clang --target=armv7a-none-eabi
# plus ld.lld/llvm-objcopy (see build_navv4.sh), not arm-none-eabi-gcc.
#
# Override with:  LLVM_MINGW_BIN=/path/to/bin sh build_navv4.sh
set -u

if [ -n "${LLVM_MINGW_BIN:-}" ]; then
    PATH="$LLVM_MINGW_BIN:$PATH"
    export PATH
    return 0 2>/dev/null || exit 0
fi

for d in \
    "$HOME"/AppData/Local/Microsoft/WinGet/Packages/MartinStorsjo.LLVM-MinGW.*/llvm-mingw-*/bin \
    "$HOME"/AppData/Local/Microsoft/WinGet/Packages/MartinStorsjo.LLVM-MinGW.*/bin \
    "/c/Program Files/LLVM/bin" \
    "$HOME"/llvm-mingw*/bin \
    /usr/lib/llvm-*/bin
do
    if [ -f "$d/clang.exe" ] || [ -f "$d/clang" ]; then
        PATH="$d:$PATH"
        export PATH
        break
    fi
done
