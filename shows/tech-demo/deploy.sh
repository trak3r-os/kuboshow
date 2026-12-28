#!/bin/bash
# Uploads captions and shaders to the Pi, then rebuilds the show with the new picture ids
cd "$(dirname "$(readlink -f "$0")")" && . ../rig.sh
tar cf - assets.py cards shaders | ssh $P $R 'mkdir -p ~/techdemo && tar xf - -C ~/techdemo && python3 ~/techdemo/assets.py ~/techdemo 2>&1 | grep -v "Saved and compiled. \[\]"' && scp -q $P $R:techdemo/ids.json . && python3 tech.py
