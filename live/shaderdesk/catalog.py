"""Catalogo de shaders Shadertoy del desk y declaracion de canales/buffers (puro Python, sin GL).

Un shader de shaders/<id>.glsl puede ser:

  * de una sola pasada sin canales (todos los de antes): se ejecuta como siempre;
  * con iChannel0..3 sin declaracion (copia cruda de Shadertoy): los canales se eligen desde
    el desk (parametros ch0..ch3, ver model.py);
  * con DECLARACION en cabeceras `//!` (el formato de abajo): texturas, video y buffers
    multipaso con realimentacion (Buffer A..D), igual que en Shadertoy.

FORMATO DE LA DECLARACION (lineas que empiezan por `//!`; el resto es GLSL normal):

    //! iChannel0 = textura:circuitos filtro=mipmap borde=repetir vflip=si
    //! iChannel1 = video:orbita
    //! comun                      <- codigo comun a todas las pasadas (la pestana "Common")
    ...
    //! pasada A                   <- empieza el codigo del Buffer A (A, B, C o D)
    //! iChannel0 = buffer:A       <- canales de ESTA pasada (A se lee a si misma = fotograma previo)
    //! iChannel1 = textura:ruido_fbm_cobalto
    void mainImage(out vec4 fragColor, in vec2 fragCoord) { ... }
    //! pasada imagen              <- la pasada final (por defecto, lo que hay antes de cualquier "pasada")
    //! iChannel0 = buffer:A
    void mainImage(out vec4 fragColor, in vec2 fragCoord) { ... }

  * especificacion de canal: ninguno | textura:<asset> | cubo:<asset> | buffer:<A-D> | video[:<asset>]
    (`none`, `texture`, `cube` tambien valen). <asset> es el nombre de assets/ sin extension.
  * opciones: filtro=lineal|cercano|mipmap, borde=sujeto|repetir, vflip=si|no. Valores por
    defecto como Shadertoy: textura mipmap+repetir+vflip, buffer lineal+sujeto, video lineal+sujeto.
  * orden de ejecucion: A, B, C, D y por ultimo imagen. Un buffer que lee a otro anterior ve su
    fotograma ACTUAL; uno que se lee a si mismo o a uno posterior ve el fotograma PREVIO.
  * iFrame empieza en 0 al arrancar el shader (como en Shadertoy) y los buffers parten de 0.
  * una pasada que no declara un canal lo deja sin enlazar (textura negra 1x1); en la pasada
    final los parametros del desk ch0..ch3 pueden sustituir cada canal (por defecto "auto" =
    lo declarado).

CABECERA DE AUTORIA (obras originales; los copiados de Shadertoy llevan "Copied from"/"Created by"):

    // Autor: nombre            <- aparece como `author` en el catalogo
    // Licencia: MIT            <- aparece como `license_note` (por defecto, la licencia de Shadertoy)
    // Mando: 1 = Zoom          <- etiqueta del mando 1 (1..4); el shader lo lee como `uniform float mando1` (0..1)

Este modulo valida la declaracion y comprueba que los assets existen; el que la ejecuta es
decks_texture.py (via decks.FABRICA_CANALES)."""
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional

RAIZ_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(RAIZ_DIR, 'assets')

EXT_IMAGEN = ('.png', '.ppm', '.jpg', '.jpeg')
EXT_VIDEO = ('.mp4', '.webm', '.mov', '.mkv')
BUFFERS = ('A', 'B', 'C', 'D')

_NOMBRE_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.\-]*')
_COMENTARIOS_RE = re.compile(r'/\*.*?\*/|//[^\n]*', re.S)
_CANALES_RE = re.compile(r'\biChannel(?:[0-3]|Resolution|Time)\b')
_MAINIMAGE_RE = re.compile(r'\bmainImage\s*\(')
_DIRECTIVA_RE = re.compile(r'^\s*//!\s*(.*?)\s*$')
_CANAL_RE = re.compile(r'^iChannel([0-3])\s*=\s*(\S.*)$')
_CABECERA_RE = re.compile(r'^\s*//\s*(Autor|Licencia|Título)\s*:\s*(\S.*?)\s*$', re.I)
_INFORME_DRM = 'drm_720p60.json'
_MANDO_RE = re.compile(r'^\s*//\s*Mando\s*:\s*([1-4])\s*=\s*(\S.*?)\s*$', re.I)

