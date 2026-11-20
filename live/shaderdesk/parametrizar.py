import re

FACTOR = "(0.2 + 1.6 * {m})"

_PISTAS = {
    "speed", "scale", "zoom", "freq", "amp", "glow", "intens", "dens",
    "size", "radius", "thick", "twist", "rot", "bright", "contrast",
    "width", "depth", "fov", "warp", "noise", "detail", "wave",
    "turb", "bloom", "fade", "rate", "period", "spacing",
    "density", "power", "strength", "sharp", "bump",
}

_BLACKLIST_EXACT = {"PI", "TAU", "HALF_PI", "TWO_PI", "E", "PHI",
                    "INF", "INFINITY", "EPS", "EPSILON"}

_FLOAT_RE = re.compile(
    r'^[+-]?(?:\d+\.\d*|\.\d+|\d+\.)(?:[eE][+-]?\d+)?$'
)

_IDENT_RE = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')

_MANDO_RE = re.compile(r'\bmando[1-4]\b')

_HEADER_RE = re.compile(r'//\s*Mando:\s*([1-4])\s*=\s*(.*)$')


def _strip_comments(src):
    """Devuelve una copia de src con comentarios reemplazados por espacios,
    preservando longitud y saltos de linea (para poder indexar posiciones)."""
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == '/' and i + 1 < n and src[i + 1] == '/':
            j = i
            while j < n and src[j] != '\n':
                out.append(' ')
                j += 1
            i = j
        elif c == '/' and i + 1 < n and src[i + 1] == '*':
            j = i + 2
            while j + 1 < n and not (src[j] == '*' and src[j + 1] == '/'):
                out.append(' ' if src[j] != '\n' else '\n')
                j += 1
            if j + 1 < n:
                out.append(' ')
                out.append(' ')
                j += 2
            else:
                while j < n:
                    out.append(' ' if src[j] != '\n' else '\n')
                    j += 1
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def _is_blacklisted(name):
    u = name.upper()
    if u in _BLACKLIST_EXACT:
        return True
    if u.startswith("EPS"):
        return True
    if u.startswith("MAX_") or u.startswith("MIN_"):
        return True
    if u.endswith("_EPS"):
        return True
    return False


def _label(name):
    parts = []
    for chunk in name.split('_'):
        if not chunk:
            continue
        sub = re.findall(r'[A-Z]+[a-z]*|[a-z]+', chunk)
        for s in sub:
            if s:
                parts.append(s[0].upper() + s[1:].lower())
    label = " ".join(parts)
    if len(label) > 24:
        label = label[:24]
    return label


def _has_pista(name):
    low = name.lower()
    for p in _PISTAS:
        if p in low:
            return True
    return False


def _depth_at(text, pos):
    depth = 0
    for i in range(pos):
        c = text[i]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
    return depth


def _find_global_uses(text, name, exclude_positions):
    count = 0
    for m in _IDENT_RE.finditer(text):
        if m.group(0) != name:
            continue
        pos = m.start()
        if pos in exclude_positions:
            continue
        if _depth_at(text, pos) == 0:
            count += 1
    return count


def _in_for_while_header(text, name):
    for m in re.finditer(r'\b(for|while)\s*\(', text):
        start = m.end()
        depth = 1
        i = start
        n = len(text)
        while i < n and depth > 0:
            c = text[i]
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
            i += 1
        header = text[start:i]
        for im in _IDENT_RE.finditer(header):
            if im.group(0) == name:
                return True
    return False


