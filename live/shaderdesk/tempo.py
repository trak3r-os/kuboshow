import math
from statistics import median

from midi_clock import MidiClock
from timecode import validate_timecode

VALID_WAVES = {"sine", "triangle", "ramp", "random"}
VALID_MODES = {"manual", "audio", "link", "midi"}
PHRASE_BARS = (1, 2, 4, 8, 16)


def validate_tempo(raw):
    if not isinstance(raw, dict):
        raise ValueError("configuración debe ser un diccionario")
    allowed = {"enabled", "mode", "bpm", "lfos", "timecode"}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError("campos desconocidos: " + ", ".join(sorted(unknown)))

    enabled = raw.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("enabled debe ser booleano")

    mode = raw.get("mode", "manual")
    if not isinstance(mode, str) or mode not in VALID_MODES:
        raise ValueError("mode must be manual, audio, link, or midi")

    bpm = raw.get("bpm", 120)
    if isinstance(bpm, bool) or not isinstance(bpm, (int, float)):
        raise ValueError("bpm debe ser número")
    if not 40 <= bpm <= 240:
        raise ValueError("bpm debe estar entre 40 y 240")

    lfos_raw = raw.get("lfos", [])
    if not isinstance(lfos_raw, list) or len(lfos_raw) > 4:
        raise ValueError("Se admiten hasta cuatro LFO.")
    lfos = []
    seen_ids = set()
    for item in lfos_raw:
        if not isinstance(item, dict):
            raise ValueError("cada lfo debe ser diccionario")
        if set(item) - {"id", "wave", "beats"}:
            raise ValueError("campos desconocidos en lfo")
        lid = item.get("id")
        if isinstance(lid, bool) or not isinstance(lid, int) or lid < 1 or lid > 4:
            raise ValueError("id de lfo debe ser entero 1..4")
        if lid in seen_ids:
            raise ValueError("id de lfo duplicado")
        seen_ids.add(lid)
        wave = item.get("wave")
        if not isinstance(wave, str) or wave not in VALID_WAVES:
            raise ValueError("wave inválida")
        beats = item.get("beats")
        if isinstance(beats, bool) or not isinstance(beats, (int, float)):
            raise ValueError("beats debe ser número")
        if not .125 <= beats <= 64:
            raise ValueError("beats debe estar entre 0.125 y 64")
        lfos.append({"id": lid, "wave": wave, "beats": beats})

    timecode = validate_timecode(raw.get("timecode", {}))

    return {"enabled": enabled, "mode": mode, "bpm": float(bpm), "lfos": lfos,
            "timecode": timecode}


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class Tempo:
    """Reloj estable en pulsos, con el instante de cada lectura de audio."""

    LINK_TIMEOUT = 2.0

    def __init__(self, clock):
        self._clock = clock
        self.config = validate_tempo({})
        self._phase = 0.0
        self._reported = 0
        self._last = clock()
        self._audio_bpm = self._audio_until = 0.0
        self._tap_times = []
        self._link_bpm = 0.0
        self._link_until = 0.0
        self._link_locked = False
        self._link_peers = 0
        self._silent_beat = None
        self._midi = MidiClock()
        self.bar_length = 4.0
        self._reported_bar = 0
        self.epoch = 0

    @property
    def enabled(self):
        return self.config["enabled"]

    @property
    def musical_position(self):
        return self._phase

    def set_meter(self, bar_length):
        if self.bar_length != bar_length:
            self.bar_length = bar_length
            self._reported_bar = math.floor(self._phase / bar_length + 1e-9)
            self.epoch += 1

    def _link_active(self):
        return self.enabled and self.config["mode"] == "link"

    def _check_link_lost(self, now):
        if self._link_locked and now >= self._link_until:
            self._link_locked = False
            self._silent_beat = None

    def _integrate(self, now):
        if self.enabled and self.config["mode"] != "midi" and now > self._last:
            manual = self.config["bpm"]
            interval = now - self._last
            audio = 0.0
            if self.config["mode"] == "audio":
                audio = max(0.0, min(now, self._audio_until) - self._last)
            link = 0.0
            if self._link_locked:
                link = max(0.0, min(now, self._link_until) - self._last)
            self._phase += ((interval - audio - link) * manual + audio * self._audio_bpm
                            + link * self._link_bpm) / 60
        self._last = max(self._last, now)
        self._check_link_lost(now)

    def configure(self, config):
        cfg = validate_tempo(config)
        if cfg == self.config:
            return
        self._integrate(self._clock())
        if not cfg["enabled"] or not self.enabled:
            self._phase, self._reported, self._reported_bar = 0.0, 0, 0
            self.epoch += 1
        if not (cfg["enabled"] and cfg["mode"] == "link"):
            self._link_locked = False
            self._link_until = 0.0
            self._silent_beat = None
        if self.config["mode"] != cfg["mode"] and "midi" in (self.config["mode"], cfg["mode"]):
            self._phase, self._reported, self._reported_bar = 0.0, 0, 0
            self.epoch += 1
        self.config = cfg
        if cfg["mode"] == "midi" and cfg["enabled"]:
            self._sync_midi_phase(resync=True)
        self._tap_times.clear()

    def tap(self):
        now = self._clock()
        self._integrate(now)
        if self._tap_times and not .25 <= now - self._tap_times[-1] <= 1.5:
            self._tap_times.clear()
        self._tap_times = (self._tap_times + [now])[-6:]
        bpm = self.config["bpm"]
        if len(self._tap_times) > 1:
            bpm = max(40, min(240, 60 / median(
                b - a for a, b in zip(self._tap_times, self._tap_times[1:])
            )))
        self.config = dict(self.config, enabled=True, mode="manual", bpm=bpm)
        self._phase = float(max(self._reported, round(self._phase)))
        self.epoch += 1
        self._link_locked = False
        self._link_until = 0.0
        self._silent_beat = None
        return dict(self.config)

    def audio(self, value):
        now = self._clock()
        self._integrate(now)
        self._audio_bpm = 60 + 120 * value
        self._audio_until = now + 2

    def link(self, bpm, beat, peers=0):
        if not _finite(bpm) or not 20 <= bpm <= 999:
            raise ValueError("link bpm must be a finite number in 20..999")
        if not _finite(beat):
            raise ValueError("link beat must be a finite number")
        if isinstance(peers, bool) or not isinstance(peers, int) or peers < 0:
            raise ValueError("link peers must be a non-negative integer")
        if not self._link_active():
            return False

        now = self._clock()
        self._integrate(now)
        self._check_link_lost(now)

        if not self._link_locked:
            self._phase = beat
            self._reported = math.floor(beat + 1e-9)
            self._silent_beat = self._reported
            self._reported_bar = math.floor(beat / self.bar_length + 1e-9)
            self.epoch += 1
        else:
            predicted = self._phase + (now - self._last) * self._link_bpm / 60
            error = beat - predicted
            if abs(error) > 1:
                self._phase = beat
                self._reported = math.floor(beat + 1e-9)
                self._silent_beat = self._reported
                self._reported_bar = math.floor(beat / self.bar_length + 1e-9)
                self.epoch += 1
            else:
                self._phase = max(beat, float(self._reported))
        self._link_bpm = float(bpm)
        self._link_until = now + self.LINK_TIMEOUT
        self._link_locked = True
        self._link_peers = peers
        return True

    def midi_event(self, kind, at, value=None, port="20:0"):
        previous_port = self._midi.port
        if not self._midi.event(kind, at, value, port):
            return False
        if self.enabled and self.config["mode"] == "midi":
            self._sync_midi_phase(resync=kind in ("start", "position") or port != previous_port)
        return True

    def _sync_midi_phase(self, *, resync):
        self._phase = self._midi.phase
        if resync:
            self._reported = math.floor(self._phase)
            self._reported_bar = math.floor(self._phase / self.bar_length + 1e-9)
            self._silent_beat = self._reported
            self.epoch += 1

    def advance(self):
        if not self.enabled:
            return 0, 0, {}
        now = self._clock()
        self._integrate(now)
        beat = math.floor(self._phase + 1e-9)
        running = self.config["mode"] != "midi" or self._midi.running(now)
        pulse = running and beat > 0 and self._phase - beat < .12 and beat != self._silent_beat
        bar = math.floor(self._phase / self.bar_length + 1e-9)
        bar_pulse = running and bar != 0 and self._phase - bar * self.bar_length < .12
        if self._silent_beat == beat:
            bar_pulse = False
        sources = {"clock.beat": float(pulse), "clock.bar": float(bar_pulse)}
        sources["clock.running"] = float(running)
        bpm = self._bpm(now)
        sources["clock.bpm"] = max(0.0, min(1.0, (bpm - 40) / 200))
        for bars in PHRASE_BARS:
            length = self.bar_length * bars
            sources[f"clock.phase.{bars}"] = self._phase % length / length
        for lfo in self.config["lfos"]:
            cycle, phase = divmod(self._phase / lfo["beats"], 1)
            wave = lfo["wave"]
            if wave == "sine":
                value = .5 + .5 * math.sin(math.tau * phase)
            elif wave == "triangle":
                value = 1 - abs(2 * phase - 1)
            elif wave == "ramp":
                value = phase
            else:
                seed = (int(cycle) * 2654435761 + lfo["id"] * 7919) & 0xffffffff
                value = (seed ^ (seed >> 16)) / 0xffffffff
            sources["lfo." + str(lfo["id"])] = value
        previous, self._reported = self._reported, beat
        previous_bar, self._reported_bar = self._reported_bar, bar
        return beat - previous, bar - previous_bar, sources

    def _bpm(self, now):
        if self.config["mode"] == "midi" and self._midi.bpm is not None:
            return self._midi.bpm
        if self.config["mode"] == "audio" and now < self._audio_until:
            return self._audio_bpm
        if self._link_locked:
            return self._link_bpm
        return self.config["bpm"]

    def status(self):
        now = self._clock()
        self._check_link_lost(now)
        bpm = self._bpm(now)
        source = "manual"
        if self.config["mode"] == "audio" and now < self._audio_until:
            source = "audio"
        if self._link_locked:
            source = "link"
        if not self._link_active():
            lock = "off"
        elif not self._link_locked:
            lock = "lost" if self._link_until else "waiting"
        else:
            lock = "locked"
        midi_status = {}
        if self.config["mode"] == "midi":
            source = "midi"
            lock = self._midi.lock(now) if self.enabled else "off"
            midi_status = {"running": self.enabled and self._midi.running(now),
                           "midiPort": self._midi.port, "midiBpm": self._midi.bpm}
        phase = self._phase - math.floor(self._phase) if self.enabled else 0.0
        return {"enabled": self.enabled, "mode": self.config["mode"], "bpm": bpm,
                "beat": self._reported, "bar": self._reported_bar,
                "source": source, "lock": lock, "phase": phase,
                "peers": self._link_peers if self._link_locked else 0, **midi_status}
