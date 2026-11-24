#!/usr/bin/env python3
"""Prueba de interacción de la Mesa en Chromium headless (Playwright)."""
import argparse
import io
import json
import os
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
# The desk opens on Guía with the basic rail; the checks drive every panel, so start on Mesa with all of them.
FULL_VIEW = "try { localStorage.setItem('desk.view', 'all') } catch (_) {}"


@contextmanager
def servidor(token=None, seed=None):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with TemporaryDirectory() as temp:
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
                 "--port", str(port), "--data", temp, *options],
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
                        raise RuntimeError("La Mesa no responde")
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(log.read())
                    yield url
                finally:
                    process.terminate()
                    if process.wait(timeout=6):
                        log.seek(0)
                        raise RuntimeError(log.read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capturas", type=Path, help="directorio para las capturas de escritorio y móvil")
    args = parser.parse_args()
    with servidor() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.add_init_script(FULL_VIEW)
        page.set_default_timeout(5000)
        errores = []
        page.on("pageerror", lambda error: errores.append(str(error)))
        page.on("console", lambda message: errores.append(message.text) if message.type == "error" else None)
        page.goto(url + "/#mesa", wait_until="domcontentloaded")
        probar_monitor(page)
        probar_controles(page)
        probar_directo(page)
        probar_escenas(page)
        probar_tempo(page)
        probar_grabacion(page)
        probar_calidad(page)
        probar_efectos(page)
        probar_historial_y_biblioteca(page)
        probar_enlaces_de_salida(page)
        probar_calibracion_de_salida(page)
        test_projection_zones(page)
        test_zone_timelines(page)
        test_zone_crossfades(page)
        test_zone_projection_cues(page)
        test_zone_chart(page)
        assert not errores, errores
        if args.capturas:
            capturar(browser, url, args.capturas)
        browser.close()
    token = "prueba-" + "x" * 32
    with servidor(token, seed=preparar_video) as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.add_init_script(FULL_VIEW)
        page.set_default_timeout(5000)
        probar_acceso(page, url, token)
        probar_video(page, url)
        browser.close()
    print("OK Chromium móvil: monitor, blackout, decks, objeto, texto, canales, disparadores, Directo, cues, acceso y mezcla de clips")


def test_projection_zones(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 8}).ok
    page.locator('#rail button[aria-label="Proyección"]').click()
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    canvas = page.get_by_label("Projector contour editor")
    expect(canvas).to_be_visible()
    page.get_by_role("button", name="Project grid").click()
    expect(page.get_by_role("button", name="Project grid")).to_have_attribute("aria-pressed", "true")

    def draw(button, points):
        page.get_by_role("button", name=button).click()
        canvas.scroll_into_view_if_needed()
        box = canvas.bounding_box()
        for x, y in points:
            page.touchscreen.tap(box["x"] + x * box["width"], box["y"] + y * box["height"])
        page.get_by_role("button", name="Close contour").click()

    draw("Draw zone", [(0.2, 0.7), (0.5, 0.18), (0.8, 0.7)])
    name = page.get_by_label("Name", exact=True)
    name.fill("Gable")
    name.press("Tab")
    page.get_by_label("Content").select_option("pulse")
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
    before = page.evaluate("App.state.show.outputs[0].zones[0].points[0][1]")
    canvas.press("ArrowUp")
    page.wait_for_function("y => App.state.show.outputs[0].zones[0].points[0][1] < y", arg=before)
    page.get_by_label("Content").select_option("shader")
    page.wait_for_function("""() => {
      const zone = App.state.show.outputs[0].zones[0];
      return zone.mode === 'shader' && /^[\\w-]+$/.test(zone.shader);
    }""")
    expect(page.locator(".pz-root").get_by_label("Shader", exact=True)).to_be_visible()
    page.get_by_label("Content").select_option("outline")
    page.wait_for_function("App.state.show.outputs[0].zones[0].outline?.style === 'chase'")
    page.get_by_role("button", name="Neon chase preset").click()
    page.wait_for_function("App.state.show.outputs[0].zones[0].color === '#4eeaff'")
    assert page.request.post(url + "/api/configure", data=previous).ok


