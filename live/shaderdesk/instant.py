"""Instant looks, effect hits and the autopilot: what the Play page and the default Launchpad map launch.

Commands (`Store.play`, POST /api/play, and controller pads through the action {"type": "play", "command": ...}):
    {"action": "look", "id": LOOK}          crossfade to a look; the mapping (outputs and zones) is not touched
    {"action": "next"}                      the next look of the current mood
    {"action": "surprise"}                  a random look
    {"action": "hit", "id": HIT, "on": bool} an effect while it is held
    {"action": "autopilot", "on"?: bool, "mood"?: MOOD, "seconds"?: n}   without "on" it toggles
    {"action": "music", "on"?: bool}        let the sound move the look; without "on" it toggles
    {"action": "tap"}                       tap tempo
    {"action": "back"}                      leave the looks: the show that was on screen before the first one
    {"action": "startup", "mode": STARTUP}  what the desk does when it is switched on
Status (`state["play"]`): {"look": id|None, "mood": id|None, "hits": [ids held], "music": bool,
                           "beat": "audio"|"tap"|None, "canGoBack": bool, "startup": STARTUP,
                           "autopilot": {"on": bool, "mood": id|"all", "seconds": n, "remaining": n|None}}

A look lives on top of the show, as live values: it never edits the document, so saving the project or going back
to it loses nothing. This module is the catalogue and the rules; show_instant.py applies them to the Store.
"""
import random
from collections import deque

# id, label, pad colour (launchpad.COLORS)
MOODS = (
    ("party", "Party", "pink"),
    ("chill", "Chill", "cyan"),
    ("cosmos", "Cosmos", "violet"),
    ("retro", "Retro", "orange"),
    ("organic", "Organic", "green"),
)
MOOD_IDS = tuple(mood[0] for mood in MOODS)
LOOKS_PER_MOOD = 8
# Looks that draw around the outlines of the zones: only the web offers them, and only when the show has zones.
WALLS = ("walls", "Your walls", "yellow")

# Looks that answer to fingers on the /touch page: that page offers them, Play has no tab for them.
TOUCH = ("touch", "Touch", "cyan")

# Looks made of the picture of the camera: only the web offers them, and only when the desk has one.
CAMERA = ("camera", "Camera", "white")
EXTRA_MOODS = (WALLS, CAMERA)

# id, label, pad colour: eight, one per pad of a row
HITS = (
    ("flash", "Flash", "white"),
    ("strobe", "Strobe", "yellow"),
    ("glitch", "Glitch", "red"),
    ("kaleido", "Kaleido", "violet"),
    ("swirl", "Swirl", "blue"),
    ("trails", "Trails", "cyan"),
    ("pixels", "Pixels", "green"),
    ("thermal", "Heat", "orange"),
)
HIT_IDS = tuple(hit[0] for hit in HITS)
# What each hit adds to the picture at full strength (names of model.PARAMS). Three flashes per second can trigger
# photosensitive seizures: the strobe effect stays below that by itself, and FLASH_GAP keeps a fast finger below it.
FLASH_GAP = 0.4
HIT_VALUES = {
    "flash": {"flash": 1.0},
    "strobe": {"strobe": 1.0},
    "glitch": {"glitch": 1.0, "aberration": 1.0},
    "kaleido": {"kaleidoscope": 1.0},
    "swirl": {"swirl": 1.0},
    "trails": {"feedback": 1.0},
    "pixels": {"pixelate": 0.5},
    "thermal": {"thermal": 1.0},
}
ACTIONS = ("look", "next", "surprise", "hit", "autopilot", "music", "tap", "back", "startup")
STARTUP = ("resume", "autopilot")

