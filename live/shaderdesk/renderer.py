import os
import signal
import threading
from ctypes import byref
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from shaderbang import lib as sb
from shaderbang.input import Input

import decks
from output_gl import FRAGMENTO_SALIDA, FRAGMENTO_SALIDA_WARP, OutputPass  # noqa: F401 (reexportados)
from quality import DEFAULT_QUALITY, Governor

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")

class Renderer(Input):

    def __init__(self, name: str, store, shader: Path, device: Path | None = None,
                 connector: int | None = None, mode: tuple[int, int] = (1280, 720),
                 refresh: int = 60, frames: int = 0, output_index: int = 0):
        super().__init__(name)
        self.store = store
        self.shader = Path(shader)
        self.device = Path(device) if device is not None else None
        self.connector = connector
        self.mode = mode
        self.refresh = refresh
        self.frames = frames
        self.output_index = output_index

        self._gl = None
        self._vao = None
        self._time = 0.0
        self._frame = 0
        self._width = mode[0]
        self._height = mode[1]
        self._initialized = False
        self._error = None
        self._decks = None
        self._estado_decks = None
        self._governor = Governor()
        self._profile_key = None
        self._report_performance = getattr(store, "set_performance", None)
        self._preview = getattr(store, "preview", None)
        self._preview_capture = None
        self._scene_revision = self._scene_fade_id = 0
        self._scene_fade = None
        self._output = None

    def _ensure_gl(self):
        if self._gl is not None:
            return self._gl
        os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
        import OpenGL
        OpenGL.ERROR_CHECKING = True
        from OpenGL import GL
        try:
            version = GL.glGetString(GL.GL_VERSION)
        except Exception as exc:
            raise RuntimeError("El renderizador necesita un contexto OpenGL activo") from exc
        if not version:
            raise RuntimeError("El renderizador necesita un contexto OpenGL activo")
        version = version.decode("utf-8", "replace") if isinstance(version, bytes) else str(version)
        if "OpenGL ES" in version:
            from OpenGL import GLES3 as gl
        else:
            gl = GL
        self._gl = gl
        return gl

    def init(self, width, height):
        self._width = width
        self._height = height
        GL = self._ensure_gl()
        self._vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(self._vao)
        self._output = OutputPass(GL, width, height, self._vao)
        # Los decks crean sus FBO y sus fuentes de forma perezosa (la primera vez que se ven).
        self._decks = decks.Decks(GL, width, height)
        self._initialized = True

    def _publicar_estado(self):
        """Pasa al Store el estado real de los decks (/api/state) solo cuando cambia."""
        info = self._decks.estado()
        if info == self._estado_decks:
            return
        self._estado_decks = info
        try:
            self.store.set_render_status(info)
        except AttributeError:
            pass        # un Store sin ese metodo (pruebas, herramientas) no impide dibujar

    def render(self, frame, time):
        if not self._initialized:
            return
        start = perf_counter()
        snapshot = self.store.snapshot()
        self._quality(snapshot, start)
        last = getattr(self, "_last_seconds", time)
        self._time += float(snapshot.get("speed", 0.0)) * (time - last)
        self._last_seconds = time
        self._frame = int(frame)

        transition = snapshot.get("sceneTransition")
        revision = snapshot.get("sceneRevision", 0)
        if revision != self._scene_revision or transition is not None:
            snapshot["_sceneCutShader"] = True
        self._scene_revision = revision

        if transition is None and self._scene_fade_id:
            self._scene_fade.release()
            self._scene_fade_id = 0
        if transition is not None and not snapshot.get("blackout"):
            self._draw_transition(snapshot, transition, time)
        else:
            self._draw(snapshot, time)

        self._output.finish(snapshot)
        if self._preview is not None and self._preview.enabled:
            self._preview.capture(frame, self._read_preview)

    def _quality(self, snapshot, start):
        governor = self._governor
        governor.configure(snapshot.get("quality", DEFAULT_QUALITY))
        updated = governor.record(start)
        profile = governor.profile
        width = max(1, round(self._width * profile.scale))
        height = max(1, round(self._height * profile.scale))
        if (width, height, profile.msaa) != (self._decks.ancho, self._decks.alto, self._decks.msaa):
            previous = self._decks
            self._decks = decks.Decks(self._gl, width, height, msaa=profile.msaa)
            previous.liberar()
        mode = governor.config["mode"]
        key = (mode, profile)
        if self._report_performance is not None and (updated or self._profile_key != key):
            self._profile_key = key
            self._report_performance({
                "width": width, "height": height, "mode": mode, "msaa": profile.msaa,
                "textDepth": profile.text_depth, **(governor.stats or {"fps": None, "ms": None}),
            })
        if profile.text_depth != 1 and "depth" in snapshot:
            snapshot["depth"] = max(.02, snapshot["depth"] * profile.text_depth)

    def _draw_transition(self, snapshot, transition, time):
        if self._scene_fade is None:
            from scene_gl import SceneFade
            self._scene_fade = SceneFade(self._gl, self._width, self._height, self._vao)
        fade = self._scene_fade
        if self._scene_fade_id != transition["id"]:
            previous = dict(transition["from"], outputs=snapshot.get("outputs"), _sceneCutShader=True)
            if self._governor.profile.text_depth != 1 and "depth" in previous:
                previous["depth"] = max(.02, previous["depth"] * self._governor.profile.text_depth)
            def draw_previous():
                self._draw(previous, time, publish=False)
                interrupted = transition.get("interrupted")
                if interrupted and interrupted[0] == self._scene_fade_id:
                    fade.overlay(1.0 - interrupted[1])

            fade.freeze(draw_previous)
            self._scene_fade_id = transition["id"]
        self._draw(snapshot, time)
        fade.overlay(1.0 - transition["progress"])

    def _draw(self, snapshot, time, publish=True):
        GL = self._gl
        blackout = bool(snapshot.get("blackout", False))
        GL.glBindVertexArray(self._vao)

        # Decks: cada uno dibuja su fuente en su FBO (solo los que se ven segun `mix`).
        # En blackout no se evalua ninguna fuente (como antes con mainImage).
        if blackout:
            resultado = decks.Resultado("A", 0, 0, 0.0, 0)
            modo = 3
        else:
            resultado = self._decks.renderizar(snapshot, self._time, time, self._frame, self._vao)
            if publish:
                self._publicar_estado()
            modo = {"A": 0, "B": 1, "AB": 2}[resultado.modo]

        self._output.draw(snapshot, resultado, modo, self._frame, self.output_index)

    def _read_preview(self):
        if self._preview_capture is None:
            from preview_gl import PreviewCapture
            self._preview_capture = PreviewCapture(self._gl)
        return self._preview_capture.read(self._width, self._height)