def test_zone_timelines(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/demo", data={"name": "christmas_eve"}).ok
    page.reload()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Zone timelines", exact=True).click()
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
    page.get_by_role("button", name="Add motion key at playhead").click()
    center = page.get_by_label("Center X", exact=True)
    center.fill("0.25")
    center.press("Tab")
    page.wait_for_function("App.state.show.outputs[0].zones[0].acts[0]?.motion[0]?.x === 0.25")
    page.get_by_label("Act content").select_option("outline")
    timeline = page.locator(".za")
    expect(timeline.get_by_label("Outline style")).to_have_value("chase")
    speed = timeline.get_by_label("Speed (loops/s)")
    speed.fill("-0.75")
    speed.press("Tab")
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
    page.get_by_role("button", name="Proyección", exact=True).click()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Zone timelines", exact=True).click()
    page.get_by_role("button", name="Blue wash", exact=True).click()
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


def test_zone_chart(page):
    url = page.url.split("#", 1)[0].rstrip("/")
    previous = page.request.get(url + "/api/state").json()["show"]
    assert page.request.post(url + "/api/configure", data={"duration": 10, "outputs": [{"zones": [
        {"name": "Wall", "points": [[.1, .2], [.4, .2], [.4, .6], [.1, .6]]},
        {"name": "Door", "points": [[.6, .2], [.9, .2], [.9, .6], [.6, .6]]},
    ]}]}).ok
    page.locator('#rail button[aria-label="Proyección"]').click()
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
    page.get_by_role("button", name="Modo Directo", exact=True).click()
    page.wait_for_function("App.state.zoneCalibration === null")
    page.get_by_role("button", name="Modo Directo", exact=True).click()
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
    page.get_by_role("button", name="Proyección", exact=True).click()
    page.get_by_role("button", name="Zones", exact=True).click()
    page.get_by_role("button", name="Zone timelines", exact=True).click()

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

    page.get_by_role("button", name="Modo Directo", exact=True).click()
    live = page.locator(".p-mesa .zc")
    expect(live.get_by_label("Armed projection cue")).to_have_value("first")
    live.get_by_role("button", name="GO projection cue").click()
    page.wait_for_function("App.state.zoneCues.last === 'first' && App.state.zoneCues.armed === 'second'")
    page.get_by_role("button", name="Modo Directo", exact=True).click()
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
        toggle = page.get_by_role("button", name="Monitor de salida")
        if toggle.get_attribute("aria-pressed") == "false":
            toggle.click()
        expect(page.get_by_role("img", name="Salida de proyección")).to_be_visible()
        page.screenshot(path=folder / f"mesa{suffix}.png", animations="disabled")
        if not suffix:
            page.get_by_role("button", name="Biblioteca", exact=True).click()
            page.wait_for_function("document.querySelector('.lib-banner img')?.naturalWidth === 320")
            page.screenshot(path=folder / "biblioteca.png", animations="disabled")
        page.close()


def probar_monitor(page):
    toggle = page.get_by_role("button", name="Monitor de salida")
    image = page.get_by_role("img", name="Salida de proyección")
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(image).to_be_hidden()
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(image).to_be_visible()
    page.wait_for_function("document.querySelector('.mesa-preview-img').naturalWidth === 320")
    previous_src = image.get_attribute("src")
    page.wait_for_function(
        "last => document.querySelector('.mesa-preview-img').getAttribute('src') !== last",
        arg=previous_src,
    )
    assert maximo_jpeg(page) > 30
    page.locator("#bo").click()
    expect(page.locator("#bo")).to_contain_text("APAGADO")
    for _ in range(20):
        if maximo_jpeg(page) <= 2:
            break
        time.sleep(.05)
    else:
        raise AssertionError("El monitor no muestra el blackout")
    page.locator("#bo").click()
    toggle.click()
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(image).to_be_hidden()


def estado(page):
    return page.request.get(page.url.split("#")[0].rstrip("/") + "/api/state").json()


def probar_controles(page):
    for key, value in (("deckA", "grid"), ("deckB", "text"), ("model", "icosphere"), ("ch0", "ninguno")):
        control = page.locator(f'[data-key="{key}"] select')
        with page.expect_response(lambda r: r.url.endswith("/api/update") and r.request.method == "POST"):
            control.select_option(value)
        page.wait_for_function(
            "([key, value]) => App.state.values[key] === value", arg=[key, value],
        )
        assert estado(page)["values"][key] == value
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        page.get_by_label("Título", exact=True).fill("Prueba en directo")
    page.wait_for_function("App.state.values.text === 'Prueba en directo'")
    assert estado(page)["values"]["text"] == "Prueba en directo"
    fader = page.get_by_label("Profundidad del texto", exact=True)
    fader.focus()
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        fader.press("ArrowRight")
    page.wait_for_function("App.state.values.depth > .25")
    assert estado(page)["values"]["depth"] > .25
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        page.get_by_label("Tipografía", exact=True).select_option("serif")
    assert estado(page)["values"]["font"] == "serif"
    page.get_by_role("button", name="Disparadores", exact=True).click()
    page.get_by_role("button", name="+ Nueva regla").click()
    page.wait_for_function("App.state.show.triggers.length === 1")
    assert len(estado(page)["show"]["triggers"]) == 1


def probar_directo(page):
    direct = page.get_by_role("button", name="Modo Directo")
    direct.click()
    expect(direct).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_role("button", name="Disparadores", exact=True)).to_be_disabled()
    expect(page.get_by_label("Título", exact=True)).to_be_hidden()
    mix = page.get_by_label("Mezcla", exact=True)
    expect(mix).to_be_visible()
    mix.focus()
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        mix.press("ArrowRight")
    page.wait_for_function("App.state.values.mix > 0")
    assert estado(page)["values"]["mix"] > 0

    direct.focus()
    page.keyboard.press("b")
    expect(page.locator("#bo")).to_contain_text("APAGADO")
    page.keyboard.press("b")
    expect(page.locator("#bo")).to_contain_text("EN VIVO")
    page.evaluate("document.activeElement.blur()")
    playing = page.evaluate("App.state.playing")
    with page.expect_response(lambda r: r.url.endswith("/api/transport")):
        page.keyboard.press(" ")
    page.wait_for_function("p => App.state.playing !== p", arg=playing)
    with page.expect_response(lambda r: r.url.endswith("/api/transport")):
        page.keyboard.press(" ")
    page.wait_for_function("p => App.state.playing === p", arg=playing)
    page.keyboard.press("Alt+2")
    assert page.evaluate("App.current") == "scenes"  # en Directo solo hay Mesa y Escenas
    page.keyboard.press("Alt+1")
    assert page.evaluate("App.current") == "mesa"
    direct.click()
    expect(direct).to_have_attribute("aria-pressed", "false")
    expect(page.get_by_role("button", name="Disparadores", exact=True)).to_be_enabled()
    expect(page.get_by_label("Título", exact=True)).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 640})
    for selector in ("#bo", "#direct"):
        box = page.locator(selector).bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= 320
        assert box["height"] >= 44


