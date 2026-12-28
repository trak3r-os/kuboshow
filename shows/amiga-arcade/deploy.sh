#!/bin/bash
# deploy.sh [--restart] [--scale .5]: clips, shaders and pictures to the Pi, both shows rebuilt with the ids the Pi
# gave, saved there, and "Amiga Arcade" loaded. The clips go in before the pictures: the desk reads its list of videos
# again when a picture is uploaded, so no restart is needed. --restart lets push.py restart the desk if that fails.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
. ../rig.sh
restart=""; build=()
for a in "$@"; do if [[ $a == --restart ]]; then restart=--restart; else build+=("$a"); fi; done
tar cf - assets.py push.py play.py check.py shaders pictures clips | ssh $P $R 'mkdir -p ~/amiga-arcade && tar xf - -C ~/amiga-arcade &&
  cp ~/amiga-arcade/clips/aa_*.mp4 ~/kuboshow/live/shaderdesk/assets/' &&
ssh $P $R "python3 ~/amiga-arcade/assets.py ~/amiga-arcade" && scp -q $P $R:amiga-arcade/ids.json . &&
python3 build.py "${build[@]}" && scp -q $P show.json recorded.json $R:amiga-arcade/ &&
ssh $P $R "python3 ~/amiga-arcade/push.py ~/amiga-arcade $restart"
