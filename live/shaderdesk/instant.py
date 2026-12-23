"""Instant looks, effect hits and the autopilot: what the Play page and the default Launchpad map launch.

Commands (`Store.play`, POST /api/play, and controller pads through the action {"type": "play", "command": ...}):
    {"action": "look", "id": LOOK}          crossfade to a look; the mapping (outputs and zones) is not touched
    {"action": "next"}                      the next look of the current mood
    {"action": "surprise"}                  a random look
    {"action": "hit", "id": HIT, "on": bool} an effect while it is held
    {"action": "autopilot", "on"?: bool, "mood"?: MOOD, "seconds"?: n}   without "on" it toggles
    {"action": "music", "on"?: bool}        let the sound move the look; without "on" it toggles
    {"action": "tap"}                       tap tempo
Status (`state["play"]`): {"look": id|None, "mood": id|None, "hits": [ids held], "music": bool,
                           "autopilot": {"on": bool, "mood": id|"all", "seconds": n, "remaining": n|None}}
"""

# id, label, pad colour (launchpad.COLORS)
MOODS = (
    ("party", "Party", "pink"),
    ("chill", "Chill", "cyan"),
    ("cosmos", "Cosmos", "violet"),
    ("retro", "Retro", "orange"),
    ("organic", "Organic", "green"),
)
MOOD_IDS = tuple(mood[0] for mood in MOODS)
LOOKS_PER_MOOD = 8

# id, label, pad colour: eight, one per pad of a row
HITS = (
    ("flash", "Flash", "white"),
    ("strobe", "Strobe", "yellow"),
    ("glitch", "Glitch", "red"),
    ("kaleido", "Kaleidoscope", "violet"),
    ("swirl", "Swirl", "blue"),
    ("trails", "Trails", "cyan"),
    ("pixels", "Pixels", "green"),
    ("thermal", "Heat", "orange"),
)
HIT_IDS = tuple(hit[0] for hit in HITS)
ACTIONS = ("look", "next", "surprise", "hit", "autopilot", "music", "tap")

# {"id", "name", "mood", "shader", "base"}: LOOKS_PER_MOOD for each mood, in MOODS order
LOOKS = tuple({"id": "%s_%d" % (mood, n), "name": "%s %d" % (label, n), "mood": mood, "shader": "neon", "base": {}}
              for mood, label, _ in MOODS for n in range(1, LOOKS_PER_MOOD + 1))
LOOK_IDS = tuple(look["id"] for look in LOOKS)
