"""Mide un lote de shaders .glsl estilo Shadertoy: compilación, coste por fotograma y calidad visual.

Se ejecuta desde el directorio live/shaderdesk con el python del venv.
Modo padre (por defecto): reparte los ids en trozos y lanza procesos hijo con subprocess.
Modo hijo (--hijo): abre un contexto GL con mesa.pbuffer y mide cada shader con el Renderer real.
"""
import argparse
import warnings
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)   # Pillow: getdata() se retira en 2027

# los módulos del motor (model, decks, show...) están en el directorio padre de tools/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _parse_args(argv):
    p = argparse.ArgumentParser(description="Medidor de lote de shaders .glsl")
    p.add_argument("dir", help="Carpeta con <id>.glsl (cuerpo estilo Shadertoy)")
    p.add_argument("--ids", default=None, help="Lista de ids separados por comas")
    p.add_argument("--w", type=int, default=640, help="Ancho del framebuffer")
    p.add_argument("--h", type=int, default=360, help="Alto del framebuffer")
    p.add_argument("--n", type=int, default=30, help="Fotogramas medidos por shader")
    p.add_argument("--warm", type=int, default=5, help="Fotogramas de calentamiento")
    p.add_argument("--json", default=None, help="Fichero JSONL de salida (reanudable)")
    p.add_argument("--thumbs", default=None, help="Carpeta para miniaturas JPG")
    p.add_argument("--chunk", type=int, default=12, help="Ids por proceso hijo")
    p.add_argument("--timeout", type=float, default=90.0, help="Segundos por shader antes de matar al hijo")
    p.add_argument("--hijo", action="store_true", help="Modo hijo: medir directamente")
    return p.parse_args(argv)


def _cargar_ids(dir_path, ids_arg):
    """Devuelve la lista ordenada de ids a medir."""
    dir_path = Path(dir_path)
    if not dir_path.is_dir():
        raise SystemExit(f"La carpeta {dir_path} no existe o no es un directorio")
    todos = sorted(p.stem for p in dir_path.glob("*.glsl"))
    if ids_arg:
        pedidos = [s.strip() for s in ids_arg.split(",") if s.strip()]
        ids = [i for i in pedidos if i in todos]
        faltan = [i for i in pedidos if i not in todos]
        if faltan:
            print(f"[aviso] ids no encontrados en {dir_path}: {faltan}", file=sys.stderr)
    else:
        ids = todos
    return ids


