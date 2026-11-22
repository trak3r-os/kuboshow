#!/usr/bin/env python3
"""Regenerate the README screenshots in docs/img from a running desk.

Start a desk with `desk.py --mesa --mode 640x360 --simulate --data <empty dir>` (on the PC with
Mesa or on the Pi), then, from an environment with Playwright and Pillow:

    python3 tools/docshots.py --url http://HOST:8191 --out ../../docs/img [--only demos,effects,panels]
"""
import argparse
import io
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

DEMOS = ("apertura audio_reactivo cenit_nocturno diffusion_regimes dos_proyectores espectro_de_apertura "
         "event_rundown flow_ribbons generative_studies glitch_chain history_remix kinetic_type "
         "live_camera_remix marea_y_cristal midi_live moire_gratings motion_installation print_lab "
         "song_visualizer terrain_loops trama_de_cobre truchet_connections").split()
TILE = (320, 180)
SLOW = {"apertura": 9.0, "cenit_nocturno": 5.0}  # demos that fade in from black


def post(url, path, body):
    request = Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read() or b"{}")


def frame(url, wait):
    """Latest monitor frame after `wait` seconds."""
    time.sleep(wait)
    with urlopen(url + "/preview.jpg", timeout=30) as response:
        return Image.open(io.BytesIO(response.read())).convert("RGB").resize(TILE)


def sheet(tiles, columns, path):
    rows = -(-len(tiles) // columns)
    gap, label = 6, 22
    image = Image.new("RGB", (columns * (TILE[0] + gap) + gap, rows * (TILE[1] + label + gap) + gap), (11, 13, 18))
    draw = ImageDraw.Draw(image)
    for index, (name, tile) in enumerate(tiles):
        x = gap + index % columns * (TILE[0] + gap)
        y = gap + index // columns * (TILE[1] + label + gap)
        image.paste(tile, (x, y))
        draw.text((x + 4, y + TILE[1] + 5), name, fill=(220, 226, 235))
    image.save(path, optimize=True)
    print("wrote", path, image.size)


def demos(url, out, wait):
    tiles = []
    for name in DEMOS:
        post(url, "/api/demo", {"name": name})
        tiles.append((name.replace("_", " ").title(), frame(url, SLOW.get(name, wait))))
    sheet(tiles, 4, out / "demos.png")


def effects(url, out, wait):
    from_effects = ("bloom aberration kaleidoscope pixelate feedback feedback_warp slit_scan vignette grain "
                    "ink_edges screen_print stipple crosshatch duotone thermal pixel_sort").split()
    base = {"deckA": "neon", "deckB": "object", "mix": 0.3, "text": "", "blackout": False,
            **{key: 0.0 for key in from_effects}}
    post(url, "/api/update", base)
    tiles = [("No effect", frame(url, wait))]
    for key in from_effects:
        post(url, "/api/update", {**base, key: 0.8})
        tiles.append((key.replace("_", " ").title(), frame(url, wait + (1.5 if key in ("feedback", "feedback_warp", "slit_scan") else 0))))
    post(url, "/api/update", base)
    sheet(tiles, 4, out / "efectos.png")


def panels(url, out, only):
    shots = {"mesa": "mesa", "lib": "biblioteca", "proj": "proyeccion", "inputs": "entradas",
             "devices": "dispositivos", "scenes": "escenas"}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.set_default_timeout(15000)
        post(url, "/api/demo", {"name": "generative_studies"})
        post(url, "/api/update", {"deckA": "neon", "deckB": "object", "mix": 0.32, "text": "Mesa VJ"})
        page.goto(url)
        page.wait_for_function("typeof App !== 'undefined' && App.panels && App.panels.length")
        ids = page.evaluate("App.panels.map(p => p.id)")
        print("panels:", ids)
        toggle = page.get_by_role("button", name="Monitor de salida")
        if toggle.count() and toggle.get_attribute("aria-pressed") == "false":
            toggle.click()
        for panel, name in shots.items():
            if panel not in ids or (only and name not in only):
                continue
            page.evaluate(f"App.select('{panel}')")
            page.wait_for_timeout(2500)
            page.screenshot(path=out / f"{name}.png", animations="disabled")
            print("wrote", out / f"{name}.png")
        direct = page.get_by_role("button", name="Modo Directo")
        if (not only or "directo" in only) and direct.count():
            page.evaluate("App.select('mesa')")
            direct.click()
            page.wait_for_timeout(2000)
            page.screenshot(path=out / "directo.png", animations="disabled")
            print("wrote", out / "directo.png")
            direct.click()
            page.wait_for_timeout(500)
        for panel in ("song", "event", "layers", "morph", "tempo", "triggers", "timeline", "launchpad"):
            if panel in ids and (not only or panel in only):
                page.evaluate(f"App.select('{panel}')")
                page.wait_for_timeout(2000)
                if panel == "layers":  # an empty list documents nothing: add two layers first
                    for _ in range(2):
                        page.get_by_role("button", name="Add", exact=True).click()
                        page.wait_for_timeout(800)
                    page.wait_for_timeout(1000)
                if panel == "launchpad":  # an empty grid documents nothing: seed a small layout
                    page.evaluate(LAUNCHPAD_DEMO)
                    page.wait_for_timeout(1500)
                page.screenshot(path=out / f"{panel}.png", animations="disabled")
                print("wrote", out / f"{panel}.png")
        page.close()
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
        mobile.goto(url)
        mobile.wait_for_function("typeof App !== 'undefined' && App.panels && App.panels.length")
        mobile.wait_for_timeout(2500)
        mobile.screenshot(path=out / "mesa-movil.png", animations="disabled")
        browser.close()


def _pad(note, mode, **kw):
    return dict({"source": "midi.note.1.%d" % note, "mode": mode}, **kw)


LAUNCHPAD_DEMO = "App.launchpad(%s)" % json.dumps({
    "model": "mini_mk3",
    "pads": [_pad(11, "toggle", param="blackout", color="red", label="Blackout"),
             _pad(12, "step", param="mix", delta=0.1, color="cyan", label="Mix +"),
             _pad(13, "step", param="mix", delta=-0.1, color="blue", label="Mix -"),
             _pad(14, "set", param="mix", value=0.5, color="yellow", label="Half")],
    "sliders": [{"param": "mix", "color": "green",
                 "sources": ["midi.note.1.%d" % n for n in range(81, 89)]}],
})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", default="demos,effects,panels")
    parser.add_argument("--wait", type=float, default=2.5, help="seconds before grabbing each monitor frame")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(","))
    post(args.url, "/api/preview", {"enabled": True})
    if "demos" in only:
        demos(args.url, args.out, args.wait)
    if "effects" in only:
        effects(args.url, args.out, args.wait)
    if "panels" in only:
        panels(args.url, args.out, only - {"demos", "effects", "panels"})


if __name__ == "__main__":
    main()
