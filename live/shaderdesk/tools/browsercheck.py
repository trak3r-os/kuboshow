#!/usr/bin/env python3
"""Test Desk interaction in Chromium headless (Playwright)."""
import argparse
import io
import json
import math
import os
import re
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlopen

from PIL import Image
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# The Desk opens on Guide with the basic rail; the checks drive every panel, so start on Desk with all of them.
FULL_VIEW = "try { localStorage.setItem('desk.view', 'all') } catch (_) {}"


@contextmanager
def servidor(token=None, seed=None, extra=()):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with TemporaryDirectory() as temp:
        # Never the webcam of whoever runs this: the desk starts on the drawn practice figure.
        Path(temp, "camera.json").write_text('{"chosen": "practice", "devices": {}}', encoding="utf-8")
        if seed:
            seed(Path(temp))
        with open(Path(temp, "desk.log"), "w+") as log:
            env = dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1")
            options = []
            if token:
                token_file = Path(temp, "token")
                token_file.write_text(token, encoding="ascii")
                token_file.chmod(0o600)
                options.extend(("--token-file", str(token_file), "--simulate"))
            with subprocess.Popen(
                [sys.executable, str(ROOT / "desk.py"), "--mesa", "--mode", "640x360",
                 "--port", str(port), "--data", temp, *options, *extra],
                env=env, stdout=log, stderr=log,
            ) as process:
                try:
                    for _ in range(100):
                        if process.poll() is not None:
                            break
                        try:
                            with urlopen(url + "/api/state", timeout=.5):
                                break
                        except URLError:
                            time.sleep(.05)
                    else:
                        raise RuntimeError("The Desk is not responding")
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(log.read())
                    yield url
                finally:
                    process.terminate()
                    if process.wait(timeout=6):
                        log.seek(0)
                        raise RuntimeError(log.read())


def test_late_state(page):
    """A state asked for before a change, but answered after it, does not undo the change on screen."""
    before = estado(page)["values"]["hue"]
    seen = page.evaluate("""async () => {
      const real = window.fetch, seen = [];
      let release, held = new Promise(ready => {
        window.fetch = async (path, options) => {
          const reply = await real(path, options);
          if (path === '/api/state' && !release) await new Promise(done => { release = done; ready(); });
          return reply;
        };
      });
      try {
        await held;                                   // the desk has answered this poll, the page has not seen it yet
        await App.post('/api/update', {hue: .37});
        App.on('state', state => { if (seen.length < 5) seen.push(state.values.hue); });
        release();
        while (seen.length < 5) await new Promise(done => setTimeout(done, 20));
      } finally { window.fetch = real; }
      return seen;
    }""")
    assert seen == [.37] * 5, seen
    page.evaluate("hue => App.post('/api/update', {hue})", before)


def test_get_ready(page):
    """Get the show ready: the walk runs from Scenes, stops by hand, lists what is missing and gives scenes pictures."""
    scene = "cmd => App.post('/api/scene', cmd)"
    page.evaluate("App.set({blackout: false})")
    page.evaluate("App.post('/api/update', {blackout: false, deckA: 'neon', hue: .2, clip: ''})")
    page.evaluate(scene, {"action": "save", "name": "Ready one", "fade": 1})
    page.evaluate("App.post('/api/update', {deckA: 'live', clip: 'not_here.mp4'})")
    page.evaluate(scene, {"action": "save", "name": "Ready two", "fade": 0})
    page.evaluate(scene, {"action": "launch", "name": "Ready one"})
    page.evaluate("App.select('scenes')")
    card = page.locator("#p-scenes .pr-card")
    start, stop = card.locator(".pr-go"), card.locator(".pr-stop")
    expect(start).to_have_text("Get the show ready")
    assert start.bounding_box()["height"] >= 44
    before = estado(page)

    start.click()
    expect(stop).to_be_visible()
    assert stop.bounding_box()["height"] >= 44
    stop.click()
    expect(card).to_contain_text("Stopped after")
    assert not estado(page)["prepare"]["running"]

    start.click()
    expect(stop).to_be_visible()
    page.evaluate("App.select('play')")
    expect(page.locator("#pr-chip")).to_contain_text("Getting the show ready")
    page.evaluate("App.select('scenes')")
    expect(card).to_have_attribute("data-mode", "ready", timeout=60000)
    after = estado(page)
    for key in ("values", "show", "playing", "position", "shader"):
        assert after[key] == before[key], key
    assert after["scene"]["current"] == "Ready one"
    expect(card.locator(".pr-report li").filter(has_text="not_here.mp4")).to_be_visible()
    shot = page.locator('#p-scenes .sc-card[data-scene="Ready one"] img.pr-shot')
    expect(shot).to_have_count(1)
    assert page.evaluate("src => fetch(src).then(r => r.headers.get('content-type'))",
                         shot.get_attribute("src")) == "image/jpeg"
    card.get_by_role("button", name="Show scene Ready two").first.click()
    expect(page.locator('#p-scenes .sc-card[data-scene="Ready two"]')).to_have_class(re.compile("pr-found"))
    page.evaluate(scene, {"action": "delete", "name": "Ready two"})
    page.evaluate("App.select('play')")
    page.locator('.p-play .pl-tabs button[data-mood="scenes"]').click()
    expect(page.locator('.p-play .pl-tile[title="Ready one"]')).to_have_attribute("data-shot", re.compile("/media/scene/"))
    page.evaluate("App.select('mesa')")
    page.evaluate(scene, {"action": "delete", "name": "Ready one"})


def panel_checks():
    """Checks that drive one phone-sized page, by part. Each part starts on its own fresh desk."""
    return {
        "play": (test_play, test_running_a_show, test_touch_pad, test_wall_games, test_creatures),
        "desk": (test_late_state, probar_monitor, probar_controles, probar_directo, probar_escenas, test_live_bar,
                 test_overlay_card, probar_tempo,
                 test_tempo_panel, test_inputs_panel, test_devices_panel, test_triggers_panel, test_get_ready),
        "looks": (probar_grabacion, test_animation_dialog, probar_calidad, probar_efectos, test_effect_tiles,
                  probar_selector_de_shaders,
                  probar_secciones_y_menu_de_control, probar_nombres_de_mandos, probar_historial_y_biblioteca,
                  probar_enlaces_de_salida, probar_calibracion_de_salida),
        "zones": (test_projection_zones, test_photo_mapping, test_zone_timelines, test_zone_crossfades,
                  test_zone_presets, test_zone_projection_cues, test_zone_chart, test_zone_frames, test_zone_morph,
                  test_zone_frame_times, test_zone_canvas_editing, test_zone_drawing_and_fingers, test_zone_move_all,
                  test_zone_same_content, test_zone_box,
                  test_zone_media_cards,
                  test_create_event),
    }


def run_panel_checks(checks, capturas=None):
    with servidor() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.add_init_script(FULL_VIEW)
        page.set_default_timeout(5000)
        errores = []
        page.on("pageerror", lambda error: errores.append(str(error)))
        page.on("console", lambda message: errores.append(f"{message.text} {message.location['url']}")
                if message.type == "error" else None)
        sending = set()
        page.on("request", lambda request: sending.add(request) if request.method == "POST" else None)
        page.on("requestfinished", sending.discard)
        page.on("requestfailed", sending.discard)
        page.goto(url + "/#mesa", wait_until="domcontentloaded")
        # A check that moves to another panel before the desk has started lands back on this one.
        page.wait_for_function("typeof App !== 'undefined' && App.state")
        for check in checks:
            check(page)
            page.set_default_timeout(5000)
            # The last edit of a check leaves up to 50 ms later: arriving in the next one, it brought its zone back.
            page.wait_for_timeout(100)
            for _ in range(100):
                if not sending:
                    break
                page.wait_for_timeout(50)
            # A notice left by one check can cover a button that the next one presses.
            page.evaluate("document.querySelectorAll('#toasts > *').forEach(toast => toast.remove())")
        assert not errores, errores
        if test_create_event in checks:
            test_no_projector_notice(browser, url)
        if capturas:
            capturar(browser, url, capturas)
        browser.close()


def run_shell():
    with servidor() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        probar_shell(browser, url)
        browser.close()


def run_library():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        probar_biblioteca(browser)
        browser.close()


def test_camera(page):
    """The Camera page on a phone, with the practice figure: picture, cloth, empty background and the wall."""
    panel = page.locator("#p-camera")
    settings = "() => fetch('/api/camera').then(r => r.json()).then(s => s.settings)"
    until = "([key, value]) => fetch('/api/camera').then(r => r.json()).then(s => (s.settings[key] ?? s[key]) === value)"
    expect(panel.locator('.cam-dev[data-camera="practice"]')).to_have_attribute("aria-pressed", "true")
    picture = panel.locator(".cam-stage img")
    expect(picture).to_be_visible(timeout=20000)
    assert page.evaluate("(m => m.scrollWidth <= m.clientWidth + 1)(document.getElementById('main'))")

    before = page.evaluate(settings)["color"]
    box = picture.bounding_box()
    page.touchscreen.tap(box["x"] + box["width"] * .1, box["y"] + box["height"] * .3)
    page.wait_for_function("old => fetch('/api/camera').then(r => r.json()).then(s => String(s.settings.color) !== old)",
                           arg=",".join(format(v, "g") for v in before))
    panel.get_by_role("button", name="Find the cloth").click()
    expect(page.locator("#toasts")).to_contain_text("Cloth found")

    panel.locator('[data-key="background"]').click()
    expect(panel.get_by_label("Hold the light")).to_be_disabled()
    panel.get_by_role("button", name="3 s", exact=True).click()
    panel.get_by_role("button", name="Everybody out, learn the background").click()
    expect(panel.locator(".cam-over")).to_contain_text("Get out of the picture")
    page.wait_for_function(until, arg=["plate", True], timeout=30000)
    panel.get_by_role("button", name="Forget it").click()
    page.wait_for_function(until, arg=["plate", False])

    wall = estado(page)["values"]
    panel.get_by_role("button", name="Put me over what is on the wall").click()
    page.wait_for_function("App.state.values.deckB === 'live' && App.state.values.video === 'camera'")
    panel.get_by_role("button", name="Take me off").click()
    page.wait_for_function("deck => App.state.values.deckB === deck", arg=wall["deckB"])
    assert estado(page)["values"]["mix"] == wall["mix"]

    page.evaluate("App.post('/api/camera', {action: 'select', id: 'none'})")
    expect(picture).to_be_hidden()
    page.evaluate("App.post('/api/camera', {action: 'select', id: 'practice'})")


def run_camera():
    with servidor() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(url + "/#camera", wait_until="domcontentloaded")
        page.wait_for_function("typeof App !== 'undefined' && App.state && App.current === 'camera'")
        test_camera(page)
        assert not errors, errors
        browser.close()


def run_access():
    token = "prueba-" + "x" * 32
    with servidor(token, seed=preparar_video) as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.add_init_script(FULL_VIEW)
        page.set_default_timeout(5000)
        probar_acceso(page, url, token)
        probar_video(page, url)
        browser.close()


def run_styles():
    with servidor() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        test_appearance(browser, url)
        browser.close()


def main():
    panels = panel_checks()
    others = {"shell": run_shell, "library": run_library, "access": run_access, "styles": run_styles, "camera": run_camera}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capturas", type=Path, help="directory for desktop and mobile captures")
    parser.add_argument("--part", action="append", choices=[*panels, *others],
                        help="run only this part (repeatable); parts are independent and can run at the same time")
    parser.add_argument("--only", action="append", metavar="CHECK",
                        help="run only the panel checks with this function name (repeatable), on a fresh desk")
    args = parser.parse_args()
    if args.only:
        named = {check.__name__: check for checks in panels.values() for check in checks}
        run_panel_checks([named[name] for name in args.only], args.capturas)
        print("OK " + ", ".join(args.only))
        return
    parts = args.part or [*panels, *others]
    chosen = [name for name in panels if name in parts]
    for name in chosen:
        run_panel_checks(panels[name], args.capturas if name == chosen[-1] else None)
    for name, run in others.items():
        if name in parts:
            run()
    print("OK Chromium mobile: " + ", ".join(parts))


def test_no_projector_notice(browser, plain_url):
    """A desk the rig started without a projector says so; a plain --mesa desk (this test suite) does not."""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(plain_url + "/#mesa")
    page.wait_for_function("typeof App !== 'undefined' && App.state && App.state.display === 'none'")
    assert page.locator("#ds-banner").count() == 0
    page.close()
    reason = "The projector output could not be opened."
    with servidor(extra=("--no-screen-reason", reason)) as url:
        status = {"active": "shader", "alive": True, "phase": "running", "display": "none", "screenDetected": True,
                  "needsRestart": True, "switchBlocked": "unsaved"}
        posts = []
        for size in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
            context = browser.new_context(viewport=size, is_mobile=size["width"] < 500, has_touch=size["width"] < 500)
            context.add_init_script(FULL_VIEW)
            def rig(route):
                if route.request.method == "POST":
                    posts.append(route.request.url)
                    route.fulfill(status=200, body="ok", headers={"Access-Control-Allow-Origin": "*"})
                else:
                    route.fulfill(status=200, json=status, headers={"Access-Control-Allow-Origin": "*"})
            context.route("http://127.0.0.1:8079/**", rig)
            page = context.new_page()
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url + "/#mesa")
            banner = page.locator("#ds-banner")
            expect(banner).to_contain_text("No projector detected")
            expect(banner).to_contain_text("nothing is being projected")
            expect(banner).to_contain_text(reason)
            expect(banner).to_contain_text("Save your show first")
            switch = banner.get_by_role("button", name="Switch to the projector")
            expect(switch).to_be_visible()
            assert switch.bounding_box()["height"] >= 40
            for sel in ("#bo", "#direct", "#clock"):
                if page.locator(sel).is_visible():
                    top, box = page.locator(sel).bounding_box(), banner.bounding_box()
                    assert top["y"] + top["height"] <= box["y"] + 1, (sel, top, box)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            assert banner.evaluate("e => e.getBoundingClientRect().height") < (230 if size["width"] < 500 else 140)
            switch.click()                       # unsaved changes: a second, explicit click
            confirm = banner.get_by_role("button", name=re.compile("Switch anyway"))
            expect(confirm).to_be_visible()
            assert not posts
            confirm.click()
            page.wait_for_function("() => document.querySelector('#ds-banner button').textContent.startsWith('Switching')")
            assert posts == ["http://127.0.0.1:8079/shader"], posts
            banner.get_by_role("button", name="Dismiss this notice").click()
            expect(banner).to_be_hidden()
            page.reload()
            page.wait_for_function("typeof App !== 'undefined' && App.state")
            page.wait_for_timeout(400)
            assert page.locator("#ds-banner:visible").count() == 0   # dismissed for this session
            assert not errors, errors
            posts.clear()
            context.close()


def test_projection_zones(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": []}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    canvas = page.get_by_label("Projector contour editor")
    expect(canvas).to_be_visible()
    # Empty state: the shapes are offered at once.
    expect(page.get_by_text("No zones yet", exact=False)).to_be_visible()
    page.get_by_role("button", name="Project grid").click()
    expect(page.get_by_role("button", name="Project grid")).to_have_attribute("aria-pressed", "true")

    def draw(button, points):
        page.get_by_role("button", name=button).click()
        canvas.scroll_into_view_if_needed()
        box = canvas.bounding_box()
        for x, y in points:
            page.touchscreen.tap(box["x"] + x * box["width"], box["y"] + y * box["height"])
        page.get_by_role("button", name="Close contour").click()

    # A ready-made shape appears selected, with content, in one tap.
    page.get_by_role("button", name="Triangle").click()
    page.wait_for_function("""() => {
      const zones = App.state.show.outputs[0].zones || [];
      return zones.length === 1 && zones[0].points.length === 3 && zones[0].mode === 'color' && zones[0].name === 'Zone 1';
    }""")
    name = page.get_by_label("Name", exact=True)
    name.fill("Gable")
    name.press("Tab")
    content = page.get_by_role("group", name="Content")
    content.get_by_role("button", name="Pulse").click()
    page.get_by_label("Period (s)").fill("4")
    page.get_by_label("Period (s)").press("Tab")
    page.get_by_text("Brightness keyframes", exact=True).click()
    page.get_by_role("button", name="Add keyframe at playhead").click()
    level = page.locator(".pz-root").get_by_label("Level", exact=True)
    level.fill("40")  # 0..1 fields show 0..100
    level.press("Tab")
    draw("Draw mask", [(0.35, 0.5), (0.45, 0.5), (0.45, 0.6), (0.35, 0.6)])
    page.wait_for_function("""() => {
      const zones = App.state.show.outputs[0].zones || [];
      return zones.length === 2 && zones[0].name === 'Gable' && zones[0].points.length === 3 &&
        zones[0].mode === 'pulse' && zones[0].period === 4 && zones[0].keys[0]?.value === .4 &&
        zones[1].mode === 'mask';
    }""")
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Gable", exact=True).click()
    expect(page.locator(".pz-row.on")).to_contain_text("Gable")
    before = page.evaluate("App.state.show.outputs[0].zones[0].points[0][1]")
    canvas.press("ArrowUp")
    page.wait_for_function("y => App.state.show.outputs[0].zones[0].points[0][1] < y", arg=before)
    content = page.get_by_role("group", name="Content")
    content.get_by_role("button", name="Shader").click()
    page.wait_for_function("""() => {
      const zone = App.state.show.outputs[0].zones[0];
      return zone.mode === 'shader' && /^[\\w-]+$/.test(zone.shader);
    }""")
    page.get_by_role("button", name="Choose shader").click()
    gallery = page.locator("dialog.desk-pick")
    was = page.evaluate("App.state.show.outputs[0].zones[0].shader")
    other = gallery.locator(f'.desk-pick-card:not([data-id="{was}"])').first
    other.click()
    page.wait_for_function("was => App.state.show.outputs[0].zones[0].shader !== was", arg=was)
    expect(gallery).to_be_visible()                                     # it stays open to try the next one
    gallery.get_by_role("button", name="Go back").click()
    page.wait_for_function("was => App.state.show.outputs[0].zones[0].shader === was", arg=was)
    page.get_by_role("button", name="Choose shader").click()
    gallery.locator(f'.desk-pick-card:not([data-id="{was}"])').first.click()
    gallery.get_by_role("button", name="Keep").click()
    page.wait_for_function("was => App.state.show.outputs[0].zones[0].shader !== was", arg=was)
    content.get_by_role("button", name="Outline").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].outline?.style === 'chase'")
    outline = page.locator(".pz-inspector")
    outline.get_by_role("button", name="Contour loop").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].outline?.style === 'trace'")
    hold = outline.get_by_label("Hold lit (0–90)")
    hold.fill("40")
    hold.dispatch_event("change")
    page.wait_for_function("App.state.show.outputs[0].zones[0].outline?.hold === .4")
    # Duplicate, reorder, hide and delete (at once; the notice undoes it).
    page.get_by_role("button", name="Duplicate", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones.length === 3 && App.state.show.outputs[0].zones[1].name === 'Gable copy'")
    page.get_by_role("button", name="Move zone later").click()
    page.wait_for_function("App.state.show.outputs[0].zones[2].name === 'Gable copy'")
    page.get_by_role("button", name="Hide zone Gable copy").click()
    page.wait_for_function("App.state.show.outputs[0].zones[2].enabled === false")
    page.locator(".pz-root").get_by_role("button", name="Delete", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones.length === 2")
    page.locator("#toasts").get_by_role("button", name="Undo").click()
    page.wait_for_function("App.state.show.outputs[0].zones.length === 3")
    page.locator(".pz-root").get_by_role("button", name="Delete", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones.length === 2")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_morph(page):
    """An outline turns into other shapes and moves; the same morph on every zone; a living wall under them."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    square = lambda x: [[x, .3], [x + .2, .3], [x + .2, .7], [x, .7]]
    assert page.request.post(url + "/api/configure", data={"duration": 20, "outputs": [{"zones": [
        {"name": name, "mode": "color", "color": "#ffad57", "points": square(x)}
        for name, x in (("Left", .08), ("Middle", .4), ("Right", .72))]}]}).ok
    page.goto(url + "/#proj")
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    section = page.locator(".pz-mo")
    until = lambda check: page.wait_for_function(f"(z => {check})(App.state.show.outputs[0].zones)")
    press = lambda name: section.get_by_role("button", name=name, exact=True).click()

    press("＋ Morph the outline")
    until("z[0].morph?.shapes.map(s => s.name).join() === 'Circle,Star'")
    press("Add heart")
    until("z[0].morph.shapes.length === 3")
    press("Remove circle")
    until("z[0].morph.shapes.map(s => s.name).join() === 'Star,Heart'")
    section.get_by_label("Outline of another zone").select_option("Right")
    until("z[0].morph.shapes[2]?.name === 'Right'")
    expect(section.get_by_label("Strength")).to_be_hidden()
    section.get_by_role("group", name="Motion").get_by_role("button", name="Ripples").click()
    until("z[0].morph.motion === 'wave' && z[0].morph.count === 5")
    for label, value, check in (("Full tour", "4", "period === 4"), ("Strength", "60", "amount === .6"),
                                ("Waves", "7", "count === 7"), ("Follow the bass", "50", "react === .5")):
        control = section.get_by_label(label)
        control.fill(value)
        control.dispatch_event("change")
        until("z[0].morph." + check)
    section.get_by_label("Change", exact=True).select_option("elastic")
    until("z[0].morph.ease === 'elastic'")
    section.get_by_text("Same morph on every zone").click()
    section.get_by_label("Timing").select_option("left")
    press("Copy to all zones")
    until("z.map(zone => zone.morph?.phase).join() === '0,0.6667,0.3333'")
    page.keyboard.press("Control+z")
    until("!z[1].morph && z[0].morph")
    press("Surprise me")
    until("z[0].morph.shapes.every(s => s.name !== 'Right')")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    short = page.evaluate("""() => [...document.querySelectorAll('.pz-mo :is(button:not(.sm),select,input,summary)')]
      .filter(node => node.offsetParent && node.getBoundingClientRect().height < 43.5).map(node => node.outerHTML.slice(0, 90))""")
    assert not short, short

    page.get_by_role("button", name="Living wall").click()
    chooser = page.locator("dialog.desk-pick")
    chooser.get_by_role("button", name="Facade Rain", exact=True).click()
    until("z.length === 4 && z[0].shader === 'facade_rain' && z[0].points[2].join() === '1,1'")
    chooser.get_by_role("button", name="Go back").click()                  # the wall that was not there goes again
    until("z.length === 3")
    page.get_by_role("button", name="Living wall").click()
    chooser.get_by_role("button", name="Facade Rain", exact=True).click()
    chooser.get_by_role("button", name="Keep").click()
    until("z.length === 4")
    page.get_by_role("group", name="Zone shape").get_by_role("button", name="Living wall").click()
    chooser.get_by_role("button", name="Facade Relief", exact=True).click()
    until("z.length === 4 && z[0].shader === 'facade_relief'")          # one wall: it changes, no second one
    chooser.get_by_role("button", name="Keep").click()
    expect(page.locator(".pz-shader")).to_contain_text("Reacts to the outlines")
    page.wait_for_function("App.state.render && !App.state.render.error")
    press("＋ Morph the outline")
    until("z[0].morph")
    press("Remove morph")
    until("!z[0].morph")
    # A facade look fills the wall with a zone of its own: the living wall goes over it, and under the windows.
    assert page.request.post(url + "/api/configure", data={"duration": 20, "outputs": [{"zones": [
        {"name": "Wall", "mode": "scene", "points": [[0, 0], [1, 0], [1, 1], [0, 1]]},
        {"name": "Window", "mode": "color", "color": "#ffad57", "points": square(.4)}]}]}).ok
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("group", name="Zone shape").get_by_role("button", name="Living wall").click()
    chooser.get_by_role("button", name="Facade Rain", exact=True).click()
    until("z.map(s => s.name).join() === 'Wall,Living wall,Window' && z[1].shader === 'facade_rain'")
    chooser.get_by_role("button", name="Keep").click()
    assert page.request.post(url + "/api/configure", data=previous).ok
    page.reload()


def test_photo_mapping(page):
    """Align a local photo, preview a region, create a zone and add a library image."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": []}]}).ok
    page.goto(url + "/#proj")
    page.reload()
    button = lambda name: page.get_by_role("button", name=name, exact=True)
    button("Zones").click()
    canvas = page.locator(".pz-canvas")
    button("Project border").click()
    page.wait_for_function("App.state.zoneCalibration?.zone === 'frame'")
    button("End border").click()
    page.wait_for_function("App.state.zoneCalibration === null")
    photo = Image.new("RGB", (800, 450), "#161c26")
    photo.paste("#ffcc44", (160, 90, 400, 270))
    buf = io.BytesIO()
    photo.save(buf, format="PNG")
    page.locator(".pm-bar input[type=file]").set_input_files(
        {"name": "wall.png", "mimeType": "image/png", "buffer": buf.getvalue()})
    frame = page.get_by_label("Photo alignment")
    for x, y in ((.1,.1), (.9,.1), (.9,.9), (.1,.9)):
        size = frame.bounding_box()
        frame.click(position={"x": x * size["width"], "y": y * size["height"]})
    button("Align photo").click()
    button("Auto trace").click()
    size = canvas.bounding_box()
    canvas.click(position={"x": .3 * size["width"], "y": .4 * size["height"]})
    expect(button("Accept contour")).to_be_visible()
    assert not page.evaluate("App.state.show.outputs[0].zones?.length")
    button("Accept contour").click()
    page.wait_for_function("App.state.show.outputs[0].zones?.length === 1")
    page.keyboard.press("Control+z")
    page.wait_for_function("!App.state.show.outputs[0].zones?.length")
    button("Find surfaces").click()                       # the same patch, without pointing at it
    page.wait_for_function("App.state.show.outputs[0].zones?.length === 1")
    button("Find surfaces").click()
    expect(page.locator("#toasts")).to_contain_text("No new surfaces found")
    points = page.evaluate("App.state.show.outputs[0].zones[0].points")
    assert len(points) == 4 and abs(points[0][0] - .125) < .02 and abs(points[0][1] - .125) < .02, points
    button("Expand").click()
    button("Zoom in").click()
    expect(button("Reset zoom")).to_have_text("200%")
    button("Pan mode").click()
    expect(button("Pan mode")).to_have_attribute("aria-pressed", "true")
    button("Reset zoom").click()
    button("Exit focus").click()
    canvas.press("Alt+ArrowRight")
    page.wait_for_function("x => App.state.show.outputs[0].zones[0].points[0][0] > x", arg=points[0][0])
    page.get_by_label("Edge fade (px)").press("ArrowRight")
    page.wait_for_function("App.state.show.outputs[0].zones[0].feather === .5")
    page.locator(".pm-media summary").click()
    page.get_by_label("Zone media type").select_option("image")
    page.locator(".pm-tile").first.click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts?.[0].content === 'image'")
    button("Remove photo").click()
    expect(button("Auto trace")).to_be_hidden()
    assert page.request.post(url + "/api/configure", data=previous).ok
    page.reload()