def parametrizar(src, max_mandos=4):
    try:
        if not isinstance(src, str):
            return (src, {})
        max_mandos = int(max_mandos)
        if max_mandos < 0:
            max_mandos = 0
        if max_mandos > 4:
            max_mandos = 4

        # Idempotencia: si ya hay cabeceras // Mando:
        headers = []
        for line in src.splitlines():
            m = _HEADER_RE.match(line.strip())
            if m:
                headers.append((int(m.group(1)), m.group(2).strip()))
        if headers:
            ctl = {}
            for k, label in sorted(headers):
                ctl[f"mando{k}"] = label
            return (src, ctl)

        clean = _strip_comments(src)

        # Regla 6: si ya hay identificadores mando1..mando4 en el codigo (fuera de comentarios)
        if _MANDO_RE.search(clean):
            return (src, {})

        candidates = []

        lines = src.splitlines(keepends=True)
        offsets = []
        acc = 0
        for ln in lines:
            offsets.append(acc)
            acc += len(ln)

        def clean_line(idx):
            ln = lines[idx]
            start = offsets[idx]
            return clean[start:start + len(ln)]

        define_re = re.compile(
            r'^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s+([+-]?(?:\d+\.\d*|\.\d+|\d+\.)(?:[eE][+-]?\d+)?)\s*$'
        )
        const_re = re.compile(
            r'^\s*const\s+float\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([+-]?(?:\d+\.\d*|\.\d+|\d+\.)(?:[eE][+-]?\d+)?)\s*;\s*$'
        )
        local_re = re.compile(
            r'^\s*float\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([+-]?(?:\d+\.\d*|\.\d+|\d+\.)(?:[eE][+-]?\d+)?)\s*;\s*$'
        )

        for idx, ln in enumerate(lines):
            cl = clean_line(idx)
            depth = _depth_at(clean, offsets[idx])

            m = define_re.match(cl)
            if m:
                name, lit = m.group(1), m.group(2)
                if _FLOAT_RE.match(lit) and float(lit) != 0.0 and not _is_blacklisted(name):
                    candidates.append({
                        'name': name, 'literal': lit, 'kind': 'define',
                        'line_idx': idx, 'depth': depth,
                    })
                continue

            m = const_re.match(cl)
            if m:
                name, lit = m.group(1), m.group(2)
                if _FLOAT_RE.match(lit) and float(lit) != 0.0 and not _is_blacklisted(name):
                    candidates.append({
                        'name': name, 'literal': lit, 'kind': 'const',
                        'line_idx': idx, 'depth': depth,
                    })
                continue

            m = local_re.match(cl)
            if m:
                name, lit = m.group(1), m.group(2)
                if _FLOAT_RE.match(lit) and float(lit) != 0.0 and not _is_blacklisted(name):
                    if depth > 0 and _has_pista(name):
                        candidates.append({
                            'name': name, 'literal': lit, 'kind': 'local',
                            'line_idx': idx, 'depth': depth,
                        })

        if not candidates:
            return (src, {})

        filtered = []
        for cand in candidates:
            name = cand['name']
            if cand['kind'] in ('define', 'const'):
                own_positions = set()
                cl_start = offsets[cand['line_idx']]
                cl = clean[cl_start:cl_start + len(lines[cand['line_idx']])]
                for im in _IDENT_RE.finditer(cl):
                    if im.group(0) == name:
                        own_positions.add(cl_start + im.start())
                uses = _find_global_uses(clean, name, own_positions)
                if uses > 0:
                    continue
            if _in_for_while_header(clean, name):
                continue
            filtered.append(cand)

        if not filtered:
            return (src, {})

        def count_uses(cand):
            name = cand['name']
            own_positions = set()
            cl_start = offsets[cand['line_idx']]
            cl = clean[cl_start:cl_start + len(lines[cand['line_idx']])]
            for im in _IDENT_RE.finditer(cl):
                if im.group(0) == name:
                    own_positions.add(cl_start + im.start())
            total = 0
            for im in _IDENT_RE.finditer(clean):
                if im.group(0) == name and im.start() not in own_positions:
                    total += 1
            return total

        for cand in filtered:
            cand['uses'] = count_uses(cand)

        def sort_key(c):
            return (0 if _has_pista(c['name']) else 1, -c['uses'], c['line_idx'])

        ordered = sorted(filtered, key=sort_key)
        chosen = ordered[:max_mandos]

        assignment = {}
        for i, cand in enumerate(chosen):
            assignment[cand['name']] = (i + 1, cand)

        new_lines = list(lines)
        for name, (k, cand) in assignment.items():
            idx = cand['line_idx']
            ln = lines[idx]
            lit = cand['literal']
            factor = FACTOR.format(m=f"mando{k}")
            if cand['kind'] == 'define':
                new_ln = re.sub(
                    r'^(\s*#\s*define\s+' + re.escape(name) + r'\s+)' + re.escape(lit) + r'\s*$',
                    lambda m: m.group(1) + f"({lit} * {factor})",
                    ln.rstrip('\n')
                )
                if ln.endswith('\n'):
                    new_ln += '\n'
                new_lines[idx] = new_ln
            elif cand['kind'] == 'const':
                indent = re.match(r'^(\s*)', ln).group(1)
                new_ln = f"{indent}#define {name} ({lit} * {factor})"
                if ln.endswith('\n'):
                    new_ln += '\n'
                new_lines[idx] = new_ln
            elif cand['kind'] == 'local':
                new_ln = re.sub(
                    r'^(\s*float\s+' + re.escape(name) + r'\s*=\s*)' + re.escape(lit) + r'\s*;\s*$',
                    lambda m: m.group(1) + f"{lit} * {factor};",
                    ln.rstrip('\n')
                )
                if ln.endswith('\n'):
                    new_ln += '\n'
                new_lines[idx] = new_ln

        body = ''.join(new_lines)

        header_lines = []
        for k in range(1, max_mandos + 1):
            for name, (kk, cand) in assignment.items():
                if kk == k:
                    header_lines.append(f"// Mando: {k} = {_label(name)}")
                    break

        result = "\n".join(header_lines) + "\n" + body

        controls = {}
        for name, (k, cand) in assignment.items():
            controls[f"mando{k}"] = _label(name)

        return (result, controls)
    except Exception:
        return (src, {})


