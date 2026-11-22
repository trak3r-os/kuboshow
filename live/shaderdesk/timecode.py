"""Timecode follower logic for KuboShow Live."""

import math

TIMEOUT = 2.0
TOLERANCE = 0.25


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_timecode(raw):
    if not isinstance(raw, dict):
        raise ValueError("timecode must be a dict")
    allowed = {"enabled", "offset"}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError(f"unknown fields: {sorted(unknown)}")

    enabled = raw.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a bool")

    offset = raw.get("offset", 0.0)
    if not _is_number(offset):
        raise ValueError("offset must be a number")
    if math.isnan(offset) or math.isinf(offset):
        raise ValueError("offset must be finite")
    if abs(offset) > 3600:
        raise ValueError("offset out of range")

    return {"enabled": enabled, "offset": float(offset)}


class TimecodeFollower:
    def __init__(self, clock):
        self._clock = clock
        self._enabled = False
        self._offset = 0.0
        self._last_sample_time = None
        self._last_seconds = None
        self._last_running = None

    def configure(self, cfg):
        self._enabled = cfg["enabled"]
        self._offset = cfg["offset"]
        if not self._enabled:
            self._last_sample_time = None
            self._last_seconds = None
            self._last_running = None

    def _is_locked(self):
        if not self._enabled:
            return False
        if self._last_sample_time is None:
            return False
        return (self._clock() - self._last_sample_time) < TIMEOUT

    def sample(self, seconds, running, position):
        if not _is_number(seconds):
            raise ValueError("seconds must be a number")
        if math.isnan(seconds) or math.isinf(seconds):
            raise ValueError("seconds must be finite")
        if seconds < 0:
            raise ValueError("seconds must be non-negative")
        if not isinstance(running, bool):
            raise ValueError("running must be a bool")
        if not _is_number(position):
            raise ValueError("position must be a number")
        if math.isnan(position) or math.isinf(position):
            raise ValueError("position must be finite")

        if not self._enabled:
            return None

        now = self._clock()
        was_locked = self._is_locked()
        self._last_sample_time = now
        self._last_seconds = seconds

        target = max(0.0, seconds + self._offset)

        if not was_locked:
            self._last_running = running
            return {"seek": target, "playing": running}

        result = {"seek": None, "playing": None}
        running_changed = self._last_running is not None and running != self._last_running

        if running:
            if abs(target - position) > TOLERANCE:
                result["seek"] = target
        else:
            if abs(target - position) > 0.001:
                result["seek"] = target

        if running_changed:
            result["playing"] = running

        self._last_running = running
        return result

    def status(self):
        if not self._enabled:
            lock = "off"
        elif self._last_sample_time is None:
            lock = "waiting"
        elif (self._clock() - self._last_sample_time) < TIMEOUT:
            lock = "locked"
        else:
            lock = "lost"

        return {
            "enabled": self._enabled,
            "lock": lock,
            "seconds": self._last_seconds,
            "offset": self._offset,
        }
