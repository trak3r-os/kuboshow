"""Desk catalog of Shadertoy shaders and channel/buffer declarations (pure Python, no GL).

A shader in shaders/<id>.glsl can be:

  * single pass without channels (all the older ones): runs as always;
  * using iChannel0..3 without a declaration (raw Shadertoy copy): the channels are chosen from
    the desk (parameters ch0..ch3, see model.py);
  * DECLARED with `//!` headers (the format below): textures, video and multipass buffers
    with feedback (Buffer A..D), as in Shadertoy.

DECLARATION FORMAT (lines starting with `//!`; the rest is plain GLSL). The keywords are
Spanish for historical reasons; the English aliases in parentheses work too:

    //! iChannel0 = textura:circuitos filtro=mipmap borde=repetir vflip=si
    //! iChannel1 = video:orbita
    //! comun                      <- code shared by every pass (the "Common" tab)  (common)
    ...
    //! pasada A                   <- starts the code of Buffer A (A, B, C or D)  (pass A)
    //! iChannel0 = buffer:A       <- channels of THIS pass (A reading itself = previous frame)
    //! iChannel1 = textura:ruido_fbm_cobalto
    void mainImage(out vec4 fragColor, in vec2 fragCoord) { ... }
    //! pasada imagen              <- the final pass (by default, whatever comes before any pass)  (pass image)
    //! iChannel0 = buffer:A
    void mainImage(out vec4 fragColor, in vec2 fragCoord) { ... }

  * channel spec: ninguno | textura:<asset> | cubo:<asset> | buffer:<A-D> | video[:<asset>] | contornos
    | camera[:flow|past|plate] (the camera of the desk, with functions to read it: see camera_glsl.py)
    (`none`, `texture`, `cube`, `contours` also work). `contours` is the way to the nearest edge of the
    projection zones, with helper functions to read it (see contour_field.py). <asset> is the name in assets/ without extension.
  * options: filtro=lineal|cercano|mipmap, borde=sujeto|repetir, vflip=si|no (also
    filter=linear|nearest|mipmap, edge=clamp|repeat, vflip=yes|no). Defaults as in Shadertoy:
    texture mipmap+repeat+vflip, buffer linear+clamp, video linear+clamp.
  * execution order: A, B, C, D and finally imagen. A buffer reading an earlier one sees its
    CURRENT frame; one reading itself or a later one sees the PREVIOUS frame.
  * iFrame starts at 0 when the shader starts (as in Shadertoy) and buffers start at 0.
  * a pass that does not declare a channel leaves it unbound (1x1 black texture); in the final
    pass the desk parameters ch0..ch3 can replace each channel (default "auto" = as declared).

AUTHORSHIP HEADER (original works; Shadertoy copies carry "Copied from"/"Created by"). These
keywords have no English alias, because Shadertoy copies already use "// License:" comments
for borrowed helper functions:

    // Autor: name              <- shown as `author` in the catalog
    // Licencia: MIT            <- shown as `license_note` (default: the Shadertoy license)
    // Título: Name             <- catalog title (default: derived from the id)
    // Mando: 1 = Zoom          <- label of knob 1 (1..4); the shader reads it as `uniform float mando1` (0..1)

This module validates the declaration and checks that the assets exist; decks_texture.py runs
it (via decks.FABRICA_CANALES)."""
import hashlib
import importlib.util
import json
import os
import re
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

RAIZ_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(RAIZ_DIR, 'assets')

EXT_IMAGEN = ('.png', '.ppm', '.jpg', '.jpeg')
EXT_VIDEO = ('.mp4', '.webm', '.mov', '.mkv')
USER_IMAGES_ENV = 'KUBOSHOW_IMAGES'     # directory of the operator's pictures (see user_images.py)
BUFFERS = ('A', 'B', 'C', 'D')

