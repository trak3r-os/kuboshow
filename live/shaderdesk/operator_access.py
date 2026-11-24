"""Autorización de operador para las interfaces HTTP de la LAN."""
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import stat
import tempfile
import threading
import time
from collections import OrderedDict, deque
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

_TOKEN = re.compile(r"[A-Za-z0-9_-]{22,128}")
_SESSION = re.compile(r"([0-9]{1,12})\.([0-9a-f]{64})")
_COOKIE_NAME = "kuboshow_operator"
_TTL = 12 * 3600


class Access:
    def __init__(self, token=None, clock=time.monotonic, wall_clock=time.time):
        self._clock = clock
        self._wall = wall_clock
        if token is not None and (not isinstance(token, str) or not _TOKEN.fullmatch(token)):
            raise ValueError("El token debe tener entre 22 y 128 caracteres alfanuméricos, guiones o guiones bajos")
        self.token = token
        self.enabled = bool(self.token)
        self._lock = threading.Lock()
        self._buckets = OrderedDict()
        self._limits = {
            "login": (8, 60.0),
            "input": (400, 2.0),
            "other": (250, 5.0),
        }

    # ---------- verificación de credenciales ----------
    def verify(self, token):
        if not self.enabled or not isinstance(token, str):
            return False
        if not _TOKEN.fullmatch(token):
            return False
        return secrets.compare_digest(self.token, token)

    # ---------- cookie firmada con expiración ----------
    def _sign(self, exp):
        msg = f"operator-cookie:{exp}".encode("ascii")
        return hmac.new(self.token.encode("ascii"), msg, hashlib.sha256).hexdigest()

    def _make_cookie_value(self):
        exp = int(self._wall() + _TTL)
        return f"{exp}.{self._sign(exp)}"

    def _parse_cookie(self, value):
        match = _SESSION.fullmatch(value)
        if not match:
            return False
        exp, sig = match.groups()
        return int(exp) > self._wall() and secrets.compare_digest(self._sign(int(exp)), sig)

    def authorized(self, headers):
        if not self.enabled:
            return True
        auth = headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            if self.verify(auth[7:].strip()):
                return True
        raw = headers.get("Cookie", "")
        if raw:
            try:
                jar = SimpleCookie()
                jar.load(raw)
            except CookieError:
                return False
            morsel = jar.get(_COOKIE_NAME)
            if morsel and self._parse_cookie(morsel.value):
                return True
        return False

    def cookie(self, expired=False):
        if not self.enabled:
            return ""
        val = "" if expired else self._make_cookie_value()
        return (
            f"{_COOKIE_NAME}={val}; Path=/; HttpOnly; SameSite=Strict; "
            f"Max-Age={0 if expired else _TTL}"
        )

    def allow(self, peer, kind):
        limit, window = self._limits[kind]
        now = self._clock()
        key = (kind, peer)
        with self._lock:
            stamps = self._buckets.setdefault(key, deque())
            self._buckets.move_to_end(key)
            if len(self._buckets) > 1024:
                self._buckets.popitem(last=False)
            while stamps and now - stamps[0] >= window:
                stamps.popleft()
            if len(stamps) >= limit:
                return False
            stamps.append(now)
            return True


def origin_ok(headers):
    host, origin = headers.get("Host", ""), headers.get("Origin")
    return (headers.get("Sec-Fetch-Site") != "cross-site"
            and (origin is None or bool(host) and origin in ("http://" + host, "https://" + host)))


def _read_token(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) != 0o600:
            raise ValueError("El fichero del token debe ser regular y tener permisos 0600")
        return stream.read(256).decode("ascii").strip()


_AUDIT = logging.getLogger("control.operador")


def load_access(host, data_dir, token_file=None):
    """Operator access is off unless asked for.

    It turns on with --token-file, or on the LAN when the file ``<data>/.operator-auth`` exists; then the token
    lives in ``<data>/.operator-token`` and is created on first use. Loopback never needs it.
    """
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host.lower() == "localhost"
    if token_file is None and (loopback or not (Path(data_dir) / ".operator-auth").exists()):
        return Access()
    path = Path(token_file) if token_file is not None else Path(data_dir) / ".operator-token"
    path = path.absolute()
    try:
        token = _read_token(path)
    except FileNotFoundError:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(secrets.token_urlsafe(32).encode("ascii") + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
                try:
                    os.link(temp, path)
                except FileExistsError:
                    pass
            finally:
                temp.unlink()
        token = _read_token(path)
    access = Access(token)
    access.path = path
    if not _AUDIT.handlers:
        _AUDIT.addHandler(logging.StreamHandler())
        _AUDIT.setLevel(logging.INFO)
        _AUDIT.propagate = False
    return access


_DISABLED = Access()


class OperatorMixin:
    """Control de peticiones compartido por la Mesa, vídeo y selector."""

    @property
    def operator_access(self):
        return getattr(self.server, "access", _DISABLED)

    def _operator_json(self, code, body, cookie=None):
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(raw)

    def _operator_state(self):
        access = self.operator_access
        self._operator_json(200, {"enabled": access.enabled,
                                  "operator": access.authorized(self.headers)})

    def _operator_session(self, path):
        if path not in ("/api/login", "/api/logout"):
            return False
        access = self.operator_access
        if not origin_ok(self.headers):
            self._operator_json(403, {"error": "Origen no permitido"})
        elif path == "/api/logout":
            self._operator_json(200, {"operator": not access.enabled}, access.cookie(expired=True))
        elif not access.enabled:
            self._operator_json(200, {"operator": True})
        elif not access.allow(self.client_address[0], "login"):
            self._operator_json(429, {"error": "Espera un minuto antes de intentarlo de nuevo"})
        else:
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 1024:
                    raise ValueError
                self.connection.settimeout(5)
                data = json.loads(self.rfile.read(length))
            except (ValueError, OSError):
                self._operator_json(400, {"error": "Credencial no válida"})
                return True
            if isinstance(data, dict) and access.verify(data.get("token")):
                _AUDIT.info("operador: sesión iniciada")
                self._operator_json(200, {"operator": True}, access.cookie())
            else:
                _AUDIT.warning("operador: acceso rechazado")
                self._operator_json(401, {"error": "Token no válido"})
        return True

    def _permit_write(self, path):
        access = self.operator_access
        if not origin_ok(self.headers):
            self._operator_json(403, {"error": "Origen no permitido"})
            return False
        if not access.authorized(self.headers):
            self._operator_json(401, {"error": "Se requiere acceso de operador"})
            return False
        if access.enabled:
            kind = "input" if path in ("/api/input", "/api/link", "/api/timecode", "/api/morph", "/api/midi-clock", "/api/performance") else "other"
            if not access.allow(self.client_address[0], kind):
                self._operator_json(429, {"error": "Demasiadas peticiones"})
                return False
            if kind != "input":
                action = path.strip("/").split("/", 2)[:2]
                _AUDIT.info("operador: %s %s", self.command, "/".join(action))
        return True
