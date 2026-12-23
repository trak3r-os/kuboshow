"""Turns pasted shader source into a desk shader (the shaders/<id>.glsl format). Pure: no GL, no disk.

Three inputs are accepted:

  * Shadertoy: `mainImage`, a single pass, no channels that nothing supplies;
  * a standalone GLSL ES / WebGL fragment with `void main()` and time / resolution style uniforms;
  * ISF: a leading /*{ JSON }*/ comment, `void main()`, inputs of type float/long/bool/color/point2D.

The result is compiled exactly like a library shader (after the Shadertoy preamble of decks_glsl.py).
Edits to the pasted text never add or remove lines, and `#line` markers separate it from the generated
code, so a compiler error keeps the line number of the pasted source (see explain_log)."""
import hashlib
import json
import math
import re
import unicodedata
from typing import List, NamedTuple

import catalog

MAX_SOURCE_BYTES = 128 * 1024
ID_PREFIX = catalog.USER_PREFIX
MAX_TITLE = 80
MAX_CREDIT = 120

# `#line` bases of the generated code, far above any line a 128 KB source can have.
HEAD_LINE = 200000
TAIL_LINE = 300000


class ConvertError(ValueError):
    """The source cannot become a desk shader; the message is meant for the operator."""


class Converted(NamedTuple):
    id: str
    title: str
    format: str            # "shadertoy" | "glsl" | "isf"
    source: str
    notes: List[str]
    lines: int             # lines of the pasted source


# What decks_glsl._PREAMBULO_SHADERTOY already declares.
PREAMBLE = {'iResolution': 'vec3', 'iMouse': 'vec4', 'iTime': 'float', 'iFrame': 'int', 'hue': 'float',
            'level': 'float', 'speed': 'float', 'blackout': 'bool'}
PREAMBLE.update({'mando%d' % i: 'float' for i in range(1, 5)})
PREAMBLE.update({'%s%d' % (name, i): 'float' for name in ('iBand', 'iOnset') for i in range(1, 9)})
RESERVED = frozenset(PREAMBLE) | {'fragColor'}
_DESK_CONTROLS = ('hue', 'level', 'speed')

# Other names for the built-in values: name -> {declared type: expression}.
_ALIASES = {}
for _names, _types in (
        (('time', 'u_time', 'uTime', 'iTime', 'iGlobalTime'), {'float': 'iTime'}),
        (('resolution', 'u_resolution', 'uResolution', 'iResolution'), {'vec2': 'iResolution.xy', 'vec3': 'iResolution'}),
        (('mouse', 'u_mouse', 'uMouse', 'iMouse'), {'vec2': 'iMouse.xy', 'vec3': 'iMouse.xyz', 'vec4': 'iMouse'}),
        (('frame', 'u_frame', 'uFrame', 'iFrame'), {'int': 'iFrame', 'float': 'float(iFrame)'})):
    for _name in _names:
        _ALIASES[_name] = _types

# Shadertoy inputs the desk does not upload, given a fixed stand-in when the source uses them.
_STAND_INS = {
    'iTimeDelta': ('const float iTimeDelta = 0.04;', 'iTimeDelta is fixed at 1/25 s'),
    'iFrameRate': ('const float iFrameRate = 25.0;', 'iFrameRate is fixed at 25'),
    'iSampleRate': ('const float iSampleRate = 44100.0;', 'iSampleRate is fixed at 44100'),
    'iDate': ('#define iDate vec4(2026.0, 0.0, 1.0, iTime)', 'iDate is not the real date: its seconds are iTime'),
}

_UV_NAMES = frozenset(('uv', 'vUv', 'vUV', 'v_uv', 'v_UV', 'texCoord', 'vTexCoord', 'v_texCoord', 'v_texcoord',
                       'vTextureCoord'))

