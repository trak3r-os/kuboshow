"""VJ show model: parameter specs, validation, and document canonicalization."""
import re

import math

import proyeccion
from song_timeline import normalize_song
from event_settings import validate_event
from binding_response import normalize_response
from layers import validate_layers
from morph import validate_morph
from overlay import validate_overlay
from performance_model import control_spec, validate_performance
from tempo import PHRASE_BARS
from zone_cues import validate_zone_cues

# ---------------------------------------------------------------------------
# Parameter specifications
# ---------------------------------------------------------------------------

def _num(label, group, default, minv, maxv, step):
    return {
        "label": label,
        "group": group,
        "type": "number",
        "default": default,
        "min": minv,
        "max": maxv,
        "step": step,
    }


def _bool(label, group, default):
    return {
        "label": label,
        "group": group,
        "type": "bool",
        "default": default,
    }


def _text(label, group, default, max_len=64):
    return {
        "label": label,
        "group": group,
        "type": "text",
        "default": default,
        "max_len": max_len,
    }


def _enum(label, group, default, options):
    return {
        "label": label,
        "group": group,
        "type": "enum",
        "default": default,
        "options": list(options),
    }


# Build PARAMS dict via readable helpers and loops.
PARAMS = {}

# --- Global / color ---
PARAMS["hue"] = _num("Hue", "Global", 0.5, 0.0, 1.0, 0.01)
PARAMS["speed"] = _num("Speed", "Global", 1.0, -3.0, 3.0, 0.01)
PARAMS["level"] = _num("Level", "Global", 0.7, 0.0, 1.0, 0.01)
# Free knobs of the active shader: each shader decides what they do (header `// Mando: K = Etiqueta`)
# and, as they are normal parameters, they are linked to LFO, MIDI, audio, OSC or clock like any other.
for _k in range(1, 5):
    PARAMS[f"mando{_k}"] = _num(f"Knob {_k}", "Shader", 0.5, 0.0, 1.0, 0.01)
PARAMS["blackout"] = _bool("Blackout", "Global", False)
PARAMS["freeze"] = _bool("Freeze output", "Global", False)
PARAMS["freeze"]["live"] = True
# Live operator switches: never part of a show (not saved, not loaded, not on a timeline).
LIVE_PARAMS = frozenset(("blackout", "freeze"))
PARAMS["text"] = _text("Title", "Global", "KuboShow", 64)

# --- Deck A / Deck B (enum decks) ---
_DECK_OPTIONS = ["neon", "texture", "object", "text", "grid", "live", "sprite"]
for _deck in ("A", "B"):
    PARAMS["deck" + _deck] = _enum(
        "Deck " + _deck, "Decks", "neon" if _deck == "A" else "object", _DECK_OPTIONS
    )

PARAMS["material"] = _enum(
    label="Material", group="Decks", default="weave",
    options=["weave", "cobre", "cian", "holograma", "cromo", "esmalte", "obsidiana", "alambre", "rayosx",
             "metal_azul", "metal_oxidado", "terrazo", "terciopelo", "placa", "cuadros", "losa"],
)

# --- 3D object Layer (decks_object.py): OBJ model from assets/models, rotation, pulse and light ---
# The "model" options must match assets/models (checked by test_decks_object).
PARAMS["model"] = _enum(
    "Model", "3D object", "torus",
    [
        "adn", "ancho_constante", "beveled_cube", "bipiramide", "blub",
        "bob", "boombox", "botella_klein", "brass_vase_01", "bronze_ray_statue",
        "bronze_shark_statue", "bronze_whale_statue", "bull_head", "carved_wooden_elephant", "ceramic_vase_01",
        "chandelier_01", "cilindro_tapas", "ciudad", "concrete_cat_statue", "csaszar",
        "doble_anillo", "dodecaedro", "esfera_uv", "estrella_cristal", "garden_gnome",
        "gothic_statue", "horse_head", "horse_statue_01", "icosphere", "lion_head",
        "marble_bust_01", "mobius", "octaedro", "oloid", "papel_arrugado",
        "prism", "rubber_duck_toy", "spot", "supershape", "terrain",
        "tetraedro", "torre_reticular", "torus", "torus_knot_2_5", "trefoil_knot",
        "vintage_microscope"
    ],
)
PARAMS["spin"] = _num("Auto rotation", "3D object", 0.3, -2.0, 2.0, 0.01)
PARAMS["pulse"] = _num("Pulse", "3D object", 0.0, 0.0, 1.0, 0.01)
PARAMS["luz"] = _num("Light (azimuth)", "3D object", 35.0, -180.0, 180.0, 1.0)
# 3D text (decks_text.py): the text is the global parameter "text"; depth = thickness of the extrusion
PARAMS["depth"] = _num("Text depth", "3D text", 0.25, 0.02, 1.0, 0.01)
PARAMS["font"] = _enum("Typography", "3D text", "sans", ["sans", "serif", "pixel", "pixelify", "silk", "terminal",
                                                           "militar", "orbitron", "audio", "bungee", "techmono",
                                                           "michroma"])
