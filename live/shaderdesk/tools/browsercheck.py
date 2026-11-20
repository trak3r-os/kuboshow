#!/usr/bin/env python3
"""Prueba de interacción de la Mesa en Chromium headless (Playwright)."""
import io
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


@contextmanager
def servidor():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with TemporaryDirectory() as temp:
        with open(Path(temp, "desk.log"), "w+") as log:
            env = dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1")
            with subprocess.Popen(
                [sys.executable, str(ROOT / "desk.py"), "--mesa", "--mode", "640x360",
                 "--port", str(port), "--data", temp],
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
    with servidor() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page.set_default_timeout(5000)
        errores = []
        page.on("pageerror", lambda error: errores.append(str(error)))
        page.on("console", lambda message: errores.append(message.text) if message.type == "error" else None)
        page.goto(url, wait_until="domcontentloaded")
        probar_monitor(page)
        assert not errores, errores
        browser.close()
    print("OK Chromium móvil: monitor de salida, señal real y blackout")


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


def maximo_jpeg(page):
    response = page.request.get(page.url.split("#")[0].rstrip("/") + "/preview.jpg")
    with Image.open(io.BytesIO(response.body())) as image:
        assert image.size == (320, 180)
        return max(hi for _, hi in image.getextrema())


if __name__ == "__main__":
    main()
