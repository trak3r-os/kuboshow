"""Measures a batch of .glsl shaders in Shadertoy style: compilation, cost per frame and visual quality.

It is executed from the live/shaderdesk directory with the venv python.
Parent mode (default): distributes the ids in chunks and launches child processes with subprocess.
Child mode (--hijo): opens a GL context with mesa.pbuffer and measures each shader with the real Renderer.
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

warnings.filterwarnings("ignore", category=DeprecationWarning)   # Pillow: getdata() is deprecated in 2027

# the engine modules (model, decks, show...) are in the parent directory of tools/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _parse_args(argv):
    p = argparse.ArgumentParser(description="Batch shader .glsl profiler")
    p.add_argument("dir", help="Folder with <id>.glsl (Shadertoy-style body)")
    p.add_argument("--ids", default=None, help="Comma-separated list of IDs")
    p.add_argument("--w", type=int, default=640, help="Framebuffer width")
    p.add_argument("--h", type=int, default=360, help="Framebuffer height")
    p.add_argument("--n", type=int, default=30, help="Frames measured by shader")
    p.add_argument("--warm", type=int, default=5, help="Warm-up frames")
    p.add_argument("--json", default=None, help="Output JSONL file (resumable)")
    p.add_argument("--thumbs", default=None, help="Folder for JPG thumbnails")
    p.add_argument("--chunk", type=int, default=12, help="Ids per child process")
    p.add_argument("--timeout", type=float, default=90.0, help="Seconds per shader before killing the child")
    p.add_argument("--hijo", action="store_true", help="Child mode: measure directly")
    return p.parse_args(argv)


def _cargar_ids(dir_path, ids_arg):
    """Returns the ordered list of ids to measure."""
    dir_path = Path(dir_path)
    if not dir_path.is_dir():
        raise SystemExit(f"The folder {dir_path} does not exist or is not a directory")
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
    """Reads the ids already present in the output JSONL (to resume)."""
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
    """Add a JSON line to the file (creating it if necessary) and leave it on disk."""
    if not json_path:
        return
    p = Path(json_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(resultado, ensure_ascii=False) + "\n")
        f.flush()


def _trozar(ids, tam):
    """Divides the list into chunks of at most `tam` elements."""
    return [ids[i:i + tam] for i in range(0, len(ids), tam)]


def _lanzar_hijo(dir_path, ids, args):
    """Launches a child process to measure `ids` and returns the Popen."""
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
        cmd, stdout=subprocess.PIPE, text=True, bufsize=1,   # inherited stderr: the child's errors are seen
    )


def _esperar_linea(proc, timeout):
    """Waits for a JSON line from the child with a timer. Returns (object, True) or (None, False) if it hangs."""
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
        # If the process died, it is also the end
        if proc.poll() is not None:
            # Drain what remains in the buffer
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
        # the process is still alive but has not said anything in `timeout` seconds: it is considered hung
        return None, False


def modo_padre(args):
    """Coordinates child processes, resumes, and writes results."""
    ids = _cargar_ids(args.dir, args.ids)
    if not ids:
        print("[parent] No shaders to measure", file=sys.stderr)
        return
    hechos = _ids_hechos(args.json)
    pendientes = [i for i in ids if i not in hechos]
    if not pendientes:
        print(f"[parent] All ids were already in {args.json}", file=sys.stderr)
        return

    # If a child hangs, the piece is cut; passes are repeated with what is left
    # (the hung id is already noted as failed, so each pass advances).
    while pendientes:
        _pasada(args, pendientes)
        hechos = _ids_hechos(args.json)
        quedan = [i for i in ids if i not in hechos]
        if len(quedan) >= len(pendientes):
            print(f"[parent] no progress; {len(quedan)} ids abandoned", file=sys.stderr)
            break
        pendientes = quedan

    print("[parent] Batch finished", file=sys.stderr)


def _pasada(args, pendientes):
    trozos = _trozar(pendientes, args.chunk)
    print(f"[padre] {len(pendientes)} shaders en {len(trozos)} trozos (chunk={args.chunk})", file=sys.stderr)

    for idx, trozo in enumerate(trozos, 1):
        print(f"[padre] Trozo {idx}/{len(trozos)}: {trozo}", file=sys.stderr)
        proc = _lanzar_hijo(args.dir, trozo, args)
        # Tracking of the current shader to mark it if the child dies/hangs
        en_curso = None
        try:
            while True:
                obj, ok = _esperar_linea(proc, args.timeout)
                if not ok:
                    # Hang or death without more lines
                    if en_curso is not None:
                        res = {"id": en_curso, "ok": False, "error": "hung or fallen"}
                        _escribir_jsonl(args.json, res)
                        print(f"[parent] {en_curso}: hung or fallen", file=sys.stderr)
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
                    # Line without id (warning): ignored
                    pass
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()


def modo_hijo(args):
    """Measures the shaders in a single process with GL context."""
    import model  # noqa: F401  (ensures the module is loaded if needed)
    import decks
    from show import Store
    from renderer import Renderer
    from mesa import pbuffer
    import ctypes
    from OpenGL import GL as _GL
    from OpenGL.GL import glGetError
    from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels   # raw version: GLES only reads RGBA/UNSIGNED_BYTE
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
        # Base renderer with a reference shader (neon) to initialize the context
        r = Renderer("lote", store, dir_path / "neon.glsl")
        r.init(W, H)
        gl = r._gl

        # Patch decks.Neon._load to serve the test shader text
        neon_clase = getattr(decks, "Neon", None)
        if neon_clase is None or not hasattr(neon_clase, "_cargar"):
            print(json.dumps({"id": ids[0], "ok": False, "error": "decks.Neon._cargar no disponible"}), flush=True)
            return
        _cargar_original = neon_clase._cargar

        # Global variable for the current shader text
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
            """Reads the framebuffer (RGBA, the only reading format guaranteed by GLES) and returns it as an RGB image."""
            buf = ctypes.create_string_buffer(W * H * 4)
            glReadPixels(0, 0, W, H, _GL.GL_RGBA, _GL.GL_UNSIGNED_BYTE, buf)
            return Image.frombytes("RGBA", (W, H), buf.raw).convert("RGB")

        def _leer_luma(t):
            """Draws a frame at time t and returns the L 64x36 image."""
            frame = int(t * 25.0)
            r.render(frame, t)
            gl.glFinish()
            img = _leer_rgb()
            img = img.transpose(Image.FLIP_TOP_BOTTOM).convert("L").resize((64, 36), Image.BILINEAR)
            return img

        def _stats_luma(img):
            """Mean, standard deviation, and saturated fraction of an L 64x36 image."""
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
            """Mean of |L1 - L2| between two L images of the same size."""
            d1 = list(img1.getdata())
            d2 = list(img2.getdata())
            n = len(d1)
            if n == 0:
                return 0.0
            return sum(abs(a - b) for a, b in zip(d1, d2)) / n / 255.0

        # Close patching when done
        try:
            for id_ in ids:
                print(json.dumps({"id": id_, "inicio": True}), flush=True)
                gl.glGetError()  # limpiar errores previos

                # Load shader text
                fichero = dir_path / f"{id_}.glsl"
                if not fichero.exists():
                    _resultado(id_, ok=False, error="file not found")
                    continue
                try:
                    _shader_actual["texto"] = fichero.read_text(encoding="utf-8")
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error reading file: {e}")
                    continue

                # Change to "neon" for one frame and then to the test shader
                try:
                    store.set_shader("neon")
                    r.render(0, 0.0)
                    gl.glFinish()
                    store.set_shader("prueba_lote")
                except Exception as e:
                    _resultado(id_, ok=False, error=f"error cambiando shader: {e}")
                    continue

                # 1) Two test frames to detect compilation/execution errors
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
                # the test shader lives in the "neon" source: there are its active id and its compilation error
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

                # 2) Warming up and timing measurements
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
                    _resultado(id_, ok=False, error="no measured frames")
                    continue

                ms = statistics.median(tiempos)
                # p95: sort and take the 95th percentile
                ordenados = sorted(tiempos)
                k = max(0, min(len(ordenados) - 1, int(round(0.95 * (len(ordenados) - 1)))))
                ms_p95 = ordenados[k]

                # 3) Image statistics at t=1.0 and t=4.0
                try:
                    img1 = _leer_luma(1.0)
                    img2 = _leer_luma(4.0)
                    media, std, saturado = _stats_luma(img1)
                    movimiento = _movimiento(img1, img2)
                except Exception as e:
                    print(f"[child] {id_}: error in statistics: {e!r}", file=sys.stderr)
                    media = std = saturado = movimiento = None

                # Check for GL errors after drawing
                err_gl = gl.glGetError()
                error_gl = None
                if err_gl != 0:
                    error_gl = f"GL error 0x{err_gl:04x}"

                # 4) Thumbnail (frame from t=4.0 to 320x180)
                if args.thumbs:
                    try:
                        thumbs_dir = Path(args.thumbs)
                        thumbs_dir.mkdir(parents=True, exist_ok=True)
                        # Redraw the frame at t=4.0 for the thumbnail
                        frame_t4 = int(4.0 * 25.0)
                        r.render(frame_t4, 4.0)
                        gl.glFinish()
                        thumb = _leer_rgb()
                        thumb = thumb.transpose(Image.FLIP_TOP_BOTTOM).resize((320, 180), Image.BILINEAR)
                        thumb.save(thumbs_dir / f"{id_}.jpg", "JPEG", quality=80)
                    except Exception as e:
                        # The thumbnail is optional; the shader does not fail
                        print(f"[child] {id_}: error saving thumbnail: {e}", file=sys.stderr)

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
            # Restore the original method
            neon_clase._cargar = _cargar_original


def main(argv=None):
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    if args.hijo:
        modo_hijo(args)
    else:
        modo_padre(args)


if __name__ == "__main__":
    main()
