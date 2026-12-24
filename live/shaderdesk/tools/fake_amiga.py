#!/usr/bin/env python3
"""fake_amiga.py — a stand-in for an Amiga with DemoConfig, for the tests and for rehearsing without the machine.

  python3 tools/fake_amiga.py --port 6800      # then type 127.0.0.1 as the address in the Amiga panel

It speaks the same line protocol and serves /api/screen.bmp on the same port. The answers were copied from
DemoConfig's net.c; it draws nothing but a colour that changes with the effect.
"""
import argparse
import json
import socketserver
import struct
import threading
import time

EFFECTS = {
    "boing": {"gravedad": (30, 5, 80), "giro": (12, -40, 40)},
    "copper": {"velocidad": (8, 0, 40), "barras": (6, 1, 12)},
    "fuego": {"calor": (70, 0, 100)},
    "plasma": {"velocidad": (4, 0, 20), "zoom": (4, 1, 12), "colores": (0, 0, 3)},
    "scroller": {"velocidad": (6, 1, 20), "altura": (40, 0, 90)},
    "tunel": {"velocidad": (6, -20, 20)},
}


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        amiga, known = self.server, not self.server.token
        amiga.sockets.append(self.connection)
        try:
            for raw in self.rfile:
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith("GET ") and " HTTP/1." in line:
                    return self._http(line)
                if amiga.silent:
                    amiga.gone.wait()
                    return
                if line.startswith("auth "):
                    known = line[5:] == amiga.token
                    self._send("OK\n" if known else "ERR clave incorrecta\n")
                elif not known:
                    self._send("ERR falta la clave: auth CLAVE\n")
                else:
                    self._send(amiga.command(line))
                if not known:
                    return
        except OSError:
            pass

    def _send(self, text):
        self.wfile.write(text.encode("utf-8"))

    def _http(self, line):
        for header in self.rfile:
            if not header.strip():
                break
        self.server.pictures += 1
        body = self.server.picture() if line.split()[1] == "/api/screen.bmp" else b""
        self.wfile.write(b"HTTP/1.1 %d X\r\nContent-Type: image/bmp\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
                         % (200 if body else 404, len(body)) + body)


class FakeAmiga(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True
    block_on_close = False

    def __init__(self, port=0, token=""):
        super().__init__(("127.0.0.1", port), _Handler)
        self.port, self.token = self.server_address[1], token
        self.lock, self.gone = threading.Lock(), threading.Event()
        self.silent = False         # True: takes commands and never answers, like a frozen machine
        self.log, self.sockets, self.pictures = [], [], 0
        self.effect, self.values = "plasma", {}
        self.text, self.speed, self.paused, self.info, self.show = "HELLO", 100, False, True, 0
        self._load("plasma")
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def close(self):
        """Pull the plug: the port and every open connection."""
        self.gone.set()
        self.shutdown()
        self.server_close()
        for connection in self.sockets:
            try:
                connection.shutdown(2)
            except OSError:
                pass

    def _load(self, name):
        self.effect, self.values = name, {param: spec[0] for param, spec in EFFECTS[name].items()}

    def status(self):
        return {"version": "2.0", "effect": self.effect, "unsaved": False, "paused": self.paused, "stopped": False,
                "speed": self.speed, "info": self.info, "show": self.show, "fps": 0 if self.paused else 50, "ms": 8,
                "conv": 1, "t": int(time.monotonic() * 1024) & 0x7fffffff, "text": self.text, "line": 0, "error": "",
                "params": [{"name": name, "value": self.values[name], "min": low, "max": high, "def": default}
                           for name, (default, low, high) in EFFECTS[self.effect].items()]}

    def command(self, line):
        word, _, rest = line.partition(" ")
        with self.lock:
            if word != "status":
                self.log.append(line)
            if word == "status":
                return "OK " + json.dumps(self.status()) + "\n"
            if word == "list":
                return "OK\n" + "".join(name + "\n" for name in EFFECTS) + ".\n"
            if word == "load":
                if rest not in EFFECTS:
                    return "ERR no existe ese efecto\n"
                self._load(rest)
            elif word in ("next", "prev"):
                names = list(EFFECTS)
                self._load(names[(names.index(self.effect) + (1 if word == "next" else -1)) % len(names)])
                return "OK %s\n" % self.effect
            elif word == "set":
                name, _, value = rest.partition(" ")
                if name not in self.values:
                    return "ERR este efecto no tiene ese mando\n"
                _, low, high = EFFECTS[self.effect][name]
                self.values[name] = max(low, min(high, int(value)))
            elif word == "text":
                self.text = rest[:127]
            elif word == "speed":
                self.speed = int(rest)
            elif word in ("pause", "resume"):
                self.paused = word == "pause"
            elif word == "info":
                self.info = rest == "on"
            elif word == "show":
                self.show = int(rest)
            elif word not in ("reload", "front"):
                return "ERR no conozco ese comando (prueba help)\n"
            return "OK\n"

    def picture(self):
        width, height, hue = 320, 256, list(EFFECTS).index(self.effect) * 40 + 30
        palette = b"".join(bytes(((i + hue) % 256, i, 255 - i, 0)) for i in range(256))
        body = b"".join(bytes((x ^ y) & 255 for x in range(width)) for y in range(height))
        head = 54 + len(palette)
        return (b"BM" + struct.pack("<IIIIiiHHIIIIII", head + len(body), 0, head, 40, width, -height, 1, 8, 0, len(body), 0, 0, 0, 0)
                + palette + body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="A pretend Amiga with DemoConfig, on this machine only")
    parser.add_argument("--port", type=int, default=6800)
    parser.add_argument("--token", default="")
    options = parser.parse_args()
    fake = FakeAmiga(options.port, options.token)
    print("Pretend Amiga on 127.0.0.1:%d (Ctrl+C to stop)" % fake.port, flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        fake.close()
