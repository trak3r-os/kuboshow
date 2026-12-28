#!/usr/bin/env python3
"""Writes ui/shader_tags.js, what the shader chooser knows beyond the catalogue: the themes it offers as chips, the
shaders shown first and the ones shown last because their picture is almost black or one flat colour. Run it again
after adding shaders or thumbnails. Needs Pillow only: it reads the thumbnails, nothing is rendered."""
import json
import re
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import catalog   # noqa: E402
import instant   # noqa: E402

# id, chip, words a search finds it by, pattern on title and file name, Play moods, titles added, titles left out.
# The added and left-out titles were chosen looking at the thumbnails: names alone miss and mislead.
THEMES = (
    ("camera", "Camera", "camera webcam person people mirror green screen chroma key body", r"\bcam_", ("camera",), (), ()),
    ("christmas", "Christmas & snow", "christmas xmas navidad snow nieve winter",
     r"christmas|navidad|xmas|snow|nieve", (),
     ("Floating Sandbox Rain", "StarField02", "starzzzz", "Starfield Test 1", "Simple perlin night sky stars",
      "Simple star field", "Campo Estrellas Warp", "Starfield Warp", "Cristal De Fase", "Pulsar Galaxy", "Facade Rain",
      "Moonlit Water", "Spinning Star Rotation S"), ()),
    ("fire", "Fire", "fire flame fuego lava ember warm",
     r"fire|flame|fuego|llama|ember|lava|brasa", (),
     ("Solar prominence at the limb", "Pulsar Sunset", "Facade Cracks", "Liquid Tunnel Hello Worl",
      "Fiery Spiral Sine Mod"), ("fire fire",)),
    ("water", "Water", "water agua sea ocean rain",
     r"water|ocean|\bsea\b|seascape|underwater|rain\b|raindrop|ripple|lluvia", (),
     ("Turbulent Marble Swirl", "Marea De Mercurio", "Waves Fluid Patterns", "Fl_ow", "Bump Light",
      "Vortices behind a cylinder", "Splash"),
     ("Matrix rain < 200 char", "[SH17A] Matrix rain", "Gold Noise Rain Gradatio", "Lluvia Digital",
      "Watercolor Random Brush", "Watercolor Sine Rotate", "rainbow baby", "Rainbow Draw - 180 chars")),
    ("space", "Space", "space stars galaxy planet cosmos",
     r"star(?!e)|galax|nebula|planet|cosmos|meteor|moon|estrella|wormhole", ("cosmos",),
     ("Solar prominence at the limb",),
     ("Five-pointed", "Five-pointed star, polar form", "Spinning Star Rotation S", "Colorful Star Distance")),
    ("calm", "Calm", "calm chill soft relax", r"aurora|calm", ("chill",), ("Realistic Sun Sky",), ()),
    ("nature", "Nature", "nature flower tree sky sunset",
     r"flower|leaf|leaves|tree|forest|vine|sunset|sunrise|sun sky|cloud|desert|terrain|cells?\b|amoeb|bubble|lily|aurora|garden",
     ("organic",), ("Submarine Underwater", "Moonlit Water"), ("Disco Lights Tunnel", "Rubiks Cube Scroll Mix")),
    ("tunnel", "Tunnels", "tunnel", r"tunnel|tunel|corridor|vortex|wormhole", (), ("Pulsar Hallway",),
     ("Vortices behind a cylinder",)),
    ("party", "Party", "party disco", r"disco|neon|kaleid|caleid|laser|psyche|trippy|hypno|strobe", ("party",), (), ()),
    ("retro", "Retro", "retro amiga demoscene",
     r"amiga|copper|raster|demoscene|plasma|synthwave|pixel|matrix|kefren|twister|rotozoom|scroller|retro", ("retro",),
     (), ()),
)


def plain(path):
    """Almost black, or one colour nearly everywhere: nothing to choose it by."""
    with Image.open(path) as image:
        pixels = image.convert("RGB").resize((64, 36))
        data = [pixels.getpixel((x, y)) for y in range(36) for x in range(64)]
    lit = sum(1 for r, g, b in data if .299 * r + .587 * g + .114 * b > 46) / len(data)
    middle = [sorted(channel)[len(data) // 2] for channel in zip(*data)]
    same = sum(1 for pixel in data if max(abs(a - b) for a, b in zip(pixel, middle)) < 16) / len(data)
    return (lit < .04 and sum(middle) < 45) or same > .95


def main():
    entries = catalog.scan(str(ROOT / "shaders"))
    by_title = {entry["title"]: entry["id"] for entry in entries}
    known = {entry["id"] for entry in entries}
    moods = {}
    for look in instant.LOOKS:
        moods.setdefault(look["mood"], set()).add(look["shader"])
    themes, picked = [], set()
    for ident, label, words, pattern, looks, added, left in THEMES:
        missing = [title for title in added + left if title not in by_title]
        if missing:
            raise SystemExit(f"{ident}: no shader is called {missing}")
        found = {e["id"] for e in entries if re.search(pattern, e["title"] + " " + e["id"].split("_st_")[0], re.I)}
        for mood in looks:
            found |= moods[mood]
        found |= {by_title[title] for title in added}
        found -= {by_title[title] for title in left}
        picked |= {by_title[title] for title in added}
        themes.append({"id": ident, "label": label, "words": words, "shaders": sorted(found & known)})
    thumbs = ROOT / "assets" / "thumbs"
    dull = sorted(i for i in known - picked if (thumbs / f"{i}.jpg").is_file() and plain(thumbs / f"{i}.jpg"))
    made = {e["id"] for e in entries if "kuboshow" in str(e["author"]).lower()}
    first = sorted(((made | {look["shader"] for look in instant.LOOKS}) & known) - set(dull))
    data = {"themes": themes, "first": first, "last": dull}
    (ROOT / "ui" / "shader_tags.js").write_text(
        "/* Written by tools/make_shader_tags.py: do not edit by hand. */\n"
        "const ShaderTags = " + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n"
        "if (typeof module !== 'undefined') module.exports = ShaderTags;\n", encoding="utf-8")
    print(f"{len(first)} first, {len(dull)} last; " + ", ".join(f"{t['id']} {len(t['shaders'])}" for t in themes))


if __name__ == "__main__":
    main()