_NOMBRE_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.\-]*')
USER_IMAGE_RE = re.compile(r'upload_[a-z0-9_]{1,56}')
_COMENTARIOS_RE = re.compile(r'/\*.*?\*/|//[^\n]*', re.S)
_CANALES_RE = re.compile(r'\biChannel(?:[0-3]|Resolution|Time)\b')
_MAINIMAGE_RE = re.compile(r'\bmainImage\s*\(')
_DIRECTIVA_RE = re.compile(r'^\s*//!\s*(.*?)\s*$')
_CANAL_RE = re.compile(r'^iChannel([0-3])\s*=\s*(\S.*)$')
_CABECERA_RE = re.compile(r'^\s*//\s*(Autor|Licencia|Título)\s*:\s*(\S.*?)\s*$', re.I)
_INFORME_DRM = 'drm_720p60.json'
UNMEASURED_FILE = 'unmeasured.json'
# Imported shaders live in the desk data directory, never next to the repository ones.
USER_PREFIX = 'user_'
USER_ID_RE = re.compile(r'user_[a-z0-9_]{1,59}')
USER_DIR_ENV = 'KUBOSHOW_USER_SHADERS'      # inherited by offline renders
_user_revisions = {}
_MANDO_RE = re.compile(r'^\s*//\s*Mando\s*:\s*([1-4])\s*=\s*(\S.*?)\s*$', re.I)

_TIPOS = {'ninguno': 'ninguno', 'none': 'ninguno', 'textura': 'textura', 'texture': 'textura',
          'cubo': 'cubo', 'cube': 'cubo', 'buffer': 'buffer', 'video': 'video',
          'contornos': 'contornos', 'contours': 'contornos', 'camera': 'camera'}
_FILTROS = {'lineal': 'lineal', 'linear': 'lineal', 'cercano': 'cercano', 'nearest': 'cercano',
            'mipmap': 'mipmap'}
_BORDES = {'sujeto': 'sujeto', 'clamp': 'sujeto', 'repetir': 'repetir', 'repeat': 'repetir'}
_BOOLEANOS = {'si': True, 'yes': True, 'true': True, '1': True,
              'no': False, 'false': False, '0': False}
_DEFECTOS = {   # tipo -> (filtro, borde, vflip)
    'ninguno': ('lineal', 'sujeto', False),
    'textura': ('mipmap', 'repetir', True),
    'cubo': ('mipmap', 'sujeto', False),
    'buffer': ('lineal', 'sujeto', False),
    'video': ('lineal', 'sujeto', True),
    'contornos': ('lineal', 'sujeto', False),
    'camera': ('lineal', 'sujeto', False),
}
CAMERA = 'camera'                       # the camera of the desk (camera.py), as a video and as a channel
CAMERA_PARTS = ('picture', 'flow', 'past', 'plate')


# ---------------------------------------------------------------------------
# Assets (images and videos from assets/)
# ---------------------------------------------------------------------------

def listar_assets(assets_dir: Optional[str] = None) -> Dict[str, Dict[str, str]]:
    """{"images": {name: path}, "videos": {name: path}} with the name without extension.
    Only the first level of assets/ (the .obj models and assets/models/ do not count). If two
    files share the same name, the one with the previous extension in EXT_IMAGE/EXT_VIDEO wins.
    Without `assets_dir`, the operator's pictures follow the built-in images, which they never replace."""
    own = user_images() if assets_dir is None else {}
    assets_dir = assets_dir or ASSETS_DIR
    res = {'imagenes': {}, 'videos': {}}
    try:
        ficheros = sorted(os.listdir(assets_dir))
    except OSError:
        return res
    for clave, extensiones in (('imagenes', EXT_IMAGEN), ('videos', EXT_VIDEO)):
        for ext in extensiones:
            for f in ficheros:
                base, e = os.path.splitext(f)
                ruta = os.path.join(assets_dir, f)
                if (e.lower() == ext and _NOMBRE_RE.fullmatch(base) and os.path.isfile(ruta)
                        and base not in res[clave]):
                    res[clave][base] = ruta
        res[clave] = dict(sorted(res[clave].items()))
    res['imagenes'].update((name, path) for name, path in own.items() if name not in res['imagenes'])
    return res


