#!/usr/bin/env python3
"""
Independent Shaderbang desk for KuboShow.
"""
import argparse
import json
import os
import re
import shutil
import signal
import sys
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, unquote

import agent_api
import brand_assets
import camera
import catalog
import creatures
import creatures_http
import game_api
import game_host
import hubctl
import instant
import rutas
import user_images
import user_shaders
from amiga import AmigaLink
from av_output import AVOutput
from netinfo import Banner, NetInfo
from export_jobs import ExportJobs
from health import FPS_TARGET, Health
from operator_access import Access, OperatorMixin, load_access
from show import Store
from recovery import Recovery
from song_library import SongLibrary, MAX_LENGTH as MAX_SONG_BODY
from video_library import ClipLibrary
from video_project import MAX_UPLOAD

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
THUMBS_DIR = Path(__file__).resolve().parent / "assets" / "thumbs"
PREVIEWS_DIR = Path(__file__).resolve().parent / "assets" / "previews"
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
        elif self.path.partition("?")[0] == "/facade":
            self._serve_html("facade.html")
        elif self.path.partition("?")[0] == "/touch":
            self._serve_html("touch.html")
        elif self.path == "/api/touch":
            self._send_json(200, self.server.store.touch_info())
        elif self.path.partition("?")[0] == "/game":
            self._serve_html("game.html")
        elif self.path.partition("?")[0] == "/preview.jpg":
            self._serve_preview()
        elif self.path.partition("?")[0] == "/staged-preview.jpg":
            self._serve_staged_preview()
        elif self.path == "/api/state":
            self._serve_state()
        elif self.path in ("/confidence", "/api/confidence"):
            self._serve_confidence()
        elif self.path == "/api/av-output":
            self._serve_av_output()
        elif self.path == "/api/escaletas":
            media = self.server.store.media
            self._send_json(200, media.catalog() if media else {"projects": [], "clips": []})
        elif self.path == "/api/zone-media":
            media = self.server.store.media
            names = media.names() if media else []
            self._send_json(200, {"images": list(catalog.listar_assets()["imagenes"]), "clips": names,
                                  **(media.packs.describe(names) if media else {})})
        elif self.path.partition("?")[0] == "/api/clip-length":
            self._serve_clip_length()
        elif self.path.startswith("/media/thumbs/"):
            self._serve_image_thumbnail(unquote(self.path.removeprefix("/media/thumbs/")))
        elif self.path == "/api/shaders":
            self._serve_shaders()
        elif self.path == "/api/play":
            self._send_json(200, instant.catalogue())
        elif self.path == "/api/prepare":
            self._send_json(200, self.server.store.prepare_report())
        elif self.path.partition("?")[0].startswith("/media/scene/"):
            self._serve_scene_picture(self.path.partition("?")[0].removeprefix("/media/scene/"))
        elif self.path == "/api/brand":
            if not self.operator_access.authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized"})
                return
            self._send_json(200, brand_assets.listing())
        elif self.path == "/api/amiga" or self.path.partition("?")[0] == "/api/amiga/screen.bmp":
            self._serve_amiga()
        elif self.path == "/api/camera" or self.path.partition("?")[0] == "/camera.jpg":
            self._serve_camera()
        elif self.path == "/api/agent":
            self._send_json(200, agent_api.catalog())
        elif self.path == "/mcp":
            self.send_error(405, "MCP takes POST only")  # no server-sent event stream
        elif self.path.partition("?")[0] == "/api/songs":
            if not self.operator_access.authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized"})
                return
            songs = self.server.store.songs
            if songs is None:
                self._send_json(404, {"error": "Path not available"})
                return
            self._send_json(200, {"songs": songs.list()})
        elif self.path.partition("?")[0].startswith("/api/songs/"):
            if not self.operator_access.authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized"})
                return
            songs = self.server.store.songs
            if songs is None:
                self._send_json(404, {"error": "Path not available"})
                return
            song_id = unquote(self.path.partition("?")[0].removeprefix("/api/songs/"))
            meta = songs.get(song_id)
            if meta is None:
                self._send_json(404, {"error": "Song not found"})
                return
            self._send_json(200, meta)
        elif self.path.partition("?")[0].startswith("/songs/"):
            if not self.operator_access.authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized"})
                return
            songs = self.server.store.songs
            if songs is None:
                self._send_json(404, {"error": "Path not available"})
                return
            song_id = unquote(self.path.partition("?")[0].removeprefix("/songs/"))
            path = songs.resolve(song_id)
            if path is None:
                self._send_json(404, {"error": "Song not found"})
                return
            self._serve_song(path)
        elif self.path == "/api/exports":
            if not self.operator_access.authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized"})
                return
            store = getattr(self.server.store, 'exports', None)
            if store is None:
                self._send_json(404, {"error": "Path not available"})
                return
            self._send_json(200, store.state())
        elif self.path.startswith("/exports/"):
            if not self.operator_access.authorized(self.headers):
                self._send_json(401, {"error": "Unauthorized"})
                return
            export_id = unquote(self.path.removeprefix("/exports/"))
            store = getattr(self.server.store, 'exports', None)
            if store is None:
                self._send_json(404, {"error": "Path not available"})
                return
            try:
                path = store.download(export_id)
            except Exception:
                self._send_json(404, {"error": "Export not found"})
                return
            if path is None or not os.path.exists(path):
                self._send_json(404, {"error": "Export not found"})
                return
            filename = os.path.basename(path)
            file_size = os.path.getsize(path)
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(file_size))
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            try:
                with open(path, "rb") as f:
                    shutil.copyfileobj(f, self.wfile)
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif self.path == "/api/hub":
            self._serve_hub(detect=False)
        elif self.path == "/api/hub/detect":
            self._serve_hub(detect=True)
        elif self.path.startswith("/assets/thumbs/"):
            self._serve_thumbnail(self.path.removeprefix("/assets/thumbs/"))
        elif self.path.partition("?")[0].startswith("/media/posters/"):
            self._serve_poster(self.path.partition("?")[0].removeprefix("/media/posters/"))
        elif self.path.startswith("/assets/preview/"):
            self._serve_motion_preview(self.path.removeprefix("/assets/preview/"))
        elif creatures_http.wants(self.path):
            creatures_http.serve_get(self)
        elif self.path.startswith("/ui/"):
            self._serve_static(self.path[4:])
        else:
            self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        if self.path.startswith("/api/game/") and self.path != "/api/game/control":
            game_api.guest(self)
            return
        if self.path.startswith("/api/draw/"):      # guests: their own check, never through the show's routes
            creatures_http.serve_post(self)
            return
        if self._operator_session(self.path) or not self._permit_write(self.path):
            return
        if self.path == "/mcp" or self.path.startswith("/api/agent/"):
            self._serve_agent()
            return
        if self.path == "/api/clips/import":
            self._import_clip()
            return
        ruta = rutas.RUTAS_POST.get(self.path)
        if ruta is None:
            self.send_error(404, "Not Found")
            return
        payload = self._read_json()
        if payload is None:
            return
        self._send_json(*rutas.ejecutar(ruta, self.server, payload))

    def _import_clip(self) -> None:
        media = self.server.store.media
        if media is None:
            self._send_json(404, {"error": "Video library unavailable"})
            return
        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"error": "Expected JSON"})
            return
        payload = self._read_json()
        if payload is None:
            return
        try:
            if set(payload) != {"url"}:
                raise ValueError("Provide a direct MP4 URL")
            target = media.import_url(payload["url"])
            catalog = media.catalog()
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        except RuntimeError as error:
            self._send_json(429, {"error": str(error)})
        except OSError:
            self._send_json(500, {"error": "Could not save the clip"})
        else:
            self._send_json(201, {**catalog, "name": target.name})

    def do_PUT(self) -> None:
        path = self.path.partition("?")[0]
        if not self._permit_write(path):
            return
        if path.startswith("/api/brand/"):
            brand_assets.http_put(self)
            return
        if path.startswith("/api/images/"):
            user_images.http_put(self)
            return
        if path.startswith("/api/songs/upload/"):
            songs = self.server.store.songs
            if songs is None:
                self._send_json(404, {"error": "Path not available"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except (ValueError, TypeError):
                self._send_json(400, {"error": "invalid content length"})
                return
            if size < 0:
                self._send_json(400, {"error": "invalid content length"})
                return
            if size > MAX_SONG_BODY:
                self._send_json(413, {"error": "The limit is 128 MiB per song"})
                return
            name = unquote(path.removeprefix("/api/songs/upload/"))
            try:
                self.connection.settimeout(30)
                metadata = songs.upload(name, self.rfile, size)
            except FileExistsError:
                self._send_json(409, {"error": "A song with that name already exists"})
            except ValueError as error:
                self._send_json(400, {"error": str(error)})
            except RuntimeError as error:
                self._send_json(429, {"error": str(error)})
            except OSError:
                self._send_json(500, {"error": "Could not save the song"})
            else:
                self._send_json(201, metadata)
            return
        media = self.server.store.media
        if media is None or not path.startswith("/api/clips/"):
            self._send_json(404, {"error": "Path not available"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > MAX_UPLOAD:
                self._send_json(413, {"error": "The limit is 512 MiB per clip"})
                return
            name = unquote(path.removeprefix("/api/clips/"))
            media.upload(name, self.rfile, size)
        except FileExistsError:
            self._send_json(409, {"error": "There is already a clip with that name"})
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
        except RuntimeError as error:
            self._send_json(429, {"error": str(error)})
        except OSError:
            self._send_json(500, {"error": "Could not save the clip"})
        else:
            self._send_json(201, media.catalog())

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

    def _serve_hub(self, detect: bool) -> None:
        mgr = getattr(self.server, "hubctl", None)
        if mgr is None:
            self._send_json(503, {"error": "device management not available"})
            return
        try:
            self._send_json(200, hubctl.detect() if detect else mgr.status())
        except Exception:
            self._send_json(500, {"error": "internal error"})

    def _serve_av_output(self) -> None:
        output = getattr(self.server.store, "av_output", None)
        if output is None:
            self._send_json(200, {"available": False, "phase": "idle"})
            return
        audio = self.server.hubctl.config["audio"]["enabled"]
        self._send_json(200, dict(output.status(), audioAvailable=audio))

    def _serve_html(self, name: str = "desk.html") -> None:
        html_path = os.path.join(os.path.dirname(__file__), name)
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

    _STATIC = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
               ".png": "image/png", ".webmanifest": "application/manifest+json", ".woff2": "font/woff2"}

    def _serve_static(self, name: str) -> None:
        ext = os.path.splitext(name)[1]
        if not re.fullmatch(r"[a-z0-9_]+\.(js|css|svg|png|webmanifest|woff2)", name):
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
            self._send_json(404, {"error": "The monitor has no image"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(image)

    def _serve_amiga(self) -> None:
        if not self.operator_access.authorized(self.headers):
            self._send_json(401, {"error": "Unauthorized"})
            return
        link = self.server.store.amiga
        if link is None:
            self._send_json(503, {"error": "The Amiga link is not available on this desk."})
            return
        if self.path == "/api/amiga":
            self._send_json(200, link.status())
            return
        image = link.screen()
        if image is None:
            self._send_json(404, {"error": "The Amiga sent no picture"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/bmp")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(image)

    def _serve_camera(self) -> None:
        """What the camera sees belongs to the operator, like everything it can be told to do."""
        if not self.operator_access.authorized(self.headers):
            self._send_json(401, {"error": "Unauthorized"})
            return
        path, _, query = self.path.partition("?")
        if path == "/api/camera":
            self._send_json(200, camera.current().status())
            return
        try:
            image = camera.current().look(parse_qs(query).get("view", ["picture"])[0])
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return
        if image is None:
            self.send_response(204)             # no picture yet; asking again is enough
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(image)

    def _serve_staged_preview(self) -> None:
        if not self.operator_access.authorized(self.headers):
            self._send_json(401, {"error": "Unauthorized"})
            return
        query = parse_qs(self.path.partition("?")[2], keep_blank_values=True)
        values = query.get("revision", [])
        if len(values) != 1 or not re.fullmatch(r"[1-9][0-9]{0,15}", values[0]):
            self._send_json(400, {"error": "Invalid revision"})
            return
        revision = int(values[0])
        image = self.server.store.staged_jpeg(revision)
        if image is None:
            self._send_json(404, {"error": "No staged preview for revision"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(image)

    def _serve_song(self, path: Path) -> None:
        try:
            size = path.stat().st_size
        except OSError:
            self._send_json(500, {"error": "Could not read the song"})
            return
        suffix = path.suffix.lower()
        mime = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav",
                ".flac": "audio/flac", ".m4a": "audio/mp4"}.get(suffix, "application/octet-stream")
        start = 0
        end = size - 1
        status = 200
        range_header = self.headers.get("Range")
        if range_header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
            if not match:
                self._send_json(416, {"error": "Invalid range"})
                return
            a, b = match.group(1), match.group(2)
            if a == "" and b == "":
                self._send_json(416, {"error": "Invalid range"})
                return
            if a == "":
                n = int(b)
                if n <= 0:
                    self._send_json(416, {"error": "Invalid range"})
                    return
                start = max(0, size - n)
                end = size - 1
            elif b == "":
                start = int(a)
                end = size - 1
            else:
                start = int(a)
                end = int(b)
            if start > end or start >= size:
                self._send_json(416, {"error": "Invalid range"})
                return
            if end >= size:
                end = size - 1
            status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with open(path, "rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except OSError:
            pass

    def _serve_motion_preview(self, name: str) -> None:
        if not re.fullmatch(r"[a-z0-9_]{1,64}\.mp4", name):
            self.send_error(404)
            return
        try:
            path = PREVIEWS_DIR / name
            if path.is_symlink() or not path.is_file():
                raise FileNotFoundError
            data = path.read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)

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

    def _serve_scene_picture(self, name: str) -> None:
        """The picture kept of a scene; its address carries a version, so a browser may keep it."""
        show_id, _, key = name.partition("/")
        image = self.server.store.pictures.read(show_id, key.removesuffix(".jpg"))
        if image is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "private, max-age=31536000")
        self.end_headers()
        self.wfile.write(image)

    def _serve_image_thumbnail(self, name: str) -> None:
        image = user_images.thumbnail(name.removesuffix(".jpg")) if name.endswith(".jpg") else None
        if image is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(image)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(image)

    def _serve_clip_length(self) -> None:
        """{"seconds": length of one clip, or null}: only its header is read."""
        if not self.operator_access.authorized(self.headers):
            self._send_json(401, {"error": "Unauthorized"})
            return
        media = self.server.store.media
        names = parse_qs(self.path.partition("?")[2]).get("name", [""])
        path = media.resolve(names[0]) if media else None
        if path is None:
            self._send_json(404, {"error": "Clip not found"})
            return
        self._send_json(200, {"seconds": media.seconds(path)})

    def _serve_poster(self, name: str) -> None:
        media = self.server.store.media
        found = media.packs.poster(name) if media else None
        if found is None:
            self.send_error(404)
            return
        image, etag = found
        unchanged = self.headers.get("If-None-Match") == etag
        self.send_response(304 if unchanged else 200)
        self.send_header("ETag", etag)
        self.send_header("Cache-Control", "public, max-age=3600")
        if not unchanged:
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(image)))
        self.end_headers()
        if not unchanged:
            self.wfile.write(image)

    def _serve_state(self) -> None:
        self._send_json(200, self.server.store.state())

    def _serve_confidence(self) -> None:
        if self.path == "/api/confidence":
            self._send_json(200, self.server.store.confidence())
        elif self.path == "/confidence":
            try:
                data = Path(__file__).with_name("confidence.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except FileNotFoundError:
                self.send_error(404, "Not Found")
        else:
            self.send_error(404, "Not Found")

    def _serve_shaders(self) -> None:
        try:
            self._send_json(200, self._shader_list())
        except Exception:
            self.send_error(500, "Internal Server Error")

    def _shader_list(self) -> Dict[str, Any]:
        """"shaders" is what every chooser offers: the measured library plus the imported ones. "unmeasured"
        (repository shaders without a measurement) is only for the Library, and never with two outputs."""
        dual = getattr(self.server, "dual_drm", False)
        mode = getattr(self.server, "output_mode", None)
        entries = [e for e in catalog.biblioteca_drm(SHADERS_DIR, dual=dual, mode=mode) if catalog.runnable(e)]
        # Imported shaders are listed even if they cannot run, so they can still be deleted.
        result = {"shaders": [self._shader_row(e) for e in entries + catalog.user_library()],
                  "outputMode": mode, "dual": dual}          # what the Pi estimate is computed for
        if not dual:
            result["unmeasured"] = [self._shader_row(e) for e in catalog.unmeasured(SHADERS_DIR, mode=mode)
                                    if catalog.runnable(e)]
        return result

    def _shader_row(self, e: Dict[str, Any]) -> Dict[str, Any]:
        row = {
            "id": e["id"],
            "title": e["title"],
            "author": e["author"],
            "license_note": e["license_note"],
            "thumbnail": "/assets/thumbs/" + e["id"] + ".jpg"
            if (THUMBS_DIR / (e["id"] + ".jpg")).is_file() else None,
            "url": e["url"],
            "cost": e["cost"],
            "drm_fps": e.get("drm_fps"),
            "dual_gpu_ms": e.get("dual_gpu_ms"),
            "measured": e.get("measured", True),
            "controls": e.get("controls", {}),
            "uses_channels": e["uses_channels"],
            "follows_contours": "contornos" in e.get("channel_types", ()),
            "uses_camera": "camera" in e.get("channel_types", ()),
            "runnable": catalog.runnable(e),
        }
        for key in ("user", "gpu_ms", "note", "test_ms"):
            if key in e:
                row[key] = e[key]
        return row

    def _serve_agent(self) -> None:
        """Agent API: POST /api/agent/<tool> with the tool arguments, or one MCP JSON-RPC message on /mcp."""
        if self.headers.get("Content-Length", "0") == "0":
            payload = {}
        else:
            payload = self._read_json()
            if payload is None:
                return
        client = agent_api.LocalClient(self.server, {"/api/state": self.server.store.state,
                                                     "/api/shaders": self._shader_list})
        if self.path == "/mcp":
            reply = agent_api.mcp_message(client, payload)
            if reply is None:
                self.send_response(202)
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self._send_json(200, reply)
        else:
            self._send_json(*agent_api.call_tool(client, unquote(self.path.removeprefix("/api/agent/")), payload))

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
    elif args.dual_drm:
        from dual_drm import run
    else:
        from renderer import run
    try:
        run(store, args)
    except KeyboardInterrupt:
        pass


def _aspect(mode: str) -> float:
    try:
        width, height = map(int, mode.lower().split("x"))
        return width / height
    except (ValueError, ZeroDivisionError):
        return 4 / 3


def _seed_hub(mgr: "hubctl.HubManager", args: argparse.Namespace) -> None:
    given = args.midi is not None or args.audio is not None or args.osc is not None or args.gpio or args.simulate
    if not given:
        mgr.start()  # starts with the saved (does nothing if there are no active devices)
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
            raise SystemExit("--gpio expects BCM integers separated by commas")
        cfg["gpio"] = {"enabled": True, "pins": pins}
    if args.simulate:
        cfg["simulate"] = True
    try:
        mgr.set_config(cfg)
    except ValueError as e:
        raise SystemExit(f"invalid hub options: {e}")


def main() -> None:
    parser = argparse.ArgumentParser()
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--headless", action="store_true")
    display.add_argument("--mesa", action="store_true", help="render EGL without screen or DRM")
    display.add_argument("--dual-drm", action="store_true",
                         help="renders two HDMI projectors on a Pi with SDL2/KMSDRM")
    display.add_argument("--bench", nargs="?", const=60, type=int, metavar="N",
                         help="measures N frames per case without display or server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--banner", type=float, default=90.0, metavar="SECONDS",
                        help="show the desk URLs over the output for this long after start (0: hidden until switched on)")
    parser.add_argument("--device", type=Path)
    parser.add_argument("--connector", type=int)
    parser.add_argument("--output", type=int, default=0)
    parser.add_argument("--mode", default="1280x720")
    parser.add_argument("--projection-scale", type=float,
                        help="scale of geometry passes in --dual-drm (default 0.67)")
    parser.add_argument("--refresh", type=int)
    parser.add_argument("--frames", type=int)
    parser.add_argument("--shader", type=Path, default=None)
    parser.add_argument("--data", type=Path, default=None)
    parser.add_argument("--project", type=str, default=os.environ.get("KUBOSHOW_SHOW"), help="Name of the project to load")
    parser.add_argument("--resume", action="store_true",
                        help="prefer the session that was running over --project (the rig passes it when it restarts the desk)")
    parser.add_argument("--autoplay", action="store_true",
                        help="never start with an empty picture: the autopilot runs if there is no show to carry on "
                             "with, or if the Play page asks for it (the rig passes it)")
    parser.add_argument("--no-recovery", action="store_true",
                        help="no autosave, and do not restore the last session")
    parser.add_argument("--recording-dir", type=Path, default=os.environ.get("KUBOSHOW_RECORDING_DIR"),
                        help="Existing output directory, including a mounted SMB share")
    parser.add_argument("--video-data", type=Path, help="shared directory of rundowns and MP4")
    parser.add_argument("--token-file", type=Path, help="file 0600 with the operator token")
    parser.add_argument("--no-screen-reason", default=None, metavar="TEXT",
                        help="with --mesa: why the desk runs without a projector (the rig passes it; the web UI "
                             "then shows a \"no projector\" notice)")
    parser.add_argument("--no-auth", action="store_true", help="disables operator control (also on the LAN)")
    parser.add_argument("--midi", nargs="?", const="", default=None, metavar="PUERTO", help="activates MIDI in the hub (aseqdump); saved in <data>/hub/hub.json")
    parser.add_argument("--audio", nargs="?", const="default", default=None, metavar="DEVICE", help="activates ALSA audio in the hub")
    parser.add_argument("--osc", type=int, default=None, metavar="PUERTO_UDP", help="activates OSC over UDP in the hub")
    parser.add_argument("--gpio", default=None, metavar="N,N,...", help="activates GPIO buttons (BCM) in the hub")
    parser.add_argument("--simulate", action="store_true", help="simulated sources (rehearsal without hardware)")
    args = parser.parse_args()
    if args.dual_drm and (args.connector is not None or args.output != 0):
        parser.error("--dual-drm uses outputs 0 and 1, without --connector or --output")
    if args.no_screen_reason is not None and not args.mesa:
        parser.error("--no-screen-reason requires --mesa")
    if args.projection_scale is not None and (not args.dual_drm or not 0 < args.projection_scale <= 1):
        parser.error("--projection-scale requires --dual-drm and a value greater than 0 and less than or equal to 1")

    if args.shader is None:
        args.shader = os.path.join(os.path.dirname(__file__), "neon.glsl")

    if args.bench is not None:
        from benchmark import run
        raise SystemExit(run(args))

    data_dir = args.data if args.data is not None else Path.home() / "kuboshow-desk"
    media = ClipLibrary(args.video_data or data_dir)
    store = Store(data=str(data_dir), media=media)
    catalog.set_user_dir(data_dir / "user_shaders")
    brand_assets.set_dir(data_dir / "brand")
    user_images.set_dir(data_dir / "images")
    store.shader_compiler = None if args.headless else user_shaders.CompileQueue()
    store.netinfo = NetInfo(args.port)
    store.game = game_host.GameHost(game_api.StoreSource(store), _aspect(args.mode))
    store.set_display("none" if args.headless or args.mesa else "screen", args.no_screen_reason)
    store.banner = Banner(args.banner)
    store.creatures = creatures.Tank(data_dir, url=lambda: creatures_http.guest_url(store))
    store.songs = SongLibrary(Path(args.video_data or data_dir) / "songs")
    store.av_output = AVOutput(args.recording_dir or data_dir / "recordings",
                               create_directory=args.recording_dir is None)
    store.exports = ExportJobs(store.av_output, store.songs)
    camera.install(camera.CameraDesk(data_dir)).start()
    store.amiga = AmigaLink(str(data_dir / "amiga.json"))
    store.amiga.start()             # only if it was left switched on
    if not args.no_recovery:
        store.recovery = Recovery(data_dir / "recovery", store, log=lambda text: print("recovery: " + text, flush=True))
    restored = store.recovery is not None and store.recovery.boot(args.project, fallback=args.resume)
    if args.project and not restored:
        try:
            store.project({'action':'load','name':args.project})
        except ValueError as e:
            parser.error(str(e))
    if args.autoplay:
        store.start_up()
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.socket.listen(64)     # a whole crowd may scan the game's code at the same moment (5 is the default)
    httpd.store = store
    httpd.dual_drm = args.dual_drm
    httpd.output_mode = args.mode
    httpd.access = Access() if args.no_auth else load_access(args.host, data_dir, args.token_file)

    # Inputs hub (MIDI/audio/OSC/GPIO): its config lives in <data>/hub/hub.json and is managed from the web.
    # The explicit flags override the saved ones and persist.
    here = os.path.dirname(os.path.abspath(__file__))
    host = "127.0.0.1" if args.host in ("0.0.0.0", "") else args.host
    mgr = hubctl.HubManager(str(data_dir / "hub"), f"http://{host}:{httpd.server_port}", os.path.join(here, "hub.py"), sys.executable,
                            operator_token=httpd.access.token, pcm_socket=store.av_output.pcm_socket)
    httpd.hubctl = mgr
    _seed_hub(mgr, args)

    asked_to_stop = []

    def _term(signum, frame):  # SIGTERM (rig/systemd) → clean exit to also shut down the hub
        asked_to_stop.append(signum)
        if args.mesa and not args.headless:
            # ctypes can wrap an interrupt inside glUniform as ArgumentError.
            # Finish the current Mesa frame before leaving the render loop.
            args.stop_requested = True
            return
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _term)
    store.health = Health(store, hub=mgr, data=data_dir, recordings=store.av_output.directory,
                          fps_target=min(FPS_TARGET, args.refresh or FPS_TARGET))
    store.health.start()

    if store.recovery is not None:
        store.recovery.start()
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
        if store.recovery is not None:
            store.recovery.close(clean=bool(asked_to_stop) or not isinstance(sys.exc_info()[1], Exception))
        store.health.stop()             # before the hub goes down: that is not a fault
        store.av_output.close()
        store.amiga.stop()
        camera.current().close()
        mgr.stop()
        store.preview.close()
        store.stage_preview.close()


if __name__ == "__main__":
    main()
