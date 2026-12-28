"""VJ show runtime: transport, live input, and project persistence."""

import copy
import json
from math import nextafter
import os
import re
import tempfile
import time
from datetime import datetime
import unicodedata
from itertools import chain
from threading import RLock
from uuid import uuid4

import audio_presets
import camera
from creatures_http import launches as creatures_launches
from event_settings import rundown_status
from history import EditHistory, Gesture, document_edit
from layers import validate_layers
from morph import interpolate_morph, point, validate_morph
from midi_clock import MIDI_EVENTS
from installation import EventInstaller
from launchpad import PadMap, default_config as default_launchpad
import recorder
from preview import Preview
from performance_runtime import PerformanceRuntime
from show_instant import ShowInstant
from show_performance import ShowPerformance
from prepare import HAND_SOURCES, ShowPrepare
from stage_preview import StagedPreview
from song_timeline import merge_takes
from quality import DEFAULT_QUALITY, validate_quality
from recovery import SessionState
from scene_files import MissingFiles
from scenes import SceneBank
from tempo import Tempo, validate_tempo
from touch import TouchBoard
from timecode import TimecodeFollower
from binding_response import ResponseBank
from overlay import ShowOverlay
from model import (LIVE_PARAMS, OUTPUT_BINDING_FIELDS, PARAMS, _MAX_OUTPUTS, _default_output, _validate_base, compact_show,
                   _validate_output, checked, output_binding_schema, source_ok, validate)
from triggers import Triggers
from amiga import validate_show as validate_amiga
import facade_kits
from venue_profiles import VenueProfiles
from zone_cues import validate_zone_cues
from mapping_templates import apply_mapping, capture_mapping
from zone_timeline import active_act, only_pictures


def _gesture(cmd):
    """The history group of an output command sent during a drag, or None."""
    name = cmd.get("gesture") if isinstance(cmd, dict) else None
    return Gesture(name) if isinstance(name, str) and 0 < len(name) <= 64 else None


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


def _scene_looks(items):
    return [{k: v for k, v in item.items() if k != "bindings"} for item in items]


