#!/bin/bash
# Builds the Amiga binaries into bin/ with a cross toolchain (AMIGA_TOOLCHAIN), and copies nativo next to them.
set -e
H=$(dirname "$(readlink -f "$0")"); . "$H/../rig.sh"; need AMIGA_TOOLCHAIN AMIGA_NATIVO; T=$AMIGA_TOOLCHAIN; mkdir -p "$H/bin"
"$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -noixemul -s -o "$H/bin/Attract" "$H/src/attract.c"
"$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -noixemul -s -o "$H/bin/Probe" "$H/test/probe.c"
"$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -noixemul -s -o "$H/bin/Kubo" "$H/src/kubo.c"
"$T/m68k-amigaos-gcc" -m68020 -O2 -Wall -noixemul -s -o "$H/bin/Hands" "$H/src/hands.c"
"$T/vasmm68k_mot" -quiet -Fhunkexe -kick1hunks -nosym -o "$H/bin/WhdTest.slave" "$H/test/whdtest.asm"
cp "$AMIGA_NATIVO" "$H/bin/nativo"
ls -l "$H/bin"
