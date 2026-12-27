"""Creatures: pictures drawn on phones that come alive on the wall (the desk's side, without any drawing).

The tank holds the guests' drawings (waiting or on the wall), the desk's own creatures and what the operator chose.
It is live state like blackout: never part of the show document, undo, recovery or "Unsaved changes", and nothing is
written to disk unless the operator presses "Keep these drawings". creatures_sim.py moves them, creatures_gl.py draws
them, creatures_http.py is what the phones and the desk page talk to.

Operator commands (POST /api/creatures): {"action": "start", "world"}, "stop", "auto" ("on"), "approve" / "reject"
("id"), "clear", "restore", "keep", "forget".
"""
import base64
import io
import json
import os
import re
import secrets
import shutil
import time
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from PIL import Image, ImageChops, ImageFilter

KINDS = ("fish", "butterfly", "bird", "jellyfish", "monster", "rocket", "blank")
WORLDS = ("aquarium", "night", "jungle", "top")    # "top": over whatever is on the wall
SIZE = 128                      # side of a drawing
GLOW = 64                       # side of its blurred copy, which reaches GLOW_REACH times further
GLOW_REACH = 1.6
MAX_WALL = 32                   # guests' creatures alive at once
MAX_PENDING = 24
OWN_SHOWN = 7                   # the desk's creatures swim while fewer guests' than this are there
PHONE_WAIT, PHONE_ALIVE = 15.0, 3
ADDRESS_WAIT, ADDRESS_ALIVE, ADDRESS_PENDING = 3.0, 9, 6    # one address cannot pose as many phones
ATTEMPT_WAIT = 0.5              # between two pictures an address makes the desk open
TRICK_WAIT = 1.5
MAX_PICTURE = 96 * 1024         # characters of the data URL: a 128 x 128 PNG fits with room to spare
MAX_PEOPLE = 400                # phones and addresses remembered for the limits
_PHONE = re.compile(r"[a-z0-9]{8,32}")
_PREFIX = "data:image/png;base64,"
_KEPT = re.compile(r"[0-9]{2}\.png")
OWN_DIR = Path(__file__).resolve().parent / "assets" / "creatures"


class Refused(Exception):
    def __init__(self, status, message, code, retry=None):
        super().__init__(message)
        self.status, self.code, self.retry = status, code, retry


def _bad(message, code="bad"):
    return Refused(400, message, code)


