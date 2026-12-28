#!/bin/bash
# check.sh sheet.png [first last]: a contact sheet of what the projector got.   check.sh loop [loops]: the real-time pass.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
. ../rig.sh
o=$1; shift
[[ "$o" == loop ]] && exec ssh $P $R "cd ~/superdemo && python3 loop.py show.json $*"
ssh $P $R "cd ~/superdemo && python3 check.py show.json $*" > "$o.json" || exit 1
python3 ../christmas-megademo/sheet.py "$o.json" "$o"
