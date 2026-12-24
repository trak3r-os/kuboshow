"""amiga.py — remote control of an Amiga that runs DemoConfig (the live demoscene effects program).

DemoConfig listens on one TCP port (6800) and speaks a line protocol: one command per line, answered with
"OK...", "ERR reason", or "OK" followed by lines up to a single ".". This module keeps ONE connection open, because
a knob linked to the sound would otherwise open ten connections per second against a very small TCP stack.

Everything that reaches the network happens in one worker thread. The desk only leaves notes (`cue`, `turn`,
`command`), so an Amiga that is slow, off or frozen can never hold up the picture:

  * a cue (effect, text, speed, controls) is kept until it is delivered; a newer one replaces it;
  * a knob keeps only its latest position, and is forgotten while the Amiga is away.

Starting and closing DemoConfig, and running programs on the Amiga, are deliberately not offered here.
"""
import http.client
import ipaddress
import json
import os
import re
import socket
import tempfile
import threading
import time

from scenes import scene_name

EFFECT_RE = re.compile(r"[a-z0-9_-]{1,24}")
PARAM_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,22}")
HOST_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
TOKEN_RE = re.compile(r"[\x21-\x7e]{1,31}")
MAX_TEXT = 127          # DemoConfig keeps 128 bytes; characters outside Latin-1 arrive there as "?"
MAX_LINKS = 32
MAX_SCENES = 64
MAX_PARAMS = 16
DEFAULTS = {"enabled": False, "host": "", "port": 6800, "token": ""}

GAP = 0.1               # seconds between two rounds of commands: at most ten knob moves per second
POLL = 2.0              # seconds between two status requests
RETRY = (2.0, 4.0, 8.0, 15.0)
CONNECT_TIMEOUT = 2.5
REPLY_TIMEOUT = 4.0
LOAD_TIMEOUT = 15.0     # an effect is compiled and prepared before the Amiga answers
MAX_REPLY = 64 * 1024
MAX_SCREEN = 512 * 1024
SCREEN_AGE = 1.0        # a picture younger than this is served again instead of asking the Amiga


class Refused(Exception):
    """The Amiga understood the command and said no."""


