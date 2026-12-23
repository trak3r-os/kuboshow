"""Frames: an animated line around a projection zone, with its own colour, brightness and times.

A frame belongs to its zone, so it follows the contour and does not use up a zone. It is drawn over every zone
and mask. ``offset`` moves the line away from the contour in projector pixels (positive = outwards). ``times`` are
the stretches of the show when the frame is lit; without any, it is always lit.
"""

import re

from zone_outline import NEON_OUTLINE, validate_outline

MAX_OFFSET = 64.0
MAX_TIMES = 16
_FIELDS = {"color", "level", "offset", "outline", "times"}
_TIME_FIELDS = {"start", "end", "drawIn", "drawOut"}
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def _number(value, label, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi:
        raise ValueError(f"{label} must be a number from {lo:g} to {hi:g}")
    return float(value)


def _times(raw):
    if not isinstance(raw, list) or len(raw) > MAX_TIMES:
        raise ValueError(f"Expected up to {MAX_TIMES} frame times")
    times = []
    for item in raw:
        if not isinstance(item, dict) or not {"start", "end"} <= item.keys() <= _TIME_FIELDS:
            raise ValueError("Frame times require start and end")
        start = _number(item["start"], "Frame start", 0, 86400)
        end = _number(item["end"], "Frame end", 0, 86400)
        length = end - start
        if length < .1 - 1e-9:
            raise ValueError("A frame must stay lit for at least 0.1 seconds")
        draw_in = _number(item.get("drawIn", 0), "Frame draw in", 0, length + 1e-9)
        draw_out = _number(item.get("drawOut", 0), "Frame draw out", 0, length + 1e-9)
        if draw_in + draw_out > length + 1e-6:
            raise ValueError("Drawing and erasing the frame take longer than the frame is lit")
        times.append({"start": start, "end": end, "drawIn": draw_in, "drawOut": draw_out})
    times.sort(key=lambda item: item["start"])
    if any(b["start"] < a["end"] - 1e-9 for a, b in zip(times, times[1:])):
        raise ValueError("Frame times must not overlap")
    return times


def validate_frame(raw):
    if not isinstance(raw, dict) or raw.keys() - _FIELDS:
        raise ValueError("Invalid frame settings")
    color = raw.get("color", "#ffffff")
    if not isinstance(color, str) or not _COLOR.fullmatch(color):
        raise ValueError("Frame color must be in #RRGGBB format")
    return {"color": color.lower(),
            "level": _number(raw.get("level", 1), "Frame brightness", 0, 1),
            "offset": _number(raw.get("offset", 0), "Frame distance", -MAX_OFFSET, MAX_OFFSET),
            "outline": validate_outline(raw.get("outline", NEON_OUTLINE)),
            "times": _times(raw.get("times", []))}


def frame_state(frame, position):
    """(motion clock, tail, head) of a frame at a show position, or None while it is dark.

    The part of the contour between ``tail`` and ``head`` (0..1 along the perimeter) is visible.
    """
    if frame["level"] <= 0:
        return None
    if not frame["times"]:
        return position, 0.0, 1.0
    for item in frame["times"]:
        if item["start"] <= position < item["end"]:
            clock = position - item["start"]
            left = item["end"] - position
            head = min(1.0, clock / item["drawIn"]) if item["drawIn"] else 1.0
            tail = max(0.0, 1.0 - left / item["drawOut"]) if item["drawOut"] else 0.0
            return clock, tail, head
    return None