def run(store, args):
    from shaderbang import options

    observer = Renderer(
        "shaderbang",
        store,
        Path(args.shader),
        refresh=args.refresh or 60,
        output_index=getattr(args, "output", 0),
    )

    opt = options(
        SimpleNamespace(
            device=Path(args.device) if args.device else None,
            mode=args.mode,
            connector=args.connector,
            refresh=args.refresh,
            frames=args.frames,
            async_page_flip=False,
            atomic_drm_mode=False,
        )
    )

    if sb.init(byref(opt)) != 0:
        raise RuntimeError(
            "shaderbang init failed: no se pudo abrir la salida DRM/KMS. Comprueba que hay un monitor "
            "o proyector conectado por HDMI (y --connector/--mode correctos), que el usuario esta en los "
            "grupos video y render y que ningun otro proceso usa la pantalla. Sin pantalla usa --mesa.")

    if sb.run() != 0:
        raise RuntimeError("shaderbang run failed")

    thread = threading.Thread(target=sb.join, daemon=True)
    thread.start()

    def _handle_term(signum, frame):
        sb.stop()
        thread.join()

    signal.signal(signal.SIGTERM, _handle_term)

    try:
        while thread.is_alive():
            thread.join(0.2)
    except KeyboardInterrupt:
        sb.stop()
        thread.join()
    except Exception:
        sb.stop()
        thread.join()
        raise
