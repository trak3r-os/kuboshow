#!/usr/bin/env python3
"""Regenerate the README and manual screenshots in docs/img from a desk.

UI screenshots (everything except the three output-render sheets) come from one command that starts its own
throwaway desk (Mesa software GL, simulated inputs, empty data folder), fills it with a small "Saturday gala"
show through the HTTP API and drives the web UI with Playwright. From live/shaderdesk, in an environment with
Playwright (Chromium) and Pillow:

    python3 tools/docshots.py --out ../../docs/img

That is the same as `--only panels --spawn`. It writes desk.png, desk-phone.png, create-event.png, animate.png,
timeline.png, projection.png, projection-zones.png, projection-mesh.png, scenes.png, library.png, inputs.png,
devices.png, search.png, perform.png, layers.png, morph.png, launchpad.png, song.png and event.png, and fails if
the page logs a console error. To use a desk you started yourself (it must be fresh: empty --data folder, with
--mesa --mode 640x360 --simulate), pass its address:

    python3 tools/docshots.py --url http://127.0.0.1:8191 --out ../../docs/img

The three output-render sheets (demos.png, effects.png, projection-geometry.png) are rendered by the desk
itself and were made on the Raspberry Pi, so they are not part of the default run. `--only demos,effects` renders
the first two from the desk you point `--url` at (run it on the Pi, or accept software-GL frames);
projection-geometry.png comes from `tools/glproyeccion.py` (see the manual).
"""
import argparse
import io
import json
import math
import struct
import sys
import tempfile
import time
import wave
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

DEMOS = ("apertura audio_reactivo cenit_nocturno diffusion_regimes dos_proyectores espectro_de_apertura "
         "event_rundown flow_ribbons generative_studies glitch_chain history_remix kinetic_type "
         "live_camera_remix marea_y_cristal midi_live moire_gratings motion_installation print_lab pulsar_night "
         "song_visualizer terrain_loops trama_de_cobre truchet_connections").split()
TILE = (320, 180)
SLOW = {"apertura": 9.0, "cenit_nocturno": 5.0}  # demos that fade in from black
DESKTOP = {"width": 1440, "height": 900}
EVENT = "Saturday gala"
DURATION = 90


def post(url, path, body):
    request = Request(url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read() or b"{}")


def get(url, path):
    with urlopen(url + path, timeout=30) as response:
        return json.loads(response.read())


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
                    "ink_edges screen_print stipple crosshatch duotone thermal pixel_sort "
                    "mirror swirl ripple fluted glitch vhs crt led_wall neon_edges blueprint posterize one_bit "
                    "night_vision solarize hologram strobe").split()
    base = {"deckA": "neon", "deckB": "object", "mix": 0.3, "text": "", "blackout": False,
            **{key: 0.0 for key in from_effects}}
    post(url, "/api/update", base)
    tiles = [("No effect", frame(url, wait))]
    for key in from_effects:
        post(url, "/api/update", {**base, key: 0.8})
        tiles.append((key.replace("_", " ").title(), frame(url, wait + (1.5 if key in ("feedback", "feedback_warp", "slit_scan") else 0))))
    post(url, "/api/update", base)
    sheet(tiles, 4, out / "effects.png")


# ---------------------------------------------------------------------------------------------------------
# The "Saturday gala" show: what the screenshots show. Shaders made for this desk (they come first in every
# chooser) and, for scene cards, ones that have a catalogue thumbnail.
# ---------------------------------------------------------------------------------------------------------
SCENES = (  # name, shader, hue, level, speed, knobs 1-4, fade (s)
    ("Doors open", "aurora_de_tinta", .62, .70, .50, (.50, .50, .50, .50), 2),
    ("Warm-up", "cristal_de_fase", .10, .75, .60, (.50, .50, .50, .50), 1),
    ("Main set", "paisaje_synthwave", .50, .80, .70, (.55, .60, .45, .50), 2),
    ("Finale", "plasma_clasico", .85, .85, .80, (.60, .50, .55, .70), 1),
)
LIVE_SCENE = "Main set"                      # launched last, so "Finale" is the next cue
LAUNCHPAD = {
    "model": "mini_mk3",
    "pads": [{"source": "midi.note.1.%d" % note, "mode": mode, **extra}
             for note, mode, extra in (
                 (11, "toggle", {"param": "blackout", "color": "red", "label": "Blackout"}),
                 (12, "step", {"param": "mix", "delta": 0.1, "color": "cyan", "label": "Mix +"}),
                 (13, "step", {"param": "mix", "delta": -0.1, "color": "blue", "label": "Mix -"}),
                 (14, "set", {"param": "mix", "value": 0.5, "color": "yellow", "label": "Half"}))],
    "sliders": [{"param": "mix", "color": "green", "sources": ["midi.note.1.%d" % n for n in range(81, 89)]}],
}