# The operator's uploads (brand_assets adds them to the options). A show may name one this desk does not have:
# it still loads, and the deck shows its default with an error.
PARAMS["model"]["user_pattern"] = r"logo_[a-z0-9_]{1,40}"
PARAMS["font"]["user_pattern"] = r"user_[a-z0-9_]{1,40}"
PARAMS["font"]["option_labels"] = {
    "sans": "DejaVu Sans Bold", "serif": "DejaVu Serif Bold",
    "pixel": "Press Start 2P (8 bits)", "pixelify": "Pixelify Sans", "silk": "Silkscreen Bold",
    "terminal": "VT323 (terminal)", "militar": "Black Ops One", "orbitron": "Orbitron (sci-fi)",
    "audio": "Audiowide", "bungee": "Bungee", "techmono": "Share Tech Mono", "michroma": "Michroma"}

# --- Image, video and iChannel0..3 channels (decks_texture.py) ---
# The options come from the REAL files in assets/ at startup (catalog.listar_assets): a
# new asset appears when restarting the desk. ch0..ch3 replace the channels of the final pass of
# a Shadertoy shader ("auto" = what the shader declares).
import catalog as _catalog  # noqa: E402  (stdlib; sin GL)

_IMAGENES = _catalog.nombres_imagen() or ["auto"]
_VIDEOS = _catalog.nombres_video() or ["auto"]
PARAMS["image"] = _enum(
    "Image", "Image and video", "circuitos" if "circuitos" in _IMAGENES else _IMAGENES[0], _IMAGENES
)
# Uploaded pictures (user_images adds them to the options): a show may name one this desk does not have.
PARAMS["image"]["user_pattern"] = r"upload_[a-z0-9_]{1,56}"
PARAMS["video"] = _enum("Video", "Image and video", _VIDEOS[0], _VIDEOS)
PARAMS["video"]["option_labels"] = {_catalog.CAMERA: "Camera"}
PARAMS["video"]["user_pattern"] = r"captura[0-9]{1,2}"        # a capture device that is not plugged in now
PARAMS["clip"] = _text("MP4 clip from the library", "Image and video", "", 128)
PARAMS["fit"] = _enum("Fit", "Image and video", "cover", ["cover", "contain"])
PARAMS["vin"] = _num("Loop in", "Image and video", 0.0, 0.0, 1.0, 0.001)
PARAMS["vout"] = _num("Loop out", "Image and video", 1.0, 0.0, 1.0, 0.001)
PARAMS["vpos"] = _num("Jump to", "Image and video", 0.0, 0.0, 1.0, 0.001)
PARAMS["vrestart"] = _bool("Restart loop", "Image and video", False)
PARAMS["vloop"] = _bool("Loop clip", "Image and video", True)
PARAMS["vhold"] = _bool("Freeze", "Image and video", False)
PARAMS["vmode"] = _enum("Loop mode", "Image and video", "loop", ["loop", "pingpong", "crossfade"])
PARAMS["vmode"]["option_labels"] = dict(loop="Loop", pingpong="Ping-pong", crossfade="Crossfade loop")
PARAMS["vfade"] = _num("Loop dissolve (s)", "Image and video", 0.5, 0.1, 1.5, 0.05)
# Keying for the image / video / USB capture decks: the keyed deck gets alpha, so it works
# with the Over / Mask blends (a chroma-keyed webcam over a shader, a luma-key as a matte...).
PARAMS["key"] = _enum("Key", "Image and video", "off", ["off", "chroma", "luma"])
PARAMS["key_hue"] = _num("Key colour (hue)", "Image and video", 0.333, 0.0, 1.0, 0.001)
PARAMS["key_tol"] = _num("Key tolerance", "Image and video", 0.15, 0.0, 1.0, 0.005)
PARAMS["key_soft"] = _num("Key softness", "Image and video", 0.1, 0.0, 1.0, 0.005)
PARAMS["key_spill"] = _num("Spill suppression", "Image and video", 0.5, 0.0, 1.0, 0.01)
PARAMS["key_invert"] = _bool("Invert key", "Image and video", False)
PARAMS["mask_strength"] = _num("Mask strength", "Channels", 0.0, 0.0, 1.0, 0.01)
for _i in range(4):
    PARAMS["ch%d" % _i] = _enum("iChannel%d" % _i, "Channels", "auto", _catalog.opciones_canal())
    PARAMS["ch%d" % _i]["user_pattern"] = r"textura:upload_[a-z0-9_]{1,56}|video:captura[0-9]{1,2}"
