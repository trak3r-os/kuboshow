"""
peer.py - Per-projector network control.

LeaderClock: local clock for the leader projector.
Follower: polls a leader's /api/sync endpoint and maintains a local snapshot.

All stdlib. HTTP over trusted production LAN.
"""

import json
import math
import threading
import time
import urllib.request
import urllib.error
from model import PARAMS, checked

# ---------------------------------------------------------------------------
# LeaderClock
# ---------------------------------------------------------------------------

class LeaderClock:
    """
    Wraps a store (object with .snapshot() -> dict) and integrates a phase
    value via monotonic time.

    .sample()  -> {"values": <store.snapshot()>, "phase": <float seconds>}
    .snapshot() -> store.snapshot() with "_phase" key added.

    The leader's renderer MUST call .sample() (or .snapshot()) each frame
    so that phase advances.
    """

    def __init__(self, store, clock=time.monotonic):
        self._store = store
        self._clock = clock
        values = store.snapshot()
        self._speed = values["speed"]
        self._last_mono = self._clock()
        self._phase = 0.0
        self._lock = threading.Lock()

    def sample(self):
        """Return current values and integrated phase. Call once per render frame."""
        with self._lock:
            now = self._clock()
            dt = now - self._last_mono
            self._last_mono = now
            self._phase += dt * self._speed
            values = self._store.snapshot()
            self._speed = values["speed"]
            return {"values": values, "phase": self._phase}

    def snapshot(self):
        """Return store values with _phase key. Also advances phase."""
        s = self.sample()
        out = dict(s["values"])
        out["_phase"] = s["phase"]
        return out

# ---------------------------------------------------------------------------
# Follower
# ---------------------------------------------------------------------------

# Keys that are local to the follower projector (not overridden by master).
_LOCAL_OPTICAL_KEYS = (
    "left", "right", "top", "bottom",
    "gamma", "cropStart", "cropEnd", "keystone",
)

_STALE_SECONDS = 2.0

class Follower:
    """
    Polls master_url + "/api/sync" at ~15 Hz in a background thread.
    Maintains a shared snapshot dict for the local renderer.

    .snapshot() -> dict with creative params from master, local optical keys
                 from local_store, "_phase" for renderer, and blackout flag.
    .status()   -> {"online": bool, "age": float, ...}
    .close()    -> stop polling thread.
    """

    POLL_INTERVAL = 1.0 / 15.0  # ~15 Hz
    TIMEOUT = 1.0
    MAX_RETRY_DELAY = 2.0

    def __init__(self, master_url, local_store):
        self._master_url = master_url.rstrip("/")
        self._local_store = local_store
        self._lock = threading.Lock()

        # Shared state
        self._master_values = {}
        self._master_phase = 0.0
        self._last_sync_mono = 0.0  # monotonic time of last successful sync
        self._online = False
        self._retry_delay = self.POLL_INTERVAL

        # Phase interpolation state
        self._phase_at_sync = 0.0
        self._phase_mono_at_sync = 0.0
        self._speed = 1.0

        self._stop_event = threading.Event()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    # -- public API ---------------------------------------------------------

    def snapshot(self):
        """
        Return a dict suitable for the renderer.
        - Creative params from master.
        - Local optical keys from local_store.
        - "_phase": interpolated phase (monotonic-based, no network).
        - "blackout": True if master OR local OR stale > 2s OR startup.
        """
        with self._lock:
            if self._last_sync_mono > 0:
                master_vals = dict(self._master_values)
            else:
                master_vals = {}
            local_vals = self._local_store.snapshot()
            now = time.monotonic()

            # Interpolate phase
            if self._last_sync_mono > 0:
                dt = now - self._phase_mono_at_sync
                phase = self._phase_at_sync + dt * self._speed
            else:
                phase = 0.0

            # Build output
            out = dict(master_vals) if master_vals else dict(local_vals)
            for k in _LOCAL_OPTICAL_KEYS:
                if k in local_vals:
                    out[k] = local_vals[k]

            out["_phase"] = phase

            # Blackout logic
            local_blackout = bool(local_vals.get("blackout", False))
            master_blackout = bool(master_vals.get("blackout", False))
            stale = (now - self._last_sync_mono) > _STALE_SECONDS if self._last_sync_mono > 0 else False
            startup = self._last_sync_mono == 0.0
            out["blackout"] = master_blackout or local_blackout or stale or startup

            return out

    def status(self):
        with self._lock:
            now = time.monotonic()
            age = (now - self._last_sync_mono) if self._last_sync_mono > 0 else None
            return {
                "online": self._online,
                "age": age,
                "phase": self._phase_at_sync,
                "retry_delay": self._retry_delay,
            }

    def close(self):
        self._stop_event.set()
        self._thread.join(timeout=2.0)

    # -- internal -----------------------------------------------------------

    def _poll_loop(self):
        while not self._stop_event.is_set():
            try:
                self._do_poll()
                self._retry_delay = self.POLL_INTERVAL
            except Exception:
                # Exponential backoff
                self._retry_delay = min(self._retry_delay * 2, self.MAX_RETRY_DELAY)
                with self._lock:
                    self._online = False
            # Sleep for the poll interval (or retry delay on failure)
            self._stop_event.wait(self._retry_delay)

    def _do_poll(self):
        url = self._master_url + "/api/sync"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=self.TIMEOUT) as resp:
            data_raw = resp.read(16385)
            if len(data_raw) > 16384:
                raise ValueError("response too large")
            data = json.loads(data_raw.decode("utf-8"))

        # Validate
        if not isinstance(data, dict):
            raise ValueError("sync response not a dict")
        values = data.get("values")
        phase = data.get("phase")
        if not isinstance(values, dict):
            raise ValueError("values not a dict")
        if not isinstance(phase, bool) and not isinstance(phase, (int, float)):
            raise ValueError("phase not numeric")
        if isinstance(phase, bool):
            raise ValueError("phase is bool")
        if not math.isfinite(phase):
            raise ValueError("phase not finite")
        if phase < 0:
            raise ValueError("phase negative")
        if set(values) != set(PARAMS):
            raise ValueError("incomplete PARAMS keys")
        for key, value in values.items():
            checked(key, value)

        now = time.monotonic()
        with self._lock:
            self._master_values = values
            self._master_phase = phase
            self._last_sync_mono = now
            self._online = True
            self._phase_at_sync = phase
            self._phase_mono_at_sync = now