def wave_keys(low, high, period, step):
    """Keys of a slow sine between low and high, as the Animate dialog's Wave style would write them."""
    keys, t = [], 0
    while t <= DURATION:
        value = low + (high - low) * (.5 - .5 * math.cos(2 * math.pi * t / period))
        keys.append({"t": float(t), "value": round(value, 3), "curve": "linear"})
        t += step
    return keys


def zones():
    """A shader zone, an outline zone and a gradient floor, each with acts on the show clock."""
    return [
        {"name": "Back wall", "mode": "shader", "shader": "aurora_de_tinta",
         "points": [[.06, .10], [.60, .10], [.60, .72], [.06, .72]],
         "acts": [{"name": "Aurora wash", "start": 0, "end": 40, "content": "shader", "media": "aurora_de_tinta"},
                  {"name": "Synthwave horizon", "start": 40, "end": 90, "content": "shader",
                   "media": "paisaje_synthwave", "crossfade": 2}]},
        {"name": "Arch", "mode": "outline", "color": "#3fe6ff",
         "points": [[.68, .86], [.68, .38], [.72, .24], [.80, .12], [.88, .24], [.92, .38], [.92, .86]],
         "acts": [{"name": "Trace the arch", "start": 0, "end": 30, "content": "outline", "color": "#3fe6ff",
                   "outline": {"style": "draw", "width": 4, "halo": 14, "speed": .2}},
                  {"name": "Chase", "start": 30, "end": 60, "content": "outline", "color": "#ff4fa3", "crossfade": 1,
                   "outline": {"style": "chase", "width": 4, "halo": 16, "glow": .6, "speed": .45, "length": .22}}]},
        {"name": "Floor glow", "mode": "gradient", "color": "#ff9a42", "color2": "#3a1250",
         "points": [[.06, .78], [.60, .78], [.60, .94], [.06, .94]]},
    ]


def song_wav(path, seconds=32, rate=22050):
    """A made-up 120 BPM track: soft intro, a build, a loud drop. Only its envelope matters on screen."""
    samples = []
    for n in range(seconds * rate):
        t = n / rate
        beat = t % .5
        level = .25 if t < 8 else (.25 + .5 * (t - 8) / 8 if t < 16 else 1.0)
        kick = math.sin(2 * math.pi * (55 + 90 * math.exp(-beat * 30)) * beat) * math.exp(-beat * 9)
        hat = ((n * 2654435761 >> 7) % 2000 / 1000 - 1) * math.exp(-(t % .25) * 60) * .25 if t >= 8 else 0
        chord = sum(math.sin(2 * math.pi * f * t) for f in (220, 277.2, 329.6)) / 6 * (.5 + .5 * math.sin(t * .6))
        samples.append(int(32000 * max(-1, min(1, level * (.7 * kick + .5 * chord) + hat))))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(struct.pack("<%dh" % len(samples), *samples))


