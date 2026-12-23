#!/usr/bin/env python3
"""Check scene transitions and freeze output by reading back real GLES frames on Mesa.

Every style must show the outgoing picture at progress 0 and the incoming one at progress 1, on a
plain output and on a zone-mapped one (where masked and unmapped areas must stay dark)."""

import ctypes
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from unittest.mock import patch

import numpy as np

from glreal import GL, H, W, glReadPixels
from decks import Neon, crear_fbo
from mesa import pbuffer
from renderer import Renderer
from scenes import TRANSITIONS
from show import Store

SHADERS = {
    "old": "void mainImage(out vec4 c,in vec2 p){c=vec4(1., p.y/iResolution.y, p.x/iResolution.x*.5, 1.);}",
    "new": "void mainImage(out vec4 c,in vec2 p){c=vec4(0., p.x/iResolution.x, 1.-p.y/iResolution.y*.5, 1.);}",
    "green": "void mainImage(out vec4 c,in vec2 p){c=vec4(0., 1., 0., 1.);}",
}
ZONED = [{"zones": [{"mode": "scene", "points": [[.1, .1], [.9, .1], [.9, .9], [.1, .9]]},
                    {"mode": "mask", "points": [[.4, .4], [.6, .4], [.6, .6], [.4, .6]]}]}]
# Corners pulled inwards with a deformation mesh on top: a border of the projector stays unlit.
CORNERS = [{"corners": [[.2, .2], [-.2, .2], [-.2, -.2], [.2, -.2]],
            "warp": {"cols": 3, "rows": 3, "points": [[.01, .01]] * 9}}]


def dark_border(frame):
    return np.concatenate([frame[:int(.1 * H)].ravel(), frame[:, :int(.1 * W)].ravel()])


def dark_area(frame):
    """Pixels that no zone lights: the margin around the scene zone and the mask in the middle."""
    return np.concatenate([frame[:int(.08 * H)].ravel(), frame[:, :int(.08 * W)].ravel(),
                           frame[int(.45 * H):int(.55 * H), int(.45 * W):int(.55 * W)].ravel()])


@contextmanager
def desk(outputs=None):
    clock = [0.0]
    store = Store(clock=lambda: clock[0])
    if outputs:
        store.configure({"outputs": outputs})
    store.update({"deckA": "neon", "mix": 0, "text": ""})
    with pbuffer(W, H), patch.object(Neon, "_cargar", lambda _, ident: SHADERS[ident]):
        renderer = Renderer("transitions", store, Path("neon.glsl"))
        fbo = crear_fbo(renderer._ensure_gl(), W, H)[0]
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        renderer.init(W, H)
        frames = [0]

        def read():
            data = ctypes.create_string_buffer(W * H * 4)
            glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
            assert GL.glGetError() == 0
            assert GL.glGetIntegerv(GL.GL_FRAMEBUFFER_BINDING) == fbo
            pixels = np.frombuffer(data, np.uint8).reshape(H, W, 4)
            return pixels[::-1, :, :3].astype(int)       # top row first

        def shot(at=None):
            if at is not None:
                clock[0] = at
            renderer.render(frames[0], clock[0])
            frames[0] += 1
            return read()

        shot.read = read
        yield store, clock, shot, renderer


def same(a, b, what, tolerance=1):
    worst = np.abs(a - b).max()
    assert worst <= tolerance, "%s: max difference %d" % (what, worst)


def differs(a, b, what):
    assert np.abs(a - b).max() > 16, "%s: the pictures should differ" % what


def save_scenes(store):
    for name in ("old", "new"):
        for style in TRANSITIONS:
            store.set_shader(name)
            store.scene({"action": "save", "name": name + "-" + style, "fade": 1, "transition": style})


def released(renderer):
    return all(p.fade is None or (p.fade._tex_prev is None and p.fade._tex_surface is None)
               for p in renderer._projections)


def check_styles(outputs, label, unlit=None):
    with desk(outputs) as (store, clock, shot, renderer):
        save_scenes(store)
        for number, style in enumerate(TRANSITIONS):
            t = 10.0 * (number + 1)
            store.scene({"action": "launch", "name": "old-" + style})
            shot(t)
            old = shot(t + 2)
            store.scene({"action": "launch", "name": "new-" + style})
            same(shot(t + 2), old, "%s %s at progress 0" % (label, style))
            for progress in (.1, .25, .5, .75, .9):
                frame = shot(t + 2 + progress)
                if unlit:
                    assert unlit(frame).max() <= 1, "%s %s at %s lights an unmapped area" % (label, style, progress)
                if progress == .5:
                    middle = frame
            # The shader at its exact ends, over an unrelated background.
            fade = renderer._projections[0].fade
            gl = renderer._gl
            gl.glClearColor(1, 0, 1, 1)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT)
            background = shot.read()
            fade.transition(style, 1.0)
            same(shot.read(), background, "%s %s shader at 1" % (label, style), 0)
            fade.transition(style, 0.0)
            same(shot.read(), old, "%s %s shader at 0" % (label, style), 0)
            gl.glClearColor(0, 0, 0, 1)
            almost = shot(t + 2.999999)
            new = shot(t + 4)
            differs(old, new, label)
            same(almost, new, "%s %s at progress 1" % (label, style), 2)
            differs(middle, old, "%s %s half way" % (label, style))
            differs(middle, new, "%s %s half way" % (label, style))
            assert released(renderer), "textures kept after the fade"
        print("OK %s: %d styles go from the outgoing picture to the incoming one" % (label, len(TRANSITIONS)))


