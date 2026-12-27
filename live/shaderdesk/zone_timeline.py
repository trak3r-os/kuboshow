"""Independent acts on the shared show clock, with motion relative to each act."""

from bisect import bisect_right
from math import isfinite
import re

from video_library import ClipLibrary
from zone_outline import NEON_OUTLINE, validate_outline

MAX_ACTS = 48
MAX_VIDEO_ZONES = 4
ACT_CONTENTS = ("base", "black", "solid", "sky", "sleigh", "bedroom", "city", "image", "video", "shader", "outline")
MOTION = {
    "x": (0.5, -2.0, 3.0),
    "y": (0.5, -2.0, 3.0),
    "scale": (1.0, 0.02, 8.0),
    "rotation": (0.0, -3600.0, 3600.0),
    "opacity": (1.0, 0.0, 1.0),
}
DEFAULT_MOTION = tuple(spec[0] for spec in MOTION.values())
_ACT_FIELDS = {"name", "start", "end", "content", "media", "color", "fit", "fadeIn",
               "fadeOut", "crossfade", "offset", "speed", "motion", "outline"}


def _numeric(value, name, lo, hi):
    if type(value) not in (float, int) or not lo <= value <= hi or not isfinite(value):
        raise ValueError(f"{name} must be between {lo:g} and {hi:g}")
    return float(value)


def _motion_keys(raw, duration):
    if not isinstance(raw, list) or len(raw) > 64:
        raise ValueError("Expected up to 64 motion keyframes")
    keys = []
    for key in raw:
        if not isinstance(key, dict) or "t" not in key or key.keys() - (MOTION.keys() | {"t", "curve"}):
            raise ValueError("Invalid motion keyframe")
        curve = key.get("curve", "linear")
        if curve not in ("linear", "ease", "hold"):
            raise ValueError("Invalid motion interpolation")
        values = {name: _numeric(key.get(name, default), name, lo, hi)
                  for name, (default, lo, hi) in MOTION.items()}
        keys.append({"t": _numeric(key["t"], "Motion keyframe time", 0, duration),
                     **values, "curve": curve})
    keys.sort(key=lambda key: key["t"])
    if len(keys) != len({key["t"] for key in keys}):
        raise ValueError("Motion keyframes must have distinct times")
    return keys


def validate_acts(raw):
    if not isinstance(raw, list) or len(raw) > MAX_ACTS:
        raise ValueError(f"Expected up to {MAX_ACTS} acts on a zone")
    acts = []
    for index, act in enumerate(raw, 1):
        if not isinstance(act, dict) or act.keys() - _ACT_FIELDS:
            raise ValueError(f"Act {index} has invalid fields")
        name = act.get("name", f"Act {index}")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 48:
            raise ValueError("Act name must contain 1 to 48 characters")
        start = _numeric(act.get("start", 0), "Act start", 0, 86400)
        end = _numeric(act.get("end", start + 1), "Act end", 0, 86400)
        duration = end - start
        if duration < .01 - 1e-9:
            raise ValueError("Act duration must be at least 0.01 seconds")
        content, media = act.get("content", "base"), act.get("media", "")
        if content not in ACT_CONTENTS or not isinstance(media, str):
            raise ValueError("Invalid act content")
        if content == "video" and not ClipLibrary._valid_name(media):
            raise ValueError("Select an MP4 from the Clips library")
        if content == "image" and not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}", media):
            raise ValueError("Select a texture from the library")
        if content == "shader" and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", media):
            raise ValueError("Select a shader from the library")
        fit, color = act.get("fit", "contain"), act.get("color", "#ffffff")
        if fit not in ("contain", "cover"):
            raise ValueError("Invalid act fit")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            raise ValueError("Invalid act color")
        fade_in = _numeric(act.get("fadeIn", 0), "Fade in", 0, duration + 1e-9)
        fade_out = _numeric(act.get("fadeOut", 0), "Fade out", 0, duration + 1e-9)
        crossfade = _numeric(act.get("crossfade", 0), "Crossfade", 0, duration + 1e-9)
        if max(fade_in, crossfade) + fade_out > duration + 1e-9:
            raise ValueError("Act fades exceed its duration")
        acts.append({"name": name.strip(), "start": start, "end": end, "content": content,
                     "media": media if content in ("image", "video", "shader") else "", "color": color.lower(),
                     "fit": fit, "fadeIn": fade_in, "fadeOut": fade_out,
                     "offset": _numeric(act.get("offset", 0), "Media offset", 0, 86400),
                     "speed": _numeric(act.get("speed", 1), "Media speed", .1, 4),
                     "motion": _motion_keys(act.get("motion", []), duration + 1e-9),
                     **({"crossfade": crossfade} if crossfade else {}),
                     **({"outline": validate_outline(act.get("outline", NEON_OUTLINE))} if content == "outline" else {})})
    acts.sort(key=lambda act: act["start"])
    if any(left["end"] > right["start"] for left, right in zip(acts, acts[1:])):
        raise ValueError("Acts on the same zone cannot overlap")
    if any(act.get("crossfade") and (i == 0 or act["start"] - acts[i - 1]["end"] > 1e-9)
           for i, act in enumerate(acts)):
        raise ValueError("A crossfade needs an immediately preceding act on the same zone")
    return acts