# name, shader, values that differ from the neutral look. LOOKS_PER_MOOD per mood: all of them hold 30 fps on a Pi 4
# but the last three groups, which are new or measured off screen only.
_CATALOGUE = {
    "party": (
        ("Disco tunnel", "disco_lights_tunnel", {}),
        ("Kaleido spin", "kaleidoscope_rotate_warp", {}),
        ("Neon grid", "plasma_grid_deinterlace", {}),
        ("Vortex", "distorted_angular_effect", {}),
        ("Speed lines", "gold_noise_rain_gradatio", {}),
        ("Acid swirl", "wave_effect_polar_colors", {}),
        ("Confetti tunnel", "hexagonal_world_fractal", {}),
        ("Neon rings", "infinite_arc_smooth_tran", {}),
    ),
    "chill": (
        ("Ink aurora", "aurora_de_tinta", {}),
        ("Marble", "turbulent_marble_swirl", {}),
        ("Light ribbons", "colorful_line_sine_time", {}),
        ("Deep water", "bump_light", {}),
        ("Soft plasma", "plasma_clasico", {}),
        ("Silk", "watercolor_sine_rotate", {}),
        ("Mercury", "marea_de_mercurio", {}),
        ("Moonlight", "moonlit_water", {}),
    ),
    "cosmos": (
        ("Hyperspace", "starfield_warp", {}),
        ("Plasma globe", "neon_plasma_orb", {}),
        ("Wormhole", "tunnel_rings", {}),
        ("Black hole", "liquid_tunnel_hello_worl", {}),
        ("Star tunnel", "dot_tunnel", {}),
        ("Portal", "colorful_tunnel_time", {}),
        ("Reef nebula", "arrecife_fotonico", {}),
        ("Orbits", "moire_circulos", {}),
    ),
    "retro": (
        ("Synthwave", "paisaje_synthwave", {}),
        ("Digital rain", "lluvia_digital", {"hue": 0.0}),
        ("Boing ball", "amiga_boing_ball", {}),
        ("Twister", "twister", {}),
        ("Neon cube", "cubo_wireframe_3d", {}),
        ("Copper bars", "copper_bars", {}),
        ("Rainbow ribbon", "kefrens_bars", {}),
        ("Plasma '92", "plasma_cycle", {}),
    ),
    "organic": (
        ("Fire", "fuego_procedural", {}),
        ("Contour lines", "flow_ribbons", {}),
        ("Magnetic", "magnetic_etching", {}),
        ("Golden threads", "barras_cobre_onduladas", {}),
        ("Mandala", "palette_kaleido_lace", {}),
        ("Living cells", "turing_color_cells", {}),
        ("Dragon scales", "escamas_de_cobre", {}),
        ("Lotus", "two_color_caleidoscope", {}),
    ),
    "walls": (
        ("Walls on fire", "facade_fire", {}),
        ("Neon echo", "facade_echo", {}),
        ("Circuit", "facade_circuit", {}),
        ("Ripples", "facade_ripples", {}),
        ("Cracks", "facade_cracks", {}),
        ("Rain", "facade_rain", {}),
        ("Topography", "facade_topography", {}),
        ("Bricks", "facade_bricks", {}),
    ),
    "touch": (
        ("Light Paint", "light_paint", {}),
        ("Splash", "splash", {}),
        ("Sparkler", "sparkler", {}),
        ("Ripple rings", "concentric_wobble_mouse", {}),
        ("Whirls", "swirly_radial_mobius", {}),
        ("Spiral", "wacky_spiral_hsb_distanc", {}),
    ),
    "camera": (                                     # the first eight have a key on the keyboard
        ("Hologram", "cam_hologram", {}),
        ("On fire", "cam_fire", {}),
        ("Dance crew", "cam_clones", {}),
        ("Neon tubes", "cam_neon", {}),
        ("Comic", "cam_comic", {}),
        ("Rainbow echo", "cam_echo", {}),
        ("Word rain", "cam_letters", {}),
        ("Giant", "cam_giant", {}),
        ("Aura", "cam_aura", {}),
        ("Pop art", "cam_popart", {}),
        ("Body paint", "cam_paint", {}),
        ("Glitter", "cam_sparks", {}),
        ("Snowfall", "cam_snow", {}),
        ("Mirror water", "cam_water", {}),
        ("Fun mirrors", "cam_funhouse", {}),
        ("Kaleidoscope", "cam_kaleidoscope", {}),
        ("Coloured shadows", "cam_shadow", {}),
        ("Sunset figure", "cam_silhouette", {}),
        ("Amiga demo", "cam_amiga", {}),
        ("8 bit", "cam_8bit", {}),
        ("Heat camera", "cam_thermal", {}),
        ("Wall of TVs", "cam_tvwall", {}),
        ("In the windows", "cam_windows", {}),
        ("Touch the house", "cam_touch_house", {}),
    ),
}
LOOKS = tuple({"id": "%s_%d" % (mood, n), "name": name, "mood": mood, "shader": shader, "base": base}
              for mood, rows in _CATALOGUE.items() for n, (name, shader, base) in enumerate(rows, 1))
