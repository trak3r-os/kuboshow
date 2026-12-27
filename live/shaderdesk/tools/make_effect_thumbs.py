#!/usr/bin/env python3
"""Generates the pictures of the effect tiles of the Desk (assets/thumbs/fx_<tile>.jpg): each effect on a shader that
shows it well, drawn by the renderer over Mesa EGL at the strength the tile starts with."""
import ctypes
from pathlib import Path

from PIL import Image

from glreal import glReadPixels
from mesa import pbuffer
from renderer import Renderer
from show import Store

ROOT = Path(__file__).resolve().parents[1]
W, H = 640, 360
BALL, TWISTER = "amiga_boing_ball", "twister"
# tile id (ui/effect_logic.js) -> shader, effect values
TILES = {
    "glow": (TWISTER, {"bloom": 1.0}),
    "glitch": (TWISTER, {"glitch": 1.0, "aberration": .7}),
    "kaleido": (TWISTER, {"kaleidoscope": 1.0}),
    "mirror": (BALL, {"mirror": 1.0}),
    "swirl": (TWISTER, {"swirl": .7}),
    "trails": (BALL, {"feedback": 1.0}),
    "pixels": (TWISTER, {"pixelate": .25}),
    "heat": (BALL, {"thermal": 1.0}),
    "neon": (BALL, {"neon_edges": 1.0}),
    "led": (TWISTER, {"led_wall": .7}),
    "ripple": (TWISTER, {"ripple": 1.0}),
    "strobe": (TWISTER, {}),
}


def main():
    now = [100.0]
    store = Store(clock=lambda: now[0])
    store.update({"text": "", "deckA": "neon", "hue": .55, "level": .75, "mix": 0})
    rgba = ctypes.create_string_buffer(W * H * 4)
    names = {name for _, values in TILES.values() for name in values}
    with pbuffer(W, H):
        renderer = Renderer("effects", store, ROOT / "neon.glsl")
        renderer.init(W, H)
        gl = renderer._gl
        try:
            for ident, (shader, values) in TILES.items():
                renderer._decks.liberar()
                renderer._time = 0
                store.set_shader(shader)
                store.update({**{name: 0.0 for name in names}, **values})
                renderer._last_seconds = 2.0
                for frame in range(40):
                    renderer.render(frame, 2.0 + frame / 25)
                error = store.state()["render"]["error"]
                if error:
                    raise RuntimeError(f"{ident}: {error}")
                glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, rgba)
                image = Image.frombytes("RGBA", (W, H), rgba.raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                image = image.convert("RGB").resize((160, 90), Image.LANCZOS)
                if ident == "strobe":       # a flashing picture, as a still: one half lit, the other dark
                    image.paste(image.crop((80, 0, 160, 90)).point(lambda v: v // 6), (80, 0))
                image.save(ROOT / "assets" / "thumbs" / f"fx_{ident}.jpg", format="JPEG", quality=86, optimize=True)
                print(ident)
        finally:
            renderer._decks.liberar()


if __name__ == "__main__":
    main()
