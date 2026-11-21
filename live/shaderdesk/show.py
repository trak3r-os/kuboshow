"""VJ show runtime: transport, live input, and project persistence."""

import copy
import json
import os
import tempfile
import time
import unicodedata
from itertools import chain
from threading import RLock

import audio_presets
from history import EditHistory, document_edit
import recorder
from preview import Preview
from quality import DEFAULT_QUALITY, validate_quality
from scenes import SceneBank
from tempo import Tempo, validate_tempo
from model import (OUTPUT_BINDING_FIELDS, PARAMS, _MAX_OUTPUTS, _default_output, _validate_base,
                   _validate_output, checked, output_binding_schema, source_ok, validate)
from triggers import Triggers


def _interpolate(keys, t):
    if not keys:
        return None
    if t < keys[0]["t"]:
        return None
    if t == keys[0]["t"]:
        return keys[0]["value"]
    for i in range(len(keys) - 1):
        k0, k1 = keys[i], keys[i + 1]
        if t < k1["t"]:
            if isinstance(k0["value"], (int, float)) and not isinstance(k0["value"], bool):
                if k0["curve"] == "linear" and k1["t"] > k0["t"]:
                    frac = (t - k0["t"]) / (k1["t"] - k0["t"])
                    return k0["value"] + (k1["value"] - k0["value"]) * frac
            return k0["value"]
        if t == k1["t"]:
            return k1["value"]
    return keys[-1]["value"]


_AUSENTE = object()


