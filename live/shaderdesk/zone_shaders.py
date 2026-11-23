"""Render a catalogue shader per projection zone into its own texture.

A zone in "shader" mode shows a shader of its own instead of a region of the current scene. Each distinct
shader gets one Decks instance (a full render pass), so the number of distinct shaders is capped.
"""

from decks import Decks
from projection_zones import MAX_SHADER_ZONES


def act_shader_key(act):
    return act["media"], act["start"], act["offset"], act["speed"]


def shader_names(outputs):
    """Distinct shader names used by enabled shader zones, in first-use order (capped)."""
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
            name = zone.get("shader")
            if zone.get("mode") == "shader" and name:
                names.append(name)
    return list(dict.fromkeys(transition_names + names))[:MAX_SHADER_ZONES]


class ZoneShaders:
    def __init__(self, gl, make_decks=Decks):
        self._gl = gl
        self._make = make_decks
        self._decks = {}
        self._size = None

    def render(self, names, params, width, height, msaa, tiempo, ahora, frame, vao):
        """Draw each shader and return {name: texture id}. Unused instances are released."""
        size = (width, height, msaa)
        if size != self._size:
            self.release()
            self._size = size
        for name in self._decks.keys() - set(names):
            self._decks.pop(name).liberar()
        base = {key: value for key, value in params.items() if not key.startswith("_")}
        base.update(deckA="neon", deckB="object", mix=0.0, blend="normal")
        textures = {}
        for key in names:
            name, local, wall_clock, shader_frame = key, tiempo, ahora, frame
            if isinstance(key, tuple):
                name, start, offset, speed = key
                local = wall_clock = max(0, params.get("_projection_time", 0) - start) * speed + offset
                shader_frame = int(local * 25)
            deck = self._decks.get(key)
            if deck is None:
                deck = self._decks[key] = self._make(self._gl, width, height, msaa=msaa)
            textures[key] = deck.renderizar(dict(base, shader=name), local, wall_clock, shader_frame, vao).tex_a
        return textures

    def release(self):
        for deck in self._decks.values():
            deck.liberar()
        self._decks.clear()
