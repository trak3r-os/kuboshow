#!/usr/bin/env python3
"""
Independent Shaderbang desk for KuboShow.
"""
import argparse
import json
import os
import re
import signal
import sys
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import unquote

import catalog
import hubctl
from operator_access import OperatorMixin, load_access
from show import Store
from video_library import ClipLibrary
from video_project import MAX_UPLOAD

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
THUMBS_DIR = Path(__file__).resolve().parent / "assets" / "thumbs"
DEFAULT_SHADER = "neon"
MAX_BODY = 256 * 1024


class Handler(OperatorMixin, BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self) -> None:
        if self.path == "/api/access":
            self._operator_state()
        elif self.path == "/":
            self._serve_html()
        elif self.path.partition("?")[0] == "/preview.jpg":
            self._serve_preview()
        elif self.path == "/api/state":
            self._serve_state()
        elif self.path == "/api/escaletas":
            media = self.server.store.media
            self._send_json(200, media.catalog() if media else {"projects": [], "clips": []})
        elif self.path == "/api/shaders":
            self._serve_shaders()
        elif self.path == "/api/hub":
            self._serve_hub(detect=False)
        elif self.path == "/api/hub/detect":
            self._serve_hub(detect=True)
        elif self.path.startswith("/assets/thumbs/"):
            self._serve_thumbnail(self.path.removeprefix("/assets/thumbs/"))
        elif self.path.startswith("/ui/"):
            self._serve_static(self.path[4:])
        else:
            self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        if self._operator_session(self.path) or not self._permit_write(self.path):
            return
        if self.path == "/api/update":
            self._handle_update()
        elif self.path == "/api/transport":
            self._handle_transport()
        elif self.path == "/api/input":
            self._handle_input()
        elif self.path == "/api/configure":
            self._handle_configure()
        elif self.path == "/api/project":
            self._handle_project()
        elif self.path == "/api/shader":
            self._handle_shader()
        elif self.path == "/api/output":
            self._handle_output()
        elif self.path == "/api/demo":
            self._handle_demo()
        elif self.path == "/api/hub":
            self._handle_hub()
        elif self.path == "/api/triggers":
            self._handle_triggers()
        elif self.path == "/api/escaletas":
            self._handle_video_project()
        elif self.path == "/api/history":
            self._handle_history()
        elif self.path == "/api/quality":
            self._handle_quality()
        elif self.path == "/api/tempo":
            self._handle_tempo()
        elif self.path == "/api/scene":
            self._handle_scene()
        elif self.path == "/api/preview":
            self._handle_preview()
        else:
            self.send_error(404, "Not Found")

    def do_PUT(self) -> None:
        path = self.path.partition("?")[0]
        if not self._permit_write(path):
            return
        media = self.server.store.media
        if media is None or not path.startswith("/api/clips/"):
            self._send_json(404, {"error": "Ruta no disponible"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > MAX_UPLOAD:
                self._send_json(413, {"error": "El límite es de 512 MiB por clip"})
                return
            name = unquote(path.removeprefix("/api/clips/"))
            media.upload(name, self.rfile, size)
        except FileExistsError:
            self._send_json(409, {"error": "Ya hay un clip con ese nombre"})
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        except RuntimeError as error:
            self._send_json(429, {"error": str(error)})
        except OSError:
            self._send_json(500, {"error": "No se pudo guardar el clip"})
        else:
            self._send_json(201, media.catalog())

    def _handle_video_project(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            state = self.server.store.import_video_project(payload.get("id"))
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        else:
            self._send_json(200, state)

    def _read_json(self) -> Optional[Dict[str, Any]]:
        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except (ValueError, TypeError):
            self._send_json(400, {"error": "invalid content length"})
            return None
        if content_length <= 0 or content_length > MAX_BODY:
            self._send_json(413, {"error": "payload too large"})
            return None
        try:
            raw = self.rfile.read(content_length)
            payload = json.loads(raw)
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid json"})
            return None
        except Exception:
            self._send_json(500, {"error": "internal error"})
            return None
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "body must be a JSON object"})
            return None
        return payload

    def _handle_update(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self.server.store.update(payload)
            self._send_json(200, self.server.store.state())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_transport(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self.server.store.transport(payload)
            self._send_json(200, self.server.store.state())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_input(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self._send_json(200, self.server.store.input(payload))
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_demo(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self._send_json(200, self.server.store.demo(payload.get("name")))
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_triggers(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        if "rules" not in payload:
            self._send_json(400, {"error": "missing rules"})
            return
        try:
            self._send_json(200, self.server.store.set_triggers(payload["rules"]))
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _serve_hub(self, detect: bool) -> None:
        mgr = getattr(self.server, "hubctl", None)
        if mgr is None:
            self._send_json(503, {"error": "gestión de dispositivos no disponible"})
            return
        try:
            self._send_json(200, hubctl.detect() if detect else mgr.status())
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_hub(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        mgr = getattr(self.server, "hubctl", None)
        if mgr is None:
            self._send_json(503, {"error": "gestión de dispositivos no disponible"})
            return
        try:
            if "config" in payload:
                self._send_json(200, mgr.set_config(payload["config"]))
                return
            action = payload.get("action")
            if action == "start":
                mgr.start()
            elif action == "stop":
                mgr.stop()
            elif action == "restart":
                mgr.restart()
            else:
                self._send_json(400, {"error": "acción desconocida (start|stop|restart) o falta config"})
                return
            self._send_json(200, mgr.status())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_configure(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self.server.store.configure(payload)
            self._send_json(200, self.server.store.state())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_project(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self.server.store.project(payload)
            self._send_json(200, self.server.store.state())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_shader(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        if "id" not in payload:
            self._send_json(400, {"error": "missing id"})
            return
        shader_id = payload["id"]
        try:
            if not isinstance(shader_id, str) or not re.fullmatch(r"[a-z0-9_]+", shader_id):
                raise ValueError("id debe ser una cadena de letras minúsculas, cifras y guiones bajos")
            entry = next((e for e in catalog.scan(SHADERS_DIR) if e["id"] == shader_id), None)
            if entry is None:
                self._send_json(404, {"error": f"shader «{shader_id}» no está en el catálogo"})
                return
            if not catalog.runnable(entry):
                raise ValueError(f"shader «{shader_id}» no es ejecutable")
            self.server.store.set_shader(shader_id)
            self._send_json(200, self.server.store.state())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _handle_output(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self.server.store.output(payload)
            self._send_json(200, self.server.store.state())
        except ValueError as e:
            self._send_json(400, {"error": str(e)})
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _serve_html(self) -> None:
        html_path = os.path.join(os.path.dirname(__file__), "desk.html")
        try:
            with open(html_path, "rb") as f:
                html = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
        except FileNotFoundError:
            self.send_error(500, "Internal Server Error")

    _STATIC = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}

    def _serve_static(self, name: str) -> None:
        ext = os.path.splitext(name)[1]
        if not re.fullmatch(r"[a-z0-9_]+\.(js|css|svg)", name):
            self.send_error(404, "Not Found")
            return
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", name), "rb") as f:
                body = f.read()
        except OSError:
            self.send_error(404, "Not Found")
            return
        self.send_response(200)
        self.send_header("Content-Type", self._STATIC[ext] + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _serve_preview(self) -> None:
        image = self.server.store.preview.jpeg()
        if image is None:
            self._send_json(404, {"error": "El monitor no tiene imagen"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(image)

    def _handle_history(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self._send_json(200, self.server.store.history(payload))
        except ValueError as error:
            self._send_json(400, {"error": str(error)})

    def _serve_thumbnail(self, name: str) -> None:
        if not re.fullmatch(r"[a-z0-9_-]{1,64}\.jpg", name):
            self.send_error(404)
            return
        try:
            path = THUMBS_DIR / name
            if path.is_symlink():
                raise FileNotFoundError
            image = path.read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(image)

    def _handle_quality(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self._send_json(200, self.server.store.quality(payload))
        except ValueError as error:
            self._send_json(400, {"error": str(error)})

    def _handle_tempo(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self._send_json(200, self.server.store.tempo(payload))
        except ValueError as error:
            self._send_json(400, {"error": str(error)})

    def _handle_scene(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        try:
            self._send_json(200, self.server.store.scene(payload))
        except ValueError as error:
            self._send_json(400, {"error": str(error)})

    def _handle_preview(self) -> None:
        payload = self._read_json()
        if payload is None:
            return
        enabled = payload.get("enabled")
        if type(enabled) is not bool:
            self._send_json(400, {"error": "enabled debe ser un booleano"})
            return
        self.server.store.preview.set_enabled(enabled)
        self._send_json(200, self.server.store.state())

    def _serve_state(self) -> None:
        self._send_json(200, self.server.store.state())

    def _serve_shaders(self) -> None:
        try:
            entries = catalog.scan(SHADERS_DIR)
        except Exception:
            self.send_error(500, "Internal Server Error")
            return
        shaders = []
        for e in entries:
            if not catalog.runnable(e):
                continue
            shaders.append({
                "id": e["id"],
                "title": e["title"],
                "author": e["author"],
                "license_note": e["license_note"],
                "thumbnail": "/assets/thumbs/" + e["id"] + ".jpg"
                if (THUMBS_DIR / (e["id"] + ".jpg")).is_file() else None,
                "url": e["url"],
                "cost": e["cost"],
                "uses_channels": e["uses_channels"],
                "runnable": True,
            })
        self._send_json(200, {"shaders": shaders})

    def _send_json(self, code: int, data: Any) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def _run_headless(httpd: ThreadingHTTPServer) -> None:
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


def _run_gui(store: Store, args: argparse.Namespace) -> None:
    if args.mesa:
        from mesa import run
    else:
        from renderer import run
    try:
        run(store, args)
    except KeyboardInterrupt:
        pass


def _seed_hub(mgr: "hubctl.HubManager", args: argparse.Namespace) -> None:
    given = args.midi is not None or args.audio is not None or args.osc is not None or args.gpio or args.simulate
    if not given:
        mgr.start()  # arranca con lo guardado (no hace nada si no hay dispositivos activos)
        return
    cfg = mgr.config
    if args.midi is not None:
        cfg["midi"] = {"enabled": True, "port": args.midi}
    if args.audio is not None:
        cfg["audio"] = {"enabled": True, "device": args.audio}
    if args.osc is not None:
        cfg["osc"] = {"enabled": True, "port": args.osc}
    if args.gpio:
        try:
            pins = [int(x) for x in args.gpio.split(",") if x.strip()]
        except ValueError:
            raise SystemExit("--gpio espera enteros BCM separados por comas")
        cfg["gpio"] = {"enabled": True, "pins": pins}
    if args.simulate:
        cfg["simulate"] = True
    try:
        mgr.set_config(cfg)
    except ValueError as e:
        raise SystemExit(f"opciones de hub no válidas: {e}")


def main() -> None:
    parser = argparse.ArgumentParser()
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--headless", action="store_true")
    display.add_argument("--mesa", action="store_true", help="render EGL sin pantalla ni DRM")
    display.add_argument("--bench", nargs="?", const=60, type=int, metavar="N",
                         help="mide N fotogramas por caso sin pantalla ni servidor")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--device", type=Path)
    parser.add_argument("--connector", type=int)
    parser.add_argument("--output", type=int, default=0)
    parser.add_argument("--mode", default="1280x720")
    parser.add_argument("--refresh", type=int)
    parser.add_argument("--frames", type=int)
    parser.add_argument("--shader", type=Path, default=None)
    parser.add_argument("--data", type=Path, default=None)
    parser.add_argument("--video-data", type=Path, help="directorio compartido de escaletas y MP4")
    parser.add_argument("--token-file", type=Path, help="fichero 0600 con el token de operador")
    parser.add_argument("--midi", nargs="?", const="", default=None, metavar="PUERTO", help="activa MIDI en el hub (aseqdump); se guarda en <data>/hub/hub.json")
    parser.add_argument("--audio", nargs="?", const="default", default=None, metavar="DISPOSITIVO", help="activa audio ALSA en el hub")
    parser.add_argument("--osc", type=int, default=None, metavar="PUERTO_UDP", help="activa OSC por UDP en el hub")
    parser.add_argument("--gpio", default=None, metavar="N,N,...", help="activa pulsadores GPIO (BCM) en el hub")
    parser.add_argument("--simulate", action="store_true", help="fuentes simuladas (ensayo sin hardware)")
    args = parser.parse_args()

    if args.shader is None:
        args.shader = os.path.join(os.path.dirname(__file__), "neon.glsl")

    if args.bench is not None:
        from benchmark import run
        raise SystemExit(run(args))

    data_dir = args.data if args.data is not None else Path.home() / "kuboshow-desk"
    media = ClipLibrary(args.video_data or data_dir)
    store = Store(data=str(data_dir), media=media)
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.store = store
    httpd.access = load_access(args.host, data_dir, args.token_file)

    # Hub de entradas (MIDI/audio/OSC/GPIO): su config vive en <data>/hub/hub.json y se gestiona desde la web.
    # Los flags explícitos mandan sobre lo guardado y se persisten.
    here = os.path.dirname(os.path.abspath(__file__))
    host = "127.0.0.1" if args.host in ("0.0.0.0", "") else args.host
    mgr = hubctl.HubManager(str(data_dir / "hub"), f"http://{host}:{httpd.server_port}", os.path.join(here, "hub.py"), sys.executable,
                            operator_token=httpd.access.token)
    httpd.hubctl = mgr
    _seed_hub(mgr, args)

    def _term(signum, frame):  # SIGTERM (rig/systemd) → salida limpia para apagar también el hub
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _term)

    try:
        if args.headless:
            _run_headless(httpd)
        else:
            server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            server_thread.start()
            try:
                _run_gui(store, args)
            finally:
                httpd.shutdown()
                server_thread.join()
    finally:
        mgr.stop()
        store.preview.close()


if __name__ == "__main__":
    main()
