import hashlib
import json
import math
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from visuals import scene_shader

SCENE_SOURCES = {"tunnel", "waves", "grid"}
BLACK_SHADER = "//!HOOK MAIN\n//!BIND HOOKED\nvec4 hook(){return vec4(0.,0.,0.,1.);}\n"


def _num(v, lo, hi, default):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(f):
        return default
    return max(lo, min(hi, f))


class Stage:
    def __init__(self, mode="drm", connector=None):
        if mode not in ("drm", "window", "headless"):
            raise RuntimeError("modo de escenario inválido: " + str(mode))
        self.mode = mode
        self.connector = connector
        self._proc = None
        self._sock = None
        self._lock = threading.RLock()
        self._req = 0
        self._buf = b""
        self._blackout = False
        self._current = None
        self._shader_dir = Path(tempfile.mkdtemp(prefix="kuboshow-shaders-"))
        self._shader_cache = {}
        self._error = None
        self._decoder = None
        try:
            self._start()
        except Exception:
            self.close()
            raise

    def _keystone_shader(self, k):
        top = 1.0 - max(0.0, k)
        bottom = 1.0 - max(0.0, -k)
        return (
            "//!HOOK MAIN\n"
            "//!BIND HOOKED\n"
            "vec4 hook(){\n"
            "  float top=" + repr(top) + ";\n"
            "  float bottom=" + repr(bottom) + ";\n"
            "  float w=mix(top,bottom,HOOKED_pos.y);\n"
            "  vec2 uv=HOOKED_pos;\n"
            "  uv.x=(uv.x-0.5)/w+0.5;\n"
            "  if(uv.x<0.0||uv.x>1.0||uv.y<0.0||uv.y>1.0){return vec4(0.,0.,0.,1.);}\n"
            "  return HOOKED_tex(uv);\n"
            "}\n"
        )

    def _shader_path(self, content):
        key = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if key in self._shader_cache:
            return self._shader_cache[key]
        if len(self._shader_cache) >= 32:
            active = set(self._active_texts) if hasattr(self, "_active_texts") else set()
            black_key = hashlib.sha256(BLACK_SHADER.encode("utf-8")).hexdigest()
            for k, p in list(self._shader_cache.items()):
                if k == key or k == black_key:
                    continue
                if k in active:
                    continue
                try:
                    Path(p).unlink()
                except OSError:
                    pass
                del self._shader_cache[k]
                break
        p = self._shader_dir / ("shader-%s.glsl" % key[:16])
        p.write_text(content, encoding="ascii")
        self._shader_cache[key] = str(p)
        return str(p)

    def _args(self):
        args = [
            "mpv",
            "--osd-level=0",
            "--osc=no",
            "--input-default-bindings=no",
            "--no-config",
            "--idle=yes",
            "--loop-file=inf",
            "--cache=no",
            "--demuxer-max-bytes=8MiB",
            "--demuxer-max-back-bytes=1MiB",
            "--hwdec=drm,drm-copy,auto",
            "--dither-depth=no",
            "--fbo-format=rgba8",
            "--gpu-shader-cache=no",
            "--osd-playing-msg=",
            "--cursor-autohide=always",
            "--sub=no",
            "--ytdl=no",
            "--fs",
            "--force-window=immediate",
            "--background=#000000",
            "--quiet",
            "--no-terminal",
            "--access-references=no",
            "--input-ipc-server=" + self._ipc_path(),
        ]
        if self.mode == "drm":
            args += [
                "--vo=gpu",
                "--gpu-api=opengl",
                "--gpu-context=drm",
                "--drm-mode=1280x720",
            ]
            if self.connector:
                args.append("--drm-connector=" + self.connector)
        elif self.mode == "window":
            args += ["--vo=gpu", "--gpu-api=opengl", "--hwdec=auto", "--gpu-sw=yes"]
        else:
            args += ["--vo=null", "--ao=null"]
        return args

    def _ipc_path(self):
        return str(self._shader_dir / "mpv.sock")

    def _start(self):
        self._proc = subprocess.Popen(
            self._args(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=None,
        )
        deadline = time.time() + 10.0
        while time.time() < deadline:
            if self._proc.poll() is not None:
                self.close()
                raise RuntimeError("mpv no arrancó (proceso terminado)")
            if os.path.exists(self._ipc_path()):
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.settimeout(5.0)
                    s.connect(self._ipc_path())
                    self._sock = s
                    self._blank()
                    return
                except OSError:
                    pass
            time.sleep(0.1)
        self.close()
        raise RuntimeError("socket IPC de mpv no disponible")

    def _send(self, command):
        self._req += 1
        payload = json.dumps({"command": command, "request_id": self._req}) + "\n"
        self._sock.sendall(payload.encode("utf-8"))
        return self._req

    def _read_event(self, deadline):
        while time.time() < deadline:
            if b"\n" in self._buf:
                line, self._buf = self._buf.split(b"\n", 1)
                try:
                    return json.loads(line.decode("utf-8"))
                except json.JSONDecodeError:
                    continue
            try:
                chunk = self._sock.recv(65536)
            except socket.timeout:
                continue
            except OSError as e:
                raise RuntimeError("lectura IPC falló: " + str(e))
            if not chunk:
                raise RuntimeError("IPC cerrado")
            self._buf += chunk
        raise RuntimeError("tiempo límite IPC excedido")

    def _command(self, command, timeout=8.0):
        rid = self._send(command)
        deadline = time.time() + timeout
        while True:
            ev = self._read_event(deadline)
            if ev.get("request_id") == rid:
                if ev.get("error") and ev["error"] != "success":
                    raise RuntimeError("error de comando mpv: " + str(ev["error"]))
                return ev.get("data")
            if ev.get("event") == "end-file":
                reason = ev.get("reason")
                if reason == "error":
                    raise RuntimeError("error de archivo mpv")

    def _sync(self, timeout=3.0):
        self._command(["get_property", "idle"], timeout=timeout)

    def _load(self, url, timeout=12.0):
        rid = self._send(["loadfile", url, "replace"])
        deadline = time.time() + timeout
        reply = None
        loaded = None
        while reply is None or loaded is None:
            ev = self._read_event(deadline)
            if ev.get("request_id") == rid and reply is None:
                if ev.get("error") and ev["error"] != "success":
                    raise RuntimeError("error de carga mpv: " + str(ev["error"]))
                reply = ev
            if ev.get("event") == "file-loaded" and loaded is None:
                loaded = ev
            if ev.get("event") == "end-file":
                reason = ev.get("reason")
                if reason == "error":
                    raise RuntimeError("error de archivo mpv")
        return reply

    def _set_shaders(self, paths):
        self._command(["set_property", "glsl-shaders", paths])

    def _telemetry(self):
        dec = None
        codec = None
        try:
            dec = self._command(["get_property", "hwdec-current"], timeout=3.0)
        except RuntimeError:
            pass
        try:
            codec = self._command(["get_property", "video-codec"], timeout=3.0)
        except RuntimeError:
            try:
                codec = self._command(["get_property", "current-tracks/video/codec"], timeout=3.0)
            except RuntimeError:
                pass
        self._decoder = dec if dec not in (None, False) else "software"
        if codec:
            self._decoder = str(self._decoder) + "/" + str(codec)

    def _require_video(self):
        tracks = self._command(["get_property", "track-list"], timeout=4.0)
        if not tracks:
            raise RuntimeError("no hay pista de vídeo disponible")
        for t in tracks:
            if t.get("type") == "video":
                return
        raise RuntimeError("no hay pista de vídeo disponible")

    def _apply_output(self, output):
        zoom = _num(output.get("zoom", 1.0), 1.0, 2.0, 1.0)
        x = _num(output.get("x", 0.0), -1.0, 1.0, 0.0)
        y = _num(output.get("y", 0.0), -1.0, 1.0, 0.0)
        self._command(["set_property", "video-zoom", math.log2(zoom)])
        self._command(["set_property", "video-pan-x", x])
        self._command(["set_property", "video-pan-y", y])

    def play(self, cue, output, media_dir):
        with self._lock:
            try:
                kind = cue.get("kind")
                source = cue.get("source")
                if kind == "scene":
                    if source not in SCENE_SOURCES:
                        raise RuntimeError("fuente de escena desconocida: " + str(source))
                    shader = scene_shader(source, cue.get("speed", 1.0), cue.get("hue", 0.0))
                    self._shader_path(shader)
                    url = "av://lavfi:color=c=black:s=640x360:r=25"
                    self._sync()
                    self._blank()
                    self._apply_output(output or {})
                    self._load(url)
                    self._require_video()
                    self._current = cue
                    self._active_texts = [self._mapped_scene(shader, output.get("keystone", 0))]
                    self.blackout(self._blackout)
                    self._decoder = "GLSL"
                    if self.mode == "headless":
                        self._decoder = "sin salida"
                elif kind == "video":
                    name = str(source or "")
                    if not name or "/" in name or "\\" in name or name.startswith("."):
                        raise RuntimeError("nombre de medio inválido")
                    p = Path(media_dir) / name
                    if not p.is_file():
                        raise RuntimeError("medio no encontrado: " + name)
                    url = str(p.resolve())
                    self._sync()
                    self._blank()
                    self._apply_output(output or {})
                    self._load(url)
                    self._require_video()
                    self._current = cue
                    self._active_texts = []
                    if output.get("keystone", 0):
                        self._active_texts.append(self._keystone_shader(output["keystone"]))
                    self.blackout(self._blackout)
                    self._telemetry()
                elif kind == "capture":
                    if not re.fullmatch(r"/dev/video[0-9]{1,3}", source):
                        raise RuntimeError("Dispositivo de captura inválido: " + str(source))
                    try:
                        device_path = source
                        if not Path(device_path).exists():
                            raise RuntimeError(f"Dispositivo de captura no encontrado: {device_path}")
                        url = f"av://v4l2:{device_path}"
                        self._sync()
                        self._blank()
                        self._apply_output(output or {})
                        try:
                            self._command(["set_property", "demuxer-lavf-o", {"video_size":"640x480","framerate":"25","input_format":"mjpeg"}])
                            self._load(url)
                        finally:
                            self._command(["set_property", "demuxer-lavf-o", {}])
                        self._require_video()
                        self._current = cue
                        self._active_texts = []
                        if output.get("keystone", 0):
                            self._active_texts.append(self._keystone_shader(output["keystone"]))
                        self.blackout(self._blackout)
                        self._telemetry()
                    except RuntimeError as e:
                        raise RuntimeError(f"Error de captura V4L2: {str(e)}")
                else:
                    raise RuntimeError("tipo de cue desconocido: " + str(kind))
                self._error = None
            except RuntimeError as e:
                self._error = str(e)
                self._current = None
                self._active_texts = []
                try:
                    self._blank()
                except RuntimeError:
                    pass
                raise
            except Exception as e:
                self._error = str(e)
                self._current = None
                self._active_texts = []
                try:
                    self._blank()
                except RuntimeError:
                    pass
                raise RuntimeError(str(e))

    def _blank(self):
        self._set_shaders([self._shader_path(BLACK_SHADER)])
        self._command(["set_property", "mute", True])

    def blackout(self, value):
        with self._lock:
            if self._current is None or value:
                self._set_shaders([self._shader_path(BLACK_SHADER)])
                self._command(["set_property", "mute", True])
            else:
                paths = [self._shader_path(t) for t in self._active_texts]
                self._set_shaders(paths)
                self._command(["set_property", "mute", False])
            self._blackout = bool(value)

    def stop(self):
        with self._lock:
            self._command(["stop"])
            self._current = None
            self._decoder = None
            self._blank()

    def status(self):
        if self._proc is not None and self._proc.poll() is not None:
            return {
                "mode": self.mode,
                "decoder": self._decoder,
                "error": "mpv terminó inesperadamente",
            }
        return {
            "mode": self.mode,
            "decoder": self._decoder,
            "error": self._error,
        }

    def close(self):
        with self._lock:
            try:
                if self._sock:
                    self._sock.close()
            except OSError:
                pass
            self._sock = None
            if self._proc and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                    self._proc.wait(timeout=5.0)
                except Exception:
                    try:
                        self._proc.kill()
                        self._proc.wait(timeout=5.0)
                    except Exception:
                        pass
            self._proc = None
            try:
                for p in self._shader_dir.glob("*"):
                    p.unlink()
                self._shader_dir.rmdir()
            except OSError:
                pass

    def _mapped_scene(self, shader, k):
        if k == 0:
            return shader
        keystone = self._keystone_shader(k)
        keystone_body = "\n".join(keystone.splitlines()[2:])
        keystone_body = keystone_body.replace("HOOKED_tex(uv)", "kubo_scene(uv)")
        renamed = shader.replace("vec4 hook()", "vec4 kubo_scene(vec2 mapped)")
        renamed = renamed.replace("HOOKED_pos", "mapped")
        return renamed + "\n" + keystone_body