_TYPES = frozenset(['void', 'float', 'int', 'uint', 'bool', 'mat2', 'mat3', 'mat4']
                   + ['%svec%d' % (p, n) for p in ('', 'i', 'u', 'b') for n in (2, 3, 4)]
                   + ['mat%dx%d' % (a, b) for a in (2, 3, 4) for b in (2, 3, 4)])

_COMMENT_RE = re.compile(r'/\*.*?\*/|//[^\n]*', re.S)
_PREPROCESSOR_RE = re.compile(r'^[ \t]*#(?:[^\n]*\\\n)*[^\n]*', re.M)
_DECLARATION_RE = re.compile(
    r'(?:\blayout\s*\([^()]*\)\s*)?(?:\b(?:flat|smooth|centroid|invariant)\s+)*\b(uniform|varying|in|out)\s+'
    r'(?:(?:lowp|mediump|highp)\s+)?([A-Za-z_]\w*)\b([^;{}()]*)([;{])')
_PRECISION_RE = re.compile(r'\bprecision\s+(?:lowp|mediump)\s+float\s*;')
_IDENTIFIER_RE = re.compile(r'\b[A-Za-z_]\w*\b')


def _blank(text):
    return re.sub(r'[^\n]', ' ', text)


class _Source:
    """The pasted text plus two views of it with the same offsets: `code` without comments and `flat`
    without preprocessor lines either, with the brace and parenthesis depth at each position."""

    def __init__(self, text):
        self.text = text
        self.code = _COMMENT_RE.sub(lambda m: _blank(m.group()), text)
        if '/*' in self.code:
            raise ConvertError('line %d: unterminated comment' % (self.code[:self.code.index('/*')].count('\n') + 1))
        self.flat = _PREPROCESSOR_RE.sub(lambda m: _blank(m.group()), self.code)
        self.depth = []
        brace = paren = 0
        for char in self.flat:
            self.depth.append((brace, paren))
            if char == '{':
                brace += 1
            elif char == '}':
                brace -= 1
            elif char == '(':
                paren += 1
            elif char == ')':
                paren -= 1
        self.words = set(_IDENTIFIER_RE.findall(self.code))
        self._edits = []

    def line(self, at):
        return self.text.count('\n', 0, at) + 1

    def top(self, at):
        return self.depth[at] == (0, 0)

    def replace(self, start, end, new=''):
        """Replaces the span, keeping its number of lines; an empty replacement blanks it."""
        old = self.text[start:end]
        self._edits.append((start, end, new + '\n' * old.count('\n') if new else _blank(old)))

    def rename(self, name, new):
        for match in re.finditer(r'\b%s\b' % name, self.code):
            self.replace(match.start(), match.end(), new)

    def edited(self, at):
        return any(start <= at < end for start, end, _ in self._edits)

    def result(self):
        parts, done = [], 0
        for start, end, new in sorted(self._edits, key=lambda e: (e[0], -e[1])):
            if start < done:                      # inside a span already replaced
                continue
            parts += [self.text[done:start], new]
            done = end
        return ''.join(parts) + self.text[done:]

    def function(self, name):
        """Offsets (start of `void`, end of the body) of every definition of `void name(...)`."""
        found = []
        for match in re.finditer(r'\bvoid\s+%s\s*\(' % name, self.flat):
            if not self.top(match.start()):
                continue
            opening = self.flat.find('{', match.end())
            if opening < 0 or ';' in self.flat[match.end():opening]:
                continue                          # a prototype
            end, level = opening, 0
            while end < len(self.flat):
                level += {'{': 1, '}': -1}.get(self.flat[end], 0)
                end += 1
                if level == 0:
                    break
            found.append((match.start(), end))
        return found


class _Program:
    """Generated code around the pasted source."""

    def __init__(self):
        self.defines = []          # names redefined for the pasted code only
        self.head = []             # declarations before the pasted source
        self.setup = []            # assignments before calling the pasted entry point

    def declare(self, type_, name, value=None):
        """A global called `name` in the pasted source, renamed if the preamble already uses the name."""
        real = name
        if name in RESERVED:
            real = 'kubo_user_' + name
            self.head.append('#define %s %s' % (name, real))
            self.defines.append(name)
        self.head.append('%s %s;' % (type_, real))
        if value is not None:
            self.setup.append('%s = %s;' % (real, value))


