#!/usr/bin/env python3
"""KuboShow Live — consola LAN + escenario nativo para eventos en vivo (RPi4 1GB)."""
import argparse
import json
import os
import re
import signal
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from stage import Stage

ID_RE = re.compile(r"[a-z0-9-]{1,48}")
NAME_RE = re.compile(r"[A-Za-z0-9._-]{1,128}")
SCENE_SOURCES = ("tunnel", "waves", "grid")
MAX_CUES = 64
MAX_UPLOAD = 512 * 1024 * 1024
UPLOAD_SLOTS = 2
STATIC = {
    "/": "index.html",
    "/index.html": "index.html",
    "/style.css": "style.css",
    "/app.js": "app.js",
}
MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v):
    return _is_num(v) and v == v and v not in (float("inf"), float("-inf"))




def _demo_project():
    return {
        "id": "demo",
        "name": "Demo",
        "cues": [
            {"name": "Túnel", "kind": "scene", "source": "tunnel", "speed": 1.0, "hue": 200},
            {"name": "Olas", "kind": "scene", "source": "waves", "speed": 0.75, "hue": 160},
            {"name": "Calibración", "kind": "scene", "source": "grid", "speed": 1.0, "hue": 0},
        ],
        "output": {"zoom": 1.0, "x": 0.0, "y": 0.0},
    }


def _validate_project(p):
    if not isinstance(p, dict):
        raise ValueError("El proyecto debe ser un objeto JSON")
    for k in ("id", "name", "cues", "output"):
        if k not in p:
            raise ValueError("Falta el campo '%s'" % k)
    pid = p["id"]
    if not isinstance(pid, str) or not ID_RE.fullmatch(pid):
        raise ValueError("id inválido (slug [a-z0-9-], 1-48)")
    name = p["name"]
    if not isinstance(name, str) or not (1 <= len(name) <= 128):
        raise ValueError("name inválido")
    cues = p["cues"]
    if not isinstance(cues, list) or not (1 <= len(cues) <= MAX_CUES):
        raise ValueError("cues debe tener entre 1 y %d entradas" % MAX_CUES)
    for c in cues:
        if not isinstance(c, dict):
            raise ValueError("cada cue debe ser un objeto")
        for k in ("name", "kind", "source", "speed", "hue"):
            if k not in c:
                raise ValueError("cue sin campo '%s'" % k)
        if not isinstance(c["name"], str) or not (1 <= len(c["name"]) <= 128):
            raise ValueError("cue.name inválido")
        kind = c["kind"]
        if kind not in ("scene", "video", "capture"):
            raise ValueError("cue.kind debe ser 'scene', 'video' o 'capture'")
        src = c["source"]
        if kind == "scene":
            if src not in SCENE_SOURCES:
                raise ValueError("scene.source debe ser tunnel, waves o grid")
        elif kind == "capture":
            if not isinstance(src, str) or not re.fullmatch(r"/dev/video[0-9]{1,3}", src):
                raise ValueError("capture.source debe ser /dev/videoN (0-999)")
        else:
            if not isinstance(src, str) or not NAME_RE.fullmatch(src):
                raise ValueError("video.source debe ser el nombre de un .mp4")
        sp = c["speed"]
        if not _finite(sp) or not (0.25 <= sp <= 3.0):
            raise ValueError("cue.speed debe estar entre 0.25 y 3")
        hu = c["hue"]
        if not _finite(hu) or not (0 <= hu <= 360):
            raise ValueError("cue.hue debe estar entre 0 y 360")
    out = p["output"]
    if not isinstance(out, dict):
        raise ValueError("output debe ser un objeto")
    for k in ("zoom", "x", "y"):
        if k not in out:
            raise ValueError("output sin campo '%s'" % k)
    z = out["zoom"]
    if not _finite(z) or not (1.0 <= z <= 2.0):
        raise ValueError("output.zoom debe estar entre 1 y 2")
    for k in ("x", "y"):
        v = out[k]
        if not _finite(v) or not (-1.0 <= v <= 1.0):
            raise ValueError("output.%s debe estar entre -1 y 1" % k)
    keystone = out.get("keystone")
    if keystone is not None:
        if not _finite(keystone) or not (-0.6 <= keystone <= 0.6):
            raise ValueError("output.keystone debe estar entre -0.6 y 0.6")
    result = {
        "id": pid,
        "name": name,
        "cues": [
            {"name": c["name"], "kind": c["kind"], "source": c["source"],
             "speed": float(c["speed"]), "hue": float(c["hue"])} for c in cues
        ],
        "output": {"zoom": float(out["zoom"]), "x": float(out["x"]), "y": float(out["y"])}
    }
    if keystone is not None:
        result["output"]["keystone"] = float(keystone)
    return result

