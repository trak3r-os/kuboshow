#!/usr/bin/env python3
"""Check projection zones by sampling the real GLES output on Mesa."""

import ctypes
import math
import random
from operator import sub
from pathlib import Path
from unittest.mock import patch

from glreal import GL, H, W, glReadPixels
import output_gl
from decks import Neon, crear_fbo
from mesa import pbuffer
from projection_zones import validate_zones
from renderer import Renderer, _surface_snapshot
from show import Store
from zone_outline import STYLES

RAMP = """void mainImage(out vec4 c, in vec2 p) {
    c = vec4(p.x / iResolution.x, 0., 0., 1.);
}"""
SOLID = """void mainImage(out vec4 c, in vec2 p) {
    c = vec4(0., 1., 0., 1.);
}"""
FIELD = """//! iChannel0 = contours
void mainImage(out vec4 c, in vec2 p) {
    vec2 uv = p / iResolution.xy;
    float d = contourDistance(uv);
    c = vec4(max(d, 0.0), contourEdge(uv).x, step(d, 0.0), 1.);
}"""
BLACK = (0, 0, 0, 255)


SQUARE = [[.2, .2], [.6, .2], [.6, .7], [.2, .7]]
SHAPES = {
    "rectangle": SQUARE,
    "acute": [[.1, .8], [.9, .62], [.16, .7]],
    "circle": [[.5 + .2 * math.cos(a * math.tau / 16), .5 + .33 * math.sin(a * math.tau / 16)] for a in range(16)],
    "L": [[.2, .15], [.4, .15], [.4, .6], [.8, .6], [.8, .85], [.2, .85]],
    "sliver": [[.1, .1], [.9, .88], [.85, .88]],
}


def star(seed):
    """A random simple polygon: points at increasing angles around a centre."""
    rng = random.Random(seed)
    count = rng.randint(3, 16)
    angles = sorted((i + rng.random() * .8) * math.tau / count for i in range(count))
    radii = [rng.uniform(.03, .38) for _ in angles]
    return [[min(1, max(0, .5 + r * math.cos(a) * .9)), min(1, max(0, .5 + r * math.sin(a)))]
            for a, r in zip(angles, radii)]