# --- The camera of the desk (camera.py): where its picture goes in the shaders that use it ---
PARAMS["cam_zoom"] = _num("Camera size", "Camera", 1.0, 0.2, 4.0, 0.01)
PARAMS["cam_x"] = _num("Camera left / right", "Camera", 0.0, -1.0, 1.0, 0.01)
PARAMS["cam_y"] = _num("Camera up / down", "Camera", 0.0, -1.0, 1.0, 0.01)

# --- Animated alpha sprites (decks_sprite.py): sheets from assets/sprites ---
_SPRITES = _catalog.nombres_sprite() or ["none"]
PARAMS["sprite"] = _enum("Sprite", "Sprite", _SPRITES[0], _SPRITES)
PARAMS["sprite_play"] = _enum("Playback", "Sprite", "loop", ["loop", "pingpong", "hold"])
PARAMS["sprite_speed"] = _num("Speed", "Sprite", 1.0, -4.0, 4.0, 0.01)
PARAMS["sprite_pos"] = _num("Position (hold)", "Sprite", 0.0, 0.0, 1.0, 0.005)
PARAMS["sprite_scale"] = _num("Scale", "Sprite", 0.8, 0.1, 2.0, 0.01)
PARAMS["sprite_x"] = _num("Offset X", "Sprite", 0.0, -1.0, 1.0, 0.01)
PARAMS["sprite_y"] = _num("Offset Y", "Sprite", 0.0, -1.0, 1.0, 0.01)
PARAMS["sprite_flip"] = _bool("Flip horizontally", "Sprite", False)
PARAMS["sprite_smooth"] = _num("Frame blending", "Sprite", 1.0, 0.0, 1.0, 0.01)

# --- Mixing / blending ---
PARAMS["mix"] = _num("Mix", "Mix", 0.0, 0.0, 1.0, 0.01)
PARAMS["blend"] = _enum(
    "Mixed", "Mix", "normal", ["normal", "add", "screen", "multiply", "over", "mask", "maskluma"]
)

# --- Transform (rotation, scale, position) ---
for _axis in ("X", "Y", "Z"):
    PARAMS["rot" + _axis] = _num(
        "Rotation " + _axis, "Transformation", 0.0, -180.0, 180.0, 1.0
    )
PARAMS["scale"] = _num("Scale", "Transformation", 1.0, 0.2, 3.0, 0.01)
PARAMS["posX"] = _num("Position X", "Transformation", 0.0, -1.0, 1.0, 0.01)
PARAMS["posY"] = _num("Position Y", "Transformation", 0.0, -1.0, 1.0, 0.01)

# --- Title placement ---
PARAMS["titleX"] = _num("Title X", "Title", 0.05, 0.0, 1.0, 0.01)
PARAMS["titleY"] = _num("Title Y", "Title", 0.05, 0.0, 1.0, 0.01)
PARAMS["titleScale"] = _num("Title scale", "Title", 1.0, 0.25, 3.0, 0.01)