def _mp4_ok(path):
    path = Path(path)
    try:
        total = path.stat().st_size
    except OSError:
        return False
    if total < 12:
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return False
    if len(head) < 12:
        return False
    try:
        size = int.from_bytes(head[0:4], "big")
    except Exception:
        return False
    if size < 8 or size > total:
        return False
    return head[4:8] == b"ftyp"


class App:
    def __init__(self, data_dir, mode, connector):
        self.data_dir = Path(data_dir)
        self.media_dir = self.data_dir / "media"
        self.web_dir = Path(__file__).resolve().parent / "web"
        self.mode = mode
        self.connector = connector
        self.lock = threading.RLock()
        self.stage = None
        self.stage_error = None
        self.live = {"project": None, "index": None, "blackout": False, "cue": None}
        self._snapshot = None
        self._media_lock = threading.Lock()
        self._media_sem = threading.Semaphore(UPLOAD_SLOTS)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.web_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_demo()
        self._init_stage()

    def _init_stage(self):
        try:
            self.stage = Stage(mode=self.mode, connector=self.connector)
            self.stage_error = None
        except Exception as e:
            self.stage = None
            self.stage_error = str(e)

    def _ensure_demo(self):
        marker = self.data_dir / ".initialized"
        if not marker.exists():
            if not (self.data_dir / "demo.json").exists():
                self._write_project("demo", _demo_project())
            try:
                marker.write_text("1", encoding="utf-8")
            except OSError:
                pass

    def _write_project(self, pid, proj):
        fd, tmp = tempfile.mkstemp(dir=str(self.data_dir), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(proj, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, str(self.data_dir / (pid + ".json")))
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    def _read_project(self, pid):
        try:
            with open(self.data_dir / (pid + ".json"), "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _media_list(self):
        out = []
        for p in self.media_dir.iterdir():
            if p.is_file() and p.suffix.lower() == ".mp4":
                out.append(p.name)
        return sorted(out)

    def _stage_status(self):
        if self.stage is not None:
            try:
                return self.stage.status()
            except Exception as e:
                return {"mode": self.mode, "decoder": None, "error": str(e)}
        return {"mode": self.mode, "decoder": None, "error": self.stage_error or "escenario no inicializado"}

    def _state(self):
        projects = []
        for p in sorted(self.data_dir.glob("*.json")):
            if p.suffix == ".json":
                proj = self._read_project(p.stem)
                if proj is not None:
                    projects.append({"id": p.stem, "name": proj.get("name", p.stem)})
        with self.lock:
            live = dict(self.live)
            live["stage"] = self._stage_status()
        return {"projects": projects, "media": self._media_list(), "live": live}

    def _go(self, pid, index):
        with self.lock:
            proj = self._read_project(pid)
            if proj is None:
                raise KeyError(pid)
            cues = proj["cues"]
            if not (0 <= index < len(cues)):
                raise IndexError(index)
            self._play_snapshot(proj, index)
            self._snapshot = proj
            self.live["project"] = pid
            self.live["index"] = index
            self.live["cue"] = cues[index]["name"]

    def _step(self, delta):
        with self.lock:
            if self._snapshot is None:
                raise KeyError("sin proyecto activo")
            cues = self._snapshot["cues"]
            cur = self.live["index"]
            new = (cur + delta) % len(cues)
            self._play_snapshot(self._snapshot, new)
            self.live["index"] = new
            self.live["cue"] = cues[new]["name"]

    def _stop(self):
        with self.lock:
            if self.stage is not None:
                self.stage.stop()
            self.live["project"] = None
            self.live["index"] = None
            self.live["cue"] = None
            self._snapshot = None

    def _blackout(self, value):
        with self.lock:
            if self.stage is not None:
                self.stage.blackout(value)
                self.live["blackout"] = value
            else:
                self.live["blackout"] = value

    def _upload(self, filename, stream, size):
        if size <= 0:
            raise ValueError("archivo vacío")
        if not filename[0].isalnum():
            raise ValueError("nombre de archivo inválido")
        if not self._media_sem.acquire(blocking=False):
            raise RuntimeError("subida ocupada, inténtalo de nuevo")
        tmp = None
        try:
            with self._media_lock:
                target = self.media_dir / filename
                if target.exists():
                    raise FileExistsError(filename)
            fd, tmp = tempfile.mkstemp(dir=str(self.media_dir), suffix=".tmp")
            with os.fdopen(fd, "wb") as f:
                remaining = size
                while remaining > 0:
                    chunk = stream.read(min(65536, remaining))
                    if not chunk:
                        raise ValueError("corte prematuro")
                    f.write(chunk)
                    remaining -= len(chunk)
            if not _mp4_ok(tmp):
                raise ValueError("no parece un MP4 válido")
            with self._media_lock:
                if target.exists():
                    raise FileExistsError(filename)
                os.link(tmp, str(target))
        finally:
            if tmp is not None:
                Path(tmp).unlink(missing_ok=True)
            self._media_sem.release()
    def _play_snapshot(self, proj, index):
        cue = proj["cues"][index]
        if self.stage is None:
            self._init_stage()
        if self.stage is None:
            raise RuntimeError(self.stage_error or "escenario no disponible")
        try:
            self.stage.blackout(self.live["blackout"])
            self.stage.play(cue, proj["output"], self.media_dir)
        except Exception as e:
            self.stage_error = str(e)
            try:
                self.stage.close()
            except Exception:
                pass
            self.stage = None
            self._snapshot = None
            self.live["project"] = None
            self.live["index"] = None
            self.live["cue"] = None
            raise RuntimeError(str(e))



class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "KuboShow/1.0"

    def log_message(self, *a):
        pass

    def _send(self, code, payload, ctype="application/json; charset=utf-8"):
        data = payload if isinstance(payload, (bytes, bytearray)) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _err(self, code, msg):
        self._send(code, {"error": msg})

    def _check_origin(self, host):
        origin = self.headers.get("Origin")
        if origin:
            if origin != "http://" + host:
                return False
        sfs = self.headers.get("Sec-Fetch-Site")
        if sfs and sfs == "cross-site":
            return False
        return True

    def _read_json(self):
        cl = self.headers.get("Content-Length")
        if cl is None:
            return None
        try:
            n = int(cl)
        except ValueError:
            return None
        if n < 0 or n > 1024 * 1024:
            return None
        raw = b""
        while len(raw) < n:
            chunk = self.rfile.read(n - len(raw))
            if not chunk:
                return None
            raw += chunk
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/state":
            self._send(200, self.server.app._state())
            return
        m = re.fullmatch(r"/api/projects/([a-z0-9-]{1,48})", path)
        if m:
            with self.server.app.lock:
                proj = self.server.app._read_project(m.group(1))
            if proj is None:
                self._err(404, "proyecto no encontrado")
            else:
                self._send(200, proj)
            return
        if path in STATIC:
            fp = self.server.app.web_dir / STATIC[path]
            if fp.is_file():
                data = fp.read_bytes()
                self._send(200, data, MIME.get(fp.suffix, "application/octet-stream"))
            else:
                self._err(404, "recurso no encontrado")
            return
        self._err(404, "ruta no encontrada")

    def do_PUT(self):
        path = self.path.split("?", 1)[0]
        host = self.headers.get("Host", "")
        if not self._check_origin(host):
            self._err(403, "origen no permitido")
            return
        m = re.fullmatch(r"/api/projects/([a-z0-9-]{1,48})", path)
        if m:
            pid = m.group(1)
            body = self._read_json()
            if body is None:
                self._err(400, "cuerpo JSON inválido")
                return
            try:
                proj = _validate_project(body)
            except ValueError as e:
                self._err(400, str(e))
                return
            if proj["id"] != pid:
                self._err(400, "el id del cuerpo no coincide con la ruta")
                return
            with self.server.app.lock:
                for c in proj["cues"]:
                    if c["kind"] == "video" and c["source"] not in self.server.app._media_list():
                        self._err(400, "el video '%s' no existe en media" % c["source"])
                        return
                self.server.app._write_project(pid, proj)
            self._send(200, proj)
            return
        m = re.fullmatch(r"/api/media/([A-Za-z0-9._-]{1,128})", path)
        if m:
            fname = m.group(1)
            if not fname.lower().endswith(".mp4") or "/" in fname or "\\" in fname:
                self._err(400, "nombre de archivo inválido")
                return
            cl = self.headers.get("Content-Length")
            if cl is None:
                self._err(400, "falta Content-Length")
                return
            try:
                n = int(cl)
            except ValueError:
                self._err(400, "Content-Length inválido")
                return
            if n <= 0:
                self._err(400, "Content-Length debe ser positivo")
                return
            if n > MAX_UPLOAD:
                self._err(413, "archivo demasiado grande (máx 512 MiB)")
                return
            try:
                self.server.app._upload(fname, self.rfile, n)
            except FileExistsError:
                self._err(409, "el archivo ya existe")
                return
            except ValueError as e:
                self._err(400, str(e))
                return
            except RuntimeError as e:
                self._err(503, str(e))
                return
            except Exception:
                self._err(500, "error al guardar el archivo")
                return
            self._send(200, {"ok": True, "name": fname})
            return
        self._err(404, "ruta no encontrada")

    def do_DELETE(self):
        path = self.path.split("?", 1)[0]
        host = self.headers.get("Host", "")
        if not self._check_origin(host):
            self._err(403, "origen no permitido")
            return
        m = re.fullmatch(r"/api/projects/([a-z0-9-]{1,48})", path)
        if m:
            pid = m.group(1)
            with self.server.app.lock:
                fp = self.server.app.data_dir / (pid + ".json")
                if not fp.exists():
                    self._err(404, "proyecto no encontrado")
                    return
                if self.server.app.live.get("project") == pid:
                    self._err(409, "el proyecto está en reproducción")
                    return
                fp.unlink()
            self._send(200, {"ok": True})
            return
        self._err(404, "ruta no encontrada")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        host = self.headers.get("Host", "")
        if not self._check_origin(host):
            self._err(403, "origen no permitido")
            return
        if path != "/api/live":
            self._err(404, "ruta no encontrada")
            return
        body = self._read_json()
        if body is None or not isinstance(body, dict):
            self._err(400, "cuerpo JSON inválido")
            return
        action = body.get("action")
        app = self.server.app
        try:
            if action == "go":
                pid = body.get("project")
                idx = body.get("index")
                if not isinstance(pid, str) or not ID_RE.fullmatch(pid):
                    self._err(400, "project inválido")
                    return
                if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0:
                    self._err(400, "index inválido")
                    return
                app._go(pid, idx)
            elif action == "next":
                app._step(1)
            elif action == "prev":
                app._step(-1)
            elif action == "stop":
                app._stop()
            elif action == "blackout":
                val = body.get("value")
                if not isinstance(val, bool):
                    self._err(400, "value debe ser booleano")
                    return
                app._blackout(val)
            else:
                self._err(400, "acción desconocida")
                return
        except KeyError:
            self._err(404, "proyecto no encontrado")
            return
        except IndexError:
            self._err(400, "index fuera de rango")
            return
        except RuntimeError as e:
            self._err(503, str(e))
            return
        except Exception as e:
            self._err(500, str(e))
            return
        self._send(200, app._state())


def main():
    ap = argparse.ArgumentParser(description="KuboShow Live")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--data", default="data")
    ap.add_argument("--mode", choices=("drm", "window", "headless"), default="drm")
    ap.add_argument("--connector", default=None)
    args = ap.parse_args()

    app = App(args.data, args.mode, args.connector)
    httpd = None

    def _term(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)

    try:
        httpd = ThreadingHTTPServer((args.host, args.port), Handler)
        httpd.app = app
        httpd.serve_forever()
    except SystemExit:
        pass
    finally:
        if httpd is not None:
            httpd.server_close()
        with app.lock:
            if app.stage is not None:
                try:
                    app.stage.close()
                except Exception:
                    pass

if __name__ == "__main__":
    main()
