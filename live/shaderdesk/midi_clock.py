"""MIDI Timing Clock, Song Position Pointer and transport."""

import statistics
from collections import deque


CLOCKS_PER_BEAT = 24
CLOCKS_PER_POSITION = 6
MIDI_EVENTS = ("clock", "start", "continue", "stop", "position")


class MidiClock:
    """Track MIDI quarter notes and transport on a single ALSA input port."""

    TIMEOUT = 2.0

    def __init__(self):
        self.reset()

    def reset(self):
        self.transport_running = False
        self.bpm = None
        self.port = None
        self.ticks = 0
        self.pending = False
        self._last_event_at = None
        self._last_tick_at = None
        self._spacings = deque(maxlen=12)

    def event(self, kind, at, value=None, port="20:0"):
        if self._last_event_at is not None and at <= self._last_event_at:
            return False
        if port != self.port:
            if self._last_event_at is not None and at - self._last_event_at < self.TIMEOUT:
                return False
            self.reset()
            self.port = port
        self._last_event_at = at

        if kind == "start":
            self.ticks = 0
            self.transport_running = True
            self.pending = True
        elif kind == "continue":
            if not self.transport_running:
                self.transport_running = True
                self.pending = True
        elif kind == "stop":
            self.transport_running = False
            self.pending = False
        elif kind == "position":
            self.ticks = value * CLOCKS_PER_POSITION
            self.pending = self.transport_running
        else:
            self._clock_tick(at)
        return True

    def _clock_tick(self, at):
        if self._last_tick_at is not None:
            period = at - self._last_tick_at
            if 60 / (999 * CLOCKS_PER_BEAT) <= period <= 60 / (20 * CLOCKS_PER_BEAT):
                self._spacings.append(period)
                if len(self._spacings) >= 3:
                    self.bpm = 60 / (statistics.median(self._spacings) * CLOCKS_PER_BEAT)
            elif period > .2:
                self._spacings.clear()
        self._last_tick_at = at
        if self.transport_running:
            if self.pending:
                self.pending = False
            else:
                self.ticks += 1

    def lock(self, now):
        if self._last_tick_at is None:
            return "waiting"
        return "lost" if now - self._last_tick_at >= self.TIMEOUT else "locked"

    def running(self, now):
        return self.transport_running and not self.pending and self.lock(now) == "locked"

    @property
    def phase(self):
        return self.ticks / CLOCKS_PER_BEAT
