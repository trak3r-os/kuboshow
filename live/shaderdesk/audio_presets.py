"""Library shows that react to live audio input."""

PRESETS = {
    "aurora": {
        "name": "Aurora",
        "description": "The volume illuminates the bands, the mids displace them, and the highs accelerate the movement.",
        "shader": "aurora_de_tinta",
        "base": {"hue": 0.35, "level": 0.25, "speed": 0.45},
        "bindings": (
            ("rms", "level", 0.25, 1.0),
            ("mid", "hue", 0.35, 0.85),
            ("high", "speed", 0.45, 1.2),
        ),
    },
    "pulso_3d": {
        "name": "3D pulse",
        "description": "The object expands to the beat. The bass highlights it and the treble speeds up its rotation.",
        "shader": "cintas_de_luz",
        "base": {"deckB": "object", "model": "torus", "material": "cromo",
                 "mix": 0.30, "spin": 0.25, "level": 0.4},
        "bindings": (
            ("beat", "pulse", 0.0, 0.9),
            ("bass", "mix", 0.30, 0.80),
            ("high", "spin", 0.25, 0.85),
        ),
    },
    "osciloscopio": {
        "name": "Oscilloscope",
        "description": "Bass speeds up the stroke, mid-range changes its color, and treble reinforces the brightness.",
        "shader": "osciloscopio_lissajous",
        "base": {"hue": 0.48, "level": 0.18, "speed": 0.65, "mando4": 0.15},
        "bindings": (
            ("bass", "speed", 0.65, 1.65),
            ("mid", "hue", 0.48, 0.95),
            ("high", "mando4", 0.15, 1.0),
            ("rms", "level", 0.18, 0.95),
        ),
    },
    "warp_drive": {
        "name": "Warp Drive",
        "description": "Bass band drives the warp speed, upper mids stretch the streaks and the beat flashes the colour.",
        "shader": "starfield_warp",
        "base": {"mando1": 0.3, "mando2": 0.4, "mando3": 0.6, "mando4": 0.2},
        "bindings": (
            ("b2", "mando1", 0.3, 1.0),
            ("b5", "mando2", 0.4, 0.95),
            ("beat", "mando4", 0.2, 0.9),
        ),
    },
    "twister_bands": {
        "name": "Twister Bands",
        "description": "Low mids twist the bar, high mids spin it and the treble band widens it.",
        "shader": "twister",
        "base": {"mando1": 0.3, "mando2": 0.3, "mando3": 0.4, "mando4": 0.0},
        "bindings": (
            ("b3", "mando1", 0.3, 1.0),
            ("b6", "mando2", 0.3, 0.95),
            ("b8", "mando3", 0.4, 0.9),
        ),
    },
    "bob_pulse": {
        "name": "Bob Pulse",
        "description": "The bass band speeds the ribbon, the mids lengthen the trail and the beat swells the bobs.",
        "shader": "shadebob_cross",
        "base": {"mando1": 0.3, "mando2": 0.5, "mando3": 0.3, "mando4": 0.1},
        "bindings": (
            ("b1", "mando1", 0.3, 1.0),
            ("b4", "mando2", 0.5, 0.95),
            ("beat", "mando3", 0.3, 0.9),
        ),
    },
    "spectrum_bands": {
        "name": "Spectrum Bands",
        "description": "Eight octave bars read the live bands directly. The bass sets the bar gain, the mids glow and the beat shifts the hue.",
        "shader": "spectrum_bands",
        "base": {"mando1": 0.6, "mando2": 0.6, "mando3": 0.4, "mando4": 0.0},
        "bindings": (
            ("b2", "mando1", 0.5, 1.0),
            ("b5", "mando3", 0.3, 0.9),
            ("beat", "mando4", 0.0, 0.6),
        ),
    },
    "pulsar_ridges": {
        "name": "Pulsar Ridges",
        "description": "The spectrum leaves a trail of stacked ridges. The beat raises the peaks and the treble thickens the lines.",
        "shader": "pulsr_ridges",
        "base": {"mando1": 0.5, "mando2": 0.5, "mando3": 0.4, "mando4": 0.6},
        "bindings": (
            ("beat", "mando1", 0.45, 0.8),
            ("high", "mando3", 0.3, 0.9),
        ),
    },
    "pulsar_wormhole": {
        "name": "Pulsar Wormhole",
        "description": "Rings of past spectrum fly past. The beat pushes the peaks inwards and the volume adds glow.",
        "shader": "pulsr_wormhole",
        "base": {"mando1": 0.5, "mando2": 0.6, "mando3": 0.4, "mando4": 0.4},
        "bindings": (
            ("beat", "mando1", 0.45, 0.95),
            ("rms", "bloom", 0.0, 0.7),
        ),
    },
}


def list_presets():
    return [{"id": ident, "name": entry["name"], "description": entry["description"]}
            for ident, entry in PRESETS.items()]


def show_document(ident):
    if not isinstance(ident, str) or ident not in PRESETS:
        raise ValueError("Unknown audio preset")
    preset = PRESETS[ident]
    name = preset["name"]
    return {
        "name": name,
        "duration": 60.0,
        "loop": True,
        "bindings": [{"source": f"audio.{source}", "param": param, "low": low, "high": high}
                     for source, param, low, high in preset["bindings"]],
        "scenes": [{"name": name, "shader": preset["shader"],
                    "base": {"deckA": "neon", "text": "", **preset["base"]}}],
        "cues": [name],
    }