def probar_escenas(page):
    page.get_by_role("button", name="Escenas", exact=True).click()
    label = page.get_by_label("Nombre de escena")
    label.fill("Entrada")
    page.get_by_role("button", name="Guardar escena").click()
    expect(page.get_by_role("button", name="Lanzar Entrada")).to_be_visible()
    label.fill("Final")
    page.get_by_role("button", name="Guardar escena").click()
    expect(page.get_by_role("button", name="Lanzar Final")).to_be_visible()
    page.get_by_role("button", name="Lanzar Entrada").click()
    page.wait_for_function("App.state.scene.current === 'Entrada'")
    page.get_by_role("button", name="Cue siguiente").click()
    page.wait_for_function("App.state.scene.current === 'Final'")
    page.get_by_role("button", name="Modo Directo").click()
    expect(label).to_be_hidden()
    page.get_by_role("button", name="Cue anterior").click()
    page.wait_for_function("App.state.scene.current === 'Entrada'")
    page.get_by_role("button", name="Modo Directo").click()

    page.get_by_role("button", name="Disparadores", exact=True).click()
    page.get_by_label("Tipo de acción").select_option("scene")
    with page.expect_response(lambda r: r.url.endswith("/api/triggers")):
        page.get_by_label("Escena a lanzar").select_option("Final")
    base = page.url.split("#")[0].rstrip("/")
    page.request.post(base + "/api/input", data={"source": "audio.beat", "value": 1})
    page.wait_for_function("App.state.scene.current === 'Final'")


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
    page.get_by_role("button", name="Mesa", exact=True).click()
    expect(page.get_by_role("button", name="Tap tempo")).to_be_visible()


def probar_grabacion(page):
    page.get_by_role("button", name="Timeline", exact=True).click()
    boton = page.get_by_role("button", name="Grabar", exact=False)
    page.evaluate("App.transport('play')")
    page.wait_for_function("App.state.playing === true")
    boton.click()
    page.wait_for_function("App.state.recording && App.state.recording.active")
    for i in range(6):
        page.evaluate("v => App.post('/api/update', { hue: v })", i / 5)
        page.wait_for_timeout(120)
    page.get_by_role("button", name="Parar grabación").click()
    page.wait_for_function("App.state.recording && !App.state.recording.active")
    assert any(t["param"] == "hue" for t in estado(page)["show"]["tracks"])
    page.evaluate("App.transport('stop')")
    page.get_by_role("button", name="Mesa", exact=True).click()