def check_frames(store, renderer, pixel):
    frames = [20]

    def draw(zones, position=2.0, **output):
        store.output({"action": "set", "index": 0, "patch": {"testPattern": False, **output, "zones": zones}})
        store.transport({"action": "seek", "position": position})
        renderer.render(frames[0], frames[0] * .04)
        frames[0] += 1
        assert GL.glGetError() == GL.GL_NO_ERROR
        assert not GL.glIsEnabled(GL.GL_BLEND)
        assert int(GL.glGetIntegerv(GL.GL_BLEND_EQUATION_RGB)) == GL.GL_FUNC_ADD

    def grab():
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        return data.raw

    def differ(a, b):
        return 0 if a == b else max(map(abs, map(sub, a, b)))

    white = {"color": "#ffffff", "outline": {"style": "solid", "width": 3}}

    def framed(points=SQUARE, mode="mask", zone=None, **frame):
        return {"mode": mode, "points": points, **(zone or {}), "frame": {**white, **frame}}

    draw([framed()])                                        # over its own mask
    assert pixel(.2, .45)[0] == 255 and pixel(.4, .45) == BLACK
    draw([framed(), {"mode": "mask", "points": [[.1, .3], [.3, .3], [.3, .6], [.1, .6]]}])
    assert pixel(.2, .45)[0] == 255                         # over every mask
    out = 20 / W
    draw([framed(offset=20)])
    assert pixel(.2 - out, .45)[0] == 255 and pixel(.2, .45) == BLACK and pixel(.2 + out, .45) == BLACK
    draw([framed(offset=-20)])
    assert pixel(.2 + out, .45)[0] == 255 and pixel(.2, .45) == BLACK and pixel(.2 - out, .45) == BLACK
    draw([framed(level=.5)])
    assert 126 <= pixel(.2, .45)[0] <= 129
    draw([framed(color="#ff8000")])
    assert pixel(.2, .45) == (255, 128, 0, 255)
    draw([framed(zone={"enabled": False})])
    assert pixel(.2, .45) == BLACK
    draw([framed(mode="color", zone={"color": "#000000", "level": 0})])
    assert pixel(.2, .45)[0] == 255                         # independent of the zone's brightness
    store.update({"blackout": True})
    draw([framed()])
    assert pixel(.2, .45) == BLACK
    store.update({"blackout": False})
    draw([framed()], enabled=False)
    assert pixel(.2, .45) == BLACK
    draw([framed()], enabled=True, testPattern=True)
    with_card = grab()
    draw([{"mode": "mask", "points": SQUARE}], testPattern=True)
    assert with_card == grab()
    for pattern in ("black", "gray", "rgb"):
        draw([framed(offset=30)], calibrationPattern=pattern)
        assert pixel(.2 - 30 / W, .45) == BLACK
    draw([framed()], calibrationPattern="off")

    # A halo only adds light: it does not put a dark ring on a neighbour's picture.
    beside = .6 + 8 / W
    neighbour = {"mode": "color", "color": "#c0c0c0", "points": [[beside, .2], [.9, .2], [.9, .7], [beside, .7]]}
    halo = {"style": "solid", "width": 2, "halo": 30, "glow": .4}
    for zones in ([framed(outline=halo), neighbour],
                  [neighbour, {"mode": "outline", "points": SQUARE, "outline": halo}]):
        draw(zones)
        assert pixel(.6 + 12 / W, .45) == (192, 192, 192, 255)
        assert 0 < pixel(.6 - 8 / W, .45)[0] < 120
    # A later fill zone still covers an outline zone, and a mask cuts it.
    draw([{"mode": "outline", "points": SQUARE},
          {"mode": "color", "color": "#000000", "points": [[.1, .3], [.3, .3], [.3, .6], [.1, .6]]},
          {"mode": "mask", "points": [[.5, .3], [.7, .3], [.7, .6], [.5, .6]]}])
    assert pixel(.2, .45) == BLACK and pixel(.6, .45) == BLACK and pixel(.4, .201)[0] == 255

    # Times: the line draws itself from vertex 1 (top left, clockwise), stays, and is wiped from vertex 1.
    times = [{"start": 1, "end": 7, "drawIn": 2, "drawOut": 2}]
    top, right, bottom, left = (.4, .2), (.6, .45), (.4, .7), (.2, .45)

    def lit(speed=0, position=0.0):
        draw([framed(outline={"style": "solid", "speed": speed}, times=times)], position)
        return [pixel(x, y - (1 / H if y == .7 else 0))[0] >= 250 for x, y in (top, right, bottom, left)]

    assert lit(position=.5) == lit(position=7.5) == [False] * 4
    assert lit(position=2) == [True, True, False, False]       # half drawn
    assert lit(position=4) == [True] * 4
    assert lit(position=6) == [False, False, True, True]       # half erased
    assert lit(speed=-.2, position=2) == [False, False, True, True]     # runs the other way round
    assert lit(speed=-.2, position=6) == [True, True, False, False]
    assert lit(position=1) == [False] * 4
    draw([framed(offset=20, times=times)], 2)              # the rounded corner at vertex 1 is in one piece
    for degrees in range(5, 90, 5):
        angle = math.radians(degrees)
        assert pixel(.2 - 20 * math.cos(angle) / W, .2 - 20 * math.sin(angle) / H)[0] >= 250, degrees
    for style in ("solid", "chase", "dashes"):              # tail 0, head 1 is no reveal at all
        outline = {"style": style, "width": 6, "halo": 20}
        draw([framed(outline=outline, times=[{"start": 0, "end": 8}])], 4)
        revealed = grab()
        draw([framed(outline=outline, times=[{"start": 0, "end": 8, "drawIn": 1, "drawOut": 1}])], 4)
        assert grab() == revealed
    # The moving end glows: just behind it the line is brighter than further back.
    draw([framed(color="#804000", times=times)], 2)
    assert pixel(.6, .3)[1] == 64 and pixel(.6, .68)[1] > 100

    # Transitions learn where the projector is lit: frames count, past the contour too.
    snapshot = store.snapshot
    with patch.object(store, "snapshot", lambda: _surface_snapshot(snapshot())):
        draw([framed(offset=30, outline={"style": "solid", "width": 4}, times=times, zone={"level": 0})], 1)
        assert pixel(.2 - 30 / W, .45) == (255, 255, 255, 255) and pixel(.2 - 40 / W, .45) == BLACK
        assert pixel(.2, .45) == BLACK
        draw([framed(times=times)], 0)
        assert pixel(.2, .45) == BLACK


