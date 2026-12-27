"""What the phones and the desk page say to the creatures over HTTP.

Guests (the /draw page): POST /api/draw/send {"phone", "kind", "image"}, POST /api/draw/trick {"phone", "id"} and
GET /api/draw/status?phone=&id=. Operator: GET /api/creatures/picture/<id>.png (POST /api/creatures is in rutas.py).
Nothing here reaches the show document, undo, recovery or "Unsaved changes"."""
import json
from urllib.parse import parse_qs

from creatures import Refused

MAX_BODY = 100 * 1024
# What the operator puts on the wall by hand: a world gives way to it (see Tank.launched).
_LAUNCHES = {"scene": ("launch", "next", "previous", "take"), "play": ("look", "next", "surprise", "back", "autopilot"),
             "project": ("load",), "demo": None, "shader": None}


def launches(kind, command=None):
    """Whether this request of the desk, or press of a pad (a pad's scene comes without a command), puts another
    picture on the wall."""
    if kind not in _LAUNCHES:
        return False
    actions = _LAUNCHES[kind]
    if actions is None:
        return True
    command = command if isinstance(command, dict) else {"action": "launch"}
    return command.get("action") in actions and command.get("on", True) is not False


def guest_url(store):
    netinfo = getattr(store, "netinfo", None)
    address = netinfo.qr_url() if netinfo is not None else None
    return address + "/draw" if address else None


def guest_allowed(handler, write):
    """The one place that decides who may play: today, whoever may operate the desk. A "guests may enter" switch
    belongs here. Answers the request itself when it says no."""
    if write:
        return handler._permit_write(handler.path)
    if not handler.operator_access.authorized(handler.headers):
        handler._send_json(401, {"error": "Operator access required"})
        return False
    return True


def wants(path):
    return path.partition("?")[0] == "/draw" or path.startswith(("/api/draw/", "/api/creatures/"))


def serve_get(handler):
    path, _, query = handler.path.partition("?")
    if path == "/draw":
        handler._serve_html("draw.html")
        return
    tank = handler.server.store.creatures
    if tank is None or not guest_allowed(handler, False):
        if tank is None:
            handler._send_json(404, {"error": "Path not available"})
        return
    if path == "/api/draw/status":
        fields = parse_qs(query)
        handler._send_json(200, tank.status(handler.client_address[0], fields.get("phone", [None])[0],
                                            fields.get("id", [None])[0]))
    elif path.startswith("/api/creatures/picture/"):
        image = tank.picture(path.removeprefix("/api/creatures/picture/").removesuffix(".png"))
        if image is None:
            handler._send_json(404, {"error": "Drawing not found"})
            return
        handler.send_response(200)
        handler.send_header("Content-Type", "image/png")
        handler.send_header("Content-Length", str(len(image)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(image)
    else:
        handler._send_json(404, {"error": "Path not available"})


def _body(handler):
    """A small JSON object, or None after answering why not."""
    try:
        length = int(handler.headers.get("Content-Length", "0"))
    except ValueError:
        length = -1
    if not 0 < length <= MAX_BODY:
        handler.close_connection = True
        handler._send_json(413, {"error": "Too big", "code": "bad"})
        return None
    try:
        handler.connection.settimeout(8)
        payload = json.loads(handler.rfile.read(length))
    except (ValueError, OSError, RecursionError):
        payload = None
    if not isinstance(payload, dict):
        handler._send_json(400, {"error": "Invalid request", "code": "bad"})
        return None
    return payload


def serve_post(handler):
    tank = handler.server.store.creatures
    if tank is None:
        handler._send_json(404, {"error": "Path not available"})
        return
    if not guest_allowed(handler, True):
        return
    call = {"/api/draw/send": tank.submit, "/api/draw/trick": tank.trick}.get(handler.path)
    if call is None:
        handler._send_json(404, {"error": "Path not available"})
        return
    payload = _body(handler)
    if payload is None:
        return
    try:
        handler._send_json(200, call(handler.client_address[0], payload))
    except Refused as error:
        handler._send_json(error.status, {"error": str(error), "code": error.code,
                                          **({"retry": error.retry} if error.retry else {})})
    except Exception:
        handler._send_json(500, {"error": "internal error"})
