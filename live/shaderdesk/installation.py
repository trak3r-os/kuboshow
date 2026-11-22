import json
import math
import re
from datetime import datetime, timedelta

_NAME_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def _scene_name(raw):
    from scenes import scene_name
    if not isinstance(raw, str):
        raise ValueError("scene name must be a string")
    name = raw.strip()
    if not name or len(name) > 64:
        raise ValueError("scene name must not be empty or exceed 64 characters")
    return scene_name(raw)


def _finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number")
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return float(value)


def _parse_hhmm(raw):
    if isinstance(raw, bool):
        raise ValueError("time must be 'hh:mm' or minute integer")
    if isinstance(raw, int):
        if raw < 0 or raw > 1439:
            raise ValueError("time out of range")
        return raw
    if not isinstance(raw, str):
        raise ValueError("time must be 'hh:mm' or minute integer")
    m = re.fullmatch(r"(\d{2}):(\d{2})", raw)
    if not m:
        raise ValueError("time must be 'hh:mm'")
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 23 or mi > 59:
        raise ValueError("time out of range")
    return h * 60 + mi


def validate_config(raw):
    if isinstance(raw, (str, bytes)):
        if len(raw) > 16 * 1024:
            raise ValueError("config input too large")
        try:
            raw = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("invalid JSON") from exc
    if not isinstance(raw, dict):
        raise ValueError("config must be an object")

    allowed_keys = {
        "enabled", "schedule", "startup", "idle", "motion", "lost",
        "enter", "exit", "idleAfter", "lostAfter"
    }
    unknown = set(raw.keys()) - allowed_keys
    if unknown:
        raise ValueError(f"unknown config keys: {sorted(unknown)}")

    cfg = {}
    enabled = raw.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a boolean")
    cfg["enabled"] = enabled

    schedule = raw.get("schedule")
    if schedule is None:
        cfg["schedule"] = None
    else:
        if not isinstance(schedule, dict):
            raise ValueError("schedule must be an object")
        sched_keys = set(schedule.keys()) - {"days", "start", "end"}
        if sched_keys:
            raise ValueError(f"unknown schedule keys: {sorted(sched_keys)}")
        days = schedule.get("days")
        if not isinstance(days, list) or not days:
            raise ValueError("schedule.days must be a non-empty list")
        clean_days = []
        for d in days:
            if isinstance(d, bool) or not isinstance(d, int) or d < 0 or d > 6:
                raise ValueError("schedule.days entries must be integers 0-6")
            clean_days.append(d)
        clean_days = sorted(set(clean_days))
        start = _parse_hhmm(schedule.get("start"))
        end = _parse_hhmm(schedule.get("end"))
        if start == end:
            raise ValueError("schedule start and end must differ")
        cfg["schedule"] = {"days": clean_days, "start": start, "end": end}

    for key in ("startup", "idle", "motion", "lost"):
        if key in raw and raw[key] is not None:
            cfg[key] = _scene_name(raw[key])
        else:
            cfg[key] = None

    cfg["enter"] = _finite(raw.get("enter", 0.0), "enter")
    cfg["exit"] = _finite(raw.get("exit", 0.0), "exit")
    if cfg["enter"] < 0 or cfg["enter"] > 1:
        raise ValueError("enter must be in [0,1]")
    if cfg["exit"] < 0 or cfg["exit"] > 1:
        raise ValueError("exit must be in [0,1]")
    if cfg["exit"] > cfg["enter"]:
        raise ValueError("exit must be <= enter")

    cfg["idleAfter"] = _finite(raw.get("idleAfter", 0.0), "idleAfter")
    cfg["lostAfter"] = _finite(raw.get("lostAfter", 0.0), "lostAfter")
    if cfg["idleAfter"] < 0 or cfg["lostAfter"] < 0:
        raise ValueError("deadline values must be non-negative")

    return cfg