def check_paths(store, renderer):
    """The band and the full output program against a whole-output render of the same stroke."""
    worst = {"band": [0, ""], "full": [0, ""]}
    frames = [1000]

    def grab(zones, path, position):
        with patch.object(output_gl, "STROKE_PATH", path):
            store.transport({"action": "seek", "position": position})
            renderer.render(frames[0], frames[0] * .04)
        frames[0] += 1
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        return data.raw

    def compare(label, zones, position=2.3, paths=("band", "full"), must_light=True):
        store.output({"action": "set", "index": 0, "patch": {"testPattern": False, "zones": validate_zones(zones)}})
        with patch.object(output_gl.OutputPass, "_box", lambda self, *_: (0, 0, self._width, self._height)):
            box = grab(zones, "box", position)
        assert not must_light or any(box[0::4]) or any(box[1::4]) or any(box[2::4]), "nothing drawn: " + label
        for path in paths:
            image = grab(zones, path, position)
            if image != box:
                value = max(map(abs, map(sub, image, box)))
                if value > worst[path][0]:
                    worst[path] = [value, label]
        assert GL.glGetError() == GL.GL_NO_ERROR, label

    times = [{"start": 0, "end": 8, "drawIn": 4, "drawOut": 4}]
    for name, points in SHAPES.items():
        for number, style in enumerate(STYLES):
            outline = {"style": style, "width": 4, "halo": 14, "speed": .3, "phase": .2, "count": 3}
            offset = (0, 24, -24)[number % 3]
            compare(f"{name} {style} outline", [{"mode": "outline", "color": "#ff8020", "points": points,
                                                "outline": outline}])
            compare(f"{name} {style} frame", [{"mode": "mask", "points": points, "frame": {
                "color": "#20c0ff", "offset": offset, "outline": outline, "times": times}}], 2.3 + number % 2 * 3,
                must_light=offset >= 0)     # an inward line can vanish in a thin shape, a pen may not have started
    for name, points in SHAPES.items():
        for offset in (-64, 64):
            compare(f"{name} wide {offset}", [{"mode": "mask", "points": points, "frame": {
                "offset": offset, "outline": {"style": "lightning", "width": 36, "halo": 100}}}], must_light=offset > 0)
    rng = random.Random(7)
    for seed in range(60):
        style = rng.choice(STYLES)
        outline = {"style": style, "width": rng.uniform(.5, 12), "halo": rng.choice((0, rng.uniform(1, 60))),
                   "glow": 1, "speed": rng.uniform(-1, 1), "count": rng.randint(1, 4)}
        compare(f"star {seed} {style}", [{"mode": "mask", "points": star(seed), "frame": {
            "offset": rng.choice((0, rng.uniform(-64, 64))), "outline": outline}}], paths=("band",), must_light=False)
    compare("outline act", [{"mode": "outline", "points": SQUARE, "color": "#ff0000",
                             "outline": {"style": "chase", "halo": 10}, "acts": [
                                 {"start": 0, "end": 4, "content": "outline", "color": "#00ff00", "fadeIn": 4,
                                  "outline": {"style": "dashes", "halo": 30, "width": 8}}]}])
    store.output({"action": "set", "index": 0, "patch": {"blend": {"l": .3, "r": .2, "t": .1, "b": 0}, "gamma": 1.6,
                  "blackLevel": {"r": .1, "g": .05, "b": 0}, "brightness": .8,
                  "crop": {"l": .05, "r": .1, "t": .02, "b": .08}}})
    compare("calibrated", [{"mode": "outline", "color": "#ff8020", "points": SHAPES["L"], "level": .6,
                            "outline": {"style": "solid", "width": 8, "halo": 30}},
                           {"mode": "mask", "points": SQUARE, "frame": {"color": "#40ff90", "level": .7}}])
    print(f"Largest difference from the whole-output render, out of 255: band {worst['band'][0]} {worst['band'][1]}, "
          f"full program {worst['full'][0]} {worst['full'][1]}")
    assert worst["band"][0] <= 1 and worst["full"][0] <= 1, worst


