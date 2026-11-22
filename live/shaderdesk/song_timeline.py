"""song_timeline.py – compact, dependency-free helpers for song marker timelines."""

import bisect
import math

__all__ = ["normalize_song", "latest_marker"]



def _is_printable_str(value: str, max_len: int) -> bool:
    if not isinstance(value, str):
        return False
    if len(value) > max_len:
        return False
    return not value or value.isprintable()


def _validate_marker(raw_marker, index: int):
    if not isinstance(raw_marker, dict):
        raise TypeError(f"markers[{index}] must be a dict")

    allowed_keys = {"time", "name", "scene", "lyric"}
    unknown = set(raw_marker.keys()) - allowed_keys
    if unknown:
        raise ValueError(f"markers[{index}] has unknown keys: {sorted(unknown)}")

    # time: required, finite float in [0, 2700], reject bool
    if "time" not in raw_marker:
        raise ValueError(f"markers[{index}] missing required key 'time'")
    t = raw_marker["time"]
    if isinstance(t, bool):
        raise TypeError(f"markers[{index}].time must be a float, not bool")
    if not isinstance(t, (int, float)):
        raise TypeError(f"markers[{index}].time must be a number")
    t = float(t)
    if not math.isfinite(t):
        raise ValueError(f"markers[{index}].time must be finite")
    if t < 0.0 or t > 2700.0:
        raise ValueError(f"markers[{index}].time out of range [0, 2700]")

    # name: optional, default ""
    name = raw_marker.get("name", "")
    if not _is_printable_str(name, 64):
        raise ValueError(f"markers[{index}].name must be a printable str <= 64 chars")

    # scene: optional, default None; if present must be None or nonempty printable str <= 64
    scene = raw_marker.get("scene", None)
    if scene is not None:
        if not _is_printable_str(scene, 64):
            raise ValueError(f"markers[{index}].scene must be a printable str <= 64 chars")
        if len(scene) == 0:
            raise ValueError(f"markers[{index}].scene must be nonempty if not None")

    # lyric: optional, default ""
    lyric = raw_marker.get("lyric", "")
    if not _is_printable_str(lyric, 64):
        raise ValueError(f"markers[{index}].lyric must be a printable str <= 64 chars")

    return {"time": t, "name": name, "scene": scene, "lyric": lyric}


def normalize_song(raw):
    """Normalize a raw song dict. Returns None if raw is None, else a detached dict."""
    if raw is None:
        return None

    if not isinstance(raw, dict):
        raise TypeError("raw must be a dict or None")

    allowed_top = {"id", "markers"}
    unknown_top = set(raw.keys()) - allowed_top
    if unknown_top:
        raise ValueError(f"unknown top-level keys: {sorted(unknown_top)}")

    # id: required, 32-char lowercase hex string
    if "id" not in raw:
        raise ValueError("missing required key 'id'")
    song_id = raw["id"]
    if not isinstance(song_id, str):
        raise TypeError("'id' must be a str")
    if len(song_id) != 32:
        raise ValueError("'id' must be exactly 32 characters")
    hex_chars = set("0123456789abcdef")
    if not all(c in hex_chars for c in song_id):
        raise ValueError("'id' must be lowercase hex")

    # markers: optional, max 256
    raw_markers = raw.get("markers", [])
    if not isinstance(raw_markers, list):
        raise TypeError("'markers' must be a list")
    if len(raw_markers) > 256:
        raise ValueError("'markers' must have at most 256 entries")

    markers = []
    seen_times = set()
    for i, rm in enumerate(raw_markers):
        m = _validate_marker(rm, i)
        t = m["time"]
        # Reject duplicate times (use rounded to avoid float equality issues?
        # Spec says "reject duplicate times", so exact float equality is fine)
        if t in seen_times:
            raise ValueError(f"duplicate marker time {t}")
        seen_times.add(t)
        markers.append(m)

    # Sort by time (stable; ties already rejected)
    markers.sort(key=lambda m: m["time"])

    return {"id": song_id, "markers": markers}


def latest_marker(markers, time):
    """Return index of the latest marker with time <= given time, or None.

    Uses bisect for efficiency. Markers must be sorted by time (as produced by normalize_song).
    """
    if not markers:
        return None

    # Extract times for bisect
    times = [m["time"] for m in markers]

    # bisect_right gives insertion point to the right of any existing entries equal to time.
    # We want the last index where marker_time <= time.
    idx = bisect.bisect_right(times, time) - 1

    if idx < 0:
        return None

    return idx


def merge_takes(song, takes, duration):
    if not takes:
        return song
    out = {"id": song["id"], "markers": [dict(m) for m in song["markers"]]}
    existing = {m["time"]: m for m in out["markers"]}
    for take in takes:
        t = round(take["time"], 3)
        if t < 0 or t > duration:
            continue
        if t in existing:
            existing[t]["scene"] = take["scene"]
        elif len(out["markers"]) < 256:
            marker = {"time": t, "name": take["name"], "scene": take["scene"], "lyric": take.get("lyric", "")}
            out["markers"].append(marker)
            existing[t] = marker
    return out
