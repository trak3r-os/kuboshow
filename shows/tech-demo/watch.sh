#!/bin/bash
# watch.sh from to sheet.png: like try.sh, but playing the arrangement, so the captions are in the pictures; lists the freezes too
cd "$(dirname "$(readlink -f "$0")")" && . ../rig.sh
scp -q $P push.py watch.py show.json $R:techdemo/ && ssh $P $R "T=\$(date +%s); python3 ~/techdemo/watch.py ~/techdemo/show.json $1 $2; echo 'frozen:' >&2; journalctl -u kuboshow --no-pager --since @\$T -o cat | awk '/Rendered/ {f=\$2; t=\$5; if (pt && t-pt>2.6) printf \"  %d frames in %.1f s\n\", f-pf, t-pt; pf=f; pt=t}' >&2" > "$3.json" && python3 ../christmas-megademo/sheet.py "$3.json" "$3"
