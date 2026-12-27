"""Source of deck "text": the title (global parameter `text`) as extruded 3D text.

Reuses the 3D layer of decks_object (Scene3D, materials, automatic rotation, pulse, light) and the geometry of
texto3d (glyphs from assets/fonts/glyphs.json -> stanced extruded mesh). It is registered when importing this module
(decks.py loads it among the optional sources: if it fails, the desk continues without the text deck).

Parameters of the Store it reads (all linkable to MIDI/audio/OSC):
  text      the text (maximum 24 characters; if it is not a string, "KuboShow"). Accepts uppercase, lowercase,
            accents, n with tilde, signs and the euro; a character that the font does not have counts as space.
  font      DejaVu Sans Bold or DejaVu Serif Bold.
  depth     0.02..1 thickness of the extrusion (the height of an uppercase letter measures 1 world unit).
  material, rotX/rotY/rotZ, scale, posX/posY, spin, pulse, light, hue, level: as the deck "object".
The mesh is rebuilt only when the text, the typography or the depth (rounded to 3 decimals) change: a
VBO upload and the triangulation of the new glyphs; the rest of the frames is a single drawing.
Auto-adjustment: a wide text is reduced to fit on the screen (maximum width 4.4 units of the ~5.2 that
 the camera sees at 16:9, and proportionally less on a narrower picture: 3.3 at 4:3):
 effective scale = scale * min(1, maximum / ancho_de_la_malla).
With `spin` at 0 the text comes to rest facing the front.
Without geometry (empty text or only spaces) the source does not return a texture. A failure (missing font, broken mesh)
is noted in state()["error"], does not raise and is not retried until the text or the depth changes.
"""
import math
from functools import lru_cache
from pathlib import Path

import brand_assets
import decks_object as do
import texto3d
from decks import _log, register

MAX_CARACTERES = 24
ANCHO_MAX = 4.4                      # world units (the camera sees ~5.2 wide at 16:9; see ancho_maximo)
VUELTA_AL_FRENTE = 270.0             # degrees/s back to the front once it stops spinning
TEXTO_POR_DEFECTO = "KuboShow"
PROFUNDIDAD_POR_DEFECTO = 0.25
PROFUNDIDAD_RANGO = (0.02, 1.0)

_FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
_FONT_FILES = {"sans": "glyphs.json", "serif": "glyphs_serif.json"}
# Fonts of demoscene / retro / techno style (OFL license, see assets/fonts/README.txt)
for _n in ("pixel", "pixelify", "silk", "terminal", "militar", "orbitron", "audio", "bungee", "techmono",
           "michroma"):
    _FONT_FILES[_n] = "glyphs_%s.json" % _n


@lru_cache(maxsize=4)
def cargar_fuente(font="sans"):
    """Load the DejaVu outlines once per typography."""
    return texto3d.Fuente.cargar(_FONT_DIR / _FONT_FILES[font])


@lru_cache(maxsize=2)
def cargar_fuente_propia(font, revision):
    """An uploaded font; `revision` (brand_assets.revision) drops it when the file is replaced or deleted."""
    return texto3d.Fuente(brand_assets.font_data(font))


def ancho_maximo(escena):
    """Widest a text may be on this picture: the camera sees less at 4:3 than at 16:9."""
    ancho, alto = getattr(escena, "ancho", 16), getattr(escena, "alto", 9)
    return ANCHO_MAX * min(1.0, ancho * 9.0 / (alto * 16.0))


def leer_parametros(params):
    """Sanitized layer parameters: those of decks_object (without `model`) plus `text` and `depth`."""
    p = do.leer_parametros(params)
    p.pop("model", None)
    t = params.get("text", TEXTO_POR_DEFECTO)
    p["text"] = (t if isinstance(t, str) else TEXTO_POR_DEFECTO)[:MAX_CARACTERES]
    d = params.get("depth", PROFUNDIDAD_POR_DEFECTO)
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d):
        d = PROFUNDIDAD_POR_DEFECTO
    font = params.get("font")
    p["font"] = font if isinstance(font, str) and (font in _FONT_FILES or brand_assets.is_id("fonts", font)) else "sans"
    p["depth"] = min(PROFUNDIDAD_RANGO[1], max(PROFUNDIDAD_RANGO[0], float(d)))
    return p


