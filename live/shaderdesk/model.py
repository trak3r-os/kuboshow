"""VJ show model: parameter specs, validation, and document canonicalization."""
import re

import math

import proyeccion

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
PARAMS["hue"] = _num("Tono", "Global", 0.5, 0.0, 1.0, 0.01)
PARAMS["speed"] = _num("Velocidad", "Global", 1.0, -3.0, 3.0, 0.01)
PARAMS["level"] = _num("Nivel", "Global", 0.7, 0.0, 1.0, 0.01)
# Mandos libres del shader activo: cada shader decide qué hacen (cabecera `// Mando: K = Etiqueta`)
# y, al ser parámetros normales, se enlazan a LFO, MIDI, audio, OSC o reloj como cualquier otro.
for _k in range(1, 5):
    PARAMS[f"mando{_k}"] = _num(f"Mando {_k}", "Shader", 0.5, 0.0, 1.0, 0.01)
PARAMS["blackout"] = _bool("Apagado", "Global", False)
PARAMS["text"] = _text("Título", "Global", "KuboShow", 64)

# --- Deck A / Deck B (enum decks) ---
_DECK_OPTIONS = ["neon", "texture", "object", "text", "grid", "live"]
for _deck in ("A", "B"):
    PARAMS["deck" + _deck] = _enum(
        "Deck " + _deck, "Decks", "neon" if _deck == "A" else "object", _DECK_OPTIONS
    )

PARAMS["material"] = _enum(
    label="Material", group="Decks", default="weave",
    options=["weave", "cobre", "cian", "holograma", "cromo", "esmalte", "obsidiana", "alambre", "rayosx",
             "metal_azul", "metal_oxidado", "terrazo", "terciopelo", "placa", "cuadros", "losa"],
)

