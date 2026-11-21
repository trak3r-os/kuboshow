"""Shows de la biblioteca que reaccionan a la entrada de audio en directo."""

PRESETS = {
    "aurora": {
        "name": "Aurora",
        "description": "El volumen ilumina las bandas, los medios las desplazan y los agudos aceleran el movimiento.",
        "shader": "aurora_de_tinta",
        "base": {"hue": 0.35, "level": 0.25, "speed": 0.45},
        "bindings": (
            ("rms", "level", 0.25, 1.0),
            ("mid", "hue", 0.35, 0.85),
            ("high", "speed", 0.45, 1.2),
        ),
    },
    "pulso_3d": {
        "name": "Pulso 3D",
        "description": "El objeto se expande al compás. Los graves lo destacan y los agudos aceleran su giro.",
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
        "name": "Osciloscopio",
        "description": "Los graves aceleran el trazo, los medios cambian su color y los agudos refuerzan el brillo.",
        "shader": "osciloscopio_lissajous",
        "base": {"hue": 0.48, "level": 0.18, "speed": 0.65, "mando4": 0.15},
        "bindings": (
            ("bass", "speed", 0.65, 1.65),
            ("mid", "hue", 0.48, 0.95),
            ("high", "mando4", 0.15, 1.0),
            ("rms", "level", 0.18, 0.95),
        ),
    },
}


def list_presets():
    return [{"id": ident, "name": entry["name"], "description": entry["description"]}
            for ident, entry in PRESETS.items()]


def show_document(ident):
    if not isinstance(ident, str) or ident not in PRESETS:
        raise ValueError("Preset de audio desconocido")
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