def user_images() -> Dict[str, str]:
    """{name: path} of the uploaded pictures: regular files with an upload_ name."""
    folder = os.environ.get(USER_IMAGES_ENV)
    if not folder:
        return {}
    try:
        with os.scandir(folder) as entries:
            found = {}
            for entry in entries:
                base, ext = os.path.splitext(entry.name)
                if ext in ('.png', '.jpg') and USER_IMAGE_RE.fullmatch(base) and entry.is_file(follow_symlinks=False):
                    found[base] = entry.path
    except OSError:
        return {}
    return dict(sorted(found.items()))


def ruta_asset(tipo: str, nombre: str, assets_dir: Optional[str] = None) -> Optional[str]:
    """Absolute path of the asset ("images" | "videos") or None if it does not exist or the name is not valid."""
    if not isinstance(nombre, str) or not _NOMBRE_RE.fullmatch(nombre):
        return None
    return listar_assets(assets_dir).get(tipo, {}).get(nombre)


SPRITES_SUBDIR = 'sprites'


def _sprite_meta(raw: Dict) -> Optional[Dict]:
    """Validated sidecar of a sprite sheet (see make_sprites.py), or None if it is malformed."""
    try:
        cols, rows, frames, cell = (int(raw[k]) for k in ('cols', 'rows', 'frames', 'cell'))
        fps = float(raw['fps'])
    except (KeyError, TypeError, ValueError):
        return None
    if not (1 <= cols <= 16 and 1 <= rows <= 16 and 1 <= frames <= cols * rows and 1.0 <= fps <= 60.0
            and 16 <= cell <= 1024 and cols * cell <= 4096 and rows * cell <= 4096):
        return None
    tags = [t for t in raw.get('tags', []) if isinstance(t, str)][:16]
    title = raw.get('title')
    return {'cols': cols, 'rows': rows, 'frames': frames, 'cell': cell, 'fps': fps, 'tags': tags,
            'title': title if isinstance(title, str) and title else None}


def listar_sprites(assets_dir: Optional[str] = None) -> Dict[str, Dict]:
    """{name: {"png": path, cols, rows, frames, cell, fps, tags, title}} for every assets/sprites/<name>.png
    that has a valid <name>.json next to it. Animated RGBA sprite sheets: cells row-major, top-left first."""
    d = os.path.join(assets_dir or ASSETS_DIR, SPRITES_SUBDIR)
    res = {}
    try:
        ficheros = sorted(os.listdir(d))
    except OSError:
        return res
    for f in ficheros:
        base, e = os.path.splitext(f)
        if e.lower() != '.png' or not _NOMBRE_RE.fullmatch(base):
            continue
        try:
            with open(os.path.join(d, base + '.json')) as fh:
                meta = _sprite_meta(json.load(fh))
        except (OSError, ValueError):
            continue
        if meta is not None:
            meta['png'] = os.path.join(d, f)
            res[base] = meta
    return res


def nombres_sprite(assets_dir: Optional[str] = None) -> List[str]:
    return list(listar_sprites(assets_dir))


# V4L2 (UVC) capture devices: used as a video with the name `captura<N>` (= /dev/video<N>).
CAPTURA_RE = re.compile(r'captura([0-9]{1,2})')
SYSFS_V4L = '/sys/class/video4linux'


def es_captura(nombre) -> bool:
    return isinstance(nombre, str) and CAPTURA_RE.fullmatch(nombre) is not None


def is_camera(name) -> bool:
    """Whether a video is live: the camera of the desk or a capture device."""
    return name == CAMERA or es_captura(name)


def uses_camera(dir, ident) -> bool:
    """Whether a shader reads the camera of the desk."""
    entry = find_entry(str(dir), str(ident)) if ident else None
    return bool(entry) and CAMERA in entry.get('channel_types', ())


def dispositivo_captura(nombre) -> Optional[str]:
    """'capture0' -> '/dev/video0'; None if the name is not a capture."""
    m = CAPTURA_RE.fullmatch(nombre) if isinstance(nombre, str) else None
    return '/dev/video%d' % int(m.group(1)) if m else None