# --- Capa de objetos 3D (decks_object.py): modelo OBJ de assets/models, giro, pulso y luz ---
# Las opciones de "model" deben coincidir con assets/models (lo comprueba test_decks_object).
PARAMS["model"] = _enum(
    "Modelo", "Objeto 3D", "torus",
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
PARAMS["spin"] = _num("Giro automático", "Objeto 3D", 0.3, -2.0, 2.0, 0.01)
PARAMS["pulse"] = _num("Pulso", "Objeto 3D", 0.0, 0.0, 1.0, 0.01)
PARAMS["luz"] = _num("Luz (acimut)", "Objeto 3D", 35.0, -180.0, 180.0, 1.0)
# Texto 3D (decks_text.py): el texto es el parametro global "text"; depth = grosor de la extrusion
PARAMS["depth"] = _num("Profundidad del texto", "Texto 3D", 0.25, 0.02, 1.0, 0.01)
PARAMS["font"] = _enum("Tipografía", "Texto 3D", "sans", ["sans", "serif", "pixel", "pixelify", "silk", "terminal",
                                                           "militar", "orbitron", "audio", "bungee", "techmono",
                                                           "michroma"])
PARAMS["font"]["option_labels"] = {
    "sans": "DejaVu Sans Bold", "serif": "DejaVu Serif Bold",
    "pixel": "Press Start 2P (8 bits)", "pixelify": "Pixelify Sans", "silk": "Silkscreen Bold",
    "terminal": "VT323 (terminal)", "militar": "Black Ops One", "orbitron": "Orbitron (sci-fi)",
    "audio": "Audiowide", "bungee": "Bungee", "techmono": "Share Tech Mono", "michroma": "Michroma"}

# --- Imagen, video y canales iChannel0..3 (decks_texture.py) ---
# Las opciones salen de los ficheros REALES de assets/ al arrancar (catalog.listar_assets): un
# asset nuevo aparece al reiniciar el desk. ch0..ch3 sustituyen los canales de la pasada final de
# un shader Shadertoy ("auto" = lo que declara el shader).
import catalog as _catalog  # noqa: E402  (stdlib; sin GL)

_IMAGENES = _catalog.nombres_imagen() or ["auto"]
_VIDEOS = _catalog.nombres_video() or ["auto"]
PARAMS["image"] = _enum(
    "Imagen", "Imagen y video", "circuitos" if "circuitos" in _IMAGENES else _IMAGENES[0], _IMAGENES
)
PARAMS["video"] = _enum("Video", "Imagen y video", _VIDEOS[0], _VIDEOS)
PARAMS["clip"] = _text("Clip MP4 de la biblioteca", "Imagen y video", "", 128)
PARAMS["fit"] = _enum("Encaje", "Imagen y video", "cover", ["cover", "contain"])
for _i in range(4):
    PARAMS["ch%d" % _i] = _enum("iChannel%d" % _i, "Canales", "auto", _catalog.opciones_canal())

# --- Mixing / blending ---
PARAMS["mix"] = _num("Mezcla", "Mezcla", 0.0, 0.0, 1.0, 0.01)
PARAMS["blend"] = _enum(
    "Mezclado", "Mezcla", "normal", ["normal", "add", "screen", "multiply"]
)

# --- Transform (rotation, scale, position) ---
for _axis in ("X", "Y", "Z"):
    PARAMS["rot" + _axis] = _num(
        "Rotación " + _axis, "Transformación", 0.0, -180.0, 180.0, 1.0
    )
PARAMS["scale"] = _num("Escala", "Transformación", 1.0, 0.2, 3.0, 0.01)
PARAMS["posX"] = _num("Posición X", "Transformación", 0.0, -1.0, 1.0, 0.01)
PARAMS["posY"] = _num("Posición Y", "Transformación", 0.0, -1.0, 1.0, 0.01)

# --- Title placement ---
PARAMS["titleX"] = _num("Título X", "Título", 0.05, 0.0, 1.0, 0.01)
PARAMS["titleY"] = _num("Título Y", "Título", 0.05, 0.0, 1.0, 0.01)
PARAMS["titleScale"] = _num("Título escala", "Título", 1.0, 0.25, 3.0, 0.01)

# --- Safe-area margins (left/right/top/bottom) ---
for _edge in ("left", "right", "top", "bottom"):
    PARAMS[_edge] = _num(
        _edge.capitalize(), "Margen", 0.0, 0.0, 0.49, 0.005
    )

# --- Color / crop / keystone ---
PARAMS["gamma"] = _num("Gamma", "Color", 1.0, 0.3, 4.0, 0.01)
PARAMS["cropStart"] = _num("Recorte inicio", "Recorte", 0.0, 0.0, 0.99, 0.005)
PARAMS["cropEnd"] = _num("Recorte fin", "Recorte", 1.0, 0.01, 1.0, 0.005)
PARAMS["keystone"] = _num("Keystone", "Proyección", 0.0, -0.6, 0.6, 0.01)

from effects import EFFECTS

for _effect, _label in EFFECTS:
    PARAMS[_effect] = _num(_label, "Posproceso", 0.0, 0.0, 1.0, 0.01)

# Mandos disponibles cuando la interfaz bloquea la edición durante el directo.
for _live in ("hue", "speed", "level", "mando1", "mando2", "mando3", "mando4", "deckA", "deckB", "mix", "blend"):
    PARAMS[_live]["live"] = True

_deck_labels = dict(neon="Shader", texture="Imagen", object="Objeto 3D",
                    text="Texto 3D", grid="Rejilla", live="Vídeo")
for _deck in ("deckA", "deckB"):
    PARAMS[_deck]["option_labels"] = _deck_labels
PARAMS["blend"]["option_labels"] = dict(normal="Normal", add="Suma", screen="Trama", multiply="Multiplicar")

# ---------------------------------------------------------------------------
# Value validation
# ---------------------------------------------------------------------------

# Parameters that may appear in tracks / bindings.
_TRACKABLE = set(PARAMS.keys()) - {"blackout"}


def _is_finite_number(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    if abs(v) > 1e308:
        return False
    return math.isfinite(v)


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
        if value not in spec["options"]:
            raise ValueError(
                "parameter %r must be one of %s" % (key, spec["options"])
            )
        return value

    raise ValueError("unknown parameter type: %r" % (ptype,))


_AUDIO_SOURCES = ("rms", "level", "bass", "mid", "high", "beat", "bpm")
_OSC_RE = re.compile(r"^osc\.[a-z0-9_]{1,24}(\.[a-z0-9_]{1,24}){0,2}$")


def _int_part(p, lo, hi):
    if not p.isdigit() or (len(p) > 1 and p[0] == "0"):
        return False
    return lo <= int(p) <= hi


def source_ok(s):
    """Fuentes de entrada válidas: midi.cc|note.CH.N, midi.pitch.CH, audio.X, osc.ruta, gpio.N."""
    if not isinstance(s, str) or len(s) > 48:
        return False
    parts = s.split(".")
    if parts[0] == "clock":
        return s in ("clock.beat", "clock.bar")
    if parts[0] == "lfo":
        return len(parts) == 2 and parts[1] in ("1", "2", "3", "4")
    if parts[0] == "audio":
        return len(parts) == 2 and parts[1] in _AUDIO_SOURCES
    if parts[0] == "gpio":
        return len(parts) == 2 and _int_part(parts[1], 0, 53)
    if parts[0] == "midi":
        if len(parts) == 4 and parts[1] in ("cc", "note"):
            return _int_part(parts[2], 1, 16) and _int_part(parts[3], 0, 127)
        if len(parts) == 3 and parts[1] == "pitch":
            return _int_part(parts[2], 1, 16)
        return False
    if parts[0] == "osc":
        return bool(_OSC_RE.match(s))
    return False


# ---------------------------------------------------------------------------
# Outputs (multi-projector) validation
# ---------------------------------------------------------------------------

_MAX_OUTPUTS = 4
_OUTPUT_NAME_MAX = 24


def _validate_rgb_dict(d, index, field_name, min_val, max_val):
    if not isinstance(d, dict):
        raise ValueError("output %d %s must be a dict" % (index, field_name))
    if set(d.keys()) != {"r", "g", "b"}:
        raise ValueError("output %d %s must have keys r,g,b" % (index, field_name))
    result = {}
    for k in ("r", "g", "b"):
        v = d[k]
        if not _is_finite_number(v):
            raise ValueError("output %d %s.%s must be finite number" % (index, field_name, k))
        v = float(v)
        if v < min_val or v > max_val:
            raise ValueError("output %d %s.%s out of [%s,%s]" % (index, field_name, k, min_val, max_val))
        result[k] = v
    return result


def _validate_output(o, index):
    if not isinstance(o, dict):
        raise ValueError("output %d must be a dict" % index)
    allowed = {"name", "enabled", "region", "crop", "blend", "blendGamma",
               "blendPower", "gamma", "brightness", "corners", "testPattern", "warp",
               "gammaRGB", "blackLevel", "calibrationPattern"}
    extra = set(o.keys()) - allowed
    if extra:
        raise ValueError("output %d unknown keys: %s" % (index, sorted(extra)))

    name = o.get("name", "out%d" % index)
    if not isinstance(name, str):
        raise ValueError("output %d name must be a string" % index)
    if not name:
        raise ValueError("output %d name must be non-empty" % index)
    if len(name) > _OUTPUT_NAME_MAX:
        raise ValueError("output %d name exceeds %d chars" % (index, _OUTPUT_NAME_MAX))

    enabled = o.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ValueError("output %d enabled must be a bool" % index)

    region = o.get("region", {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0})
    if not isinstance(region, dict):
        raise ValueError("output %d region must be a dict" % index)
    if set(region.keys()) != {"x", "y", "w", "h"}:
        raise ValueError("output %d region must have keys x,y,w,h" % index)
    for k in ("x", "y", "w", "h"):
        v = region[k]
        if not _is_finite_number(v):
            raise ValueError("output %d region.%s must be finite number" % (index, k))
        v = float(v)
        if v < 0.0 or v > 1.0:
            raise ValueError("output %d region.%s out of [0,1]" % (index, k))
        region[k] = v
    if region["w"] <= 0.0 or region["h"] <= 0.0:
        raise ValueError("output %d region w/h must be > 0" % index)
    if region["x"] + region["w"] > 1.0 + 1e-9:
        raise ValueError("output %d region x+w exceeds 1" % index)
    if region["y"] + region["h"] > 1.0 + 1e-9:
        raise ValueError("output %d region y+h exceeds 1" % index)

    crop = o.get("crop", {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0})
    if not isinstance(crop, dict):
        raise ValueError("output %d crop must be a dict" % index)
    if set(crop.keys()) != {"l", "r", "t", "b"}:
        raise ValueError("output %d crop must have keys l,r,t,b" % index)
    for k in ("l", "r", "t", "b"):
        v = crop[k]
        if not _is_finite_number(v):
            raise ValueError("output %d crop.%s must be finite number" % (index, k))
        v = float(v)
        if v < 0.0 or v > 0.5:
            raise ValueError("output %d crop.%s out of [0,0.5]" % (index, k))
        crop[k] = v
    if crop["l"] + crop["r"] >= 1.0:
        raise ValueError("output %d crop l+r must be < 1" % index)
    if crop["t"] + crop["b"] >= 1.0:
        raise ValueError("output %d crop t+b must be < 1" % index)

    blend = o.get("blend", {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0})
    if not isinstance(blend, dict):
        raise ValueError("output %d blend must be a dict" % index)
    if set(blend.keys()) != {"l", "r", "t", "b"}:
        raise ValueError("output %d blend must have keys l,r,t,b" % index)
    for k in ("l", "r", "t", "b"):
        v = blend[k]
        if not _is_finite_number(v):
            raise ValueError("output %d blend.%s must be finite number" % (index, k))
        v = float(v)
        if v < 0.0 or v > 0.5:
            raise ValueError("output %d blend.%s out of [0,0.5]" % (index, k))
        blend[k] = v

    blend_gamma = o.get("blendGamma", 1.0)
    if not _is_finite_number(blend_gamma):
        raise ValueError("output %d blendGamma must be finite number" % index)
    blend_gamma = float(blend_gamma)
    if blend_gamma < 1.0 or blend_gamma > 3.0:
        raise ValueError("output %d blendGamma out of [1,3]" % index)

    blend_power = o.get("blendPower", 1.0)
    if not _is_finite_number(blend_power):
        raise ValueError("output %d blendPower must be finite number" % index)
    blend_power = float(blend_power)
    if blend_power < 0.5 or blend_power > 4.0:
        raise ValueError("output %d blendPower out of [0.5,4]" % index)

    gamma = o.get("gamma", 1.0)
    if not _is_finite_number(gamma):
        raise ValueError("output %d gamma must be finite number" % index)
    gamma = float(gamma)
    if gamma < 0.5 or gamma > 2.5:
        raise ValueError("output %d gamma out of [0.5,2.5]" % index)

    gamma_rgb = _validate_rgb_dict(o.get("gammaRGB", {"r": 1.0, "g": 1.0, "b": 1.0}), index, "gammaRGB", 0.5, 2.5)
    black_level = _validate_rgb_dict(o.get("blackLevel", {"r": 0.0, "g": 0.0, "b": 0.0}), index, "blackLevel", 0.0, 0.25)

    calibration_pattern = o.get("calibrationPattern", "off")
    if not isinstance(calibration_pattern, str) or calibration_pattern not in ("off", "black", "gray", "rgb"):
        raise ValueError("output %d calibrationPattern must be one of off, black, gray, rgb" % index)

    brightness = o.get("brightness", 1.0)
    if not _is_finite_number(brightness):
        raise ValueError("output %d brightness must be finite number" % index)
    brightness = float(brightness)
    if brightness < 0.0 or brightness > 1.5:
        raise ValueError("output %d brightness out of [0,1.5]" % index)

    corners = o.get("corners", [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]])
    if not isinstance(corners, list) or len(corners) != 4:
        raise ValueError("output %d corners must be a list of 4 pairs" % index)
    norm_corners = []
    for i, c in enumerate(corners):
        if not isinstance(c, (list, tuple)) or len(c) != 2:
            raise ValueError("output %d corner %d must be [dx,dy]" % (index, i))
        dx, dy = c
        if not _is_finite_number(dx) or not _is_finite_number(dy):
            raise ValueError("output %d corner %d must be finite numbers" % (index, i))
        dx = float(dx)
        dy = float(dy)
        if dx < -0.3 or dx > 0.3:
            raise ValueError("output %d corner %d dx out of [-0.3,0.3]" % (index, i))
        if dy < -0.3 or dy > 0.3:
            raise ValueError("output %d corner %d dy out of [-0.3,0.3]" % (index, i))
        norm_corners.append([dx, dy])

    test_pattern = o.get("testPattern", False)
    if not isinstance(test_pattern, bool):
        raise ValueError("output %d testPattern must be a bool" % index)

    # Malla de deformacion opcional (proyeccion.py): la clave solo aparece cuando hay malla, asi el
    # estado de los shows antiguos y de las salidas sin malla no cambia.
    warp = proyeccion.validar_warp(o.get("warp"), index)

    result = {
        "name": name,
        "enabled": enabled,
        "region": region,
        "crop": crop,
        "blend": blend,
        "blendGamma": blend_gamma,
        "blendPower": blend_power,
        "gamma": gamma,
        "gammaRGB": gamma_rgb,
        "blackLevel": black_level,
        "calibrationPattern": calibration_pattern,
        "brightness": brightness,
        "corners": norm_corners,
        "testPattern": test_pattern,
    }
    if warp is not None:
        result["warp"] = warp
    return result


def _default_output():
    return {
        "name": "main",
        "enabled": True,
        "region": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
        "crop": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
        "blend": {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0},
        "blendGamma": 1.0,
        "blendPower": 1.0,
        "gamma": 1.0,
        "gammaRGB": {"r": 1.0, "g": 1.0, "b": 1.0},
        "blackLevel": {"r": 0.0, "g": 0.0, "b": 0.0},
        "calibrationPattern": "off",
        "brightness": 1.0,
        "corners": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        "testPattern": False,
    }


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
    "brightness": (("brightness",), _num("Brillo", "Color", 1.0, 0.0, 1.5, 0.01)),
    "blendGamma": (("blendGamma",), _num("Gamma de mezcla", "Mezcla", 1.0, 1.0, 3.0, 0.01)),
    "blendPower": (("blendPower",), _num("Potencia de mezcla", "Mezcla", 1.0, 0.5, 4.0, 0.01)),
    "region.x": (("region", "x"), _num("Región X", "Región", 0.0, 0.0, 1.0, 0.005)),
    "region.y": (("region", "y"), _num("Región Y", "Región", 0.0, 0.0, 1.0, 0.005)),
    "region.w": (("region", "w"), _num("Región ancho", "Región", 1.0, 0.005, 1.0, 0.005)),
    "region.h": (("region", "h"), _num("Región alto", "Región", 1.0, 0.005, 1.0, 0.005)),
    "crop.l": (("crop", "l"), _num("Recorte izquierda", "Recorte", 0.0, 0.0, 0.5, 0.005)),
    "crop.r": (("crop", "r"), _num("Recorte derecha", "Recorte", 0.0, 0.0, 0.5, 0.005)),
    "crop.t": (("crop", "t"), _num("Recorte arriba", "Recorte", 0.0, 0.0, 0.5, 0.005)),
    "crop.b": (("crop", "b"), _num("Recorte abajo", "Recorte", 0.0, 0.0, 0.5, 0.005)),
    "blend.l": (("blend", "l"), _num("Mezcla izquierda", "Mezcla", 0.0, 0.0, 0.5, 0.005)),
    "blend.r": (("blend", "r"), _num("Mezcla derecha", "Mezcla", 0.0, 0.0, 0.5, 0.005)),
    "blend.t": (("blend", "t"), _num("Mezcla arriba", "Mezcla", 0.0, 0.0, 0.5, 0.005)),
    "blend.b": (("blend", "b"), _num("Mezcla abajo", "Mezcla", 0.0, 0.0, 0.5, 0.005)),
}

