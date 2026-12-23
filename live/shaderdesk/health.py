"""Health light: Pi and input readings, sampled in a thread of their own and classified by pure rules.

Nothing here runs under Store._lock except Store.health_signals(), which only copies two numbers.
`snapshot` is replaced as a whole and never changed afterwards, so /api/state can hand it out as it is.
A reading this machine does not have (a PC) is left out: its item is simply absent.
"""
import collections
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback

PERIOD = 5.0
THERMAL = "/sys/class/thermal/thermal_zone0/temp"
THROTTLED = "/sys/devices/platform/soc/soc:firmware/get_throttled"
MEMINFO = "/proc/meminfo"
FPS_TARGET = 25
AUDIO_QUIET = 10.0     # seconds without any audio.* source before warning
NOW_BITS = 0xF         # under-voltage, frequency capped, throttled, soft temperature limit
PAST_BITS = 16         # the same four, "since boot"
FLAG_HOLD = 3          # samples a "now" flag stays lit, so a short brown-out does not blink
HUB_DOWN = 2           # samples without the hub before it counts (a restart is not a fault)
_RANK = {"ok": 0, "warn": 1, "bad": 2}


def _above(value, warn, bad, margin, was):
    """Level of a reading where more is worse; it has to drop `margin` below a limit to step back under it."""
    if value >= bad or (was == "bad" and value > bad - margin):
        return "bad"
    return "warn" if value >= warn or (was != "ok" and value > warn - margin) else "ok"


def _below(value, warn, bad, margin, was):
    """The same for a reading where less is worse."""
    if value < bad or (was == "bad" and value < bad + margin):
        return "bad"
    return "warn" if value < warn or (was != "ok" and value < warn + margin) else "ok"


def _item(ident, level, label, value, hints=None):
    return {"id": ident, "level": level, "label": label, "value": value, "hint": (hints or {}).get(level, "")}


