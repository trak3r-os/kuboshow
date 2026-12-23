"""The hub's side of the Launchpad: find it, tell the desk which one it is, and keep its lights like the map.

Plug and unplug are handled here: the device is looked for every second, and a reappearance (even between two
looks, told apart by its device node) reopens it, puts it back in programmer mode and redraws every pad.
"""
import json
import os
import subprocess
import threading
import time
import urllib.request

import feedback
import hubctl
import launchpad

SCAN = 1.0          # seconds between looks for the device
BUSY = 0.1          # light refresh while a Launchpad is connected; a button press wakes the loop at once
IDLE = 0.5          # otherwise


def node_stamp(port):
    """Changes when the device behind a port is plugged in again."""
    path = feedback.rawmidi_path(port)
    try:
        return os.stat(path).st_ctime_ns if path else None
    except OSError:
        return None


class PadLink:
    def __init__(self, url, headers=None, out="auto", run=subprocess.run, midi_out=feedback.MidiOut,
                 stamp=node_stamp, clock=time.monotonic, sleep=time.sleep, post=None):
        """`out` is "auto" (find a Launchpad), "off" (only report it) or an explicit amidi port."""
        self.url = url.rstrip("/") + "/api/pads"
        self.headers = dict(headers or {"Content-Type": "application/json"})
        self.out = out or "auto"
        self._run_cmd, self._midi_out, self._stamp, self._clock, self._sleep = run, midi_out, stamp, clock, sleep
        self._post = post or self._http
        self.tracker = feedback.LedTracker()
        self.wake, self.stop = threading.Event(), False
        self.lock = threading.RLock()
        self.port = self.kind = self.midi = None
        self.name = ""
        self._identity = None
        self._next_scan = 0.0
        self._lost = False      # a device went away and the desk has not heard yet

    def is_launchpad(self):
        return self.kind is not None

    def _find(self):
        try:
            listing = self._run_cmd(["amidi", "-l"], capture_output=True, text=True, timeout=5).stdout or ""
        except (OSError, subprocess.SubprocessError):
            listing = ""
        ports = hubctl.parse_amidi_list(listing)
        if self.out in ("auto", "off"):
            found = launchpad.find_device(ports)
            return (found["port"], found["kind"], found["name"]) if found else (None, None, "")
        for p in ports:
            if p["port"] == self.out:
                kind = launchpad.device_kind(p["name"])
                return self.out, kind, launchpad.DEVICE_NAMES[kind] if kind else p["name"]
        return None, None, ""

    def scan(self):
        port, kind, name = self._find()
        identity = (port, kind, self._stamp(port)) if port else None
        if identity == self._identity and not (self.midi and self.midi.failed):
            return
        with self.lock:
            if self.midi:
                self.midi.close()
            self._lost = self._lost or (self.kind is not None and kind is None)
            self.port, self.kind, self.name, self._identity = port, kind, name, identity
            self.midi = self._midi_out(port) if port and self.out != "off" else None
            self.tracker.reset()

    def _http(self, body):
        req = urllib.request.Request(self.url, json.dumps(body).encode(), self.headers, method="POST")
        with urllib.request.urlopen(req, timeout=1) as r:
            return json.loads(r.read())

    def step(self):
        """One turn: look for the device when due, report it, and send what changed on its lights."""
        if self._clock() >= self._next_scan:
            self._next_scan = self._clock() + SCAN
            self.scan()
        if self.kind is None and self.midi is None and not self._lost:
            return []
        state = self._post({"device": self.kind, "name": self.name} if self.kind or self._lost else {})
        self._lost = False
        with self.lock:
            # Any other controller gets lights only for a map the show made for it, never the default one.
            if self.midi is None or (self.kind is None and not state.get("custom")):
                self.tracker.reset()
                return []
            leds = state.get("leds") or {}
            init = state.get("init") or ""
            if self.kind:   # unmapped pads are dark, whatever another program left there
                model = launchpad.DEVICES[self.kind]
                leds = dict({source: 0 for source in launchpad.all_sources(model)}, **leds)
            messages = self.tracker.messages({"launchpad": {"leds": leds, "init": init}})
            if not messages:
                return []
            if init and messages[0] == bytes.fromhex(init):
                self.midi.send(messages[0])
                self._sleep(0.05)       # the mode switch takes a moment before LEDs are accepted
                if len(messages) > 1:
                    self.midi.send(b"".join(messages[1:]))
            else:
                self.midi.send(b"".join(messages))
            if self.midi.failed:
                self._next_scan = 0.0
                self.tracker.reset()
            return messages

    def run(self):
        while not self.stop:
            try:
                self.step()
            except Exception:
                self.tracker.reset()    # desk down or restarting: everything is resent when it returns
                self._sleep(IDLE)
            self.wake.wait(BUSY if self.midi else IDLE)
            self.wake.clear()

    def close(self):
        """Lights off and the Launchpad back to its own mode, when the hub ends."""
        self.stop = True
        if not self.lock.acquire(timeout=0.5):
            return
        try:
            if self.midi and self.kind:
                model = launchpad.DEVICES[self.kind]
                off = [feedback.encode_midi(source, 0.0) for source in launchpad.all_sources(model)]
                self.midi.send(b"".join(off))
                self.midi.send(bytes.fromhex(launchpad.EXIT_HEX[self.kind]))
                self.midi.close()
                self.midi = None
        finally:
            self.lock.release()