_TIPOS = {'ninguno': 'ninguno', 'none': 'ninguno', 'textura': 'textura', 'texture': 'textura',
          'cubo': 'cubo', 'cube': 'cubo', 'buffer': 'buffer', 'video': 'video'}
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
}


# ---------------------------------------------------------------------------
# Assets (imagenes y videos de assets/)
# ---------------------------------------------------------------------------

def listar_assets(assets_dir: Optional[str] = None) -> Dict[str, Dict[str, str]]:
    """{"imagenes": {nombre: ruta}, "videos": {nombre: ruta}} con el nombre sin extension.
    Solo el primer nivel de assets/ (los modelos .obj y assets/models/ no cuentan). Si dos
    ficheros comparten nombre gana el de la extension anterior en EXT_IMAGEN/EXT_VIDEO."""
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
    return res


def ruta_asset(tipo: str, nombre: str, assets_dir: Optional[str] = None) -> Optional[str]:
    """Ruta absoluta del asset ("imagenes" | "videos") o None si no existe o el nombre no es valido."""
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


# Capturadoras V4L2 (UVC): se usan como un video mas con el nombre `captura<N>` (= /dev/video<N>).
CAPTURA_RE = re.compile(r'captura([0-9]{1,2})')
SYSFS_V4L = '/sys/class/video4linux'


def es_captura(nombre) -> bool:
    return isinstance(nombre, str) and CAPTURA_RE.fullmatch(nombre) is not None


def dispositivo_captura(nombre) -> Optional[str]:
    """'captura0' -> '/dev/video0'; None si el nombre no es de una captura."""
    m = CAPTURA_RE.fullmatch(nombre) if isinstance(nombre, str) else None
    return '/dev/video%d' % int(m.group(1)) if m else None


def listar_capturas(sysfs: str = SYSFS_V4L) -> List[str]:
    """Nombres captura<N> de los nodos V4L2 que parecen capturadoras USB: nodo de video con
    indice 0 (los UVC exponen un segundo nodo de metadatos) que no es un codec ni el ISP de la Pi."""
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
    """Valores del parametro ch0..ch3 del desk: auto (lo declarado por el shader), ninguno,
    los buffers y un `textura:<n>` / `video:<n>` por cada asset real."""
    a = listar_assets(assets_dir)
    return (['auto', 'ninguno'] + ['buffer:' + b for b in BUFFERS]
            + ['textura:' + n for n in a['imagenes']] + ['video:' + n for n in a['videos']]
            + ['video:' + n for n in listar_capturas()])


def nombres_imagen(assets_dir: Optional[str] = None) -> List[str]:
    return list(listar_assets(assets_dir)['imagenes'])


def nombres_video(assets_dir: Optional[str] = None) -> List[str]:
    """Videos de assets/ y capturadoras detectadas (captura<N>)."""
    return list(listar_assets(assets_dir)['videos']) + listar_capturas()


# ---------------------------------------------------------------------------
# Especificacion de un canal
# ---------------------------------------------------------------------------

