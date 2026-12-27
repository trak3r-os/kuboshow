"""Store integration of the instant looks: they live on top of the show, as overrides, and never edit it."""
import copy
import json
import os

import instant
from instant import InstantPlayer, music_values
from model import PARAMS
from touch import shader_answers

# What a look sets when it does not say otherwise: the picture is the same whatever was on before. The mapping
# (margins, crop, keystone, gamma) belongs to the room and is left alone.
_KEEP = {"blackout", "freeze", "text", "left", "right", "top", "bottom", "gamma", "cropStart", "cropEnd", "keystone"}
_NEUTRAL = {key: spec["default"] for key, spec in PARAMS.items()
            if key not in _KEEP and spec["group"] in ("Global", "Shader", "Mix", "Transformation", "Channels", "Post-processing")}
_NEUTRAL.update(deckA="neon", mix=0.0, level=0.85)
_DEFAULT_TITLE = PARAMS["text"]["default"]
_SOUND_AGE = 1.0        # s without audio before the tapped tempo, or nothing, takes over


class ShowInstant:
    def _init_instant(self):
        self._player = InstantPlayer(self._clock)
        self._startup_file = os.path.join(self._data, "play.json") if self._data is not None else None
        try:
            with open(self._startup_file, encoding="utf-8") as stream:
                mode = json.load(stream).get("startup")
            if mode in instant.STARTUP:
                self._player.startup = mode
        except (OSError, TypeError, ValueError, AttributeError):
            pass

    def play(self, cmd):
        """Not an edit of the show: there is nothing to undo."""
        with self._lock:
            self._play_command(cmd)
            # The whole state takes a while to write down, and an effect has to feel immediate.
            return {"play": self._play_state()} if cmd["action"] == "hit" else self._state()

    def _play_command(self, cmd):
        if not isinstance(cmd, dict) or cmd.get("action") not in instant.ACTIONS:
            raise ValueError("unknown play action")
        action, player = cmd["action"], self._player
        if action in ("look", "next", "surprise"):     # a look chosen by hand keeps the wall until told otherwise
            self._scenes.auto.interrupt("look")
        if action == "look":
            self._launch_look(cmd.get("id"))
        elif action == "next":
            self._launch_look(player.following())
        elif action == "surprise":
            self._launch_look(player.random_look(), vary=True)
        elif action == "hit":
            player.hit(cmd)
        elif action == "autopilot":
            if player.autopilot(cmd):
                self._launch_look(player.random_look(player.auto_mood), vary=True)
            if player.auto_on:
                self._scenes.auto.interrupt("look")        # one pilot at a time
        elif action == "music":
            player.music = instant._switch(cmd, player.music)
        elif action == "tap":
            self.tempo({"action": "tap"})
        elif action == "back":
            self._leave_looks()
        else:
            self._set_startup(cmd.get("mode"))

    def _set_startup(self, mode):
        if mode not in instant.STARTUP:
            raise ValueError("the startup mode must be one of: %s" % ", ".join(instant.STARTUP))
        if self._startup_file is not None:
            temp = self._startup_file + ".tmp"
            with open(temp, "w", encoding="utf-8") as stream:
                json.dump({"startup": mode}, stream)
            os.replace(temp, self._startup_file)
        self._player.startup = mode

    def _launch_look(self, ident, vary=False):
        player, position = self._player, self._current_position()
        current = self._effective(position)
        first = player.look is None
        before = {"shader": self._shader, "overrides": dict(self._overrides), "layers": copy.deepcopy(self._live_layers)}
        look = player.pick(ident)
        if first:
            player.before = before
        base = {**_NEUTRAL, **look["base"]}
        transition = "crossfade"
        if vary:
            turn, transition = player.variation()
            base["hue"] = (base["hue"] + turn) % 1.0
        # A title the operator wrote stays; the placeholder does not belong on a wall.
        base["text"] = "" if current["text"] == _DEFAULT_TITLE else current["text"]
        self._snapshot_musical(current)
        self._show_loose({"shader": look["shader"], "overrides": base, "layers": []}, current,
                         1.5 if vary else 0.8, transition)

    def _show_loose(self, picture, current, fade, transition):
        """Fade to a picture that is not a scene of the show."""
        self._scenes.launch_loose(fade, transition, dict(current, shader=self._shader))
        self._musical.clip_play.clear()
        self._shader = picture["shader"]
        self._overrides = {**{key: value for key, value in self._overrides.items() if key.startswith("outputs.")},
                           **picture["overrides"]}
        self._live_layers = picture["layers"]
        self._release_morph()
        self._active_responses = {}
        self._response_bank.clear()
        self._revert.clear()

    def _leave_looks(self):
        before = self._player.before
        if before is not None:
            current = self._effective(self._current_position())
            self._snapshot_musical(current)
            self._show_loose(before, current, 0.8, "crossfade")
        self._player.leave()

    def _tick_play(self):
        player = self._player
        if self.game is not None and self.game.on:
            player.wait()
        elif self._blackout or self._freeze:
            player.hold()
        elif player.due():
            self._launch_look(player.random_look(player.auto_mood), vary=True)

    def start_up(self):
        """After a restart by the power switch, once the session is back: something has to be on the wall."""
        with self._lock:
            # A value put back by hand to what it was leaves an override behind, but there is nothing of anyone in it.
            base = {**{key: spec["default"] for key, spec in PARAMS.items()}, **self._doc["base"]}
            touched = any(key not in base or value != base[key] for key, value in self._overrides.items())
            empty = not (self._doc["scenes"] or self._doc["tracks"] or touched or self._shader != "neon"
                         or any(output.get("zones") for output in self._doc["outputs"]))
            if not self._player.auto_on and (self._player.startup == "autopilot" or empty):
                self._play_command({"action": "autopilot", "on": True})

    # ----- the /touch page -----
    def touch_info(self):
        """What that page asks every second or two: does the picture on the wall answer to a finger."""
        with self._lock:
            picture = self._picture_of(self._current_position())
            look = self._player.look
            if look:
                name = next(row["name"] for row in instant.LOOKS if row["id"] == look)
            else:
                name = self._scenes.state()["current"] or ""
            zones = [zone for output in picture["outputs"] if output.get("enabled", True)
                     for zone in output.get("zones", ()) if zone.get("enabled", True)]
            shaders = [zone["shader"] for zone in zones if zone["mode"] == "shader" and zone.get("shader")]
            if not zones or any(zone["mode"] == "scene" for zone in zones):
                shaders += _scene_shaders(picture)
            answers = any(map(shader_answers, shaders))
            game, tank = self.game, self.creatures
            hidden = ("Games on the wall" if game is not None and game.on else
                      "Drawings" if tank is not None and tank.on and tank.world != "top" else None)
            if hidden:                  # they cover the picture; a look put on from the page takes their place
                name, look, answers = hidden, None, False
            size = self._performance or {}
            width, height = size.get("projectionWidth"), size.get("projectionHeight")
            return {"name": name, "look": look, "answers": answers,
                    "dark": bool(picture.get("blackout")), "frozen": bool(picture.get("freeze")),
                    "aspect": width / height if width and height else 16 / 9,
                    "looks": [{"id": row["id"], "name": row["name"]} for row in instant.LOOKS
                              if row["mood"] == instant.TOUCH[0]]}

    # ----- the picture -----
    def _sound(self):
        """("audio" | "tap" | None, {"bass", "mid", "beat", "loud"})."""
        now = self._clock()

        def heard(name):
            value, at = self._seen.get("audio." + name, (0.0, -1e9))
            return value if now - at <= _SOUND_AGE else 0.0
        loud = max(heard("rms"), heard("bass"))
        if loud > 0.03:
            return "audio", {"bass": heard("bass"), "mid": heard("mid"), "beat": heard("beat"), "loud": loud}
        if self._tempo.enabled:
            pulse = (1 - self._tempo.musical_position % 1) ** 2
            return "tap", {"bass": pulse * 0.7, "mid": 0.0, "beat": pulse, "loud": 1.0}
        return None, None

    def _play_picture(self, snap):
        """Music and hits only exist in the picture: the knobs of the desk do not jump with them."""
        player = self._player
        if player.look and player.music:
            _, sound = self._sound()
            if sound is not None:
                snap.update(music_values(snap, sound))
        hits = player.hit_values()
        if player.look:
            snap["_look"] = True        # these two are for rehearsal.py
        if hits:
            snap["_hits"] = True
        for name, value, strength in hits:
            snap[name] += (value - snap[name]) * strength
        if player.look:
            # The look fills every surface, whatever the show had on it; frames, masks and shapes stay.
            for output in snap["outputs"]:
                for zone in output.get("zones", ()):
                    zone.pop("acts", None)
                    if zone["mode"] != "mask":
                        zone["mode"] = "scene"

    def _play_state(self):
        return {**self._player.status(), "beat": self._sound()[0]}


def _scene_shaders(picture):
    """The shaders drawing the scene of a snapshot: its two decks, or its layers."""
    layers = picture.get("_layers")
    if layers:
        return [layer.get("shader") or picture["shader"] for layer in layers
                if layer.get("enabled") and layer.get("source") == "neon" and layer.get("opacity", 1) > 0]
    mix = picture.get("mix", 0)
    return [picture["shader"] for deck, shown in (("deckA", mix < .999), ("deckB", mix > .001))
            if shown and picture.get(deck) == "neon"]
