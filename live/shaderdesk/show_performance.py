"""Store integration for clip launches, modulation and the beat arrangement."""

import copy

from history import document_edit
from model import PARAMS, checked
from morph import point
from performance_model import GRID_LABELS, control_spec, validate_performance


_DEFAULT = validate_performance({}, PARAMS, checked)


class ShowPerformance:
    def _performance_doc(self):
        return self._doc.get("performance", _DEFAULT)

    def _bar_length(self):
        meter = self._performance_doc()["meter"]
        return meter["beats"] * 4 / meter["unit"]

    def _follows_midi(self):
        return (self._performance_doc()["followMidi"] and self._tempo.enabled
                and self._tempo.config["mode"] == "midi")

    def _arrangement_beat(self, position):
        if self._follows_midi():
            return self._tempo.musical_position
        return position * self._doc["tempo"]["bpm"] / 60

    def _musical_state(self, position):
        return {
            "phase": self._tempo.musical_position,
            "barLength": self._bar_length(),
            "bar": self._tempo.status()["bar"],
            "arrangementBeat": self._arrangement_beat(position),
            "pending": copy.deepcopy(self._musical.pending),
            "activeClips": {destination or "deckA": state["pad"]["id"]
                            for destination, state in self._musical.clip_play.items()},
            "macros": self._macro_levels(),
            "bindingSchema": self._musical_binding_schema(),
            "error": getattr(self, "_musical_error", None),
        }

    def _musical_binding_schema(self):
        result = {}
        for macro in self._performance_doc()["macros"]:
            key = "macros." + macro["id"]
            result[key] = dict(control_spec(key, PARAMS), label=macro["name"])
        specs = [(key, spec) for key, spec in PARAMS.items()
                 if control_spec("layers.layer." + key, PARAMS) is not None]
        for layer in self._layer_stack() or ():
            prefix = f"layers.{layer['id']}."
            opacity = prefix + "opacity"
            result[opacity] = dict(control_spec(opacity, PARAMS), label=f"{layer['name']} / Opacity")
            for key, spec in specs:
                result[prefix + key] = dict(spec, label=f"{layer['name']} / {spec['label']}")
        return result

    def _reset_musical(self):
        self._musical.reset()
        self._musical_error = None
        self._arrangement_values.clear()
        self._arrangement_seek = True
        self._arrangement_epoch = None

    def _reconfigure_musical(self, previous):
        cfg = self._performance_doc()
        if previous.get("events", []) != cfg["events"] or previous.get("followMidi", False) != cfg["followMidi"]:
            self._arrangement_values.clear()
            self._arrangement_seek = True
        if previous.get("pads", []) != cfg["pads"]:
            pads = {pad["id"]: pad for pad in cfg["pads"]}
            self._musical.clip_play = {destination: state for destination, state in self._musical.clip_play.items()
                                       if pads.get(state["pad"]["id"]) == state["pad"]}
            self._musical.pending[:] = [command for command in self._musical.pending
                                        if command["kind"] != "clip" or command["payload"]["id"] in pads]
        macro_ids = {macro["id"] for macro in cfg["macros"]}
        self._musical.macro_values = {ident: v for ident, v in self._musical.macro_values.items() if ident in macro_ids}

    def _pad(self, ident, *, check_layer=True):
        pad = next((pad for pad in self._performance_doc()["pads"] if pad["id"] == ident), None)
        if pad is None:
            raise ValueError("Clip pad not found.")
        if self.media is None or self.media.resolve(pad["clip"]) is None:
            raise ValueError("Clip is missing from the library.")
        if check_layer and pad["layer"] is not None and not any(
            layer["id"] == pad["layer"] and layer["source"] == "live" for layer in self._layer_stack() or ()
        ):
            raise ValueError("The corresponding video layer is unavailable in this scene.")
        return pad

    def _command_payload(self, kind, payload, *, check_layer):
        if not isinstance(payload, dict):
            raise ValueError("Specify the action settings.")
        if kind in ("take", "scene"):
            if kind == "take":
                staged = self._scenes.state()["staged"]
                revision = payload.get("revision")
                if not staged or type(revision) is not int or revision != staged["revision"]:
                    raise ValueError("Stage a cue before scheduling Take.")
                return {"revision": revision}
            name, index = payload.get("name"), payload.get("index")
            if type(index) is int and 0 <= index < len(self._doc["cues"]):
                return {"index": index, "name": self._doc["cues"][index]}
            if isinstance(name, str) and any(scene["name"] == name for scene in self._doc["scenes"]):
                return {"name": name}
            raise ValueError("Scene not found.")
        if kind == "clip":
            pad = self._pad(payload.get("id"), check_layer=check_layer)
            return {"id": pad["id"], "destination": pad["layer"]}
        if kind == "effect":
            param = payload.get("param")
            if not isinstance(param, str) or param not in PARAMS or control_spec(param, PARAMS) is None:
                raise ValueError("Choose a numeric visual control.")
            return {"param": param, "value": checked(param, payload.get("value")), "destination": param}
        if kind == "morph":
            if not any((self._doc.get("morph") or {}).get("corners", [])):
                raise ValueError("Capture an XY look first.")
            return {key: point(payload.get(key)) for key in ("x", "y")}
        raise ValueError("Unknown launch action.")

    @document_edit(skip=lambda _, cmd: not isinstance(cmd, dict) or cmd.get("action") != "grid")
    def musical(self, cmd):
        if not isinstance(cmd, dict):
            raise ValueError("Specify a performance action.")
        with self._lock:
            self._tick_tempo()
            action = cmd.get("action")
            phase = self._tempo.musical_position
            if action == "queue":
                kind = cmd.get("kind")
                grid = cmd.get("grid", self._performance_doc()["grid"])
                if not isinstance(grid, str) or grid not in GRID_LABELS:
                    raise ValueError("Invalid launch grid.")
                if grid != "off" and not self._tempo.enabled:
                    raise ValueError("Enable the clock before scheduling a launch.")
                payload = self._command_payload(kind, cmd.get("payload"), check_layer=grid == "off")
                command = self._musical.schedule(kind, payload, grid, phase, self._bar_length())
                if grid == "off":
                    self._dispatch_musical(command)
            elif action == "grid":
                grid = cmd.get("grid")
                if not isinstance(grid, str) or grid not in GRID_LABELS:
                    raise ValueError("Invalid launch grid.")
                cfg = self._doc.setdefault("performance", copy.deepcopy(_DEFAULT))
                cfg["grid"] = grid
            elif action == "cancel":
                if type(cmd.get("id")) is not int:
                    raise ValueError("Invalid queue item.")
                self._musical.cancel(cmd["id"])
            elif action == "macro":
                ident = cmd.get("id")
                if not isinstance(ident, str) or not any(macro["id"] == ident for macro in self._performance_doc()["macros"]):
                    raise ValueError("Macro not found.")
                self._musical.macro_values[ident] = point(cmd.get("value"))
                self._overrides.pop(f"macros.{ident}", None)
            elif action in ("stutter", "stop_clip"):
                beats = cmd.get("beats", 0)
                layer = cmd.get("layer")
                if layer is not None and not isinstance(layer, str):
                    raise ValueError("Invalid clip destination.")
                if action == "stop_clip":
                    self._musical.clip_play.pop(layer, None)
                    return self._state()
                if layer not in self._musical.clip_play:
                    raise ValueError("Launch a clip at this destination first.")
                if isinstance(beats, bool) or not isinstance(beats, (int, float)) or not (beats == 0 or .125 <= beats <= 4):
                    raise ValueError("Invalid stutter length.")
                if beats and not self._tempo.enabled:
                    raise ValueError("Enable the clock for beat repeat.")
                self._musical.stutter_clip(layer, float(beats), phase)
            else:
                raise ValueError("Unknown performance action.")
            self._musical_error = None
            return self._state()

    def _dispatch_musical(self, command):
        kind = command["kind"]
        payload = self._command_payload(kind, command["payload"], check_layer=True)
        if kind in ("scene", "take"):
            scene_cmd = {"action": "take" if kind == "take" else "launch"}
            if kind == "scene" and "index" in payload:
                if command["payload"]["name"] != payload["name"]:
                    raise ValueError("The cue list changed before launch.")
                scene_cmd["index"] = payload["index"]
            else:
                scene_cmd.update(payload)
            if self._scene_command(scene_cmd):
                current = self._scenes.state()["current"]
                if any(scene["name"] == current for scene in self._doc["scenes"]):
                    self._capture_scene(current)
        elif kind == "clip":
            self._musical.activate_clip(self._pad(payload["id"]), self._tempo.musical_position, command["at"])
        elif kind == "effect":
            self._overrides[payload["param"]] = payload["value"]
        elif kind == "morph":
            self._morph_position = (payload["x"], payload["y"])
            self._morph_pending = None

    def _advance_musical(self, running):
        phase = self._tempo.musical_position
        if self._follows_midi():
            bpm = self._doc["tempo"]["bpm"]
            self._position = max(0.0, min(phase * 60 / bpm, self._doc["duration"]))
            self._playing = running and self._position < self._doc["duration"]
            self._anchor = self._clock() - self._position
        for command in self._musical.advance(phase, self._bar_length(), self._tempo.epoch, running):
            try:
                self._dispatch_musical(command)
            except ValueError as error:
                self._musical_error = str(error)

    def _tick_arrangement(self, position):
        events = self._performance_doc()["events"]
        midi = self._follows_midi()
        if not events or (not self._playing and not self._arrangement_seek and not midi):
            return
        beat = self._arrangement_beat(position)
        previous = self._musical.arrangement_cursor
        reseek = (self._arrangement_seek or midi and self._arrangement_epoch != self._tempo.epoch
                  or previous is not None and beat < previous)
        self._arrangement_epoch = self._tempo.epoch
        self._arrangement_seek = False
        if reseek:
            self._arrangement_values.clear()
            self._musical.clip_play = {key: value for key, value in self._musical.clip_play.items()
                                       if not value.get("arranged")}
        for event in self._musical.arrangement_events(events, beat, reset=reseek):
            scene = event["scene"]
            if scene and any(item["name"] == scene for item in self._doc["scenes"]):
                self._scene_command({"action": "launch", "name": scene})
                self._held = (*self._held[:2], True)
            if event["pad"]:
                try:
                    pad = self._pad(event["pad"])
                    phase = self._tempo.musical_position
                    self._musical.activate_clip(pad, phase, phase - (beat - event["beat"]))
                    self._musical.clip_play[pad["layer"]]["arranged"] = True
                except ValueError as error:
                    self._musical_error = str(error)
            if event["lyric"]:
                self._arrangement_values["text"] = event["lyric"]
            self._arrangement_values.update(event["effects"])

    def _snapshot_musical(self, snapshot):
        layers = self._layer_modulation(self._layer_stack())
        clips = self._musical.clip_snapshot(self._tempo.musical_position)
        if not clips:
            self._resolve_layers(snapshot, layers)
            return
        tempo = self._tempo.status()
        for clip in clips.values():
            clip.update(bpm=tempo["bpm"], clockEnabled=self._tempo.enabled)
        root = clips.get(None)
        if root is not None:
            snapshot.update(deckA="live", mix=0.0, clip=root["clip"], vin=root["vin"], vout=root["vout"],
                            _musical_clip=root)
            return
        self._resolve_layers(snapshot, layers)
        for layer in snapshot.get("_layers", ()):
            clip = clips.get(layer["id"])
            if clip is None or layer["source"] != "live":
                continue
            path = self.media.resolve(clip["clip"]) if self.media is not None else None
            layer["params"].update(clip=clip["clip"], vin=clip["vin"], vout=clip["vout"])
            layer["_musical_clip"] = clip
            layer.pop("_clip_path", None)
            if path is not None:
                layer["_clip_path"] = str(path)

    def _macro_targets(self):
        levels = self._macro_levels()
        targets = {}
        for macro in self._performance_doc()["macros"]:
            mid = macro["id"]
            if mid not in levels:
                continue
            level = levels[mid]
            for t in macro.get("targets", []):
                param = t["param"]
                low, high = t["low"], t["high"]
                width = high - low
                targets[param] = low + width * level
        return targets

    def _macro_levels(self):
        levels = {}
        for macro in self._performance_doc()["macros"]:
            mid = macro["id"]
            default = macro.get("value", 0.0)
            override_key = f"macros.{mid}"
            if override_key in self._tempo_overrides:
                val = self._tempo_overrides[override_key]
            elif override_key in self._overrides:
                val = self._overrides[override_key]
            elif mid in self._musical.macro_values:
                val = self._musical.macro_values[mid]
            else:
                val = default
            levels[mid] = max(0.0, min(1.0, float(val)))
        return levels


    def _layer_modulation(self, layers):
        if not layers:
            return layers
        changes = {key: value for values in (self._macro_targets(), self._overrides, self._tempo_overrides)
                   for key, value in values.items() if key.startswith("layers.")}
        if not changes:
            return layers
        result = copy.deepcopy(layers)
        by_id = {layer["id"]: layer for layer in result}
        for target, value in changes.items():
            _, ident, field = target.split(".")
            layer = by_id.get(ident)
            if layer is not None:
                if field == "opacity":
                    layer["opacity"] = value
                else:
                    layer["params"][field] = value
        return result
