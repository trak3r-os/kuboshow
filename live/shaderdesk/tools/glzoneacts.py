#!/usr/bin/env python3
"""Verify Christmas artwork, layered acts and synced video on a real Mesa context."""

import ctypes
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from glreal import GL, W, H, glReadPixels
from mesa import pbuffer
from renderer import Renderer
from show import Store
from video_library import ClipLibrary

BLACK = (0, 0, 0, 255)


def read_pixel(x, y):
    sample = ctypes.create_string_buffer(4)
    glReadPixels(int(x * W), H - 1 - int(y * H), 1, 1, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, sample)
    return tuple(sample.raw)


def roof_red_pixels():
    rows = int(H * .45)
    rgba = ctypes.create_string_buffer(W * rows * 4)
    glReadPixels(0, H - rows, W, rows, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, rgba)
    data = rgba.raw
    return sum(red > 120 and red > green * 1.4 and red > blue * 1.5
               for red, green, blue in zip(data[::4], data[1::4], data[2::4]))


def draw(renderer, store, position):
    store.transport({"action": "seek", "position": position})
    renderer.render(int(position * 25), position)


def christmas(renderer, store):
    store.demo("christmas_eve")
    draw(renderer, store, 0)
    assert roof_red_pixels() < 10
    draw(renderer, store, 15)
    assert roof_red_pixels() > 300
    assert read_pixel(.03, .05) == BLACK
    assert max(read_pixel(.26, .77)[:3]) > 35
    assert max(read_pixel(.75, .66)[:3]) > 60
    draw(renderer, store, 25)
    assert roof_red_pixels() < 10
    store.update({"blackout": True})
    renderer.render(626, 25.04)
    assert read_pixel(.26, .77) == read_pixel(.75, .66) == BLACK
    store.update({"blackout": False})


def solid_fade(renderer, store):
    store.configure({"duration": 4, "outputs": [{"zones": [
        {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "mode": "color", "color": "#0000ff",
         "acts": [{"start": 1, "end": 3, "content": "solid", "color": "#ff0000", "fadeIn": 1.0}]},
    ]}]})
    draw(renderer, store, 1.5)
    red, green, blue, _ = read_pixel(.5, .5)
    assert abs(red - 128) <= 1 and green == 0 and abs(blue - 128) <= 1
    draw(renderer, store, 3)
    assert read_pixel(.5, .5) == (0, 0, 255, 255)


def direct_crossfade(renderer, store):
    store.configure({"duration": 5, "outputs": [{"zones": [
        {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "mode": "color", "color": "#00ff00",
         "acts": [
             {"start": 0, "end": 2, "content": "solid", "color": "#ff0000", "fadeOut": .5},
             {"start": 2, "end": 4, "content": "solid", "color": "#0000ff", "crossfade": 1},
         ]},
    ]}]})
    for position, expected in ((1.9, (255, 0, 0, 255)), (2, (255, 0, 0, 255)),
                               (2.5, (128, 0, 128, 255)), (3, (0, 0, 255, 255))):
        draw(renderer, store, position)
        assert all(abs(actual - target) <= 1 for actual, target in zip(read_pixel(.5, .5), expected))


def shader(renderer, store):
    store.configure({"duration": 3, "outputs": [{"zones": [
        {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "mode": "color", "color": "#000000",
         "acts": [{"start": 0, "end": 2, "content": "shader", "media": "neon", "fit": "cover"}]},
    ]}]})
    draw(renderer, store, 1.5)
    probes = [read_pixel(x, y) for x, y in ((.2, .3), (.5, .5), (.6, .8))]
    assert any(pixel != BLACK for pixel in probes), probes


def clip(renderer, store, library):
    test_media = library.media / "color-act.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "color=red:s=64x48:r=12:d=1",
        "-f", "lavfi", "-i", "color=blue:s=64x48:r=12:d=1", "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0",
        "-an", "-c:v", "libx264", "-threads", "1", str(test_media),
    ], check=True)
    store.configure({"duration": 4, "outputs": [{"zones": [
        {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "mode": "color", "color": "#000000",
         "acts": [{"start": 1, "end": 3, "content": "video", "media": test_media.name, "fit": "cover"}]},
    ]}]})

    def seek_color(position, channel):
        draw(renderer, store, position)
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            renderer.render(100, position)
            pixel = read_pixel(.5, .5)
            if pixel[channel] > 225 and pixel[2 - channel] < 30:
                return
            time.sleep(.02)
        raise AssertionError((position, channel, read_pixel(.5, .5)))

    seek_color(2.4, 2)
    seek_color(1.35, 0)
    draw(renderer, store, 3)
    assert read_pixel(.5, .5) == BLACK
    assert not renderer._output._zone_media.videos

    both = {"content": "video", "media": test_media.name, "fit": "cover"}
    store.configure({"duration": 2, "outputs": [{"zones": [
        {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "mode": "color", "color": "#00ff00",
         "acts": [dict(both, start=0, end=.5), dict(both, start=.5, end=2, offset=1, crossfade=.6)]},
    ]}]})
    draw(renderer, store, .8)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        renderer.render(101, .8)
        red, green, blue, _ = read_pixel(.5, .5)
        if 115 <= red <= 135 and green < 12 and 115 <= blue <= 135:
            break
        time.sleep(.02)
    else:
        raise AssertionError(("video crossfade", read_pixel(.5, .5)))
    assert len(renderer._output._zone_media.videos) == 2
    seek_color(1.2, 2)
    assert len(renderer._output._zone_media.videos) == 1

    # Two independently fitted surfaces, one timeline and one GPU upload.
    store.configure({"duration": 2, "outputs": [{"zones": [
        {"points": [[x, 0], [x + .5, 0], [x + .5, 1], [x, 1]], "mode": "color",
         "acts": [dict(both, start=0, end=2)]} for x in (0, .5)
    ]}]})
    seek_color(.25, 0)
    assert read_pixel(.25, .5)[0] > 225 and read_pixel(.75, .5)[0] > 225
    assert len(renderer._output._zone_media.videos) == 1
    assert not renderer._decks._ent


def main():
    with tempfile.TemporaryDirectory() as data, pbuffer(W, H):
        library = ClipLibrary(data)
        store = Store(media=library)
        renderer = Renderer("zone acts", store, Path("neon.glsl"))
        renderer.init(W, H)
        christmas(renderer, store)
        solid_fade(renderer, store)
        direct_crossfade(renderer, store)
        shader(renderer, store)
        if shutil.which("ffmpeg") and shutil.which("ffprobe"):
            clip(renderer, store, library)
        print("OK scheduled artwork, masks, fades, crossfades, shader and MP4 seek")


if __name__ == "__main__":
    main()