def _uniforms_and_varyings(src, program, notes, fmt, supplied):
    """Maps or removes the uniform / in / out declarations. Returns the standalone output (type, name)."""
    outputs = []
    used_controls = []
    for match in _DECLARATION_RE.finditer(src.flat):
        if not src.top(match.start()):
            continue
        kind, type_, rest, end = match.groups()
        line = src.line(match.start(1))
        if end == '{':
            raise ConvertError('line %d: %s blocks are not supported' % (line, kind))
        names = []
        for declarator in rest.split(','):
            found = re.match(r'\s*([A-Za-z_]\w*)\s*(\[[^\]]*\])?\s*$', declarator)
            if not found:
                raise ConvertError('line %d: cannot read this %s declaration' % (line, kind))
            names.append(found.groups())
        src.replace(match.start(), match.end())
        for name, array in names:
            used = len(re.findall(r'\b%s\b' % name, src.code)) > 1
            if kind == 'uniform':
                if name in supplied:
                    continue
                if type_.startswith(('sampler', 'isampler', 'usampler')):
                    if not used:
                        continue
                    raise ConvertError('line %d: "%s" is a texture input; the desk does not supply textures to '
                                       'imported shaders' % (line, name))
                if not array and PREAMBLE.get(name) == type_:
                    if fmt != 'shadertoy' and name in _DESK_CONTROLS:
                        used_controls.append(name)
                    continue
                expression = None if array else _ALIASES.get(name, {}).get(type_)
                if expression:
                    program.declare(type_, name, expression)
                    if expression.startswith('iMouse'):
                        notes.append('There is no mouse on the desk: %s stays at 0' % name)
                    continue
                if not used:
                    continue
                raise ConvertError('line %d: nothing supplies the uniform "%s %s". Make it a constant in the code, '
                                   'or read a knob instead (mando1..mando4, 0 to 1)' % (line, type_, name))
            elif kind in ('in', 'varying'):
                if not used:
                    continue
                if type_ != 'vec2' or array or name not in _UV_NAMES:
                    raise ConvertError('line %d: "%s %s" comes from a vertex shader. Only a vec2 texture coordinate '
                                       '(vUv, v_uv, uv, vTexCoord...) can be imported' % (line, type_, name))
                program.declare('vec2', name, 'gl_FragCoord.xy / iResolution.xy')
            else:
                if type_ not in ('vec4', 'vec3') or array:
                    raise ConvertError('line %d: the output must be one vec4 or vec3' % line)
                outputs.append((type_, name))
    if used_controls:
        notes.append('Driven by the desk controls of the same name: %s' % ', '.join(used_controls))
    return outputs


def _rename_collisions(src, program):
    """Global variables and functions of the pasted code that reuse a name of the preamble."""
    structs = set(re.findall(r'\bstruct\s+([A-Za-z_]\w*)', src.flat))
    types = _TYPES | structs
    for match in re.finditer(r'\b(%s)\b' % '|'.join(sorted(RESERVED)), src.flat):
        name = match.group(1)
        if name in program.defines or not src.top(match.start()) or src.edited(match.start()):
            continue
        before = src.flat[:match.start()].rstrip()
        word = re.search(r'[A-Za-z_]\w*$', before)
        if before.endswith((',', ']')) or (word and word.group() in types):
            program.head.append('#define %s kubo_user_%s' % (name, name))
            program.defines.append(name)


def _common_checks(src):
    found = re.search(r'^[ \t]*#[ \t]*include\b', src.code, re.M)
    if found:
        raise ConvertError('line %d: #include is not supported; paste the included code' % src.line(found.start()))
    for match in re.finditer(r'^[ \t]*#[ \t]*(?:version|extension)\b[^\n]*', src.code, re.M):
        src.replace(match.start(), match.end())
    for match in _PRECISION_RE.finditer(src.flat):           # the desk always runs at highp
        src.replace(match.start(), match.end())


