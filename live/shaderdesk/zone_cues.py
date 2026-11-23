"""Validation and ordering for projection cue points on the shared timeline."""

import re

MAX_ZONE_CUES = 64
MAX_CUE_NAME = 48
_CUE_ID = re.compile(r"[A-Za-z0-9_-]{1,48}")


def validate_zone_cues(raw, duration):
    if not isinstance(raw, list) or len(raw) > MAX_ZONE_CUES:
        raise ValueError(f"Use a list of up to {MAX_ZONE_CUES} projection cues.")

    result = []
    seen = set()
    for cue in raw:
        if not isinstance(cue, dict) or set(cue) != {"id", "name", "time"}:
            raise ValueError("Each projection cue needs an ID, name and time.")
        ident, name, time = cue["id"], cue["name"], cue["time"]
        if not isinstance(ident, str) or not _CUE_ID.fullmatch(ident) or ident in seen:
            raise ValueError("Projection cue IDs must be valid and unique.")
        if not isinstance(name, str):
            raise ValueError("Projection cue names must be text.")
        name = name.strip()
        if not 1 <= len(name) <= MAX_CUE_NAME or not name.isprintable():
            raise ValueError(f"Projection cue names must have 1–{MAX_CUE_NAME} printable characters.")
        if type(time) not in (int, float) or not 0 <= time < duration:
            raise ValueError("Projection cue time must be inside the show.")
        seen.add(ident)
        result.append({"id": ident, "name": name, "time": float(time)})
    return sorted(result, key=lambda cue: cue["time"])