# ---------- validation ----------
def _whole(value, low, high, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value != int(value) \
            or not low <= value <= high:
        raise ValueError("%s must be a whole number between %d and %d." % (what, low, high))
    return int(value)


def effect_name(raw):
    if not isinstance(raw, str) or not EFFECT_RE.fullmatch(raw):
        raise ValueError("Amiga effect names use a-z, 0-9, hyphen and underscore (24 at most).")
    return raw


def clean_text(raw):
    if not isinstance(raw, str):
        raise ValueError("The Amiga text must be text.")
    text = " ".join("".join(c if c.isprintable() else " " for c in raw).split())
    if len(text) > MAX_TEXT:
        raise ValueError("The Amiga text can have %d characters at most." % MAX_TEXT)
    return text


def validate_cue(raw):
    """{"effect","text","speed","params"}, all optional but at least one: what to change on the Amiga."""
    if not isinstance(raw, dict) or not raw or not {"effect", "text", "speed", "params"}.issuperset(raw):
        raise ValueError("An Amiga cue has an effect, a text, a speed or controls.")
    cue = {}
    if "effect" in raw:
        cue["effect"] = effect_name(raw["effect"])
    if "text" in raw:
        cue["text"] = clean_text(raw["text"])
    if "speed" in raw:
        cue["speed"] = _whole(raw["speed"], 0, 1000, "The Amiga speed")
    if "params" in raw:
        params = raw["params"]
        if not isinstance(params, dict) or len(params) > MAX_PARAMS:
            raise ValueError("An Amiga cue has %d controls at most." % MAX_PARAMS)
        cue["params"] = {}
        for name, value in params.items():
            if not isinstance(name, str) or not PARAM_RE.fullmatch(name):
                raise ValueError("Invalid Amiga control name.")
            cue["params"][name] = _whole(value, -2 ** 31, 2 ** 31 - 1, "An Amiga control")
    return cue


def _fraction(raw):
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 <= raw <= 1:
        raise ValueError("The range of an Amiga link goes from 0 to 1.")
    return float(raw)


def validate_show(raw, source_ok):
    """The "amiga" key of a show: {"scenes": {scene: cue}, "links": [{source, param, low, high}]}."""
    if not isinstance(raw, dict) or not {"scenes", "links"}.issuperset(raw):
        raise ValueError("Invalid Amiga settings.")
    scenes, links = raw.get("scenes", {}), raw.get("links", [])
    if not isinstance(scenes, dict) or len(scenes) > MAX_SCENES:
        raise ValueError("Invalid Amiga scenes.")
    if not isinstance(links, list) or len(links) > MAX_LINKS:
        raise ValueError("The Amiga takes %d links at most." % MAX_LINKS)
    result = {"scenes": {scene_name(name): validate_cue(cue) for name, cue in scenes.items()}, "links": []}
    seen = set()
    for link in links:
        if not isinstance(link, dict) or not {"source", "param", "low", "high"}.issuperset(link):
            raise ValueError("Invalid Amiga link.")
        source, param = link.get("source"), link.get("param")
        if not source_ok(source):
            raise ValueError("Invalid source in an Amiga link.")
        if not isinstance(param, str) or not PARAM_RE.fullmatch(param):
            raise ValueError("Invalid Amiga control name.")
        if param in seen:
            raise ValueError("Each Amiga control takes one link.")
        seen.add(param)
        result["links"].append({"source": source, "param": param,
                                "low": _fraction(link.get("low", 0)), "high": _fraction(link.get("high", 1))})
    return result


def validate_config(raw, previous=DEFAULTS):
    """Connection settings. A missing token keeps the previous one, an empty one removes it."""
    if not isinstance(raw, dict):
        raise ValueError("Invalid Amiga connection.")
    enabled, host = raw.get("enabled", previous["enabled"]), raw.get("host", previous["host"])
    token = raw.get("token", previous["token"])
    if type(enabled) is not bool:
        raise ValueError("The Amiga must be on or off.")
    if not isinstance(host, str):
        raise ValueError("Invalid Amiga address.")
    host = host.strip()
    if host and not HOST_RE.fullmatch(host):
        raise ValueError("The Amiga address is an IP such as 192.168.1.50, or a local name.")
    if host and _is_ip(host) and not _is_local(host):
        raise ValueError("The Amiga must be on the local network.")
    if enabled and not host:
        raise ValueError("Type the address of the Amiga first.")
    if not isinstance(token, str) or token and not TOKEN_RE.fullmatch(token):
        raise ValueError("The Amiga password has 31 characters at most, without spaces.")
    return {"enabled": enabled, "host": host, "token": token,
            "port": _whole(raw.get("port", previous["port"]), 1, 65535, "The port")}


def _is_ip(host):
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _is_local(address):
    ip = ipaddress.ip_address(address)
    return ip.version == 4 and ip.is_private and not ip.is_unspecified


def resolve(host):
    """The IPv4 address of the Amiga. Names must lead to the local network, too."""
    address = host if _is_ip(host) else socket.gethostbyname(host)
    if not _is_local(address):
        raise OSError("the address is not on the local network")
    return address


# ---------- the line protocol ----------
class Connection:
    def __init__(self, host, port, token="", timeout=CONNECT_TIMEOUT):
        self._socket = socket.create_connection((resolve(host), port), timeout)
        self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._buffer = b""
        try:
            if token:
                self.ask("auth " + token)
        except BaseException:
            self.close()
            raise

    def _line(self, deadline):
        while b"\n" not in self._buffer:
            left = deadline - time.monotonic()
            if left <= 0:
                raise socket.timeout("the Amiga does not answer")
            self._socket.settimeout(left)
            data = self._socket.recv(8192)
            if not data:
                raise ConnectionError("the Amiga closed the connection")
            self._buffer += data
            if len(self._buffer) > MAX_REPLY:
                raise ConnectionError("the answer of the Amiga is too long")
        line, _, self._buffer = self._buffer.partition(b"\n")
        return line.decode("utf-8", "replace").rstrip("\r")

    def ask(self, command, many=False, timeout=REPLY_TIMEOUT):
        """Send one command. Returns the text after OK, or the list of lines if `many`."""
        deadline = time.monotonic() + timeout
        self._socket.settimeout(timeout)
        self._socket.sendall(command.encode("utf-8") + b"\n")
        first = self._line(deadline)
        if first.startswith("ERR"):
            raise Refused(first[3:].strip() or "refused")
        if not first.startswith("OK"):
            raise ConnectionError("that machine does not answer like DemoConfig")
        if not many:
            return first[2:].strip()
        lines, size = [], 0
        while (line := self._line(deadline)) != ".":
            size += len(line) + 1
            if size > MAX_REPLY:
                raise ConnectionError("the answer of the Amiga is too long")
            lines.append(line)
        return lines

    def close(self):
        try:
            self._socket.close()
        except OSError:
            pass


# ---------- the link ----------
class AmigaLink:
    _SIMPLE = {"pause": "pause", "resume": "resume", "next": "next", "previous": "prev", "reload": "reload",
               "front": "front"}

    def __init__(self, path=None, connect=Connection, clock=time.monotonic, gap=GAP, poll=POLL, retry=RETRY):
        self._path, self._connect, self._clock = path, connect, clock
        self._gap, self._poll, self._retry = gap, poll, retry
        self._wake = threading.Condition()
        self._thread = None
        self._closing = False
        self._epoch = 0             # goes up with every change of address: old connections are dropped
        self._config = self._read()
        self._online = False
        self._error = ""            # why there is no connection
        self._refused = ""          # what the Amiga said no to, until something works again
        self._seen = None
        self._status = {}
        self._effects = []
        self._cue = {}
        self._turns = {}
        self._commands = []
        self._screen_lock = threading.Lock()
        self._screen = (None, 0.0, -1)

    # --- settings ---
    def _read(self):
        try:
            with open(self._path, encoding="utf-8") as stream:
                return validate_config(json.load(stream))
        except (OSError, TypeError, ValueError):
            return dict(DEFAULTS)

    def _write(self, config):
        if self._path is None:
            return
        folder = os.path.dirname(self._path) or "."
        os.makedirs(folder, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=folder, suffix=".tmp")     # mode 0600: it may hold a password
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(config, stream, indent=2)
            os.replace(temporary, self._path)
        except BaseException:
            os.unlink(temporary)
            raise

    def configure(self, raw):
        with self._wake:
            config = validate_config(raw, self._config)
            self._write(config)
            changed, self._config = config != self._config, config
            if changed:
                self._epoch += 1
                self._online, self._error, self._refused, self._seen = False, "", "", None
                self._status, self._effects = {}, []
                self._cue, self._turns, self._commands = {}, {}, []
                self._wake.notify_all()
        self.start()

    def start(self):
        with self._wake:
            if self._closing or not self._config["enabled"] or self._thread is not None:
                return
            self._thread = threading.Thread(target=self._run, name="amiga", daemon=True)
            self._thread.start()

    def stop(self):
        with self._wake:
            self._closing = True
            thread = self._thread
            self._wake.notify_all()
        if thread is not None:
            thread.join(1)          # it may be waiting for an Amiga that is gone: it is a daemon, leave it

    # --- notes from the desk: none of these touch the network ---
    def cue(self, raw):
        cue = validate_cue(raw)
        with self._wake:
            if self._config["enabled"]:
                self._cue = self._merge(self._cue, cue)
                self._wake.notify_all()

    @staticmethod
    def _merge(waiting, new):
        merged = {**waiting, **new}
        if "effect" not in new and "params" in new:
            merged["params"] = {**waiting.get("params", {}), **new["params"]}
        elif "effect" in new and "params" not in new:
            merged.pop("params", None)      # controls of the effect that was going to play
        return merged

    def turn(self, param, fraction):
        """Move a control to a fraction (0..1) of its own range. Forgotten if the effect has no such control."""
        with self._wake:
            if self._online:
                self._turns[param] = min(1.0, max(0.0, fraction))
                self._wake.notify_all()

    def feed(self, links, source, value):
        for link in links:
            if link["source"] == source:
                self.turn(link["param"], link["low"] + (link["high"] - link["low"]) * value)

    def command(self, payload):
        """POST /api/amiga."""
        if not isinstance(payload, dict):
            raise ValueError("Invalid Amiga command.")
        action = payload.get("action")
        if action == "connect":
            self.configure({k: v for k, v in payload.items() if k != "action"})
            return self.status()
        if not self._config["enabled"]:
            raise ValueError("Switch the Amiga on first.")
        if action == "cue":
            self.cue({k: v for k, v in payload.items() if k != "action"})
            return self.status()
        if action in self._SIMPLE:
            line = self._SIMPLE[action]
        elif action == "refresh":
            line = "list"
        elif action == "cycle":
            line = "show %d" % _whole(payload.get("seconds"), 0, 3600, "The time per effect")
        elif action == "info":
            if type(payload.get("on")) is not bool:
                raise ValueError("The information line must be on or off.")
            line = "info " + ("on" if payload["on"] else "off")
        else:
            raise ValueError("Unknown Amiga command.")
        with self._wake:
            if not self._online:
                raise ValueError("The Amiga is not answering.")
            if len(self._commands) < 16:
                self._commands.append(line)
            self._wake.notify_all()
        return self.status()

    # --- what the panel shows ---
    def status(self):
        with self._wake:
            config, status = self._config, self._status
            return {
                "enabled": config["enabled"], "host": config["host"], "port": config["port"],
                "hasToken": bool(config["token"]), "online": self._online,
                "error": self._error, "refused": self._refused,
                "ago": None if self._seen is None else round(max(0.0, self._clock() - self._seen), 1),
                "waiting": bool(self._cue), "maxText": MAX_TEXT, "effects": list(self._effects),
                "now": {key: status.get(key) for key in ("effect", "text", "speed", "paused", "stopped", "error", "line",
                                                         "fps", "show", "info", "unsaved")} if status else None,
                "params": [dict(p) for p in status.get("params", [])],
            }

    def screen(self):
        """The picture on the Amiga as a BMP file, or None. One request at a time; it blocks the caller only."""
        with self._screen_lock:
            with self._wake:
                config, epoch, online = self._config, self._epoch, self._online
            image, taken, of = self._screen
            if image is not None and of == epoch and self._clock() - taken < SCREEN_AGE:
                return image
            if not online:
                return None
            link = None
            try:
                link = http.client.HTTPConnection(resolve(config["host"]), config["port"], timeout=REPLY_TIMEOUT)
                link.request("GET", "/api/screen.bmp", headers={"X-Token": config["token"]} if config["token"] else {})
                answer = link.getresponse()
                image = answer.read(MAX_SCREEN + 1)
                if answer.status != 200 or not image.startswith(b"BM") or len(image) > MAX_SCREEN:
                    return None
            except (OSError, http.client.HTTPException):
                return None
            finally:
                if link is not None:
                    link.close()
            self._screen = (image, self._clock(), epoch)
            return image

    # --- worker thread ---
    def _run(self):
        failures = 0
        while True:
            with self._wake:
                while not self._closing and not self._config["enabled"]:
                    self._wake.wait()
                if self._closing:
                    return
                config, epoch = self._config, self._epoch
            link = None
            try:
                link = self._connect(config["host"], config["port"], config["token"])
                self._talk(link, epoch)
                failures = 0
                continue                                    # the address changed, or the desk is closing
            except Refused as error:
                reason = "The Amiga refused the connection: %s" % error
            except (OSError, ValueError) as error:
                reason = str(error) or type(error).__name__
            finally:
                if link is not None:
                    link.close()
            with self._wake:
                if self._epoch == epoch:
                    if self._online:
                        failures = 0
                    self._online, self._error = False, reason
                    self._turns.clear()
                    self._commands.clear()
                    pause = self._retry[min(failures, len(self._retry) - 1)]
                    failures += 1
                    self._wake.wait_for(lambda: self._closing or self._epoch != epoch, pause)
                else:
                    failures = 0

    def _ask_status(self, link, epoch):
        try:
            status = json.loads(link.ask("status"))
            status["params"] = [{"name": str(p["name"]), **{key: int(p[key]) for key in ("value", "min", "max", "def")}}
                                for p in status["params"][:64]]
        except (KeyError, TypeError, ValueError):
            raise ConnectionError("that machine does not answer like DemoConfig") from None
        with self._wake:
            if self._epoch == epoch:
                self._status, self._online, self._error, self._seen = status, True, "", self._clock()

    def _ask_effects(self, link, epoch):
        names = [name for name in link.ask("list", many=True) if EFFECT_RE.fullmatch(name)][:256]
        with self._wake:
            if self._epoch == epoch:
                self._effects = names

    def _say(self, link, command, timeout=REPLY_TIMEOUT):
        """One command; False if the Amiga said no (shown in the panel, not a connection fault)."""
        try:
            link.ask(command, timeout=timeout)
        except Refused as error:
            with self._wake:
                self._refused = str(error)[:200]
            return False
        return True

    def _talk(self, link, epoch):
        self._ask_status(link, epoch)
        self._ask_effects(link, epoch)
        polled = self._clock()
        while True:
            with self._wake:
                self._wake.wait_for(lambda: self._closing or self._epoch != epoch or self._cue or self._turns or self._commands,
                                    max(0.0, polled + self._poll - self._clock()))
                if self._closing or self._epoch != epoch:
                    return
                cue, self._cue = self._cue, {}
                turns, self._turns = self._turns, {}
                commands, self._commands = self._commands, []
            fresh = False
            if cue:
                try:
                    self._deliver(link, cue)
                except (OSError, ValueError):
                    with self._wake:                        # not delivered: play it when the Amiga is back
                        if self._epoch == epoch:
                            self._cue = self._merge(cue, self._cue)
                    raise
                fresh = True
            for command in commands:
                if command == "list":
                    self._ask_effects(link, epoch)
                elif self._say(link, command, LOAD_TIMEOUT if command in ("next", "prev", "reload") else REPLY_TIMEOUT):
                    with self._wake:
                        self._refused = ""
                fresh = True
            if turns and not fresh:
                self._move(link, turns)
            if fresh or self._clock() - polled >= self._poll:
                self._ask_status(link, epoch)
                polled = self._clock()
            with self._wake:
                self._wake.wait_for(lambda: self._closing or self._epoch != epoch, self._gap)

    def _deliver(self, link, cue):
        good = True
        if "text" in cue:
            good &= self._say(link, "text " + cue["text"])
        if "speed" in cue:
            good &= self._say(link, "speed %d" % cue["speed"])
        if "effect" in cue and not self._say(link, "load " + cue["effect"], LOAD_TIMEOUT):
            return                                          # its controls belong to an effect that is not there
        for name, value in cue.get("params", {}).items():
            good &= self._say(link, "set %s %d" % (name, value))
        if good:
            with self._wake:
                self._refused = ""

    def _move(self, link, turns):
        with self._wake:
            params = {p["name"]: p for p in self._status.get("params", [])}
        for name, fraction in turns.items():
            param = params.get(name)
            if param is None:
                continue
            value = round(param["min"] + (param["max"] - param["min"]) * fraction)
            if value != param["value"] and self._say(link, "set %s %d" % (name, value)):
                with self._wake:
                    param["value"] = value