def _shadertoy(src, program, notes):
    decl = catalog.analizar_fuente(src.text)
    declared = set()
    if decl['dirigido']:
        if decl['errores']:
            raise ConvertError('; '.join(decl['errores']))
        if decl['orden'] != ['imagen']:
            raise ConvertError('Multi-pass shaders (buffers) cannot be imported: paste a single pass')
        channels = decl['pasadas']['imagen']['canales']
        if any(spec['tipo'] not in ('textura', 'cubo', 'ninguno') for spec in channels.values()):
            raise ConvertError('Only textures from the desk assets can feed a channel of an imported shader')
        problems = catalog.validar(decl)
        if problems:
            raise ConvertError('; '.join(problems))
        declared = {i for i, spec in channels.items() if spec['tipo'] != 'ninguno'}
    for match in re.finditer(r'\biChannel(?:([0-3])|Resolution|Time)\b', src.code):
        index = match.group(1)
        if (index is None and not declared) or (index is not None and int(index) not in declared):
            raise ConvertError('line %d: nothing supplies %s. This shader needs a texture, video or buffer input, '
                               'which an import does not have' % (src.line(match.start()), match.group()))
    for start, end in src.function('main'):
        src.replace(start, end)
    supplied = set(_STAND_INS) | {'iChannel%d' % i for i in range(4)} | {'iChannelResolution', 'iChannelTime'}
    if _uniforms_and_varyings(src, program, notes, 'shadertoy', supplied):
        raise ConvertError('A Shadertoy shader writes through mainImage and declares no "out" of its own')
    _rename_collisions(src, program)
    for name, (line, note) in _STAND_INS.items():
        if name in src.words and not re.search(r'\b(?:float|vec4)\s+%s\b' % name, _without_uniforms(src.flat)):
            program.head.append(line)
            notes.append(note)
    if program.setup:                          # other names for the built-ins need filling in first
        src.rename('mainImage', 'kubo_user_image')
        return ['void mainImage(out vec4 kubo_color, in vec2 kubo_coord) {'] + program.setup + [
            'kubo_user_image(kubo_color, kubo_coord);', '}']
    return []


def _without_uniforms(flat):
    return re.sub(r'\buniform\b[^;]*;', ' ', flat)


def _standalone(src, program, notes, fmt, supplied):
    """`void main()` code: renamed and called from a generated mainImage."""
    outputs = _uniforms_and_varyings(src, program, notes, fmt, supplied)
    if 'gl_FragColor' in src.words:
        outputs.append(('vec4', 'gl_FragColor'))
    if len(outputs) > 1:
        raise ConvertError('Only one colour output is supported')
    if not outputs:
        raise ConvertError('The shader writes no colour: declare "out vec4 ..." or use gl_FragColor')
    type_, name = outputs[0]
    if name == 'gl_FragColor':
        src.rename(name, 'kubo_gl_color')
        name = 'kubo_gl_color'
    _rename_collisions(src, program)
    src.rename('main', 'kubo_main')
    real = name if name not in RESERVED else 'kubo_user_' + name
    program.declare(type_, name)
    result = 'vec4(%s, 1.0)' % real if type_ == 'vec3' else real
    return (['void mainImage(out vec4 kubo_color, in vec2 kubo_coord) {'] + program.setup
            + ['%s = %s(0.0);' % (real, type_), 'kubo_main();', 'kubo_color = %s;' % result, '}'])


# ---------------------------------------------------------------------------
# ISF
# ---------------------------------------------------------------------------