def test_zone_timelines(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/demo", data={"name": "christmas_eve"}).ok
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Animate", exact=True).click()
    for title in ("Santa crosses the sky", "Christmas dreams", "Snow falls over the city"):
        page.get_by_role("button", name=title, exact=True).click()
        expect(page.get_by_label("Act name", exact=True)).to_have_value(title)
    page.get_by_role("button", name="Santa crosses the sky", exact=True).click()
    page.get_by_role("button", name="Go to act start").click()
    page.wait_for_function("App.state.position === 6")
    assert page.request.post(url + "/api/configure", data={"duration": 10, "outputs": [
        {"zones": [{"points": [[0, 0], [1, 0], [1, 1], [0, 1]]}]}
    ]}).ok
    page.wait_for_function("App.state.show.duration === 10")
    page.get_by_role("button", name="Add act", exact=True).click()
    page.get_by_label("Act content").select_option("sleigh")
    page.get_by_text("Movement over the act", exact=True).click()
    page.get_by_role("button", name="Add motion key at playhead").click()
    center = page.get_by_label("Center X", exact=True)
    center.fill("0.25")
    center.press("Tab")
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0]?.motion[0]?.x === 0.25")
    page.get_by_label("Act content").select_option("outline")
    timeline = page.locator(".za")
    expect(timeline.get_by_role("button", name="Neon chase")).to_have_attribute("aria-pressed", "true")
    speed = timeline.get_by_label("Speed (loops/s)")
    speed.fill("-0.75")
    speed.dispatch_event("change")
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0]?.outline?.speed === -0.75")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_crossfades(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "acts": [
            {"name": "Red opening", "start": 0, "end": 2, "content": "solid", "color": "#ff0000"},
            {"name": "Blue wash", "start": 2, "end": 5, "content": "solid", "color": "#0000ff"},
        ]},
    ]}]}).ok
    page.reload()
    page.get_by_role("button", name="Projection", exact=True).click()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Animate", exact=True).click()
    page.get_by_role("button", name="Blue wash", exact=True).click()
    expect(page.locator(".za")).not_to_contain_text("undefined")
    page.get_by_label("Start transition").select_option("crossfade")
    duration = page.get_by_label("Crossfade duration (s)")
    expect(duration).to_have_value("0.5")
    duration.fill("0.75")
    duration.press("Tab")
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[1].crossfade === .75")
    expect(page.get_by_role("button", name="Blue wash", exact=True)).to_have_attribute("data-crossfade", "true")
    page.get_by_role("button", name="Red opening", exact=True).click()
    page.get_by_role("button", name="Remove act", exact=True).click()
    page.wait_for_function("""() => {
      const acts = App.state.show.outputs[0].zones[0].acts;
      return acts.length === 1 && !acts[0].crossfade;
    }""")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_presets(page):
    """Quick animations, dragging act bars, the zone budget hint and the output sections with Reset."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    square = lambda x, y: [[x, y], [x + .4, y], [x + .4, y + .4], [x, y + .4]]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        {"name": name, "mode": "shader", "shader": "neon", "points": square(x, y)}
        for name, x, y in (("A", .05, .05), ("B", .5, .05), ("C", .05, .5), ("D", .5, .5))
    ]}]}).ok
    assert page.request.post(url + "/api/transport", data={"action": "stop"}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    expect(page.locator(".pz-budget")).to_contain_text("4 shader zones")
    page.get_by_role("button", name="Animate", exact=True).click()
    expect(page.get_by_text("only a few seconds long")).to_be_visible()
    page.get_by_role("button", name="Make the show 60 s").click()
    page.wait_for_function("App.state.show.duration === 60")
    expect(page.get_by_text("No animation on this zone yet")).to_be_visible()
    acts = lambda: page.evaluate("App.state.show.outputs[0].zones[0].acts || []")
    page.get_by_role("button", name="Fade in", exact=True).click()
    page.wait_for_function("(App.state.show.outputs[0].zones[0].acts || []).length === 1")
    first = acts()[0]
    assert (first["start"], first["end"], first["content"], first["fadeOut"]) == (0, 2, "black", 2)
    page.get_by_role("button", name="Cross-fade to next", exact=True).click()
    page.wait_for_function("(App.state.show.outputs[0].zones[0].acts || []).length === 2")
    second = acts()[1]
    assert second["start"] == 2 and second["crossfade"] == 1
    page.get_by_role("button", name="Show from A to B", exact=True).click()
    page.wait_for_function("(App.state.show.outputs[0].zones[0].acts || []).length === 3")
    # Drag the last bar to the right, then pull its end.
    clip = page.locator(".za-clip").last
    track = page.locator(".za-line").first
    clip.scroll_into_view_if_needed()      # on a phone the bar can sit under the fixed bottom rail
    clip_box, track_box = clip.bounding_box(), track.bounding_box()
    y = clip_box["y"] + clip_box["height"] / 2
    x = clip_box["x"] + clip_box["width"] / 2
    assert page.evaluate("([x, y]) => document.elementFromPoint(x, y)?.closest('.za-clip') !== null", [x, y])
    start = acts()[2]["start"]
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + track_box["width"] / 6, y, steps=6)
    page.mouse.up()
    page.wait_for_function("s => (App.state.show.outputs[0].zones[0].acts || [])[2].start > s + 5", arg=start)
    moved = acts()[2]
    assert moved["end"] - moved["start"] == 4
    assert page.request.post(url + "/api/configure", data=previous).ok

    # Output sections: closed ones summarise, Reset restores the default.
    page.reload()
    panel = page.locator("#p-proj")
    page.get_by_role("button", name="Projector layout", exact=True).click()
    region = panel.get_by_role("button", name="Region on canvas", exact=True)
    expect(region).to_have_attribute("aria-expanded", "false")
    expect(panel.locator(".pj-sec").filter(has_text="Region on canvas").locator(".pj-ss")).to_have_text("Whole canvas")
    region.click()
    width = panel.locator("#pj-sb-region").get_by_label("Width")
    width.fill("60")
    width.dispatch_event("change")
    page.wait_for_function("App.state.show.outputs[0].region.w === .6")
    region.click()
    expect(panel.locator(".pj-sec").filter(has_text="Region on canvas").locator(".pj-ss")).to_contain_text("60%")
    panel.get_by_role("button", name="Reset region on canvas").click()
    page.wait_for_function("App.state.show.outputs[0].region.w === 1")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_media_cards(page):
    """A clip or a picture from the zone's own cards: upload, whole-show act, show length, change, back to a colour."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 1, "outputs": [{"zones": []}]}).ok
    assert page.request.post(url + "/api/transport", data={"action": "stop"}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    button = lambda name: page.get_by_role("button", name=name, exact=True)
    button("Zones").click()
    page.locator(".pz-pick").filter(has_text="Rectangle").click()
    page.wait_for_function("App.state.show.outputs[0].zones?.length === 1")
    zone = lambda: page.evaluate("App.state.show.outputs[0].zones[0]")
    colour = zone()["color"]
    video = page.locator(".pz-card").filter(has_text=re.compile("^Video"))
    image = page.locator(".pz-card").filter(has_text=re.compile("^Image"))
    row = page.get_by_role("group", name="Media of this zone")
    expect(row).to_be_hidden()

    video.click()
    dialog = page.get_by_role("dialog", name="Choose a clip")
    clip = (ROOT / "assets/orbita.mp4").read_bytes()
    with page.expect_file_chooser() as chooser:
        dialog.get_by_role("button", name="Upload video").click()
    chooser.value.set_files({"name": "My loop.mp4", "mimeType": "video/mp4", "buffer": clip})
    page.wait_for_function("App.state.show.duration === 60")
    expect(dialog).to_be_hidden()
    act = zone()["acts"][0]
    assert (act["content"], act["media"], act["start"], act["end"], act["fit"]) == \
        ("video", "My-loop.mp4", 0, 60, "cover"), act
    assert page.evaluate("App.state.show.loop") is True
    expect(video).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".pz-card[aria-pressed=true]")).to_have_count(1)
    expect(row).to_contain_text("My-loop")
    expect(page.locator(".pz-badge")).to_have_text("Video")
    # One undo step takes back both the clip and the new show length.
    assert page.request.post(url + "/api/history", data={"action": "undo"}).ok
    page.wait_for_function("App.state.show.duration === 1 && !App.state.show.outputs[0].zones[0].acts")
    assert page.request.post(url + "/api/history", data={"action": "redo"}).ok
    page.wait_for_function("App.state.show.duration === 60")
    # The act covers the whole show, so it is on screen wherever the playhead is.
    expect(video).to_have_attribute("aria-pressed", "true")

    row.get_by_label("Fit").select_option("contain")
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].fit === 'contain'")
    row.get_by_role("button", name="Change").click()
    dialog.get_by_label("Video file to upload").set_input_files(
        {"name": "My loop.mp4", "mimeType": "video/mp4", "buffer": clip})
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].media === 'My-loop-2.mp4'")
    assert zone()["acts"][0]["fit"] == "contain"
    row.get_by_role("button", name="Change").click()
    dialog.locator('[data-clip="My-loop.mp4"]').click()
    dialog.get_by_role("button", name="Use clip").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].media === 'My-loop.mp4'")

    # "Frame, then content": the frame draws itself, then the clip starts and plays on. The card and Change still apply.
    before = zone()
    button("Animate").click()
    button("Frame, then content").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].frame?.times.length === 1")
    act = zone()["acts"][0]
    assert (len(zone()["acts"]), act["media"], act["start"], act["end"], act["fadeIn"]) == (1, "My-loop.mp4", 2.5, 60, 1.5), zone()
    button("Shape & content").click()
    expect(video).to_have_attribute("aria-pressed", "true")
    row.get_by_role("button", name="Change").click()
    dialog.locator('[data-clip="My-loop-2.mp4"]').click()
    dialog.get_by_role("button", name="Use clip").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].media === 'My-loop-2.mp4'")
    assert zone()["acts"][0]["start"] == 2.5
    for _ in range(2):
        page.locator(".pz-root").get_by_role("button", name="Undo", exact=True).click()
        page.wait_for_timeout(300)
    assert zone() == before, zone()

    photo = io.BytesIO()
    Image.new("RGB", (900, 600), "#3388ff").save(photo, format="PNG")
    image.click()
    pictures = page.get_by_role("dialog", name="Choose a picture")
    expect(pictures.locator(".pz-item").first).to_be_visible()
    pictures.get_by_label("Picture file to upload").set_input_files(
        {"name": "Team photo.png", "mimeType": "image/png", "buffer": photo.getvalue()})
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].content === 'image'")
    act = zone()["acts"][0]
    assert act["media"].startswith("upload_team_photo_") and (act["start"], act["end"]) == (0, 60), act
    expect(image).to_have_attribute("aria-pressed", "true")
    expect(video).to_have_attribute("aria-pressed", "false")
    expect(row).to_contain_text("team photo")
    page.wait_for_function("document.querySelector('.pz-media img').naturalWidth > 0")
    for control in (video, image, row.get_by_role("button", name="Change"), row.get_by_label("Fit")):
        assert control.bounding_box()["height"] >= 43.5
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")

    # The show length follows in Animate and in the Timeline: a whole-show picture grows and shrinks with it.
    button("Animate").click()
    for seconds in ("90", "20"):
        page.get_by_label("Show duration (s)").fill(seconds)
        page.get_by_label("Show duration (s)").dispatch_event("change")
        page.wait_for_function("s => App.state.show.duration === s && App.state.show.outputs[0].zones[0].acts[0].end === s",
                               arg=int(seconds))
    button("Shape & content").click()
    page.evaluate("App.select('timeline')")
    page.locator("#p-timeline").get_by_label("Show duration in seconds").fill("45")
    page.locator("#p-timeline").get_by_label("Show duration in seconds").dispatch_event("change")
    page.wait_for_function("App.state.show.duration === 45 && App.state.show.outputs[0].zones[0].acts[0].end === 45")
    page.evaluate("App.select('proj')")

    page.locator(".pz-card").filter(has_text=re.compile("^Solid colour")).click()
    page.wait_for_function("!App.state.show.outputs[0].zones[0].acts")
    assert (zone()["mode"], zone()["color"]) == ("color", colour)
    expect(row).to_be_hidden()

    # Other acts are only replaced after asking; the Shader card starts with a good looking light shader.
    page.locator(".pz-card").filter(has_text=re.compile("^Shader")).click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].mode === 'shader'")
    assert zone()["shader"] in ("plasma_clasico", "aurora_de_tinta", "arrecife_fotonico", "marea_de_mercurio"), zone()
    show = page.request.get(url + "/api/state").json()["show"]
    acts = [{"name": "Dark", "start": 0, "end": 2, "content": "black"}]
    show["outputs"][0]["zones"][0]["acts"] = acts
    assert page.request.post(url + "/api/configure", data=show).ok
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts?.length === 1")
    page.wait_for_timeout(700)      # the editor keeps its own copy for a moment after an edit of its own
    image.click()
    pictures.locator(".pz-item").filter(has_text="circuitos").get_by_role("button").click()
    ask = page.get_by_role("dialog", name="Replace the acts?")
    ask.get_by_role("button", name="Cancel").click()
    assert zone()["acts"][0]["content"] == "black"
    image.click()
    pictures.locator(".pz-item").filter(has_text="circuitos").get_by_role("button").click()
    ask.get_by_role("button", name="Replace", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].media === 'circuitos'")
    assert (zone()["mode"], zone()["acts"][0]["end"], page.evaluate("App.state.show.duration")) == ("color", 45, 45)

    # The Media shelf replaces the whole-show picture, and its empty state offers to upload.
    page.locator(".pm-media summary").click()
    page.get_by_label("Zone media type").select_option("video")
    page.locator(".pm-tile").filter(has_text="My-loop-2").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0].media === 'My-loop-2.mp4'")
    page.get_by_label("Find zone media").fill("nothing like this")
    expect(page.locator(".pm-empty").get_by_role("button", name="Upload video")).to_be_visible()
    page.get_by_label("Find zone media").fill("")

    image.click()
    delete = pictures.get_by_role("button", name="Delete team photo")
    delete.click()
    page.get_by_role("dialog", name="Delete picture?").get_by_role("button", name="Delete picture").click()
    expect(delete).to_have_count(0)
    pictures.get_by_role("button", name="Close").click()
    assert page.request.post(url + "/api/configure", data=previous).ok
    page.reload()