def check_plain(store, renderer):
    """The light variant for zones without acts, soft edges or charts draws the same picture as the complete one."""
    def grab():
        renderer.render(2900, 116)
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        assert GL.glGetError() == GL.GL_NO_ERROR
        return data.raw, renderer._projections[0].output._program

    looks = [{"mode": "scene"}, {"mode": "scene", "source": {"x": .2, "y": .1, "w": .5, "h": .6}},
             {"mode": "gradient", "color": "#ff2080", "color2": "#103050", "level": .7}, {"mode": "color"},
             {"mode": "pulse", "period": 3}, {"mode": "shader", "shader": "solid_green"}, {"mode": "mask"},
             {"mode": "outline", "outline": {"style": "chase", "halo": 12}},
             {"mode": "gradient", "morph": {"motion": "spin", "speed": .2}}]
    frame = {"color": "#40ff90", "outline": {"width": 3, "halo": 8}}
    output = {"testPattern": False, "calibrationPattern": "off", "gamma": 1.4, "brightness": .9,
              "blend": {"l": .2, "r": .1, "t": 0, "b": .1}, "blackLevel": {"r": .05, "g": 0, "b": .1}}
    store.transport({"action": "seek", "position": 1.3})
    worst = 0
    for name, points in SHAPES.items():
        for look in looks:
            wall = {"mode": "scene", "points": [[0, 0], [1, 0], [1, 1], [0, 1]], "level": .5}
            store.output({"action": "set", "index": 0,
                          "patch": {**output, "zones": [wall, {**look, "points": points, "frame": frame}]}})
            plain, light = grab()
            with patch.object(output_gl, "_is_plain", return_value=False):
                complete, whole = grab()
            assert light != whole, "the light variant was not used"
            # Triangles may decide otherwise about a pixel whose centre is on a slanted edge.
            off = sum(plain[i:i + 3] != complete[i:i + 3] and max(map(abs, map(sub, plain[i:i + 3], complete[i:i + 3]))) > 1
                      for i in range(0, len(plain), 4)) if plain != complete else 0
            assert off <= 4, (name, look, off)
            worst = max(worst, off)
    print(f"Light variant: at most {worst} pixels of {W * H} differ from the complete one")
    # An act anywhere in the show needs the complete one from the start, not when it begins.
    act = {"start": 5, "end": 6, "content": "outline"}
    store.output({"action": "set", "index": 0, "patch": {"zones": [{"mode": "color", "points": SQUARE, "acts": [act]}]}})
    assert grab()[1] == whole


