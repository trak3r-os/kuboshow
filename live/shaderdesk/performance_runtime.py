"""Queue and transport state for the musical performance tools."""

from __future__ import annotations

import math
from performance_model import grid_size


class PerformanceRuntime:
    MAX_PENDING = 16

    def __init__(self) -> None:
        self.reset()

    def reset(self):
        self.pending = []
        self.clip_play = {}
        self.macro_values = {}
        self._epoch = None
        self._bar_length = None
        self._phase = None
        self.arrangement_cursor = None
        self._next_id = getattr(self, "_next_id", 1)

    def schedule(self, kind, payload, grid, phase, bar_length):
        cmd = {"id": self._next_id, "kind": kind, "payload": payload,
               "grid": grid, "at": phase}
        self._next_id += 1

        if grid == "off":
            return cmd

        size = grid_size(grid, bar_length)
        if size <= 0:
            return cmd

        at = self._next_boundary(phase, size)
        cmd["at"] = at

        # replace same kind + same destination
        dest = payload.get("destination") if isinstance(payload, dict) else None
        for i, p in enumerate(self.pending):
            if p["kind"] == kind and p.get("payload", {}).get("destination") == dest:
                self.pending[i] = cmd
                return cmd

        if len(self.pending) >= self.MAX_PENDING:
            raise ValueError("The launch queue is full.")
        self.pending.append(cmd)
        return cmd

    def cancel(self, cid: int) -> bool:
        for i, p in enumerate(self.pending):
            if p["id"] == cid:
                self.pending.pop(i)
                return True
        return False

    @staticmethod
    def _next_boundary(phase, size):
        return (math.floor(phase / size + 1e-9) + 1) * size

    def advance(self, phase, bar_length, epoch, running):
        reseek = (self._epoch != epoch or self._bar_length != bar_length
                  or (self._phase is not None and phase + 1e-9 < self._phase))
        self._epoch, self._bar_length, self._phase = epoch, bar_length, phase
        if reseek:
            for command in self.pending:
                command["at"] = self._next_boundary(phase, grid_size(command["grid"], bar_length))
            if self.clip_play:
                for state in self.clip_play.values():
                    state["revision"] = self._next_id
                    self._next_id += 1
                    state["stutter"] = None
            return []
        if not running:
            return []
        due = [command for command in self.pending if command["at"] <= phase + 1e-9]
        self.pending[:] = [command for command in self.pending if command["at"] > phase + 1e-9]
        return sorted(due, key=lambda command: (command["at"], command["id"]))

    def activate_clip(self, pad, phase, anchor=None):
        origin = 0.0 if pad["mode"] == "phase" else phase if anchor is None else anchor
        self.clip_play[pad["layer"]] = {"pad": dict(pad), "revision": self._next_id,
                                      "origin": origin, "stutter": None}
        self._next_id += 1

    def stutter_clip(self, destination, beats, phase):
        state = self.clip_play[destination]
        state["stutter"] = None if beats == 0 else {"start": phase - state["origin"], "beats": beats}

    def clip_snapshot(self, phase):
        return {
            destination: {
                **state["pad"], "revision": state["revision"], "beat": max(0.0, phase - state["origin"]),
                "stutter": state["stutter"],
            }
            for destination, state in self.clip_play.items()
        }

    def arrangement_events(self, events, beat, reset=False):
        cursor = self.arrangement_cursor
        self.arrangement_cursor = beat
        if reset or cursor is None or beat < cursor:
            summary = {"beat": beat, "scene": None, "pad": None, "lyric": "", "effects": {}}
            for item in events:
                if item["beat"] > beat:
                    break
                if item["scene"]:
                    summary["scene"] = item["scene"]
                    summary["pad"] = None
                if item["pad"]:
                    summary["pad"] = item["pad"]
                    summary["beat"] = item["beat"]
                if item["lyric"]:
                    summary["lyric"] = item["lyric"]
                summary["effects"].update(item["effects"])
            return [summary]
        return [item for item in events if cursor < item["beat"] <= beat]
