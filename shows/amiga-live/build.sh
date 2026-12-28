#!/bin/bash
# Builds the Amiga programs of Amiga Live into bin/ with a cross toolchain (AMIGA_TOOLCHAIN) and copies
# nativo next to them.
set -e
H=$(dirname "$(readlink -f "$0")"); . "$H/../rig.sh"; need AMIGA_TOOLCHAIN AMIGA_NATIVO; T=$AMIGA_TOOLCHAIN; mkdir -p "$H/bin"
[ -f "$H/src/art_font.h" ] || python3 "$H/art.py"
"$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -fomit-frame-pointer -noixemul -s -o "$H/bin/Wall" "$H/src/wall.c"
[ -f "$H/src/drag.c" ] && "$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -noixemul -s -o "$H/bin/Drag" "$H/src/drag.c"
[ -f "$H/src/jukebox.c" ] && "$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -noixemul -s -o "$H/bin/Jukebox" "$H/src/jukebox.c"
cp "$AMIGA_NATIVO" "$H/bin/nativo"
ls -l "$H/bin"