def listar_capturas(sysfs: str = SYSFS_V4L) -> List[str]:
    """Names capture<N> of the V4L2 nodes that seem to be USB capture devices: video node with
    index 0 (UVC exposes a second metadata node) that is not a codec nor the Pi's ISP."""
    try:
        nodos = sorted(os.listdir(sysfs))
    except OSError:
        return []
    out = []
    for nodo in nodos:
        m = re.fullmatch(r'video([0-9]{1,2})', nodo)
        if not m:
            continue
        try:
            with open(os.path.join(sysfs, nodo, 'name')) as f:
                nombre = f.read().strip().lower()
            with open(os.path.join(sysfs, nodo, 'index')) as f:
                indice = f.read().strip()
        except OSError:
            continue
        if indice == '0' and not nombre.startswith(('bcm2835', 'rpi-', 'unicam', 'bcm2711')):
            out.append('captura%d' % int(m.group(1)))
    return out


def opciones_canal(assets_dir: Optional[str] = None) -> List[str]:
    """Values of the desk's ch0..ch3 parameter: auto (declared by the shader), none,
    the buffers, and a `textura:<n>` / `video:<n>` for each real asset."""
    a = listar_assets(assets_dir)
    return (['auto', 'ninguno'] + ['buffer:' + b for b in BUFFERS]
            + ['textura:' + n for n in a['imagenes']] + ['video:' + n for n in a['videos']]
            + ['video:' + n for n in [CAMERA] + listar_capturas()])


def nombres_imagen(assets_dir: Optional[str] = None) -> List[str]:
    return list(listar_assets(assets_dir)['imagenes'])


def nombres_video(assets_dir: Optional[str] = None) -> List[str]:
    """Videos from assets/, the camera of the desk and detected capture devices (captura<N>)."""
    return list(listar_assets(assets_dir)['videos']) + [CAMERA] + listar_capturas()


# ---------------------------------------------------------------------------
# Channel specification
# ---------------------------------------------------------------------------

def parsear_canal(texto: str) -> Dict:
    """'textura:circuitos filtro=lineal vflip=no' -> {"tipo","nombre","filtro","borde","vflip"}.
    Raises ValueError if invalid (does not check if the asset exists: that is `validar`)."""
    partes = str(texto).split()
    if not partes:
        raise ValueError('empty channel')
    cabeza, _, nombre = partes[0].partition(':')
    tipo = _TIPOS.get(cabeza.lower())
    if tipo is None:
        raise ValueError('unknown channel type: %r' % cabeza)
    if tipo in ('ninguno', 'contornos'):
        nombre = None
    elif tipo == 'buffer':
        nombre = nombre.upper()
        if nombre not in BUFFERS:
            raise ValueError('unknown buffer: %r (A, B, C or D)' % nombre)
    elif tipo == 'video' and nombre == CAMERA:
        tipo, nombre = 'camera', 'picture'
    elif tipo == 'video':
        nombre = nombre or None            # None = the first video in assets/
    elif tipo == 'camera':
        nombre = nombre.lower() or 'picture'
        if nombre not in CAMERA_PARTS:
            raise ValueError('unknown part of the camera: %r (flow, past or plate)' % nombre)
    elif not nombre:
        raise ValueError('channel %s needs an asset (%s:<nombre>)' % (tipo, tipo))
    if nombre is not None and tipo != 'buffer' and not _NOMBRE_RE.fullmatch(nombre):
        raise ValueError('invalid asset name: %r' % nombre)
    filtro, borde, vflip = _DEFECTOS[tipo]
    for opcion in partes[1:]:
        k, sep, v = opcion.partition('=')
        k, v = k.lower(), v.lower()
        if not sep:
            raise ValueError('option without value: %r' % opcion)
        if k in ('filtro', 'filter') and v in _FILTROS:
            filtro = _FILTROS[v]
        elif k in ('borde', 'edge') and v in _BORDES:
            borde = _BORDES[v]
        elif k == 'vflip' and v in _BOOLEANOS:
            vflip = _BOOLEANOS[v]
        else:
            raise ValueError('invalid channel option: %r' % opcion)
    return {'tipo': tipo, 'nombre': nombre, 'filtro': filtro, 'borde': borde, 'vflip': vflip}


