"""Touch the wall: fingers on phones drive the shaders (POST /api/touch, the page at /touch).

Live state only: nothing here belongs to the show, to undo or to recovery. Positions are fractions of the output
picture, x to the right and y downwards, like the pad that sends them. The renderer takes one TouchFrame per frame;
each shader pass turns it into the pixels of its own resolution (bottom-left origin):

  * `uniform vec4 iMouse` with Shadertoy's meaning, from the finger that has been down longest: xy where it is (or was
    last), z = +/- the x where the press began (positive while down), w = +/- its y (positive on the first frame only).
  * `uniform vec4 iTouch[8]`: x, y, pressure 0..1 (rises and falls smoothly) and the hue of that phone.
  * `uniform vec2 iTouchFrom[8]`: where each finger was on the previous frame, to draw unbroken strokes.

A shader declares the ones it reads. Until somebody touches, nothing is uploaded and every uniform stays 0.
"""
import math
import re
import threading
import time
from pathlib import Path

import catalog

MAX_FINGERS = 8
RELEASE_AFTER = 1.0         # s without news from a finger that is down
MIN_PRESS = 0.12            # s a tap lasts at least, so that no frame misses it
RISE, FALL = 0.10, 0.35     # s of the pressure from 0 to 1 and back
_SPAN = 0.03, 0.12          # s: limits of the time one message's movement is spread over
_WHO = re.compile(r"[A-Za-z0-9_-]{0,32}")
_COMMENTS = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
_USES = re.compile(r"\b(iMouse|iTouch)\b")
_HERE = Path(__file__).resolve().parent


class TouchFrame:
    """What the fingers are at one moment. Never changed after it is made: several passes read it.

    mouse: None before the first press, else (x, y, press_x, press_y, down, first_frame).
    fingers: MAX_FINGERS tuples (x, y, from_x, from_y, pressure, hue).
    wipe: how many times "Clear" has been pressed; a shader that keeps a drawing empties it when it changes."""

    __slots__ = ("mouse", "fingers", "wipe")

    def __init__(self, mouse=None, fingers=((0.0,) * 6,) * MAX_FINGERS, wipe=0):
        self.mouse, self.fingers, self.wipe = mouse, fingers, wipe

    def through(self, margins, region):
        """The same fingers on the canvas the decks draw, for an output with margins or a part of the canvas."""
        left, right, top, bottom = margins
        x0, y0, width, height = region
        if (left, right, top, bottom, x0, y0, width, height) == (0, 0, 0, 0, 0, 0, 1, 1):
            return self

        def point(x, y):
            u = min(1.0, max(0.0, (x - left) / max(1e-6, 1 - left - right)))
            v = min(1.0, max(0.0, (y - top) / max(1e-6, 1 - top - bottom)))
            return x0 + u * width, y0 + v * height
        mouse = self.mouse and (*point(*self.mouse[:2]), *point(*self.mouse[2:4]), *self.mouse[4:])
        fingers = tuple((*point(f[0], f[1]), *point(f[2], f[3]), f[4], f[5]) if f[4] else f for f in self.fingers)
        return TouchFrame(mouse, fingers, self.wipe)

    def mouse_pixels(self, width, height):
        if self.mouse is None:
            return 0.0, 0.0, 0.0, 0.0
        x, y, px, py, down, first = self.mouse
        x, y = _pixels(x, y, width, height)
        px, py = _pixels(px, py, width, height)
        return x, y, px if down else -px, py if first else -py

    def touch_pixels(self, width, height):
        """(32 numbers for iTouch, 16 for iTouchFrom)."""
        now, before = [], []
        for x, y, fx, fy, pressure, hue in self.fingers:
            if pressure:
                now += (*_pixels(x, y, width, height), pressure, hue)
                before += _pixels(fx, fy, width, height)
            else:
                now += (0.0, 0.0, 0.0, 0.0)
                before += (0.0, 0.0)
        return now, before


def _pixels(x, y, width, height):
    """Pixel centres, so that a press is never at 0 (the signs of iMouse need it)."""
    return min(width - .5, max(.5, x * width)), min(height - .5, max(.5, (1.0 - y) * height))


def upload(gl, loc, frame, width, height):
    """The touch uniforms of the program in use; `loc(name)` gives a location, -1 if the shader has none."""
    where = loc("iMouse")
    if where != -1:
        gl.glUniform4f(where, *frame.mouse_pixels(width, height))
    where = loc("iTouch[0]")
    if where == -1:
        return
    now, before = frame.touch_pixels(width, height)
    gl.glUniform4fv(where, MAX_FINGERS, now)
    where = loc("iTouchFrom[0]")
    if where != -1:
        gl.glUniform2fv(where, MAX_FINGERS, before)


class _Finger:
    def __init__(self, key, x, y, hue, now):
        self.key, self.hue = key, hue
        self.start = self.target = self.shown = (x, y)
        self.press = (x, y)
        self.pressed_at = self.moved_at = self.seen_at = now
        self.span = 0.0
        self.pressure = 0.0
        self.down = True
        self.fresh = True

    def at(self, now):
        """The position on the way from where it was to where the last message put it."""
        step = min(1.0, max(0.0, (now - self.moved_at) / self.span)) if self.span else 1.0
        return tuple(a + (b - a) * step for a, b in zip(self.start, self.target))

    def move(self, x, y, now):
        self.start = self.at(now)
        self.span = min(_SPAN[1], max(_SPAN[0], now - self.moved_at))
        self.target = (x, y)
        self.moved_at = now

    def holding(self, now):
        return self.down or now - self.pressed_at < MIN_PRESS


