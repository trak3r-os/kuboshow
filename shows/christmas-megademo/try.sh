#!/bin/bash
# try.sh "Show Name" sheet.png [scene ...]: push a show to the Pi and make a contact sheet of its scenes
D=$(dirname "$(readlink -f "$0")"); . "$D/../rig.sh"; n=$1; o=$2; shift 2
scp -q $P "$D/push.py" $R:navidad/ && scp -q $P "$D/shows/$n.json" "$R:navidad/show.json" || exit 1
ssh $P $R "python3 ~/navidad/push.py ~/navidad/show.json ${*@Q}" > "$o.json" || exit 1
python3 - "$o" <<'P'
import base64, io, json, sys
from PIL import Image, ImageDraw
d = json.load(open(sys.argv[1] + ".json")); W = 4 if len(d) > 4 else 2; k = 360 if W == 4 else 640; S = Image.new("RGB", (W * k, (len(d) + W - 1) // W * (k * 3 // 4 + 14)))
for i, (n, b) in enumerate(d):
    x, y = i % W * k, i // W * (k * 3 // 4 + 14); S.paste(Image.open(io.BytesIO(base64.b64decode(b))).resize((k, k * 3 // 4)), (x, y + 14)); ImageDraw.Draw(S).text((x + 3, y + 1), n, "white")
S.save(sys.argv[1])
P