def check_interrupted_and_blackout():
    with desk() as (store, clock, shot, renderer):
        save_scenes(store)
        store.set_shader("green")
        store.scene({"action": "save", "name": "green", "fade": 1, "transition": "iris"})
        for number, style in enumerate(TRANSITIONS):
            t = 10.0 * (number + 1)
            store.scene({"action": "launch", "name": "old-" + style})
            shot(t)
            shot(t + 2)
            store.scene({"action": "launch", "name": "new-" + style})
            shot(t + 2)
            mixed = shot(t + 2.4)
            store.scene({"action": "launch", "name": "green"})
            same(shot(t + 2.4), mixed, "%s interrupted by another launch" % style)
            store.update({"blackout": True})
            assert shot(t + 2.6).max() == 0, "%s: blackout must win" % style
            store.update({"blackout": False})
            shot(t + 2.8)
            same(shot(t + 5), np.array([0, 255, 0]), "%s ends on the last launch" % style)
        print("OK a launch during a transition starts from the screen; blackout wins")


def check_two_projectors():
    """A wipe runs once across both projectors, and freeze holds each one's own picture."""
    clock = [0.0]
    store = Store(clock=lambda: clock[0])
    store.configure({"outputs": [{"region": {"x": 0, "y": 0, "w": .5, "h": 1}},
                                 {"region": {"x": .5, "y": 0, "w": .5, "h": 1}}]})
    store.update({"deckA": "neon", "mix": 0, "text": ""})
    with pbuffer(W, H), patch.object(Neon, "_cargar", lambda _, ident: SHADERS[ident]):
        renderer = Renderer("dual transitions", store, Path("neon.glsl"))
        gl = renderer._ensure_gl()
        fbos = [crear_fbo(gl, W, H)[0] for _ in range(2)]
        renderer.init(W, H, [(i, partial(gl.glBindFramebuffer, gl.GL_FRAMEBUFFER, fbo))
                             for i, fbo in enumerate(fbos)])

        def shot(at):
            clock[0] = at
            renderer.render(0, at)
            frames = []
            for fbo in fbos:
                data = ctypes.create_string_buffer(W * H * 4)
                GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
                glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, data)
                assert GL.glGetError() == 0
                frames.append(np.frombuffer(data, np.uint8).reshape(H, W, 4)[:, :, :3].astype(int))
            return frames

        store.set_shader("old")
        store.scene({"action": "save", "name": "old"})
        store.set_shader("new")
        store.scene({"action": "save", "name": "new", "fade": 1, "transition": "wipe-right"})
        store.scene({"action": "launch", "name": "old"})
        old = shot(1)
        store.scene({"action": "launch", "name": "new"})
        shot(1)
        quarter = shot(1.25)
        differs(quarter[0], old[0], "left projector a quarter in")
        same(quarter[1], old[1], "right projector still waiting a quarter in")
        new = shot(3)
        later = (shot(3), store.update({"freeze": True}), shot(3.1))[2]
        store.set_shader("green")
        held = shot(3.2)
        for index in range(2):
            same(later[index], new[index], "projector %d before freeze" % index)
            same(held[index], new[index], "projector %d held" % index)
        store.update({"freeze": False})
        for frame in shot(3.3):
            same(frame, np.array([0, 255, 0]), "live again")
    print("OK two projectors: one sweep across both, each holds its own picture")


def check_freeze(outputs, label):
    with desk(outputs) as (store, clock, shot, renderer):
        save_scenes(store)
        store.set_shader("old")
        old = shot(1)
        store.update({"freeze": True})
        same(shot(1.1), old, "%s freeze holds the picture" % label)
        store.set_shader("new")
        store.update({"level": .2, "grain": .5})
        same(shot(1.2), old, "%s edits are not shown while frozen" % label)
        store.update({"grain": 0})
        store.update({"blackout": True})
        assert shot(1.3).max() == 0, "%s blackout while frozen" % label
        store.update({"blackout": False})
        same(shot(1.4), old, "%s the held picture returns after blackout" % label)
        store.update({"freeze": False})
        new = shot(1.5)
        differs(new, old, label)
        assert all(p.hold._tex_prev is None for p in renderer._projections), "held texture not released"

        # Frozen in the middle of a transition, then a launch while frozen: unfreezing fades from the held mix.
        store.scene({"action": "launch", "name": "old-crossfade"})
        shot(10)
        shot(12)
        store.scene({"action": "launch", "name": "new-wipe-right"})
        shot(12)
        mixed = shot(12.5)
        store.update({"freeze": True})
        same(shot(12.5), mixed, "%s freeze mid-transition" % label)
        same(shot(14), mixed, "%s stays on the held mix" % label)
        store.scene({"action": "launch", "name": "old-flash"})
        same(shot(14), mixed, "%s a launch is not shown while frozen" % label)
        store.update({"freeze": False})
        same(shot(14), mixed, "%s unfreezing starts the fade from the held picture" % label)
        if outputs:
            assert dark_area(shot(14.25)).max() <= 1, "flash after freeze lights a masked area"
        shot(16)
        assert released(renderer)

        # Freezing during a blackout holds the first picture that is shown.
        store.update({"blackout": True})
        store.update({"freeze": True})
        assert shot(17).max() == 0
        store.update({"blackout": False})
        first = shot(17.1)
        assert first.max() > 0
        store.set_shader("green")
        same(shot(17.2), first, "%s held after a blackout" % label)
        print("OK %s: freeze holds the picture, blackout wins, unfreeze returns to live" % label)


def main():
    check_styles(None, "plain")
    check_styles(ZONED, "zones", dark_area)
    check_styles(CORNERS, "corners and mesh", dark_border)
    check_two_projectors()
    check_interrupted_and_blackout()
    check_freeze(None, "plain")
    check_freeze(ZONED, "zones")


if __name__ == "__main__":
    main()
