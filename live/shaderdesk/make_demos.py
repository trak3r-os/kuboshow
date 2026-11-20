import os
import json
from model import validate

def create_demo_apertura():
    """Create 'apertura' demo with smooth timeline for hue/speed/level."""
    demo = {
        "name": "Apertura",
        "duration": 30.0,
        "loop": False,
        "base": {
            "hue": 0.5,
            "speed": 1.0,
            "level": 0.0,
            "deckA": "neon",
            "deckB": "object",
            "mix": 0.0,
            "blend": "normal"
        },
        "tracks": [
            {
                "param": "hue",
                "keys": [
                    {"t": 0.0, "value": 0.0, "curve": "linear"},
                    {"t": 10.0, "value": 0.5, "curve": "linear"},
                    {"t": 20.0, "value": 1.0, "curve": "linear"}
                ]
            },
            {
                "param": "speed",
                "keys": [
                    {"t": 0.0, "value": 0.5, "curve": "linear"},
                    {"t": 15.0, "value": 1.5, "curve": "linear"},
                    {"t": 25.0, "value": 2.5, "curve": "linear"}
                ]
            },
            {
                "param": "level",
                "keys": [
                    {"t": 0.0, "value": 0.0, "curve": "linear"},
                    {"t": 5.0, "value": 0.5, "curve": "linear"},
                    {"t": 10.0, "value": 1.0, "curve": "linear"}
                ]
            }
        ],
        "bindings": [],
        "outputs": [
            {
                "name": "main",
                "enabled": True,
                "region": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
                "crop": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "blend": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "gamma": 1.0,
                "brightness": 1.0,
                "corners": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
                "testPattern": False
            }
        ]
    }
    return validate(demo)

def create_demo_audio_reactivo():
    """Create 'audio_reactivo' demo with audio bindings."""
    demo = {
        "name": "Audio Reactivo",
        "duration": 60.0,
        "loop": True,
        "base": {
            "hue": 0.5,
            "speed": 1.0,
            "level": 0.7,
            "deckA": "texture",
            "deckB": "grid",
            "mix": 0.5,
            "blend": "screen"
        },
        "tracks": [],
        "bindings": [
            {
                "source": "audio.bass",
                "param": "level",
                "low": 0.3,
                "high": 1.0
            },
            {
                "source": "audio.mid",
                "param": "hue",
                "low": 0.0,
                "high": 1.0
            },
            {
                "source": "audio.high",
                "param": "speed",
                "low": 0.5,
                "high": 2.0
            },
            {
                "source": "audio.beat",
                "param": "blend",
                "low": "normal",
                "high": "screen"
            }
        ],
        "outputs": [
            {
                "name": "main",
                "enabled": True,
                "region": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
                "crop": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "blend": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "gamma": 1.0,
                "brightness": 1.0,
                "corners": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
                "testPattern": False
            }
        ]
    }
    return validate(demo)

def create_demo_midi_live():
    """Create 'midi_live' demo with MIDI bindings."""
    demo = {
        "name": "MIDI Live",
        "duration": 120.0,
        "loop": True,
        "base": {
            "hue": 0.5,
            "speed": 1.0,
            "level": 0.7,
            "deckA": "live",
            "deckB": "neon",
            "mix": 0.5,
            "blend": "add"
        },
        "tracks": [],
        "bindings": [
            {
                "source": "midi.cc.1.1",
                "param": "hue",
                "low": 0.0,
                "high": 1.0
            },
            {
                "source": "midi.cc.1.2",
                "param": "speed",
                "low": 0.5,
                "high": 2.0
            },
            {
                "source": "midi.cc.1.3",
                "param": "level",
                "low": 0.0,
                "high": 1.0
            },
            {
                "source": "midi.cc.1.4",
                "param": "mix",
                "low": 0.0,
                "high": 1.0
            },
            {
                "source": "midi.cc.1.5",
                "param": "rotX",
                "low": -180.0,
                "high": 180.0
            },
            {
                "source": "midi.cc.1.6",
                "param": "rotY",
                "low": -180.0,
                "high": 180.0
            },
            {
                "source": "midi.cc.1.7",
                "param": "rotZ",
                "low": -180.0,
                "high": 180.0
            },
            {
                "source": "midi.cc.1.8",
                "param": "scale",
                "low": 0.5,
                "high": 2.0
            }
        ],
        "outputs": [
            {
                "name": "main",
                "enabled": True,
                "region": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
                "crop": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "blend": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "gamma": 1.0,
                "brightness": 1.0,
                "corners": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
                "testPattern": False
            }
        ]
    }
    return validate(demo)

