"""Fuente de deck "text": el titulo (parametro global `text`) como texto 3D extruido.

Reutiliza la capa 3D de decks_object (Escena3D, materiales, giro automatico, pulso, luz) y la geometria de
texto3d (glifos de assets/fonts/glyphs.json -> malla extruida estanca). Se registra al importar este modulo
(decks.py lo carga entre las fuentes opcionales: si falla, la mesa sigue sin el deck de texto).

Parametros del Store que lee (todos enlazables a MIDI/audio/OSC):
  text      el texto (maximo 24 caracteres; si no es una cadena, "KuboShow"). Acepta mayusculas, minusculas,
            acentos, n con tilde, signos y el euro; un caracter que la fuente no tiene cuenta como espacio.
  font      DejaVu Sans Bold o DejaVu Serif Bold.
  depth     0.02..1 grosor de la extrusion (la altura de una mayuscula mide 1 unidad de mundo).
  material, rotX/rotY/rotZ, scale, posX/posY, spin, pulse, luz, hue, level: como el deck "object".
La malla se reconstruye solo cuando cambian el texto, la tipografía o la profundidad (redondeada a 3 decimales): una
subida de VBO y la triangulacion de los glifos nuevos; el resto de fotogramas es un unico dibujo.
Autoajuste: un texto ancho se reduce para caber en pantalla (ancho maximo 4.4 unidades de las ~5.2 que
ve la camara): escala efectiva = scale * min(1, 4.4 / ancho_de_la_malla).
Sin geometria (texto vacio o solo espacios) la fuente no devuelve textura. Un fallo (fuente ausente, malla
rota) se anota en estado()["error"], no lanza y no se reintenta hasta que cambie el texto o la profundidad.
"""
import math
from functools import lru_cache
from pathlib import Path

import decks_object as do
import texto3d
from decks import _log, register

MAX_CARACTERES = 24
ANCHO_MAX = 4.4                      # unidades de mundo (la camara ve ~5.2 de ancho a 640x360)
TEXTO_POR_DEFECTO = "KuboShow"
PROFUNDIDAD_POR_DEFECTO = 0.25
PROFUNDIDAD_RANGO = (0.02, 1.0)

_FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
_FONT_FILES = {"sans": "glyphs.json", "serif": "glyphs_serif.json"}
# Tipografias de estilo demoscene / retro / tecno (licencia OFL, ver assets/fonts/README.txt)
for _n in ("pixel", "pixelify", "silk", "terminal", "militar", "orbitron", "audio", "bungee", "techmono",
           "michroma"):
    _FONT_FILES[_n] = "glyphs_%s.json" % _n


@lru_cache(maxsize=4)
def cargar_fuente(font="sans"):
    """Carga los contornos de DejaVu una vez por tipografía."""
    return texto3d.Fuente.cargar(_FONT_DIR / _FONT_FILES[font])


def leer_parametros(params):
    """Parametros de la capa saneados: los de decks_object (sin `model`) mas `text` y `depth`."""
    p = do.leer_parametros(params)
    p.pop("model", None)
    t = params.get("text", TEXTO_POR_DEFECTO)
    p["text"] = (t if isinstance(t, str) else TEXTO_POR_DEFECTO)[:MAX_CARACTERES]
    d = params.get("depth", PROFUNDIDAD_POR_DEFECTO)
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not math.isfinite(d):
        d = PROFUNDIDAD_POR_DEFECTO
    font = params.get("font")
    p["font"] = font if isinstance(font, str) and font in _FONT_FILES else "sans"
    p["depth"] = min(PROFUNDIDAD_RANGO[1], max(PROFUNDIDAD_RANGO[0], float(d)))
    return p


class Texto3D(do.Objeto3D):
    """Fuente de deck "text": texto extruido con material, giro, pulso y luz (ver docstring del modulo)."""

    nombre = "text"

    def __init__(self):
        super().__init__()
        self._clave = None             # (texto, profundidad redondeada) de la ultima construccion
        self._texto = ""
        self._datos = None
        self._error = None
        self._escala_ajuste = 1.0

    # --- ciclo de vida ---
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
                _log("text: error al liberar la malla: %s" % e)

    # --- geometria ---
    def _reconstruir(self, texto, profundidad, font):
        """Sube la malla de (texto, profundidad); libera la anterior. Anota el error sin lanzar."""
        self._soltar_malla()
        self._error = None
        self._escala_ajuste = 1.0
        try:
            fuente = cargar_fuente() if font == "sans" else cargar_fuente(font)
            datos = texto3d.malla_texto(texto, fuente, profundidad=profundidad)
            if datos is None:
                return
            xs = datos.posiciones[0::3]
            ancho = max(xs) - min(xs)
            self._malla = self.escena.subir_malla(datos)
            self._datos = datos
            self._triangulos = datos.triangulos
            self._escala_ajuste = min(1.0, ANCHO_MAX / ancho) if ancho > 0 else 1.0
        except Exception as e:
            self._soltar_malla()
            self._error = "%s: %s" % (type(e).__name__, e)
            _log("text: no se pudo construir %r: %s" % (texto, self._error))

    def matriz(self, p, escala_extra=1.0):
        """Matriz de modelo: sin pose, con el autoajuste de ancho."""
        escala = min(do.ESCALA_MAX, p["scale"] * (1.0 + do.PULSO_AMPLITUD * self._pulso))
        centro = self.escena.posicion_pantalla(p["posX"], p["posY"])
        rot = (p["rotX"], p["rotY"] + self._angulo, p["rotZ"])
        return do.Escena3D.matriz_modelo(centro, rot, escala * escala_extra * self._escala_ajuste)

    # --- fotograma ---
    def render(self, ctx):
        esc = self.escena
        if esc is None:
            return None
        p = leer_parametros(ctx.params)
        self._avanzar(ctx, p)
        clave = (p["text"], round(p["depth"], 3), p["font"])
        if clave != self._clave:
            self._clave = clave
            self._texto = p["text"]
            self._reconstruir(*clave)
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
                _log("text: fallo al dibujar: " + msg)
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
