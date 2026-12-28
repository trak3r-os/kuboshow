#!/usr/bin/env python3
"""Writes the show "Amiga Attract" for KuboShow: the real Amiga through the capture stick, never tested on the Pi.

    python3 -B kuboshow_scene.py OUT.json

Needs, on the KuboShow machine, the user shader user_amiga_screen (it cuts the 320x256 picture out of the capture
and takes it in channel 0). Three looks, because the Amiga shows two kinds of screen over the same HDMI signal:
  AGA crt    lores demos and games: cut out, CRT tube, small letters at the bottom
  Full       Workbench / RTG screens: the whole frame, no cut
  AGA wall   lores picture mirrored, for the parts of an evening where it is background only
Scene building follows christmas-megademo/kit.py (read only)."""
import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "christmas-megademo"))
from kit import scene, title

CAP = dict(ch0="video:captura0")
label = lambda text: title("label", text, x=0, y=-0.82, scale=0.32, level=0.9)

full = scene("Amiga Full", deckA="live", video="captura0", crt=0.25, vignette=0.2)
scenes = [
    scene("Amiga AGA CRT", live=True, crt=0.35, bloom=0.2, vignette=0.3, layers=[label("AMIGA 4000 LIVE")]),
    full,
    scene("Amiga Wall", live=True, mirror=0.5, bloom=0.3, transition="crossfade", layers=[label("AMIGA")]),
]
d = {"name": "Amiga Attract", "duration": 60.0, "loop": True, "scenes": scenes, "cues": [s["name"] for s in scenes]}
Path(sys.argv[1]).write_text(json.dumps(d, indent=1)); print(sys.argv[1], len(scenes), "scenes")
