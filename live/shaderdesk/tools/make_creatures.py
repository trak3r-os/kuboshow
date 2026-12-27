#!/usr/bin/env python3
"""Draw the desk's own creatures (assets/creatures/*.png) with the same code the phone draws with.

Run it again after changing ui/draw_shapes.js or the paint below: python3 tools/make_creatures.py"""
import base64
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "creatures"

# Each one: (file name, kind, JavaScript that paints it). `p` is the paint layer's 2D context; the helpers below
# keep the art short. Whatever is painted outside the body is cut away when the creature is composed.
HELPERS = """
const all = c => { p.fillStyle = c; p.fillRect(0, 0, 512, 512); };
const dot = (x, y, r, c) => { p.fillStyle = c; p.beginPath(); p.arc(x, y, r, 0, 7); p.fill(); };
const oval = (x, y, rx, ry, c, a = 0) => { p.fillStyle = c; p.beginPath(); p.ellipse(x, y, rx, ry, a, 0, 7); p.fill(); };
const line = (d, c, w) => { p.strokeStyle = c; p.lineWidth = w; p.lineCap = 'round'; p.stroke(new Path2D(d)); };
const shape = (d, c) => { p.fillStyle = c; p.fill(new Path2D(d)); };
const grad = (x0, y0, x1, y1, ...stops) => {
  const g = p.createLinearGradient(x0, y0, x1, y1);
  stops.forEach((c, i) => g.addColorStop(i / (stops.length - 1), c));
  p.fillStyle = g; p.fillRect(0, 0, 512, 512);
};
"""

