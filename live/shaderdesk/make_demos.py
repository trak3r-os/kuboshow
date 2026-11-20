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

def main():
    os.makedirs("demos", exist_ok=True)

    demos = [
        ("apertura.json", create_demo_apertura()),
        ("audio_reactivo.json", create_demo_audio_reactivo()),
        ("midi_live.json", create_demo_midi_live()),
        ("dos_proyectores.json", create_demo_dos_proyectores())
    ]

    for filename, demo in demos:
        path = os.path.join("demos", filename)
        with open(path, 'w') as f:
            json.dump(demo, f, indent=2)
        print(f"Generated and validated {filename}")

if __name__ == "__main__":
    main()