for _ci in range(4):
    for _axis in (0, 1):
        OUTPUT_BINDING_FIELDS["corners.%d.%d" % (_ci, _axis)] = (
            ("corners", _ci, _axis),
            _num(
                "Esquina %d eje %s" % (_ci + 1, "X" if _axis == 0 else "Y"),
                "Esquinas",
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
        out[k] = spec["default"]
    return out


def _validate_base(base):
    if base is None:
        base = {}
    if not isinstance(base, dict):
        raise ValueError("base must be a dict")
    out = _default_params()
    for k, v in base.items():
        if k not in PARAMS:
            raise ValueError("unknown base parameter: %r" % (k,))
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
    if param == "blackout":
        raise ValueError("track %d: 'blackout' is not trackable" % index)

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
    allowed = {"source", "param", "low", "high"}
    extra = set(b.keys()) - allowed
    if extra:
        raise ValueError("binding %d unknown keys: %s" % (index, sorted(extra)))
    for req in ("source", "param", "low", "high"):
        if req not in b:
            raise ValueError("binding %d missing %r" % (index, req))

    if not isinstance(b["source"], str) or not source_ok(b["source"]):
        raise ValueError("binding %d invalid source: %r" % (index, b["source"]))

    param = b["param"]
    spec = (PARAMS.get(param) or output_specs.get(param)) if isinstance(param, str) else None
    if spec is None:
        raise ValueError("binding %d unknown param: %r" % (index, param))
    if param == "blackout":
        raise ValueError("binding %d: 'blackout' is not bindable" % index)

    low = _checked_value(param, b["low"], spec)
    high = _checked_value(param, b["high"], spec)

    return {
        "source": b["source"],
        "param": param,
        "low": low,
        "high": high,
    }


def validate(doc):
    """Validate and canonicalize a show document.

    Returns a new dict with defaults filled in, keys sorted, and all
    values type-checked. Raises ValueError on any violation.
    """
    if not isinstance(doc, dict):
        raise ValueError("doc must be a dict")

    allowed = {"name", "duration", "loop", "base", "tracks", "bindings", "outputs", "triggers", "scenes", "cues", "tempo", "quality", "author", "license"}
    if not allowed.issuperset(doc.keys()):
        raise ValueError("Invalid show fields")

    # --- name ---
    name = doc.get("name", "Sin título")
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

    # --- triggers (reglas "si pasa X en una fuente, haz Y"; import tardio: triggers.py importa model) ---
    from triggers import Triggers
    _tg = Triggers()
    _tg.configure(doc.get("triggers", []))
    triggers = _tg.rules()

    from quality import validate_quality
    from scenes import validate_scenes
    from tempo import validate_tempo
    scenes, cues = validate_scenes(doc.get("scenes", []), doc.get("cues", []), _validate_base)

    credits = {}
    for key in ("author", "license"):
        if key in doc:
            value = doc[key]
            if not isinstance(value, str) or not 0 < len(value.strip()) <= 96:
                raise ValueError("Crédito de contenido no válido")
            credits[key] = value.strip()

    return {
        **credits,
        "name": name,
        "duration": duration,
        "loop": loop,
        "base": base,
        "tracks": tracks,
        "bindings": bindings,
        "outputs": outputs,
        "triggers": triggers,
        "scenes": scenes,
        "cues": cues,
        "tempo": validate_tempo(doc.get("tempo", {})),
        "quality": validate_quality(doc.get("quality", {})),
    }