CREATURES = [
    ("clownfish", "fish", """
        grad(0, 130, 0, 380, '#ff9d2e', '#ff5a1f');
        for (const [x, w] of [[352, 30], [236, 34], [124, 22]]) {
          line(`M ${x} 60 C ${x + 34} 180 ${x + 34} 330 ${x} 460`, '#1b1c33', w * 2 + 16);
          line(`M ${x} 60 C ${x + 34} 180 ${x + 34} 330 ${x} 460`, '#ffffff', w * 2);
        }
    """),
    ("tang", "fish", """
        grad(100, 130, 420, 380, '#1fd1ff', '#2f5bff', '#4a2fd0');
        shape('M 40 140 L 140 210 L 140 300 L 40 372 Z', '#ffd32a');
        oval(300, 100, 80, 40, '#ffd32a'); oval(262, 420, 66, 36, '#ffd32a');
        line('M 130 250 C 190 170 290 170 330 210', '#14154a', 34);
        for (const [x, y] of [[180, 300], [220, 330], [262, 342], [200, 200]]) dot(x, y, 9, '#8ef3ff');
    """),
    ("monarch", "butterfly", """
        grad(0, 80, 0, 440, '#ffd32a', '#ff7b1f', '#ff3d6e');
        for (const s of [1, -1]) {
          const X = x => 256 + s * (x - 256);
          dot(X(120), 150, 34, '#ffffff'); dot(X(120), 150, 18, '#7b2ff7');
          dot(X(150), 372, 28, '#35e0c4'); dot(X(150), 372, 13, '#ffffff');
          line(`M ${X(240)} 260 L ${X(80)} 100 M ${X(240)} 270 L ${X(70)} 220 M ${X(240)} 300 L ${X(100)} 420`, '#8a2410aa', 11);
          for (const [x, y] of [[78, 122], [66, 170], [96, 232], [104, 412], [140, 432]]) dot(X(x), y, 9, '#fff6c2');
        }
        oval(256, 290, 36, 130, '#3b2a6b'); dot(256, 160, 56, '#ffcf8a');
    """),
    ("teal-bird", "bird", """
        grad(0, 120, 0, 420, '#48f0c0', '#14a7d9', '#4356e8');
        oval(256, 340, 70, 80, '#fff1c9');
        for (const s of [1, -1]) {
          const X = x => 256 + s * (x - 256);
          line(`M ${X(176)} 262 C ${X(140)} 220 ${X(110)} 200 ${X(70)} 176`, '#ff5d9e', 20);
          line(`M ${X(186)} 292 C ${X(150)} 262 ${X(130)} 240 ${X(108)} 230`, '#ffd32a', 16);
          dot(X(196), 292, 17, '#ff8fb8');
        }
        oval(256, 140, 70, 40, '#ff5d9e'); oval(256, 450, 90, 45, '#ff5d9e');
    """),
    ("pink-jelly", "jellyfish", """
        grad(0, 60, 0, 460, '#ffc4f0', '#ff5fc4', '#a24bff', '#4a7dff');
        for (const [x, y, r] of [[168, 118, 24], [256, 96, 16], [338, 122, 28], [382, 186, 16], [132, 196, 18]]) {
          dot(x, y, r, '#ffffffb0'); dot(x, y, r * .5, '#ffe27a');
        }
    """),
    ("moss-monster", "monster", """
        grad(0, 100, 0, 470, '#b8f34a', '#35c46a', '#158a8f');
        for (const [x, y, r] of [[150, 290, 24], [362, 268, 30], [342, 170, 15], [170, 180, 12], [386, 340, 16]]) dot(x, y, r, '#1c9c5b');
        oval(256, 336, 92, 68, '#f4ffc2');
        shape('M 100 40 L 220 40 L 220 130 L 150 176 Z', '#ffb23e'); shape('M 412 40 L 292 40 L 292 130 L 362 176 Z', '#ffb23e');
        oval(180, 460, 56, 30, '#ffb23e'); oval(332, 460, 56, 30, '#ffb23e');
    """),
    ("red-rocket", "rocket", """
        grad(150, 0, 360, 0, '#ffffff', '#f1f4ff', '#aab4d8');
        shape('M 0 0 H 512 V 122 C 340 150 172 150 0 122 Z', '#ff4757');
        shape('M 0 330 C 170 360 340 360 512 330 V 392 H 0 Z', '#ff4757');
        shape('M 0 270 H 190 V 512 H 0 Z', '#2f6bff'); shape('M 512 270 H 322 V 512 H 512 Z', '#2f6bff');
        shape('M 170 392 H 342 V 512 H 170 Z', '#ffa51f');
    """),
    ("violet-puffer", "fish", """
        grad(0, 130, 0, 380, '#c79bff', '#8e44ec', '#ffd1a6');
        for (const [x, y, r] of [[200, 190, 20], [252, 170, 14], [160, 240, 13], [300, 186, 11], [236, 226, 9]]) dot(x, y, r, '#ffe27a');
        oval(330, 370, 170, 60, '#ffe6cc');
        shape('M 40 140 L 130 215 L 130 297 L 40 372 Z', '#ff6bcb');
        oval(262, 96, 90, 46, '#ff6bcb'); oval(262, 424, 70, 36, '#ff6bcb');
    """),
]

# The faces that are not the body's default ones.
FACES = {
    "tang": "[{type:'round',x:388,y:218,r:38},{type:'oh',x:436,y:292,r:44}]",
    "moss-monster": "[{type:'round',x:204,y:206,r:44},{type:'round',x:308,y:206,r:34},{type:'fangs',x:256,y:306,r:104}]",
    "pink-jelly": "[{type:'cross',x:210,y:168,r:28},{type:'cross',x:302,y:168,r:28},{type:'smile',x:256,y:214,r:50}]",
    "violet-puffer": "[{type:'lashes',x:388,y:216,r:34},{type:'smile',x:426,y:296,r:44}]",
}

PAGE = """
([kind, paint, faces]) => {
  const S = CreatureShapes, art = S.makeCanvas(), layer = S.makeCanvas(), p = layer.getContext('2d');
  new Function('p', paint)(p);
  S.compose(art, kind, layer, faces ? eval(faces) : S.defaultFaces(kind));
  return S.shrink(art).toDataURL('image/png');
}
"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    shapes = (ROOT / "ui" / "draw_shapes.js").read_text(encoding="utf-8")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_content("<!DOCTYPE html><title>creatures</title>")
        page.add_script_tag(content=shapes)
        for name, kind, paint in CREATURES:
            url = page.evaluate(PAGE, [kind, HELPERS + paint, FACES.get(name)])
            (OUT / ("%s-%s.png" % (kind, name))).write_bytes(base64.b64decode(url.split(",", 1)[1]))
            print(name)
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