# --- Safe-area margins (left/right/top/bottom) ---
for _edge in ("left", "right", "top", "bottom"):
    PARAMS[_edge] = _num(
        _edge.capitalize(), "Margin", 0.0, 0.0, 0.49, 0.005
    )

# --- Color / crop / keystone ---
PARAMS["gamma"] = _num("Gamma", "Color", 1.0, 0.3, 4.0, 0.01)
PARAMS["cropStart"] = _num("Crop start", "Crop", 0.0, 0.0, 0.99, 0.005)
PARAMS["cropEnd"] = _num("Crop end", "Crop", 1.0, 0.01, 1.0, 0.005)
PARAMS["keystone"] = _num("Keystone", "Projection", 0.0, -0.6, 0.6, 0.01)

from effects import EFFECTS

for _effect, _label in EFFECTS:
    PARAMS[_effect] = _num(_label, "Post-processing", 0.0, 0.0, 1.0, 0.01)

# Knobs available when the interface locks editing during Perform.
for _live in ("hue", "speed", "level", "mando1", "mando2", "mando3", "mando4", "deckA", "deckB", "mix", "blend"):
    PARAMS[_live]["live"] = True

_deck_labels = dict(neon="Shader", texture="Image", object="3D object",
                    text="3D text", grid="Grid", live="Video", sprite="Sprite")
for _deck in ("deckA", "deckB"):
    PARAMS[_deck]["option_labels"] = _deck_labels
PARAMS["blend"]["option_labels"] = dict(normal="Normal", add="Add", screen="Screen", multiply="Multiply",
                                         over="Over (alpha)", mask="Mask (alpha)", maskluma="Mask (luma)")

# ---------------------------------------------------------------------------
# Value validation
# ---------------------------------------------------------------------------

# Parameters that may appear in tracks / bindings.
_TRACKABLE = set(PARAMS.keys()) - LIVE_PARAMS