def check_pictures(store, renderer):
    """Pictures laid over a zone in their own pass look as in the complete variant, and touch nothing else."""
    def grab():
        renderer.render(2950, 118)
        data = ctypes.create_string_buffer(W * H * 4)
        glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
        assert GL.glGetError() == GL.GL_NO_ERROR
        return data.raw, renderer._projections[0].output._program

    shapes = {**SHAPES, "leaning": [[.15, .1], [.8, .25], [.9, .9], [.05, .7]]}
    looks = [{"mode": "scene"}, {"mode": "gradient", "color": "#ff2080", "color2": "#103050", "level": .7},
             {"mode": "shader", "shader": "solid_green"}, {"mode": "color", "morph": {"motion": "spin", "speed": .2}}]
    acts = [{}, {"fit": "cover", "fadeIn": 2}, {"motion": [{"t": 0, "x": .3, "y": .7, "scale": .5, "rotation": 30, "opacity": .6}]},
            {"motion": [{"t": 0, "x": 1.1, "y": -.1, "scale": 2.5, "rotation": -100}]},
            {"motion": [{"t": 0, "x": 2.5, "y": .5}]}]
    store.transport({"action": "seek", "position": 1.3})
    worst = lit = 0
    for name, points in shapes.items():
        for number, look in enumerate(looks):
            for order, act in enumerate(acts):
                wall = {"mode": "scene", "points": [[0, 0], [1, 0], [1, 1], [0, 1]], "level": .5}
                over = {"mode": "color", "color": "#2040ff", "points": [[.45, .45], [.55, .45], [.55, .55], [.45, .55]]}
                picture = {"start": 0, "end": 9, "content": "image", "media": "christmas_sleigh", **act}
                zone = {**look, "points": points, "frame": {"color": "#40ff90", "outline": {"width": 3}}}
                patched = {"testPattern": False, "calibrationPattern": "off", "gamma": 1, "brightness": .9,
                           "blackLevel": {"r": 0, "g": 0, "b": 0}, "blend": {"l": .2, "r": .1, "t": 0, "b": .1},
                           "crop": {"l": .04, "r": 0, "t": 0, "b": .06}}
                store.output({"action": "set", "index": 0, "patch": {**patched, "zones": [wall, {**zone, "acts": [picture]}, over]}})
                apart, light = grab()
                with patch.object(output_gl, "_is_plain", return_value=False):
                    complete, whole = grab()
                assert light != whole, "the light variant was not used"
                off = sum(max(map(abs, map(sub, apart[i:i + 3], complete[i:i + 3]))) > 2
                          for i in range(0, len(apart), 4) if apart[i:i + 3] != complete[i:i + 3])
                assert off <= 4, (name, look, act, off)
                worst = max(worst, off)
                store.output({"action": "set", "index": 0, "patch": {"zones": [wall, zone, over]}})
                lit += grab()[0] != apart
    assert lit > 60, f"only {lit} of the pictures were seen"
    print(f"Pictures over zones: at most {worst} pixels of {W * H} differ from the complete variant ({lit} seen)")