def configure_event(url, extra=None):
    """Replace the show with the Saturday gala document (scenes, links, timeline tracks, notes)."""
    doc = get(url, "/api/state")["show"]
    base = dict(doc["base"], deckA="neon", mix=0.0, text="")
    scenes = []
    for name, shader, hue, level, speed, knobs, fade in SCENES:
        look = dict(base, hue=hue, level=level, speed=speed, **dict(zip(("mando1", "mando2", "mando3", "mando4"), knobs)))
        scenes.append({"name": name, "shader": shader, "base": look, "fade": fade})
    show = {
        "name": EVENT, "duration": DURATION, "loop": False, "base": base, "scenes": scenes,
        "cues": [scene[0] for scene in SCENES], "outputs": [dict(doc["outputs"][0], name="main")],
        "bindings": [{"source": "audio.bass", "param": "level", "low": .35, "high": 1.0},
                     {"source": "audio.high", "param": "mando4", "low": .2, "high": .9},
                     {"source": "audio.mid", "param": "hue", "low": .3, "high": .8}],
        "tracks": [{"param": "hue", "keys": wave_keys(.2, .8, 30, 3)},
                   {"param": "speed", "keys": wave_keys(.4, 1.2, 45, 5)},
                   {"param": "mando1", "keys": wave_keys(.2, .8, 18, 2)}],
        "event": {"notes": {"Doors open": "Guests arriving. Keep the room soft.",
                            "Main set": "Band on stage. Brighter, more motion.",
                            "Finale": "Confetti cue with the closing song."},
                  "timers": {"Doors open": 1800, "Warm-up": 600, "Main set": 2700, "Finale": 300},
                  "score": {"home": 0, "away": 0}, "fallback": "Doors open"},
        "launchpad": LAUNCHPAD,
    }
    show.update(extra or {})
    post(url, "/api/configure", show)
    post(url, "/api/preview", {"enabled": True})
    for scene in SCENES[:3]:  # last launch wins: Main set is live and Finale is next
        post(url, "/api/scene", {"action": "launch", "name": scene[0]})
        time.sleep(.4)
    post(url, "/api/project", {"action": "save", "name": EVENT})


def add_projection(url):
    """Two blended projectors, and the zones on the first one. Applied late: with zones the output only lights them."""
    show = get(url, "/api/state")["show"]
    left, right = show["outputs"][0], dict(show["outputs"][0])
    left.update(name="left wall", zones=zones(), region={"x": 0.0, "y": 0.0, "w": .55, "h": 1.0},
                blend={"l": 0.0, "r": .1, "t": 0.0, "b": 0.0})
    right.update(name="right wall", zones=[], region={"x": .45, "y": 0.0, "w": .55, "h": 1.0},
                 blend={"l": .1, "r": 0.0, "t": 0.0, "b": 0.0})
    post(url, "/api/configure", {**show, "outputs": [left, right]})
    post(url, "/api/project", {"action": "save", "name": EVENT})


# ---------------------------------------------------------------------------------------------------------
# Browser helpers
# ---------------------------------------------------------------------------------------------------------
class Browser:
    def __init__(self, playwright, url, out, view="basic", size=DESKTOP, mobile=False):
        self.url, self.out, self.errors = url, out, []
        self.browser = playwright.chromium.launch()
        self.page = self.browser.new_page(viewport=size, is_mobile=mobile, has_touch=mobile)
        self.page.set_default_timeout(15000)
        self.page.add_init_script("try { localStorage.setItem('desk.view', '%s') } catch (_) {}" % view)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on("console", lambda message: self.errors.append(message.text) if message.type == "error" else None)
        self.page.goto(url)
        self.page.wait_for_function("typeof App !== 'undefined' && App.panels.length && App.current")
        self.page.wait_for_timeout(800)

    def select(self, panel, wait=1500):
        self.page.evaluate("id => App.select(id)", panel)
        self.page.wait_for_timeout(wait)

    def resize(self, height):
        self.page.set_viewport_size({"width": DESKTOP["width"], "height": height})
        self.page.wait_for_timeout(400)

    def clean(self):
        """No toast, no open menu, no connection or projector banner, rail scrolled to its top."""
        self.page.evaluate("""() => {
            const toasts = document.getElementById('toasts'); if (toasts) toasts.replaceChildren();
            let node = App.panels[0].btn;
            while (node) { if (node.scrollTop) node.scrollTop = 0; node = node.parentElement; }
            if (document.activeElement) document.activeElement.blur();
        }""")
        self.page.mouse.move(0, 0)
        assert not self.page.locator("#ds-banner").count(), "the 'No projector detected' banner is showing"
        self.page.wait_for_timeout(250)

    def shot(self, name):
        self.clean()
        path = self.out / name
        self.page.screenshot(path=path, animations="disabled")
        optimise(path)
        print("wrote", path)

    def close(self):
        self.browser.close()