class Texto3D(do.Objeto3D):
    """Source of deck "text": extruded text with material, rotation, pulse and light (see module docstring)."""

    nombre = "text"

    def __init__(self):
        super().__init__()
        self._clave = None             # (text, rounded depth) of the last construction
        self._texto = ""
        self._datos = None
        self._error = None
        self._ancho_malla = 0.0

    # --- lifecycle ---
    def release(self):
        self._soltar_malla()
        super().release()

    def _soltar_malla(self):
        malla, self._malla, self._datos = self._malla, None, None
        self._triangulos = 0
        if malla is not None:
            try:
                malla.liberar()
            except Exception as e:
                _log("text: error releasing the mesh: %s" % e)

    # --- geometria ---
    def _reconstruir(self, texto, profundidad, font):
        """Uploads the mesh of (text, depth); releases the previous one. Records the error without throwing."""
        self._soltar_malla()
        self._error = None
        self._ancho_malla = 0.0
        try:
            if font in _FONT_FILES:
                fuente = cargar_fuente() if font == "sans" else cargar_fuente(font)
            else:
                try:
                    fuente = cargar_fuente_propia(font, brand_assets.revision())
                except (OSError, ValueError):
                    fuente = cargar_fuente()
                    self._error = "font %s is not on this desk: using DejaVu Sans Bold" % font
                    _log("text: " + self._error)
            datos = texto3d.malla_texto(texto, fuente, profundidad=profundidad)
            if datos is None:
                return
            xs = datos.posiciones[0::3]
            ancho = max(xs) - min(xs)
            self._malla = self.escena.subir_malla(datos)
            self._datos = datos
            self._triangulos = datos.triangulos
            self._ancho_malla = ancho
        except Exception as e:
            self._soltar_malla()
            self._error = "%s: %s" % (type(e).__name__, e)
            _log("text: could not build %r: %s" % (texto, self._error))

    def matriz(self, p, escala_extra=1.0):
        """Model matrix: no pose, with the auto-width adjustment."""
        escala = min(do.ESCALA_MAX, p["scale"] * (1.0 + do.PULSO_AMPLITUD * self._pulso))
        centro = self.escena.posicion_pantalla(p["posX"], p["posY"])
        rot = (p["rotX"], p["rotY"] + self._angulo, p["rotZ"])
        ajuste = min(1.0, ancho_maximo(self.escena) / self._ancho_malla) if self._ancho_malla > 0 else 1.0
        return do.Escena3D.matriz_modelo(centro, rot, escala * escala_extra * ajuste)

    def _avanzar(self, ctx, p):
        antes = self._ahora
        super()._avanzar(ctx, p)
        if p["spin"] or antes is None:
            return
        # A mirrored or slanted word cannot be read: without spin it turns back to the front, the short way.
        paso = VUELTA_AL_FRENTE * max(0.0, min(do.DT_MAX, self._ahora - antes))
        falta = (self._angulo + 180.0) % 360.0 - 180.0
        self._angulo = 0.0 if abs(falta) <= paso else (self._angulo - math.copysign(paso, falta)) % 360.0

    # --- frame ---
    def render(self, ctx):
        esc = self.escena
        if esc is None:
            return None
        p = leer_parametros(ctx.params)
        self._avanzar(ctx, p)
        clave = (p["text"], round(p["depth"], 3), p["font"])
        if p["font"] not in _FONT_FILES:
            clave += (brand_assets.revision(),)
        if clave != self._clave:
            self._clave = clave
            self._texto = p["text"]
            self._reconstruir(*clave[:3])
        if self._malla is None:
            return None
        try:
            esc.luz.acimut = p["luz"]
            esc.luz.intensidad = 0.45 + 0.9 * p["level"]
            material = p["material"]
            self._material = material
            tinte = None if do.MATERIALES[material]["familia"] == "tex" else do.hsv_a_rgb(p["hue"], 0.75, 1.0)
            esc.comenzar(ctx.tiempo)
            try:
                esc.dibujar_malla(self._malla, self.matriz(p), material, tinte, self._pulso)
            finally:
                tex = esc.terminar()
            self._error_render = None
            return tex
        except Exception as e:
            msg = "%s: %s" % (type(e).__name__, e)
            if msg != self._error_render:
                self._error_render = msg
                _log("text: failed to draw: " + msg)
            return getattr(esc, "tex", None) or None

    def estado(self):
        info = {"texto": self._texto, "triangulos": self._triangulos,
                "font": self._clave[2] if self._clave else "sans"}
        errores = [e for e in (self._error, self._error_render) if e]
        errores += list(getattr(self.escena, "errores", {}).values())
        if errores:
            info["error"] = errores[0]
        return info


register("text", Texto3D)
