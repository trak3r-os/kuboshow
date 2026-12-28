#!/bin/bash
# deploy.sh [build.py options]: shaders and pictures to the Pi, show.json rebuilt with the ids the Pi gave, loaded.
# Then, on the Pi: python3 ~/superdemo/play.py
cd "$(dirname "$(readlink -f "$0")")" || exit 1
. ../rig.sh
still=""; [[ " $* " == *" --no-live "* ]] && still=still
tar cf - assets.py push.py play.py check.py loop.py probe.py shaders pictures | ssh $P $R 'mkdir -p ~/superdemo && tar xf - -C ~/superdemo' &&
ssh $P $R "python3 ~/superdemo/assets.py ~/superdemo $still" && scp -q $P $R:superdemo/ids.json . &&
python3 build.py "$@" && scp -q $P show.json $R:superdemo/ && ssh $P $R "python3 ~/superdemo/push.py ~/superdemo/show.json"