def check_morph(store, renderer, pixel):
    """Morphing contours clip, mask and light their new shape, and shaders see it through the contour field."""
    frames = [3000]

    def draw(zones, position, **output):
        store.output({"action": "set", "index": 0, "patch": {"testPattern": False, **output, "zones": zones}})
        store.transport({"action": "seek", "position": position})
        for _ in range(2):                                  # the contour field is fine again once nothing moves
            renderer.render(frames[0], frames[0] * .04)
            frames[0] += 1
        assert GL.glGetError() == GL.GL_NO_ERROR
        assert not store.state()["render"].get("error"), store.state()["render"]

    diamond = {"name": "Diamond", "points": [[.5, 0], [1, .5], [.5, 1], [0, .5]]}
    tour = {"shapes": [diamond], "period": 4, "hold": .9}
    zone = {"mode": "color", "color": "#ffffff", "points": SQUARE, "morph": tour}
    corner, middle, below = (.22, .22), (.4, .45), (.4, .69)
    draw([zone], 0)
    assert all(pixel(*at)[0] == 255 for at in (corner, middle, below))
    draw([zone], 2.5)
    assert pixel(*corner) == BLACK and pixel(*middle)[0] == pixel(*below)[0] == 255
    draw([zone], 2.5, calibrationPattern="gray")            # charts show the real outline
    assert pixel(*corner)[0] > 0
    draw([{**zone, "color": "#ff0000", "morph": {**tour, "shapes": []}}, {**zone, "mode": "mask"}], 2.5,
         calibrationPattern="off")
    assert pixel(*corner)[0] == 255 and pixel(*middle) == BLACK
    draw([{**zone, "mode": "outline", "outline": {"width": 3}}], 2.5)
    assert pixel(.3, .325)[0] == 255 and pixel(.2, .3) == BLACK and pixel(*middle) == BLACK
    draw([{**zone, "mode": "mask", "frame": {"color": "#ffffff", "outline": {"width": 3}}}], 2.5)
    assert pixel(.3, .325)[0] == 255 and pixel(.2, .3) == BLACK
    # The content does not move with the contour, and is mirrored where the contour leaves its box.
    ramp = {"mode": "scene", "points": SQUARE}
    draw([ramp], 0)
    before = pixel(*middle)
    draw([{**ramp, "morph": {"motion": "spin", "speed": .125}}], 1)
    assert pixel(*middle) == before
    assert pixel(*corner) == BLACK and pixel(.4, .15)[0] > 0
    for motion in ("breathe", "wave", "jelly", "spin", "swing", "shiver"):
        for step in range(12):
            draw([{**zone, "morph": {**tour, "hold": 0, "motion": motion, "amount": 1, "speed": 1.3}}], step * .37)

    # Red = distance, green = place along the contour, as the shader of a wall sees them.
    wall = {"mode": "shader", "shader": "field", "points": [[0, 0], [1, 0], [1, 1], [0, 1]]}
    hole = {"mode": "color", "color": "#000000", "points": SQUARE, "level": 0, "enabled": True}
    draw([hole, wall], 0)
    aspect = W / H
    for at, distance in (((.1, .45), .1 * aspect), ((.8, .45), .2 * aspect), ((.4, .1), .1), ((.4, .9), .2)):
        assert abs(pixel(*at)[0] / 255 - distance) < .01, (at, pixel(*at), distance)
    assert pixel(*middle)[0] == 0 and pixel(*middle)[2] == 255
    assert pixel(.21, .19)[1] < 10 and 110 < pixel(.61, .69)[1] < 145     # clockwise from the first corner
    draw([{**hole, "morph": tour}, wall], 2.5)
    assert pixel(*corner)[0] > 5 and pixel(*corner)[2] == 0
    draw([{**wall, "points": SQUARE}], 0)                   # on its own: the outline from the inside
    assert abs(pixel(.21, .45)[0] / 255 - .01 * aspect / .5) < .015 and pixel(*middle)[2] == 0


def check_trails(store, renderer, pixel):
    """A trail effect sends strokes through the output program, still adding light."""
    store.output({"action": "set", "index": 0, "patch": {
        "blend": {"l": 0, "r": 0, "t": 0, "b": 0}, "gamma": 1, "brightness": 1, "blackLevel": {"r": 0, "g": 0, "b": 0},
        "crop": {"l": 0, "r": 0, "t": 0, "b": 0}, "zones": [
            {"mode": "color", "color": "#404040", "points": SQUARE},
            {"mode": "outline", "points": SQUARE, "outline": {"width": 2, "halo": 30, "glow": .1},
             "frame": {"color": "#ff0000", "offset": 40, "outline": {"width": 3}}}]}})
    store.update({"feedback": .5})
    for frame in range(6):
        renderer.render(2000 + frame, 80 + frame * .04)
        assert GL.glGetError() == GL.GL_NO_ERROR and not GL.glIsEnabled(GL.GL_BLEND)
    assert pixel(.2 + 6 / W, .45)[:3] == (64, 64, 64)
    assert pixel(.2 - 40 / W, .45)[0] >= 250 and pixel(.2, .45)[0] >= 250
    store.update({"feedback": 0, "grain": .4})      # other effects do not reach a line: the band program stays
    renderer.render(2010, 81)
    assert pixel(.2 - 40 / W, .45) == (255, 0, 0, 255)
    store.update({"grain": 0})