def parsear_canal(texto: str) -> Dict:
    """'textura:circuitos filtro=lineal vflip=no' -> {"tipo","nombre","filtro","borde","vflip"}.
    Lanza ValueError si no es valido (no mira si el asset existe: eso es `validar`)."""
    partes = str(texto).split()
    if not partes:
        raise ValueError('canal vacio')
    cabeza, _, nombre = partes[0].partition(':')
    tipo = _TIPOS.get(cabeza.lower())
    if tipo is None:
        raise ValueError('tipo de canal desconocido: %r' % cabeza)
    if tipo == 'ninguno':
        nombre = None
    elif tipo == 'buffer':
        nombre = nombre.upper()
        if nombre not in BUFFERS:
            raise ValueError('buffer desconocido: %r (A, B, C o D)' % nombre)
    elif tipo == 'video':
        nombre = nombre or None            # None = el primer video de assets/
    elif not nombre:
        raise ValueError('el canal %s necesita un asset (%s:<nombre>)' % (tipo, tipo))
    if nombre is not None and tipo != 'buffer' and not _NOMBRE_RE.fullmatch(nombre):
        raise ValueError('nombre de asset no valido: %r' % nombre)
    filtro, borde, vflip = _DEFECTOS[tipo]
    for opcion in partes[1:]:
        k, sep, v = opcion.partition('=')
        k, v = k.lower(), v.lower()
        if not sep:
            raise ValueError('opcion sin valor: %r' % opcion)
        if k == 'filtro' and v in _FILTROS:
            filtro = _FILTROS[v]
        elif k == 'borde' and v in _BORDES:
            borde = _BORDES[v]
        elif k == 'vflip' and v in _BOOLEANOS:
            vflip = _BOOLEANOS[v]
        else:
            raise ValueError('opcion de canal no valida: %r' % opcion)
    return {'tipo': tipo, 'nombre': nombre, 'filtro': filtro, 'borde': borde, 'vflip': vflip}


def texto_canal(spec: Optional[Dict]) -> str:
    """Forma corta legible de una especificacion (para estado y paneles)."""
    if not spec or spec['tipo'] == 'ninguno':
        return 'ninguno'
    return spec['tipo'] + (':' + spec['nombre'] if spec['nombre'] else '')


# ---------------------------------------------------------------------------
# Analisis de un fuente GLSL con directivas
# ---------------------------------------------------------------------------

def sin_comentarios(fuente: str) -> str:
    return _COMENTARIOS_RE.sub(' ', fuente)


def analizar_fuente(fuente: str) -> Dict:
    """Divide el fuente en pasadas y lee las directivas `//!`. No toca el disco.

    Devuelve {"dirigido": hay directivas, "usa_canales": el GLSL usa iChannel* (fuera de
    comentarios), "errores": [...], "orden": [pasadas en orden de ejecucion],
    "pasadas": {nombre: {"codigo": GLSL, "canales": {0..3: spec}, "tiene_codigo": bool}}}.
    El `codigo` de cada pasada es el fuente completo con las lineas de las demas pasadas en
    blanco (las de `comun` se conservan): asi los numeros de linea de un error de compilacion
    siguen siendo los del fichero."""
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
            errores.append('linea %d: directiva vacia' % n)
        elif palabras[0].lower() in ('pasada', 'pass'):
            nombre = palabras[1] if len(palabras) == 2 else ''
            nombre = 'imagen' if nombre.lower() in ('imagen', 'image') else nombre.upper()
            if nombre != 'imagen' and nombre not in BUFFERS:
                errores.append('linea %d: pasada desconocida %r (A, B, C, D o imagen)' % (n, nombre))
            else:
                actual = nombre
                canales.setdefault(nombre, {})
                if nombre not in declaradas:
                    declaradas.append(nombre)
        elif palabras[0].lower() in ('comun', 'common') and len(palabras) == 1:
            actual = 'comun'
        elif _CANAL_RE.match(cuerpo):
            if actual == 'comun':
                errores.append('linea %d: la seccion comun no tiene canales' % n)
                continue
            i, resto = _CANAL_RE.match(cuerpo).groups()
            try:
                canales[actual][int(i)] = parsear_canal(resto)
            except ValueError as e:
                errores.append('linea %d: iChannel%s: %s' % (n, i, e))
        else:
            errores.append('linea %d: directiva desconocida %r' % (n, cuerpo))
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


