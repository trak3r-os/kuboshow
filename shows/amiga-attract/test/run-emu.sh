#!/bin/bash
# run-emu.sh WORK SECONDS PREFIX [INTERVAL]: boots the COPY of the Amiga system in WORK/uae under Xvfb + FS-UAE,
# saving a screenshot every INTERVAL seconds in WORK/shots. Everything it starts it stops again, by process id.
# WORK/uae holds pkg/ (FS-UAE), rom/kick.rom and dh0/ (copy of SYS:). Never point it at anything but a copy.
W=$1; T=$2; P=$3; I=${4:-5}; D=:93
cat > $W/uae/attract.fs-uae <<CFG
[fs-uae]
amiga_model = A4000/040
kickstart_file = $W/uae/rom/kick.rom
chip_memory = 2048
zorro_iii_memory = 65536
graphics_card = uaegfx
graphics_memory = 32768
jit_compiler = 1
hard_drive_0 = $W/uae/dh0
hard_drive_0_label = Root
base_dir = $W/uae/base
fullscreen = 0
window_width = 1280
window_height = 720
audio_driver = null
video_sync = 0
automatic_input_grab = 0
floppy_drive_count = 0
CFG
Xvfb $D -screen 0 1280x720x24 >/dev/null 2>&1 & X=$!; sleep 1
cd $W/uae/pkg/FS-UAE/Linux/x86-64 || exit 1
DISPLAY=$D SDL_AUDIODRIVER=dummy ./fs-uae $W/uae/attract.fs-uae > $W/uae/$P.log 2>&1 & E=$!
trap 'kill $E $X 2>/dev/null' EXIT
for t in $(seq $I $I $T); do
  sleep $I
  kill -0 $E 2>/dev/null || { echo "emulator gone at $t s"; break; }
  DISPLAY=$D ffmpeg -loglevel error -y -f x11grab -video_size 1280x720 -i $D -frames:v 1 $W/shots/$P-$(printf %03d $t).png
done
kill $E 2>/dev/null; sleep 2; kill -9 $E 2>/dev/null; kill $X 2>/dev/null; wait 2>/dev/null
