#!/usr/bin/env python3
"""Decodes a shared MP4 and checks its mix with GLSL on Desk."""
import ctypes
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image, ImageStat

from glreal import GL, H, W, glReadPixels
from decks import Neon
from mesa import pbuffer
from renderer import Renderer
from show import Store
from video_library import ClipLibrary

ROOT = Path(__file__).resolve().parents[1]
SHADER = "void mainImage(out vec4 c,in vec2 p){c=vec4(1.,0.,0.,1.);}"


def main():
    with TemporaryDirectory() as tmp, pbuffer(W, H), patch.object(Neon, "_cargar", return_value=SHADER):
        media = ClipLibrary(tmp)
        source = ROOT / "assets/orbita.mp4"
        with source.open("rb") as data:
            media.upload("Escena.v1.mp4", data, source.stat().st_size)
        store = Store(media=media)
        store.update({"deckA": "neon", "deckB": "live", "clip": "Escena.v1.mp4", "text": "", "mix": 1})
        renderer = Renderer("prueba", store, ROOT / "neon.glsl")
        renderer.init(W, H)
        try:
            renderer.render(0, 0.)
            live = renderer._decks._ent["live"].inst
            deadline = time.monotonic() + 5
            while live._video is not None and live._video.mostrados == 0 and time.monotonic() < deadline:
                time.sleep(.02)
                renderer.render(1, 0.)
            assert live._video and live._video.mostrados > 0, live.estado()
            pure = pixels()
            assert max(ImageStat.Stat(pure).stddev) > 5
            store.update({"mix": .5})
            renderer.render(2, 0.)
            mixed = pixels()
            for y in range(0, H, 20):
                for x in range(0, W, 20):
                    clip = pure.getpixel((x, y))
                    result = mixed.getpixel((x, y))
                    assert all(abs(a - b) <= 1 for a, b in zip(result, ((255 + clip[0]) / 2, clip[1]/2, clip[2]/2)))
            print("OK shared MP4 decoded and mixed with shader at 50%")
            # Trim a four-second clip to 200 ms. Run it twice without looping,
            # then switch on repetition and verify the same decoder wakes up.
            launch = {"clip": "Escena.v1.mp4", "vloop": False, "mix": 1, "vin": .25, "vout": .3}
            video = live._video
            dec = video.dec
            now = 0.
            for _ in range(2):
                previous_epoch, previous_count = dec.epoca, video.mostrados
                store.update(launch)
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline:
                    now += .04
                    renderer.render(3, now)
                    if (dec.epoca > previous_epoch and video.mostrados > previous_count
                            and video.pts >= .14 and dec.cola_vacia()):
                        break
                    time.sleep(.01)
                else:
                    raise AssertionError((dec.epoca, video.pts, dec.error))
                assert dec.region == (1., 1.2)
                held = video.mostrados
                for _ in range(10):
                    now += .04
                    renderer.render(4, now)
                assert video.mostrados == held
            laps = dec.vueltas
            store.update({"vloop": True})
            deadline = time.monotonic() + 5
            while dec.vueltas < laps + 2 and time.monotonic() < deadline:
                now += .04
                renderer.render(5, now)
                time.sleep(.01)
            assert dec.vueltas >= laps + 2 and video.mostrados > held
            print("OK trim, hold last frame, replay and loop")
        finally:
            renderer._decks.liberar()


def pixels():
    rgba = ctypes.create_string_buffer(W * H * 4)
    glReadPixels(0, 0, W, H, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
    assert GL.glGetError() == GL.GL_NO_ERROR
    return Image.frombytes("RGBA", (W, H), rgba.raw).convert("RGB")


if __name__ == "__main__":
    main()