def optimise(path):
    image = Image.open(path)
    image.load()
    image.save(path, optimize=True)


def play(shots, url):
    """The Play page with a look on and the autopilot running."""
    post(url, "/api/play", {"action": "autopilot", "on": True, "mood": "cosmos", "seconds": 60})
    post(url, "/api/play", {"action": "look", "id": "cosmos_3"})
    shots.page.evaluate("localStorage.setItem('desk.play.mood', 'cosmos')")
    shots.page.reload()
    shots.page.wait_for_function("typeof App !== 'undefined' && App.state")
    shots.select("play", 4000)
    shots.shot("play.png")
    post(url, "/api/play", {"action": "back"})


def create_event(shots, url):
    """Create event with the first steps done and the looks grid open (taken on a still empty show)."""
    page = shots.page
    post(url, "/api/configure", {"name": EVENT, "duration": DURATION})
    shots.select("guide", 2500)
    page.get_by_role("button", name="It fills the screen: looks right").click()
    page.wait_for_timeout(600)
    page.get_by_role("button", name="Skip to: Choose looks →").click()
    page.wait_for_timeout(2500)
    page.get_by_role("button", name="Paisaje Synthwave", exact=False).first.click()
    page.wait_for_timeout(1500)
    shots.shot("create-event.png")


def animate(shots):
    page = shots.page
    shots.resize(1060)
    shots.select("timeline", 1000)
    page.get_by_role("button", name="+ Animation").click()
    page.wait_for_timeout(600)
    dialog = page.locator(".an-dlg")
    dialog.locator("input[type=search], input[type=text]").first.fill("glow")
    page.wait_for_timeout(400)
    dialog.get_by_text("Glow", exact=True).first.click()
    page.wait_for_timeout(700)
    dialog.get_by_role("button", name="Wave", exact=True).click()
    page.wait_for_timeout(1000)
    shots.shot("animate.png")
    dialog.get_by_role("button", name="Cancel").click()
    page.wait_for_timeout(500)
    shots.resize(DESKTOP["height"])


def search(shots):
    page = shots.page
    shots.select("mesa", 800)
    page.keyboard.press("Control+k")
    page.wait_for_timeout(500)
    page.keyboard.type("hue")
    page.wait_for_timeout(900)
    shots.shot("search.png")
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)


def perform(shots):
    page = shots.page
    shots.select("mesa", 1500)
    page.get_by_role("button", name="Perform mode").click()
    page.wait_for_timeout(2500)
    shots.shot("perform.png")
    page.get_by_role("button", name="Perform mode").click()
    page.wait_for_timeout(500)


def projection(shots):
    page = shots.page
    shots.select("proj", 1500)
    shots.shot("projection.png")
    page.get_by_role("button", name="Zones", exact=True).click()
    page.wait_for_timeout(2000)
    shots.shot("projection-zones.png")
    page.get_by_role("button", name="Projector layout", exact=True).click()
    page.wait_for_timeout(800)
    page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
    mesh = page.locator("button:visible:not([disabled])", has_text="Mesh")
    if mesh.count():
        mesh.first.click()
        page.wait_for_timeout(1500)
        shots.shot("projection-mesh.png")
    else:
        print("skipped projection-mesh.png: no enabled Mesh button on this layout")


def advanced(shots, url, tmp):
    """The advanced-view panels. The rail is tall in this view, so the window is too."""
    page = shots.page
    shots.select("layers", 800)
    for _ in range(2):
        page.get_by_role("button", name="Add", exact=True).click()
        page.wait_for_timeout(900)
    page.wait_for_timeout(1000)
    shots.shot("layers.png")
    for corner, (_, *_rest) in enumerate(SCENES):
        post(url, "/api/morph", {"action": "capture", "corner": corner, "name": SCENES[corner][0], "scene": SCENES[corner][0]})
    post(url, "/api/morph", {"action": "move", "x": .62, "y": .35})
    shots.select("morph", 1500)
    shots.shot("morph.png")
    post(url, "/api/morph", {"action": "release"})
    shots.select("launchpad", 1500)
    shots.shot("launchpad.png")
    wav = Path(tmp) / "gala-intro.wav"
    song_wav(wav)
    shots.select("song", 1000)
    page.locator("#song-upload").set_input_files(str(wav))
    page.get_by_role("button", name="Upload", exact=True).click()
    page.wait_for_timeout(6000)
    for name, seconds, scene in (("Intro", "0", "Doors open"), ("Build", "8", "Warm-up"), ("Drop", "16", "Main set")):
        page.get_by_label("Marker name").fill(name)
        page.get_by_label("Time (seconds)").fill(seconds)
        page.locator("select:visible:has(option:text-is('None'))").first.select_option(label=scene)
        page.get_by_role("button", name="Add marker").click()
        page.wait_for_timeout(700)
    page.wait_for_timeout(1500)
    shots.shot("song.png")
    shots.select("event", 1500)
    shots.shot("event.png")


