#!/bin/bash
# Uploads the atlases and shaders to the Pi and writes letters/ids.json
cd "$(dirname "$(readlink -f "$0")")" && . ../rig.sh
ssh $P $R 'mkdir -p ~/navidad' && scp -q $P assets.py letters/*.png letters/*.glsl $R:navidad/ && ssh $P $R 'python3 ~/navidad/assets.py ~/navidad' && scp -q $P $R:navidad/ids.json letters/ && cat letters/ids.json