def validar(decl: Dict, assets_dir: Optional[str] = None) -> List[str]:
    """Lista de problemas de una declaracion (vacia = valida): errores de sintaxis, pasadas
    sin mainImage, buffers leidos que no existen y assets inexistentes."""
    problemas = list(decl['errores'])
    assets = listar_assets(assets_dir)
    pasadas = decl['pasadas']
    for nombre in decl['orden']:
        p = pasadas[nombre]
        etiqueta = 'la pasada final' if nombre == 'imagen' else 'el buffer %s' % nombre
        if not p['tiene_codigo'] and not decl['comun_tiene_main']:
            problemas.append('%s no define mainImage' % etiqueta)
        for i, spec in sorted(p['canales'].items()):
            if spec['tipo'] in ('textura', 'cubo') and spec['nombre'] not in assets['imagenes']:
                problemas.append('iChannel%d de %s: la imagen %r no existe en assets/' % (i, etiqueta, spec['nombre']))
            elif (spec['tipo'] == 'video' and spec['nombre'] is not None and not es_captura(spec['nombre'])
                    and spec['nombre'] not in assets['videos']):
                problemas.append('iChannel%d de %s: el video %r no existe en assets/' % (i, etiqueta, spec['nombre']))
            elif spec['tipo'] == 'video' and spec['nombre'] is None and not assets['videos']:
                problemas.append('iChannel%d de %s: no hay ningun video en assets/' % (i, etiqueta))
            elif spec['tipo'] == 'buffer' and spec['nombre'] not in pasadas:
                problemas.append('iChannel%d de %s lee el buffer %s, que no tiene pasada' % (i, etiqueta, spec['nombre']))
    return problemas


def soporte_canales(tipos=()) -> bool:
    """Hay maquinaria para ejecutar canales: decks_texture.py importable y, si el shader usa
    texturas o cubos, Pillow (buffers y video no lo necesitan)."""
    try:
        if importlib.util.find_spec('decks_texture') is None:
            return False
        if {'textura', 'cubo'} & set(tipos):
            return importlib.util.find_spec('PIL') is not None
        return True
    except (ImportError, ValueError):
        return False


# ---------------------------------------------------------------------------
# Catalogo
# ---------------------------------------------------------------------------

def scan(dir: str, assets_dir: Optional[str] = None, *, shader_ids=None, verified=None) -> List[Dict]:
    entries = []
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
        title = id.replace('_', ' ').title()
        author, url, licencia = None, None, None
        controls = {}
        for line in content.split('\n'):
            m = re.search(r'https?://[^\s]+', line)
            if m and 'Copied from' in line:
                url = url or m.group()
            elif m and 'Created by' in line:
                author = author or m.group()
            else:
                # obras originales: cabecera `// Autor: ...` y `// Licencia: ...`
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
        problems = validar(decl, assets_dir) if uses_channels else []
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
        entries.append({
            'id': id,
            'file': file,
            'title': title,
            'author': author,
            'url': url,
            'license_note': licencia or 'Shadertoy license (CC-BY-NC-SA 3.0)',
            'uses_channels': uses_channels,
            'multipass': bool(buffers),
            'buffers': buffers,
            'channels': declared,
            'channel_types': sorted(tipos),
            'problems': problems,
            'loops': loops,
            'lines': lines,
            'cost': cost,
            'controls': controls
        })
        if verified is not None:
            entries[-1]['drm_fps'] = result['fps_min']
    return entries


def informe_drm(dir: str, mode: Optional[str] = None, dual: bool = False) -> Path:
    """Informe de medición para el modo de salida (drm_<modo>.json); si no existe, el de 720p60.
    La salida dual se midió a 720p y siempre usa ese informe."""
    if mode and not dual and re.fullmatch(r'\d{3,4}x\d{3,4}', mode):
        path = Path(dir) / f'drm_{mode}.json'
        if path.is_file():
            return path
    return Path(dir) / _INFORME_DRM


def biblioteca_drm(dir: str, *, dual: bool = False, mode: Optional[str] = None) -> List[Dict]:
    """Biblioteca medida en DRM para el modo de salida. Una fuente editada requiere una nueva medición."""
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


def runnable(entry: Dict) -> bool:
    """Un shader se ejecuta salvo que su declaracion sea invalida (asset o buffer inexistente,
    sin mainImage...) o use canales y no haya maquinaria (decks_texture.py/Pillow)."""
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