def _disk(ident, label, free, was):
    value = "%.1f GB free" % (free // 1e8 / 10) if free >= 1e9 else "%d MB free" % (free // 1e6)
    return _item(ident, _below(free, 1e9, 200e6, 100e6, was), label, value,
                 {"warn": "Delete old recordings or clips you no longer need.",
                  "bad": "Free some space now: recordings and saves are about to fail."})


def classify(readings, previous=None):
    """readings (any may be missing) -> {"level", "items"}. `previous` maps item id to its last level."""
    was = lambda ident: (previous or {}).get(ident, "ok")
    items = []
    temp = readings.get("temp")
    if temp is not None:
        items.append(_item("temp", _above(temp, 70, 80, 2, was("temp")), "Temperature", "%d °C" % temp,
                           {"warn": "Improve the airflow around the Pi (fan or open case).",
                            "bad": "Cool the Pi now: it slows itself down at 80 °C."}))
    flags = readings.get("throttled")
    if flags is not None:
        past = flags >> PAST_BITS
        level, value = (("bad", "Under-voltage now") if flags & 1 else
                        ("warn", "Under-voltage earlier") if past & 1 else ("ok", "Stable"))
        items.append(_item("power", level, "Power supply", value,
                           {"warn": "It happened earlier, since the last boot: check the power supply and cable.",
                            "bad": "Use the official power supply and a short, thick cable."}))
        level, value, hint = (
            ("bad", "Throttled now", "Check temperature and power supply and fix whichever is flagged.") if flags & 4 else
            ("bad", "Frequency capped now", "Check temperature and power supply and fix whichever is flagged.")
            if flags & 2 else
            ("warn", "Soft temperature limit now", "Improve the airflow around the Pi.") if flags & 8 else
            ("warn", "Slowed earlier", "It happened earlier, since the last boot: check cooling and power.")
            if past & 0xE else ("ok", "Full speed", ""))
        items.append(_item("speed", level, "Processor speed", value, {level: hint}))
    if readings.get("disk") is not None:
        items.append(_disk("disk", "Disk space", readings["disk"], was("disk")))
    if readings.get("recordings") is not None:
        items.append(_disk("recordings", "Recording disk", readings["recordings"], was("recordings")))
    memory = readings.get("memory")
    if memory is not None:
        items.append(_item("memory", _below(memory, 120 << 20, 60 << 20, 10 << 20, was("memory")), "Free memory",
                           "%d MB" % ((memory >> 20) // 10 * 10),
                           {"warn": "Close other programs on the Pi, or use fewer layers.",
                            "bad": "Restart the desk at the next break, before the system stops it."}))
    fps = readings.get("fps")
    if fps is not None:
        target = readings.get("fpsTarget", FPS_TARGET)
        hint = "Lower the render scale (Desk, Performance) or use a lighter shader."
        items.append(_item("fps", _below(fps, target * .9, target * .6, target * .06, was("fps")), "Frame rate",
                           "%d fps (target %d)" % (round(fps), target), {"warn": hint, "bad": hint}))
    hub = readings.get("hub")
    if hub is not None:
        items.append(_item("hub", "ok" if hub else "bad", "Inputs", "Listening" if hub else "Stopped",
                           {"bad": "Open Devices: the log there says why; switch an input off and on to restart."}))
    audio = readings.get("audio")
    if audio is not None:
        items.append(_item("audio", "ok" if audio else "warn", "Sound input",
                           "Receiving" if audio else "No sound data",
                           {"warn": "No sound data is arriving: check the sound card and cable, or switch Sound off "
                                    "in Devices."}))
    level = max((item["level"] for item in items), key=_RANK.get, default="ok")
    return {"level": level, "items": items}


def _read(path):
    try:
        with open(path, encoding="ascii", errors="replace") as handle:
            return handle.read(65536)
    except OSError:
        return None


class Health:
    """Samples every `period` seconds in a daemon thread. All paths and probes can be replaced in tests."""

    def __init__(self, store=None, *, hub=None, data=None, recordings=None, fps_target=FPS_TARGET, period=PERIOD,
                 thermal=THERMAL, throttled=THROTTLED, meminfo=MEMINFO, run=subprocess.run,
                 disk_usage=shutil.disk_usage, clock=time.monotonic):
        self.snapshot = None
        self._store, self._hub, self._data, self._recordings = store, hub, data, recordings
        self._fps_target, self._period, self._clock = fps_target, period, clock
        self._thermal, self._throttled, self._meminfo = thermal, throttled, meminfo
        self._run_command, self._disk_usage = run, disk_usage
        self._no_vcgencmd = False
        self._flags = collections.deque(maxlen=FLAG_HOLD)
        self._fps = collections.deque(maxlen=2)
        self._hub_down = 0
        self._hub_pid, self._audio_since, self._heard = None, 0.0, False
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._loop, name="health", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def _loop(self):
        logged = False
        while not self._stop.is_set():
            try:
                self.sample()
            except Exception:       # a light that stops updating must not stay green
                self.snapshot = None
                if not logged:
                    logged = True
                    print("health: sampling failed\n" + traceback.format_exc(), file=sys.stderr, flush=True)
            self._stop.wait(self._period)

    def sample(self):
        previous = {item["id"]: item["level"] for item in (self.snapshot or {}).get("items", ())}
        self.snapshot = classify(self.read(), previous)
        return self.snapshot

    def read(self):
        readings = {}
        try:
            readings["temp"] = int(_read(self._thermal)) / 1000
        except (TypeError, ValueError):
            pass
        flags = self._throttle_flags()
        if flags is not None:
            self._flags.append(flags & NOW_BITS)
            for held in self._flags:
                flags |= held
            readings["throttled"] = flags
        self._read_disks(readings)
        for line in (_read(self._meminfo) or "").splitlines():
            if line.startswith("MemAvailable:"):
                try:
                    readings["memory"] = int(line.split()[1]) * 1024
                except (IndexError, ValueError):
                    pass
        fps, audio_age = self._store.health_signals() if self._store is not None else (None, None)
        if fps is None:
            self._fps.clear()
        else:
            self._fps.append(fps)
            if len(self._fps) == self._fps.maxlen:     # slow only when it stays slow
                readings["fps"], readings["fpsTarget"] = max(self._fps), self._fps_target
        if self._hub is not None:
            self._read_hub(readings, audio_age)
        return readings

    def _throttle_flags(self):
        text = _read(self._throttled)
        if text is None:
            if self._no_vcgencmd:
                return None
            try:
                done = self._run_command(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2)
            except FileNotFoundError:
                self._no_vcgencmd = True
                return None
            except (OSError, subprocess.SubprocessError):
                return None
            name, _, text = done.stdout.partition("=")
            if done.returncode != 0 or name != "throttled":
                return None
        try:
            return int(text.strip(), 16)
        except ValueError:
            return None

    def _read_disks(self, readings):
        if self._data is None:
            return
        try:
            readings["disk"] = self._disk_usage(self._data).free
        except OSError:
            pass
        if self._recordings is None:
            return
        try:        # only when it is another filesystem: otherwise it is the same number twice
            if os.stat(self._recordings).st_dev != os.stat(self._data).st_dev:
                readings["recordings"] = self._disk_usage(self._recordings).free
        except OSError:
            pass

    def _read_hub(self, readings, audio_age):
        status = self._hub.status()
        running = status["running"]
        self._hub_down = self._hub_down + 1 if status["enabled"] and not running else 0
        if status["enabled"]:
            if running:
                readings["hub"] = True
            elif self._hub_down >= HUB_DOWN:
                readings["hub"] = False
        if not (running and status["config"]["audio"]["enabled"]):
            self._hub_pid = None
            return
        now = self._clock()
        if status["pid"] != self._hub_pid:     # a new hub process: give it time to open the sound card
            self._hub_pid, self._audio_since, self._heard = status["pid"], now, False
        if audio_age is not None and now - audio_age >= self._audio_since:
            self._audio_since, self._heard = now - audio_age, True
        quiet = now - self._audio_since >= AUDIO_QUIET
        if quiet or self._heard:
            readings["audio"] = not quiet