LOOK_IDS = tuple(look["id"] for look in LOOKS)
_BY_ID = {look["id"]: look for look in LOOKS}

SECONDS = (5, 600)          # how often the autopilot may change the look
HIT_TAIL = 0.35             # s a hit takes to fade after its release
HIT_MAX = 15.0              # s: the release of a phone that went away, or of an unplugged pad, never arrives
AUTO_TRANSITIONS = ("crossfade", "dissolve", "iris", "wipe-right", "wipe-up", "glitch", "crossfade")


def touches(ident):
    """Whether a look is one of those for the /touch page."""
    return ident in _BY_ID and _BY_ID[ident]["mood"] == TOUCH[0]


def uses_camera(ident):
    return ident in _BY_ID and _BY_ID[ident]["mood"] == CAMERA[0]


def shader(ident):
    return _BY_ID[ident]["shader"]


def catalogue():
    """What the web page needs to draw its buttons (static: it is not part of the state)."""
    return {
        "moods": [{"id": ident, "label": label, "color": color} for ident, label, color in MOODS + EXTRA_MOODS],
        "looks": [{key: look[key] for key in ("id", "name", "mood", "shader")} for look in LOOKS],
        "hits": [{"id": ident, "label": label, "color": color} for ident, label, color in HITS],
        "seconds": list(SECONDS),
    }


def _switch(cmd, current):
    on = cmd.get("on", not current)
    if type(on) is not bool:
        raise ValueError("on must be true or false")
    return on


