#!/usr/bin/env python3
"""Check on real GLES (Mesa) that the fingers of /api/touch reach iMouse and iTouch, and only then.

Probe shaders paint the values they get as colours; --pictures DIR also saves two phones drawing with the three
touch shaders, to look at.
"""
import argparse
import ctypes
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from glreal import GL, glReadPixels
import catalog
from mesa import pbuffer
from renderer import Renderer
from show import Store

W, H = 536, 402
# red, green: where iMouse is; blue: 1 pressed, .5 released, 0 never touched.
MOUSE = """void mainImage(out vec4 c, in vec2 p) {
    c = vec4(iMouse.xy / iResolution.xy, iMouse.z > 0.0 ? 1.0 : iMouse.z < 0.0 ? 0.5 : 0.0, 1.0);
}"""
# Left half: the first finger (x, y, pressure). Right half: the second one (pressure, hue, where it came from).
FINGERS = """uniform vec4 iTouch[8];
uniform vec2 iTouchFrom[8];
void mainImage(out vec4 c, in vec2 p) {
    c = p.x < 0.5 * iResolution.x ? vec4(iTouch[0].xy / iResolution.xy, iTouch[0].z, 1.0)
                                  : vec4(iTouch[1].z, iTouch[1].w, iTouchFrom[1].x / iResolution.x, 1.0);
}"""
# Keeps everywhere the pressure it has ever seen, so only an emptied buffer goes back to black.
KEPT = """//! comun
uniform vec4 iTouch[8];
//! pasada A
//! iChannel0 = buffer:A
void mainImage(out vec4 c, in vec2 p) {
    c = max(texture(iChannel0, p / iResolution.xy), vec4(iTouch[0].z));
}
//! pasada imagen
//! iChannel0 = buffer:A
void mainImage(out vec4 c, in vec2 p) { c = vec4(texture(iChannel0, p / iResolution.xy).rgb, 1.0); }"""
PROBES = {"user_probe_mouse": MOUSE, "user_probe_fingers": FINGERS, "user_probe_kept": KEPT}
FULL = [[0, 0], [1, 0], [1, 1], [0, 1]]


class Desk:
    def __init__(self):
        self.now = 100.0
        self.frames = 0
        self.store = Store(clock=lambda: self.now)
        self.store.update({"text": "", "deckA": "neon", "hue": .5, "level": .85, "mix": 0})
        self.renderer = Renderer("touch", self.store, Path(__file__).resolve().parents[1] / "neon.glsl")
        self.renderer.init(W, H)

    def step(self, count=1):
        for _ in range(count):
            self.now += 1 / 30
            self.renderer.render(self.frames, self.frames / 30)
            self.frames += 1
            assert GL.glGetError() == GL.GL_NO_ERROR
        error = (self.store.state()["render"] or {}).get("error")
        assert not error, error

    def touch(self, x, y, down=True, who="ana", ident=0, hue=.25):
        self.store.touch.message({"who": who, "hue": hue, "points": [{"id": ident, "x": x, "y": y, "down": down}]})

    def pixels(self):
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        return data.raw

    def picture(self):
        return Image.frombytes("RGBA", (W, H), self.pixels()).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")

    def at(self, x, y):
        """The colour at a point of the output picture (y downwards), 0..1."""
        return tuple(value / 255 for value in self.picture().getpixel((int(x * W), int(y * H))))

    def zones(self, *zones):
        self.store.output({"action": "set", "index": 0, "patch": {"testPattern": False, "zones": list(zones)}})

    def close(self):
        self.renderer._decks.liberar()


def near(got, *want, slack=.02):
    assert all(abs(a - b) <= slack for a, b in zip(got, want)), "got %s, wanted %s" % (
        tuple(round(v, 3) for v in got), want)


def untouched_pictures():
    """Never touched, and touched then cleared, draw exactly what a desk without touch draws."""
    for shader in ("user_probe_mouse", "plasma_clasico", "concentric_wobble_mouse", "lluvia_digital"):
        pictures = []
        for case in ("without", "untouched", "cleared"):
            desk = Desk()
            if case == "without":
                desk.store.touch = None
            desk.store.set_shader(shader)
            if case == "cleared":
                desk.touch(.3, .3)
                desk.store.touch.message({"clear": True})
            desk.step(6)
            pictures.append(desk.pixels())
            desk.close()
        assert pictures[0] == pictures[1] == pictures[2], shader
    print("OK pictures without fingers are the ones of before")