def texto_canal(spec: Optional[Dict]) -> str:
    """Short readable form of a specification (for state and panels)."""
    if not spec or spec['tipo'] == 'ninguno':
        return 'ninguno'
    return spec['tipo'] + (':' + spec['nombre'] if spec['nombre'] else '')


# ---------------------------------------------------------------------------
# Analysis of a GLSL source with directives
# ---------------------------------------------------------------------------

def sin_comentarios(fuente: str) -> str:
    return _COMENTARIOS_RE.sub(' ', fuente)


def analizar_fuente(fuente: str) -> Dict:
    """Divides the source into passes and reads the directives `//!`. Does not touch the disk.

    Returns {"directed": there are directives, "uses_channels": the GLSL uses iChannel* (outside of
    comments), "errors": [...], "order": [passes in execution order],
    "passes": {name: {"code": GLSL, "channels": {0..3: spec}, "tiene_codigo": bool}}}.
    The `codigo` of each pass is the complete source with the lines of the other passes in
    white (the lines of `comun` are preserved): thus the line numbers of a compilation
    error remain those of the file."""
    lineas = fuente.split('\n')
    duenos = []
    canales = {'imagen': {}}
    errores = []
    actual = 'imagen'
    dirigido = False
    declaradas = ['imagen']
    for n, linea in enumerate(lineas, 1):
        m = _DIRECTIVA_RE.match(linea)
        if not m:
            duenos.append(actual)
            continue
        duenos.append(None)
        dirigido = True
        cuerpo = m.group(1)
        palabras = cuerpo.split()
        if not palabras:
            errores.append('line %d: empty directive' % n)
        elif palabras[0].lower() in ('pasada', 'pass'):
            nombre = palabras[1] if len(palabras) == 2 else ''
            nombre = 'imagen' if nombre.lower() in ('imagen', 'image') else nombre.upper()
            if nombre != 'imagen' and nombre not in BUFFERS:
                errores.append('line %d: unknown pass %r (A, B, C, D or imagen)' % (n, nombre))
            else:
                actual = nombre
                canales.setdefault(nombre, {})
                if nombre not in declaradas:
                    declaradas.append(nombre)
        elif palabras[0].lower() in ('comun', 'common') and len(palabras) == 1:
            actual = 'comun'
        elif _CANAL_RE.match(cuerpo):
            if actual == 'comun':
                errores.append('line %d: the comun section has no channels' % n)
                continue
            i, resto = _CANAL_RE.match(cuerpo).groups()
            try:
                canales[actual][int(i)] = parsear_canal(resto)
            except ValueError as e:
                errores.append('line %d: iChannel%s: %s' % (n, i, e))
        else:
            errores.append('line %d: unknown directive %r' % (n, cuerpo))
    pasadas = {}
    for nombre in declaradas:
        codigo = '\n'.join(l if d in (nombre, 'comun') else '' for l, d in zip(lineas, duenos))
        propio = '\n'.join(l for l, d in zip(lineas, duenos) if d == nombre)
        pasadas[nombre] = {'codigo': codigo, 'canales': canales.get(nombre, {}),
                           'tiene_codigo': bool(_MAINIMAGE_RE.search(sin_comentarios(propio)))}
    orden = [b for b in BUFFERS if b in pasadas] + ['imagen']
    limpio = sin_comentarios(fuente)
    return {'dirigido': dirigido, 'usa_canales': bool(_CANALES_RE.search(limpio)),
            'errores': errores, 'orden': orden, 'pasadas': pasadas,
            'comun_tiene_main': any(d == 'comun' for d in duenos) and bool(
                _MAINIMAGE_RE.search(sin_comentarios('\n'.join(
                    l for l, d in zip(lineas, duenos) if d == 'comun'))))}