class Store(SessionState, ShowPerformance, ShowInstant, ShowOverlay, ShowPrepare):
    health = None              # health.Health, attached by desk.py
    game = None                # game_host.GameHost, attached by desk.py: a game on the wall holds the autopilots
    creatures = None           # creatures.Tank: drawings from phones, live only, attached by desk.py

    def __init__(self, data=None, clock=time.monotonic, media=None):
        self._lock = RLock()
        self._data = data
        self.media = media
        self._clip_revision = 0
        self._memory = {}
        if data is not None:
            os.makedirs(data, exist_ok=True)
        self._clock = clock
        self._history = EditHistory(clock)
        self._doc = validate({})
        self._mark_saved()
        self._position = 0.0
        self._projection_seek = 0
        self._armed_zone_cue = None
        self._last_zone_cue = None
        self._zone_cue_hold_at = None
        self._zone_cue_holding = False
        self._zone_calibration = None
        self._playing = False
        self._anchor = 0.0
        self._overrides = {}
        self._last_source = None
        self._performance = None
        self._render = None        # real state of the decks, published by renderer.py (not saved)
        self._display = ("screen", None)   # (kind, reason): set by desk.py, see set_display
        self._seen = {}
        self._blackout = False
        self._freeze = False       # live state like blackout: never saved, off after loading a show
        self._scene_entered_at = clock()
        self._held = None
        self._missing = MissingFiles(clock, media)
        self._event_loss_at = None
        self._event_fallback_latched = False
        self._shader = "neon"
        self._morph_position = self._morph_pending = None
        self._live_layers = None
        self.preview = Preview()
        self.touch = TouchBoard(clock)        # fingers on phones: live only, never saved
        self.stage_preview = StagedPreview()
        self._scenes = SceneBank(clock, _validate_base)
        self._init_instant()
        self._tempo = Tempo(clock)
        self._musical = PerformanceRuntime()
        self._arrangement_values = {}
        self._arrangement_seek = True
        self._arrangement_epoch = None
        self._timecode = TimecodeFollower(clock)
        self._tempo_sources = {}
        self._tempo_overrides = {}
        self._triggers = Triggers(apply=self._run_action, clock=clock)
        self._pads = PadMap(self._run_action, PARAMS, checked,
                            values=lambda: self._effective(self._current_position()),
                            scene=lambda: self._scenes.state()["current"],
                            play=self._play_state)
        self._installer = None
        self.amiga = None          # AmigaLink, set by desk.py: an Amiga that follows the scenes and the inputs
        self._response_bank = ResponseBank()
        self._active_responses = {}
        self._revert = {}
        self._rec = None           # ongoing recording of knobs (recorder.py)
        self._trigger_error = None
        self._venues = VenueProfiles(os.path.join(data, "venues") if data is not None else None)
        self._mappings = VenueProfiles(os.path.join(data, "mappings") if data is not None else None,
                                       normalize=capture_mapping)
        self._triggers.configure(self._doc["triggers"])
        self._pads.configure(self._doc.get("launchpad", default_launchpad()))
        self._song_key = None
        self._song_lyric = False
        self._init_prepare()

    def _sync_triggers(self):
        self._sync_installation()
        self._tempo.configure(self._doc["tempo"])
        self._tempo.set_meter(self._bar_length())
        self._timecode.configure(self._doc["tempo"]["timecode"])
        self._tempo_overrides = {key: value for key, value in self._tempo_overrides.items() if key in PARAMS}
        self._triggers.configure(self._doc["triggers"])
        self._pads.configure(self._doc.get("launchpad", default_launchpad()))
        self._response_bank.clear()
        self._active_responses = {}
        self._revert = {}
        self._trigger_error = None

    def _sync_installation(self):
        cfg = self._doc.get('installation')
        if not cfg or not cfg['enabled']:
            self._installer = None
        elif self._installer is None or self._installer.cfg != cfg:
            self._installer = EventInstaller(cfg)

    def _tick_installation(self):
        if self._installer is None or self._blackout:
            return
        render = self._render or {}
        decks = render.get('decks', {})
        fuentes = render.get('fuentes', {})
        healthy = False
        level = 0.0
        for row in decks.values():
            if row.get('renderiza'):
                src = fuentes.get(row.get('activa'), {})
                if src.get('motionHealthy'):
                    healthy = True
                    level = max(level, src.get('motion', 0))
        name = self._installer.step(datetime.now(), self._clock(), healthy, level)
        if name and name in [scene['name'] for scene in self._doc['scenes']] and name != self._scenes.state()['current']:
            self._scene_command({'action': 'launch', 'name': name})

    def _tick_event_fallback(self, position):
        fallback = (self._doc.get('event') or {}).get('fallback')
        if self._blackout or not fallback:
            return
        base = self._effective(position)
        layers = self._layer_stack()
        if layers:
            clips = [layer["params"].get("clip", base.get("clip")) for layer in layers
                     if layer["enabled"] and layer["source"] == "live"]
        else:
            clips = [base.get("clip")] if "live" in (base.get("deckA"), base.get("deckB")) else []
        missing_clip = any(clip and (self.media is None or self.media.resolve(clip) is None) for clip in clips)
        renderer_error = self._render and self._render.get("error")

        active = missing_clip or renderer_error
        if not active:
            self._event_loss_at = None
            self._event_fallback_latched = False
            return
        now = self._clock()
        if self._event_loss_at is None:
            self._event_loss_at = now
        if now - self._event_loss_at >= 0.5 and not self._event_fallback_latched:
            if fallback != self._scenes.state()['current'] and any(scene['name'] == fallback for scene in self._doc['scenes']):
                self._event_fallback_latched = True
                self._scene_command({'action': 'launch', 'name': fallback})
            else:
                self._event_fallback_latched = True

    def _tick_song(self, position):
        if not self._playing:
            return
        song = self._doc.get("song")
        if not song:
            return
        markers = song.get("markers") or []
        from song_timeline import latest_marker
        index = latest_marker(markers, position)
        if index is None:
            self._song_key = None
            return
        key = (song.get("id"), index)
        if key == self._song_key:
            return
        self._song_key = key
        marker = markers[index]
        scene = marker.get("scene")
        if scene and any(s.get("name") == scene for s in self._doc["scenes"]):
            self._scene_command({"action": "launch", "name": scene})
        lyric = marker.get("lyric")
        if lyric:
            text = checked("text", lyric)
            self._overrides["text"] = text
            self._song_lyric = True
        elif self._song_lyric:
            self._overrides.pop("text", None)
            self._song_lyric = False

    def _refresh_active_responses(self):
        now = self._clock() * 1000
        for b in self._active_responses.values():
            key = (b["source"], b["param"])
            value = self._response_bank.sample(key, b["response"], now)
            if value is not None:
                self._overrides[b["param"]] = self._bound_value(b, value)

    def _effective(self, position):
        self._refresh_active_responses()
        vals = dict(self._doc["base"])
        for track in self._doc["tracks"]:
            v = _interpolate(track["keys"], position)
            if v is not None:
                vals[track["param"]] = v
        vals.update(self._arrangement_values)
        vals.update((key, value) for key, value in self._macro_targets().items() if key in PARAMS)
        vals.update((key, value) for key, value in self._overrides.items() if key in PARAMS)
        if self._tempo_overrides:
            vals.update((key, value) for key, value in self._tempo_overrides.items() if key in PARAMS)
        if self._morph_position is not None:
            vals.update(interpolate_morph(self._doc["morph"], *self._morph_position))
        vals["blackout"] = self._blackout
        vals["freeze"] = self._freeze or bool(self._tempo_overrides.get("freeze"))
        return vals

    def _effective_outputs(self, *, render=False):
        saved = self._doc["outputs"]
        # The render path removes the timeline before publishing each zone.
        # Share it under the store lock and copy only the active act below.
        # Nobody changes a morph, so its shapes are shared as well.
        memo = {id(zone[key]): zone[key] for out in saved for zone in out.get("zones", ())
                for key in ("acts", "morph") if key in zone} if render else None
        outputs = copy.deepcopy(saved, memo)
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
        # Controller bindings never address zones. Skip copying them here too.
        for index, output in enumerate(self._effective_outputs(render=True)):
            for suffix, (path, _) in OUTPUT_BINDING_FIELDS.items():
                value = output
                for key in path:
                    value = value[key]
                values["outputs.%d.%s" % (index, suffix)] = value
        return values

    def _current_position(self):
        if self._follows_midi():
            self._clear_zone_cue_hold()
            return self._position
        if not self._playing:
            return self._position
        elapsed = self._clock() - self._anchor
        dur = self._doc["duration"]
        if self._zone_cue_hold_at is not None:
            boundary = min(dur, self._zone_cue_hold_at)
            if elapsed >= boundary:
                self._position = nextafter(boundary, 0)
                self._playing = False
                self._zone_cue_hold_at = None
                self._zone_cue_holding = True
                return self._position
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
                raise ValueError("Indicates a history command")
            revision = self._history.step(cmd.get("action"), self._edit_snapshot())
            if revision is not None:
                position = self._current_position()
                previous_zone_cues = self._doc.get("projectionCues", [])
                self._doc, self._shader = revision
                self._sync_zone_cues(previous_zone_cues)
                if not self._doc.get("projectionCueHold", True):
                    self._clear_zone_cue_hold()
                self._reset_musical()
                self._position = min(position, self._doc["duration"])
                if self._playing:
                    self._anchor = self._clock() - self._position
                self._overrides = {}
                self._player.leave()
                self._scenes.reset()
                self._live_layers = None
                self._release_morph()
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

    def _missing_files(self):
        return self._missing.of(self._doc["scenes"])

    def _held_state(self):
        """The launched scene that keeps timeline tracks and timed events from moving their controls, if any.
        Play, pause-and-play, stop and seek let go by themselves (they replace the overrides)."""
        if self._held is None or self._held[1] is not self._overrides:
            return None
        animated = {track["param"] for track in self._doc["tracks"]}
        if not self._held[2]:       # the lyrics and effects beside a timeline's own scene are not news
            animated |= set(self._arrangement_values)
        params = sorted(animated & self._overrides.keys())
        return {"scene": self._held[0], "params": params} if params else None

    def _state(self):
        pos = self._current_position()
        scene = self._scenes.state()
        scene["auto"] = self._scenes.auto.state(self._clock_running())
        staged = scene.get("staged")
        staged_revision = staged["revision"] if staged else None
        return {
            "schema": PARAMS,
            "outputSchema": output_binding_schema(self._doc["outputs"]),
            "outputValues": self._output_values(),
            "values": self._effective(pos),
            "show": compact_show(copy.deepcopy(self._doc)),
            "position": pos,
            "playing": self._playing,
            "zoneCues": {"armed": self._armed_zone_cue, "last": self._last_zone_cue,
                         "blocked": self._zone_cue_blocked(), "holding": self._zone_cue_holding},
            "lastSource": self._last_source,
            "projects": self._projects(),
            "shader": self._shader,
            "inputs": self._recent_inputs(),
            "demos": self._demo_names(),
            "audioPresets": audio_presets.list_presets(),
            "render": copy.deepcopy(self._render),
            "display": self._display[0],
            "displayReason": self._display[1],
            "performance": dict(self._performance) if self._performance else None,
            "musical": self._musical_state(pos),
            "preview": self.preview.status(),
            "stagedPreview": self.stage_preview.status(staged_revision),
            "scene": scene,
            "held": self._held_state(),
            "moved": {key: None if value == PARAMS[key]["default"] and key in ("vmode", "vfade") else value
                      for key, value in self._moved_before().items()},
            "movedOverlay": self._overlay_before(),
            "missing": self._missing_files(),
            "morph": self.morph_state(),
            "activeLayers": copy.deepcopy(self._layer_stack() or []),
            "overlayBoxes": self._overlay_boxes,
            "tempo": self._tempo.status(),
            "timecode": self._timecode.status(),
            "history": self._history.state(),
            "triggerState": self._trigger_state(),
            "triggerError": self._trigger_error,
            "launchpad": {"leds": self._pads.leds(), "lit": self._pads.lit(), "init": self._pads.init_hex()},
            "network": self._network_state(),
            "recording": self._recording_state(pos),
            "play": self._play_state(),
            "creatures": self.creatures.summary() if self.creatures is not None else None,
            "venues": self._venues.list(),
            "zoneCalibration": self._zone_calibration_state(),
            "mappingTemplates": self._mappings.list(),
            "confidence": self.confidence(),
            "installation": self._installer.state() if self._installer is not None else None,
            "recovery": self.recovery.status() if self.recovery is not None else None,
            "health": self.health.snapshot if self.health else None,
            "game": self.game.status() if self.game else None,
            "camera": camera.current().summary(),
            **self._prepare_state(),
        }

    def _trigger_state(self):
        """State of the triggers with "ago": seconds since the last trigger (None if never)."""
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

    def health_signals(self):
        """(fps or None, seconds since the last audio.* source or None) for the health sampler."""
        with self._lock:
            now = self._clock()
            ages = [now - at for source, (_, at) in self._seen.items() if source.startswith("audio.")]
            return (self._performance or {}).get("fps"), min(ages, default=None)

    def set_display(self, kind, reason=None):
        """Where the output goes: "screen" (DRM/HDMI) or "none" (EGL off-screen / headless).

        ``reason`` is only given when the desk was meant to use a screen and fell back to none (the rig passes
        --no-screen-reason); the web UI shows its "no projector" banner only in that case.
        """
        if kind not in ("screen", "none"):
            raise ValueError("display must be 'screen' or 'none'")
        reason = " ".join(str(reason).split())[:200] if reason else None
        with self._lock:
            self._display = (kind, reason)

    def set_render_status(self, info):
        """Real state of the decks (active source of A/B, compilation errors) for /api/state."""
        with self._lock:
            self._render = copy.deepcopy(info)

    def staged_snapshot(self):
        with self._lock:
            staged = self._scenes.state().get("staged")
            if not staged:
                return None
            revision = staged["revision"]
            scene = self._scenes.staged_scene(self._doc)
            if scene is None:
                return None
            snap = copy.deepcopy(scene["base"])
            snap["shader"] = scene.get("shader", self._shader)
            snap["blackout"] = False
            snap["outputs"] = []
            snap.update({"left": 0, "right": 0, "top": 0, "bottom": 0,
                         "cropStart": 0, "cropEnd": 1, "keystone": 0, "gamma": 1})
            self._resolve_clip(snap)
            self._resolve_layers(snap, self._layer_modulation(scene.get("layers", self._doc.get("layers"))))
            self._add_band_uniforms(snap)
            return revision, snap

    def staged_jpeg(self, revision):
        with self._lock:
            staged = self._scenes.state().get("staged")
            if not staged or staged["revision"] != revision:
                return None
            return self.stage_preview.jpeg(revision)

    def snapshot(self):
        with self._lock:
            self._triggers.tick()
            self._tick_tempo()
            position = self._current_position()
            self._tick_installation()
            self._tick_song(position)
            self._tick_arrangement(position)
            self._tick_event_fallback(position)
            self._tick_cycle()
            self._tick_play()
            return self._picture_of(self._current_position())

    def _picture_of(self, position):
        """What snapshot() draws at this position, without advancing anything (prepare.py draws stops with it)."""
        with self._lock:
            snap = self._effective(position)
            snap["shader"] = self._shader
            self._add_band_uniforms(snap)
            if self._doc["quality"] != DEFAULT_QUALITY:
                snap["quality"] = dict(self._doc["quality"])
            snap["outputs"] = self._effective_outputs(render=True)
            if "overlay" in self._doc:
                snap["_overlay"] = self._doc["overlay"]      # never changed in place, only replaced
            self._play_picture(snap)
            calibration = self._zone_calibration_state()
            if calibration is not None:
                output = snap["outputs"][calibration["output"]]
                zone = calibration["zone"]
                points = ([[0, 0], [1, 0], [1, 1], [0, 1]] if zone in ("frame", "markers")
                          else output["zones"][zone]["points"])
                snap["_zone_calibration"] = {**calibration, "points": points}
            for output in snap["outputs"]:
                for zone in output.get("zones", ()):
                    snap["_projection_time"] = position
                    level = _interpolate(zone["keys"], position)
                    if level is not None:
                        zone["level"] = level
                    acts = zone.pop("acts", ())
                    if acts:
                        output["_hasPictures" if only_pictures(zone, acts) else "_hasActs"] = True
                    if not acts or not zone["enabled"] or zone["mode"] == "mask" or snap["blackout"]:
                        continue
                    if "_hasCrossfades" not in output and any(act.get("crossfade") for act in acts):
                        output["_hasCrossfades"] = True
                    act = active_act(acts, position)
                    if act is None or (act["content"] == "base" and "_previous" not in act):
                        continue
                    act = copy.deepcopy(act)
                    previous = act.get("_previous")
                    if previous is not None and not self._resolve_zone_media(previous):
                        previous["content"] = "base"
                    if self._resolve_zone_media(act):
                        zone["_act"] = act
                    elif previous is not None:
                        zone["_act"] = previous
            if self._scenes.revision:
                snap["sceneRevision"] = self._scenes.revision
            transition = self._scenes.transition()
            if transition is not None:
                self._resolve_clip(transition["from"])
                self._resolve_layers(transition["from"], transition["from"].get("_layers"))
                snap["sceneTransition"] = transition
            self._snapshot_musical(snap)
            self._resolve_clip(snap)
            if self._clip_revision and snap.get("clip"):
                snap["_clip_revision"] = self._clip_revision
            return snap

    def _resolve_zone_media(self, act):
        if act["content"] != "video":
            return True
        path = self.media.resolve(act["media"]) if self.media is not None else None
        if path is None:
            return False
        act.update(path=str(path), seek=self._projection_seek)
        return True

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

    def morph_state(self):
        pos = self._morph_position
        pending = self._morph_pending
        return {
            "x": pos[0] if pos else 0.5,
            "y": pos[1] if pos else 0.5,
            "pending": {"x": pending[0], "y": pending[1]} if pending else None,
            "active": pos is not None or pending is not None,
        }

    @document_edit(skip=lambda _, cmd: isinstance(cmd, dict)
                   and cmd.get("action") in ("move", "release"))
    def morph(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            cfg = copy.deepcopy(self._doc.get("morph")) or validate_morph(PARAMS, {})
            if action == "capture":
                corner = cmd.get("corner")
                if not isinstance(corner, int) or isinstance(corner, bool) or corner < 0 or corner > 3:
                    raise ValueError("corner must be integer 0..3")
                name = cmd.get("name")
                if name is not None and (not isinstance(name, str) or not 0 < len(name.strip()) <= 64):
                    raise ValueError("name invalid")
                scene = cmd.get("scene")
                if scene is not None:
                    if not isinstance(scene, str):
                        raise ValueError("scene must be a string")
                    found = None
                    for s in self._doc["scenes"]:
                        if s["name"] == scene:
                            found = s
                            break
                    if found is None:
                        raise ValueError("scene not found: %r" % (scene,))
                    source = dict(self._doc["base"], **found["base"])
                else:
                    source = self._effective(self._current_position())
                values = {}
                for p in cfg["params"]:
                    if p in source:
                        values[p] = source[p]
                cfg["corners"][corner] = {
                    "name": name.strip() if name else None,
                    "values": values,
                }
                self._doc["morph"] = validate_morph(PARAMS, cfg)
                return self._state()
            if action == "clear":
                corner = cmd.get("corner")
                if not isinstance(corner, int) or isinstance(corner, bool) or corner < 0 or corner > 3:
                    raise ValueError("corner must be integer 0..3")
                cfg["corners"][corner] = None
                self._doc["morph"] = validate_morph(PARAMS, cfg)
                if not any(cfg["corners"]):
                    self._release_morph()
                return self._state()
            if action == "move":
                if not any(cfg["corners"]):
                    raise ValueError("Capture a look before moving the pad.")
                target = (point(cmd.get("x")), point(cmd.get("y")))
                if cfg["quantize"] == "beat":
                    self._tick_tempo()
                    cfg = self._doc.get("morph", cfg)
                if cfg["quantize"] == "beat" and self._tempo.enabled:
                    self._morph_pending = target
                else:
                    self._morph_position = target
                    self._morph_pending = None
                return self._state()
            if action == "release":
                self._release_morph()
                return self._state()
            if action == "configure":
                params = cmd.get("params")
                quantize = cmd.get("quantize")
                if params is None and quantize is None:
                    raise ValueError("configure requires params or quantize")
                new_cfg = cfg
                if params is not None:
                    new_cfg["params"] = validate_morph(PARAMS, {"params": params})["params"]
                    for corner in new_cfg["corners"]:
                        if corner:
                            corner["values"] = {k: v for k, v in corner["values"].items() if k in params}
                if quantize is not None:
                    new_cfg["quantize"] = quantize
                self._doc["morph"] = validate_morph(PARAMS, new_cfg)
                self._morph_pending = None
                return self._state()
            raise ValueError("unknown morph action: %r" % (action,))

    def _release_morph(self):
        self._morph_position = None
        self._morph_pending = None

    @document_edit(skip=lambda _, cmd: isinstance(cmd, dict) and cmd.get('action') == 'stage')
    def layers(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError('Specify a layer command.')
            action = cmd.get('action')
            if action == 'stage':
                layers = validate_layers(cmd.get('layers'), checked)
                self._scenes.stage_recipe({
                    'name': 'Layer Preview',
                    'shader': self._shader,
                    'base': self._effective(self._current_position()),
                    'fade': 0.4,
                    'layers': layers,
                })
                return self._state()
            if action == 'apply':
                layers = validate_layers(cmd.get('layers'), checked)
                current = self._scenes.state()['current']
                found = None
                for scene in self._doc.get('scenes', []):
                    if scene.get('name') == current:
                        found = scene
                        break
                if found is not None:
                    found['layers'] = layers
                    self._live_layers = layers
                else:
                    self._doc['layers'] = layers
                    self._live_layers = None
                return self._state()
            raise ValueError("Unknown layer command.")

    def _layer_stack(self):
        return self._live_layers if self._live_layers is not None else self._doc.get("layers")

    def _resolve_layers(self, snapshot, layers):
        if layers is None:
            return
        snapshot["_layers"] = copy.deepcopy(layers)
        if self.media is None:
            return
        for layer in snapshot["_layers"]:
            if layer["source"] != "live":
                continue
            clip = layer["params"].get("clip", snapshot.get("clip"))
            if clip:
                path = self.media.resolve(clip)
                if path is not None:
                    layer["_clip_path"] = str(path)

    def import_video_project(self, ident):
        if self.media is None:
            raise ValueError("Video Library not configured")
        doc, skipped = self.media.show_from_project(ident)
        with self._lock:
            doc["outputs"] = self._doc["outputs"]
            self.configure(doc)
            self._reset_live_show_state()
            self._scene_command({"action": "launch", "index": 0})
            return dict(self._state(), skippedCapture=skipped)

    def _network_state(self):
        netinfo, banner = getattr(self, "netinfo", None), getattr(self, "banner", None)
        return {"urls": netinfo.snapshot()["urls"] if netinfo else [],
                "banner": banner.state() if banner else {"visible": False}}

    def set_banner(self, visible):
        banner = getattr(self, "banner", None)
        if banner is None:
            raise ValueError("the connection banner is not available")
        banner.set(visible)
        return banner.state()

    def state(self):
        with self._lock:
            if self.walk is None:       # a revert of a trigger would be lost while nothing is applied
                self._triggers.tick()
            self._tick_tempo()
            self._tick_arrangement(self._current_position())
            self._tick_cycle()
            self._tick_play()
            return self._state()

    @document_edit(
        group=lambda _, patch: tuple(sorted(patch.keys() - LIVE_PARAMS)),
        skip=lambda _, patch: isinstance(patch, dict) and not (patch.keys() - LIVE_PARAMS),
    )
    def update(self, patch):
        with self._lock:
            if not isinstance(patch, dict):
                raise ValueError("patch must be a dict")
            for k, v in patch.items():
                checked(k, v)
            if "clip" in patch:
                # A second launch of the same clip must also restart a one-shot.
                self._clip_revision += 1
            for k, v in patch.items():
                if k in LIVE_PARAMS:
                    self._set_live(k, v)
                else:
                    if self._player.look is None:       # an instant look never edits the show under it
                        if k in self._moved and self._doc["base"].get(k) != checked(k, v):
                            self._moved = {key: was for key, was in self._moved.items() if key != k}
                        self._doc["base"][k] = checked(k, v)
                    self._overrides[k] = checked(k, v)
                    self._active_responses.pop(k, None)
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
            if self.walk is not None and source.startswith(HAND_SOURCES):
                self.walk_stop("A controller was used.")        # a hand on a controller wins
            self._tick_tempo()
            if source == "audio.bpm":
                self._tempo.audio(float(value))
            self._last_source = source
            self._seen[source] = (float(value), self._clock())
            if len(self._seen) > 256:
                self._seen.pop(next(iter(self._seen)))
            if self.walk is not None:       # getting the show ready: a sensor moves and launches nothing
                return {"ok": True}
            for b in self._input_bindings():
                if b["source"] != source:
                    continue
                param = b["param"]
                shaped = value
                if b.get("response"):
                    shaped = self._response_bank.update(key=(source, param), response=b["response"], value=value, now=self._clock() * 1000)
                    self._active_responses[param] = b
                else:
                    self._active_responses.pop(param, None)
                if param == "freeze":      # not an override: it is not part of the show
                    self._set_live(param, self._bound_value(b, shaped))
                    continue
                self._overrides[param] = self._bound_value(b, shaped)
                self._capture(param, self._overrides[param])
            self._feed_amiga(source, float(value))
            self._triggers.feed(source, float(value))
            self._pads.feed(source, float(value), event.get("launchpad", True))
            return {"ok": True}

    def _input_bindings(self):
        current = self._scenes.state()['current']
        scene = next((entry for entry in self._doc['scenes'] if entry['name'] == current), None)
        if not scene or 'bindings' not in scene:
            return list(self._doc.get('bindings', []))
        scene_bindings = scene['bindings']
        params = {b.get('param') for b in scene_bindings}
        global_bindings = [b for b in self._doc.get('bindings', []) if b.get('param') not in params]
        return global_bindings + list(scene_bindings)

    def _set_live(self, param, value):
        """Blackout and freeze: operator switches that are not part of the show."""
        if param == "blackout":
            self._blackout = value
            if value:
                self._scenes.auto.interrupt("blackout")
        else:
            self._freeze = bool(value)

    def _clock_running(self):
        return bool(self._tempo.enabled and self._tempo_sources.get("clock.running"))

    def _bar_fraction(self):
        if not self._tempo.enabled:
            return 0.0
        # Same tolerance as Tempo.advance: a launch on the boundary is at the start of the bar.
        return (self._tempo.musical_position / self._bar_length() + 1e-6) % 1

    def _tick_cycle(self):
        """Auto-cycle: launch the next cue when it is due. Runs with the renderer, not in the browser."""
        auto, cues = self._scenes.auto, self._doc["cues"]
        if not auto.on:
            return
        if self.game is not None and self.game.on:
            auto.restart()
            return
        if self._blackout or not cues:
            auto.stop()
        elif auto.due(self._clock_running()):
            if self._scene_command({"action": "launch", "index": self._scenes.next_index(cues)}):
                self._capture_scene(self._scenes.state()["current"])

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
        if bars > 0 and sources.get("clock.running"):
            self._scenes.auto.count_bars(bars)
        if beats and self._morph_pending is not None:
            self._morph_position, self._morph_pending = self._morph_pending, None
        self._tempo_overrides = {
            b["param"]: self._bound_value(b, sources[b["source"]])
            for b in self._input_bindings() if b["source"] in sources
        }
        now = self._clock()
        self._seen.update((source, (value, now)) for source, value in sources.items())
        for removed in self._tempo_sources.keys() - sources.keys():
            self._seen.pop(removed, None)
            self._triggers.feed(removed, 0.)
        previous, self._tempo_sources = self._tempo_sources, sources
        for offset in range(max(0, beats - 64), beats):
            self._triggers.on_beat()
            self._triggers.feed("clock.beat", 0.)
            self._triggers.feed("clock.beat", 1.)
        for _ in range(min(64, max(0, bars))):
            self._triggers.feed("clock.bar", 0.)
            self._triggers.feed("clock.bar", 1.)
        for source, value in sources.items():
            last = previous.get(source)
            if (source == "clock.beat" and beats) or (source == "clock.bar" and bars):
                last = 1.
            if last != value:
                self._feed_amiga(source, value)
                self._triggers.feed(source, value)
        self._advance_musical(bool(sources.get("clock.running")))

    @document_edit()
    def tempo(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("Indicates a tempo command")
            action = cmd.get("action")
            if action == "tap":
                self._doc["tempo"] = self._tempo.tap()
            elif action == "configure":
                config = validate_tempo(cmd.get("tempo"))
                self._tempo.configure(config)
                self._doc["tempo"] = config
                self._timecode.configure(config["timecode"])
                if not config["enabled"]:
                    self._triggers.clear_quantized()
                    if self._morph_pending is not None:
                        self._morph_position, self._morph_pending = self._morph_pending, None
            else:
                raise ValueError("Unknown tempo command")
            self._tick_tempo()
            return self._state()

    def midi_clock(self, payload):
        """Accept an ordered batch from the local MIDI hub using its monotonic clock."""
        if not isinstance(payload, dict) or set(payload) != {"events"}:
            raise ValueError("Expected a batch of MIDI clock events.")
        events = payload["events"]
        if not isinstance(events, list) or not 1 <= len(events) <= 256:
            raise ValueError("MIDI clock batches must contain 1–256 events.")
        parsed = []
        for event in events:
            if not isinstance(event, dict):
                raise ValueError("Each MIDI clock event must be an object.")
            kind, at, port = event.get("kind"), event.get("at"), event.get("port")
            if kind not in MIDI_EVENTS or not isinstance(port, str) or not re.fullmatch(r"[0-9]{1,3}:[0-9]{1,3}", port):
                raise ValueError("Invalid MIDI clock event or port.")
            if isinstance(at, bool) or not isinstance(at, (int, float)) or not 0 <= at <= 1e12:
                raise ValueError("MIDI clock event time must be a finite monotonic timestamp.")
            value = event.get("value")
            if kind == "position":
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 16384:
                    raise ValueError("MIDI Song Position Pointer must be 0–16383.")
            elif value is not None:
                raise ValueError("Only a Song Position Pointer carries a position value.")
            if parsed and at < parsed[-1][1]:
                raise ValueError("MIDI clock events must be in timestamp order.")
            parsed.append((kind, at, value, port))

        with self._lock:
            now = self._clock()
            count = 0
            for kind, at, value, port in parsed:
                if not now - 2 <= at <= now + .1:
                    continue
                if kind != "clock" and self._tempo.config["mode"] == "midi":
                    self._tick_tempo()
                count += self._tempo.midi_event(kind, at, value, port)
            if count and self._tempo.config["mode"] == "midi":
                self._tick_tempo()
            return {"ok": True, "applied": count}

    def link(self, sample):
        """Apply an external tempo sample. Samples never create history entries."""
        with self._lock:
            if not isinstance(sample, dict) or "bpm" not in sample or "beat" not in sample:
                raise ValueError("link sample needs bpm and beat, optionally peers")
            if set(sample) - {"bpm", "beat", "peers"}:
                raise ValueError("link sample needs bpm and beat, optionally peers")
            applied = self._tempo.link(sample["bpm"], sample["beat"], sample.get("peers", 0))
            self._tick_tempo()
            return {"ok": True, "applied": applied, "lock": self._tempo.status()["lock"]}

    def timecode(self, sample):
        """Apply an external timecode sample. Samples never create history entries; on timecode loss the timeline free-wheels and the next sample re-seeks."""
        with self._lock:
            if not isinstance(sample, dict) or "seconds" not in sample:
                raise ValueError("timecode sample needs seconds, optionally running")
            if set(sample) - {"seconds", "running"}:
                raise ValueError("timecode sample needs seconds, optionally running")
            decision = self._timecode.sample(sample["seconds"], sample.get("running", True), self._current_position())
            if decision is None:
                return {"ok": True, "applied": False, "lock": self._timecode.status()["lock"]}
            if decision["seek"] is not None:
                self.transport({"action": "seek", "position": decision["seek"]})
            if decision["playing"] is True and not self._playing and self._current_position() < self._doc["duration"]:
                self.transport({"action": "play"})
            elif decision["playing"] is False and self._playing:
                self.transport({"action": "pause"})
            return {"ok": True, "applied": True, "lock": self._timecode.status()["lock"]}

    def transport(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action == "stop":
                self._arrangement_seek = True
            if action == "play":
                self._zone_calibration = None
                self._clear_zone_cue_hold()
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
                self._song_key = None
                self._song_lyric = False
                return self._state()
            elif action == "resume":      # let the timeline move again what a launched scene is holding
                held = self._held_state()
                if held:
                    for key in held["params"]:
                        del self._overrides[key]
                    self._held = None
            elif action == "pause":
                self._position = self._current_position()
                self._playing = False
                self._song_key = None
                self._song_lyric = False
            elif action == "stop":
                self._clear_zone_cue_hold()
                self._position = 0.0
                self._projection_seek += 1
                self._playing = False
                self._overrides = {}
                self._song_key = None
                self._song_lyric = False
            elif action == "seek":
                pos = cmd.get("position", 0.0)
                if not isinstance(pos, (int, float)) or isinstance(pos, bool):
                    raise ValueError("position must be a number")
                if not (pos == pos and pos != float('inf') and pos != float('-inf')):
                    raise ValueError("position must be finite")
                self._seek_position(pos)
            else:
                raise ValueError("unknown transport action: %r" % action)
            return self._state()

    def _seek_position(self, position):
        self._clear_zone_cue_hold()
        self._arrangement_seek = True
        self._position = float(max(0.0, min(position, self._doc["duration"])))
        self._projection_seek += 1
        if self._playing:
            self._anchor = self._clock() - self._position
        self._overrides = {}
        self._song_key = None
        self._song_lyric = False

    def _sync_zone_cues(self, previous):
        cues = self._doc.get("projectionCues", [])
        ids = {cue["id"] for cue in cues}
        if self._last_zone_cue not in ids:
            self._last_zone_cue = None
        if not previous:
            self._armed_zone_cue = cues[0]["id"] if cues else None
        elif self._armed_zone_cue is not None and self._armed_zone_cue not in ids:
            time = next((cue["time"] for cue in previous if cue["id"] == self._armed_zone_cue), 0)
            self._armed_zone_cue = next((cue["id"] for cue in cues if cue["time"] >= time), None)

    def _reset_zone_cues(self):
        self._clear_zone_cue_hold()
        self._last_zone_cue = None
        self._sync_zone_cues([])

    def _clear_zone_cue_hold(self):
        self._zone_cue_hold_at = None
        self._zone_cue_holding = False

    def _zone_cue_blocked(self):
        if self._follows_midi():
            return "The show follows external MIDI clock."
        if self._timecode.status()["lock"] == "locked":
            return "The show follows external timecode."
        return None

    @document_edit(skip=lambda _, command: isinstance(command, dict) and command.get("action") in ("arm", "go"))
    def zone_cue(self, command):
        with self._lock:
            action = command.get("action") if isinstance(command, dict) else None
            fields = {
                "add": {"name", "time"}, "edit": {"id", "name", "time"},
                "remove": {"id"}, "arm": {"id"}, "go": {"id"}, "hold": {"enabled"},
            }
            if not isinstance(action, str) or action not in fields or command.keys() - fields[action] - {"action"}:
                raise ValueError("Invalid projection cue command.")
            cues = self._doc.get("projectionCues", [])
            ident = command.get("id")
            index = next((index for index, cue in enumerate(cues) if cue["id"] == ident), None)
            if action not in ("add", "hold") and index is None:
                raise ValueError("Projection cue not found.")

            if action == "hold":
                enabled = command.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("Projection cue hold must be true or false.")
                if enabled:
                    self._doc.pop("projectionCueHold", None)
                else:
                    self._doc["projectionCueHold"] = False
                    self._clear_zone_cue_hold()
            elif action == "arm":
                self._armed_zone_cue = ident
            elif action == "go":
                if ident != self._armed_zone_cue:
                    raise ValueError("The armed cue changed. Use the current GO button.")
                blocked = self._zone_cue_blocked()
                if blocked:
                    raise ValueError(blocked)
                self._zone_calibration = None
                start = cues[index]["time"]
                self._playing = True
                self._seek_position(start)
                if self._doc.get("projectionCueHold", True):
                    self._zone_cue_hold_at = next(
                        (cue["time"] for cue in cues[index + 1:] if cue["time"] > start),
                        self._doc["duration"],
                    )
                self._last_zone_cue = ident
                self._armed_zone_cue = cues[index + 1]["id"] if index + 1 < len(cues) else None
            else:
                result = list(cues)
                if action == "add":
                    time = self._current_position() if "time" not in command else command["time"]
                    result.append({"id": uuid4().hex, "name": command.get("name", f"Cue {len(cues) + 1}"), "time": time})
                elif action == "edit":
                    result[index] = {**result[index], **{key: command[key] for key in ("name", "time") if key in command}}
                else:
                    del result[index]
                validated = validate_zone_cues(result, self._doc["duration"])
                if validated:
                    self._doc["projectionCues"] = validated
                else:
                    self._doc.pop("projectionCues", None)
                self._sync_zone_cues(cues)
            return self._state()

    @document_edit()
    def configure(self, doc):
        with self._lock:
            new_doc = validate(doc)
            if new_doc["cues"] != self._doc["cues"] or _scene_looks(new_doc["scenes"]) != _scene_looks(self._doc["scenes"]):
                self._scenes.reset()
                self._live_layers = None
                self._release_morph()
            if new_doc.get("layers") != self._doc.get("layers"):
                self._live_layers = None
            if new_doc.get("morph") != self._doc.get("morph"):
                self._release_morph()
            pos = self._current_position()
            playing = self._playing
            blackout = self._blackout
            previous = self._doc.get("performance") or {}
            previous_zone_cues = self._doc.get("projectionCues", [])
            self._doc = new_doc
            self._sync_zone_cues(previous_zone_cues)
            self._reconfigure_musical(previous)
            # An instant look is made of overrides: editing the show under it does not take it down.
            self._overrides = {} if self._player.look is None else {
                key: value for key, value in self._overrides.items() if not key.startswith("outputs.")}
            self._blackout = blackout
            self._song_key = None
            self._song_lyric = False
            dur = self._doc["duration"]
            self._position = min(pos, dur)
            if playing:
                self._anchor = self._clock() - self._position
            self._sync_triggers()
            if not self._doc.get("projectionCueHold", True) or self._zone_cue_blocked():
                self._clear_zone_cue_hold()
            return self._state()

    # --- knob movement recording (ENHANCEMENTS 3.1) ---

    def _capture(self, param, value):
        rec = self._rec
        if rec is None or not self._playing or param not in PARAMS or param in LIVE_PARAMS:
            return
        if rec["params"] is not None and param not in rec["params"]:
            return
        t = self._current_position()
        if t >= rec["t0"]:      # the recorded before a loop turn is discarded
            rec["recorder"].capture(t, param, value)

    def _capture_scene(self, name):
        """Record a scene take marker while a recording is active.

        Markers are stored separately from lyric markers in rec["scenes"] as
        {time, name, scene}. Times are quantized to the recorder's grid at
        build time; here we keep raw positions and dedupe on merge.
        """
        rec = self._rec
        if rec is None or not self._playing or not self._doc.get("song"):
            return
        t = self._current_position()
        if t < rec["t0"]:      # the recorded before a loop turn is discarded
            return
        rec.setdefault("scenes", []).append({"time": t, "name": name, "scene": name})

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
                    raise ValueError("Press play before recording")
                params = cmd.get("params")
                if params is not None:
                    if (not isinstance(params, list) or not params
                            or any(p not in PARAMS for p in params)):
                        raise ValueError("params must be a list of valid parameters")
                    params = set(params)
                self._rec = {"recorder": recorder.Recorder(), "t0": self._current_position(),
                             "params": params}
            elif action == "cancel":
                self._rec = None
            elif action == "stop":
                rec = self._rec
                if rec is None:
                    raise ValueError("No recording in progress")
                grid = cmd.get("grid", 0)
                if isinstance(grid, bool) or not isinstance(grid, (int, float)) or not 0 <= grid <= 16:
                    raise ValueError("grid must be between 0 and 16 pulses")
                self._rec = None
                dur = self._doc["duration"]
                t1 = self._current_position() if self._playing else self._position
                if t1 < rec["t0"]:      # the loop went around: it is recorded until the end
                    t1 = dur
                bpm = self._tempo.status().get("bpm")
                built = rec["recorder"].build(dur, bpm=bpm, grid=grid)
                takes = rec.get("scenes") or []
                if built or takes:
                    new_doc = copy.deepcopy(self._doc)
                    if built:
                        new_doc["tracks"] = recorder.merge(self._doc["tracks"], built, rec["t0"], t1)
                    if takes and new_doc.get("song"):
                        new_doc["song"] = merge_takes(new_doc["song"], takes, dur)
                    self._doc = validate(new_doc)
                    self._sync_triggers()
            else:
                raise ValueError("Unknown recording command")
            return self._state()

    def confidence(self):
        with self._lock:
            status = rundown_status(
                self._doc.get('event'),
                self._doc['scenes'],
                self._doc['cues'],
                self._scenes.state(),
                self._clock(),
                self._scene_entered_at
            )
            scene_state = self._scenes.state()
            status['blackout'] = self._blackout
            status['cue'] = scene_state.get('cue', 0)
            status['cueCount'] = len(self._doc['cues'])
            warnings = []
            if self._doc.get("event"):
                from portable_show import _collect_clip_names
                for clip in _collect_clip_names(self._doc):
                    if self.media is None or self.media.resolve(clip) is None:
                        warnings.append(f"Missing clip: {clip}")
                if self._render and self._render.get("error"):
                    warnings.append("Render source error")
            status["warnings"] = warnings
            next_notes = (self._doc.get('event') or {}).get('notes', {}).get(status['next'])
            if next_notes:
                status['nextNotes'] = next_notes
            return status

    def _scene_command(self, cmd):
        current = self._effective(self._current_position())
        layers = self._layer_stack()
        action = cmd.get("action") if isinstance(cmd, dict) else None
        if action in ("launch", "next", "previous", "take"):
            self._snapshot_musical(current)
        elif layers is not None:
            current["_layers"] = copy.deepcopy(layers)
        scene = self._scenes.command(cmd, self._doc, self._shader, current)
        if action == "auto":
            self._scenes.auto.restart(self._bar_fraction())
            if self._scenes.auto.on:
                self._player.stop_autopilot()       # one pilot at a time
        if scene is not None:
            self._player.leave()
            self._scenes.auto.restart(self._bar_fraction())     # any launch restarts the interval
            self._musical.clip_play.clear()
            self._shader = scene["shader"]
            self._live_layers = scene.get("layers")
            self._release_morph()
            self._launch_base(scene["base"])
            self._overrides = dict(scene["base"])
            self._overlay_scene(scene)
            self._held = (scene["name"], self._overrides, False)      # name, its values, launched by the timeline
            self._active_responses = {}
            self._response_bank.clear()
            self._revert.clear()
            # The LFOs of the scene left behind would last one more frame when the timeline or auto-cycle
            # launches: a picture nobody asked for, and on the Pi one more program to build.
            self._tempo_overrides = {b["param"]: self._bound_value(b, self._tempo_sources[b["source"]])
                                     for b in self._input_bindings() if b["source"] in self._tempo_sources}
            self._scene_entered_at = self._clock()
            cue = (self._doc.get("amiga") or {}).get("scenes", {}).get(scene["name"])
            if cue and self.amiga is not None:
                self.amiga.cue(cue)
        return scene is not None

    def _feed_amiga(self, source, value):
        if self.walk is not None:
            return
        links = (self._doc.get("amiga") or {}).get("links")
        if links and self.amiga is not None:
            self.amiga.feed(links, source, value)

    @document_edit()
    def set_amiga(self, config):
        """What the show asks of the Amiga: a cue per scene, and links from the inputs to its controls."""
        with self._lock:
            config = validate_amiga(config, source_ok)
            names = {scene["name"] for scene in self._doc["scenes"]}
            config["scenes"] = {name: cue for name, cue in config["scenes"].items() if name in names}
            if config["scenes"] or config["links"]:
                self._doc["amiga"] = config
            else:
                self._doc.pop("amiga", None)
            return self._state()

    @document_edit(skip=lambda _, cmd: isinstance(cmd, dict)
                   and cmd.get("action") in ("launch", "next", "previous", "stage", "take", "clear_stage", "auto"))
    def scene(self, cmd):
        with self._lock:
            if isinstance(cmd, dict) and cmd.get("action") == "auto":
                if cmd.get("on") is True and self._blackout:
                    raise ValueError("Turn blackout off before starting auto-cycle.")
                self._tick_tempo()
            ok = self._scene_command(cmd)
            if isinstance(cmd, dict) and cmd.get("action") == "rename":
                self._triggers.configure(self._doc["triggers"])
                self._pads.configure(self._doc.get("launchpad", default_launchpad()))
            if ok and isinstance(cmd, dict) and cmd.get("action") in ("launch", "next", "previous", "take"):
                name = self._scenes.state().get("current")
                if any(scene["name"] == name for scene in self._doc["scenes"]):
                    self._capture_scene(name)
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
                        doc = compact_show(copy.deepcopy(self._doc))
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
                    doc = validate(copy.deepcopy(self._memory[safe]))
                else:
                    path = os.path.join(self._data, safe + ".json")
                    if os.path.islink(path) or not os.path.isfile(path):
                        raise ValueError("project path is not a regular file")
                    with open(path, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    doc = validate(raw)
                self._open_document(doc)
            else:
                raise ValueError("unknown project action: %r" % action)
            self._mark_saved()
            return self._state()

    def _open_document(self, doc):
        """Replace the show on screen; whatever was live in the previous one is dropped."""
        self._doc = doc
        self._moved, self._overlay_moved = {}, None
        self._zone_calibration = None
        self._reset_live_show_state()
        self._scenes.reset()
        self._reset_zone_cues()
        self._reset_musical()
        self._live_layers = None
        self._release_morph()
        self._position = 0.0
        self._playing = False
        self._overrides = {}
        self._last_source = None
        self._sync_triggers()

    @document_edit()
    def set_shader(self, shader_id):
        with self._lock:
            if not isinstance(shader_id, str):
                raise ValueError("id must be a string")
            if not shader_id:
                raise ValueError("id must be non-empty")
            self._shader = shader_id
            self._player.leave()
            return self._state()

    @document_edit()
    def set_triggers(self, rules):
        with self._lock:
            probe = Triggers()
            probe.configure(rules)      # ValueError if it is invalid: nothing is touched
            self._doc["triggers"] = probe.rules()
            self._sync_triggers()
            return self._state()

    @document_edit()
    def set_launchpad(self, cfg):
        with self._lock:
            self._pads.configure(cfg)       # ValueError if invalid: nothing is touched
            if cfg is None:
                self._doc.pop("launchpad", None)    # back to the default map, which follows the device
            else:
                self._doc["launchpad"] = self._pads.config()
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

    @document_edit(skip=lambda _, cmd: isinstance(cmd, dict) and cmd.get("action") in ("save", "save-mapping"))
    def venue(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action in ("save-mapping", "apply-mapping"):
                name = cmd.get("name")
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("Mapping name must be non-empty")
                name = name.strip()
                if action == "save-mapping":
                    self._mappings.save(name, self._doc["outputs"])
                    return self._state()
                template = self._mappings.load(name)
                self._doc["outputs"], result = apply_mapping(self._doc["outputs"], template["outputs"],
                                                             enable=cmd.get("enable") is True)
                return dict(self._state(), mappingResult=result)
            if action == "save":
                name = cmd.get("name")
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("name must be non-empty")
                self._venues.save(name.strip(), self._doc["outputs"])
                return self._state()
            if action == "load":
                name = cmd.get("name")
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("name must be non-empty")
                profile = self._venues.load(name.strip())
                self._doc["outputs"] = copy.deepcopy(profile["outputs"])
                self._zone_calibration = None
                self._overrides = {k: v for k, v in self._overrides.items() if not k.startswith("outputs.")}
                self._tempo_overrides = {k: v for k, v in self._tempo_overrides.items() if not k.startswith("outputs.")}
                self._reindex_output_bindings()
                return self._state()
            raise ValueError("Unknown venue action")

    @document_edit(group=lambda _, cmd: _gesture(cmd),
                   skip=lambda _, cmd: isinstance(cmd, dict) and cmd.get("action") in ("kits", "save"))
    def facade(self, cmd):
        """Looks fitted to the traced surfaces of a facade, and nudging all of them at once (facade_kits)."""
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action == "kits":
                return {"kits": facade_kits.catalogue()}
            if action == "save":
                name = cmd.get("name")
                self.venue({"action": "save-mapping", "name": name})
                return {"saved": name.strip(), "mappings": self._mappings.list()}
            if action not in ("apply", "adjust"):
                raise ValueError("The facade action must be kits, apply, adjust or save.")
            index = cmd.get("index", 0)
            if type(index) is not int or not 0 <= index < len(self._doc["outputs"]):
                raise ValueError("Select a valid output.")
            # The corner pin of each position of the zones, so that undo and redo also bring back their pin.
            pins = self.__dict__.setdefault("_facade_pins", {})
            size = self._performance or {}
            aspect = size.get("projectionWidth", 16) / size.get("projectionHeight", 9)
            if action == "adjust":
                output = self._doc["outputs"][index]
                before = output.get("zones", [])
                zones, pin = facade_kits.adjust(before, cmd, pins.get((index, facade_kits.shape_key(before))), aspect)
                self._doc["outputs"][index] = _validate_output(dict(output, zones=zones), index)
                key = index, facade_kits.shape_key(self._doc["outputs"][index]["zones"])
                pins.pop(key, None)
                pins[key] = pin
                while len(pins) > 300:
                    del pins[next(iter(pins))]
                return {"zones": len(zones)}
            zones, scenes = facade_kits.build(cmd.get("kit"), cmd.get("surfaces"), aspect)
            self._doc = validate(facade_kits.new_show(self._doc, index, zones, scenes))
            pins.pop((index, facade_kits.shape_key(self._doc["outputs"][index]["zones"])), None)
            self._reset_zone_cues()
            self._reset_musical()
            self._live_layers = None
            self._release_morph()
            self._reset_live_show_state()
            self._scenes.reset()
            self._blackout = False
            self._sync_triggers()
            self.transport({"action": "stop"})      # from the start, and playing: zones move with the playhead
            self.transport({"action": "play"})
            self._scene_command({"action": "launch", "index": 0})
            self._scene_command({"action": "auto", "on": True, "unit": "seconds",
                                 "interval": facade_kits.INTERVAL})
            return {"zones": len(zones), "scenes": [scene["name"] for scene in self._doc["scenes"]],
                    "cues": list(self._doc["cues"])}

    def _zone_calibration_state(self):
        selection = self._zone_calibration
        if selection is None:
            return None
        output_index, zone_index, output_name, name = selection
        outputs = self._doc["outputs"]
        if output_index < len(outputs):
            output = outputs[output_index]
            zones = output.get("zones", ())
            matches = zone_index in ("frame", "markers") or (
                zone_index < len(zones) and zones[zone_index]["name"] == name)
            if output["enabled"] and output["name"] == output_name and matches:
                return {"output": output_index, "zone": zone_index, "name": name}
        self._zone_calibration = None
        return None

    def _set_zone_calibration(self, cmd):
        if "zone" in cmd and cmd["zone"] is None:
            self._zone_calibration = None
            return
        index, zone = cmd.get("index"), cmd.get("zone")
        outputs = self._doc["outputs"]
        if type(index) is not int or not 0 <= index < len(outputs):
            raise ValueError("Select a valid output for the zone chart")
        output = outputs[index]
        zones = output.get("zones", ())
        if output["enabled"] and zone in ("frame", "markers"):
            label = "Photo frame" if zone == "frame" else "Marker chart"
            self._zone_calibration = (index, zone, output["name"], label)
            return
        if not output["enabled"] or type(zone) is not int or not 0 <= zone < len(zones):
            raise ValueError("Select a zone on an enabled output")
        self._zone_calibration = (index, zone, output["name"], zones[zone]["name"])

    @document_edit(group=lambda _, cmd: _gesture(cmd),
                   skip=lambda _, cmd: isinstance(cmd, dict) and cmd.get("action") == "calibrate")
    def output(self, cmd):
        with self._lock:
            if not isinstance(cmd, dict):
                raise ValueError("cmd must be a dict")
            action = cmd.get("action")
            if action == "calibrate":
                self._set_zone_calibration(cmd)
            elif action == "set":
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
                updated = _validate_output(merged, index)
                active = self._zone_calibration
                if active is not None and active[0] == index:
                    if len(updated.get("zones", ())) < len(self._doc["outputs"][index].get("zones", ())):
                        self._zone_calibration = None
                self._doc["outputs"][index] = updated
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
                self._zone_calibration = None
                self._reindex_output_bindings(index)
            elif action == "reset":
                self._doc["outputs"] = [_default_output()]
                self._zone_calibration = None
                self._reindex_output_bindings()
            else:
                raise ValueError("unknown output action: %r" % action)
            return self._state()

    @document_edit()
    def stage_demo(self, name):
        with self._lock:
            if not isinstance(name, str) or name not in self._demo_names():
                raise ValueError("unknown demo")
            base = os.path.dirname(os.path.abspath(__file__))
            path = os.path.join(base, "demos", name + ".json")
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            doc = validate(raw)
            if doc["cues"]:
                scene = next((entry for entry in doc["scenes"] if entry["name"] == doc["cues"][0]), None)
            else:
                scene = doc["scenes"][0] if doc["scenes"] else None
            if scene is None:
                scene = {"name": doc["name"], "base": doc["base"], "shader": raw.get("shader", "neon"), "fade": 0.4}
            if "layers" not in scene and "layers" in doc:
                scene = dict(scene, layers=doc["layers"])
            self._scenes.stage_recipe(scene)
            return self._state()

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
        self._moved, self._overlay_moved = {}, None
        self._reset_zone_cues()
        self._projection_seek += 1
        self._zone_calibration = None
        self._reset_musical()
        self._live_layers = None
        self._release_morph()
        self._reset_live_show_state()
        self._scenes.reset()
        self._position = 0.0
        self._playing = False
        self._overrides = {}
        self._song_key = None
        self._song_lyric = False
        self._sync_triggers()
        if self._doc["cues"]:
            self._scene_command({"action": "launch", "index": 0})
        self._mark_saved()
        return self._state()

    def _reset_live_show_state(self):
        """A show is never loaded frozen or auto-cycling."""
        self._freeze = False
        self._scenes.auto.stop()
        self._player.leave()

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
            if self.walk is not None:       # triggers stand still while the show is being got ready
                return
            try:
                rule = action.get("rule")
                t = action.get("type")
                if (self.creatures is not None and rule == "pad"       # a hand on a pad wins over a creatures' world
                        and creatures_launches(t, action.get("command"))):
                    self.creatures.launched()
                if t == "set":
                    param = action["param"]
                    value = action["value"]
                    if param in LIVE_PARAMS:  # not an override: the output stage reads the flag directly
                        self._set_live(param, checked(param, value))
                    else:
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
                elif t == "amiga":
                    if self.amiga is not None:
                        self.amiga.cue({"effect": action["effect"]})
                elif t == "play":
                    self._play_command(action["command"])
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
