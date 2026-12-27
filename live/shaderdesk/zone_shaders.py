"""Render a catalogue shader per projection zone into its own texture.

A zone in "shader" mode shows a shader of its own instead of a region of the current scene. The shader is
rendered at the pixel size of the zone's bounding box, so its ``iResolution`` is the zone's and nothing is
stretched. Each distinct (shader, size) gets one Decks instance (a full render pass), so the number of
renders is capped.
"""

from decks import Decks
from projection_zones import MAX_SHADER_ZONES, zone_geometry

_STEP = 8       # zone sizes are rounded up to this many pixels so a small drag keeps the same render
_MIN_SIDE = 16


def act_shader_key(act):
    return act["media"], act["start"], act["offset"], act["speed"]


def zone_shader_key(zone, width, height):
    """(shader, pixel width, pixel height) of the frame a shader zone needs on a width x height output.
    A shader that follows the contours sees something else in every zone, so its key ends with the zone's slot."""
    left, top, right, bottom = zone_geometry(zone)[0]
    size = []
    for span, full in ((right - left, width), (bottom - top, height)):
        pixels = -(-round(span * full, 3) // _STEP) * _STEP
        size.append(int(min(full, max(_MIN_SIDE, pixels))))
    return (zone["shader"], *size, zone["_slot"]) if "_slot" in zone else (zone["shader"], *size)


def shader_names(outputs, width, height):
    """Distinct render keys used by enabled shader zones, in first-use order (capped).

    A zone key is that of zone_shader_key at the output's size; an act key is the 4-tuple of act_shader_key.
    """
    names = []
    transition_names = []
    for output in outputs or ():
        if not output.get("enabled", True):
            continue
        for zone in output.get("zones") or ():
            if not zone.get("enabled", True) or zone.get("mode") == "mask":
                continue
            act = zone.get("_act")
            if act:
                for frame in (act, act.get("_previous")):
                    if frame and frame["content"] == "shader":
                        key = act_shader_key(frame)
                        (transition_names if "_previous" in act else names).append(key)
            if zone.get("mode") == "shader" and zone.get("shader"):
                names.append(zone_shader_key(zone, width, height))
    return list(dict.fromkeys(transition_names + names))[:MAX_SHADER_ZONES]


class ZoneShaders:
    def __init__(self, gl, make_decks=Decks):
        self._gl = gl
        self._make = make_decks
        self._decks = {}
        self._size = None

    def render(self, names, params, width, height, msaa, tiempo, ahora, frame, vao, contours=None):
        """Draw each shader and return {name: texture id}. Unused instances are released."""
        size = (width, height, msaa)
        if size != self._size:
            self.release()
            self._size = size
        for name in self._decks.keys() - set(names):
            self._decks.pop(name).liberar()
        base = {key: value for key, value in params.items() if not key.startswith("_")}
        base.update(deckA="neon", deckB="object", mix=0.0, blend="normal")
        if "_touch" in params:      # every zone's shader sees the fingers where they are on the output picture
            base["_touch"] = params["_touch"]
        textures = {}
        for key in names:
            size = (width, height)
            local, wall_clock, shader_frame = tiempo, ahora, frame
            seen = params.get("_contours")
            if len(key) == 3:
                name, *size = key
            elif isinstance(key[3], tuple):
                name, *size, slot = key
                seen = (contours or {}).get(slot)
            else:
                name, start, offset, speed = key
                local = wall_clock = max(0, params.get("_projection_time", 0) - start) * speed + offset
                shader_frame = int(local * 25)
            deck = self._decks.get(key)
            if deck is None:
                deck = self._decks[key] = self._make(self._gl, *size, msaa=msaa)
            textures[key] = deck.renderizar(dict(base, shader=name, _contours=seen), local, wall_clock, shader_frame, vao).tex_a
        return textures

    def decks(self):
        return list(self._decks.values())

    def release(self):
        for deck in self._decks.values():
            deck.liberar()
        self._decks.clear()
