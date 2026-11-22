def validate_event(raw):
    if raw is None:
        return {"notes": {}, "timers": {}, "score": {"home": 0, "away": 0}, "fallback": None}
    if not isinstance(raw, dict):
        raise ValueError("Event must be a dict or None")

    # Validate notes
    notes = raw.get("notes", {})
    if not isinstance(notes, dict):
        raise ValueError("Notes must be a dict")
    for scene, desc in notes.items():
        if not isinstance(scene, str) or not scene or len(scene) > 64 or not scene.isprintable():
            raise ValueError(f"Invalid scene name: {scene}")
        if not isinstance(desc, str) or len(desc) > 300 or "\n" in desc:
            raise ValueError(f"Invalid note for {scene}")
    if len(notes) > 64:
        raise ValueError("Too many notes")

    # Validate timers
    timers = raw.get("timers", {})
    if not isinstance(timers, dict):
        raise ValueError("Timers must be a dict")
    for scene, secs in timers.items():
        if not isinstance(scene, str) or not scene or len(scene) > 64 or not scene.isprintable():
            raise ValueError(f"Invalid scene name: {scene}")
        if not isinstance(secs, int) or secs < 0 or secs > 86400:
            raise ValueError(f"Invalid timer for {scene}")
    if len(timers) > 64:
        raise ValueError("Too many timers")

    # Validate score
    score = raw.get("score", {"home": 0, "away": 0})
    if not isinstance(score, dict):
        raise ValueError("Score must be a dict")
    for team, val in score.items():
        if team not in ("home", "away"):
            raise ValueError(f"Unknown team: {team}")
        if not isinstance(val, int) or val < 0 or val > 999:
            raise ValueError(f"Invalid score for {team}")

    # Validate fallback
    fallback = raw.get("fallback")
    if fallback is not None and (not isinstance(fallback, str) or len(fallback) > 300):
        raise ValueError("Invalid fallback")

    # Check for unknown keys
    valid_keys = {"notes", "timers", "score", "fallback"}
    for key in raw:
        if key not in valid_keys:
            raise ValueError(f"Unknown key: {key}")

    return {
        "notes": notes,
        "timers": timers,
        "score": {"home": score.get("home", 0), "away": score.get("away", 0)},
        "fallback": fallback
    }

def rundown_status(event, scenes, cues, live, now, entered_at):
    if not event:
        return {"current": None, "next": None, "notes": None, "timer": None, "score": {"home": 0, "away": 0}}

    current = live.get("current")
    cue_idx = live.get("cue")

    # Find next cue
    next_index = 0 if cue_idx is None else cue_idx + 1
    next_cue = cues[next_index] if next_index < len(cues) else None

    # Calculate timer
    timer = None
    if current and current in event["timers"]:
        duration = event["timers"][current]
        elapsed = max(0, now - entered_at)
        timer = max(0, duration - elapsed)

    return {
        "current": current,
        "next": next_cue,
        "notes": event["notes"].get(current) if current else None,
        "timer": timer,
        "score": event["score"]
    }