def validar(decl: Dict, assets_dir: Optional[str] = None, assets: Optional[Dict] = None) -> List[str]:
    """List of issues in a declaration (empty = valid): syntax errors, passes
    without mainImage, non-existent read buffers, and non-existent assets.
    `assets` is a listar_assets() already made, for whoever validates many."""
    problemas = list(decl['errores'])
    for nombre, pasada in decl['pasadas'].items():
        if sum(spec['tipo'] == 'contornos' for spec in pasada['canales'].values()) > 1:
            problemas.append('the pass %s declares the contours twice' % nombre)
    if assets is None:
        assets = listar_assets(assets_dir)
    pasadas = decl['pasadas']
    for nombre in decl['orden']:
        p = pasadas[nombre]
        etiqueta = 'the final pass' if nombre == 'imagen' else 'the buffer %s' % nombre
        if not p['tiene_codigo'] and not decl['comun_tiene_main']:
            problemas.append('%s no define mainImage' % etiqueta)
        for i, spec in sorted(p['canales'].items()):
            if spec['tipo'] in ('textura', 'cubo') and spec['nombre'] not in assets['imagenes']:
                problemas.append('iChannel%d of %s: the image %r does not exist in assets/' % (i, etiqueta, spec['nombre']))
            elif (spec['tipo'] == 'video' and spec['nombre'] is not None and not es_captura(spec['nombre'])
                    and spec['nombre'] not in assets['videos']):
                problemas.append('iChannel%d of %s: the video %r does not exist in assets/' % (i, etiqueta, spec['nombre']))
            elif spec['tipo'] == 'video' and spec['nombre'] is None and not assets['videos']:
                problemas.append('iChannel%d of %s: there is no video in assets/' % (i, etiqueta))
            elif spec['tipo'] == 'buffer' and spec['nombre'] not in pasadas:
                problemas.append('iChannel%d of %s reads the buffer %s, which has no pass' % (i, etiqueta, spec['nombre']))
    return problemas