def probar_calidad(page):
    expect(page.locator("#performance")).to_contain_text("fps")
    page.get_by_text("Rendimiento", exact=True).click()
    page.get_by_label("Resolución interna").select_option("0.67")
    page.get_by_label("MSAA").select_option("0")
    page.get_by_role("button", name="Aplicar calidad").click()
    page.wait_for_function("App.state.performance?.width === 429")
    assert estado(page)["show"]["quality"]["msaa"] == 0


def probar_efectos(page):
    control = page.get_by_role("slider", name="Viñeta")
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        control.press("End")
    assert estado(page)["values"]["vignette"] == 1
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        control.press("Home")
    assert estado(page)["values"]["vignette"] == 0


def probar_historial_y_biblioteca(page):
    value = estado(page)["values"]["vignette"]
    control = page.get_by_role("slider", name="Viñeta")
    with page.expect_response(lambda r: r.url.endswith("/api/update")):
        control.press("End")
    with page.expect_response(lambda r: r.url.endswith("/api/history")):
        page.keyboard.press("Control+z")
    assert estado(page)["values"]["vignette"] == value
    with page.expect_response(lambda r: r.url.endswith("/api/history")):
        page.keyboard.press("Control+Shift+z")
    assert estado(page)["values"]["vignette"] == 1
    page.get_by_role("button", name="Biblioteca", exact=True).click()
    search = page.get_by_role("searchbox", name="Buscar shaders")
    search.fill("Cintas De Luz")
    card = page.get_by_role("button", name="Cintas De Luz", exact=True)
    expect(card).to_be_visible()
    expect(page.get_by_text("MIT", exact=True)).to_be_visible()
    page.wait_for_function("document.querySelector('.lib-banner img')?.naturalWidth === 320")
    with page.expect_response(lambda r: r.url.endswith("/api/shader")):
        card.press("Enter")
    assert estado(page)["shader"] == "cintas_de_luz"
    search.fill("sin coincidencias exactas")
    expect(page.get_by_text("Sin resultados.", exact=True)).to_be_visible()


def probar_enlaces_de_salida(page):
    root = page.url.split("#")[0].rstrip("/")
    result = page.request.post(root + "/api/output", data={
        "action": "add", "output": {"name": "Fondo", "brightness": .8},
    })
    assert result.ok
    page.get_by_role("button", name="Entradas", exact=True).click()
    target = "outputs.1.brightness"
    select = page.locator(".pin-learnsel")
    expect(select.locator(f'option[value="{target}"]')).to_contain_text("Fondo")
    target_count = select.locator(f'option[value="{target}"]').count()
    assert target_count == 1
    select.select_option(target)
    page.get_by_role("button", name="Aprender").click()
    sim = page.locator(".pin-sim")
    sim.locator('input[type="text"]').fill("midi.cc.1.12")
    sim.get_by_role("button", name="Enviar").click()
    row = page.locator(".pin-brow").filter(has_text="midi.cc.1.12")
    expect(row).to_contain_text("Fondo")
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
        "action": "set", "index": 1, "patch": {"name": "Lateral"},
    })
    expect(row).to_contain_text("Lateral")
    expect(select.locator(f'option[value="{target}"]')).to_contain_text("Lateral")

    # Los LFO internos se enlazan desde el monitor, sin entrar en el modo Aprender.
    page.request.post(root + "/api/tempo", data={
        "action": "configure", "tempo": {"enabled": True, "lfos": [
            {"id": 1, "wave": "ramp", "beats": 1},
        ]},
    })
    lfo = page.locator(".pin-card").filter(has_text="lfo.1")
    lfo.get_by_role("button", name="Enlazar").click()
    lfo.locator(".pin-bindsel").select_option("outputs.0.gamma")
    lfo.get_by_role("button", name="Aplicar", exact=True).click()
    expect(page.locator(".pin-brow").filter(has_text="lfo.1")).to_contain_text("Gamma")
    assert estado(page)["show"]["bindings"][-1]["param"] == "outputs.0.gamma"