def only_pictures(zone, acts):
    """Whether pictures laid over the zone, one at a time, are all its acts ever show (output_gl draws those apart)."""
    return zone["mode"] == "mask" or zone["mode"] != "outline" and all(
        act["content"] in ("base", "image") and not act.get("crossfade") and "_previous" not in act for act in acts)


def motion_at(keys, position):
    if not keys:
        return DEFAULT_MOTION
    index = bisect_right(keys, position, key=lambda key: key["t"])
    left = keys[max(0, index - 1)]
    if index == 0 or index == len(keys) or left["curve"] == "hold":
        return tuple(left[name] for name in MOTION)
    right = keys[index]
    fraction = (position - left["t"]) / (right["t"] - left["t"])
    if left["curve"] == "ease":
        fraction = fraction * fraction * (3 - 2 * fraction)
    return tuple(left[name] + fraction * (right[name] - left[name]) for name in MOTION)


def _act_frame(act, local, envelope):
    return {**act, "local": local, "envelope": envelope, "transform": motion_at(act["motion"], local)}


def active_act(acts, position):
    """Resolve the active act and its outgoing source during a direct crossfade."""
    index = bisect_right(acts, position, key=lambda act: act["start"]) - 1
    if index < 0 or position >= acts[index]["end"]:
        return None
    act = acts[index]
    local = position - act["start"]
    remaining = act["end"] - position
    crossfade = act.get("crossfade", 0)
    fade_in = 0 if crossfade else act["fadeIn"]
    next_crossfade = index + 1 < len(acts) and acts[index + 1].get("crossfade", 0)
    fade_out = 0 if next_crossfade else act["fadeOut"]
    envelope = min(1.0, local / fade_in if fade_in else 1.0,
                   remaining / fade_out if fade_out else 1.0)
    frame = _act_frame(act, local, envelope)
    if index and local < crossfade:
        previous = acts[index - 1]
        frame["_previous"] = _act_frame(previous, position - previous["start"], 1.0)
        frame["_crossfade_mix"] = local / crossfade
    return frame


def check_video_capacity(zones):
    events = []
    for zone in zones:
        if zone["enabled"] and zone["mode"] != "mask":
            acts = zone.get("acts", ())
            for index, act in enumerate(acts):
                if act["content"] == "video":
                    extension = acts[index + 1].get("crossfade", 0) if index + 1 < len(acts) else 0
                    events.extend(((act["start"], 1), (act["end"] + extension, -1)))
    active = 0
    for _, change in sorted(events):
        active += change
        if active > MAX_VIDEO_ZONES:
            raise ValueError(f"One output can play at most {MAX_VIDEO_ZONES} MP4 acts at the same time")