def read_picture(raw):
    """PNG bytes of at most 128 x 128 -> (premultiplied RGBA, its blurred copy, a clean PNG). The desk trusts neither
    the size, the format nor anything else in the file: it is opened, checked and written again."""
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise _bad("The picture must be a PNG.")
    try:
        image = Image.open(io.BytesIO(raw), formats=("PNG",))
        if not (8 <= image.width <= SIZE and 8 <= image.height <= SIZE):     # from the header, before decoding
            raise _bad("The picture must be at most %d x %d." % (SIZE, SIZE))
        image = image.convert("RGBA")
    except Refused:
        raise
    except Exception:
        raise _bad("The picture cannot be read.")
    whole = Image.new("RGBA", (SIZE, SIZE))
    whole.paste(image, ((SIZE - image.width) // 2, (SIZE - image.height) // 2))
    alpha = whole.getchannel("A")
    if sum(alpha.histogram()[128:]) < 200:
        raise _bad("The drawing is empty.", "empty")
    clean = io.BytesIO()
    whole.save(clean, "PNG")
    flat = ImageChops.multiply(whole, Image.merge("RGBA", (alpha, alpha, alpha, Image.new("L", whole.size, 255))))
    small = Image.new("RGBA", (GLOW, GLOW))
    side = round(GLOW / GLOW_REACH)
    small.paste(flat.resize((side, side), Image.BILINEAR), ((GLOW - side) // 2,) * 2)
    return flat.tobytes(), small.filter(ImageFilter.GaussianBlur(4.5)).tobytes(), clean.getvalue()


def read_data_url(url):
    if not isinstance(url, str) or len(url) > MAX_PICTURE or not url.startswith(_PREFIX):
        raise _bad("The picture must be a small PNG.")
    try:
        raw = base64.b64decode(url[len(_PREFIX):], validate=True)
    except ValueError:
        raise _bad("The picture cannot be read.")
    return read_picture(raw)


class Drawing:
    def __init__(self, ident, kind, picture, owner="", address="", guest=True):
        self.id, self.kind, self.owner, self.address, self.guest = ident, kind, owner, address, guest
        self.pixels, self.glow, self.png = picture
        self.tricks = 0             # how often it was asked to jump
        self.trick_at = -1e9
        self.fresh = False          # it has just arrived: the wall gives it an entrance


class Tank:
    def __init__(self, data=None, clock=time.monotonic, own_dir=OWN_DIR, url=lambda: None):
        self._lock = Lock()
        self._opening = Lock()                  # one picture is decoded at a time
        self._clock = clock
        self._folder = None if data is None else Path(data) / "creatures"
        self._own_dir = own_dir
        self._own = None                        # read when first needed
        self.url = url                          # () -> the address guests open, or None
        self.on = False
        self.world = WORLDS[0]
        self.auto = False                       # "Show drawings at once"
        self.wall = OrderedDict()               # id -> Drawing, oldest first
        self.pending = OrderedDict()
        self._cleared = None                    # what "Clear the wall" took away, for one "restore"
        self._rejected = OrderedDict()          # ids, so that a phone can be told
        self._phones = OrderedDict()            # owner -> time of the last accepted drawing
        self._addresses = OrderedDict()         # address -> [last accepted, last attempt]
        self.last_drawing = -1e9                # when a guest's creature last reached the wall
        self._load_kept()

    # ----- what the wall shows -----
    def own(self):
        if self._own is None:
            found = []
            for path in sorted(Path(self._own_dir).glob("*.png")):
                kind = path.stem.partition("-")[0]
                if kind in KINDS:
                    try:
                        found.append(Drawing("own-" + path.stem, kind, read_picture(path.read_bytes()), guest=False))
                    except (OSError, Refused) as error:
                        print("creatures: %s: %s" % (path.name, error), flush=True)
            # one of each kind first, so that the first seven are a mixed lot
            seen, mixed, rest = set(), [], []
            for drawing in found:
                (rest if drawing.kind in seen else mixed).append(drawing)
                seen.add(drawing.kind)
            self._own = mixed + rest
        return self._own

    def roster(self):
        """The creatures that should be on the wall now: ours while there is room, then the guests'."""
        own = self.own()
        with self._lock:
            guests = list(self.wall.values())
        return own[:max(0, OWN_SHOWN - len(guests))] + guests

    # ----- phones -----
    @staticmethod
    def _remember(table, key, value):
        table[key] = value
        table.move_to_end(key)
        while len(table) > MAX_PEOPLE:
            table.popitem(last=False)

    def _ident(self):
        return secrets.token_hex(6)

    def _owner(self, address, payload):
        phone = payload.get("phone") if isinstance(payload, dict) else None
        if not isinstance(phone, str) or not _PHONE.fullmatch(phone):
            raise _bad("Reload the page.", "phone")
        return address + "/" + phone

    def submit(self, address, payload):
        """A drawing from a phone: {"phone", "kind", "image"} -> {"id", "state": "wall" | "waiting", "on"}."""
        owner = self._owner(address, payload)
        kind = payload.get("kind")
        if kind not in KINDS:
            raise _bad("Choose a body first.", "kind")
        now = self._clock()
        with self._lock:
            accepted, attempt = self._addresses.get(address, (-1e9, -1e9))
            self._check_limits(owner, address, now, accepted)
            if now - attempt < ATTEMPT_WAIT:
                raise Refused(429, "Wait a moment and send it again.", "wait", 1)
            self._remember(self._addresses, address, [accepted, now])
        with self._opening:
            picture = read_data_url(payload.get("image"))
        with self._lock:
            self._check_limits(owner, address, now, self._addresses.get(address, (-1e9, now))[0])
            drawing = Drawing(self._ident(), kind, picture, owner, address)
            self._remember(self._phones, owner, now)
            self._remember(self._addresses, address, [now, now])
            if self.auto:
                self._admit(drawing)
            else:
                self.pending[drawing.id] = drawing
            return {"id": drawing.id, "state": "wall" if self.auto else "waiting", "on": self.on}

    def _check_limits(self, owner, address, now, accepted):
        wait = max(PHONE_WAIT - (now - self._phones.get(owner, -1e9)), ADDRESS_WAIT - (now - accepted))
        if wait > 0:
            retry = int(wait) + 1
            raise Refused(429, "Wait %d s before the next drawing." % retry, "wait", retry)
        mine = sum(d.owner == owner for d in self.pending.values())
        near = sum(d.address == address for d in self.pending.values())
        if mine >= PHONE_ALIVE or near >= ADDRESS_PENDING:
            raise Refused(429, "Your drawings are still waiting for the OK.", "queue", 20)
        if len(self.pending) >= MAX_PENDING:
            raise Refused(429, "Many drawings are waiting. Try again in a minute.", "full", 30)

    def _admit(self, drawing):
        """To the wall. The oldest of the same phone, of the same address, or of all, leaves when there is no room."""
        for field, most in (("owner", PHONE_ALIVE), ("address", ADDRESS_ALIVE)):
            key = getattr(drawing, field)
            same = [ident for ident, other in self.wall.items() if key and getattr(other, field) == key]
            for ident in same[:max(0, len(same) - most + 1)]:
                del self.wall[ident]
        while len(self.wall) >= MAX_WALL:
            self.wall.popitem(last=False)
        drawing.fresh = True
        self.wall[drawing.id] = drawing
        self.last_drawing = self._clock()

    def trick(self, address, payload):
        owner = self._owner(address, payload)
        with self._lock:
            drawing = self.wall.get(payload.get("id"))
            if drawing is None or drawing.owner != owner:
                raise Refused(404, "That creature has left the wall.", "gone")
            now = self._clock()
            if now - drawing.trick_at < TRICK_WAIT:
                raise Refused(429, "Wait a moment.", "wait", 1)
            drawing.trick_at = now
            drawing.tricks += 1
            return {"state": "wall", "on": self.on}

    def status(self, address, phone, ident):
        """What a phone asks every few seconds. It only learns about its own drawing."""
        with self._lock:
            state = None
            if isinstance(phone, str) and isinstance(ident, str):
                owner = address + "/" + phone
                for name, table in (("wall", self.wall), ("waiting", self.pending)):
                    if ident in table and table[ident].owner == owner:
                        state = name
                state = state or ("no" if ident in self._rejected else "gone")
            return {"state": state, "on": self.on, "auto": self.auto}

    # ----- the operator -----
    def command(self, cmd):
        if not isinstance(cmd, dict):
            raise ValueError("cmd must be a dict")
        action = cmd.get("action")
        if action == "keep":
            self._keep()
        elif action == "forget":
            self._forget()
        else:
            with self._lock:
                self._command(action, cmd)
        return self.summary()

    def _command(self, action, cmd):
        if action == "start":
            world = cmd.get("world", self.world)
            if world not in WORLDS:
                raise ValueError("world must be one of: %s" % ", ".join(WORLDS))
            self.world, self.on = world, True
        elif action == "stop":
            self.on = False
        elif action == "auto":
            if type(cmd.get("on")) is not bool:
                raise ValueError("on must be true or false")
            self.auto = cmd["on"]
            if self.auto:
                while self.pending:
                    self._admit(self.pending.popitem(last=False)[1])
        elif action in ("approve", "reject"):
            drawing = self.pending.pop(cmd.get("id"), None)
            if drawing is None:
                raise ValueError("That drawing is not waiting any more.")
            if action == "approve":
                self._admit(drawing)
            else:
                self._remember(self._rejected, drawing.id, True)
        elif action == "clear":
            if self.wall or self.pending:
                self._cleared = OrderedDict(self.wall), OrderedDict(self.pending)
                self.wall.clear()
                self.pending.clear()
        elif action == "restore":
            if self._cleared is None:
                raise ValueError("There is nothing to bring back.")
            (wall, pending), self._cleared = self._cleared, None
            self.wall = OrderedDict(list(wall.items()) + list(self.wall.items()))
            while len(self.wall) > MAX_WALL:
                self.wall.popitem(last=False)
            self.pending.update(pending)
        else:
            raise ValueError("unknown creatures action")

    def launched(self):
        """The operator put a scene or a look on the wall: a world, which would hide it, gives way. Creatures that
        walk over the picture stay."""
        with self._lock:
            if self.world != "top":
                self.on = False

    def summary(self):
        with self._lock:
            return {"on": self.on, "world": self.world, "auto": self.auto,
                    "waiting": [{"id": d.id, "kind": d.kind} for d in self.pending.values()],
                    "wall": len(self.wall), "kept": self._kept_count(), "canRestore": self._cleared is not None,
                    "url": self.url()}

    def picture(self, ident):
        with self._lock:
            drawing = self.pending.get(ident) or self.wall.get(ident)
            return None if drawing is None else drawing.png

    # ----- "Keep these drawings" -----
    def _kept_count(self):
        if self._folder is None or not self._folder.is_dir():
            return 0
        return sum(bool(_KEPT.fullmatch(path.name)) for path in self._folder.iterdir())

    def _keep(self):
        if self._folder is None:
            raise ValueError("This desk has no folder to keep drawings in.")
        with self._lock:
            drawings = list(self.wall.values())
        if not drawings:
            raise ValueError("There are no drawings on the wall.")
        temp = self._folder.with_name("creatures.new")
        shutil.rmtree(temp, ignore_errors=True)
        temp.mkdir(parents=True)
        index = []
        for n, drawing in enumerate(drawings):      # only the picture and its body: nothing about who drew it
            name = "%02d.png" % n
            (temp / name).write_bytes(drawing.png)
            index.append({"file": name, "kind": drawing.kind})
        (temp / "kept.json").write_text(json.dumps(index), encoding="utf-8")
        shutil.rmtree(self._folder, ignore_errors=True)
        os.replace(temp, self._folder)

    def _forget(self):
        if self._folder is not None:
            shutil.rmtree(self._folder, ignore_errors=True)

    def _load_kept(self):
        if self._folder is None:
            return
        try:
            index = json.loads((self._folder / "kept.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for row in index[:MAX_WALL] if isinstance(index, list) else ():
            try:
                if row["kind"] not in KINDS or not _KEPT.fullmatch(row["file"]):
                    continue
                drawing = Drawing(self._ident(), row["kind"], read_picture((self._folder / row["file"]).read_bytes()))
            except (OSError, Refused, KeyError, TypeError):
                continue
            self.wall[drawing.id] = drawing