class InstantPlayer:
    """Which look is on, which hits are held and when the autopilot moves on. The Store protects access."""

    def __init__(self, clock, rng=None):
        self._clock = clock
        self._rng = rng or random.Random()
        self.music = True
        self._flashed = -FLASH_GAP
        self.startup = "resume"
        self._auto = {"on": False, "mood": "all", "seconds": 30}
        self.leave()

    def leave(self):
        """Something else took over the picture: a scene, a project, a shader picked by hand."""
        self.look = None
        self.before = None          # what `back` returns to
        self._hits = {}             # id: [pressed at, released at or None]
        self._recent = deque(maxlen=12)
        self._since = self._clock()
        self._auto["on"] = False

    # ----- looks -----
    def pick(self, ident):
        if not isinstance(ident, str) or ident not in _BY_ID:
            raise ValueError("unknown look")
        self.look = ident
        self._recent.append(ident)
        self._since = self._clock()
        return _BY_ID[ident]

    @property
    def mood(self):
        return _BY_ID[self.look]["mood"] if self.look else None

    def following(self):
        """The look after the current one, inside its mood (inside the first mood when none is on)."""
        ids = [look["id"] for look in LOOKS if look["mood"] == (self.mood or MOOD_IDS[0])]
        return ids[(ids.index(self.look) + 1) % len(ids)] if self.look else ids[0]

    def random_look(self, mood="all"):
        """Not the current one, and none of the last ones while there is something else to show."""
        ids = [look["id"] for look in LOOKS if look["mood"] == mood or (mood == "all" and look["mood"] in MOOD_IDS)]
        rested = [ident for ident in ids if ident not in self._recent]
        return self._rng.choice(rested or [ident for ident in ids if ident != self.look])

    def variation(self):
        """A little of the unexpected for the autopilot and Surprise me: a colour turn and a transition."""
        return self._rng.uniform(-0.12, 0.12), self._rng.choice(AUTO_TRANSITIONS)

    # ----- autopilot -----
    def autopilot(self, cmd):
        """Applies the command; True when it needs a look now."""
        mood, seconds = cmd.get("mood", self._auto["mood"]), cmd.get("seconds", self._auto["seconds"])
        if mood != "all" and mood not in MOOD_IDS and mood not in (WALLS[0], CAMERA[0]):
            raise ValueError("unknown mood")
        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not SECONDS[0] <= seconds <= SECONDS[1]:
            raise ValueError("seconds must be between %d and %d" % SECONDS)
        # Pressing the button of another mood while it runs changes the mood; pressing the same one stops it.
        toggled = not self._auto["on"] or mood != self._auto["mood"]
        on = _switch(cmd, not toggled)
        self._auto.update(on=on, mood=mood, seconds=seconds)
        return on and (self.look is None or (mood != "all" and mood != self.mood))

    @property
    def auto_on(self):
        return self._auto["on"]

    @property
    def auto_mood(self):
        return self._auto["mood"]

    def stop_autopilot(self):
        self._auto["on"] = False

    def hold(self):
        """The picture is dark or frozen: the time of the look does not run."""
        self._since = max(self._since, self._clock() - self._auto["seconds"] + 2)

    def wait(self):
        """Something else has the wall (a game): the look gets its whole time again afterwards."""
        self._since = self._clock()

    def due(self):
        return self._auto["on"] and self._clock() - self._since >= self._auto["seconds"]

    # ----- hits -----
    def hit(self, cmd):
        ident, on = cmd.get("id"), cmd.get("on")
        if ident not in HIT_IDS or type(on) is not bool:
            raise ValueError("a hit needs a known id and on true or false")
        now = self._clock()
        if on:
            if ident == "flash" and now - self._flashed < FLASH_GAP:
                return
            if ident == "flash":
                self._flashed = now
            self._hits[ident] = [now, None]
        elif ident in self._hits and self._hits[ident][1] is None:
            self._hits[ident][1] = now

    def _strength(self, hit, now):
        pressed, released = hit
        if released is None:
            released = pressed + HIT_MAX
        return 1.0 if now < released else max(0.0, 1.0 - (now - released) / HIT_TAIL)

    def hit_values(self):
        """[(parameter, value at full strength, strength 0..1)] of the hits in the picture."""
        now, out = self._clock(), []
        for ident, hit in list(self._hits.items()):
            strength = self._strength(hit, now)
            if strength <= 0:
                del self._hits[ident]
                continue
            out += [(name, value, strength) for name, value in HIT_VALUES[ident].items()]
        return out

    # ----- outside -----
    def status(self):
        now, auto = self._clock(), dict(self._auto)
        auto["remaining"] = round(max(0.0, auto["seconds"] - (now - self._since)), 1) if auto["on"] else None
        held = [ident for ident, (pressed, released) in self._hits.items()
                if released is None and now - pressed < HIT_MAX]
        return {"look": self.look, "mood": self.mood, "hits": held, "music": self.music,
                "canGoBack": self.before is not None, "startup": self.startup, "autopilot": auto}

    def session(self):
        """What a restart needs to carry on."""
        return {"look": self.look, "music": self.music, "autopilot": dict(self._auto), "before": self.before}

    def resume(self, data):
        """Point at the look that was on before a restart; anything odd in the file is ignored."""
        self.leave()
        if not isinstance(data, dict):
            return
        if type(data.get("music")) is bool:
            self.music = data["music"]
        if data.get("look") not in LOOK_IDS:
            return
        self.pick(data["look"])
        before = data.get("before")
        self.before = before if isinstance(before, dict) and isinstance(before.get("shader"), str) else None
        auto = data.get("autopilot")
        if isinstance(auto, dict):
            try:
                self.autopilot({key: auto[key] for key in ("on", "mood", "seconds") if key in auto})
            except ValueError:
                self.stop_autopilot()


def music_values(values, sound):
    """How the sound moves a look: {parameter: value}. `sound` has bass, mid, beat and loud, all 0..1.

    `loud` is how much there is to listen to, so silence leaves the look as it is instead of dimming it."""
    loud = min(1.0, sound["loud"] * 4)
    bass, beat = sound["bass"] * loud, sound["beat"] * loud
    return {
        "level": values["level"] * (1 - 0.45 * loud * (1 - max(sound["bass"], sound["beat"]))),
        "speed": values["speed"] * (1 + 0.9 * bass),
        "hue": (values["hue"] + 0.10 * sound["mid"] * loud) % 1.0,
        "aberration": max(values["aberration"], 0.02 + 0.7 * beat),
    }