def probar_calibracion_de_salida(page):
    panel = page.locator("#p-proj")
    page.get_by_role("button", name="Proyección", exact=True).click()
    panel.get_by_role("button", name="Calibrar color").click()
    step = panel.get_by_role("combobox", name="Carta de calibración")
    expect(step).to_be_visible()
    expect(step).to_have_value("black")
    expect(panel.get_by_text("nivel de negro", exact=False).first).to_be_visible()
    black = panel.get_by_label("Negro R", exact=True)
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
    panel.get_by_role("button", name="Finalizar calibración").click()
    page.wait_for_function("App.state.show.outputs[0].calibrationPattern === 'off'")
    state = estado(page)["show"]["outputs"]
    assert state[0]["blackLevel"]["r"] > 0 and state[0]["gammaRGB"]["g"] > 1
    assert state[1]["blackLevel"] == dict.fromkeys("rgb", 0)
    assert state[1]["gammaRGB"] == dict.fromkeys("rgb", 1)

    panel.get_by_role("button", name="2 Lateral").click()
    panel.get_by_role("button", name="Calibrar color").click()
    page.wait_for_function("App.state.show.outputs[1].calibrationPattern === 'black'")
    panel.get_by_role("button", name="1 main").click()
    panel.get_by_role("button", name="2 Lateral").click()
    expect(step).to_have_value("black")
    panel.get_by_role("button", name="Finalizar calibración").click()
    page.wait_for_function("App.state.show.outputs[1].calibrationPattern === 'off'")


def preparar_video(folder):
    project = {
        "id": "escaleta", "name": "Escaleta de prueba", "output": {"zoom": 1, "x": 0, "y": 0},
        "cues": [
            {"name": "Retícula", "kind": "scene", "source": "grid", "hue": 180, "speed": 1},
            {"name": "Órbita", "kind": "video", "source": "Toma.v1.mp4", "hue": 180, "speed": 1},
        ],
    }
    (folder / "escaleta.json").write_text(json.dumps(project), encoding="utf-8")


def probar_video(page, url):
    page.get_by_role("button", name="Biblioteca", exact=True).click()
    file = page.get_by_label("Archivo local")
    file.set_input_files({"name": "Toma.v1.mp4", "mimeType": "video/mp4",
                          "buffer": (ROOT / "assets/orbita.mp4").read_bytes()})
    with page.expect_response(lambda response: response.url.endswith("/api/clips/Toma.v1.mp4")) as result:
        page.get_by_role("button", name="Subir MP4", exact=True).click()
    assert result.value.status == 201
    page.get_by_label("Escaleta de vídeo").select_option("escaleta")
    page.get_by_role("button", name="Importar escaleta").click()
    page.wait_for_function("App.state.scene.current === 'Retícula'")
    page.get_by_label("Clip MP4", exact=True).select_option("Toma.v1.mp4")
    with page.expect_response(lambda response: response.url.endswith("/api/update")):
        page.get_by_role("button", name="Mezclar clip con shader").click()
    values = page.request.get(url + "/api/state").json()["values"]
    assert (values["deckA"], values["deckB"], values["mix"]) == ("neon", "live", .5)


def probar_acceso(page, url, token):
    page.goto(url, wait_until="domcontentloaded")
    expect(page.get_by_role("button", name="Acceso", exact=True)).to_be_visible()
    assert page.request.post(url + "/api/update", data={"hue": .8}).status == 401
    page.locator("#bo").click()
    field = page.get_by_label("Token de operador")
    expect(field).to_be_visible()
    field.fill(token)
    page.get_by_role("button", name="Entrar", exact=True).click()
    expect(page.get_by_role("button", name="Operador", exact=True)).to_be_visible()
    page.locator("#bo").click()
    expect(page.locator("#bo")).to_contain_text("APAGADO")
    page.wait_for_function("'midi.cc.1.1' in App.state.inputs")
    page.get_by_role("button", name="Operador", exact=True).click()
    expect(page.get_by_role("button", name="Acceso", exact=True)).to_be_visible()
    page.goto(url + "/#operator=" + token, wait_until="domcontentloaded")
    expect(page.get_by_role("button", name="Operador", exact=True)).to_be_visible()
    assert token not in page.url


def maximo_jpeg(page):
    response = page.request.get(page.url.split("#")[0].rstrip("/") + "/preview.jpg")
    with Image.open(io.BytesIO(response.body())) as image:
        assert image.size == (320, 180)
        return max(hi for _, hi in image.getextrema())


if __name__ == "__main__":
    main()
