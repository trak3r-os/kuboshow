"""The text and the logo that lie on top of the picture: what a show and a scene keep, and the edits of the desk.

    doc["overlay"] = {"text": {...}, "logo": {...}}      both optional; the whole key is absent until one is used

A scene keeps the slots the show had when it was saved. Launching it puts them back: a slot it shows replaces the
current one, a slot it hides only hides, and a slot it never knew about is left alone.

Nothing here mutates a stored dictionary: every change builds a new one, so the renderer may read the current one
without a copy. Pillow and GL live in overlay_raster.py and overlay_gl.py."""
import math
import re

from history import document_edit

SLOTS = ("text", "logo")
LOOKS = ("bold", "bar", "poster", "elegant", "neon", "pixel")
MAX_TEXT = 200
DEFAULTS = {
    "text": {"text": "", "look": "bold", "color": "#ffffff", "size": 0.08, "x": 0.5, "y": 0.82, "shown": False,
             "scroll": False, "speed": 0.15},
    "logo": {"image": "", "size": 0.18, "x": 1.0, "y": 0.0, "shown": False},
}
RANGES = {"text": {"size": (0.03, 0.25), "x": (0.0, 1.0), "y": (0.0, 1.0), "speed": (0.03, 0.6)},
          "logo": {"size": (0.05, 0.8), "x": (0.0, 1.0), "y": (0.0, 1.0)}}
_COLOR = re.compile(r"#[0-9a-f]{6}")
_IMAGE = re.compile(r"[A-Za-z0-9_-]{0,80}")


def clean_text(value):
    if not isinstance(value, str):
        raise ValueError("The text must be text.")
    value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    value = "".join(ch for ch in value if ch == "\n" or ch.isprintable())
    if len(value) > MAX_TEXT:
        raise ValueError("The text cannot exceed %d characters." % MAX_TEXT)
    return value


def validate_slot(slot, raw):
    """The canonical form of one slot: every field, checked."""
    if not isinstance(raw, dict) or not set(raw) <= set(DEFAULTS[slot]):
        raise ValueError("Invalid %s settings." % slot)
    out = dict(DEFAULTS[slot], **raw)
    for key, (low, high) in RANGES[slot].items():
        value = out[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("The %s %s must be a number." % (slot, key))
        out[key] = round(float(min(high, max(low, value))), 4)
    for key in ("shown", "scroll"):
        if key in out and not isinstance(out[key], bool):
            raise ValueError("The %s %s must be true or false." % (slot, key))
    if slot == "text":
        out["text"] = clean_text(out["text"])
        if out["look"] not in LOOKS:
            raise ValueError("Unknown text look.")
        if not isinstance(out["color"], str) or not _COLOR.fullmatch(out["color"].lower()):
            raise ValueError("The text colour must be #rrggbb.")
        out["color"] = out["color"].lower()
    elif not isinstance(out["image"], str) or not _IMAGE.fullmatch(out["image"]):
        raise ValueError("Unknown picture for the logo.")
    return out


def validate_overlay(raw):
    if not isinstance(raw, dict) or not set(raw) <= set(SLOTS):
        raise ValueError("Invalid overlay.")
    return {slot: validate_slot(slot, raw[slot]) for slot in SLOTS if slot in raw}


def edited(current, command, keep_empty):
    """The overlay after `command` {"text": patch or None, "logo": ...}. None removes a slot; `keep_empty` leaves it
    there empty instead, so that scenes saved from now on take it off the wall."""
    if not isinstance(command, dict) or not command or not set(command) <= set(SLOTS):
        raise ValueError("Say what to change: the text or the logo.")
    out = dict(current or {})
    for slot, patch in command.items():
        if patch is None:
            out.pop(slot, None)
            if keep_empty and current and slot in current:
                out[slot] = dict(DEFAULTS[slot])
            continue
        if not isinstance(patch, dict):
            raise ValueError("Invalid %s settings." % slot)
        out[slot] = validate_slot(slot, dict(out.get(slot) or DEFAULTS[slot], **patch))
    return out


def scene_applied(current, saved):
    """The overlay after launching a scene that kept `saved`."""
    out = dict(current or {})
    for slot, kept in saved.items():
        if not kept["shown"] and slot in out:       # a scene that hides does not undo what was typed since
            out[slot] = dict(out[slot], shown=False)
        else:
            out[slot] = dict(kept)
    return out


def _group(_, command):
    """A drag or a run of keystrokes is one step of Undo; showing and hiding are steps of their own."""
    if not isinstance(command, dict):
        return None
    changes = tuple((slot, tuple(sorted(patch))) for slot, patch in sorted(command.items())
                    if isinstance(patch, dict) and "shown" not in patch)
    return ("overlay",) + changes if changes else None


class ShowOverlay:
    """The part of the Store that holds the overlay."""

    _overlay_boxes = None
    _overlay_moved = None       # (the document's overlay, what a scene launch put in its place), or None

    @document_edit(group=_group)
    def overlay(self, command):
        with self._lock:
            new = edited(self._doc.get("overlay"), command,
                         keep_empty=any("overlay" in scene for scene in self._doc["scenes"]))
            if new or any("overlay" in scene for scene in self._doc["scenes"]):
                self._doc["overlay"] = new
            else:
                self._doc.pop("overlay", None)
            return self._state()

    def set_overlay_boxes(self, boxes):
        """Where the renderer has put each one, {slot: [x, y, width, height]} of the picture, for the desk."""
        with self._lock:
            self._overlay_boxes = boxes

    def _overlay_scene(self, scene):
        """The text and logo of a launched scene. Not an edit, like the values in _launch_base()."""
        if "overlay" not in scene:
            return
        old = self._doc.get("overlay")
        new = scene_applied(old, scene["overlay"])
        if new != old:
            moved = self._overlay_moved
            before = moved[0] if moved and moved[1] == old else old
            self._overlay_moved = None if before == new else (before, new)
        self._doc["overlay"] = new

    def _overlay_before(self):
        """(the overlay without what only launching scenes changed,), or None when nothing did."""
        moved = self._overlay_moved
        return (moved[0],) if moved and moved[1] == self._doc.get("overlay") else None