class Store:
    def __init__(self, data=None, clock=time.monotonic, media=None):
        self._lock = RLock()
        self._data = data
        self.media = media
        self._memory = {}
        if data is not None:
            os.makedirs(data, exist_ok=True)
        self._clock = clock
        self._history = EditHistory(clock)
        self._doc = validate({})
        self._position = 0.0
        self._playing = False
        self._anchor = 0.0
        self._overrides = {}
        self._last_source = None
        self._performance = None
        self._render = None        # estado real de los decks, lo publica renderer.py (no se guarda)
        self._seen = {}
        self._blackout = False
        self._shader = "neon"
        self.preview = Preview()
        self._scenes = SceneBank(clock, _validate_base)
        self._tempo = Tempo(clock)
        self._tempo_sources = {}
        self._tempo_overrides = {}
        self._triggers = Triggers(apply=self._run_action, clock=clock)
        self._revert = {}
        self._rec = None           # grabación de mandos en curso (recorder.py)
        self._trigger_error = None
        self._triggers.configure(self._doc["triggers"])

    def _sync_triggers(self):
        self._tempo.configure(self._doc["tempo"])
        self._tempo_overrides = {key: value for key, value in self._tempo_overrides.items() if key in PARAMS}
        self._triggers.configure(self._doc["triggers"])
        self._revert = {}
        self._trigger_error = None

    def _effective(self, position):
        vals = dict(self._doc["base"])
        for track in self._doc["tracks"]:
            v = _interpolate(track["keys"], position)
            if v is not None:
                vals[track["param"]] = v
        vals.update((key, value) for key, value in self._overrides.items() if key in PARAMS)
        if self._tempo_overrides:
            vals.update((key, value) for key, value in self._tempo_overrides.items() if key in PARAMS)
        vals["blackout"] = self._blackout
        return vals

    def _effective_outputs(self):
        saved = self._doc["outputs"]
        outputs = copy.deepcopy(saved)
        touched = set()
        for param, value in chain(self._overrides.items(), self._tempo_overrides.items()):
            if not param.startswith("outputs."):
                continue
            _, index_text, suffix = param.split(".", 2)
            index = int(index_text)
            path, _ = OUTPUT_BINDING_FIELDS[suffix]
            target = outputs[index]
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            touched.add(index)

        # Apply all bindings before checking the independently constrained axes.
        for index in touched:
            out = outputs[index]
            region, crop = out["region"], out["crop"]
            for offset, size in (("x", "w"), ("y", "h")):
                if region[offset] + region[size] > 1.0 + 1e-9:
                    region[offset], region[size] = saved[index]["region"][offset], saved[index]["region"][size]
            for near, far in (("l", "r"), ("t", "b")):
                if crop[near] + crop[far] >= 1.0:
                    crop[near], crop[far] = saved[index]["crop"][near], saved[index]["crop"][far]
        return outputs

    def _output_values(self):
        values = {}
        for index, output in enumerate(self._effective_outputs()):
            for suffix, (path, _) in OUTPUT_BINDING_FIELDS.items():
                value = output
                for key in path:
                    value = value[key]
                values["outputs.%d.%s" % (index, suffix)] = value
        return values

    def _current_position(self):
        if not self._playing:
            return self._position
        elapsed = self._clock() - self._anchor
        dur = self._doc["duration"]
        if self._doc["loop"]:
            return elapsed % dur
        p = elapsed
        if p >= dur:
            self._position = dur
            self._playing = False
            return dur
        return p

    def _edit_snapshot(self):
        return copy.deepcopy(self._doc), self._shader

    def _edit_changed(self, before):
        return before != (self._doc, self._shader)

    def history(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("Indica un comando de historial")
            revision = self._history.step(cmd.get("action"), self._edit_snapshot())
            if revision is not None:
                position = self._current_position()
                self._doc, self._shader = revision
                self._position = min(position, self._doc["duration"])
                if self._playing:
                    self._anchor = self._clock() - self._position
                self._overrides = {}
                self._scenes.reset()
                self._sync_triggers()
                self._tick_tempo()
            return self._state()

    def _safe_name(self, name):
        if not isinstance(name, str) or not name:
            raise ValueError("project name must be a non-empty string")
        if name in (".", ".."):
            raise ValueError("invalid project name")
        if any(c in name for c in "/\\\0"):
            raise ValueError("project name contains path separator")
        if any(unicodedata.category(c).startswith("C") for c in name):
            raise ValueError("project name contains control characters")
        if len(name) > 96:
            raise ValueError("project name too long")
        return name

    def _projects(self):
        if self._data is None:
            return sorted(self._memory.keys())
        names = []
        for fn in os.listdir(self._data):
            if not fn.endswith(".json"):
                continue
            path = os.path.join(self._data, fn)
            if os.path.islink(path) or not os.path.isfile(path):
                continue
            name = fn[:-5]
            try:
                self._safe_name(name)
            except ValueError:
                continue
            names.append(name)
        return sorted(names)

    def _state(self):
        pos = self._current_position()
        return {
            "schema": PARAMS,
            "outputSchema": output_binding_schema(self._doc["outputs"]),
            "outputValues": self._output_values(),
            "values": self._effective(pos),
            "show": copy.deepcopy(self._doc),
            "position": pos,
            "playing": self._playing,
            "lastSource": self._last_source,
            "projects": self._projects(),
            "shader": self._shader,
            "inputs": self._recent_inputs(),
            "demos": self._demo_names(),
            "audioPresets": audio_presets.list_presets(),
            "render": copy.deepcopy(self._render),
            "performance": dict(self._performance) if self._performance else None,
            "preview": self.preview.status(),
            "scene": self._scenes.state(),
            "tempo": self._tempo.status(),
            "history": self._history.state(),
            "triggerState": self._trigger_state(),
            "triggerError": self._trigger_error,
            "recording": self._recording_state(pos),
        }

    def _trigger_state(self):
        """Estado de los disparadores con "ago": segundos desde el ultimo disparo (None si nunca)."""
        now = self._clock()
        return [dict(t, ago=None if t["last"] is None else max(0.0, now - t["last"]))
                for t in self._triggers.state()]

    def _recent_inputs(self, window=10.0, cap=64):
        now = self._clock()
        live = [(t, k, v) for k, (v, t) in self._seen.items() if now - t <= window]
        live.sort(reverse=True)
        for k in [k for k, (_, t) in self._seen.items() if now - t > window]:
            del self._seen[k]
        return {k: round(v, 4) for _, k, v in live[:cap]}

    def _demo_names(self):
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demos")
        try:
            return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json") and f[:-5].replace("_", "").isalnum())
        except OSError:
            return []

    @document_edit()
    def quality(self, settings):
        with self._lock:
            self._doc["quality"] = validate_quality(settings)
            return self._state()

    def set_performance(self, status):
        with self._lock:
            self._performance = dict(status)

    def set_render_status(self, info):
        """Estado real de los decks (fuente activa de A/B, errores de compilacion) para /api/state."""
        with self._lock:
            self._render = copy.deepcopy(info)

    def snapshot(self):
        with self._lock:
            self._triggers.tick()
            self._tick_tempo()
            snap = self._effective(self._current_position())
            snap["shader"] = self._shader
            self._add_band_uniforms(snap)
            if self._doc["quality"] != DEFAULT_QUALITY:
                snap["quality"] = dict(self._doc["quality"])
            snap["outputs"] = self._effective_outputs()
            if self._scenes.revision:
                snap["sceneRevision"] = self._scenes.revision
            transition = self._scenes.transition()
            if transition is not None:
                self._resolve_clip(transition["from"])
                snap["sceneTransition"] = transition
            self._resolve_clip(snap)
            return snap

    BAND_WINDOW = 1.0   # seconds without audio before the band uniforms fall back to 0

    def _add_band_uniforms(self, snap):
        """iBand1..8 (smoothed octave bands) and iOnset1..8 (onset envelopes) for shaders."""
        now = self._clock()
        for i in range(1, 9):
            for prefix, name in (("b", "iBand"), ("o", "iOnset")):
                seen = self._seen.get("audio.%s%d" % (prefix, i))
                snap["%s%d" % (name, i)] = seen[0] if seen and now - seen[1] <= self.BAND_WINDOW else 0.0

    def _resolve_clip(self, values):
        clip = values.get("clip")
        if clip and self.media is not None and "live" in (values.get("deckA"), values.get("deckB")):
            path = self.media.resolve(clip)
            if path is not None:
                values["_clip_path"] = str(path)

    def import_video_project(self, ident):
        if self.media is None:
            raise ValueError("Biblioteca de vídeo no configurada")
        doc, skipped = self.media.show_from_project(ident)
        with self._lock:
            doc["outputs"] = self._doc["outputs"]
            self.configure(doc)
            self._scene_command({"action": "launch", "index": 0})
            return dict(self._state(), skippedCapture=skipped)

    def state(self):
        with self._lock:
            self._triggers.tick()
            self._tick_tempo()
            return self._state()

    @document_edit(
        group=lambda _, patch: tuple(sorted(patch.keys() - {"blackout"})),
        skip=lambda _, patch: isinstance(patch, dict) and not (patch.keys() - {"blackout"}),
    )
    def update(self, patch):
        with self._lock:
            if not isinstance(patch, dict):
                raise ValueError("patch must be a dict")
            for k, v in patch.items():
                checked(k, v)
            for k, v in patch.items():
                if k == "blackout":
                    self._blackout = v
                else:
                    self._doc["base"][k] = checked(k, v)
                    self._overrides[k] = checked(k, v)
                    self._capture(k, checked(k, v))
            return self._effective(self._current_position())

    def input(self, event):
        with self._lock:
            if not isinstance(event, dict):
                raise ValueError("event must be a dict")
            source = event.get("source")
            value = event.get("value")
            if not source_ok(source):
                raise ValueError("invalid source")
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError("value must be a number")
            if not (0 <= value <= 1):
                raise ValueError("value must be normalized between 0 and 1")
            if not (value == value and value != float('inf') and value != float('-inf')):
                raise ValueError("value must be finite")
            self._tick_tempo()
            if source == "audio.bpm":
                self._tempo.audio(float(value))
            self._last_source = source
            self._seen[source] = (float(value), self._clock())
            if len(self._seen) > 256:
                self._seen.pop(next(iter(self._seen)))
            for b in self._doc["bindings"]:
                if b["source"] != source:
                    continue
                param = b["param"]
                self._overrides[param] = self._bound_value(b, value)
                self._capture(param, self._overrides[param])
            self._triggers.feed(source, float(value))
            return {"ok": True}

    @staticmethod
    def _bound_value(binding, value):
        low, high = binding["low"], binding["high"]
        spec = PARAMS.get(binding["param"])
        if spec is None or spec["type"] == "number":
            return low + (high - low) * value
        return low if value < .5 else high

    def _tick_tempo(self):
        if not self._tempo.enabled and not self._tempo_sources:
            return
        beats, bars, sources = self._tempo.advance()
        self._tempo_overrides = {
            b["param"]: self._bound_value(b, sources[b["source"]])
            for b in self._doc["bindings"] if b["source"] in sources
        }
        now = self._clock()
        self._seen.update((source, (value, now)) for source, value in sources.items())
        for removed in self._tempo_sources.keys() - sources.keys():
            self._seen.pop(removed, None)
            self._triggers.feed(removed, 0.)
        previous, self._tempo_sources = self._tempo_sources, sources
        beat = self._tempo.status()["beat"] if bars else 0
        for offset in range(max(0, beats - 64), beats):
            self._triggers.on_beat()
            self._triggers.feed("clock.beat", 0.)
            self._triggers.feed("clock.beat", 1.)
            if bars and (beat - beats + offset + 1) % 4 == 0:
                self._triggers.feed("clock.bar", 0.)
                self._triggers.feed("clock.bar", 1.)
        for source, value in sources.items():
            last = previous.get(source)
            if (source == "clock.beat" and beats) or (source == "clock.bar" and bars):
                last = 1.
            if last != value:
                self._triggers.feed(source, value)

    @document_edit()
    def tempo(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("Indica un comando de tempo")
            action = cmd.get("action")
            if action == "tap":
                self._doc["tempo"] = self._tempo.tap()
            elif action == "configure":
                config = validate_tempo(cmd.get("tempo"))
                self._tempo.configure(config)
                self._doc["tempo"] = config
                if not config["enabled"]:
                    self._triggers.clear_quantized()
            else:
                raise ValueError("Comando de tempo desconocido")
            self._tick_tempo()
            return self._state()

    def transport(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action == "play":
                if self._playing:
                    return self._state()
                pos = self._current_position()
                dur = self._doc["duration"]
                if pos >= dur:
                    self._position = 0.0
                    self._anchor = self._clock()
                else:
                    self._anchor = self._clock() - self._position
                self._playing = True
                self._overrides = {}
                return self._state()
            elif action == "pause":
                self._position = self._current_position()
                self._playing = False
            elif action == "stop":
                self._position = 0.0
                self._playing = False
                self._overrides = {}
            elif action == "seek":
                pos = cmd.get("position", 0.0)
                if not isinstance(pos, (int, float)) or isinstance(pos, bool):
                    raise ValueError("position must be a number")
                if not (pos == pos and pos != float('inf') and pos != float('-inf')):
                    raise ValueError("position must be finite")
                dur = self._doc["duration"]
                self._position = max(0.0, min(float(pos), dur))
                if self._playing:
                    self._anchor = self._clock() - self._position
                self._overrides = {}
            else:
                raise ValueError("unknown transport action: %r" % action)
            return self._state()

    @document_edit()
    def configure(self, doc):
        with self._lock:
            new_doc = validate(doc)
            if any(new_doc[k] != self._doc[k] for k in ("scenes", "cues")):
                self._scenes.reset()
            pos = self._current_position()
            playing = self._playing
            blackout = self._blackout
            self._doc = new_doc
            self._overrides = {}
            self._blackout = blackout
            dur = self._doc["duration"]
            self._position = min(pos, dur)
            if playing:
                self._anchor = self._clock() - self._position
            self._sync_triggers()
            return self._state()

    # --- grabación de movimientos de mandos (MEJORAS 3.1) ---

    def _capture(self, param, value):
        rec = self._rec
        if rec is None or not self._playing:
            return
        if rec["params"] is not None and param not in rec["params"]:
            return
        t = self._current_position()
        if t >= rec["t0"]:      # lo grabado antes de una vuelta de bucle se descarta
            rec["recorder"].capture(t, param, value)

    def _recording_state(self, pos):
        rec = self._rec
        if rec is None:
            return {"active": False}
        return {"active": True, "t0": rec["t0"], "samples": rec["recorder"].count(),
                "params": sorted(rec["params"]) if rec["params"] is not None else None}

    @document_edit()
    def record(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action == "start":
                if not self._playing:
                    raise ValueError("Pulsa play antes de grabar")
                params = cmd.get("params")
                if params is not None:
                    if (not isinstance(params, list) or not params
                            or any(p not in PARAMS for p in params)):
                        raise ValueError("params debe ser una lista de parámetros válidos")
                    params = set(params)
                self._rec = {"recorder": recorder.Recorder(), "t0": self._current_position(),
                             "params": params}
            elif action == "cancel":
                self._rec = None
            elif action == "stop":
                rec = self._rec
                if rec is None:
                    raise ValueError("No hay grabación en curso")
                grid = cmd.get("grid", 0)
                if isinstance(grid, bool) or not isinstance(grid, (int, float)) or not 0 <= grid <= 16:
                    raise ValueError("grid debe estar entre 0 y 16 pulsos")
                self._rec = None
                dur = self._doc["duration"]
                t1 = self._current_position() if self._playing else self._position
                if t1 < rec["t0"]:      # el bucle dio la vuelta: se graba hasta el final
                    t1 = dur
                bpm = self._tempo.status().get("bpm")
                built = rec["recorder"].build(dur, bpm=bpm, grid=grid)
                if built:
                    new_doc = copy.deepcopy(self._doc)
                    new_doc["tracks"] = recorder.merge(self._doc["tracks"], built, rec["t0"], t1)
                    self._doc = validate(new_doc)
                    self._sync_triggers()
            else:
                raise ValueError("Comando de grabación desconocido")
            return self._state()

    def _scene_command(self, cmd):
        current = self._effective(self._current_position())
        scene = self._scenes.command(cmd, self._doc, self._shader, current)
        if scene is not None:
            self._shader = scene["shader"]
            self._doc["base"].update(scene["base"])
            self._overrides = dict(scene["base"])
            self._revert.clear()

    @document_edit(skip=lambda _, cmd: isinstance(cmd, dict)
                   and cmd.get("action") in ("launch", "next", "previous"))
    def scene(self, cmd):
        with self._lock:
            self._scene_command(cmd)
            return self._state()

    @document_edit(skip=lambda _, cmd: isinstance(cmd, dict) and cmd.get("action") != "load")
    def project(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            name = cmd.get("name")
            if action == "save":
                safe = self._safe_name(name)
                if self._data is None:
                    self._doc["name"] = safe
                    self._memory[safe] = copy.deepcopy(self._doc)
                else:
                    path = os.path.join(self._data, safe + ".json")
                    if os.path.islink(path):
                        raise ValueError("project path is a symlink")
                    if os.path.exists(path) and not os.path.isfile(path):
                        raise ValueError("project path is not a regular file")
                    fd, tmp = tempfile.mkstemp(dir=self._data, suffix=".tmp")
                    try:
                        doc = copy.deepcopy(self._doc)
                        doc["name"] = safe
                        if "blackout" in doc.get("base", {}):
                            del doc["base"]["blackout"]
                        if doc.get("blackout", False):
                            doc["blackout"] = False
                        with os.fdopen(fd, "w", encoding="utf-8") as f:
                            json.dump(doc, f, ensure_ascii=False, indent=2)
                            f.flush()
                            os.fsync(f.fileno())
                        os.replace(tmp, path)
                        self._doc["name"] = safe
                    except Exception:
                        try:
                            os.unlink(tmp)
                        except OSError:
                            pass
                        raise
            elif action == "load":
                safe = self._safe_name(name)
                if self._data is None:
                    if safe not in self._memory:
                        raise ValueError("project not found")
                    self._doc = validate(copy.deepcopy(self._memory[safe]))
                else:
                    path = os.path.join(self._data, safe + ".json")
                    if os.path.islink(path) or not os.path.isfile(path):
                        raise ValueError("project path is not a regular file")
                    with open(path, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    self._doc = validate(raw)
                self._scenes.reset()
                self._position = 0.0
                self._playing = False
                self._overrides = {}
                self._last_source = None
                self._sync_triggers()
            else:
                raise ValueError("unknown project action: %r" % action)
            return self._state()

    @document_edit()
    def set_shader(self, shader_id):
        with self._lock:
            if not isinstance(shader_id, str):
                raise ValueError("id must be a string")
            if not shader_id:
                raise ValueError("id must be non-empty")
            self._shader = shader_id
            return self._state()

    @document_edit()
    def set_triggers(self, rules):
        with self._lock:
            probe = Triggers()
            probe.configure(rules)      # ValueError si es invalido: no se toca nada
            self._doc["triggers"] = probe.rules()
            self._sync_triggers()
            return self._state()

    def _reindex_output_bindings(self, removed=None):
        def retarget(param):
            if not param.startswith("outputs."):
                return param
            _, index_text, suffix = param.split(".", 2)
            index = int(index_text)
            if removed is None or index == removed:
                return None
            if index > removed:
                return "outputs.%d.%s" % (index - 1, suffix)
            return param

        bindings = []
        for binding in self._doc["bindings"]:
            target = retarget(binding["param"])
            if target is not None:
                bindings.append(dict(binding, param=target))
        self._doc["bindings"] = bindings
        self._overrides = {target: value for key, value in self._overrides.items()
                           if (target := retarget(key)) is not None}
        self._tempo_overrides = {target: value for key, value in self._tempo_overrides.items()
                                 if (target := retarget(key)) is not None}

    @document_edit()
    def output(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action == "set":
                index = cmd.get("index")
                if not isinstance(index, int) or isinstance(index, bool):
                    raise ValueError("index must be an integer")
                if index < 0 or index >= len(self._doc["outputs"]):
                    raise ValueError("index out of range")
                patch = cmd.get("patch")
                if not isinstance(patch, dict):
                    raise ValueError("patch must be a dict")
                merged = dict(self._doc["outputs"][index])
                for k, v in patch.items():
                    merged[k] = v
                self._doc["outputs"][index] = _validate_output(merged, index)
            elif action == "add":
                if len(self._doc["outputs"]) >= _MAX_OUTPUTS:
                    raise ValueError("outputs exceeds %d entries" % _MAX_OUTPUTS)
                base = cmd.get("output")
                if base is None:
                    base = _default_output()
                    base["name"] = "out%d" % len(self._doc["outputs"])
                if not isinstance(base, dict):
                    raise ValueError("output must be a dict")
                self._doc["outputs"].append(_validate_output(base, len(self._doc["outputs"])))
            elif action == "remove":
                index = cmd.get("index")
                if not isinstance(index, int) or isinstance(index, bool):
                    raise ValueError("index must be an integer")
                if index < 0 or index >= len(self._doc["outputs"]):
                    raise ValueError("index out of range")
                if len(self._doc["outputs"]) <= 1:
                    raise ValueError("cannot remove last output")
                del self._doc["outputs"][index]
                self._reindex_output_bindings(index)
            elif action == "reset":
                self._doc["outputs"] = [_default_output()]
                self._reindex_output_bindings()
            else:
                raise ValueError("unknown output action: %r" % action)
            return self._state()

    @document_edit()
    def demo(self, name=None):
        with self._lock:
            base = os.path.dirname(os.path.abspath(__file__))
            if name is None:
                path = os.path.join(base, "demo.json")
            else:
                if not isinstance(name, str) or name not in self._demo_names():
                    raise ValueError("unknown demo")
                path = os.path.join(base, "demos", name + ".json")
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return self._load_show(raw)

    @document_edit()
    def audio_preset(self, ident):
        with self._lock:
            doc = audio_presets.show_document(ident)
            doc["outputs"] = self._doc["outputs"]
            doc["quality"] = self._doc["quality"]
            doc["bindings"].extend(b for b in self._doc["bindings"] if b["param"].startswith("outputs."))
            return self._load_show(doc)

    def _load_show(self, raw):
        self._doc = validate(raw)
        self._scenes.reset()
        self._position = 0.0
        self._playing = False
        self._overrides = {}
        self._sync_triggers()
        if self._doc["cues"]:
            self._scene_command({"action": "launch", "index": 0})
        return self._state()

    def _rule_duration(self, rule_id):
        for r in self._doc["triggers"]:
            if r["id"] == rule_id:
                return r.get("duration", 0.0)
        return 0.0

    def _override_with_revert(self, rule, cambios):
        if rule not in self._revert and self._rule_duration(rule) > 0:
            saved = []
            for k in cambios:
                saved.append((k, self._overrides.get(k, _AUSENTE)))
            self._revert[rule] = saved
        for k, v in cambios.items():
            self._overrides[k] = v

    def _run_action(self, action):
        with self._lock:
            try:
                rule = action.get("rule")
                t = action.get("type")
                if t == "set":
                    param = action["param"]
                    value = action["value"]
                    self._override_with_revert(rule, {param: checked(param, value)})
                elif t == "shader":
                    sid = action["id"]
                    if rule not in self._revert and self._rule_duration(rule) > 0:
                        self._revert[rule] = [("shader", self._shader)]
                    self._shader = sid
                elif t == "layer":
                    layer = action["layer"]
                    show = action["show"]
                    if layer == "deckA":
                        mix = 0.0 if show else 1.0
                    else:
                        mix = 1.0 if show else 0.0
                    self._override_with_revert(rule, {"mix": checked("mix", mix)})
                elif t == "object":
                    name = action["name"]
                    self._override_with_revert(rule, {"model": checked("model", name)})
                elif t == "image":
                    name = action["name"]
                    if "image" in PARAMS:
                        self._override_with_revert(rule, {"image": checked("image", name)})
                elif t == "text":
                    value = action["value"]
                    self._override_with_revert(rule, {"text": checked("text", value)})
                elif t == "scene":
                    self._scene_command({"action": "launch", "name": action["name"]})
                elif t == "revert":
                    saved = self._revert.pop(rule, None)
                    if saved is not None:
                        for k, v in saved:
                            if k == "shader":
                                self._shader = v
                            elif v is _AUSENTE:
                                self._overrides.pop(k, None)
                            else:
                                self._overrides[k] = v
            except Exception as e:
                rule = action.get("rule", "?")
                self._trigger_error = "%s: %s" % (rule, e)