def _ids_hechos(json_path):
    """Lee los ids ya presentes en el JSONL de salida (para reanudar)."""
    if not json_path:
        return set()
    hechos = set()
    p = Path(json_path)
    if p.exists():
        with p.open("r", encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if not linea:
                    continue
                try:
                    obj = json.loads(linea)
                except json.JSONDecodeError:
                    continue
                if "id" in obj:
                    hechos.add(obj["id"])
    return hechos


def _escribir_jsonl(json_path, resultado):
    """Añade una línea JSON al fichero (creándolo si hace falta) y lo deja en disco."""
    if not json_path:
        return
    p = Path(json_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(resultado, ensure_ascii=False) + "\n")
        f.flush()


def _trozar(ids, tam):
    """Divide la lista en trozos de a lo más `tam` elementos."""
    return [ids[i:i + tam] for i in range(0, len(ids), tam)]


def _lanzar_hijo(dir_path, ids, args):
    """Lanza un proceso hijo para medir `ids` y devuelve el Popen."""
    cmd = [
        sys.executable, str(Path(__file__).resolve()),
        dir_path, "--hijo",
        "--ids", ",".join(ids),
        "--w", str(args.w), "--h", str(args.h),
        "--n", str(args.n), "--warm", str(args.warm),
        "--chunk", str(args.chunk),
    ]
    if args.json:
        cmd += ["--json", args.json]
    if args.thumbs:
        cmd += ["--thumbs", args.thumbs]
    return subprocess.Popen(
        cmd, stdout=subprocess.PIPE, text=True, bufsize=1,   # stderr heredado: los errores del hijo se ven
    )


def _esperar_linea(proc, timeout):
    """Espera una línea JSON del hijo con un temporizador. Devuelve (objeto, True) o (None, False) si se cuelga."""
    import select
    while True:
        lista, _, _ = select.select([proc.stdout], [], [], timeout)
        if lista:
            linea = proc.stdout.readline()
            if not linea:
                return None, False  # EOF
            linea = linea.strip()
            if not linea:
                continue
            try:
                return json.loads(linea), True
            except json.JSONDecodeError:
                continue
        # Si el proceso murió, también es fin
        if proc.poll() is not None:
            # Drenar lo que quede en el buffer
            resto = proc.stdout.read()
            for l in resto.splitlines():
                l = l.strip()
                if not l:
                    continue
                try:
                    return json.loads(l), True
                except json.JSONDecodeError:
                    continue
            return None, False
        # el proceso sigue vivo pero no ha dicho nada en `timeout` segundos: se da por colgado
        return None, False


def modo_padre(args):
    """Coordina los procesos hijo, reanuda y escribe resultados."""
    ids = _cargar_ids(args.dir, args.ids)
    if not ids:
        print("[padre] No hay shaders que medir", file=sys.stderr)
        return
    hechos = _ids_hechos(args.json)
    pendientes = [i for i in ids if i not in hechos]
    if not pendientes:
        print(f"[padre] Todos los ids ya estaban en {args.json}", file=sys.stderr)
        return

    # Si un hijo se cuelga se corta el trozo; se repiten pasadas con lo que falte
    # (el id colgado ya queda anotado como fallido, así que cada pasada avanza).
    while pendientes:
        _pasada(args, pendientes)
        hechos = _ids_hechos(args.json)
        quedan = [i for i in ids if i not in hechos]
        if len(quedan) >= len(pendientes):
            print(f"[padre] sin progreso; se abandonan {len(quedan)} ids", file=sys.stderr)
            break
        pendientes = quedan

    print("[padre] Lote terminado", file=sys.stderr)


def _pasada(args, pendientes):
    trozos = _trozar(pendientes, args.chunk)
    print(f"[padre] {len(pendientes)} shaders en {len(trozos)} trozos (chunk={args.chunk})", file=sys.stderr)

    for idx, trozo in enumerate(trozos, 1):
        print(f"[padre] Trozo {idx}/{len(trozos)}: {trozo}", file=sys.stderr)
        proc = _lanzar_hijo(args.dir, trozo, args)
        # Seguimiento del shader en curso para marcarlo si el hijo muere/cuelga
        en_curso = None
        try:
            while True:
                obj, ok = _esperar_linea(proc, args.timeout)
                if not ok:
                    # Cuelgue o muerte sin más líneas
                    if en_curso is not None:
                        res = {"id": en_curso, "ok": False, "error": "colgado o caído"}
                        _escribir_jsonl(args.json, res)
                        print(f"[padre] {en_curso}: colgado o caído", file=sys.stderr)
                    break
                if obj.get("inicio"):
                    en_curso = obj["id"]
                    print(f"[padre] midiendo {en_curso}...", file=sys.stderr)
                elif "id" in obj:
                    _escribir_jsonl(args.json, obj)
                    estado = "ok" if obj.get("ok") else f"error: {obj.get('error')}"
                    print(f"[padre] {obj['id']}: {estado}", file=sys.stderr)
                    en_curso = None
                else:
                    # Línea sin id (aviso): se ignora
                    pass
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()


def modo_hijo(args):
    """Mide los shaders en un solo proceso con contexto GL."""
    import model  # noqa: F401  (asegura que el módulo esté cargado si hace falta)
    import decks
    from show import Store
    from renderer import Renderer
    from mesa import pbuffer
    import ctypes
    from OpenGL import GL as _GL
    from OpenGL.GL import glGetError
    from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels   # versión cruda: GLES solo lee RGBA/UNSIGNED_BYTE
    from PIL import Image

    dir_path = Path(args.dir)
    ids = [s.strip() for s in (args.ids or "").split(",") if s.strip()]
    if not ids:
        return

    W, H = args.w, args.h

    with pbuffer(W, H):
        store = Store()
        store.update({
            "text": "", "mix": 0, "hue": .5,
            "deckA": "neon", "level": 0.7, "speed": 1.0,
        })
        # Renderer base con un shader de referencia (neon) para inicializar el contexto
        r = Renderer("lote", store, dir_path / "neon.glsl")
        r.init(W, H)
        gl = r._gl

        # Parchear decks.Neon._cargar para servir el texto del shader de prueba
        neon_clase = getattr(decks, "Neon", None)
        if neon_clase is None or not hasattr(neon_clase, "_cargar"):
            print(json.dumps({"id": ids[0], "ok": False, "error": "decks.Neon._cargar no disponible"}), flush=True)
            return
        _cargar_original = neon_clase._cargar

        # Variable global para el texto del shader actual
        _shader_actual = {"texto": ""}

        def _cargar_parcheado(self, ident):
            if ident == "prueba_lote":
                return _shader_actual["texto"]
            return _cargar_original(self, ident)

        neon_clase._cargar = _cargar_parcheado

        def _resultado(id_, **campos):
            base = {"id": id_, "ok": None, "error": None, "ms": None, "ms_p95": None,
                    "media": None, "std": None, "movimiento": None, "saturado": None,
                    "lento": None}
            base.update(campos)
            print(json.dumps(base, ensure_ascii=False), flush=True)

        def _leer_rgb():
            """Lee el framebuffer (RGBA, el único formato de lectura que garantiza GLES) y lo devuelve como imagen RGB."""
            buf = ctypes.create_string_buffer(W * H * 4)
            glReadPixels(0, 0, W, H, _GL.GL_RGBA, _GL.GL_UNSIGNED_BYTE, buf)
            return Image.frombytes("RGBA", (W, H), buf.raw).convert("RGB")

        def _leer_luma(t):
            """Dibuja un fotograma en el tiempo t y devuelve la imagen L 64x36."""
            frame = int(t * 25.0)
            r.render(frame, t)
            gl.glFinish()
            img = _leer_rgb()
            img = img.transpose(Image.FLIP_TOP_BOTTOM).convert("L").resize((64, 36), Image.BILINEAR)
            return img

        def _stats_luma(img):
            """Media, desviación típica y fracción saturada de una imagen L 64x36."""
            pix = list(img.getdata())
            n = len(pix)
            if n == 0:
                return 0.0, 0.0, 0.0
            media = sum(pix) / n
            var = sum((p - media) ** 2 for p in pix) / n
            std = var ** 0.5
            sat = sum(1 for p in pix if p > 0.97 * 255) / n
            return media / 255.0, std / 255.0, sat

        def _movimiento(img1, img2):
            """Media de |L1 - L2| entre dos imágenes L del mismo tamaño."""
            d1 = list(img1.getdata())
            d2 = list(img2.getdata())
            n = len(d1)
            if n == 0:
                return 0.0
            return sum(abs(a - b) for a, b in zip(d1, d2)) / n / 255.0

        # Cerrar el parcheo al terminar
        try:
            for id_ in ids:
                print(json.dumps({"id": id_, "inicio": True}), flush=True)
                gl.glGetError()  # limpiar errores previos

                # Cargar el texto del shader
                fichero = dir_path / f"{id_}.glsl"
                if not fichero.exists():
                    _resultado(id_, ok=False, error="fichero no encontrado")
                    continue
                try:
                    _shader_actual["texto"] = fichero.read_text(encoding="utf-8")
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error leyendo fichero: {e}")
                    continue

                # Cambiar a "neon" un fotograma y luego al shader de prueba
                try:
                    store.set_shader("neon")
                    r.render(0, 0.0)
                    gl.glFinish()
                    store.set_shader("prueba_lote")
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error cambiando shader: {e}")
                    continue

                # 1) Dos fotogramas de prueba para detectar errores de compilación/ejecución
                try:
                    r.render(0, 0.0)
                    gl.glFinish()
                    r.render(1, 1.0 / 25.0)
                    gl.glFinish()
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error dibujando: {e}")
                    continue

                estado = store.state()
                render_info = estado.get("render", {}) if isinstance(estado, dict) else {}
                error_render = render_info.get("error") if isinstance(render_info, dict) else None
                # el shader de prueba vive en la fuente "neon": ahí están su id activo y su error de compilación
                fuente = (render_info.get("fuentes", {}) or {}).get("neon", {}) if isinstance(render_info, dict) else {}
                activa = fuente.get("shader") if isinstance(fuente, dict) else None
                if error_render is None and isinstance(fuente, dict):
                    error_render = fuente.get("error")

                if error_render is not None:
                    _resultado(id_, ok=False, error=str(error_render)[:200])
                    continue
                if activa != "prueba_lote":
                    _resultado(id_, ok=False, error=f"shader no activo (activa={activa})")
                    continue

                # 2) Calentamiento y medición de tiempos
                try:
                    for i in range(args.warm):
                        r.render(i, i / 25.0)
                        gl.glFinish()
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error en calentamiento: {e}")
                    continue

                tiempos = []
                lento = False
                try:
                    for i in range(args.n):
                        t0 = time.perf_counter()
                        r.render(args.warm + i, (args.warm + i) / 25.0)
                        gl.glFinish()
                        dt = (time.perf_counter() - t0) * 1000.0
                        if i == 0 and dt > 1500.0:
                            lento = True
                            tiempos.append(dt)
                            break
                        tiempos.append(dt)
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error midiendo: {e}")
                    continue

                if not tiempos:
                    _resultado(id_, ok=False, error="sin fotogramas medidos")
                    continue

                ms = statistics.median(tiempos)
                # p95: ordenar y tomar el percentil 95
                ordenados = sorted(tiempos)
                k = max(0, min(len(ordenados) - 1, int(round(0.95 * (len(ordenados) - 1)))))
                ms_p95 = ordenados[k]

                # 3) Estadísticas de imagen en t=1.0 y t=4.0
                try:
                    img1 = _leer_luma(1.0)
                    img2 = _leer_luma(4.0)
                    media, std, saturado = _stats_luma(img1)
                    movimiento = _movimiento(img1, img2)
                except Exception as e:
                    print(f"[hijo] {id_}: error en estadisticas: {e!r}", file=sys.stderr)
                    media = std = saturado = movimiento = None

                # Comprobar errores GL tras dibujar
                err_gl = gl.glGetError()
                error_gl = None
                if err_gl != 0:
                    error_gl = f"GL error 0x{err_gl:04x}"

                # 4) Miniatura (frame de t=4.0 a 320x180)
                if args.thumbs:
                    try:
                        thumbs_dir = Path(args.thumbs)
                        thumbs_dir.mkdir(parents=True, exist_ok=True)
                        # Redibujar el frame de t=4.0 para la miniatura
                        frame_t4 = int(4.0 * 25.0)
                        r.render(frame_t4, 4.0)
                        gl.glFinish()
                        thumb = _leer_rgb()
                        thumb = thumb.transpose(Image.FLIP_TOP_BOTTOM).resize((320, 180), Image.BILINEAR)
                        thumb.save(thumbs_dir / f"{id_}.jpg", "JPEG", quality=80)
                    except Exception as e:
                        # La miniatura es opcional; no falla el shader
                        print(f"[hijo] {id_}: error guardando miniatura: {e}", file=sys.stderr)

                _resultado(
                    id_, ok=True,
                    error=error_gl,
                    ms=round(ms, 3), ms_p95=round(ms_p95, 3),
                    media=round(media, 4) if media is not None else None,
                    std=round(std, 4) if std is not None else None,
                    movimiento=round(movimiento, 4) if movimiento is not None else None,
                    saturado=round(saturado, 4) if saturado is not None else None,
                    lento=lento,
                )

        finally:
            # Restaurar el método original
            neon_clase._cargar = _cargar_original


def main(argv=None):
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    if args.hijo:
        modo_hijo(args)
    else:
        modo_padre(args)


if __name__ == "__main__":
    main()