def _number(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("%s must be a number" % label)
    return min(1.0, max(0.0, float(value)))


def _message(payload):
    """(who, hue, [(id, x, y, down)], clear) of a request, or ValueError."""
    if not isinstance(payload, dict) or payload.keys() - {"who", "hue", "points", "clear"}:
        raise ValueError("expected who, hue, points or clear")
    who = payload.get("who", "")
    if not isinstance(who, str) or not _WHO.fullmatch(who):
        raise ValueError("who must be up to 32 letters or digits")
    clear = payload.get("clear", False)
    if type(clear) is not bool:
        raise ValueError("clear must be true or false")
    hue = _number(payload["hue"], "hue") if "hue" in payload else sum(map(ord, who)) * .61803 % 1.0
    points = payload.get("points", [])
    if not isinstance(points, list) or len(points) > MAX_FINGERS:
        raise ValueError("points must be a list of up to %d fingers" % MAX_FINGERS)
    rows = []
    for point in points:
        if not isinstance(point, dict) or point.keys() != {"id", "x", "y", "down"}:
            raise ValueError("a finger needs id, x, y and down")
        ident, down = point["id"], point["down"]
        if type(ident) is not int or not 0 <= ident < 1000 or type(down) is not bool:
            raise ValueError("id must be a number from 0 to 999 and down true or false")
        rows.append((ident, _number(point["x"], "x"), _number(point["y"], "y"), down))
    return who, hue, rows, clear


class TouchBoard:
    """The fingers of every phone: up to MAX_FINGERS at once. Safe to use from several threads."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._slots = [None] * MAX_FINGERS
        self._wipe = 0
        self._used = False          # until the first press or clear, the pictures are left alone
        self._mouse = None          # (x, y, press x, press y, down, first frame)
        self._mouse_key = None      # the finger iMouse follows
        self._framed = None

    def message(self, payload):
        who, hue, points, clear = _message(payload)
        with self._lock:
            now = self._clock()
            self._expire(now)
            if clear:
                self._slots = [None] * MAX_FINGERS
                self._mouse = self._mouse_key = None
                self._wipe += 1
                self._used = True
            for ident, x, y, down in points:
                self._point((who, ident), x, y, down, hue, now)
        return {"ok": True}

    def _point(self, key, x, y, down, hue, now):
        index = next((i for i, f in enumerate(self._slots) if f is not None and f.key == key), None)
        finger = None if index is None else self._slots[index]
        if finger is not None and finger.down:
            finger.seen_at, finger.hue = now, hue
            finger.move(x, y, now)
            finger.down = down
            return
        if not down:
            return
        if index is None:       # a free place, else the one that has faded the most
            free = [i for i, f in enumerate(self._slots) if f is None]
            faded = sorted((f.pressure, i) for i, f in enumerate(self._slots) if f is not None and not f.down)
            if not free and not faded:
                return          # eight fingers are down already
            index = free[0] if free else faded[0][1]
        self._slots[index] = _Finger(key, x, y, hue, now)
        self._used = True

    def _expire(self, now):
        for finger in self._slots:
            if finger is not None and finger.down and now - finger.seen_at > RELEASE_AFTER:
                finger.down = False

    def frame(self):
        """The next picture's TouchFrame, or None while nobody has ever touched. Call it once per frame."""
        with self._lock:
            if not self._used:
                return None
            now = self._clock()
            step = 1 / 30 if self._framed is None else min(.1, max(0.0, now - self._framed))
            self._framed = now
            self._expire(now)
            rows = []
            for index, finger in enumerate(self._slots):
                if finger is None:
                    rows.append((0.0,) * 6)
                    continue
                x, y = finger.at(now)
                before = (x, y) if finger.fresh else finger.shown
                finger.shown, finger.fresh = (x, y), False
                if finger.holding(now):
                    finger.pressure = min(1.0, finger.pressure + step / RISE)
                else:
                    finger.pressure = max(0.0, finger.pressure - step / FALL)
                    if not finger.pressure:
                        self._slots[index] = None
                rows.append((x, y, *before, finger.pressure, finger.hue) if finger.pressure else (0.0,) * 6)
            self._follow(now)
            return TouchFrame(self._mouse, tuple(rows), self._wipe)

    def _follow(self, now):
        """iMouse: the finger that has been down longest; after the last one lifts, where it was."""
        held = [f for f in self._slots if f is not None and f.holding(now)]
        if held:
            finger = min(held, key=lambda f: f.pressed_at)
            first = finger.key != self._mouse_key or self._mouse[2:4] != finger.press
            self._mouse_key = finger.key
            self._mouse = (*finger.shown, *finger.press, True, first)
        elif self._mouse is not None:
            last = next((f for f in self._slots if f is not None and f.key == self._mouse_key), None)
            self._mouse = (*(last.target if last else self._mouse[:2]), *self._mouse[2:4], False, False)
            self._mouse_key = None

    def quiet(self):
        """A frame with nothing touched, for pictures that must not show the fingers (None if never touched)."""
        with self._lock:
            return TouchFrame(wipe=self._wipe) if self._used else None


_answers = {}


def shader_answers(ident):
    """Whether this shader reads the mouse or the fingers."""
    key = str(ident), catalog.revision(str(ident))
    if key not in _answers:
        folders = [_HERE / "shaders", _HERE]
        if catalog.USER_ID_RE.fullmatch(key[0]) and catalog.user_dir() is not None:
            folders.insert(0, catalog.user_dir())
        source = ""
        for folder in folders:
            try:
                source = catalog.load_source(str(folder), key[0])
                break
            except (OSError, ValueError):
                pass
        _answers[key] = bool(_USES.search(_COMMENTS.sub(" ", source)))
    return _answers[key]