_HEADER_RE = re.compile(r'\A\s*(?://[^\n]*\n\s*)*/\*(.*?)\*/', re.S)
_ISF_BUILTINS = {
    'TIME': ('float', 'iTime'),
    'TIMEDELTA': ('float', '0.04'),
    'DATE': ('vec4', 'vec4(2026.0, 1.0, 1.0, iTime)'),
    'RENDERSIZE': ('vec2', 'iResolution.xy'),
    'FRAMEINDEX': ('int', 'iFrame'),
    'PASSINDEX': ('int', '0'),
    'isf_FragNormCoord': ('vec2', 'gl_FragCoord.xy / iResolution.xy'),
    'vv_FragNormCoord': ('vec2', 'gl_FragCoord.xy / iResolution.xy'),
}


def _isf_header(text):
    """(metadata, None), (None, error message) or (None, None) when the source has no JSON comment."""
    found = _HEADER_RE.match(text)
    if not found or not found.group(1).strip().startswith('{'):
        return None, None
    try:
        meta = json.loads(found.group(1).strip())
    except json.JSONDecodeError as error:
        body = found.group(1)
        line = text.count('\n', 0, found.start(1)) + body[:len(body) - len(body.lstrip())].count('\n') + error.lineno
        return None, 'line %d: the ISF header is not valid JSON (%s)' % (line, error.msg)
    except RecursionError:
        return None, 'The ISF header is nested too deeply'
    return (meta, None) if isinstance(meta, dict) else (None, None)


def _number(value, name, what):
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, (int, float)) or not abs(value) < 1e30:       # also rejects NaN
        raise ConvertError('ISF input "%s": %s must be a number' % (name, what))
    return float(value)


def _glsl(value):
    text = repr(float(value))
    return text if '.' in text or 'e' in text else text + '.0'


def _vector(value, name, what, size, fill):
    if not isinstance(value, list) or not 0 < len(value) <= size:
        raise ConvertError('ISF input "%s": %s must be a list of up to %d numbers' % (name, what, size))
    numbers = [_number(v, name, what) for v in value]
    numbers += fill[len(numbers):]
    return 'vec%d(%s)' % (size, ', '.join(_glsl(v) for v in numbers))


def _short(value):
    return ('%.4f' % value).rstrip('0').rstrip('.')


def _range(entry, name, default_to):
    default = _number(entry['DEFAULT'], name, 'DEFAULT') if 'DEFAULT' in entry else None
    low = _number(entry['MIN'], name, 'MIN') if 'MIN' in entry else min(0.0, default or 0.0)
    high = _number(entry['MAX'], name, 'MAX') if 'MAX' in entry else max(default_to, default or 0.0)
    if default is None:
        default = (low + high) / 2
    return low, high, default