def soporte_canales(tipos=()) -> bool:
    """There is machinery to run channels: decks_texture.py importable and, if the shader uses
    textures or cubes, Pillow (buffers and video do not need it)."""
    try:
        if importlib.util.find_spec('decks_texture') is None:
            return False
        if {'textura', 'cubo'} & set(tipos):
            return importlib.util.find_spec('PIL') is not None
        return True
    except (ImportError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

@lru_cache(maxsize=2048)
def _describe(content: str) -> Tuple[Dict, Dict]:
    """(entry fields, declaration) of a source: everything that depends only on its text. The library is listed
    on every visit to a chooser, and reading 600 sources line by line takes seconds on a slow or busy machine."""
    title, author, url, licencia = None, None, None, None
    controls = {}
    for line in content.split('\n'):
        m = re.search(r'https?://[^\s]+', line)
        if m and 'Copied from' in line:
            url = url or m.group()
        elif m and 'Created by' in line:
            author = author or m.group()
        else:
            # original works: `// Autor: ...` and `// Licencia: ...` header
            mm = _MANDO_RE.match(line)
            if mm:
                controls.setdefault('mando' + mm.group(1), mm.group(2)[:24])
                continue
            m = _CABECERA_RE.match(line)
            if m:
                if m.group(1).lower() == 'autor':
                    author = author or m.group(2)
                elif m.group(1).lower() == 'licencia':
                    licencia = licencia or m.group(2)
                elif m.group(1).lower() == 'título':
                    title = m.group(2)
    decl = analizar_fuente(content)
    uses_channels = decl['usa_canales'] or decl['dirigido']
    buffers = [b for b in decl['orden'] if b != 'imagen']
    declared = {}
    tipos = set()
    for nombre, p in decl['pasadas'].items():
        for i, spec in p['canales'].items():
            declared.setdefault(nombre, {})[i] = texto_canal(spec)
            tipos.add(spec['tipo'])
    loops = len(re.findall(r'\b(?:for|while)\s*\(', content))
    lines = len(content.split('\n'))
    lims = [int(n) for n in re.findall(r'<=?\s*(\d+)\b', content)]
    cost = 'high' if loops > 4 or lines > 400 or (lims and max(lims) > 64) else 'medium' if loops > 2 or lines > 200 else 'low'
    return {
        'title': title,
        'author': author,
        'url': url,
        'license_note': licencia or 'Shadertoy license (CC-BY-NC-SA 3.0)',
        'uses_channels': uses_channels,
        'multipass': bool(buffers),
        'buffers': buffers,
        'channels': declared,
        'channel_types': sorted(tipos),
        'loops': loops,
        'lines': lines,
        'cost': cost,
        'controls': controls,
    }, decl


def scan(dir: str, assets_dir: Optional[str] = None, *, shader_ids=None, verified=None) -> List[Dict]:
    entries = []
    assets = None
    for file in os.listdir(dir):
        if not file.endswith('.glsl'):
            continue
        id = os.path.splitext(file)[0]
        if shader_ids is not None and id not in shader_ids:
            continue
        path = Path(dir) / file
        if verified is not None:
            result = verified.get(id)
            if result is None:
                continue
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != result['sha256']:
                continue
            content = raw.decode('utf-8')
        else:
            content = path.read_text(encoding='utf-8')
        fields, decl = _describe(content)
        if fields['uses_channels'] and assets is None:
            assets = listar_assets(assets_dir)
        entry = deepcopy(fields)
        entry.update(id=id, file=file, title=fields['title'] or id.replace('_', ' ').title(),
                     problems=validar(decl, assets_dir, assets) if fields['uses_channels'] else [])
        entries.append(entry)
        if verified is not None:
            entries[-1]['drm_fps'] = result['fps_min']
            if result.get('dual_ms_p95') is not None:
                entries[-1]['test_ms'] = result['dual_ms_p95']      # per-shader GPU time, for the Pi estimate
    return entries


def informe_drm(dir: str, mode: Optional[str] = None, dual: bool = False) -> Path:
    """Measurement report for the output mode (drm_<modo>.json); if it does not exist, the 720p60.
    Dual output was measured at 720p and always uses that report."""
    if mode and not dual and re.fullmatch(r'\d{3,4}x\d{3,4}', mode):
        path = Path(dir) / f'drm_{mode}.json'
        if path.is_file():
            return path
    return Path(dir) / _INFORME_DRM


def biblioteca_drm(dir: str, *, dual: bool = False, mode: Optional[str] = None) -> List[Dict]:
    """Library measured in DRM for the output mode. An edited source requires a new measurement."""
    path = informe_drm(dir, mode, dual)
    informe = json.loads(path.read_text(encoding='utf-8'))
    aprobados = {
        ident: result for ident, result in informe['shaders'].items()
        if result['fps_min'] >= informe['fps_minimo']
    }
    if dual:
        max_ms = informe['dual_gpu']['max_ms_p95']
        aprobados = {
            ident: result for ident, result in aprobados.items()
            if result.get('dual_ms_p95', float('inf')) <= max_ms
        }
    entries = scan(dir, verified=aprobados)
    if dual:
        for entry in entries:
            entry['dual_gpu_ms'] = aprobados[entry['id']]['dual_ms_p95']
    return sorted(entries, key=lambda entry: (entry['title'].casefold(), entry['id']))


def unmeasured(dir: str, *, mode: Optional[str] = None) -> List[Dict]:
    """Shaders listed in unmeasured.json ({"shaders": {id: {"sha256", "gpu_ms", "note"}}}) that the DRM
    report of the output mode does not mention at all: a measurement, passed or failed, always wins.
    The file is optional and a broken one lists nothing; the reports are only read."""
    try:
        listed = json.loads((Path(dir) / UNMEASURED_FILE).read_text(encoding='utf-8'))['shaders']
        measured = json.loads(informe_drm(dir, mode).read_text(encoding='utf-8'))['shaders']
        wanted = {ident: {'sha256': info['sha256'], 'fps_min': None}
                  for ident, info in listed.items()
                  if ident not in measured and isinstance(info, dict) and isinstance(info.get('sha256'), str)}
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print('unmeasured shaders not listed: %s' % error, flush=True)
        return []
    entries = scan(dir, verified=wanted)
    for entry in entries:
        info = listed[entry['id']]
        ms = info.get('gpu_ms')
        note = info.get('note')
        entry['measured'] = False
        entry['gpu_ms'] = ms if type(ms) in (int, float) and 0 < ms < 1e6 else None
        entry['note'] = note[:200] if isinstance(note, str) else ''
    return sorted(entries, key=lambda entry: (entry['title'].casefold(), entry['id']))


# ---------------------------------------------------------------------------
# Imported shaders (see shader_import.py and user_shaders.py)
# ---------------------------------------------------------------------------

def set_user_dir(path) -> None:
    if path is None:
        os.environ.pop(USER_DIR_ENV, None)
    else:
        os.environ[USER_DIR_ENV] = str(Path(path).absolute())


def user_dir() -> Optional[Path]:
    path = os.environ.get(USER_DIR_ENV)
    return Path(path) if path else None


def revision(ident: str) -> int:
    """Changes when an imported shader is replaced, so the renderer compiles it again."""
    return _user_revisions.get(ident, 0)


def touch(ident: str) -> None:
    _user_revisions[ident] = revision(ident) + 1


def user_library(only: Optional[str] = None) -> List[Dict]:
    """Imported shaders (all of them, or the one called `only`). Unreadable files and links are skipped."""
    folder = user_dir()
    if folder is None:
        return []
    ids = set()
    try:
        for path in ([folder / (only + '.glsl')] if only else folder.glob(USER_PREFIX + '*.glsl')):
            if USER_ID_RE.fullmatch(path.stem) and not path.is_symlink() and path.is_file():
                try:
                    path.read_text(encoding='utf-8')
                    ids.add(path.stem)
                except (OSError, UnicodeError) as error:
                    print('imported shader skipped: %s' % error, flush=True)
        entries = scan(str(folder), shader_ids=ids) if ids else []
    except OSError:
        return []
    for entry in entries:
        entry['measured'] = False
        entry['user'] = True
    return sorted(entries, key=lambda entry: (entry['title'].casefold(), entry['id']))


def find_entry(dir: str, shader_id: str) -> Optional[Dict]:
    """Catalogue entry of any shader that can be chosen by id: imported or in `dir`."""
    if USER_ID_RE.fullmatch(shader_id):
        entry = next(iter(user_library(only=shader_id)), None)
        if entry is not None:
            return entry
    return next(iter(scan(dir, shader_ids={shader_id})), None)


def runnable(entry: Dict) -> bool:
    """A shader runs unless its declaration is invalid (non-existent asset or buffer,
    no mainImage...) or uses channels and there is no machinery (decks_texture.py/Pillow)."""
    if entry.get('problems'):
        return False
    return not entry['uses_channels'] or soporte_canales(entry.get('channel_types', ()))


def load_source(dir: str, id: str) -> str:
    if not re.fullmatch(r'[a-z0-9_]+', id):
        raise ValueError('Invalid ID')
    path = os.path.join(dir, f'{id}.glsl')
    if not os.path.exists(path):
        raise FileNotFoundError(f'Shader {id} not found')
    with open(path, 'r') as f:
        return f.read()

if __name__ == '__main__':
    import sys
    if len(sys.argv) != 2:
        print('Usage: python3 catalog.py <shaders_dir>')
        sys.exit(1)
    entries = scan(sys.argv[1])
    print(f"{'ID':<26} {'Author':<20} {'Cost':<8} {'Runnable':<8} Canales")
    print('-' * 90)
    for e in entries:
        extra = ('multipaso ' + ''.join(e['buffers']) if e['multipass'] else 'canales' if e['uses_channels'] else '')
        extra += ('  PROBLEMAS: ' + '; '.join(e['problems'])) if e['problems'] else ''
        print(f"{e['id']:<26} {e['author'][:18] if e['author'] else '':<20} {e['cost']:<8} {runnable(e)!s:<8} {extra}")