def main():
    store = Store()
    store.configure({"duration": 8, "base": {"deckA": "neon", "mix": 0, "text": ""},
                     "outputs": [{"zones": [
                        {"mode": "mask", "points": [[.2, .62], [.3, .62], [.26, .72], [.3, .82], [.2, .82]]},
                        {"mode": "color", "color": "#ff8000", "points": [[.1, .4], [.9, .4], [.9, .9], [.1, .9]],
                         "keys": [{"t": 0, "value": 1}, {"t": 4, "value": 0}]},
                        {"mode": "pulse", "color": "#0000ff", "period": 4,
                         "points": [[.1, .4], [.5, .1], [.9, .4]]},
                        {"mode": "shader", "shader": "solid_green", "points": [[.1, .92], [.3, .92], [.3, .99], [.1, .99]]},
                        {"mode": "scene", "points": [[.62, .56], [.85, .56], [.85, .84], [.62, .84]],
                         "source": {"x": .5, "y": 0, "w": .5, "h": 1}},
                     ]}]})
    sources = {"solid_green": SOLID, "field": FIELD}
    with pbuffer(W, H), patch.object(Neon, "_cargar", side_effect=lambda ident: sources.get(ident, RAMP)), \
            patch("contour_field.uses_contours", lambda ident: ident == "field"):
        renderer = Renderer("zones", store, Path("neon.glsl"))
        gl = renderer._ensure_gl()
        fbo, _ = crear_fbo(gl, W, H)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        renderer.init(W, H)

        def pixel(x, y):
            sample = ctypes.create_string_buffer(4)
            glReadPixels(int(x * W), H - 1 - int(y * H), 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, sample)
            return tuple(sample.raw)

        store.transport({"action": "seek", "position": 2})
        renderer.render(0, 0)
        assert pixel(.5, .23) == (0, 0, 255, 255)
        assert pixel(.18, .23) == BLACK
        assert all(abs(a - b) <= 1 for a, b in zip(pixel(.47, .56), (128, 64, 0, 255)))
        assert pixel(.23, .72) == BLACK
        assert pixel(.28, .72)[0] >= 127
        assert abs(pixel(.735, .7)[0] - 191) <= 2
        assert pixel(.2, .95) == (0, 255, 0, 255) and pixel(.2, .91) == BLACK

        store.output({"action": "set", "index": 0, "patch": {"testPattern": True}})
        renderer.render(1, .04)
        assert pixel(.23, .72) == BLACK
        assert pixel(.18, .23) == BLACK
        store.update({"blackout": True})
        renderer.render(2, .08)
        assert pixel(.5, .23) == BLACK
        assert pixel(.47, .56) == BLACK
        assert pixel(.2, .95) == BLACK

        store.update({"blackout": False, "grain": .3})
        renderer.render(3, .12)
        assert pixel(.23, .72) == BLACK
        store.update({"grain": 0})
        square = [[.2, .2], [.6, .2], [.6, .7], [.2, .7]]

        def show(outline, frame, color="#ffffff"):
            store.output({"action": "set", "index": 0, "patch": {"testPattern": False, "zones": [
                {"mode": "outline", "color": color, "points": square, "outline": outline}]}})
            renderer.render(frame, frame * .04)

        # Half-pixel strokes on a pixel boundary should illuminate both adjacent samples.
        show({"width": .5}, 4)
        assert 120 <= pixel(.2, .45)[0] <= 135
        assert 120 <= pixel(.2 - 1 / W, .45)[0] <= 135
        # Feather fades inward in projector pixels. A mask always stays fully black.
        for feather in (0, 10, 0):
            store.output({"action": "set", "index": 0, "patch": {"zones": [
                {"mode": "color", "points": square, "feather": feather},
                {"mode": "mask", "points": [[.3,.3],[.4,.3],[.4,.5],[.3,.5]], "feather": 10}]}})
            renderer.render(4, .16)
            assert pixel(.2 - 1 / W, .45) == BLACK and pixel(.3, .4) == BLACK
            assert pixel(.25, .45)[0] == 255
            if not feather:
                assert pixel(.2, .45)[0] == 255
            else:
                assert pixel(.2, .45)[0] <= 3
                assert 130 < pixel(.2 + 5 / W, .45)[0] < 160

        show({"halo": 20, "glow": .5}, 4)
        assert pixel(.2, .45)[0] >= 250 and pixel(.6, .45)[0] >= 250
        assert 0 < pixel(.2 - 10 / W, .45)[0] < 250 and pixel(.2 - 60 / W, .45) == BLACK
        assert pixel(.4, .45) == BLACK
        # Chase: the comet sits just behind phase .5 (the lower right corner); the far side is dimmed to 12%.
        show({"style": "chase", "speed": 0, "phase": .5, "length": .3}, 5)
        assert pixel(.6, .579)[0] >= 150 and 20 <= pixel(.24, .2)[0] <= 40
        # Draw: phase .2 = the pen is 40% round the contour, so the start is drawn and the far side is not yet.
        show({"style": "draw", "speed": 0, "phase": .2}, 6)
        assert pixel(.3, .2)[0] >= 250 and pixel(.2, .6) == BLACK
        # Contour loop: no erase. Pen 60% round at phase .3 (hold .5), whole figure lit while holding at phase .8.
        show({"style": "trace", "speed": 0, "phase": .3, "hold": .5}, 6)
        assert pixel(.6, .45)[0] >= 250 and pixel(.2, .45) == BLACK
        show({"style": "trace", "speed": 0, "phase": .8, "hold": .5}, 6)
        assert pixel(.3, .2)[0] >= 250 and pixel(.2, .45)[0] >= 250
        # Draw and erase with hold .5: drawing ends at .25, hold to .75, then the start is wiped first.
        show({"style": "draw", "speed": 0, "phase": .5, "hold": .5}, 6)
        assert pixel(.3, .2)[0] >= 250 and pixel(.2, .45)[0] >= 250
        show({"style": "draw", "speed": 0, "phase": .8, "hold": .5}, 6)
        assert pixel(.3, .2) == BLACK and pixel(.2, .45)[0] >= 250
        for style in ("dashes", "lightning", "echo", "sparkle", "rainbow"):
            show({"style": style, "phase": .3}, 7, "#ff8000")
            assert GL.glGetError() == GL.GL_NO_ERROR, style

        # Switching an existing polygon from a fill to an outline must update its arc uniforms.
        store.output({"action": "set", "index": 0, "patch": {"zones": [
            {"mode": "color", "color": "#000000", "points": square}]}})
        renderer.render(8, .32)
        show({"style": "chase", "speed": 0, "phase": .16, "length": .12}, 9)
        assert pixel(.4, .201)[0] > 160
        assert GL.glGetError() == GL.GL_NO_ERROR

        # A scheduled outline can animate a fill zone and project only its halo outside the zone.
        store.output({"action": "set", "index": 0, "patch": {"zones": [
            {"mode": "color", "color": "#000000", "points": square, "acts": [
                {"start": 1, "end": 4, "content": "outline", "color": "#00dfff",
                 "outline": {"style": "chase", "phase": .16, "speed": .5, "length": .12, "halo": 20}},
            ]}]}})
        store.transport({"action": "seek", "position": 1})
        renderer.render(10, .40)
        assert pixel(.4, .201)[2] >= 200
        assert pixel(.4, .2 - 10 / H)[2] > 60
        assert pixel(.4, .45) == BLACK
        store.transport({"action": "seek", "position": 1.5})
        renderer.render(11, .44)
        assert 15 < pixel(.4, .201)[2] < 45
        store.transport({"action": "seek", "position": 4})
        renderer.render(12, .48)
        assert pixel(.4, .201) == BLACK and pixel(.4, .2 - 10 / H) == BLACK

        store.output({"action": "set", "index": 0, "patch": {"zones": [], "testPattern": False}})
        renderer.render(13, .52)
        assert abs(pixel(.25, .23)[0] - 64) <= 2
        assert GL.glGetError() == GL.GL_NO_ERROR

        check_frames(store, renderer, pixel)
        check_morph(store, renderer, pixel)
        check_paths(store, renderer)
        check_plain(store, renderer)
        check_pictures(store, renderer)
        check_trails(store, renderer, pixel)
        renderer._output.release()
        assert GL.glGetError() == GL.GL_NO_ERROR
    print("OK polygon clipping, light variant, masks, scene region, per-zone shader, brightness, pulse, outline styles, grid, "
          "morphs, contour field, blackout and frames.")


if __name__ == "__main__":
    main()