def create_demo_dos_proyectores():
    """Create 'dos_proyectores' demo with two overlapping outputs."""
    demo = {
        "name": "Dos Proyectores",
        "duration": 90.0,
        "loop": True,
        "base": {
            "hue": 0.5,
            "speed": 1.0,
            "level": 0.7,
            "deckA": "texture",
            "deckB": "grid",
            "mix": 0.5,
            "blend": "screen"
        },
        "tracks": [
            {
                "param": "hue",
                "keys": [
                    {"t": 0.0, "value": 0.0, "curve": "linear"},
                    {"t": 30.0, "value": 0.5, "curve": "linear"},
                    {"t": 60.0, "value": 1.0, "curve": "linear"}
                ]
            }
        ],
        "bindings": [],
        "outputs": [
            {
                "name": "proyector1",
                "enabled": True,
                "region": {"x": 0.0, "y": 0.0, "w": 0.5, "h": 1.0},
                "crop": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "blend": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "gamma": 1.0,
                "brightness": 1.0,
                "corners": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
                "testPattern": False
            },
            {
                "name": "proyector2",
                "enabled": True,
                "region": {"x": 0.5, "y": 0.0, "w": 0.5, "h": 1.0},
                "crop": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "blend": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
                "gamma": 1.0,
                "brightness": 1.0,
                "corners": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
                "testPattern": False
            }
        ]
    }
    return validate(demo)

DEMOS_NUEVAS = {
    "espectro_de_apertura": {
        "title": "Espectro de Apertura",
        "bpm": 96,
        "model": "doble_anillo",
        "material": "esmalte",
        "font": "sans",
        "image": "circuitos",
        "text": "APERTURA",
        "depth": 0.55,
    },
    "marea_y_cristal": {
        "title": "Marea y Cristal",
        "bpm": 108,
        "model": "bipiramide",
        "material": "obsidiana",
        "font": "serif",
        "image": "marmol",
        "text": "MAREA",
        "depth": 0.42,
    },
    "trama_de_cobre": {
        "title": "Trama de Cobre",
        "bpm": 120,
        "model": "torus",
        "material": "cian",
        "font": "sans",
        "image": "circuitos",
        "text": "TRAMA",
        "depth": 0.68,
    },
    "cenit_nocturno": {
        "title": "Cenit Nocturno",
        "bpm": 132,
        "model": "supershape",
        "material": "cromo",
        "font": "serif",
        "image": "marmol",
        "text": "CENIT",
        "depth": 0.5,
    },
}

_SHADER_BY_ID = {
    "espectro_de_apertura": ["cintas_de_luz", "marea_de_mercurio", "aurora_de_tinta"],
    "marea_y_cristal": ["escamas_de_cobre", "reloj_de_ion", "arrecife_fotonico"],
    "trama_de_cobre": ["cristal_de_fase", "cintas_de_luz", "escamas_de_cobre"],
    "cenit_nocturno": ["aurora_de_tinta", "reloj_de_ion", "marea_de_mercurio"],
}

_SCENE_NAMES = {
    "espectro_de_apertura": ["Apertura", "Refracción", "Cierre"],
    "marea_y_cristal": ["Oleaje", "Cristal", "Retorno"],
    "trama_de_cobre": ["Trama", "Filamento", "Sello"],
    "cenit_nocturno": ["Cenit", "Nocturno", "Umbral"],
}


def _demo_original(ident, values):
    shaders, names = _SHADER_BY_ID[ident], _SCENE_NAMES[ident]
    default = {key: values[key] for key in ("model", "material", "font", "image", "depth")}
    default.update(deckA="neon", hue=.5, level=.8, spin=.24, scale=1.05)
    scenes = []
    for name, shader, deck, mix, fade in zip(names, shaders, ("object", "text", "texture"),
                                             (.43, .52, .29), (0., .85, 1.25)):
        base = dict(default, deckB=deck, mix=mix, text=values["text"] if deck == "text" else "")
        scenes.append(dict(name=name, shader=shader, base=base, fade=fade))
    triggers = [
        dict(id=f"cue-{i + 1}", name=name, source="clock.bar",
             cond=dict(type="every", n=period), action=dict(type="scene", name=name))
        for i, (name, period) in enumerate(zip(names, (5, 2, 3)))
    ]
    triggers.append(dict(id="pad-texto", name="Pad de texto", source="midi.note.1.36",
                         cond=dict(type="rise"), action=dict(type="scene", name=names[1]),
                         quantize="beat"))
    return validate(dict(
        name=values["title"], author="Equipo de KuboShow Live", license="MIT", duration=180., loop=True,
        base=scenes[0]["base"], scenes=scenes, cues=names, triggers=triggers,
        tempo=dict(enabled=True, mode="manual", bpm=values["bpm"],
                   lfos=[dict(id=1, wave="sine", beats=8), dict(id=2, wave="triangle", beats=4)]),
        bindings=[dict(source="lfo.1", param="rotY", low=-38, high=38),
                  dict(source="lfo.2", param="hue", low=.3, high=.8)],
    ))



def main():
    os.makedirs("demos", exist_ok=True)

    demos = [
        ("apertura.json", create_demo_apertura()),
        ("audio_reactivo.json", create_demo_audio_reactivo()),
        ("midi_live.json", create_demo_midi_live()),
        ("dos_proyectores.json", create_demo_dos_proyectores())
    ]

    demos.extend((ident + ".json", _demo_original(ident, values))
                 for ident, values in DEMOS_NUEVAS.items())
    for filename, demo in demos:
        path = os.path.join("demos", filename)
        with open(path, 'w') as f:
            json.dump(demo, f, indent=2)
        print(f"Generated and validated {filename}")

if __name__ == "__main__":
    main()