def decks_and_layers():
    for case in ("deck", "layer"):
        desk = Desk()
        desk.store.set_shader("user_probe_mouse")
        if case == "layer":
            desk.store.layers({"action": "apply", "layers": [{"id": "top", "name": "Top", "source": "neon", "enabled": True,
                                                          "opacity": 1, "blend": "normal", "mask": None, "params": {}}]})
        desk.step(3)
        near(desk.at(.5, .5), 0, 0, 0)
        desk.touch(.25, .3)
        desk.step(1)
        near(desk.at(.5, .5), .25, .7, 1)
        desk.now += .03
        desk.touch(.65, .8)
        desk.step(4)
        near(desk.at(.5, .5), .65, .2, 1)
        desk.touch(.65, .8, down=False)
        desk.step(8)
        near(desk.at(.5, .5), .65, .2, .5)
        desk.close()
        print("OK iMouse in a %s" % case)


def several_fingers():
    desk = Desk()
    desk.store.set_shader("user_probe_fingers")
    desk.step(1)
    desk.touch(.2, .4)
    desk.touch(.6, .5, who="ben", hue=.75)
    desk.step(1)
    low = desk.at(.25, .5)[2]
    assert .2 < low < .5, low                       # pressure rises, it does not jump
    desk.step(5)
    near(desk.at(.25, .5), .2, .6, 1)
    near(desk.at(.75, .5), 1, .75, .6)
    desk.touch(.2, .4, down=False)
    desk.step(3)
    assert .4 < desk.at(.25, .5)[2] < .9            # and falls smoothly
    desk.step(20)
    near(desk.at(.25, .5), 0, 0, 0)
    near(desk.at(.75, .5), 1, .75, .6)
    desk.now += 1.2                                 # the second phone went silent
    desk.step(20)
    near(desk.at(.75, .5), 0, 0, 0)
    desk.close()
    print("OK iTouch: two phones, pressure, hue and release")


def zones_and_margins():
    desk = Desk()
    desk.store.set_shader("user_probe_mouse")
    half = [[.5, 0], [1, 0], [1, 1], [.5, 1]]
    desk.zones({"mode": "scene", "points": [[0, 0], [.5, 0], [.5, 1], [0, 1]]},
               {"mode": "shader", "shader": "user_probe_mouse", "points": half})
    desk.step(2)
    desk.touch(.25, .3)
    desk.step(3)
    near(desk.at(.25, .5), .25, .7, 1)              # the scene in a zone
    near(desk.at(.75, .5), .25, .7, 1)              # a zone with its own shader: the same place of its own picture
    desk.touch(.25, .3, down=False)
    desk.step(8)
    desk.zones()
    desk.store.output({"action": "set", "index": 0, "patch": {"crop": {"l": .2, "r": .2, "t": 0, "b": 0}}})
    desk.step(1)
    desk.touch(.35, .5)                             # a quarter of the way across what is left of the picture
    desk.step(2)
    near(desk.at(.35, .5), .25, .5, 1)
    desk.close()
    print("OK fingers in zones and inside output margins")


def clear_empties_a_drawing():
    desk = Desk()
    desk.store.set_shader("user_probe_kept")
    desk.step(2)
    near(desk.at(.5, .5), 0, 0, 0)
    desk.touch(.5, .5)
    desk.step(6)
    desk.touch(.5, .5, down=False)
    desk.step(20)
    near(desk.at(.5, .5), 1, 1, 1)
    desk.store.touch.message({"clear": True})
    desk.step(2)
    near(desk.at(.5, .5), 0, 0, 0)
    desk.close()
    print("OK Clear empties the drawing")


def pictures(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for shader in ("light_paint", "splash", "sparkler"):
        desk = Desk()
        desk.store.set_shader(shader)
        desk.step(30)
        desk.picture().save(folder / (shader + "_start.png"))
        for i in range(75):                         # a message about every 1.5 frames, as a phone does
            if i % 3 != 2:
                t = i / 75
                desk.touch(.08 + .84 * t, .3 + .15 * math.sin(t * 12), who="ana", hue=.93)
                desk.touch(.5 + .25 * math.cos(t * 7), .68 + .18 * math.sin(t * 7), who="ben", hue=.45)
            desk.step(1)
        desk.picture().save(folder / (shader + "_drawing.png"))
        desk.touch(.9, .3, down=False, who="ana")
        desk.touch(.7, .7, down=False, who="ben")
        desk.step(60)
        desk.picture().save(folder / (shader + "_after_2s.png"))
        desk.step(660)
        desk.picture().save(folder / (shader + "_ghost.png"))
        desk.close()
        print("OK pictures of", shader)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pictures", type=Path, help="directory for pictures of the touch shaders")
    args = parser.parse_args()
    with TemporaryDirectory() as temp, pbuffer(W, H):
        for ident, source in PROBES.items():
            Path(temp, ident + ".glsl").write_text(source, encoding="utf-8")
        catalog.set_user_dir(temp)
        try:
            untouched_pictures()
            decks_and_layers()
            several_fingers()
            zones_and_margins()
            clear_empties_a_drawing()
            if args.pictures:
                pictures(args.pictures)
        finally:
            catalog.set_user_dir(None)


if __name__ == "__main__":
    main()