class EventInstaller:
    def __init__(self, config):
        self.cfg = config
        self._last_mono = None
        self._in_window = False
        self._startup_done = False
        self._hysteresis_active = False
        self._idle_since = None
        self._lost_since = None
        self._current = None
        self._since = None

    def _check_schedule(self, now_local):
        sched = self.cfg["schedule"]
        if sched is None:
            return True
        day = now_local.weekday()
        minute = now_local.hour * 60 + now_local.minute
        start, end = sched["start"], sched["end"]
        days = sched["days"]

        if start <= end:
            return day in days and start <= minute < end
        else:
            # Overnight window: active if (today is in days and minute >= start)
            # or (yesterday was in days and minute < end)
            if day in days and minute >= start:
                return True
            prev_day = (day - 1) % 7
            if prev_day in days and minute < end:
                return True
            return False

    def _reset_state(self):
        self._startup_done = False
        self._hysteresis_active = False
        self._idle_since = None
        self._lost_since = None
        self._current = None
        self._since = None

    def _emit(self, scene, now_mono):
        if scene is not None and scene != self._current:
            self._current = scene
            self._since = now_mono
            return scene
        return None

    def step(self, now_local, now_mono, healthy, level):
        if not isinstance(now_local, datetime):
            raise ValueError("now_local must be a datetime")
        now_mono = _finite(now_mono, "now_mono")
        if not isinstance(healthy, bool):
            raise ValueError("healthy must be a bool")
        level = _finite(level, "level")

        if self._last_mono is not None and now_mono < self._last_mono:
            raise ValueError("now_mono must not go backwards")
        self._last_mono = now_mono

        if not self.cfg["enabled"]:
            return None

        in_window = self._check_schedule(now_local)

        if not in_window:
            if self._in_window:
                self._in_window = False
                self._reset_state()
            return None

        if not self._in_window:
            self._in_window = True
            self._reset_state()

        # Startup scene on first tick inside window
        if not self._startup_done:
            self._startup_done = True
            if self.cfg["startup"]:
                result = self._emit(self.cfg["startup"], now_mono)
                # Start idle timer if healthy and level < enter
                if healthy and level < self.cfg["enter"]:
                    self._idle_since = now_mono
                return result

        enter = self.cfg["enter"]
        exit_ = self.cfg["exit"]

        # Lost detection: source unhealthy for >= lostAfter seconds
        if not healthy:
            if self._lost_since is None:
                self._lost_since = now_mono
            if now_mono - self._lost_since >= self.cfg["lostAfter"]:
                self._hysteresis_active = False
                self._idle_since = None
                if self.cfg["lost"]:
                    return self._emit(self.cfg["lost"], now_mono)
            return None

        # Healthy: reset lost timer
        self._lost_since = None

        # Motion hysteresis
        if not self._hysteresis_active:
            if level >= enter:
                self._hysteresis_active = True
                self._idle_since = None
                if self.cfg["motion"]:
                    return self._emit(self.cfg["motion"], now_mono)
        else:
            if level <= exit_:
                self._hysteresis_active = False
                # Idle timer starts at the release tick
                self._idle_since = now_mono

        # Idle detection: not in motion, level below enter continuously for >= idleAfter
        if not self._hysteresis_active and level < enter:
            if self._idle_since is None:
                self._idle_since = now_mono
            if now_mono - self._idle_since >= self.cfg["idleAfter"]:
                if self.cfg["idle"]:
                    return self._emit(self.cfg["idle"], now_mono)
        else:
            self._idle_since = None

        return None

    def state(self):
        if not self._in_window:
            mode = "off"
        elif self._current is None:
            mode = "startup" if not self._startup_done else "off"
        elif self._current == self.cfg["startup"]:
            mode = "startup"
        elif self._current == self.cfg["motion"]:
            mode = "motion"
        elif self._current == self.cfg["idle"]:
            mode = "idle"
        elif self._current == self.cfg["lost"]:
            mode = "lost"
        else:
            mode = "off"

        return {
            "active": self._in_window,
            "mode": mode,
            "since": self._since
        }