def _isf_inputs(meta, program, notes, controls):
    inputs = meta.get('INPUTS', [])
    if not isinstance(inputs, list):
        raise ConvertError('ISF: INPUTS must be a list')
    knobs = 0
    names = set()
    for entry in inputs:
        if not isinstance(entry, dict):
            raise ConvertError('ISF: every input needs a NAME and a TYPE')
        name, type_ = entry.get('NAME'), entry.get('TYPE')
        if (not isinstance(name, str) or not re.fullmatch(r'[A-Za-z_]\w{0,63}', name, re.A) or '__' in name
                or name.startswith(('gl_', 'kubo_')) or name in _ISF_BUILTINS or name in ('main', 'mainImage')
                or name in names):
            raise ConvertError('ISF: invalid or repeated input name %r' % (name,))
        names.add(name)
        if type_ == 'float' or (type_ == 'long' and 'VALUES' not in entry):
            whole = type_ == 'long'
            low, high, default = _range(entry, name, 1.0)
            if knobs < 4 and high > low:
                knobs += 1
                knob = 'mando%d' % knobs
                inside = low < default < high
                middle = default if inside else (low + high) / 2
                if inside:
                    value = '(%s < 0.5 ? mix(%s, %s, %s * 2.0) : mix(%s, %s, %s * 2.0 - 1.0))' % (
                        knob, _glsl(low), _glsl(default), knob, _glsl(default), _glsl(high), knob)
                else:
                    value = 'mix(%s, %s, %s)' % (_glsl(low), _glsl(high), knob)
                program.declare('int' if whole else 'float', name,
                                'int(floor(%s + 0.5))' % value if whole else value)
                label = entry.get('LABEL') if isinstance(entry.get('LABEL'), str) else name
                label = _one_line(label, 24) or name[:24]
                controls.append('// Mando: %d = %s' % (knobs, label))
                note = 'Knob %d = %s: %s to %s, centre (0.5) = %s' % (
                    knobs, label, _short(low), _short(high), _short(middle))
                if not inside and default != middle:
                    note += " (the file's default is %s)" % _short(default)
                notes.append(note)
                continue
            literal = 'int(%d)' % round(default) if whole else _glsl(default)
            program.declare('int' if whole else 'float', name, literal)
        elif type_ == 'long':
            values = entry.get('VALUES')
            if not isinstance(values, list) or not values:
                raise ConvertError('ISF input "%s": VALUES must be a list' % name)
            program.declare('int', name, 'int(%d)' % round(_number(entry.get('DEFAULT', values[0]), name, 'DEFAULT')))
        elif type_ == 'bool':
            program.declare('bool', name, 'true' if _number(entry.get('DEFAULT', 0), name, 'DEFAULT') else 'false')
        elif type_ == 'color':
            program.declare('vec4', name, _vector(entry.get('DEFAULT', [1, 1, 1, 1]), name, 'DEFAULT', 4,
                                                  [0.0, 0.0, 0.0, 1.0]))
        elif type_ == 'point2D':
            program.declare('vec2', name, _vector(entry.get('DEFAULT', [0, 0]), name, 'DEFAULT', 2, [0.0, 0.0]))
        else:
            raise ConvertError('ISF input "%s" of type %s is not supported (only float, long, bool, color and '
                               'point2D)' % (name, _one_line(str(type_), 20)))
    return names


def _isf(src, meta, program, notes, controls):
    passes = meta.get('PASSES') or []
    if (not isinstance(passes, list) or len(passes) > 1 or meta.get('PERSISTENT_BUFFERS')
            or any(not isinstance(p, dict) or p.get('TARGET') or p.get('PERSISTENT') for p in passes)):
        raise ConvertError('Multi-pass ISF (PASSES with targets or persistent buffers) is not supported')
    if meta.get('IMPORTED'):
        raise ConvertError('ISF imported images are not supported')
    found = re.search(r'\bIMG_(?:PIXEL|NORM_PIXEL|THIS_PIXEL|THIS_NORM_PIXEL|SIZE)\b', src.code)
    if found:
        raise ConvertError('line %d: %s reads an image, which the desk does not supply'
                           % (src.line(found.start()), found.group()))
    names = _isf_inputs(meta, program, notes, controls)
    for name, (type_, value) in _ISF_BUILTINS.items():
        if name in src.words:
            program.declare(type_, name, value)
    return _standalone(src, program, notes, 'isf', names | set(_ISF_BUILTINS))


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def _one_line(value, limit):
    """Text safe inside a `//` header line: no control characters and no line continuation."""
    text = ''.join(' ' if unicodedata.category(c)[0] in 'CZ' else c for c in str(value))
    return ' '.join(text.replace('\\', '/').split())[:limit]


def shader_id(title: str) -> str:
    """`user_<slug of the title>`, at most 53 characters of [a-z0-9_]."""
    ascii_ = unicodedata.normalize('NFKD', title).encode('ascii', 'ignore').decode().lower()
    slug = re.sub(r'[^a-z0-9]+', '_', ascii_).strip('_')[:48].rstrip('_')
    if not slug:
        slug = 'shader_' + hashlib.sha256(title.encode('utf-8')).hexdigest()[:8]
    return ID_PREFIX + slug


