"""The wall games over HTTP.

Guests (the phones at /game) may only call /api/game/join, /api/game/input and /api/game/leave. Nothing they send
reaches the show: no document, undo, recovery or "Unsaved changes". `guest()` is the one place that decides who
may; the operator's Start and Stop go through the desk's ordinary routes."""
import json
import threading
import time

import rutas
from game_scene import code
from operator_access import origin_ok

GUEST_PATHS = ("/api/game/join", "/api/game/input", "/api/game/leave")
MAX_BODY = 256
# Per address, in a window of 2 seconds: several phones may share one, and a phone sends 15 a second at most.
RATE, WINDOW = 700, 2.0
_seen = {}
_seen_lock = threading.Lock()


class StoreSource:
    """What the game host needs to know of the desk. It only reads."""

    def __init__(self, store):
        self.store = store

    def state(self):
        s = self.store
        return {"blackout": bool(s._blackout), "freeze": bool(s._freeze),
                # a scene, a look, another effect, a clip, another show, or the walk: somebody else wants the wall
                "key": (s._scenes.revision, s._shader, id(s._doc), s._clip_revision, s.walk is not None)}

    def zones(self):
        with self.store._lock:
            outputs = self.store._effective_outputs(render=True)
            return [{"points": z["points"], "mode": z.get("mode", "scene"), "enabled": z.get("enabled", True)}
                    for z in outputs[0].get("zones", ())] if outputs else []

    def url(self):
        netinfo = getattr(self.store, "netinfo", None)
        base = netinfo.qr_url() if netinfo is not None else None
        return base + "/game" if base else None

    def qr(self, url):
        return code(url) is not None


def view(host, player):
    """What one phone is told: a few short fields."""
    with host.lock:
        game = host.game
        if not host.on or game is None:
            return {"on": False, "id": player.pid, "n": player.number, "every": 1500}
        colour, side = game.look(player)
        count = len(host.playing())
        return {"on": True, "id": player.pid, "n": player.number, "game": game.NAME, "title": game.TITLE,
                "axis": game.AXIS, "phase": game.phase, "c": colour, "side": side, "score": game.scores(),
                "mine": game.shown_score(player), "buzz": player.buzz, "wait": bool(game.waiting(player)),
                "locked": player.locked > game.clock, "players": count,
                "every": 66 if count <= 8 else 100 if count <= 16 else 140}


def _number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError("number out of range")
    return value


def handle(host, path, payload):
    """(status, reply) of one guest call."""
    pid = payload.get("id")
    if pid is not None and not isinstance(pid, str):
        raise ValueError("id must be a string")
    if path == "/api/game/leave":
        host.leave(pid)
        return 200, {}
    host.advance()
    if path == "/api/game/join":
        try:
            player = host.join(pid)
        except ValueError as error:
            return 409, {"error": str(error)}
        return 200, view(host, player)
    value, taps = payload.get("p"), payload.get("t")
    player = host.input(pid, None if value is None else _number(value, 0, 1),
                        None if taps is None else _number(taps, 0, 1e9))
    if player is None:
        return 404, {"error": "join again"}
    return 200, view(host, player)


def _allowed(address):
    now = time.monotonic()
    with _seen_lock:
        start, count = _seen.get(address, (now, 0))
        if now - start >= WINDOW:
            start, count = now, 0
        if len(_seen) > 512:
            _seen.clear()
        _seen[address] = (start, count + 1)
    return count < RATE


def guest(handler):
    """A POST of a phone. The only door guests have, and the one place to open or close it."""
    access = handler.operator_access
    host = getattr(handler.server.store, "game", None)
    raw = None
    try:
        length = int(handler.headers.get("Content-Length", "0"))
        if 0 < length <= MAX_BODY:          # read it whatever the answer is: the phone must get the answer
            handler.connection.settimeout(5)
            raw = handler.rfile.read(length)
    except (ValueError, OSError):
        pass
    if not origin_ok(handler.headers):
        status, reply = 403, {"error": "Origin not allowed"}
    elif not access.authorized(handler.headers):
        status, reply = 401, {"error": "Operator access required"}
    elif not _allowed(handler.client_address[0]):
        status, reply = 429, {"error": "Too many requests"}
    elif host is None or handler.path not in GUEST_PATHS:
        status, reply = 404, {"error": "Path not available"}
    else:
        try:
            payload = json.loads(raw) if raw else None
            if not isinstance(payload, dict):
                raise ValueError("expected a small object")
            status, reply = handle(host, handler.path, payload)
        except ValueError:
            status, reply = 400, {"error": "Bad request"}
    body = json.dumps(reply, separators=(",", ":")).encode()
    # A phone talks many times a second: keep its connection, so each word does not pay for a new one.
    keep = (status == 200 and handler.request_version == "HTTP/1.1"
            and handler.headers.get("Connection", "").lower() != "close")
    if keep:
        handler.protocol_version = "HTTP/1.1"
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    if not keep:
        handler.send_header("Connection", "close")      # said aloud: an earlier answer may have promised more
    handler.end_headers()
    handler.wfile.write(body)
    handler.close_connection = not keep


def control(server, payload):
    """The operator: {"action": "start" | "stop" | "speed", "game", "speed"}."""
    host = getattr(server.store, "game", None)
    if host is None:
        raise rutas.HttpError(503, "This desk has no games.")
    action = payload.get("action")
    if action == "start":
        host.start(payload.get("game"), payload.get("speed"))
        tank = getattr(server.store, "creatures", None)
        if tank is not None:
            tank.command({"action": "stop"})        # one at a time on the wall: the last one started
    elif action == "stop":
        host.stop()
    elif action == "speed":
        host.set_speed(payload.get("speed"))
    else:
        raise ValueError("Choose start, stop or speed.")
    return server.store.state()


rutas.ruta_post("/api/game/control")(control)