def test_zone_chart(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 10, "outputs": [{"zones": [
        {"name": "Wall", "points": [[.1, .2], [.4, .2], [.4, .6], [.1, .6]]},
        {"name": "Door", "points": [[.6, .2], [.9, .2], [.9, .6], [.6, .6]]},
    ]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Project zone chart", exact=True).click()
    expect(page.locator(".pj-chart")).to_contain_text("Wall")
    page.get_by_role("button", name="Next zone", exact=True).click()
    expect(page.locator(".pj-chart")).to_contain_text("Door")
    page.get_by_role("button", name="Previous zone", exact=True).click()
    expect(page.locator(".pj-chart")).to_contain_text("Wall")
    page.get_by_role("button", name="Finish zone chart", exact=True).click()
    expect(page.locator(".pj-chart")).to_be_hidden()
    page.get_by_role("button", name="Project zone chart", exact=True).click()
    expect(page.locator(".pj-chart")).to_contain_text("Wall")
    page.get_by_role("button", name="Perform mode", exact=True).click()
    page.wait_for_function("App.state.zoneCalibration === null")
    page.get_by_role("button", name="Perform mode", exact=True).click()
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_frame_times(page):
    """Frame, then content in one press; dragging a frame bar, editing its draw-in and undoing it."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 60, "outputs": [{"zones": [
        {"name": "Door", "mode": "color", "color": "#2277ff", "points": [[.1, .2], [.4, .2], [.4, .8], [.1, .8]]},
    ]}]}).ok
    assert page.request.post(url + "/api/transport", data={"action": "stop"}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Animate", exact=True).click()
    zone = "App.state.show.outputs[0].zones[0]"
    page.get_by_role("button", name="Frame, then content", exact=True).click()
    page.wait_for_function(f"{zone}.frame?.times.length === 1 && {zone}.acts?.length === 2")
    made = page.evaluate(zone)
    assert made["frame"]["times"] == [{"start": 0, "end": 12, "drawIn": 2, "drawOut": 1.5}], made["frame"]
    assert made["frame"]["color"] != "#2277ff" and made["frame"]["outline"]["style"] == "solid"   # seen over the fill
    assert [(act["content"], act["start"], act["end"], act["fadeIn"], act["fadeOut"]) for act in made["acts"]] == [
        ("black", 0, 4, 0, 1.5), ("black", 10.5, 60, 1.5, 0)], made["acts"]
    expect(page.get_by_label("Draw in (s)")).to_have_value("2")
    bar, track = page.locator(".za-time"), page.locator(".za-framelane .za-line")
    bar.scroll_into_view_if_needed()      # on a phone the bar can sit under the fixed bottom rail
    box, width = bar.bounding_box(), track.bounding_box()["width"]
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    assert page.evaluate("([x, y]) => document.elementFromPoint(x, y)?.closest('.za-time') !== null", [x, y])
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + width / 6, y, steps=6)
    page.mouse.up()
    page.wait_for_function(f"{zone}.frame.times[0].start > 8")
    moved = page.evaluate(f"{zone}.frame.times[0]")
    assert round(moved["end"] - moved["start"], 2) == 12 and moved["drawIn"] == 2, moved
    draw_in = page.get_by_label("Draw in (s)")
    draw_in.fill("3")
    draw_in.press("Tab")
    page.wait_for_function(f"{zone}.frame.times[0].drawIn === 3")
    def undo():                                                    # Ctrl+Z is ignored inside a number field
        page.evaluate("document.activeElement.blur()")
        page.keyboard.press("Control+z")
    undo()
    page.wait_for_function(f"{zone}.frame.times[0].drawIn === 2")
    expect(draw_in).to_have_value("2")
    undo()                                                         # the drag
    page.wait_for_function(f"{zone}.frame.times[0].start === 0")
    undo()                                                         # the whole sequence, frame and acts, at once
    page.wait_for_function(f"!{zone}.frame && !{zone}.acts")
    expect(page.locator(".za-framelane")).to_have_count(0)
    page.get_by_role("button", name="Frame, then content", exact=True).click()
    page.wait_for_function(f"{zone}.frame?.times.length === 1")
    duration = page.get_by_label("Show duration (s)")
    page.evaluate(f"App.post('/api/configure', {{...App.show(), outputs: App.show().outputs.map(output => "
                  "({...output, zones: output.zones.map(zone => ({...zone, acts: []}))}))})")
    page.wait_for_function(f"!{zone}.acts")
    duration.fill("11")                                            # the frame time ends at 12
    duration.press("Tab")
    expect(duration).to_have_value("60")
    page.get_by_role("button", name="Always lit", exact=True).click()
    page.wait_for_function(f"{zone}.frame.times.length === 0")
    expect(page.locator(".za-time")).to_have_text("Always lit")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    # Every zone, one after another: staggered from left to right in one undo step.
    row = lambda x: {"name": f"Window {x}", "mode": "color", "points": [[x, .2], [x + .2, .2], [x + .2, .6], [x, .6]]}
    assert page.request.post(url + "/api/configure", data={"duration": 60, "outputs": [{"zones": [row(.7), row(.1), row(.4)]}]}).ok
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Animate", exact=True).click()
    page.get_by_label("Every zone, one after another").check()
    page.locator(".za-sequence").get_by_label("Delay (s)").fill("1")
    page.get_by_role("button", name="Frame, then content", exact=True).click()
    page.wait_for_function("JSON.stringify(App.state.show.outputs[0].zones.map(z => z.frame?.times[0].start)) === '[2,0,1]'")
    undo()
    page.wait_for_function("App.state.show.outputs[0].zones.every(z => !z.frame && !z.acts)")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_drawing_and_fingers(page):
    """Undo while drawing takes back the last point only; two fingers and a quick swipe never move a zone."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    square = [[.3, .3], [.7, .3], [.7, .7], [.3, .7]]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        {"name": "Window", "mode": "color", "points": square}]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    canvas = page.get_by_label("Projector contour editor")
    root = page.locator(".pz-root")
    zones = lambda: page.evaluate("App.state.show.outputs[0].zones")
    cdp = page.context.new_cdp_session(page)

    def touch(kind, *points):
        cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i}
                                                                            for i, (x, y) in enumerate(points)]})

    def at(x, y):
        box = canvas.bounding_box()
        return box["x"] + x * box["width"], box["y"] + y * box["height"]

    # Drawing: the Undo button and Ctrl+Z take back a point, and the finished zone stays.
    canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
    page.get_by_role("button", name="Draw zone").click()
    canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
    remove = root.get_by_role("button", name="Remove last point")
    expect(remove).to_be_disabled()
    expect(root.get_by_role("button", name="Undo", exact=True)).to_be_hidden()
    for point in ((.05, .05), (.2, .05), (.2, .2)):
        page.touchscreen.tap(*at(*point))
    close = page.get_by_role("button", name="Close contour")
    expect(close).to_be_enabled()
    remove.click()
    expect(close).to_be_disabled()
    for _ in range(4):
        page.keyboard.press("Control+z")
    expect(remove).to_be_disabled()
    page.wait_for_timeout(300)
    assert [z["name"] for z in zones()] == ["Window"] and zones()[0]["points"] == square, zones()
    page.get_by_role("button", name="Cancel", exact=True).click()

    # Two fingers zoom the view; neither moves the zone, not even the one that already had moved it.
    canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
    first, second = at(.45, .5), at(.55, .5)
    touch("touchStart", first)
    touch("touchMove", (first[0] - 20, first[1]))
    touch("touchStart", (first[0] - 20, first[1]), second)
    for step in range(1, 7):
        touch("touchMove", (first[0] - 20 - 8 * step, first[1]), (second[0] + 8 * step, second[1]))
        page.wait_for_timeout(20)
    touch("touchEnd")
    expect(page.get_by_role("button", name="Reset zoom")).not_to_have_text("100%")
    page.wait_for_timeout(500)
    assert zones()[0]["points"] == square, zones()
    page.get_by_role("button", name="Reset zoom").click()

    # A quick swipe up over the zone scrolls the page and leaves the zone where it was.
    canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
    top = canvas.bounding_box()["y"]
    start = at(.5, .65)
    touch("touchStart", start)
    for step in range(1, 9):
        touch("touchMove", (start[0], start[1] - 25 * step))
        page.wait_for_timeout(16)
    touch("touchEnd")
    page.wait_for_timeout(600)
    assert zones()[0]["points"] == square, zones()
    assert canvas.bounding_box()["y"] < top - 50, "the swipe did not scroll the page"
    # A finger that moves it on purpose still does.
    canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
    start = at(.5, .5)
    touch("touchStart", start)
    page.wait_for_timeout(200)
    for step in range(1, 7):
        touch("touchMove", (start[0], start[1] + 5 * step))
        page.wait_for_timeout(40)
    touch("touchEnd")
    page.wait_for_function("y => App.state.show.outputs[0].zones[0].points[0][1] > y + .05", arg=square[0][1])
    # Under the canvas and on the keyboard: copy and delete at once, with the way back in the notice.
    count = lambda n: page.wait_for_function("n => App.state.show.outputs[0].zones.length === n", arg=n)
    expect(canvas).to_be_visible()
    page.keyboard.press("Control+d")
    count(2)
    page.keyboard.press("Delete")
    count(1)
    page.locator("#toasts").get_by_role("button", name="Undo").click()
    count(2)
    root.get_by_role("button", name="Delete", exact=True).click()
    count(1)
    name = page.get_by_label("Name", exact=True)                  # typing in a field deletes text, not zones
    name.click()
    page.keyboard.press("Backspace")
    page.wait_for_timeout(300)
    assert len(zones()) == 1
    root.get_by_role("button", name="What it shows").click()
    expect(root.get_by_role("heading", name="What it shows")).to_be_in_viewport()
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_move_all(page):
    """Move all, from the Zones view and from the notice in the projector layout; the background stays."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    full = [[0, 0], [1, 0], [1, 1], [0, 1]]
    square = [[.3, .3], [.7, .3], [.7, .7], [.3, .7]]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        {"name": "Wall", "mode": "color", "points": full}, {"name": "Window", "mode": "color", "points": square}]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    root = page.locator(".pz-root")
    left = lambda: page.evaluate("App.state.show.outputs[0].zones[1].points[0][0]")
    root.get_by_role("button", name="Move all", exact=True).click()
    pad = root.get_by_role("group", name="Move all zones")
    pad.get_by_role("button", name="Right", exact=True).click()
    page.wait_for_function("Math.abs(App.state.show.outputs[0].zones[1].points[0][0] - .302) < 1e-6")
    assert page.evaluate("App.state.show.outputs[0].zones[0].points") == full
    root.get_by_role("button", name="Undo", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones[1].points[0][0] === .3")
    root.get_by_role("button", name="Done moving").click()
    expect(pad).to_be_hidden()
    page.get_by_role("button", name="Projector layout", exact=True).click()
    notice = page.locator(".pj-zoned")
    expect(notice).to_contain_text("do not move them")
    notice.get_by_role("button", name="Move all zones").click()
    expect(pad).to_be_visible()
    pad.get_by_role("button", name="Small steps").click()
    pad.get_by_role("button", name="Left", exact=True).click()
    page.wait_for_function("Math.abs(App.state.show.outputs[0].zones[1].points[0][0] - .285) < 1e-6")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert left() < .3
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_box(page):
    """A many-point shape shows a box: its corner resizes it and "Edit points" brings the dots back."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    round_window = [[round(.4 + .1 * math.cos(i * math.pi / 6), 4), round(.4 + .15 * math.sin(i * math.pi / 6), 4)]
                    for i in range(12)]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        {"name": "Round window", "mode": "color", "points": round_window}]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    canvas = page.get_by_label("Projector contour editor")
    root = page.locator(".pz-root")
    zones = lambda: page.evaluate("App.state.show.outputs[0].zones")
    edit = root.get_by_role("button", name="Edit points", exact=True)
    expect(edit).to_be_visible()

    def drag(from_x, from_y, dx, dy):
        canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
        box = canvas.bounding_box()
        page.mouse.move(box["x"] + from_x * box["width"], box["y"] + from_y * box["height"])
        page.mouse.down()
        page.mouse.move(box["x"] + (from_x + dx) * box["width"], box["y"] + (from_y + dy) * box["height"], steps=5)
        page.mouse.up()

    drag(.5, .55, .2, .1)                                                    # the corner of its box
    page.wait_for_function("Math.max(...App.state.show.outputs[0].zones[0].points.map(p => p[0])) > .68")
    points = zones()[0]["points"]
    assert len(points) == 12 and abs(min(p[0] for p in points) - .3) < .002 and abs(min(p[1] for p in points) - .25) < .002
    assert abs(max(p[1] for p in points) - .65) < .02
    root.get_by_role("button", name="Undo", exact=True).click()
    page.wait_for_function("Math.max(...App.state.show.outputs[0].zones[0].points.map(p => p[0])) < .51")
    edit.click()
    drag(.5, .4, .1, 0)                                                      # one dot, on the right
    page.wait_for_function("App.state.show.outputs[0].zones[0].points[0][0] > .57")
    assert zones()[0]["points"][3] == round_window[3]
    root.get_by_role("button", name="Done with points", exact=True).click()
    expect(edit).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_same_content(page):
    """One press gives the other windows, or every surface, what the selected zone shows, and Undo takes it back."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    zone = lambda name, x, color: {"name": name, "mode": "color", "color": color,
                                   "points": [[x, .3], [x + .18, .3], [x + .18, .7], [x, .7]]}
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        zone("Window 1", .05, "#ff0000"), zone("Window 2", .3, "#00ff00"), zone("Door", .55, "#0000ff"),
        zone("Window 3", .77, "#00ff00")]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    root = page.locator(".pz-root")
    colours = lambda: page.evaluate("App.state.show.outputs[0].zones.map(z => z.color)")
    root.get_by_role("button", name="Use this on all windows", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones[3].color === '#ff0000'")
    assert colours() == ["#ff0000", "#ff0000", "#0000ff", "#ff0000"]
    notice = page.locator(".toast").filter(has_text="2 zones now show")
    notice.get_by_role("button", name="Undo").click()
    page.wait_for_function("App.state.show.outputs[0].zones[3].color === '#00ff00'")
    root.get_by_role("button", name="Use this on all zones", exact=True).click()
    page.wait_for_function("App.state.show.outputs[0].zones[2].color === '#ff0000'")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_canvas_editing(page):
    """Finger and mouse on the zone canvas: a drag moves, a press on the line adds a dot, Undo is at hand, split with gaps."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    small = [[.1, .2], [.28, .2], [.28, .6], [.1, .6]]                       # about 60 x 75 px on a phone
    wall = [[.45, .2], [.95, .2], [.95, .8], [.45, .8]]
    assert page.request.post(url + "/api/configure", data={"duration": 8, "outputs": [{"zones": [
        {"name": "Window", "mode": "color", "points": small}, {"name": "Wall", "mode": "color", "points": wall}]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    canvas = page.get_by_label("Projector contour editor")
    root = page.locator(".pz-root")
    zones = lambda: page.evaluate("App.state.show.outputs[0].zones")
    until = lambda script, arg=None: page.wait_for_function("arg => { const z = App.state.show.outputs[0].zones; return " +
                                                            script + "; }", arg=arg)
    undo = root.get_by_role("button", name="Undo", exact=True)
    expect(undo).to_be_visible()
    cdp = page.context.new_cdp_session(page)

    def touch(kind, point=None):
        cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": point[0], "y": point[1]}] if point else []})

    def at(x, y, dx=0, dy=0):
        canvas.evaluate("node => node.scrollIntoView({block: 'center'})")
        box = canvas.bounding_box()
        return box["x"] + x * box["width"] + dx, box["y"] + y * box["height"] + dy

    def size(points):
        return [round(max(p[axis] for p in points) - min(p[axis] for p in points), 4) for axis in (0, 1)]

    def drag(start, dx, dy, pause=0):
        touch("touchStart", start)
        for step in range(1, 7):
            touch("touchMove", (start[0] + dx * step / 6, start[1] + dy * step / 6))
            page.wait_for_timeout(pause if step == 3 else 20)
        touch("touchEnd")

    # From just inside its edge, a finger drags the small zone without deforming it, and Undo takes it all back at once.
    drag(at(.1, .4, 4), 40, 0, pause=600)
    until("z[0].points[0][0] > .15")
    moved = zones()[0]["points"]
    assert len(moved) == 4 and size(moved) == size(small), moved
    undo.click()
    until("JSON.stringify(z[0].points) === JSON.stringify(arg)", small)
    redo = root.get_by_role("button", name="Redo", exact=True)
    expect(redo).to_be_enabled()
    # A tap on the line changes nothing: not even the Redo that is waiting.
    touch("touchStart", at(.1, .4))
    touch("touchEnd")
    page.wait_for_timeout(400)
    assert zones()[0]["points"] == small and page.evaluate("App.state.history.redo")
    # A long press on the line adds a dot.
    touch("touchStart", at(.19, .2))
    page.wait_for_timeout(750)
    touch("touchEnd")
    until("z[0].points.length === 5")
    undo.click()
    until("z[0].points.length === 4")
    # A finger that moves cancels the long press.
    drag(at(.19, .2), 0, 30, pause=700)
    until("z[0].points[0][1] > .25")
    assert len(zones()[0]["points"]) == 4
    undo.click()
    until("z[0].points[0][1] === .2")
    # With a mouse a click on the line adds the dot; a drag from the line moves.
    page.mouse.click(*at(.1, .4))
    until("z[0].points.length === 5")
    undo.click()
    until("z[0].points.length === 4")
    start = at(.1, .4)
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + 30, start[1], steps=5)
    page.mouse.up()
    until("z[0].points[0][0] > .15")
    assert len(zones()[0]["points"]) == 4
    undo.click()
    until("z[0].points[0][0] === .1")
    # Undo pressed while the last move is still on its way takes back that move, not the edit before it.
    page.evaluate("""() => { const real = window.realFetch = window.fetch; window.fetch = async (path, options) => {
        if (path === '/api/output') await new Promise(done => setTimeout(done, 300));
        return real(path, options); }; }""")
    canvas.press("Shift+ArrowRight")
    page.keyboard.press("Control+z")
    page.wait_for_timeout(900)
    page.evaluate("() => { window.fetch = window.realFetch; }")      # in braces: a function that comes back is called
    left = page.request.get(url + "/api/state").json()["show"]["outputs"][0]["zones"]
    assert [zone["name"] for zone in left] == ["Window", "Wall"] and left[0]["points"] == small, left

    # Arrow keys move the whole zone and stop at the edge of the picture.
    canvas.press("Shift+ArrowDown")
    until("Math.abs(z[0].points[0][1] - .2 - 10 / 360) < 1e-6 && Math.abs(z[0].points[2][1] - .6 - 10 / 360) < 1e-6")
    for _ in range(8):
        canvas.press("Shift+ArrowLeft")
    until("z[0].points[0][0] === 0 && Math.abs(z[0].points[1][0] - .18) < 1e-6")
    canvas.press("]")                          # one dot
    canvas.press("Shift+ArrowRight")
    until("z[0].points[0][0] > 0 && Math.abs(z[0].points[1][0] - .18) < 1e-6")
    canvas.press("Escape")                     # the whole zone again
    canvas.press("Shift+ArrowRight")
    until("Math.abs(z[0].points[1][0] - .18 - 10 / 640) < 1e-6")

    # Split with a gap: previewed on the canvas, 12 projector pixels between tiles, and the notice undoes it.
    page.get_by_role("button", name="Wall", exact=True).click()
    root.get_by_text("Split into grid", exact=True).click()
    root.get_by_label("Gap (px)").fill("500")
    expect(root.get_by_text("thinner than 4 px", exact=False)).to_be_visible()
    root.get_by_label("Gap (px)").fill("12")
    root.get_by_role("button", name="4 × 2", exact=True).click()
    until("z.length === 9")
    tiles = [zone["points"] for zone in zones()[1:]]
    width, height = page.evaluate("[App.state.performance.projectionWidth, App.state.performance.projectionHeight]")
    assert abs((tiles[1][0][0] - tiles[0][1][0]) * width - 12) < .1, tiles[:2]
    assert abs((tiles[4][0][1] - tiles[0][3][1]) * height - 12) < .1, tiles[4]
    assert tiles[0][0] == wall[0] and tiles[7][2] == wall[2]
    notice = page.locator("#toasts .toast").filter(has_text="Split into 4 × 2")
    notice.get_by_role("button", name="Undo").click()
    until("z.length === 2")
    # Deleting a zone offers the same.
    root.get_by_role("button", name="Delete", exact=True).click()
    until("z.length === 1")
    page.locator("#toasts").get_by_role("button", name="Undo").click()
    until("z.length === 2")

    # Undo stays in reach in the Animate tab and in the focus view; the projector layout has its own.
    for name in ("Animate", "Shape & content"):
        root.get_by_role("button", name=name, exact=True).click()
        expect(undo).to_be_visible()
    page.get_by_role("button", name="Expand", exact=True).click()
    expect(undo).to_be_visible()
    page.get_by_role("button", name="Exit focus", exact=True).click()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    page.get_by_role("button", name="Projector layout", exact=True).click()
    expect(page.locator("#p-proj").get_by_role("button", name="Undo", exact=True)).to_have_count(1)
    # There, dragging a corner is one undo step too, even with a pause halfway. The picture starts 18 px inside.
    corner = lambda: page.evaluate("App.state.show.outputs[0].corners[0]")
    layout = page.locator(".pj-cv canvas")
    layout.evaluate("node => node.scrollIntoView({block: 'center'})")
    box, before = layout.bounding_box(), corner()
    page.mouse.move(box["x"] + 18, box["y"] + 18)
    page.mouse.down()
    for step in (10, 25, 40):
        page.mouse.move(box["x"] + 18 + step, box["y"] + 18 + step / 2, steps=3)
        page.wait_for_timeout(500)
    page.mouse.up()
    page.wait_for_function("before => App.state.show.outputs[0].corners[0][0] > before + .05", arg=before[0])
    page.locator("#p-proj").get_by_role("button", name="Undo", exact=True).click()
    page.wait_for_function("before => JSON.stringify(App.state.show.outputs[0].corners[0]) === JSON.stringify(before)", arg=before)
    page.get_by_role("button", name="Zones", exact=True).click()
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_frames(page):
    """One click frames a surface; its look, then the same frame on three zones left to right, undone in one step."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    square = lambda x: [[x, .3], [x + .2, .3], [x + .2, .7], [x, .7]]
    assert page.request.post(url + "/api/configure", data={"duration": 20, "outputs": [{"zones": [
        {"name": name, "mode": mode, "color": "#ffad57", "points": square(x)}
        for name, mode, x in (("Left", "color", .08), ("Middle", "mask", .4), ("Right", "color", .72))
    ]}]}).ok
    page.locator('#rail button[aria-label="Projection"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    section = page.locator(".pz-fr")
    frames = lambda: page.evaluate("App.state.show.outputs[0].zones.map(z => z.frame || null)")
    count = lambda n: page.wait_for_function(f"App.state.show.outputs[0].zones.filter(z => z.frame).length === {n}")

    section.get_by_role("button", name="Add frame").click()
    count(1)
    frame = frames()[0]
    assert (frame["color"], frame["offset"], frame["outline"]["style"], frame["times"]) == ("#4eeaff", 0, "chase", [])
    expect(page.get_by_role("img", name="Has a frame")).to_have_count(1)
    section.get_by_role("group", name="Frame look").get_by_role("button", name="Contour loop").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].frame.outline.style === 'trace'")
    for label, value, path, expected in (("Frame color", "#ff0080", "color", "'#ff0080'"),
                                         ("Distance from edge (px)", "-12", "offset", "-12"),
                                         ("Frame brightness", "80", "level", "0.8")):
        control = section.get_by_label(label)
        control.fill(value)
        control.dispatch_event("change")
        page.wait_for_function(f"App.state.show.outputs[0].zones[0].frame.{path} === {expected}")
    # A change of content keeps the frame.
    page.get_by_role("group", name="Content").get_by_role("button", name="Gradient").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].mode === 'gradient'")
    assert frames()[0]["offset"] == -12

    section.get_by_text("Frame several zones").click()
    section.get_by_role("button", name="None", exact=True).click()
    expect(section.get_by_role("button", name="Apply to 0 zones")).to_be_disabled()
    section.get_by_role("button", name="All", exact=True).click()
    expect(section.get_by_label("Delay (s)")).to_be_hidden()
    section.get_by_label("Light up").select_option("left")
    section.get_by_label("Delay (s)").fill("0.5")
    section.get_by_role("button", name="Apply to 3 zones").click()
    count(3)
    made = frames()
    assert [f["outline"]["phase"] for f in made] == [0, .825, .65], made     # trace at .35 loops/s, .5 s apart
    assert {(f["color"], f["offset"], f["level"]) for f in made} == {("#ff0080", -12, .8)}
    expect(page.locator("#toasts")).to_contain_text("Frame on 3 zones: left to right")
    page.keyboard.press("Control+z")
    count(1)
    assert frames()[1:] == [None, None] and frames()[0]["outline"]["phase"] == 0 and frames()[0]["offset"] == -12
    page.keyboard.press("Control+Shift+z")
    count(3)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    short = page.evaluate("""() => [...document.querySelectorAll('.pz-fr :is(button,select,input:not([type=checkbox]),summary,.pz-fr-chip)')]
      .filter(node => node.offsetParent && node.getBoundingClientRect().height < 43.5).map(node => node.outerHTML.slice(0, 90))""")
    assert not short, short
    # Perform mode refuses the edit like any other.
    page.get_by_role("button", name="Perform mode", exact=True).click()
    page.evaluate("[...document.querySelectorAll('.pz-fr button')].find(b => b.textContent === 'Remove frames').click()")
    page.wait_for_timeout(300)
    assert all(frames())
    page.get_by_role("button", name="Perform mode", exact=True).click()
    page.locator('#rail button[aria-label="Projection"]').click()     # Perform mode goes back to the Desk
    section.get_by_role("button", name="Remove frames").click()
    count(0)
    expect(page.get_by_role("img", name="Has a frame")).to_have_count(0)
    section.get_by_role("button", name="Add frame").click()
    count(1)
    section.get_by_role("button", name="Remove frame", exact=True).click()
    count(0)
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_create_event(page):
    """The Create event wizard from an empty show to a saved project, one step after the other."""
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"name": "Untitled", "duration": 60}).ok
    page.evaluate("try { localStorage.removeItem('desk.wizard') } catch (_) {}")
    page.locator('#rail button[aria-label="Create event"]').click()
    step = lambda name: page.locator(f'#p-guide li.wz-step[data-step="{name}"]')
    is_open = re.compile(r"\bopen\b")
    expect(step("event")).to_have_class(is_open)
    page.fill("#wz-name", "Full run")
    page.click("#wz-new")
    page.wait_for_function("App.state.show.name === 'Full run'")
    expect(step("projector")).to_have_class(is_open)
    page.click("#wz-fit")
    expect(step("zones")).to_have_class(is_open)
    page.click("#wz-nozones")
    expect(step("looks")).to_have_class(is_open)
    page.click("#wz-save-scene")
    page.wait_for_function("App.state.show.scenes.length === 1 && App.state.show.cues.length === 1")
    expect(step("looks")).to_have_class(is_open)  # stays open: more scenes can follow
    page.click('li.wz-step[data-step="looks"] .wz-next')
    expect(step("animate")).to_have_class(is_open)
    page.click("#wz-skip")
    expect(step("save")).to_have_class(is_open)
    expect(page.locator("#wz-project")).to_have_value("Full run")
    page.click("#wz-save")
    page.wait_for_function("(App.state.projects || []).includes('Full run')")
    expect(page.locator("#p-guide .wz-progress")).to_contain_text("5 of 5")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    page.evaluate("try { localStorage.removeItem('desk.wizard') } catch (_) {}")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_projection_cues(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    fixture = {"duration": 6, "projectionCues": [
        {"id": "first", "name": "First", "time": 1.25},
        {"id": "second", "name": "Second", "time": 3},
    ]}
    assert page.request.post(url + "/api/configure", data=fixture).ok
    assert page.request.post(url + "/api/transport", data={"action": "stop"}).ok
    page.get_by_role("button", name="Projection", exact=True).click()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Animate", exact=True).click()

    page.get_by_text("Cues and output monitor", exact=True).click()
    controls = page.locator(".za .zc")
    expect(controls.get_by_label("Hold for next GO")).to_be_checked()
    controls.get_by_role("button", name="Add cue at playhead").click()
    expect(controls.get_by_label("Cue time (s)")).to_have_value("0")
    controls.get_by_label("Cue name").fill("Stage reveal")
    controls.get_by_label("Cue time (s)").fill("0.5")
    controls.get_by_role("button", name="Save cue").click()
    page.wait_for_function("""() => App.state.show.projectionCues.some(c => c.name === 'Stage reveal' && c.time === .5)""")
    ident = page.evaluate("App.state.show.projectionCues.find(c => c.name === 'Stage reveal').id")
    controls.get_by_label("Armed projection cue").select_option(ident)
    page.wait_for_function("id => App.state.zoneCues.armed === id", arg=ident)
    controls.get_by_role("button", name="GO projection cue").click()
    page.wait_for_function("""() => {
      const {playing, position, zoneCues} = App.state;
      return !playing && position < 1.25 && position > 1.24 && zoneCues.holding && zoneCues.armed === 'first';
    }""")

    page.get_by_role("button", name="Perform mode", exact=True).click()
    live = page.locator(".p-mesa .zc")
    expect(live.get_by_label("Armed projection cue")).to_have_value("first")
    live.get_by_role("button", name="GO projection cue").click()
    page.wait_for_function("App.state.zoneCues.last === 'first' && App.state.zoneCues.armed === 'second'")
    page.get_by_role("button", name="Perform mode", exact=True).click()
    assert page.request.post(url + "/api/transport", data={"action": "stop"}).ok
    assert page.request.post(url + "/api/configure", data=previous).ok


def capturar(browser, url, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for suffix, width, height in (("", 1440, 960), ("-movil", 390, 844)):
        page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=bool(suffix))
        page.add_init_script(FULL_VIEW)
        page.request.post(url + "/api/update", data={
            "deckA": "neon", "deckB": "object", "mix": .32, "text": "Mesa VJ"
        })
        page.goto(url + "/#mesa")
        toggle = page.get_by_role("button", name="Output monitor")
        if toggle.get_attribute("aria-pressed") == "false":
            toggle.click()
        expect(page.get_by_role("img", name="Projection output")).to_be_visible()
        page.screenshot(path=folder / f"mesa{suffix}.png", animations="disabled")
        if not suffix:
            page.get_by_role("button", name="Library", exact=True).click()
            page.wait_for_function("document.querySelector('.lib-banner img')?.naturalWidth === 320")
            page.screenshot(path=folder / "biblioteca.png", animations="disabled")
        page.close()


def probar_monitor(page):
    toggle = page.get_by_role("button", name="Output monitor")
    image = page.get_by_role("img", name="Projection output")
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(image).to_be_hidden()
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(image).to_be_visible()
    page.wait_for_function("localStorage.getItem('desk.monitor') === '1'")  # remembered for the next visit
    page.wait_for_function("document.querySelector('.mesa-preview-img').naturalWidth === 320")
    previous_src = image.get_attribute("src")
    page.wait_for_function(
        "last => document.querySelector('.mesa-preview-img').getAttribute('src') !== last",
        arg=previous_src,
    )
    assert maximo_jpeg(page) > 30
    page.locator("#bo").click()
    expect(page.locator("#bo")).to_contain_text("BLACKOUT")
    for _ in range(20):
        if maximo_jpeg(page) <= 2:
            break
        time.sleep(.05)
    else:
        raise AssertionError("The monitor does not show the blackout")
    page.locator("#bo").click()
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(image).to_be_hidden()
    page.wait_for_function("localStorage.getItem('desk.monitor') === '0'")


def estado(page):
    return page.request.get(page.url.split("#")[0].rstrip("/") + "/api/state").json()


def abrir_grupo(page, name):
    """Open a collapsed section of the Desk (sections for sources that no deck uses start collapsed)."""
    details = page.locator(f'details[data-group="{name}"]')
    if details.get_attribute("open") is None:
        details.locator("summary").click()
    expect(details).to_have_attribute("open", "")


def probar_controles(page):
    for key, value in (("deckA", "grid"), ("deckB", "text"), ("model", "icosphere"), ("ch0", "ninguno")):
        if key == "ch0":
            abrir_grupo(page, "Channels")  # no deck uses a shader any more, so its channels start collapsed
        control = page.locator(f'[data-key="{key}"] select')
        with page.expect_response(lambda r: r.url.endswith("/api/update") and r.request.method == "POST"):
            control.select_option(value)
        page.wait_for_function(
            "([key, value]) => App.state.values[key] === value", arg=[key, value],
        )
        assert estado(page)["values"][key] == value
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        page.get_by_label("Title", exact=True).fill("Live test")
    page.wait_for_function("App.state.values.text === 'Live test'")
    assert estado(page)["values"]["text"] == "Live test"
    fader = page.get_by_label("Text depth", exact=True)
    fader.focus()
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        fader.press("ArrowRight")
    page.wait_for_function("App.state.values.depth > .25")
    assert estado(page)["values"]["depth"] > .25
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        page.get_by_label("Typography", exact=True).select_option("serif")
    assert estado(page)["values"]["font"] == "serif"
    page.get_by_role("button", name="Triggers", exact=True).click()
    page.get_by_role("button", name="+ New rule").click()
    page.wait_for_function("App.state.show.triggers.length === 1")
    assert len(estado(page)["show"]["triggers"]) == 1


def probar_directo(page):
    direct = page.get_by_role("button", name="Perform mode")
    direct.click()
    expect(direct).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("button", name="Triggers", exact=True)).to_be_disabled()
    expect(page.get_by_label("Title", exact=True)).to_be_hidden()
    mix = page.get_by_label("Mix", exact=True)
    expect(mix).to_be_visible()
    mix.focus()
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        mix.press("ArrowRight")
    page.wait_for_function("App.state.values.mix > 0")
    assert estado(page)["values"]["mix"] > 0

    direct.focus()
    page.keyboard.press("b")
    expect(page.locator("#bo")).to_contain_text("BLACKOUT")
    expect(page.locator("#bo")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("b")
    expect(page.locator("#bo")).to_contain_text("LIVE")
    expect(page.locator("#bo")).to_have_attribute("aria-pressed", "false")
    page.evaluate("document.activeElement.blur()")
    playing = page.evaluate("App.state.playing")
    with page.expect_response(lambda r: r.url.endswith("/api/transport")):
        page.keyboard.press(" ")
    page.wait_for_function("p => App.state.playing !== p", arg=playing)
    with page.expect_response(lambda r: r.url.endswith("/api/transport")):
        page.keyboard.press(" ")
    page.wait_for_function("p => App.state.playing === p", arg=playing)
    page.keyboard.press("Alt+3")
    assert page.evaluate("App.current") == "scenes"  # in Perform: Play, Desk, Scenes
    page.keyboard.press("Alt+2")
    assert page.evaluate("App.current") == "mesa"
    direct.click()
    expect(direct).to_have_attribute("aria-pressed", "false")
    expect(page.get_by_role("button", name="Triggers", exact=True)).to_be_enabled()
    expect(page.get_by_label("Title", exact=True)).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 640})
    for selector in ("#bo", "#direct"):
        box = page.locator(selector).bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 320
        assert box["height"] >= 44


def probar_shell(browser, url):
    """The application shell: grouped rail, project name and Save, search palette, shared dialogs, toasts, banner."""
    ignorar = ("Failed to load resource", "net::ERR")
    errores = []

    def abrir(size, mobile=False, view=None, ruta=""):
        context = browser.new_context(viewport=size, is_mobile=mobile, has_touch=mobile)
        if view:
            context.add_init_script("try { localStorage.setItem('desk.view', '%s') } catch (_) {}" % view)
        page = context.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror", lambda error: errores.append(str(error)))
        page.on("console", lambda m: errores.append(m.text) if m.type == "error" and not any(i in m.text for i in ignorar) else None)
        page.goto(url + "/" + ruta, wait_until="domcontentloaded")
        page.wait_for_function("typeof App !== 'undefined' && App.state && App.current")
        return page

    desktop = {"width": 1440, "height": 900}
    labels = "[...document.querySelectorAll('.rail-group:not([hidden]) .rail-label')].map(e => e.textContent)"
    # --- rail: grouped by the job to do; the advanced groups only in the advanced view; a deep link wins
    page = abrir(desktop)
    assert page.evaluate("App.current") == "play"
    assert page.evaluate(labels) == ["Start", "Build", "Connect"]
    # Every panel injects its own styles into the page: none may leave a primary button hard to read (WCAG AA is 4.5).
    contrast = page.evaluate("""() => {
      const light = colour => colour.match(/[\\d.]+/g).slice(0, 3)
        .map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
        .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
      return [...document.querySelectorAll('.btn.pri:not(:disabled)')].map(button => {
        const style = getComputedStyle(button), [low, high] = [style.color, style.backgroundColor].map(light).sort((a, b) => a - b);
        return [button.textContent, (high + .05) / (low + .05)]; }); }""")
    assert len(contrast) > 10 and all(ratio >= 4.5 for _, ratio in contrast), contrast
    more = page.locator(".rail-more")
    assert re.fullmatch(r"\+ Advanced \(\d+\)", more.inner_text()), more.inner_text()
    more.click()
    assert page.evaluate(labels) == ["Start", "Build", "Connect", "Live", "Advanced"]
    expect(more).to_have_text("\u2212 Hide advanced")
    page.keyboard.press("Alt+3")
    assert page.evaluate("App.current") == "mesa"        # Alt+1..9 follow the rail order
    page.evaluate("App.select('launchpad')")
    assert page.evaluate("(() => { const r = App.panels.find(p => p.id === 'launchpad').btn.getBoundingClientRect(), n = document.getElementById('rail').getBoundingClientRect(); return r.top >= n.top - 1 && r.bottom <= n.bottom + 1 })()")
    page.close()
    page = abrir(desktop, ruta="#timeline")
    assert page.evaluate("App.current") == "timeline"
    page.close()

    # --- palette, help and Perform
    page = abrir(desktop, view="all")
    page.keyboard.press("Control+k")
    expect(page.get_by_role("dialog", name="Search")).to_be_visible()
    page.keyboard.type("hue")
    expect(page.locator(".pal-row").first).to_contain_text("Hue")
    page.keyboard.press("Enter")
    page.wait_for_function("App.current === 'mesa'")
    expect(page.locator(".pal-flash")).to_have_count(1)
    page.evaluate("App.select('guide')")
    page.locator("input[type=text]").first.focus()
    page.keyboard.press("/")
    assert not page.evaluate("App.palette.isOpen")       # a single key never fires while typing
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("/")
    expect(page.get_by_role("dialog", name="Search")).to_be_visible()
    page.keyboard.type("blackout")
    page.keyboard.press("Enter")
    page.wait_for_function("App.state.values.blackout === true")
    expect(page.locator("#bo")).to_contain_text("BLACKOUT")
    expect(page.locator("#bo")).to_have_attribute("aria-pressed", "true")
    page.locator("#bo").click()
    page.wait_for_function("App.state.values.blackout === false")
    page.get_by_role("button", name="Search and commands").click()
    page.keyboard.type("keyboard shortcuts")
    page.keyboard.press("Enter")
    expect(page.locator("#help")).to_contain_text("Search: jump to a panel")
    page.keyboard.press("Control+k")
    page.keyboard.press("Escape")                         # closes the search, not the help
    expect(page.locator("#help")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#help")).to_be_hidden()
    assert re.search(r"[a-z]", page.locator("#help-btn").get_attribute("aria-label"))
    page.get_by_role("button", name="Perform mode").click()
    expect(page.locator(".toast", has_text="Perform mode on")).to_be_visible()
    page.keyboard.press("Control+k")
    page.keyboard.type("triggers")
    expect(page.locator(".pal-none")).to_be_visible()      # locked panels are not offered while performing
    page.keyboard.press("Escape")
    page.close()

    # --- project name, Save and the unsaved-changes indicator
    page = abrir(desktop)
    status = page.locator("#proj-name .pn-status")
    expect(page.locator("#proj-name .pn-name")).to_have_text("Untitled")
    expect(status).to_have_text("New show")
    page.get_by_role("button", name="Save project").click()
    dialog = page.locator("dialog.dlg[open]")
    field = dialog.get_by_label("Project name")
    field.fill("a/b")
    field.press("Enter")
    expect(dialog.locator(".dlg-error")).to_be_visible()
    field.fill("Shell check")
    field.press("Enter")
    expect(page.locator("#proj-name .pn-name")).to_have_text("Shell check")
    expect(status).to_have_text("All changes saved")
    assert "Shell check" in page.evaluate("App.state.projects")
    page.evaluate("App.set({hue: 0.123})")
    expect(status).to_have_text("Unsaved changes")
    page.get_by_role("button", name="Save project").click()    # a named project saves without asking
    expect(status).to_have_text("All changes saved")
    page.evaluate("App.set({hue: 0.9})")
    # App.set also writes the value into the local state at once and posts it 30 ms later, so ask the server:
    # reloading before the post leaves would show the saved hue and "All changes saved".
    for _ in range(100):
        if page.request.get(url + "/api/state").json()["values"]["hue"] > 0.89:
            break
        time.sleep(.05)
    else:
        raise AssertionError("The desk never received the hue change")
    page.reload()
    page.wait_for_function("App.state")
    expect(status).to_have_text("Unsaved changes")            # remembered across a reload
    page.evaluate("App.project('load', 'Shell check')")
    expect(status).to_have_text("All changes saved")
    page.close()

    # --- shared dialogs and toasts
    page = abrir(desktop)
    result = page.evaluate("""async () => {
      const out = {};
      let p = App.confirm('Delete it?', {ok: 'Delete', danger: true});
      out.danger = document.activeElement.textContent;
      document.querySelector('dialog.dlg[open] .btn.bad').click();
      out.yes = await p;
      p = App.confirm('Sure?');
      out.plain = document.activeElement.textContent;
      document.querySelector('dialog.dlg[open]').close();
      out.closed = await p;
      p = App.prompt('Scene name', {value: 'Intro', validate: t => t.length < 3 ? 'Too short' : ''});
      const d = document.querySelector('dialog.dlg[open]'), i = d.querySelector('input');
      out.value = i.value; i.value = 'ab'; d.querySelector('form').requestSubmit();
      out.error = d.querySelector('.dlg-error').textContent;
      i.value = ' abc '; d.querySelector('form').requestSubmit();
      out.text = await p;
      p = App.prompt('x'); document.querySelector('dialog.dlg[open] .btn:not(.pri)').click();
      out.cancel = await p;
      return out;
    }""")
    assert result == {"danger": "Cancel", "yes": True, "plain": "OK", "closed": False, "value": "Intro",
                      "error": "Too short", "text": "abc", "cancel": None}, result
    page.evaluate("App.toast('Boom', 'bad'); App.toast('Boom', 'bad'); App.toast('Fine')")
    expect(page.locator(".toast")).to_have_count(2)
    expect(page.locator(".toast.bad .toast-n")).to_have_text("\u00d72")
    assert page.locator(".toast.bad").get_attribute("role") == "alert"
    page.wait_for_timeout(4000)
    expect(page.locator(".toast.ok")).to_have_count(0)    # success fades, errors stay until dismissed
    page.get_by_role("button", name="Dismiss notification").click()
    expect(page.locator(".toast")).to_have_count(0)
    page.close()

    # --- phone: header fits and is touchable; the banner appears and clears
    page = abrir({"width": 390, "height": 844}, mobile=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    for selector in ("#proj-name", "#proj-save", "#search-btn", "#direct", "#bo"):
        box = page.locator(selector).bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 390 and box["height"] >= 40 and box["width"] >= 40, (selector, box)
    page.evaluate("App.toast('One'); App.toast('Two'); App.toast('Three')")
    expect(page.locator(".toast")).to_have_count(2)         # at most two on a phone, above the bottom rail
    assert page.evaluate("[...document.querySelectorAll('.toast')].every(t => t.getBoundingClientRect().bottom <= document.getElementById('rail').getBoundingClientRect().top)")
    page.locator(".toast").last.click()                    # a tap anywhere on a toast dismisses it
    expect(page.locator(".toast")).to_have_count(1)
    page.route("**/api/state", lambda route: route.abort())
    expect(page.locator("#conn-banner")).to_contain_text("Lost connection to the desk")
    page.unroute("**/api/state")
    expect(page.locator("#conn-banner")).to_be_hidden()
    page.close()
    assert not errores, errores


# Visible text of the page with less contrast than `least` against what is behind it (pictures and disabled controls apart).
LOW_CONTRAST = r"""least => {
  const brush = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = colour => { brush.clearRect(0, 0, 1, 1); brush.fillStyle = colour; brush.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = brush.getImageData(0, 0, 1, 1).data; return [r, g, b, a / 255]; };
  const over = (top, under) => [0, 1, 2].map(i => top[i] * top[3] + under[i] * (1 - top[3]));
  const light = colour => colour.slice(0, 3).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
  const bad = [];
  for (const el of (document.querySelector('dialog[open]') || document.body).querySelectorAll('*')) {
    const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join('').trim();
    if (!text || !el.offsetParent || el.closest(':disabled, svg, option, .pl-stage, .pl-tile, .ap-pic')) continue;
    const layers = []; let opacity = 1;
    for (let n = el; n; n = n.parentElement) {
      const style = getComputedStyle(n), colour = rgba(style.backgroundColor);
      opacity *= style.opacity;
      if (colour[3]) layers.push(colour);
      if (colour[3] === 1) break;
    }
    if (opacity < .5) continue;
    const back = layers.reduceRight((under, top) => over(top, under), rgba(App.ink('bg')));
    const [low, high] = [light(over(rgba(getComputedStyle(el).color), back)), light(back)].sort((a, b) => a - b);
    const ratio = (high + .05) / (low + .05);
    if (ratio < least) bad.push(`${el.className || el.tagName} "${text.slice(0, 30)}" ${ratio.toFixed(2)}`);
  }
  return bad; }"""


def test_appearance(browser, url):
    """Styles, density and fonts: chosen in the drawer, kept in the browser, readable in every style, usable on a phone."""
    errors = []

    def start(size, mobile=False):
        context = browser.new_context(viewport=size, is_mobile=mobile, has_touch=mobile)
        page = context.new_page()
        page.set_default_timeout(5000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.goto(url + "/#mesa", wait_until="domcontentloaded")
        page.wait_for_function("typeof App !== 'undefined' && App.state && App.view.btn")
        return page

    look = "({...document.documentElement.dataset})"
    original = {"style": "midnight", "density": "comfortable", "font": "auto", "size": "normal"}
    page = start({"width": 1440, "height": 900})
    save = page.locator("#proj-save")
    assert page.evaluate(look) == original
    assert save.bounding_box()["height"] == 44 and page.evaluate("App.ink('accent')") == "#2ee6c5"

    page.get_by_role("button", name="Appearance").click()
    drawer = page.get_by_role("dialog", name="Appearance")
    expect(drawer.get_by_role("radio", name="Midnight")).to_be_focused()
    page.keyboard.press("ArrowRight")                          # the options are radio buttons: arrows choose
    assert page.evaluate(look)["style"] == "graphite"
    drawer.get_by_role("radio", name="Neon").check()
    drawer.get_by_role("radio", name="Compact").check()
    drawer.get_by_role("radio", name="Condensed").check()
    for family in ("Condensed", "Tech", "Mono"):               # served by the desk: a venue may have no internet
        assert page.evaluate("async name => (await document.fonts.load(`14px 'Desk ${name}'`)).every(f => f.status === 'loaded')"
                             " && document.fonts.check(`14px 'Desk ${name}'`)", family), family
    assert save.bounding_box()["height"] == 34 and page.evaluate("App.ink('accent')") == "#35e7ff"
    assert page.evaluate("document.querySelector('meta[name=theme-color]').content") == "#110a20"
    drawer.get_by_role("button", name="Done").click()
    expect(drawer).to_be_hidden()

    chosen = {"style": "neon", "density": "compact", "font": "condensed", "size": "normal"}
    page.reload(wait_until="commit")
    page.wait_for_function("document.body")
    assert page.evaluate(look) == chosen                        # set before the page paints, not by a panel
    page.wait_for_function("typeof App !== 'undefined' && App.state && App.view.btn")
    page.keyboard.press("Control+k")
    page.keyboard.type("terminal")
    page.keyboard.press("Enter")
    page.wait_for_function("document.documentElement.dataset.style === 'terminal'")

    page.add_style_tag(content="*{transition:none !important;animation:none !important}")
    for style in page.evaluate("AppearanceLogic.STYLES.map(s => s.id)"):
        page.evaluate("style => App.appearance.set({style, font: 'auto'})", style)
        for panel in ("play", "mesa", "scenes", "proj", "inputs", "devices", "launchpad", "guide"):
            page.evaluate("id => App.select(id)", panel)
            low = page.evaluate(LOW_CONTRAST, 4.3)
            assert not low, (style, panel, low)
        page.evaluate("App.appearance.open()")
        assert not page.evaluate(LOW_CONTRAST, 4.3), style
        page.keyboard.press("Escape")
    page.evaluate("App.appearance.open()")
    drawer.get_by_role("button", name="Original look").click()
    assert page.evaluate(look) == original
    expect(drawer.get_by_role("radio", name="Midnight")).to_be_checked()
    page.context.close()

    page = start({"width": 390, "height": 844}, mobile=True)
    page.locator("#rail").get_by_role("button", name="Appearance").click()
    sheet = page.get_by_role("dialog", name="Appearance")
    box = sheet.bounding_box()
    assert box["width"] == 390 and 200 < box["y"] and abs(box["y"] + box["height"] - 844) <= 1, box   # the desk stays in view above it
    sheet.get_by_role("radio", name=re.compile("^Dense")).check()
    page.mouse.click(60, 60)                                    # a tap on the desk closes it
    expect(sheet).to_be_hidden()
    assert page.locator("#proj-save").bounding_box()["height"] == 36       # a finger needs more than 28
    for panel in page.evaluate("App.panels.map(p => p.id)"):
        page.evaluate("id => App.select(id)", panel)
        assert page.evaluate("(m => m.scrollWidth <= m.clientWidth + 1)(document.getElementById('main'))"), panel
    page.context.close()
    assert not errors, errors


def probar_escenas(page):
    page.get_by_role("button", name="Scenes", exact=True).click()
    panel = page.locator("#p-scenes")
    label = panel.get_by_label("Scene name")
    expect(label).to_have_value("Scene 1")          # a suggested name
    expect(panel.get_by_role("button", name="Fade 2 s")).to_have_attribute("aria-pressed", "true")
    label.fill("Input")
    panel.get_by_role("button", name="Save this look").click()
    expect(panel.get_by_role("button", name="Launch Input")).to_be_visible()
    label.fill("Final")
    panel.get_by_role("button", name="Save this look").click()
    expect(panel.get_by_role("button", name="Launch Final")).to_be_visible()
    shows = estado(page)["show"]
    assert shows["cues"] == ["Input", "Final"] and shows["scenes"][0]["fade"] == 2   # saved into the cue list, 2 s fade
    label.fill("Spare")
    panel.get_by_label("Also add to the cue list").uncheck()
    panel.get_by_role("button", name="Save this look").click()
    expect(panel.get_by_role("button", name="Launch Spare")).to_be_visible()
    page.wait_for_function("App.state.show.scenes.length === 3 && App.state.show.cues.join() === 'Input,Final'")
    panel.get_by_label("Also add to the cue list").check()
    # Edit menu: rename (references follow), duplicate, delete with confirmation
    card = panel.locator(".sc-card[data-scene='Spare']")
    card.locator("summary").click()
    card.get_by_role("button", name="Rename Spare").click()
    dialog = page.locator("dialog[open]")
    dialog.locator("input").fill("Extra")
    dialog.get_by_role("button", name="Rename").click()
    page.wait_for_function("App.state.show.scenes.some(s => s.name === 'Extra')")
    card = panel.locator(".sc-card[data-scene='Extra']")
    card.locator("summary").click()
    card.get_by_role("button", name="Duplicate Extra").click()
    page.wait_for_function("App.state.show.cues.join() === 'Input,Final,Extra copy'")
    card = panel.locator(".sc-card[data-scene='Extra copy']")
    card.locator("summary").click()
    card.get_by_role("button", name="Delete Extra copy").click()
    page.locator("dialog[open]").get_by_role("button", name="Delete").click()
    page.wait_for_function("App.state.show.cues.join() === 'Input,Final' && App.state.show.scenes.length === 3")
    # cue list: reorder with the arrows and by dragging the handle, then Go
    panel.get_by_role("button", name="Move cue 2 up").click()
    page.wait_for_function("App.state.show.cues.join() === 'Final,Input'")
    # In the middle of the page: near an edge the list scrolls by itself, more the slower the machine.
    panel.get_by_label("Drag to move cue 1").evaluate("node => node.scrollIntoView({block: 'center'})")
    grip = panel.get_by_label("Drag to move cue 1").bounding_box()
    last = panel.get_by_label("Drag to move cue 2").bounding_box()
    page.mouse.move(grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2)
    page.mouse.down()
    page.mouse.move(grip["x"] + 4, last["y"] + last["height"] + 8, steps=6)
    page.mouse.up()
    page.wait_for_function("App.state.show.cues.join() === 'Input,Final'")
    panel.get_by_role("button", name="Launch Input", exact=True).click()
    page.wait_for_function("App.state.scene.current === 'Input'")
    expect(panel.locator(".sc-cue.next .sc-tag")).to_have_text("Next")
    panel.get_by_role("button", name="Go to Final").click()
    page.wait_for_function("App.state.scene.current === 'Final'")
    panel.get_by_role("button", name="Launch Input", exact=True).click()
    page.wait_for_function("App.state.scene.current === 'Input'")
    bar = page.locator("#live-bar")
    expect(panel.get_by_role("button", name="Next cue")).to_be_hidden()     # on a phone, one Previous and Next: the bar
    bar.locator(".lb-go").click()
    page.wait_for_function("App.state.scene.current === 'Final'")
    page.get_by_role("button", name="Perform mode").click()
    expect(label).to_be_hidden()
    bar.get_by_role("button", name="Previous cue").click()
    page.wait_for_function("App.state.scene.current === 'Input'")
    page.get_by_role("button", name="Perform mode").click()

    page.get_by_role("button", name="Triggers", exact=True).click()
    page.get_by_label("Action type").select_option("scene")
    page.get_by_label("Scene to launch").select_option("Final")
    # Not the first answer of /api/triggers: that may be the one to the change of type.
    page.wait_for_function("JSON.stringify(App.state.show.triggers).includes('Final')")
    base = page.url.split("#")[0].rstrip("/")
    page.request.post(base + "/api/input", data={"source": "audio.beat", "value": 1})
    page.wait_for_function("App.state.scene.current === 'Final'")


def test_live_bar(page):
    """Running the show from a phone: in Perform mode Previous, GO and Play stay above the rail on every panel."""
    bar = page.locator("#live-bar")
    perform = page.get_by_role("button", name="Perform mode", exact=True)
    scene = "cmd => App.post('/api/scene', cmd)"
    before = estado(page)["show"]["cues"]
    names = ["Bar one", "Bar two, with a name far too long to fit on a phone screen", "Bar three"]
    for name in names:
        page.evaluate(scene, {"action": "save", "name": name, "fade": 1})
    page.evaluate(scene, {"action": "set_cues", "cues": names})
    page.evaluate("App.transport('stop')")
    page.evaluate("document.querySelectorAll('#toasts > *').forEach(toast => toast.remove())")
    expect(bar).to_be_hidden()
    perform.click()
    expect(page.get_by_role("group", name="Live show controls")).to_be_visible()

    # the notice stays off the bar, lets taps through (not on a button inside it) and leaves on its own
    # Perform mode's own notice lasts 1.8 s, and a slow machine gets here later: measure one put up now.
    under = """async () => { App.toast('Notice', 'ok');
      const t = [...document.querySelectorAll('.toast.ok')].at(-1);
      await Promise.all(t.getAnimations().map(animation => animation.finished));
      const r = t.getBoundingClientRect();
      const hit = e => { const b = e.getBoundingClientRect(); return document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); };
      const body = t.contains(hit(t)), action = App.el('button', {type: 'button'}, 'Act'); t.prepend(action);
      const tappable = hit(action) === action; action.remove();
      return {body, tappable, above: r.bottom <= document.getElementById('live-bar').getBoundingClientRect().top}; }"""
    assert page.evaluate(under) == {"body": False, "tappable": True, "above": True}
    expect(page.locator(".toast")).to_have_count(0, timeout=3000)
    page.evaluate("App.toast('Stuck', 'bad')")
    error = page.locator(".toast.bad")
    assert error.bounding_box()["y"] + error.bounding_box()["height"] <= bar.bounding_box()["y"]
    error.click()
    expect(error).to_have_count(0)

    go, previous = bar.locator(".lb-go"), bar.get_by_role("button", name="Previous cue")
    fits = """() => { const box = s => document.querySelector(s).getBoundingClientRect();
      const bar = box('#live-bar'), main = box('#main'), rail = box('#rail');
      const buttons = [...document.querySelectorAll('#live-bar button')].filter(b => !b.hidden);
      return main.bottom <= bar.top + 1 && bar.bottom <= innerHeight && bar.height < 100
        && (rail.width > rail.height ? bar.bottom <= rail.top + 1 : rail.right <= bar.left + 1)
        && buttons.every(b => b.offsetHeight >= 48 && b.offsetWidth >= 48 && b.offsetTop === buttons[0].offsetTop)
        && document.documentElement.scrollWidth <= innerWidth; }"""
    for panel in ("mesa", "scenes", "morph", "workspace", "clips", "macros", "event"):
        page.evaluate("id => App.select(id)", panel)
        page.locator("#main").evaluate("m => m.scrollTop = m.scrollHeight")
        expect(bar).to_be_visible()
        assert page.evaluate(fits), panel
    page.evaluate("App.select('scenes')")
    expect(page.locator('#p-scenes section[aria-label="Save this look"]')).to_be_hidden()
    assert go.bounding_box()["width"] > 2 * previous.bounding_box()["width"]

    def live(name):
        page.wait_for_function("name => App.state.scene.current === name", arg=name)

    expect(go).to_have_accessible_name("Go to Bar one")
    expect(previous).to_be_disabled()
    go.click()                                             # scrolled to the bottom of Scenes: no scrolling needed
    live(names[0])
    expect(go).to_have_accessible_name("Go to " + names[1])
    assert go.locator(".lb-name").evaluate("e => e.scrollWidth > e.clientWidth && e.clientWidth < 390")
    expect(go).to_have_attribute("aria-disabled", "false")
    assert go.evaluate("b => { b.click(); b.click(); return b.getAttribute('aria-disabled'); }") == "true"
    live(names[1])
    expect(go).to_have_attribute("aria-disabled", "false")
    page.wait_for_timeout(300)
    assert estado(page)["scene"]["cue"] == 1, "a double press skipped a cue"
    previous.click()
    live(names[0])
    page.evaluate("App.select('macros')")
    go.click()
    live(names[1])
    go.click()
    live(names[2])
    expect(go).to_be_disabled()
    expect(go).to_contain_text("End of the list")

    expect(bar.locator(".lb-play")).to_be_hidden()         # nothing in this show moves by itself: no Play
    tracks = "async keys => { const show = App.show(); show.tracks = keys; await App.configure(show); }"
    page.evaluate(tracks, [{"param": "hue", "keys": [{"t": 0, "value": .5, "curve": "hold"}]}])
    bar.get_by_role("button", name="Play show").click()
    page.wait_for_function("App.state.playing")
    bar.get_by_role("button", name="Pause show").click()
    page.wait_for_function("!App.state.playing")
    expect(bar.get_by_role("button", name="Play show")).to_be_visible()

    frz = page.locator("#frz")
    expect(frz).to_have_accessible_name("Freeze")
    expect(frz.locator("svg")).to_be_visible()             # a snowflake on a phone, not a pause sign
    frz.click()
    expect(frz).to_have_accessible_name("Frozen")
    frz.click()
    expect(frz).to_have_attribute("aria-pressed", "false")

    page.set_viewport_size({"width": 844, "height": 390})  # lying down: one low row beside the rail
    expect(bar).to_be_visible()
    assert page.evaluate(fits) and bar.bounding_box()["height"] <= 66
    page.set_viewport_size({"width": 1280, "height": 800})
    expect(bar).to_be_hidden()
    page.set_viewport_size({"width": 390, "height": 844})

    page.evaluate(scene, {"action": "set_cues", "cues": []})    # no list: only Play is left
    expect(bar).to_contain_text("No cue list yet")
    expect(go).to_be_hidden()
    expect(previous).to_be_hidden()
    expect(bar.get_by_role("button", name="Play show")).to_be_visible()
    perform.click()
    expect(bar).to_be_hidden()
    page.evaluate(tracks, [])
    page.evaluate(scene, {"action": "set_cues", "cues": before})
    page.evaluate("App.select('mesa')")


def test_overlay_card(page):
    """Text and logo over the picture: the card of Desk and Play, place by dragging, show, hide, undo and the title count."""
    page.set_default_timeout(15000)
    overlay = lambda: estado(page)["show"].get("overlay") or {}
    buttons = page.locator(".p-mesa .ov-quick")
    monitor = page.evaluate("App.state.preview.enabled")
    buttons.get_by_role("button", name="Text", exact=True).tap()
    card = page.get_by_role("dialog", name="Text and logo on the wall")
    words = card.get_by_label("Text on the wall")
    words.fill("Feliz Año Nuevo\nPeñón 20:00")
    page.wait_for_function("App.state.show.overlay?.text.text.includes('Peñón')")
    assert not overlay()["text"]["shown"]
    card.get_by_role("button", name="Show on the wall").tap()
    page.wait_for_function("App.state.show.overlay.text.shown && App.state.overlayBoxes.text")
    stage = card.locator(".ov-stage").bounding_box()
    page.mouse.move(stage["x"] + stage["width"] * .5, stage["y"] + stage["height"] * .25)
    page.mouse.down()
    page.mouse.move(stage["x"] + stage["width"] * .5, stage["y"] + stage["height"] * .75, steps=4)
    page.mouse.up()
    page.wait_for_function("Math.abs(App.state.show.overlay.text.y - .75) < .03")
    card.get_by_role("button", name="Caption bar").tap()
    card.get_by_role("button", name="Yellow").tap()
    page.wait_for_function("App.state.show.overlay.text.look === 'bar' && App.state.show.overlay.text.color === '#ffd43b'")
    card.get_by_role("button", name="Run across like a ticker: off").tap()
    page.wait_for_function("App.state.show.overlay.text.scroll")
    expect(card.get_by_role("slider", name="Speed")).to_be_visible()
    card.get_by_role("button", name="Remove text").tap()
    page.wait_for_function("!App.state.show.overlay?.text")
    page.locator("#toasts").get_by_role("button", name="Undo").tap()
    page.wait_for_function("App.state.show.overlay?.text.scroll && App.state.show.overlay.text.shown")

    card.get_by_role("tab", name="Picture or logo").tap()
    logo = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">'
            b'<rect width="200" height="100" rx="18" fill="#2ee6c5"/></svg>')
    card.get_by_label("Picture or logo to upload").set_input_files(
        files=[{"name": "card logo.svg", "mimeType": "image/svg+xml", "buffer": logo}])
    page.wait_for_function("App.state.show.overlay.logo?.shown && App.state.overlayBoxes.logo")
    assert overlay()["logo"]["image"].startswith("upload_")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    card.get_by_role("button", name="Close").tap()
    page.wait_for_function("on => App.state.preview.enabled === on", arg=monitor)

    buttons.get_by_role("button", name="Hide text").tap()
    page.wait_for_function("!App.state.show.overlay.text.shown")
    buttons.get_by_role("button", name="Hide logo").tap()
    page.wait_for_function("!App.state.show.overlay.logo.shown")

    title = page.locator('.p-mesa .control[data-key="text"]')
    title.evaluate("node => { for (let up = node; up; up = up.parentElement) if (up.tagName === 'DETAILS') up.open = true; }")
    title.locator("input").first.fill("A sentence that the wall would cut short")
    expect(title.locator(".ov-title-note")).to_contain_text("40/24")
    title.locator(".ov-title-note").get_by_role("button", name="Text").tap()
    expect(card).to_be_visible()
    page.keyboard.press("Escape")
    expect(card).to_be_hidden()
    page.evaluate("App.set({text: ''})")
    page.evaluate("App.post('/api/overlay', {text: null, logo: null})")
    page.wait_for_function("!App.state.show.overlay?.text?.text")


def probar_tempo(page):
    page.get_by_role("button", name="Tempo", exact=True).click()
    enabled = page.get_by_label("Enable clock")
    enabled.check()
    bpm = page.get_by_label("Manual BPM")
    bpm.fill("108")
    page.get_by_label("LFO 1 wave").select_option("triangle")
    page.get_by_role("button", name="Apply tempo").click()
    page.wait_for_function("App.state.show.tempo.lfos[0]?.wave === 'triangle'")
    assert estado(page)["show"]["tempo"]["bpm"] == 108
    page.wait_for_function("'lfo.1' in App.state.inputs")
    page.get_by_role("button", name="Desk", exact=True).click()
    expect(page.get_by_role("button", name="Tap tempo")).to_be_visible()


def api_input(page, source, value):
    base = page.url.split("#")[0].rstrip("/")
    assert page.request.post(base + "/api/input", data={"source": source, "value": value}).ok


def bindings(page):
    return estado(page)["show"]["bindings"]


def test_inputs_panel(page):
    """Inputs: quick links, live meters, range/invert/smoothing, Learn with a timeout, the control picker, the knob mapping."""
    page.set_default_timeout(15000)   # polls, hub restarts and slow machines
    page.add_style_tag(content="#toasts, #toasts * { pointer-events: none !important }")
    page.get_by_role("button", name="Inputs", exact=True).click()
    before = bindings(page)
    # quick link: one tap creates the link and shows it on the row
    recipe = page.locator('[data-recipe="bass-level"]')
    recipe.click()
    page.wait_for_function("App.state.show.bindings.some(b => b.source === 'audio.bass' && b.param === 'level')")
    expect(recipe).to_have_attribute("aria-pressed", "true")
    row = page.locator(".pin-brow", has_text="audio.bass")
    expect(row.get_by_text("Bass", exact=True).first).to_be_visible()
    # live meters move with a simulated source
    for _ in range(50):                    # the hub hears the real microphone, if there is one, and writes over it
        api_input(page, "audio.bass", .5)
        page.wait_for_timeout(100)
        if row.locator(".pin-mval").first.inner_text() == "50%":
            break
    else:
        raise AssertionError("The meter does not follow the source")
    # range in percent: "20".."80" are stored as .2 and .8
    row.get_by_label("Level range from").fill("20")
    row.get_by_label("Level range to").fill("80")
    page.wait_for_function("App.state.show.bindings.some(b => b.param === 'level' && b.low === .2 && b.high === .8)")
    row.get_by_role("button", name="Invert").click()
    page.wait_for_function("App.state.show.bindings.some(b => b.param === 'level' && b.low === .8 && b.high === .2)")
    row.get_by_role("button", name="Invert").click()
    page.wait_for_function("App.state.show.bindings.some(b => b.param === 'level' && b.low === .2 && b.high === .8)")
    # smoothing preset writes attack/release, "Off" clears them
    row.get_by_label("Smoothing for Level").select_option("medium")
    page.wait_for_function("App.state.show.bindings.some(b => b.param === 'level' && b.response && b.response.attack === 120 && b.response.release === 400)")
    row.get_by_label("Smoothing for Level").select_option("off")
    page.wait_for_function("App.state.show.bindings.every(b => b.param !== 'level' || !b.response)")
    # Learn: visible waiting state, Cancel, then a simulated knob gets linked to Hue
    page.get_by_label("Control to learn").select_option("hue")
    page.get_by_role("button", name="⚡ Learn", exact=True).click()
    expect(page.get_by_text("Waiting for a control to move")).to_be_visible()
    page.get_by_role("button", name="Cancel", exact=True).click()
    expect(page.get_by_text("Waiting for a control to move")).to_be_hidden()
    page.get_by_role("button", name="⚡ Learn", exact=True).click()
    expect(page.get_by_text("Waiting for a control to move")).to_be_visible()
    api_input(page, "midi.cc.1.9", .6)
    page.wait_for_function("App.state.show.bindings.some(b => b.source === 'midi.cc.1.9' && b.param === 'hue')")
    expect(page.get_by_text("Waiting for a control to move")).to_be_hidden()
    # "Link to..." picker with search
    api_input(page, "midi.cc.1.10", .3)
    page.get_by_role("button", name="Link MIDI knob 10 to a control").click()
    dialog = page.locator("dialog.pin-dlg")
    expect(dialog).to_be_visible()
    dialog.get_by_label("Search controls").fill("glow")
    dialog.locator('[data-param="bloom"]').click()
    page.wait_for_function("App.state.show.bindings.some(b => b.source === 'midi.cc.1.10' && b.param === 'bloom')")
    expect(dialog).to_be_hidden()
    # remove with Undo
    page.get_by_role("button", name="Remove link MIDI knob 10 to Glow").click()
    page.wait_for_function("App.state.show.bindings.every(b => b.param !== 'bloom')")
    page.get_by_role("button", name="Undo").evaluate("button => button.click()")   # toasts ignore the pointer in these checks
    page.wait_for_function("App.state.show.bindings.some(b => b.param === 'bloom')")
    page.get_by_role("button", name="Remove link MIDI knob 10 to Glow").click()
    page.wait_for_function("App.state.show.bindings.every(b => b.param !== 'bloom')")
    # knobs 1-4: four different MIDI knobs, one after the other
    page.get_by_role("button", name="Knobs 1").click()
    for n in range(4):
        expect(page.get_by_text("Knob %d of 4" % (n + 1))).to_be_visible()
        api_input(page, "midi.cc.1.%d" % (21 + n), .5)
        page.wait_for_function("n => App.state.show.bindings.some(b => b.param === 'mando' + n)", arg=n + 1)
    got = {b["param"]: b["source"] for b in bindings(page)}
    assert [got["mando%d" % n] for n in range(1, 5)] == ["midi.cc.1.%d" % n for n in range(21, 25)], got
    # the mobile layout never scrolls sideways
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    # clean up: the show goes back to the bindings it had
    config = page.evaluate("App.show()")
    config["bindings"] = before
    assert page.request.post(page.url.split("#")[0].rstrip("/") + "/api/configure", data=config).ok
    page.wait_for_function("n => App.state.show.bindings.length === n", arg=len(before))


def test_devices_panel(page):
    """Devices: state per family, switches that apply by themselves, the projector address button."""
    page.set_default_timeout(15000)   # polls, hub restarts and slow machines
    page.add_style_tag(content="#toasts, #toasts * { pointer-events: none !important }")
    page.get_by_role("button", name="Devices", exact=True).click()
    expect(page.locator('.dv-wrap[data-loaded="1"]')).to_be_visible()   # the first load has finished: no re-render can undo a click
    expect(page.locator(".dv-status-title")).to_contain_text("Inputs")
    audio = page.locator('[data-dev="audio"] .dv-badge')
    expect(audio).to_be_visible()
    osc = page.locator('[data-dev="osc"] .dv-badge')
    expect(osc).not_to_contain_text("Off")
    # a switch saves and restarts the hub by itself, then the card says Off
    page.get_by_label("Switch Phone or tablet (OSC) on or off").uncheck(force=True)
    expect(osc).to_have_text("Off", timeout=15000)
    assert not page.evaluate("fetch('/api/hub').then(r => r.json()).then(j => j.config.osc.enabled)")
    page.get_by_label("Switch Phone or tablet (OSC) on or off").check(force=True)
    expect(osc).not_to_have_text("Off", timeout=15000)
    # Rehearsal makes made-up sources, so Sound reads "Receiving data"
    page.get_by_label("Switch Rehearsal on or off").check(force=True)
    page.wait_for_function("'audio.bass' in App.state.inputs", timeout=20000)
    expect(audio).to_contain_text("Receiving data", timeout=10000)
    page.get_by_label("Switch Rehearsal on or off").uncheck(force=True)
    expect(page.locator('[data-dev="simulate"] .dv-badge')).to_have_text("Off", timeout=15000)
    # the projector address: shown for a while, hidden again on request
    hide = page.get_by_role("button", name="Hide now")
    if hide.is_visible():
        hide.click()
    page.wait_for_function("!App.state.network.banner.visible")
    page.get_by_role("button", name="Show the address on the projector for 30 s").click()
    page.wait_for_function("App.state.network.banner.visible")
    expect(page.get_by_text("hides in")).to_be_visible()
    page.get_by_role("button", name="Hide now").click()
    page.wait_for_function("!App.state.network.banner.visible")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def test_triggers_panel(page):
    """Triggers: a rule is built as a sentence, tested with its Test button, and removed after a confirmation."""
    page.set_default_timeout(15000)   # polls, hub restarts and slow machines
    page.add_style_tag(content="#toasts, #toasts * { pointer-events: none !important }")
    page.get_by_role("button", name="Triggers", exact=True).click()
    before = len(estado(page)["show"]["triggers"])
    page.get_by_role("button", name="+ New rule").click()
    page.wait_for_function("n => App.state.show.triggers.length === n + 1", arg=before)
    card = page.locator(".trg-card").last
    card.get_by_label("Source", exact=True).select_option("audio.bass")
    card.get_by_label("Condition", exact=True).select_option("above")
    card.get_by_label("Level", exact=True).evaluate("(slider, v) => { slider.value = v; slider.dispatchEvent(new Event('input', { bubbles: true })) }", .6)   # a 0..1 slider shown as percent
    expect(card.locator(".trg-summary")).to_contain_text("When Bass is above 60%")
    card.get_by_label("Action type").select_option("set")
    card.get_by_label("Control to set").select_option("luz")
    card.get_by_label("Value", exact=True).fill("90")
    card.locator(".trg-more summary").click()
    card.get_by_label("Revert after seconds").fill("1")
    page.wait_for_function(
        "n => { const r = App.state.show.triggers[n]; return r && r.source === 'audio.bass' && r.cond.type === 'above' && Math.abs(r.cond.level - .6) < 1e-6"
        " && r.action.param === 'luz' && r.action.value === 90 && r.duration === 1 }", arg=before)
    start = estado(page)["values"]["luz"]
    page.wait_for_timeout(600)  # the rule is saved a moment after the last edit
    card.get_by_role("button", name="Test", exact=True).click()
    page.wait_for_function("v => App.state.values.luz === 90 || App.state.values.luz !== v", arg=start)
    page.wait_for_function("(App.state.triggerState || []).some(t => t.count > 0 && t.id === App.state.show.triggers.at(-1).id)")
    page.wait_for_function("v => App.state.values.luz === v", arg=start, timeout=6000)   # reverted after 1 s
    # remove: asks first
    card.get_by_role("button", name="Remove rule").click()
    page.get_by_role("dialog").get_by_role("button", name="Remove", exact=True).click()
    page.wait_for_function("n => App.state.show.triggers.length === n", arg=before)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def test_tempo_panel(page):
    """Tempo: the big tap button starts the clock, the source is chosen with big buttons and applied with one button."""
    page.set_default_timeout(15000)   # polls, hub restarts and slow machines
    page.add_style_tag(content="#toasts, #toasts * { pointer-events: none !important }")
    page.get_by_role("button", name="Tempo", exact=True).click()
    tap = page.locator(".tempo-tap")
    assert tap.bounding_box()["height"] >= 80
    for _ in range(3):
        tap.click()
        page.wait_for_timeout(450)
    page.wait_for_function("App.state.tempo.enabled && App.state.tempo.mode === 'manual'")
    expect(page.locator(".tempo-bpm strong")).to_have_text(re.compile(r"^\d+(\.\d)?$"))
    page.get_by_role("button", name="Listen").click()
    expect(page.locator(".tempo-dirty")).to_contain_text("Unapplied changes")
    page.get_by_role("button", name="Apply tempo").click()
    page.wait_for_function("App.state.show.tempo.mode === 'audio'")
    page.get_by_role("button", name="Tap or type").click()
    page.get_by_label("Manual BPM").fill("108")
    page.get_by_role("button", name="Apply tempo").click()
    page.wait_for_function("App.state.show.tempo.mode === 'manual' && App.state.show.tempo.bpm === 108")
    expect(page.locator(".tempo-dirty")).to_have_text("")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def probar_grabacion(page):
    page.get_by_role("button", name="Timeline", exact=True).click()
    boton = page.get_by_role("button", name="Record", exact=False)
    page.evaluate("App.transport('play')")
    page.wait_for_function("App.state.playing === true")
    boton.click()
    page.wait_for_function("App.state.recording && App.state.recording.active")
    for i in range(6):
        page.evaluate("v => App.post('/api/update', { hue: v })", i / 5)
        page.wait_for_timeout(120)
    page.get_by_role("button", name="Stop recording").click()
    page.wait_for_function("App.state.recording && !App.state.recording.active")
    assert any(t["param"] == "hue" for t in estado(page)["show"]["tracks"])
    page.evaluate("App.transport('stop')")
    page.get_by_role("button", name="Desk", exact=True).click()


def test_animation_dialog(page):
    """Timeline: the Animate dialog writes a valid track from a preset (numbers and options), with one undo step,
    extends a short show, works with touch and is refused in Perform mode."""
    previous = page.evaluate("App.show()")
    page.get_by_role("button", name="Timeline", exact=True).click()
    page.evaluate("App.configure(Object.assign(App.show(), {tracks: [], bindings: [], duration: 1}))")
    page.wait_for_function("App.state.show.tracks.length === 0 && App.state.show.duration === 1")
    expect(page.get_by_text("Nothing moves over time yet")).to_be_visible()
    page.get_by_role("button", name="Add an animation…").click()
    dialog = page.locator("dialog.an-dlg[open]")
    expect(dialog).to_be_visible()
    dialog.get_by_label("Find a control to animate").fill("hue")
    dialog.locator(".an-item:visible").first.click()
    dialog.locator('.an-chip[data-preset="wave"]').click()
    expect(dialog.locator(".an-ext-text")).to_contain_text("The show is only 1 s long")
    page.wait_for_timeout(700)   # the server groups edits made within 0.35 s into one undo step
    dialog.get_by_role("button", name="Apply").click()
    page.wait_for_function("!App.animate.isOpen && App.state.show.tracks.length === 1")
    show = estado(page)["show"]
    keys = show["tracks"][0]["keys"]
    assert show["tracks"][0]["param"] == "hue" and show["duration"] == 16, show["duration"]
    assert 8 < len(keys) <= 256 and keys[0]["t"] == 0 and keys[-1]["t"] == 16
    assert all(a["t"] < b["t"] for a, b in zip(keys, keys[1:])) and all(0 <= k["value"] <= 1 for k in keys)
    expect(page.locator(".toast").last).to_contain_text("Hue: wave, 16 s")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    # one Apply is one undo step
    page.evaluate("App.post('/api/history', {action: 'undo'})")
    page.wait_for_function("App.state.show.tracks.length === 0 && App.state.show.duration === 1")
    page.evaluate("App.post('/api/history', {action: 'redo'})")
    page.wait_for_function("App.state.show.tracks.length === 1")
    # an option control steps through its options
    page.evaluate("App.animate.open('sprite_play', {preset: 'cycle'})")
    page.locator("dialog.an-dlg[open] .an-apply").click()
    page.wait_for_function("!App.animate.isOpen && App.state.show.tracks.length === 2")
    options = page.evaluate("App.schema.sprite_play.options")
    track = next(t for t in estado(page)["show"]["tracks"] if t["param"] == "sprite_play")
    assert len(track["keys"]) >= 3 and all(k["value"] in options and k["curve"] == "hold" for k in track["keys"])
    # each track has its own Animate button and a readable name
    page.get_by_role("button", name="Animate Hue", exact=True).click()
    expect(page.locator("#an-title")).to_have_text("Animate: Hue")
    page.keyboard.press("Escape")
    expect(page.locator("dialog.an-dlg[open]")).to_have_count(0)
    # touch editing: Edit keys, then a tap on the lane adds a key
    count = len(keys)
    page.get_by_role("button", name="✎ Edit keys").click()
    lane = page.locator("canvas.tl-lane").first
    lane.scroll_into_view_if_needed()
    box = lane.bounding_box()
    page.touchscreen.tap(box["x"] + box["width"] * 4.1 / 16, box["y"] + 6)   # between keys, away from the curve
    page.wait_for_function("App.state.show.tracks.find(t => t.param === 'hue').keys.length === %d" % (count + 1))
    page.get_by_role("button", name="Delete key").click()
    page.wait_for_function("App.state.show.tracks.find(t => t.param === 'hue').keys.length === %d" % count)
    page.get_by_role("button", name="✎ Edit keys").click()
    # the continuous tab binds an oscillator to the control
    page.evaluate("App.animate.open('mix')")
    page.get_by_role("tab", name="Continuous (no timeline)").click()
    page.locator("dialog.an-dlg[open] .an-apply").click()
    page.wait_for_function("!App.animate.isOpen && (App.state.show.bindings || []).some(b => b.param === 'mix' && b.source.startsWith('lfo.'))")
    assert estado(page)["show"]["tempo"]["enabled"]
    # a loaded song offers its length as a duration preset
    def with_song(route):
        state = route.fetch().json()
        state["show"]["song"] = {"id": "demo", "markers": []}
        route.fulfill(json=state)

    page.route("**/songs/demo", lambda route: route.fulfill(body=b"", content_type="audio/wav"))   # also matches /api/songs/demo, so register it first
    page.route("**/api/songs/demo", lambda route: route.fulfill(json={"id": "demo", "name": "Demo", "duration": 200.4}))
    page.route("**/api/state", with_song)
    expect(page.get_by_role("button", name="Song 03:21")).to_be_visible()
    page.unroute("**/api/state"); page.unroute("**/api/songs/demo"); page.unroute("**/songs/demo")
    # Perform mode refuses
    page.evaluate("App.live.toggle()")
    assert page.evaluate("App.animate.open('hue')") is False and not page.evaluate("App.animate.isOpen")
    page.evaluate("App.live.toggle()")
    assert page.evaluate("d => App.configure(d)", previous)
    page.get_by_role("button", name="Desk", exact=True).click()


def probar_calidad(page):
    expect(page.locator("#performance")).to_contain_text("fps")
    page.get_by_text("Performance", exact=True).click()
    page.get_by_label("Internal resolution").select_option("0.67")
    page.get_by_label("MSAA").select_option("0")
    page.get_by_role("button", name="Apply quality").click()
    page.wait_for_function("App.state.performance?.width === 429")
    assert estado(page)["show"]["quality"]["msaa"] == 0


def probar_efectos(page):
    abrir_grupo(page, "Post-processing")          # the full list waits behind the effect tiles
    control = page.get_by_role("slider", name="Vignette")
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        control.press("End")
    assert estado(page)["values"]["vignette"] == 1
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        control.press("Home")
    assert estado(page)["values"]["vignette"] == 0


def test_effect_tiles(page):
    """The effect tiles of the Desk: one tap on and off, strength kept, to the beat, all off with one undo, a reset
    that also stops what moves the control, and the decks saying when layers draw instead."""
    previous = estado(page)["show"]
    page.get_by_role("button", name="Desk", exact=True).click()
    glow = page.locator("[data-fx=glow]")
    glow.tap()
    expect(glow).to_have_attribute("aria-pressed", "true")
    page.wait_for_function("App.state.values.bloom === 0.8")
    strength = page.get_by_role("slider", name="Glow strength")
    strength.fill("50")
    page.wait_for_function("App.state.values.bloom === 0.5")
    glow.tap()
    page.wait_for_function("App.state.values.bloom === 0")
    expect(glow).to_have_attribute("aria-pressed", "false")
    glow.tap()                                              # back at the strength used last
    page.wait_for_function("App.state.values.bloom === 0.5")
    # a value changed somewhere else shows on its tile
    page.evaluate("App.set({swirl: 0.3})")
    expect(page.locator("[data-fx=swirl]")).to_have_attribute("aria-pressed", "true")
    beat = page.get_by_role("button", name="Glow to the beat")
    beat.tap()
    page.wait_for_function("App.state.show.bindings.some(b => b.param === 'bloom' && b.source.startsWith('lfo.'))")
    expect(beat).to_have_attribute("aria-pressed", "true")
    link = next(b for b in estado(page)["show"]["bindings"] if b["param"] == "bloom")
    assert link["low"] == 0.5 and link["high"] < 0.1, link
    abrir_grupo(page, "Post-processing")
    row = page.locator('[data-key="bloom"]')
    expect(row.locator(".chip")).to_contain_text("On the beat")
    page.locator("#label-bloom").dblclick()                 # reset to default also ends the oscillator
    page.wait_for_function("!App.state.show.bindings.length && App.state.values.bloom === 0")
    page.wait_for_timeout(400)
    assert estado(page)["values"]["bloom"] == 0
    page.locator(".toast-act").click()                      # one undo brings back both
    page.wait_for_function("App.state.show.bindings.length === 1 && App.state.show.base.bloom === 0.5")
    page.evaluate("document.querySelectorAll('#toasts > *').forEach(toast => toast.remove())")
    page.get_by_role("button", name="All off").tap()
    page.wait_for_function("!App.state.values.bloom && !App.state.values.swirl && !App.state.show.bindings.length")
    page.locator(".toast-act").click()
    page.wait_for_function("App.state.values.swirl === 0.3 && App.state.show.bindings.length === 1")
    glow.tap()                                              # off takes the oscillator with it
    page.wait_for_function("!App.state.show.bindings.length && App.state.values.bloom === 0")
    page.get_by_role("button", name="All off").tap()
    expect(page.get_by_role("button", name="All off")).to_be_hidden()
    page.locator('details[data-group="Post-processing"] summary').click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert page.locator("[data-fx]").evaluate_all("list => list.every(e => e.getBoundingClientRect().height >= 44)")
    page.wait_for_function("[...document.querySelectorAll('[data-fx] img')].every(i => i.naturalWidth === 160)")
    # layers draw the picture: the decks say so, with the way to the panel
    layer = {"id": "l1", "name": "One", "source": "neon", "enabled": True, "opacity": 1, "blend": "normal",
             "mask": None, "params": {}}
    api = page.url.split("#")[0].rstrip("/")
    assert page.request.post(api + "/api/layers", data={"action": "apply", "layers": [layer]}).ok
    note = page.locator(".layers-note")
    expect(note).to_contain_text("Layers are drawing the picture")
    expect(page.locator('[data-key="deckA"] select')).to_be_disabled()
    note.get_by_role("button", name="Open Layers").tap()
    assert page.evaluate("App.current") == "layers"
    assert page.request.post(api + "/api/configure", data=previous).ok
    page.get_by_role("button", name="Desk", exact=True).click()
    expect(note).to_be_hidden()
    expect(page.locator('[data-key="deckA"] select')).to_be_enabled()


def probar_selector_de_shaders(page):
    """The shader chooser: a tap puts a shader on and it stays open; Keep, Go back, themes, search and favourites."""
    page.evaluate("['desk.shader.filter', 'desk.shader.recent', 'kuboshow.lib.favs'].forEach(k => localStorage.removeItem(k))")
    initial = estado(page)["shader"]
    dialog = page.locator("dialog.desk-pick")
    search = dialog.get_by_label("Find a shader")
    back = dialog.get_by_role("button", name="Go back")
    keep = dialog.get_by_role("button", name="Keep")
    card = lambda name: dialog.get_by_role("button", name=name, exact=True)
    shader = lambda name: page.wait_for_function("id => App.state.shader === id", arg=name)
    page.get_by_role("button", name="Change shader").click()
    expect(dialog).to_be_visible()
    expect(search).not_to_be_focused()                                  # a phone keyboard would hide the shaders
    page.wait_for_function("document.querySelectorAll('.desk-pick-card').length >= 24")
    expect(dialog.get_by_role("img", name="What the wall shows")).to_be_visible()
    expect(back).to_be_disabled()
    # Words that nobody wrote in a shader's name still find it.
    for word in ("snow", "christmas", "fire", "water"):
        search.fill(word)
        expect(dialog.locator(".desk-pick-count")).to_contain_text("shaders")
        assert dialog.locator(".desk-pick-card").count() >= 4, word
    search.fill("cintas de luz")
    expect(dialog.locator(".desk-pick-card")).to_have_count(1)
    card("Cintas De Luz").tap()
    shader("cintas_de_luz")
    expect(dialog).to_be_visible()
    expect(card("Cintas De Luz")).to_have_attribute("aria-current", "true")
    back.tap()
    expect(dialog).to_be_hidden()
    shader(initial)
    # The search is remembered; the shader just tried comes right after the one that is on.
    page.get_by_role("button", name="Change shader").click()
    expect(search).to_have_value("cintas de luz")
    dialog.get_by_role("button", name="Show all").tap()
    expect(dialog.locator(".desk-pick-card").nth(1)).to_have_attribute("data-id", "cintas_de_luz")
    dialog.get_by_role("button", name="Water", exact=True).tap()
    ids = dialog.locator(".desk-pick-card").evaluate_all("cards => cards.map(c => c.dataset.id)")
    assert ids and page.evaluate("ids => ids.every(id => ShaderTags.themes.find(t => t.id === 'water').shaders.includes(id))", ids)
    tried = ids[0] if ids[0] != initial else ids[1]
    dialog.locator(f'.desk-pick-card[data-id="{tried}"]').tap()
    shader(tried)
    dialog.locator(".desk-pick-now button").tap()                        # the star of the one that is on
    keep.tap()
    expect(dialog).to_be_hidden()
    assert estado(page)["shader"] == tried
    page.locator("#toasts").get_by_role("button", name="Go back").tap()
    shader(initial)
    page.get_by_role("button", name="Change shader").click()
    dialog.get_by_role("button", name="Water", exact=True).tap()          # off again
    dialog.get_by_role("button", name="★ Favorites").tap()
    expect(dialog.locator(".desk-pick-card")).to_have_count(1)
    expect(dialog.locator(".desk-pick-card")).to_have_attribute("data-id", tried)
    assert page.evaluate("document.querySelector('dialog.desk-pick').scrollWidth <= window.innerWidth")
    short = page.evaluate("""() => [...document.querySelectorAll('dialog.desk-pick :is(button,input)')]
      .filter(node => node.offsetParent && node.getBoundingClientRect().height < 43.5).map(node => node.outerHTML.slice(0, 90))""")
    assert not short, short
    dialog.get_by_role("button", name="★ Favorites").tap()
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    assert estado(page)["shader"] == initial


def probar_secciones_y_menu_de_control(page):
    """Sections follow the decks in use and remember what the user opened; each control has a menu."""
    update = lambda **v: page.request.post(page.url.split("#")[0].rstrip("/") + "/api/update", data=v)
    previous = estado(page)["show"]
    update(deckA="neon", deckB="object")
    page.wait_for_function("App.state.values.deckB === 'object'")
    sprite = page.locator('details[data-group="Sprite"]')
    expect(page.locator('details[data-group="Shader"]')).to_have_attribute("open", "")
    expect(sprite).not_to_have_attribute("open", "")
    expect(sprite.locator(".group-hint")).to_contain_text("Used when a deck is set to Sprite")
    abrir_grupo(page, "Sprite")
    page.reload()
    expect(page.locator('details[data-group="Sprite"]')).to_have_attribute("open", "")
    page.locator('details[data-group="Sprite"] summary').click()
    expect(page.locator('details[data-group="Sprite"]')).not_to_have_attribute("open", "")
    # Reset to default by double-clicking the name.
    update(hue=.9)
    page.wait_for_function("App.state.values.hue === 0.9")
    page.locator("#label-hue").dblclick()
    page.wait_for_function("App.state.values.hue === 0.5")
    # The options menu: link, animate (only when the animation dialog exists) and reset.
    page.evaluate("window.__animated = []; window.__animateBackup = App.animate; App.animate = { open: p => window.__animated.push(p) }")
    page.get_by_role("button", name="Options for Speed").click()
    menu = page.get_by_role("menu")
    expect(menu.get_by_role("menuitem", name="Link to a knob or input")).to_be_visible()
    menu.get_by_role("menuitem", name="Animate").click()
    assert page.evaluate("window.__animated") == ["speed"]
    page.evaluate("App.animate = undefined")
    page.get_by_role("button", name="Options for Speed").click()
    expect(page.get_by_role("menu").get_by_role("menuitem", name="Animate")).to_have_count(0)
    page.keyboard.press("Escape")
    page.evaluate("App.animate = window.__animateBackup")
    # What drives a control is shown on its row.
    page.evaluate("""(async () => { const d = App.show(); d.bindings = [{source: 'audio.bass', param: 'level', low: 0, high: 1}];
      d.tracks = [{param: 'speed', keys: [{t: 0, value: 0, curve: 'linear'}, {t: 1, value: 2, curve: 'linear'}]}]; await App.configure(d); })()""")
    expect(page.locator('[data-key="level"]')).to_contain_text("Follows the sound: Bass")
    expect(page.locator('[data-key="speed"]')).to_contain_text("timeline")
    page.get_by_role("button", name="Stop moving Level").click()
    expect(page.locator('[data-key="level"]')).not_to_contain_text("Follows")
    assert page.request.post(page.url.split("#")[0].rstrip("/") + "/api/configure", data=previous).ok
    expect(page.locator('[data-key="speed"]')).not_to_contain_text("timeline")


def probar_nombres_de_mandos(page):
    """Knob 1-4 take the names the current shader declares; shaders that declare none keep plain names."""
    api = page.url.split("#")[0].rstrip("/")
    shaders = page.request.get(api + "/api/shaders").json()["shaders"]
    named = next(s for s in shaders if s["id"] == "rotozoomer")
    plain = next(s for s in shaders if not s["controls"] and s["runnable"])
    previous = estado(page)["shader"]
    page.evaluate("id => App.shader(id)", named["id"])
    page.wait_for_function("id => App.state.shader === id", arg=named["id"])
    abrir_grupo(page, "Shader")  # the earlier checks left no deck on a shader, so the knobs start collapsed
    label = page.locator('[data-key="mando1"] .control-label')
    expect(label).to_contain_text("Rotation speed")
    expect(label).to_contain_text("Knob 1")
    expect(page.get_by_role("slider", name="Rotation speed")).to_be_visible()
    expect(page.get_by_role("button", name="Options for Rotation speed")).to_be_visible()
    page.evaluate("id => App.shader(id)", plain["id"])
    page.wait_for_function("id => App.state.shader === id", arg=plain["id"])
    expect(label).to_have_text("Knob 1")
    page.evaluate("id => App.shader(id)", previous)
    page.wait_for_function("id => App.state.shader === id", arg=previous)


def probar_historial_y_biblioteca(page):
    abrir_grupo(page, "Post-processing")
    value = estado(page)["values"]["vignette"]
    control = page.get_by_role("slider", name="Vignette")
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        control.press("End")
    with page.expect_response(lambda r: r.url.endswith("/api/history")):
        page.keyboard.press("Control+z")
    assert estado(page)["values"]["vignette"] == value
    with page.expect_response(lambda r: r.url.endswith("/api/history")):
        page.keyboard.press("Control+Shift+z")
    assert estado(page)["values"]["vignette"] == 1
    page.get_by_role("button", name="Library", exact=True).click()
    search = page.get_by_role("searchbox", name="Search shaders")
    search.fill("Cintas De Luz")
    card = page.get_by_role("button", name="Cintas De Luz", exact=True)
    expect(card).to_be_visible()
    expect(page.get_by_text("MIT", exact=True)).to_be_visible()
    page.wait_for_function("document.querySelector('.lib-banner img')?.naturalWidth === 320")
    with page.expect_response(lambda r: r.url.endswith("/api/shader")):
        card.press("Enter")
    assert estado(page)["shader"] == "cintas_de_luz"
    search.fill("no exact matches")
    expect(page.get_by_text("No results.", exact=True)).to_be_visible()


def probar_biblioteca(browser):
    """Library: filter chips, favourites, chunked grid, marker on the shader on screen, demos and projects with confirmations."""
    for size in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
        with servidor() as url:
            probar_biblioteca_en(browser, url, size)


def probar_biblioteca_en(browser, url, size):
    mobile = size["width"] < 500
    context = browser.new_context(viewport=size, is_mobile=mobile, has_touch=mobile)
    context.add_init_script(FULL_VIEW)
    page = context.new_page()
    page.set_default_timeout(8000)
    errores = []
    page.on("pageerror", lambda error: errores.append(str(error)))
    page.goto(url + "/#lib", wait_until="domcontentloaded")
    panel = page.locator("#p-lib")
    page.wait_for_function("document.querySelectorAll('#p-lib .lib-card').length > 0")
    assert page.evaluate("document.querySelectorAll('#p-lib .lib-card').length") <= 36   # drawn in chunks, not all at once
    page.evaluate("document.querySelector('#p-lib .lib-more button').scrollIntoView()")
    page.wait_for_function("document.querySelectorAll('#p-lib .lib-card').length > 36")
    panel.get_by_role("button", name="High cost").click()
    page.wait_for_function("[...document.querySelectorAll('#p-lib .lib-card')].every(c => c.querySelector('.chip.bad'))")
    panel.get_by_role("button", name="All costs").click()
    search = panel.get_by_role("searchbox", name="Search shaders")
    search.fill("Cintas De Luz")
    panel.get_by_role("button", name="Add to favorites: Cintas De Luz").click()
    search.fill("")
    page.wait_for_function("document.querySelector('#p-lib .lib-card')?.dataset.shader === 'cintas_de_luz'")   # favourites first
    with page.expect_response(lambda r: r.url.endswith("/api/shader")):
        panel.get_by_role("button", name="Cintas De Luz", exact=True).click()
    page.wait_for_function("document.querySelector('#p-lib .lib-card.on')?.dataset.shader === 'cintas_de_luz'")
    assert estado(page)["values"]["deckA"] == "neon"          # tapping a shader makes sure a deck shows it
    # a show with content is protected: Load asks, Cancel keeps it
    page.evaluate("App.post('/api/scene', { action: 'save', name: 'Keep me', fade: 0 })")
    page.wait_for_function("App.state.show.scenes.length === 1")
    panel.get_by_role("button", name="Load Neon stage").click()
    dialog = page.locator("dialog[open]")
    expect(dialog).to_contain_text("replaces the open show")
    dialog.get_by_role("button", name="Cancel").click()
    assert estado(page)["show"]["scenes"][0]["name"] == "Keep me"
    # save it as a project: now a Load is safe without asking, and the project can be loaded back
    panel.get_by_label("Project name").fill("Gala 2026")
    panel.get_by_role("button", name="Save project").click()
    page.wait_for_function("App.state.projects.includes('Gala 2026')")
    page.wait_for_function("App.projectStatus() === 'saved'")
    panel.get_by_role("button", name="Load Neon stage").click()
    page.wait_for_function("App.state.show.name === 'Neon Stage'")
    assert page.locator("dialog[open]").count() == 0
    page.wait_for_function("App.projectStatus() === 'unsaved'")
    panel.get_by_role("button", name="Load project Gala 2026").click()
    dialog = page.locator("dialog[open]")
    dialog.get_by_role("button", name="Load").click()      # the demo is not saved as a project: asks first
    page.wait_for_function("App.state.show.name === 'Gala 2026'")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    assert not errores, errores
    context.close()


def probar_enlaces_de_salida(page):
    root = page.url.split("#")[0].rstrip("/")
    result = page.request.post(root + "/api/output", data={
        "action": "add", "output": {"name": "Background", "brightness": .8},
    })
    assert result.ok
    page.get_by_role("button", name="Inputs", exact=True).click()
    target = "outputs.1.brightness"
    select = page.locator(".pin-learnsel")
    expect(select.locator(f'option[value="{target}"]')).to_contain_text("Background")
    target_count = select.locator(f'option[value="{target}"]').count()
    assert target_count == 1
    select.select_option(target)
    page.get_by_role("button", name="⚡ Learn", exact=True).click()
    page.get_by_text("No hardware? Simulate one").click()
    page.get_by_label("Source to simulate").select_option("__other")
    page.get_by_label("Source id").fill("midi.cc.1.12")
    page.get_by_role("button", name="Send", exact=True).click()
    row = page.locator(".pin-brow").filter(has_text="midi.cc.1.12")
    expect(row).to_contain_text("Background")
    expect(row.locator('input[type="number"]').nth(0)).to_have_value("0")
    high = row.locator('input[type="number"]').nth(1)
    expect(high).to_have_value("1.5")
    high.focus()
    page.evaluate("App.refresh()")
    expect(high).to_be_focused()
    page.request.post(root + "/api/input", data={"source": "midi.cc.1.12", "value": .5})
    page.wait_for_function("App.state.outputValues['outputs.1.brightness'] === .75")
    assert estado(page)["show"]["outputs"][1]["brightness"] == .8

    page.request.post(root + "/api/output", data={
        "action": "set", "index": 1, "patch": {"name": "Side"},
    })
    expect(row).to_contain_text("Side")
    expect(select.locator(f'option[value="{target}"]')).to_contain_text("Side")

    # The internal LFOs are linked from the monitor, without entering Learn mode.
    page.request.post(root + "/api/tempo", data={
        "action": "configure", "tempo": {"enabled": True, "lfos": [
            {"id": 1, "wave": "ramp", "beats": 1},
        ]},
    })
    page.get_by_role("button", name="Link Slow wave 1 to a control").click()
    page.locator("dialog.pin-dlg").get_by_label("Search controls").fill("gamma")
    page.locator('dialog.pin-dlg [data-param="outputs.0.gamma"]').click()
    expect(page.locator(".pin-brow").filter(has_text="lfo.1")).to_contain_text("Gamma")
    assert estado(page)["show"]["bindings"][-1]["param"] == "outputs.0.gamma"

def probar_calibracion_de_salida(page):
    panel = page.locator("#p-proj")
    page.get_by_role("button", name="Projection", exact=True).click()
    panel.get_by_role("button", name="Color calibration", exact=True).click()
    expect(panel.get_by_role("button", name="Color calibration", exact=True)).to_have_attribute("aria-expanded", "true")
    panel.get_by_role("button", name="Calibrate color").click()
    step = panel.get_by_role("combobox", name="Calibration card")
    expect(step).to_be_visible()
    expect(step).to_have_value("black")
    expect(panel.get_by_text("black level", exact=False).first).to_be_visible()
    black = panel.get_by_label("Black R", exact=True)
    with page.expect_response(lambda r: r.url.endswith("/api/output")):
        black.focus()
        black.press("ArrowRight")
    page.wait_for_function("App.state.show.outputs[0].blackLevel.r > 0")
    step.select_option("gray")
    page.wait_for_function("App.state.show.outputs[0].calibrationPattern === 'gray'")
    gamma = panel.get_by_label("Gamma G", exact=True)
    with page.expect_response(lambda r: r.url.endswith("/api/output")):
        gamma.focus()
        gamma.press("ArrowRight")
    page.wait_for_function("App.state.show.outputs[0].gammaRGB.g > 1")
    step.select_option("rgb")
    page.wait_for_function("App.state.show.outputs[0].calibrationPattern === 'rgb'")
    panel.get_by_role("button", name="Finish calibration").click()
    page.wait_for_function("App.state.show.outputs[0].calibrationPattern === 'off'")
    state = estado(page)["show"]["outputs"]
    assert state[0]["blackLevel"]["r"] > 0 and state[0]["gammaRGB"]["g"] > 1
    assert state[1]["blackLevel"] == dict.fromkeys("rgb", 0)
    assert state[1]["gammaRGB"] == dict.fromkeys("rgb", 1)

    panel.get_by_role("button", name="2 Side").click()
    panel.get_by_role("button", name="Calibrate color").click()
    page.wait_for_function("App.state.show.outputs[1].calibrationPattern === 'black'")
    panel.get_by_role("button", name="1 main").click()
    panel.get_by_role("button", name="2 Side").click()
    expect(step).to_have_value("black")
    panel.get_by_role("button", name="Finish calibration").click()
    page.wait_for_function("App.state.show.outputs[1].calibrationPattern === 'off'")


def preparar_video(folder):
    project = {
        "id": "escaleta", "name": "Test rundown", "output": {"zoom": 1, "x": 0, "y": 0},
        "cues": [
            {"name": "Reticle", "kind": "scene", "source": "grid", "hue": 180, "speed": 1},
            {"name": "Orbit", "kind": "video", "source": "Toma.v1.mp4", "hue": 180, "speed": 1},
        ],
    }
    (folder / "escaleta.json").write_text(json.dumps(project), encoding="utf-8")
    # A pack with one poster: the clip that is uploaded later shows its title, picture and credits.
    for sub in ("packs", "posters"):
        (folder / "media" / sub).mkdir(parents=True, exist_ok=True)
    (folder / "media/packs/studies.json").write_text(json.dumps({"author": "Ann", "license": "MIT", "clips": {
        "Toma.v1.mp4": {"title": "Blue waves", "collection": "Water"}}}), encoding="utf-8")
    poster = next((ROOT / "assets/thumbs").glob("*.jpg"))
    (folder / "media/posters/Toma.v1.jpg").write_bytes(poster.read_bytes())


def probar_video(page, url):
    page.get_by_role("button", name="Library", exact=True).click()
    file = page.get_by_label("Local file")
    file.set_input_files({"name": "Toma.v1.mp4", "mimeType": "video/mp4",
                          "buffer": (ROOT / "assets/orbita.mp4").read_bytes()})
    with page.expect_response(lambda response: response.url.endswith("/api/clips/Toma.v1.mp4")) as result:
        page.get_by_role("button", name="Upload MP4", exact=True).click()
    assert result.value.status == 201
    page.get_by_label("Video rundown").select_option("escaleta")
    page.get_by_role("button", name="Import rundown").click()
    page.wait_for_function("App.state.scene.current === 'Reticle'")
    endpoint = url + "/api/clips/import"
    stored = page.request.get(url + "/api/escaletas").json()
    page.route(endpoint, lambda route: route.fulfill(status=201, json={**stored, "name": "Toma.v1.mp4", "projects": []}))
    page.get_by_label("MP4 URL").fill("https://example.org/Toma.v1.mp4")
    with page.expect_response(endpoint) as response:
        page.get_by_role("button", name="Import URL").click()
    assert response.value.request.post_data_json == {"url": "https://example.org/Toma.v1.mp4"}
    page.unroute(endpoint)
    card = page.get_by_role("option", name="Blue waves")
    expect(card).to_have_attribute("aria-selected", "true")
    expect(page.get_by_text("By Ann · Licence: MIT")).to_be_visible()
    page.wait_for_function("document.querySelector('.cg-card img')?.naturalWidth > 0")
    page.get_by_label("Clip collection").select_option("Water")
    page.get_by_label("Loop mode").select_option("crossfade")
    page.get_by_label("Dissolve (s)").fill("0.8")
    with page.expect_response(lambda response: response.url.endswith("/api/update")):
        page.get_by_role("button", name="Play clip", exact=True).click()
    values = page.request.get(url + "/api/state").json()["values"]
    assert (values["clip"], values["vmode"], values["vfade"]) == ("Toma.v1.mp4", "crossfade", .8)
    page.get_by_role("button", name="Library", exact=True).click()
    page.get_by_role("checkbox", name="Loop clip").uncheck()
    page.get_by_text("Trim clip", exact=True).click()
    page.get_by_label("Start (%)", exact=True).fill("15")
    page.get_by_label("End (%)", exact=True).fill("70")
    with page.expect_response(lambda response: response.url.endswith("/api/update")):
        page.get_by_role("button", name="Play clip", exact=True).click()
    values = page.request.get(url + "/api/state").json()["values"]
    assert (values["mix"], values["vloop"], values["vin"], values["vout"]) == (1, False, .15, .7)
    page.get_by_role("button", name="Library", exact=True).click()
    page.get_by_label("Search clips").fill("nothing like it")
    expect(page.get_by_text("No clips match.")).to_be_visible()
    page.get_by_label("Search clips").fill("toma")
    card.click()
    with page.expect_response(lambda response: response.url.endswith("/api/update")):
        page.get_by_role("button", name="Mix clip with shader").click()
    values = page.request.get(url + "/api/state").json()["values"]
    assert (values["deckA"], values["deckB"], values["mix"]) == ("neon", "live", .5)


def probar_acceso(page, url, token):
    page.goto(url, wait_until="domcontentloaded")
    expect(page.get_by_role("button", name="Access", exact=True)).to_be_visible()
    assert page.request.post(url + "/api/update", data={"hue": .8}).status == 401
    assert page.request.post(url + "/api/clips/import", data={"url": "https://example.org/v.mp4"}).status == 401
    page.locator("#bo").click()
    field = page.get_by_label("Operator token")
    expect(field).to_be_visible()
    expect(page.locator("dialog.dlg.access-dialog[open]")).to_have_count(1)
    field.press("Escape")
    expect(field).to_be_hidden()
    page.locator("#bo").click()
    expect(field).to_be_visible()
    field.fill(token)
    page.get_by_role("button", name="Enter", exact=True).click()
    expect(page.get_by_role("button", name="Operator", exact=True)).to_be_visible()
    page.locator("#bo").click()
    expect(page.locator("#bo")).to_contain_text("BLACKOUT")
    page.wait_for_function("'midi.cc.1.1' in App.state.inputs")
    page.get_by_role("button", name="Operator", exact=True).click()
    expect(page.get_by_role("button", name="Access", exact=True)).to_be_visible()
    page.goto(url + "/#operator=" + token, wait_until="domcontentloaded")
    expect(page.get_by_role("button", name="Operator", exact=True)).to_be_visible()
    assert token not in page.url


def test_play(page):
    """The first page: looks, held effects, autopilot, sliders and the way back, on a phone."""
    page.evaluate("App.select('play')")
    root = page.locator("#p-play")
    play = lambda: page.request.get(page.url.split("#")[0].rstrip("/") + "/api/state").json()["play"]
    expect(root.locator(".pl-stage img")).to_be_visible()                  # the picture is on without asking
    before = page.evaluate("JSON.stringify(App.state.show)")
    root.get_by_role("button", name="Cosmos", exact=True).tap()
    tiles = root.locator(".pl-tile")
    expect(tiles).to_have_count(8)
    page.wait_for_function("""[...document.querySelectorAll('.pl-tile')].every(async tile => {
        const image = new Image(); image.src = tile.style.backgroundImage.slice(5, -2); await image.decode(); return true; })""")
    tiles.nth(2).tap()
    expect(tiles.nth(2)).to_have_attribute("aria-pressed", "true")
    expect(root.locator(".pl-now b")).to_have_text("Wormhole")
    assert play()["look"] == "cosmos_3"

    swirl = root.locator("[data-hit=swirl]")
    swirl.scroll_into_view_if_needed()
    swirl.dispatch_event("pointerdown", {"pointerId": 1, "button": 0, "bubbles": True})
    page.wait_for_function("App.state.play.hits.includes('swirl')")
    page.evaluate("dispatchEvent(new Event('blur'))")                      # the phone goes to another app
    page.wait_for_function("!App.state.play.hits.length")
    swirl.focus()
    page.keyboard.down("Enter")
    page.wait_for_function("App.state.play.hits.includes('swirl')")
    page.keyboard.up("Enter")
    page.wait_for_function("!App.state.play.hits.length")

    root.get_by_label("Speed").fill("100")
    page.wait_for_function("App.state.values.speed === 3")
    auto = root.locator(".pl-auto")
    auto.tap()
    expect(auto).to_have_attribute("aria-pressed", "true")
    expect(auto).to_contain_text("Next look in")
    root.get_by_label("Autopilot changes every").select_option("10")
    page.wait_for_function("App.state.play.autopilot.seconds === 10 && App.state.play.autopilot.on")
    auto.tap()
    expect(auto).to_have_attribute("aria-pressed", "false")
    root.get_by_role("button", name="Moves with music: on").tap()
    expect(root.locator(".pl-sound p")).to_have_text("The picture ignores the sound.")
    root.get_by_role("button", name="Surprise me").tap()
    page.wait_for_function("App.state.play.look !== 'cosmos_3'")
    root.get_by_role("button", name="Back to my show").tap()
    page.wait_for_function("App.state.play.look === null")
    assert page.evaluate("JSON.stringify(App.state.show)") == before       # none of this edited the show

    page.keyboard.press("1")
    page.wait_for_function("App.state.play.look === 'cosmos_1'")
    root.get_by_role("button", name="Keep as a scene").tap()
    page.get_by_role("button", name="Keep", exact=True).tap()
    root.get_by_role("button", name="My scenes").tap()
    expect(tiles).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    small = page.evaluate("""[...document.querySelectorAll('#p-play button, #p-play select')].filter(e => e.offsetParent)
        .map(e => [e.textContent, e.getBoundingClientRect().height]).filter(([, h]) => h < 44)""")
    assert not small, small


# Draws one stroke per path on the pad of a /touch page, with pointers of its own, over about half a second.
DRAW_ON_PAD = """paths => new Promise(done => {
  const pad = document.getElementById('pad'), box = pad.getBoundingClientRect();
  const send = (type, i, t) => {
    const [x0, y0, x1, y1] = paths[i];
    pad.dispatchEvent(new PointerEvent(type, { pointerId: 11 + i, button: 0, bubbles: true,
      clientX: box.left + (x0 + (x1 - x0) * t) * box.width, clientY: box.top + (y0 + (y1 - y0) * t) * box.height }));
  };
  paths.forEach((_, i) => send('pointerdown', i, 0));
  let step = 0;
  const timer = setInterval(() => {
    step++;
    paths.forEach((_, i) => send('pointermove', i, Math.min(1, step / 20)));
    if (step < 26) return;
    clearInterval(timer);
    paths.forEach((_, i) => send('pointerup', i, 1));
    done();
  }, 25);
})"""


def test_touch_pad(page):
    """Touch the wall: from Play to the pad, a look that answers, two phones drawing on the picture, nothing that scrolls."""
    base = page.url.split("#")[0].rstrip("/")
    state = lambda: page.request.get(base + "/api/state").json()
    send = lambda path, body: page.request.post(base + path, data=body)
    send("/api/update", {"blackout": False})
    send("/api/play", {"action": "look", "id": "chill_5"})          # a look that ignores fingers
    send("/api/preview", {"enabled": True})
    page.evaluate("App.select('play')")
    page.locator("#p-play .pl-touch").tap()
    page.wait_for_url("**/touch")
    line, offer = page.locator("#line"), page.locator("#offer")
    expect(line).to_contain_text("does not answer to touch")
    offer.tap()
    expect(line).to_have_text("Light Paint is on the wall.")
    assert state()["play"]["look"] == "touch_1"
    expect(page.locator("#looks button[aria-pressed=true]")).to_contain_text("Light Paint")
    shape = page.locator("#pad").bounding_box()
    assert abs(shape["width"] / shape["height"] - 16 / 9) < .03, shape        # the desk of this check draws 640x360
    page.wait_for_timeout(1200)                                               # past the fade to the new look

    other = page.context.browser.new_context(viewport={"width": 844, "height": 390}, is_mobile=True, has_touch=True)
    phone = other.new_page()
    errors = []
    phone.on("pageerror", lambda error: errors.append(str(error)))
    phone.goto(base + "/touch")
    expect(phone.locator("#looks button")).to_have_count(6)
    page.evaluate("localStorage.setItem('touch.colour', '0')")
    phone.evaluate("localStorage.setItem('touch.colour', '5')")               # pink and turquoise
    page.reload()
    phone.reload()
    for each in (page, phone):
        expect(each.locator("#looks button")).to_have_count(6)
    for each in (page, phone):
        each.evaluate("() => { window.sent = []; const f = window.fetch; window.fetch = (u, o) => { "
                      "if (u === '/api/touch' && o && o.body) sent.push(JSON.parse(o.body)); return f(u, o); }; }")
    phone.evaluate("paths => { window.drawn = (%s)(paths); }" % DRAW_ON_PAD, [[.15, .7, .85, .7]])
    page.evaluate(DRAW_ON_PAD, [[.15, .25, .85, .25]])
    phone.evaluate("window.drawn")

    def lit(x, y):
        """The brightest colour of the monitor picture around a point."""
        image = Image.open(io.BytesIO(page.request.get(base + "/preview.jpg").body())).convert("RGB")
        x, y = int(x * image.width), int(y * image.height)
        return max((image.getpixel((x + dx, y + dy)) for dx in (-3, 0, 3) for dy in (-4, -2, 0, 2, 4)), key=sum)

    for _ in range(40):
        pink, turquoise = lit(.5, .22), lit(.5, .66)                          # the strokes drift upwards a little
        if pink[0] > 150 and turquoise[1] > 150:
            break
        page.wait_for_timeout(100)
    assert pink[0] > 150 and pink[0] > pink[1] + 40, pink
    assert turquoise[1] > 150 and turquoise[1] > turquoise[0] + 40, turquoise
    for each in (page, phone):
        sent = each.evaluate("sent")
        assert sent[0]["points"][0]["down"] and not sent[-1]["points"][0]["down"], sent[:1] + sent[-1:]
        assert 5 <= len(sent) <= 40, len(sent)                                # about 20 a second, not one per movement

    page.locator("#colour").tap()
    expect(page.locator("#colour")).to_have_attribute("data-colour", "red")
    page.locator("#clear").tap()
    page.wait_for_function("sent.some(message => message.clear)")
    for _ in range(40):
        if sum(lit(.5, .22)) < 200:
            break
        page.wait_for_timeout(100)
    assert sum(lit(.5, .22)) < 200, lit(.5, .22)

    phone.locator('#looks button[data-look="touch_2"]').tap()
    expect(phone.locator("#line")).to_have_text("Splash is on the wall.")
    phone.get_by_role("button", name="Undo").tap()
    page.wait_for_function("document.querySelector('#looks [aria-pressed=true]')?.dataset.look === 'touch_1'")
    send("/api/update", {"blackout": True})
    expect(line).to_contain_text("blackout")
    send("/api/update", {"blackout": False})

    for each in (page, phone):
        assert each.evaluate("[scrollX, scrollY, document.documentElement.scrollHeight <= innerHeight, "
                             "document.documentElement.scrollWidth <= innerWidth]") == [0, 0, True, True]
        assert each.evaluate("getComputedStyle(document.getElementById('pad')).touchAction") == "none"
        small = each.evaluate("""[...document.querySelectorAll('button, a.btn')].map(e => [e.textContent.trim(),
            e.getBoundingClientRect()]).filter(([, box]) => box.width && (box.height < 44 || box.width < 44))""")
        assert not small, small
        pad, stage = each.locator("#pad").bounding_box(), each.locator("#stage").bounding_box()
        assert pad["width"] <= stage["width"] and pad["height"] <= stage["height"] and pad["width"] > 250, (pad, stage)
    assert not errors, errors
    other.close()
    page.goto(base + "/#play")
    page.wait_for_function("typeof App !== 'undefined' && App.state")


def test_wall_games(page):
    """A game from the Play page, a second phone at /game playing it, and Blackout taking the wall back."""
    page.evaluate("App.select('play')")
    card = page.locator(".pl-games")
    card.scroll_into_view_if_needed()
    before = page.evaluate("JSON.stringify([App.state.show, App.state.history])")
    card.get_by_role("button", name="Building Pong").tap()
    card.get_by_role("button", name="Start game").tap()
    page.wait_for_function("App.state.game.on && App.state.game.game === 'pong'")
    expect(page.locator(".pl-now b")).to_have_text("Building Pong")
    context = page.context.browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                               has_touch=True, locale="es-ES")
    phone = context.new_page()
    errors = []
    phone.on("pageerror", lambda error: errors.append(str(error)))
    phone.goto(page.url.split("#")[0].rstrip("/") + "/game")
    phone.get_by_role("button", name="Jugar").tap()
    expect(phone.locator("#colour")).to_have_text("TURQUESA")
    expect(phone.locator("#side")).to_contain_text("Equipo izquierdo")
    page.wait_for_function("App.state.game.players === 1")
    box = phone.locator("#pad").bounding_box()
    phone.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    phone.mouse.down()
    phone.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] - 4, steps=5)
    phone.mouse.up()
    expect(phone.locator("#pad")).to_have_attribute("style", re.compile(r"--at:\s*1"))
    assert phone.evaluate("[document.scrollingElement.scrollWidth, document.scrollingElement.scrollHeight]") == [390, 844]
    card.get_by_role("button", name="Whack the Window").tap()
    expect(phone.get_by_role("button", name="¡TOCA!")).to_be_visible()
    card.get_by_role("button", name="Stop game").tap()
    expect(phone.locator("#wait-title")).to_have_text("Esperando la partida")
    card.get_by_role("button", name="Start game").tap()
    page.wait_for_function("App.state.game.on")
    page.locator("#bo").tap()
    page.wait_for_function("!App.state.game.on && App.state.game.ended === 'Blackout'")
    page.locator("#bo").tap()
    page.wait_for_function("!App.state.values.blackout")
    assert page.evaluate("JSON.stringify([App.state.show, App.state.history])") == before
    assert not errors, errors
    context.close()


def test_running_a_show(page):
    """A show run from a phone: what counts as an edit, who is changing the picture, the remote and one place to open."""
    scene = "cmd => App.post('/api/scene', cmd)"
    clear = "() => document.querySelectorAll('#toasts > *').forEach(toast => toast.remove())"
    chip, bar, root = page.locator("#live-chip"), page.locator("#live-bar"), page.locator("#p-play")
    status = page.locator("#proj-name .pn-status")
    page.evaluate("async () => { for (const s of App.state.show.scenes) await App.post('/api/scene', {action: 'delete', name: s.name}); }")
    for name, hue in (("Intro", .1), ("Verse", .5), ("Outro", .9)):
        page.evaluate("hue => App.post('/api/update', {hue})", hue)
        page.evaluate(scene, {"action": "save", "name": name, "fade": 1})
    page.evaluate("App.post('/api/update', {deckA: 'live', clip: 'nav_copos.mp4'})")
    page.evaluate(scene, {"action": "save", "name": "Snow", "fade": 1})
    page.evaluate("App.post('/api/update', {deckA: 'neon', clip: ''})")
    page.evaluate(scene, {"action": "set_cues", "cues": ["Verse", "Intro", "Outro", "Snow"]})
    page.evaluate("App.project('save', 'Friday')")
    page.evaluate("async () => { await App.post('/api/update', {level: .5}); await App.project('save', 'Saturday'); }")
    page.evaluate("App.project('load', 'Friday')")
    page.evaluate(clear)

    # Play: the show's scenes first, in cue order, with what is missing; the bar is the one way to the next scene
    page.evaluate("App.select('play')")
    tiles = root.locator(".pl-tile")
    expect(root.locator(".pl-tabs button").first).to_have_text("My scenes")
    expect(tiles.locator(".pl-name")).to_have_text(["Verse", "Intro", "Outro", "Snow"])
    expect(tiles.nth(3).locator(".pl-miss")).to_have_text("⚠ Missing nav_copos.mp4")
    expect(bar).to_be_visible()
    expect(root.get_by_role("button", name="Next scene ›")).to_be_hidden()
    expect(chip).to_be_hidden()
    bar.locator(".lb-go").tap()
    page.wait_for_function("App.state.scene.current === 'Verse'")
    tiles.nth(2).tap()
    page.wait_for_function("App.state.scene.current === 'Outro'")
    page.wait_for_timeout(700)
    expect(status).to_have_text("All changes saved")       # moving through the show is not an edit
    page.evaluate("App.set({level: .3})")
    expect(status).to_have_text("Unsaved changes")

    # Auto from the bar; a look chosen by hand keeps the wall, and the chip offers to carry on
    bar.get_by_role("button", name="Start auto, every 10 s").tap()
    expect(chip).to_contain_text("Auto · next in")
    root.get_by_role("button", name="Party", exact=True).tap()
    tiles.nth(1).tap()
    expect(chip).to_contain_text("Auto stopped by your look")
    assert page.evaluate("!App.state.scene.auto.on && !!App.state.play.look")
    page.wait_for_timeout(700)
    chip.get_by_role("button", name="Resume").tap()
    expect(chip).to_contain_text("Auto · next in")
    page.wait_for_timeout(700)
    chip.get_by_role("button", name="Stop").tap()
    expect(chip).to_be_hidden()

    # A clicker steps the scenes, but not from a text box; panels open at their top; Perform stays after a reload
    page.evaluate("document.activeElement.blur()")
    page.evaluate(scene, {"action": "launch", "index": 0})
    page.keyboard.press("PageDown")
    page.wait_for_function("App.state.scene.cue === 1")
    page.wait_for_timeout(400)
    page.keyboard.press("ArrowLeft")
    page.wait_for_function("App.state.scene.cue === 0")
    page.locator("#main").evaluate("m => m.scrollTop = m.scrollHeight")
    page.evaluate("App.select('scenes')")
    assert page.locator("#main").evaluate("m => m.scrollTop") == 0
    name = page.locator("#p-scenes").get_by_label("Scene name")
    name.focus()
    page.keyboard.press("PageDown")
    page.wait_for_timeout(400)
    assert page.evaluate("App.state.scene.cue") == 0
    page.get_by_role("button", name="Perform mode", exact=True).tap()
    page.reload()
    page.wait_for_function("App.state && App.live.active")
    page.get_by_role("button", name="Perform mode", exact=True).tap()
    page.evaluate(clear)

    # Scenes: the cue list first; edit where the scene is; move a cue with one choice
    page.evaluate("App.select('scenes')")
    panel = page.locator("#p-scenes")
    top = lambda label: panel.locator(f'section[aria-label="{label}"]').bounding_box()["y"]
    assert top("Cue list") < top("Scenes") < top("Save this look")
    card = panel.locator(".sc-card[data-scene='Intro']")
    expect(panel.locator(".sc-card[data-scene='Snow'] .sc-miss")).to_contain_text("nav_copos.mp4")
    current = page.evaluate("App.state.scene.current")
    card.locator("summary").tap()
    card.get_by_role("button", name="Fade and transition of Intro").tap()
    dialog = page.locator("dialog[open]")
    dialog.get_by_role("button", name="Fade 5 s").tap()
    dialog.get_by_label("Use for all scenes").check()
    dialog.get_by_role("button", name="Apply").tap()
    page.wait_for_function("App.state.show.scenes.every(s => s.fade === 5)")
    assert page.evaluate("App.state.scene.current") == current
    page.locator(".toast").get_by_role("button", name="Undo").tap()
    page.wait_for_function("App.state.show.scenes.every(s => s.fade === 1)")
    page.evaluate(clear)
    panel.get_by_role("button", name="Move cue 4 to another place").tap()
    page.locator("dialog[open] select").select_option("1")
    page.locator("dialog[open]").get_by_role("button", name="Move", exact=True).tap()
    page.wait_for_function("App.state.show.cues.join() === 'Verse,Snow,Intro,Outro'")

    # The show's name is the one place to open: it warns about unsaved changes and lands on Play
    page.locator("#proj-name").tap()
    menu = page.locator("dialog.show-menu")
    expect(menu.locator("li [aria-current=true]")).to_contain_text("Friday")
    menu.get_by_role("button", name="Saturday").tap()
    page.get_by_role("button", name="Open anyway").tap()
    expect(page.locator("#proj-name .pn-name")).to_have_text("Saturday")
    assert page.evaluate("App.current") == "play"
    expect(root.locator(".pl-tabs button[aria-pressed=true]")).to_have_text("My scenes")
    page.evaluate(clear)

    # A timeline: the chip says it, a scene launched by hand holds it, and the Timeline page says what runs the show
    page.evaluate("""async () => { const show = App.show();
        show.duration = 900; show.performance = {events: [{id: 'e1', name: 'Later', beat: 600, scene: 'Intro'}]};
        await App.configure(show); }""")
    page.evaluate("App.select('timeline')")
    expect(page.locator("#p-timeline .tl-other h3")).to_have_text("This show runs on 1 timed event")
    expect(page.locator("#p-timeline").get_by_role("button", name="Open Arrangement")).to_be_visible()
    bar_play = "App.transport('play')"
    page.evaluate(bar_play)
    expect(chip).to_contain_text("next scene in")
    page.evaluate("""async () => { const show = App.show();
        show.tracks = [{param: 'hue', keys: [{t: 0, value: .25, curve: 'hold'}]}];
        await App.configure(show); await App.post('/api/scene', {action: 'launch', name: 'Outro'}); }""")
    expect(chip).to_contain_text("Held by scene Outro")
    page.wait_for_timeout(700)
    chip.get_by_role("button", name="Resume animation").tap()
    page.wait_for_function("App.state.values.hue === .25 && !App.state.held")
    page.wait_for_timeout(700)
    chip.get_by_role("button", name="Pause").tap()
    page.wait_for_function("!App.state.playing")

    # A laptop has no bar: the page's own button goes to the next scene
    page.set_viewport_size({"width": 1366, "height": 768})
    page.evaluate("App.select('play')")
    expect(bar).to_be_hidden()
    before = page.evaluate("App.state.scene.cue")
    root.get_by_role("button", name="Next scene ›").click()
    page.wait_for_function("before => App.state.scene.cue === before + 1", arg=before)
    main = page.locator("#main").bounding_box()
    page.evaluate(scene, {"action": "auto", "on": True, "interval": 60})
    expect(chip).to_be_visible()                           # the chip floats over the panel without moving it
    assert page.locator("#main").bounding_box() == main and main["width"] > 1000
    assert chip.bounding_box()["y"] > main["y"] + main["height"] / 2
    page.evaluate(scene, {"action": "auto", "on": False})
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("App.select('mesa')")


def test_creatures(page):
    """A guest draws a fish on a phone, the operator lets it in from Play, and Stop gives the wall back."""
    base = page.url.split("#")[0].rstrip("/")
    state = lambda: page.request.get(base + "/api/state").json()
    before = page.evaluate("JSON.stringify(App.state.show)")
    page.evaluate("App.select('play')")
    card = page.locator("#p-play .pl-draw")
    card.locator("[data-world=aquarium]").tap()
    expect(card.locator("[data-world=aquarium]")).to_have_attribute("aria-pressed", "true")

    context = page.context.browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True,
                                               has_touch=True, locale="es-ES")
    phone = context.new_page()
    phone.set_default_timeout(5000)
    errors = []
    phone.on("pageerror", lambda error: errors.append(str(error)))
    phone.goto(base + "/draw")
    phone.locator("#bodies [data-kind=fish]").tap()
    board = phone.locator("#board")
    pixel = lambda x, y: phone.evaluate("([x, y]) => [...document.getElementById('board').getContext('2d')"
                                        ".getImageData(x, y, 1, 1).data.slice(0, 3)]", [x, y])
    phone.wait_for_function("document.getElementById('board').getContext('2d').getImageData(262, 112, 1, 1).data[3] === 255")
    fin = pixel(262, 112)                      # the fish is painted on the next frame, not on the tap
    phone.locator('#colours [data-colour="#ff4757"]').tap()
    phone.locator("#tools [data-tool=fill]").tap()
    box = board.bounding_box()
    board.tap(position={"x": 240 / 512 * box["width"], "y": 190 / 512 * box["height"]})
    phone.wait_for_function("document.getElementById('board').getContext('2d').getImageData(240, 190, 1, 1).data[1] < 120")
    assert pixel(262, 112) == fin, "the bucket fills the body, not the fin next to it"
    fits = phone.evaluate("document.getElementById('send').getBoundingClientRect().bottom <= innerHeight"
                          " && document.documentElement.scrollHeight <= innerHeight")
    assert fits, "the whole drawing screen fits on a phone"
    phone.locator("#send").tap()
    expect(phone.locator("#done")).to_be_visible()
    expect(phone.locator("#jump")).to_be_hidden()                          # still waiting for a yes

    expect(card.locator(".cr-wait")).to_be_visible()
    card.locator(".cr-yes").tap()
    page.wait_for_function("App.state.creatures.wall === 1")
    expect(phone.locator("#jump")).to_be_visible()
    phone.locator("#jump").tap()
    card.locator(".cr-clear").tap()
    page.wait_for_function("App.state.creatures.wall === 0")
    page.locator("#toasts").get_by_role("button", name="Undo").tap()
    page.wait_for_function("App.state.creatures.wall === 1")
    small = page.evaluate("""[...document.querySelectorAll('.pl-draw button, .pl-draw label')].filter(e => e.offsetParent)
        .map(e => [e.textContent, e.getBoundingClientRect().height]).filter(([, h]) => h < 44)""")
    assert not small, small
    card.locator(".cr-stop").tap()
    page.wait_for_function("!App.state.creatures.on")
    assert page.evaluate("JSON.stringify(App.state.show)") == before and not state()["creatures"]["on"]
    card.locator(".cr-clear").tap()
    context.close()
    assert not errors, errors


def maximo_jpeg(page):
    response = page.request.get(page.url.split("#")[0].rstrip("/") + "/preview.jpg")
    with Image.open(io.BytesIO(response.body())) as image:
        assert image.size == (320, 180)
        return max(hi for _, hi in image.getextrema())


if __name__ == "__main__":
    main()