def convert(code, title, author='', license='') -> Converted:
    """The desk version of `code`. Raises ConvertError with a message for the operator."""
    for value, what in ((code, 'code'), (title, 'title'), (author, 'author'), (license, 'licence')):
        if not isinstance(value, str):
            raise ConvertError('The %s must be text' % what)
    try:
        size = len(code.encode('utf-8'))
        (title + author + license).encode('utf-8')
    except UnicodeEncodeError:
        raise ConvertError('The text is not valid Unicode') from None
    if size > MAX_SOURCE_BYTES:
        raise ConvertError('The shader is larger than %d KB' % (MAX_SOURCE_BYTES // 1024))
    title, author, license = _one_line(title, MAX_TITLE), _one_line(author, MAX_CREDIT), _one_line(license, MAX_CREDIT)
    if not title:
        raise ConvertError('Give the shader a title')
    text = code.lstrip('\ufeff').replace('\r\n', '\n').replace('\r', '\n').rstrip()
    if not text:
        raise ConvertError('There is no code to import')
    if any(ord(c) < 32 and c not in '\t\n' for c in text):
        raise ConvertError('The text contains control characters: paste or choose a plain text shader')

    meta, header_error = _isf_header(text)
    src = _Source(text)
    image = bool(src.function('mainImage'))
    entry = bool(src.function('main'))
    if header_error and not image:
        raise ConvertError(header_error)
    if not image and not entry:
        raise ConvertError('No mainImage() or void main() was found: is this a fragment shader?')
    fmt = 'isf' if meta is not None and entry else 'shadertoy' if image else 'glsl'
    program, notes, controls = _Program(), [], []
    # The desk's own header lines go first; a title header in the source would win over ours.
    for number, line in enumerate(text.split('\n')):
        if re.match(r'^\s*//\s*Título\s*:', line, re.I) or (fmt != 'shadertoy' and line.lstrip().startswith('//!')):
            start = sum(len(part) + 1 for part in text.split('\n')[:number])
            src.replace(start, start + len(line), '//')
    _common_checks(src)
    if fmt == 'shadertoy':
        tail = _shadertoy(src, program, notes)
    elif fmt == 'isf':
        tail = _isf(src, meta, program, notes, controls)
        if not author and isinstance(meta.get('CREDIT'), str):
            author = _one_line(meta['CREDIT'], MAX_CREDIT)
    else:
        tail = _standalone(src, program, notes, 'glsl', set())

    header = ['// Título: ' + title]
    if author:
        header.append('// Autor: ' + author)
    if license or not re.search(r'^\s*//\s*Licencia\s*:', text, re.I | re.M):
        header.append('// Licencia: ' + (license or 'Not stated'))
    header.append('// Imported as %s' % {'shadertoy': 'Shadertoy', 'glsl': 'standalone GLSL', 'isf': 'ISF'}[fmt])
    parts = header + controls + ['#line %d' % HEAD_LINE] + program.head + ['#line 1', src.result(), '']
    parts += ['#line %d' % TAIL_LINE] + ['#undef ' + name for name in program.defines] + tail
    return Converted(shader_id(title), title, fmt, '\n'.join(parts) + '\n',
                     list(dict.fromkeys(notes)), text.count('\n') + 1)


_LOG_RE = re.compile(r'(?:ERROR:\s*)?\b\d+:(\d+)(?:\(\d+\))?\s*:\s*(.*)')


def explain_log(log: str, lines: int, limit: int = 8) -> str:
    """A GLSL compiler log as `line N: message`, N being the line of the pasted source."""
    found = []
    for raw in str(log).split('\n'):
        match = _LOG_RE.search(raw)
        if not match or match.group(2).startswith('warning'):
            continue
        number, message = int(match.group(1)), re.sub(r'^error:\s*', '', match.group(2).strip())
        if number >= TAIL_LINE:
            where = 'after the last line'
        elif number >= HEAD_LINE:
            where = 'generated declarations'
        else:
            where = 'line %d' % min(number, lines)
        found.append('%s: %s' % (where, message))
    if not found:
        return str(log).strip()[:600]
    more = len(found) - limit
    return '\n'.join(found[:limit] + (['(%d more)' % more] if more > 0 else []))