# ---------------------------------------------------------------------------
# Mandos universales: valen para CUALQUIER shader (transforman la entrada o la
# salida de mainImage), de modo que ninguno se quede sin parametros enlazables.
# Con el mando a 0.5 el resultado es identico al original.

_UNIVERSALES = (
    ("Zoom", "    float z = exp2(({m} - 0.5) * 2.0);\n"
             "    p = p / z;\n"),
    ("Rotacion", "    float a = ({m} - 0.5) * 6.2831853;\n"
                 "    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;\n"),
    ("Desplazar X", "    p.x += ({m} - 0.5) * iResolution.x;\n"),
    ("Contraste", None),   # post: se aplica al color de salida
)
_MAIN_RE = re.compile(r'\bmainImage\b')


def parametrizar_universal(src, controles):
    """Rellena los mandos libres (los que `controles` no usa) con efectos universales.

    Devuelve (src2, controles2). Renombra el mainImage original a mainImage_orig y anade un
    envoltorio mainImage que deforma fragCoord (zoom, rotacion, desplazamiento) y/o el contraste.
    Si no queda ningun mando libre, o el shader ya usa mando1..4, devuelve la entrada intacta.
    """
    try:
        libres = [k for k in range(1, 5) if f"mando{k}" not in controles]
        if not libres or not isinstance(src, str):
            return (src, dict(controles))
        if _MANDO_RE.search(_strip_comments(src)) and not controles:
            return (src, dict(controles))
        if len(_MAIN_RE.findall(_strip_comments(src))) != 1:
            return (src, dict(controles))
        pre, post, nuevos = "", "", {}
        for k, (etq, codigo) in zip(libres, _UNIVERSALES):
            m = f"mando{k}"
            nuevos[m] = etq
            if codigo is None:
                post += (f"    float kc = exp2(({m} - 0.5) * 2.0);\n"
                         f"    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;\n")
            else:
                pre += codigo.format(m=m)
        cuerpo = _MAIN_RE.sub("mainImage_orig", src)
        envoltorio = (
            "\nvoid mainImage(out vec4 fragColor, in vec2 fragCoord) {\n"
            "    vec2 c0 = 0.5 * iResolution.xy;\n"
            "    vec2 p = fragCoord - c0;\n" + pre +
            "    mainImage_orig(fragColor, p + c0);\n" + post + "}\n")
        cab = "".join(f"// Mando: {k} = {etq}\n"
                      for k, etq in sorted((int(m[-1]), e) for m, e in nuevos.items()))
        # las cabeceras de los mandos ya existentes se quedan arriba; las nuevas se anaden delante
        out = cab + cuerpo + envoltorio
        ctl2 = dict(controles)
        ctl2.update(nuevos)
        return (out, ctl2)
    except Exception:
        return (src, dict(controles))


def parametrizar_todo(src):
    """Constantes del propio shader primero; mandos universales en los huecos."""
    s1, c1 = parametrizar(src)
    return parametrizar_universal(s1, c1)