def _is_finite_number(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    if abs(v) > 1e308:
        return False
    return math.isfinite(v)


def _validate_launchpad(cfg):
    from launchpad import validate_config  # late import: launchpad.py has no model dependency
    return validate_config(cfg, PARAMS, checked)


def checked(key, value):
    """Return a validated, typed value for *key* or raise ValueError."""
    if key not in PARAMS:
        raise ValueError("unknown parameter: %r" % (key,))
    return _checked_value(key, value, PARAMS[key])


def _checked_value(key, value, spec):
    ptype = spec["type"]

    if ptype == "number":
        if not _is_finite_number(value):
            raise ValueError("parameter %r must be a finite number" % (key,))
        v = float(value)
        lo = spec["min"]
        hi = spec["max"]
        if v < lo or v > hi:
            raise ValueError(
                "parameter %r out of range [%s, %s]: %r" % (key, lo, hi, value)
            )
        return v

    if ptype == "bool":
        if not isinstance(value, bool):
            raise ValueError("parameter %r must be a bool" % (key,))
        return value

    if ptype == "text":
        if not isinstance(value, str):
            raise ValueError("parameter %r must be a string" % (key,))
        if len(value) > spec["max_len"]:
            raise ValueError(
                "parameter %r exceeds max length %d" % (key, spec["max_len"])
            )
        return value

    if ptype == "enum":
        if not isinstance(value, str):
            raise ValueError("parameter %r must be a string" % (key,))
        if value not in spec["options"] and not (
                "user_pattern" in spec and re.fullmatch(spec["user_pattern"], value)):
            raise ValueError(
                "parameter %r must be one of %s" % (key, spec["options"])
            )
        return value

    raise ValueError("unknown parameter type: %r" % (ptype,))


# b1..b8: octave bands 40 Hz .. 10 kHz (audio_bands.EDGES), each auto-gained to 0..1
_AUDIO_SOURCES = ("rms", "level", "bass", "mid", "high", "beat", "bpm") + tuple("b%d" % i for i in range(1, 9)) \
    + tuple("o%d" % i for i in range(1, 9))
_PHRASE_LENGTHS = frozenset(map(str, PHRASE_BARS))
_OSC_RE = re.compile(r"^osc\.[a-z0-9_]{1,24}(\.[a-z0-9_]{1,24}){0,2}$")


def _int_part(p, lo, hi):
    if not p.isdigit() or (len(p) > 1 and p[0] == "0"):
        return False
    return lo <= int(p) <= hi


def source_ok(s):
    """Valid input sources: midi.cc|note.CH.N, midi.pitch.CH, audio.X, osc.path, gpio.N, pad.a|b.N, dmx.N, adc.N."""
    if not isinstance(s, str) or len(s) > 48:
        return False
    parts = s.split(".")
    if parts[0] == "clock":
        return (s in ("clock.beat", "clock.bar", "clock.running", "clock.bpm")
                or (len(parts) == 3 and parts[1] == "phase"
                    and parts[2] in _PHRASE_LENGTHS))
    if parts[0] == "lfo":
        return len(parts) == 2 and parts[1] in ("1", "2", "3", "4")
    if parts[0] == "audio":
        return len(parts) == 2 and parts[1] in _AUDIO_SOURCES
    if parts[0] == "gpio":
        return len(parts) == 2 and _int_part(parts[1], 0, 53)
    if parts[0] == "pad":  # gamepad: pad.a.N axes 0..15, pad.b.N buttons 0..31
        return len(parts) == 3 and ((parts[1] == "a" and _int_part(parts[2], 0, 15))
                                    or (parts[1] == "b" and _int_part(parts[2], 0, 31)))
    if parts[0] == "dmx":  # Art-Net / sACN channel 1..512
        return len(parts) == 2 and _int_part(parts[1], 1, 512)
    if parts[0] == "adc":  # analog knobs/faders through an I2C ADC (ADS1115: 0..3)
        return len(parts) == 2 and _int_part(parts[1], 0, 7)
    if parts[0] == "midi":
        if len(parts) == 4 and parts[1] in ("cc", "note"):
            return _int_part(parts[2], 1, 16) and _int_part(parts[3], 0, 127)
        if len(parts) == 3 and parts[1] == "pitch":
            return _int_part(parts[2], 1, 16)
        return False
    if parts[0] == "osc":
        return bool(_OSC_RE.match(s))
    return s in ("camera.motion", "camera.x", "camera.y")


# ---------------------------------------------------------------------------
# Outputs (multi-projector) validation
# ---------------------------------------------------------------------------

# The output fields are declared only once in schema_salida.OUTPUT_FIELDS.
from schema_salida import _MAX_OUTPUTS, default_output as _default_output  # noqa: E402
from schema_salida import validate_output as _schema_validate_output  # noqa: E402


def _validate_output(o, index):
    return _schema_validate_output(o, index, proyeccion.validar_warp)


def _validate_outputs(raw):
    if raw is None:
        return [_default_output()]
    if not isinstance(raw, list):
        raise ValueError("outputs must be a list")
    if len(raw) < 1:
        raise ValueError("outputs must have at least 1 entry")
    if len(raw) > _MAX_OUTPUTS:
        raise ValueError("outputs exceeds %d entries" % _MAX_OUTPUTS)
    return [_validate_output(o, i) for i, o in enumerate(raw)]


# ---------------------------------------------------------------------------
# Output binding fields
# ---------------------------------------------------------------------------

# Suffix string -> (traversal tuple of str keys / int list indices, numeric spec dict).
OUTPUT_BINDING_FIELDS = {
    "gamma": (("gamma",), _num("Gamma", "Color", 1.0, 0.5, 2.5, 0.01)),
    "brightness": (("brightness",), _num("Brightness", "Color", 1.0, 0.0, 1.5, 0.01)),
    "blendGamma": (("blendGamma",), _num("Mix gamma", "Mix", 1.0, 1.0, 3.0, 0.01)),
    "blendPower": (("blendPower",), _num("Mix power", "Mix", 1.0, 0.5, 4.0, 0.01)),
    "region.x": (("region", "x"), _num("Region X", "Region", 0.0, 0.0, 1.0, 0.005)),
    "region.y": (("region", "y"), _num("Region Y", "Region", 0.0, 0.0, 1.0, 0.005)),
    "region.w": (("region", "w"), _num("Wide region", "Region", 1.0, 0.005, 1.0, 0.005)),
    "region.h": (("region", "h"), _num("Region height", "Region", 1.0, 0.005, 1.0, 0.005)),
    "crop.l": (("crop", "l"), _num("Crop left", "Crop", 0.0, 0.0, 0.5, 0.005)),
    "crop.r": (("crop", "r"), _num("Crop right", "Crop", 0.0, 0.0, 0.5, 0.005)),
    "crop.t": (("crop", "t"), _num("Crop top", "Crop", 0.0, 0.0, 0.5, 0.005)),
    "crop.b": (("crop", "b"), _num("Crop bottom", "Crop", 0.0, 0.0, 0.5, 0.005)),
    "blend.l": (("blend", "l"), _num("Mix left", "Mix", 0.0, 0.0, 0.5, 0.005)),
    "blend.r": (("blend", "r"), _num("Mix right", "Mix", 0.0, 0.0, 0.5, 0.005)),
    "blend.t": (("blend", "t"), _num("Mix up", "Mix", 0.0, 0.0, 0.5, 0.005)),
    "blend.b": (("blend", "b"), _num("Mix down", "Mix", 0.0, 0.0, 0.5, 0.005)),
}

for _ci in range(4):
    for _axis in (0, 1):
        OUTPUT_BINDING_FIELDS["corners.%d.%d" % (_ci, _axis)] = (
            ("corners", _ci, _axis),
            _num(
                "Corner %d %s axis" % (_ci + 1, "X" if _axis == 0 else "Y"),
                "Corners",
                0.0,
                -0.3,
                0.3,
                0.005,
            ),
        )


def output_binding_schema(outputs):
    """Number specs for the bindable fields of the current outputs."""
    schema = {}
    for index, out in enumerate(outputs):
        for suffix, (_, spec) in OUTPUT_BINDING_FIELDS.items():
            label = "%d (%s) · %s" % (index + 1, out["name"], spec["label"])
            schema["outputs.%d.%s" % (index, suffix)] = dict(spec, label=label)
    return schema


# ---------------------------------------------------------------------------
# Document validation / canonicalization
# ---------------------------------------------------------------------------

_MAX_KEYS_PER_TRACK = 256
_MAX_BINDINGS = 256
_MAX_DURATION = 86400.0
_CURVES = ("linear", "hold")


def _default_params():
    out = {}
    for k, spec in PARAMS.items():
        if k != "freeze":
            out[k] = spec["default"]
    return out


# Parameters added to shows that may already exist: not written to saved documents at their default.
_SAVE_ONLY_IF_CHANGED = ("vmode", "vfade")


def compact_show(doc):
    """Remove the optional parameters at their default from a copy of a show about to be saved."""
    for base in [doc.get("base", {})] + [scene.get("base", {}) for scene in doc.get("scenes", [])]:
        for key in _SAVE_ONLY_IF_CHANGED:
            if key in base and base[key] == PARAMS[key]["default"]:
                del base[key]
    return doc


def _validate_base(base):
    if base is None:
        base = {}
    if not isinstance(base, dict):
        raise ValueError("base must be a dict")
    out = _default_params()
    for k, v in base.items():
        if k not in PARAMS:
            raise ValueError("unknown base parameter: %r" % (k,))
        if k != "freeze":       # a show can never be loaded frozen
            out[k] = checked(k, v)
    return out


def _validate_track(track, index):
    if not isinstance(track, dict):
        raise ValueError("track %d must be a dict" % index)
    allowed = {"param", "keys"}
    extra = set(track.keys()) - allowed
    if extra:
        raise ValueError("track %d has unknown keys: %s" % (index, sorted(extra)))
    if "param" not in track:
        raise ValueError("track %d missing 'param'" % index)
    param = track["param"]
    if param not in PARAMS:
        raise ValueError("track %d unknown param: %r" % (index, param))
    if param in LIVE_PARAMS:
        raise ValueError("track %d: '%s' is not trackable" % (index, param))

    keys = track.get("keys", [])
    if not isinstance(keys, list):
        raise ValueError("track %d 'keys' must be a list" % index)
    if len(keys) > _MAX_KEYS_PER_TRACK:
        raise ValueError(
            "track %d exceeds %d keys" % (index, _MAX_KEYS_PER_TRACK)
        )

    seen_times = set()
    norm_keys = []
    for i, k in enumerate(keys):
        if not isinstance(k, dict):
            raise ValueError("track %d key %d must be a dict" % (index, i))
        k_allowed = {"t", "value", "curve"}
        k_extra = set(k.keys()) - k_allowed
        if k_extra:
            raise ValueError(
                "track %d key %d unknown keys: %s" % (index, i, sorted(k_extra))
            )
        if "t" not in k:
            raise ValueError("track %d key %d missing 't'" % (index, i))
        if "value" not in k:
            raise ValueError("track %d key %d missing 'value'" % (index, i))

        t = k["t"]
        if not _is_finite_number(t):
            raise ValueError("track %d key %d 't' must be finite number" % (index, i))
        t = float(t)
        if t < 0:
            raise ValueError("track %d key %d time before zero" % (index, i))
        if t in seen_times:
            raise ValueError("track %d duplicate time %r" % (index, t))
        seen_times.add(t)

        value = checked(param, k["value"])
        curve = k.get("curve", "linear")
        if curve not in _CURVES:
            raise ValueError(
                "track %d key %d invalid curve: %r" % (index, i, curve)
            )
        norm_keys.append({"t": t, "value": value, "curve": curve})

    norm_keys.sort(key=lambda x: x["t"])
    return {"param": param, "keys": norm_keys}


def _validate_binding(b, index, output_specs):
    if not isinstance(b, dict):
        raise ValueError("binding %d must be a dict" % index)
    allowed = {"source", "param", "low", "high", "response"}
    extra = set(b.keys()) - allowed
    if extra:
        raise ValueError("binding %d unknown keys: %s" % (index, sorted(extra)))
    for req in ("source", "param", "low", "high"):
        if req not in b:
            raise ValueError("binding %d missing %r" % (index, req))

    if not isinstance(b["source"], str) or not source_ok(b["source"]):
        raise ValueError("binding %d invalid source: %r" % (index, b["source"]))

    param = b["param"]
    spec = (PARAMS.get(param) or output_specs.get(param) or control_spec(param, PARAMS)) if isinstance(param, str) else None
    if spec is None:
        raise ValueError("binding %d unknown param: %r" % (index, param))
    if param == "blackout":
        raise ValueError("binding %d: 'blackout' is not bindable" % index)

    low = _checked_value(param, b["low"], spec)
    high = _checked_value(param, b["high"], spec)

    response = normalize_response(b.get("response"))
    result = {
        "source": b["source"],
        "param": param,
        "low": low,
        "high": high,
    }

    if response:
        if spec["type"] != "number":
            raise ValueError("binding %d: response requires numeric param, got %r" % (index, param))
        result["response"] = response

    return result


def validate(doc):
    """Validate and canonicalize a show document.

    Returns a new dict with defaults filled in, keys sorted, and all
    values type-checked. Raises ValueError on any violation.
    """
    if not isinstance(doc, dict):
        raise ValueError("doc must be a dict")

    allowed = {"name", "duration", "loop", "base", "tracks", "bindings", "outputs", "triggers", "scenes", "cues", "tempo", "quality", "author", "license", "song", "event", "installation", "morph", "layers", "launchpad", "performance", "projectionCues", "projectionCueHold", "amiga", "overlay"}
    if not allowed.issuperset(doc.keys()):
        raise ValueError("Invalid show fields")

    # --- name ---
    name = doc.get("name", "Untitled")
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    if len(name) > 96:
        raise ValueError("name exceeds 96 characters")
    if not name.strip():
        raise ValueError("name must not be empty")

    # --- duration ---
    duration = doc.get("duration", 1.0)
    if not _is_finite_number(duration):
        raise ValueError("duration must be a finite number")
    duration = float(duration)
    if duration <= 0:
        raise ValueError("duration must be > 0")
    if duration > _MAX_DURATION:
        raise ValueError("duration exceeds max %d" % _MAX_DURATION)

    # --- loop ---
    loop = doc.get("loop", False)
    if not isinstance(loop, bool):
        raise ValueError("loop must be a bool")

    # --- base ---
    base = _validate_base(doc.get("base"))

    # --- tracks ---
    raw_tracks = doc.get("tracks", [])
    if not isinstance(raw_tracks, list):
        raise ValueError("tracks must be a list")
    if len(raw_tracks) > len(PARAMS):
        raise ValueError("too many tracks (max %d)" % len(PARAMS))
    tracks = []
    seen_params = set()
    for i, tr in enumerate(raw_tracks):
        nt = _validate_track(tr, i)
        if nt["param"] in seen_params:
            raise ValueError("duplicate param track: %r" % nt["param"])
        seen_params.add(nt["param"])
        # Ensure all key times are within [0, duration].
        for k in nt["keys"]:
            if k["t"] > duration:
                raise ValueError(
                    "track %r key time %r after duration %r"
                    % (nt["param"], k["t"], duration)
                )
        tracks.append(nt)

    # --- outputs (parsed before bindings so binding routes can be checked) ---
    outputs = _validate_outputs(doc.get("outputs"))
    projection_cues = validate_zone_cues(doc.get("projectionCues", []), duration)
    cue_hold = doc.get("projectionCueHold", True)
    if type(cue_hold) is not bool:
        raise ValueError("Projection cue hold must be true or false.")

    # --- bindings ---
    raw_bindings = doc.get("bindings", [])
    if not isinstance(raw_bindings, list):
        raise ValueError("bindings must be a list")
    if len(raw_bindings) > _MAX_BINDINGS:
        raise ValueError("exceeds %d bindings" % _MAX_BINDINGS)
    bindings = []
    output_specs = output_binding_schema(outputs) if raw_bindings else {}
    for i, b in enumerate(raw_bindings):
        bindings.append(_validate_binding(b, i, output_specs))

    # --- triggers (rules "if X happens in a source, do Y"; late import: triggers.py imports model) ---
    from triggers import Triggers
    _tg = Triggers()
    _tg.configure(doc.get("triggers", []))
    triggers = _tg.rules()

    from quality import validate_quality
    from scenes import validate_scenes
    from tempo import validate_tempo
    scenes, cues = validate_scenes(
        doc.get("scenes", []), doc.get("cues", []), _validate_base, _validate_binding, _MAX_BINDINGS,
        lambda raw: validate_layers(raw, checked),
    )

    amiga = None
    if "amiga" in doc:
        from amiga import validate_show as validate_amiga
        amiga = validate_amiga(doc["amiga"], source_ok)

    installation = None
    if "installation" in doc:
        from installation import validate_config as validate_installation
        installation = validate_installation(doc["installation"])
        scene_names = {s["name"] for s in scenes}
        for key in ("startup", "idle", "motion", "lost"):
            value = installation.get(key)
            if value is not None and value not in scene_names:
                raise ValueError(f"installation.{key} references missing scene: {value}")

    credits = {}
    for key in ("author", "license"):
        if key in doc:
            value = doc[key]
            if not isinstance(value, str) or not 0 < len(value.strip()) <= 96:
                raise ValueError("Invalid content credit")
            credits[key] = value.strip()

    return {
        **credits,
        **({"performance": validate_performance(doc["performance"], PARAMS, checked)} if "performance" in doc else {}),
        **({"morph": validate_morph(PARAMS, doc["morph"])} if "morph" in doc else {}),
        **({"layers": validate_layers(doc["layers"], checked)} if "layers" in doc else {}),
        **({"song": normalize_song(doc["song"])} if "song" in doc else {}),
        **({"event": validate_event(doc["event"])} if "event" in doc else {}),
        **({"overlay": validate_overlay(doc["overlay"])} if "overlay" in doc else {}),
        **({"launchpad": _validate_launchpad(doc["launchpad"])} if "launchpad" in doc else {}),
        "name": name,
        "duration": duration,
        "loop": loop,
        "base": base,
        "tracks": tracks,
        "bindings": bindings,
        "outputs": outputs,
        **({"projectionCues": projection_cues} if projection_cues else {}),
        **({"projectionCueHold": False} if not cue_hold else {}),
        "triggers": triggers,
        "scenes": scenes,
        "cues": cues,
        "tempo": validate_tempo(doc.get("tempo", {})),
        "quality": validate_quality(doc.get("quality", {})),
        **({"installation": installation} if installation is not None else {}),
        **({"amiga": amiga} if amiga and (amiga["scenes"] or amiga["links"]) else {}),
    }
