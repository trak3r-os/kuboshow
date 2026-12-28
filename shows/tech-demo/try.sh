#!/bin/bash
# try.sh from to sheet.png
cd "$(dirname "$(readlink -f "$0")")" && . ../rig.sh
scp -q $P push.py show.json $R:techdemo/ && ssh $P $R "python3 ~/techdemo/push.py ~/techdemo/show.json $1 $2" > "$3.json" && python3 ../christmas-megademo/sheet.py "$3.json" "$3"
