import math
from statistics import median

VALID_WAVES = {"sine", "triangle", "ramp", "random"}
VALID_MODES = {"manual", "audio"}


def validate_tempo(raw):
    if not isinstance(raw, dict):
        raise ValueError("configuración debe ser un diccionario")
    allowed = {"enabled", "mode", "bpm", "lfos"}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError("campos desconocidos: " + ", ".join(sorted(unknown)))

    enabled = raw.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("enabled debe ser booleano")

    mode = raw.get("mode", "manual")
    if not isinstance(mode, str) or mode not in VALID_MODES:
        raise ValueError("mode debe ser 'manual' o 'audio'")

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

    return {"enabled": enabled, "mode": mode, "bpm": float(bpm), "lfos": lfos}


class Tempo:
    """Reloj estable en pulsos, con el instante de cada lectura de audio."""

    def __init__(self, clock):
        self._clock = clock
        self.config = validate_tempo({})
        self._phase = 0.0
        self._reported = 0
        self._last = clock()
        self._audio_bpm = self._audio_until = 0.0
        self._tap_times = []

    @property
    def enabled(self):
        return self.config["enabled"]

    def _integrate(self, now):
        if self.enabled and now > self._last:
            manual = self.config["bpm"]
            interval = now - self._last
            audio = 0.0
            if self.config["mode"] == "audio":
                audio = max(0.0, min(now, self._audio_until) - self._last)
            self._phase += ((interval - audio) * manual + audio * self._audio_bpm) / 60
        self._last = max(self._last, now)

    def configure(self, config):
        cfg = validate_tempo(config)
        if cfg == self.config:
            return
        self._integrate(self._clock())
        if not cfg["enabled"] or not self.enabled:
            self._phase, self._reported = 0.0, 0
        self.config = cfg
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
        return dict(self.config)

    def audio(self, value):
        now = self._clock()
        self._integrate(now)
        self._audio_bpm = 60 + 120 * value
        self._audio_until = now + 2

    def advance(self):
        if not self.enabled:
            return 0, 0, {}
        self._integrate(self._clock())
        beat = math.floor(self._phase + 1e-9)
        pulse = beat > 0 and self._phase - beat < .12
        sources = {"clock.beat": float(pulse), "clock.bar": float(pulse and beat % 4 == 0)}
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
        return beat - previous, beat // 4 - previous // 4, sources

    def status(self):
        bpm = self.config["bpm"]
        if self.config["mode"] == "audio" and self._clock() < self._audio_until:
            bpm = self._audio_bpm
        return {"enabled": self.enabled, "mode": self.config["mode"], "bpm": bpm,
                "beat": self._reported, "bar": self._reported // 4}