def panels(url, out, only):
    out.mkdir(parents=True, exist_ok=True)
    wanted = lambda *names: not only or any(name in only for name in names)  # noqa: E731
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as tmp:
        shots = Browser(playwright, url, out)
        page = shots.page
        print("panels:", page.evaluate("App.panels.map(p => p.id)"))
        post(url, "/api/preview", {"enabled": True})
        if wanted("play"):
            play(shots, url)
        if wanted("create-event"):
            create_event(shots, url)
        configure_event(url)
        page.wait_for_timeout(1500)
        post(url, "/api/project", {"action": "save", "name": EVENT})
        shots.select("mesa", 3000)
        if wanted("desk"):
            page.wait_for_timeout(2000)
            shots.shot("desk.png")
        if wanted("scenes"):
            shots.resize(1120)
            shots.select("scenes", 1500)
            shots.shot("scenes.png")
            shots.resize(DESKTOP["height"])
        if wanted("library"):
            shots.select("lib", 1500)
            page.locator("#p-lib").get_by_role("region", name="Projects").evaluate("e => e.scrollIntoView({block: 'start'})")
            page.wait_for_timeout(1500)
            shots.shot("library.png")
        if wanted("inputs"):
            shots.select("inputs", 2500)
            shots.shot("inputs.png")
        if wanted("devices"):
            shots.select("devices", 2500)
            shots.shot("devices.png")
        if wanted("timeline"):
            shots.select("timeline", 1500)
            shots.shot("timeline.png")
        if wanted("animate"):
            animate(shots)
        if wanted("search"):
            search(shots)
        if wanted("perform"):
            perform(shots)
        if wanted("projection", "projection-zones", "projection-mesh"):
            add_projection(url)
            projection(shots)
        errors = shots.errors
        shots.close()
        if wanted("layers", "morph", "launchpad", "song", "event"):
            full = Browser(playwright, url, out, view="all", size={"width": 1440, "height": 1180})
            advanced(full, url, tmp)
            errors += full.errors
            full.close()
        if wanted("desk-phone"):
            mobile = Browser(playwright, url, out, size={"width": 390, "height": 844}, mobile=True)
            post(url, "/api/preview", {"enabled": True})
            mobile.select("mesa", 3000)
            mobile.shot("desk-phone.png")
            errors += mobile.errors
            mobile.close()
        if errors:
            print("WARNING: console errors while taking screenshots:\n  " + "\n  ".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", help="a desk you started yourself; without it a throwaway desk is started")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", default="panels",
                        help="comma list of demos, effects, panels or single panel shots such as desk,scenes (default: panels)")
    parser.add_argument("--wait", type=float, default=2.5, help="seconds before grabbing each monitor frame (demos, effects)")
    args = parser.parse_args()
    only = set(args.only.split(","))
    sheets = only & {"demos", "effects"}
    shots = only - {"demos", "effects", "panels"}
    if args.url:
        run(args.url, args.out, only, sheets, shots, args.wait)
        return
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import browsercheck
    with browsercheck.servidor(extra=("--simulate",)) as url:
        run(url, args.out, only, sheets, shots, args.wait)


def run(url, out, only, sheets, shots, wait):
    out.mkdir(parents=True, exist_ok=True)
    post(url, "/api/preview", {"enabled": True})
    if "demos" in sheets:
        demos(url, out, wait)
    if "effects" in sheets:
        effects(url, out, wait)
    if "panels" in only or shots:
        panels(url, out, shots)


if __name__ == "__main__":
    main()
