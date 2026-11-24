#!/usr/bin/env python3
import argparse, os, signal, socket, subprocess, sys, time, urllib.request
from pathlib import Path

from shaderdesk.operator_access import OperatorMixin, load_access

def port_free(host, port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port)); return True
        except OSError:
            return False

def wait_http(url, timeout=15):
    if url.startswith("http://0.0.0.0"):
        url = url.replace("http://0.0.0.0", "http://127.0.0.1", 1)
    end = time.time() + timeout
    while time.time() < end:
        try:
            if urllib.request.urlopen(url, timeout=1).status == 200:
                return True
        except Exception:
            pass
        time.sleep(0.2)
    return False

def stop_group(proc):
    if not proc or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

def html(host, port, active):
    import html as _h
    host = _h.escape(host)
    base = f"http://{host}:{port}"
    a = active or "none"
    def btn(name, label, on):
        return f'<form method="post" action="{base}/{name}"><button type="submit" {"disabled" if on else ""}>{label}</button></form>'
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Rig</title></head>
<body style="font-family:sans-serif;max-width:600px;margin:40px auto">
<h1>Rig</h1><div id="access-actions"></div>
<p>Activo: <b>{a}</b></p>
<h2>Escaleta de vídeo</h2>
{btn("video","Iniciar video", a=="video")}
<h2>Mesa unificada</h2>
{btn("shader","Iniciar Mesa", a=="shader")}
<h2>Estado</h2>
<p><a href="{base}/status">Ver estado</a></p>
{('<p><a href="http://'+host+':8080/">Abrir video UI</a></p>' if a=='video' else '')}
{('<p><a href="http://'+host+':8090/">Abrir Mesa</a></p>' if a=='shader' else '')}
<script src="/operator_access.js"></script>
<script>OperatorAccess.init();
for(const form of document.forms) form.addEventListener('submit', e => {{
  if (!OperatorAccess.guard()) e.preventDefault();
}});
</script></body></html>"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8079)
    ap.add_argument("--shader-python", default=sys.executable)
    ap.add_argument("--data", default="data")
    ap.add_argument("--recording-dir", type=Path, help="Existing Shader Desk recording directory")
    ap.add_argument("--token-file", type=Path, help="fichero 0600 compartido por el selector y las mesas")
    displays = ap.add_mutually_exclusive_group()
    displays.add_argument("--headless", action="store_true")
    displays.add_argument("--dual-drm", action="store_true",
                          help="usa dos HDMI de la misma Pi para el perfil Shader Desk")
    ap.add_argument("--start", choices=["video", "shader"], default="shader")
    ap.add_argument("--mode", default="1280x720", metavar="WxH", help="output resolution passed to the shader desk (for example 800x600)")
    ap.add_argument("--midi", nargs="?", const="", default=None, metavar="PUERTO", help="activa MIDI en el hub del shader desk (se guarda y se cambia desde la web)")
    ap.add_argument("--audio", nargs="?", const="default", default=None, metavar="DISPOSITIVO", help="hub.py con entrada de audio ALSA")
    ap.add_argument("--osc", type=int, default=None, metavar="PUERTO_UDP", help="hub.py escuchando OSC por UDP")
    ap.add_argument("--gpio", default=None, metavar="N,N,...", help="hub.py con pulsadores GPIO")
    ap.add_argument("--simulate", action="store_true", help="hub.py con fuentes simuladas (ensayo sin hardware)")
    args = ap.parse_args()

    host = args.host
    access = load_access(host, args.data, args.token_file)
    state = {"proc": None, "active": None}
    lock = __import__("threading").Lock()

    def launch(kind):
        with lock:
            if state["proc"] and state["proc"].poll() is None:
                return state["active"]
            if kind == "video":
                if not port_free(host, 8080):
                    return "occupied"
                here = os.path.dirname(os.path.abspath(__file__))
                mode = "headless" if args.headless else "drm"
                cmd = [sys.executable, os.path.join(here, "server.py"), "--host", host, "--port", "8080", "--mode", mode, "--data", os.path.abspath(args.data)]
                url = f"http://{host}:8080/"
            else:
                if not port_free(host, 8090):
                    return "occupied"
                here = os.path.dirname(os.path.abspath(__file__))
                cmd = [args.shader_python, os.path.join(here, "shaderdesk", "desk.py"), "--host", host, "--port", "8090", "--mode", args.mode, "--data", os.path.join(os.path.abspath(args.data), "shows"),
                       "--video-data", os.path.abspath(args.data)]
                if args.headless:
                    cmd.append("--headless")
                elif args.dual_drm:
                    cmd.append("--dual-drm")
                # el hub (MIDI/audio/OSC/GPIO) lo gestiona desk.py y se configura desde la web (panel Dispositivos)
                if args.midi is not None: cmd += ["--midi"] + ([args.midi] if args.midi else [])
                if args.audio is not None: cmd += ["--audio", args.audio]
                if args.osc is not None: cmd += ["--osc", str(args.osc)]
                if args.gpio: cmd += ["--gpio", args.gpio]
                if args.simulate: cmd.append("--simulate")
                if args.recording_dir is not None:
                    cmd.extend(("--recording-dir", str(args.recording_dir.absolute())))
                url = f"http://{host}:8090/"
            if access.enabled:
                cmd += ["--token-file", str(access.path)]
            elif kind != "video":
                cmd.append("--no-auth")
            try:
                proc = subprocess.Popen(cmd, start_new_session=True)
            except Exception:
                return "error"
            state["proc"] = proc
            state["active"] = kind
            if not wait_http(url, timeout=15) or proc.poll() is not None:
                stop_group(proc)
                state["proc"] = None
                state["active"] = None
                return "error"
            return kind

    def stop_all():
        stop_group(state["proc"])

    def shutdown(signum, frame):
        stop_all()
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    from http.server import BaseHTTPRequestHandler, HTTPServer
    import json

    class H(OperatorMixin, BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def _send(self, code, body, ctype="text/html; charset=utf-8"):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.path == "/api/access":
                self._operator_state()
            elif self.path == "/operator_access.js":
                script = Path(__file__).resolve().parent / "shaderdesk/ui/operator_access.js"
                self._send(200, script.read_text(encoding="utf-8"), "text/javascript; charset=utf-8")
            elif self.path == "/status":
                p = state["proc"]
                alive = bool(p and p.poll() is None)
                self._send(200, json.dumps({"active": state["active"], "alive": alive, "pid": p.pid if p else None}), "application/json")
            else:
                self._send(200, html(self.headers.get("Host", f"{host}:{args.port}").split(":")[0], args.port, state["active"]))
        def do_POST(self):
            if self._operator_session(self.path) or not self._permit_write(self.path):
                return
            if self.path in ("/video", "/shader"):
                kind = "video" if self.path == "/video" else "shader"
                stop_all()
                state["proc"] = None
                state["active"] = None
                res = launch(kind)
                if res in ("video", "shader"):
                    self.send_response(303)
                    self.send_header("Location", "/")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                else:
                    self._send(503, json.dumps({"result": res}), "application/json")
            else:
                self._send(404, "not found", "text/plain")

    srv = HTTPServer((host, args.port), H)
    srv.access = access
    launch(args.start)
    try:
        srv.serve_forever()
    finally:
        stop_all()

if __name__ == "__main__":
    main()
