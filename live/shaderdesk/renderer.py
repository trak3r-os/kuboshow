import os
import signal
import threading
import traceback
from contextlib import contextmanager
from ctypes import byref
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from typing import Callable

from shaderbang import lib as sb
from shaderbang.input import Input

import camera
import camera_gl
import contour_field
import decks
import program_pool
from banner_gl import BannerPass
from decks_gl import _entero
from zone_shaders import ZoneShaders, shader_names as zone_shader_names
from output_gl import FRAGMENTO_SALIDA, FRAGMENTO_SALIDA_WARP, OutputPass  # noqa: F401 (reexportados)
from output_gl import _recorte_efectivo
from preview import _jpeg as encode_jpeg
from quality import DEFAULT_QUALITY, Governor
from rehearsal import Rehearsal
from scene_gl import SURFACE_STYLES, SceneFade

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")


@dataclass
class Projection:
    index: int
    bind: Callable[[], None] | None
    output: OutputPass
    fade: SceneFade | None = None
    hold: SceneFade | None = None          # the picture shown while the output is frozen

    def select(self):
        if self.bind is not None:
            self.bind()


class Renderer(Input):

    def __init__(self, name: str, store, shader: Path, device: Path | None = None,
                 connector: int | None = None, mode: tuple[int, int] = (1280, 720),
                 refresh: int = 60, frames: int = 0, output_index: int = 0, *, offline=False, rehearse=False):
        super().__init__(name)
        self.store = store
        self.shader = Path(shader)
        self.device = Path(device) if device is not None else None
        self.connector = connector
        self.mode = mode
        self.refresh = refresh
        self.frames = frames
        self.output_index = output_index
        self._offline = offline
        if offline:
            camera.current().disable()          # an export must not take the camera away from the wall
        self._rehearsals = {} if rehearse else None     # output index -> Rehearsal

        self._gl = None
        self._vao = None
        self._time = 0.0
        self._frame = 0
        self._width = mode[0]
        self._height = mode[1]
        self._initialized = False
        self._error = None
        self._decks = None
        self._zone_shaders = None
        self._estado_decks = None
        self._scene_active = False
        self._governor = Governor()
        self._game_meter = Governor()   # only measures: the show's governor does not see a game
        self._performance = None
        self._profile_key = None
        self._report_performance = getattr(store, "set_performance", None)
        self._preview = getattr(store, "preview", None)
        self._preview_capture = None
        self._stage_preview = getattr(store, "stage_preview", None)
        self._stage_capture = None
        self._stage_revision = None
        self._av_output = getattr(store, "av_output", None)
        self._banner = getattr(store, "banner", None)
        self._netinfo = getattr(store, "netinfo", None)
        self._compiler = getattr(store, "shader_compiler", None)
        self._banner_pass = None
        self._overlay = None            # overlay_gl.OverlayLayer, only while there is a text or logo
        self._overlay_failed = False
        self._game_pass = None          # game_gl.GamePass, only while a wall game is on
        self._creatures = None          # creatures_gl.CreatureLayer, only while the creatures are on
        self._creatures_failed = False
        self._zone_calibration_pass = None
        self._av_capture = None
        self._scene_revision = self._scene_fade_id = 0
        self._rendered = False
        self._scene_style = "crossfade"
        self._held = False
        self._output = None
        self._cover = None          # while the show is got ready: what stays on each output (prepare.py)
        self._cover_fades = []      # made once: a SceneFade keeps its program
        self._unseen = False
        self._cover_time = 0.0
        self._chart = None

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
            raise RuntimeError("The renderer needs an active OpenGL context") from exc
        if not version:
            raise RuntimeError("The renderer needs an active OpenGL context")
        if b"llvmpipe" in (GL.glGetString(GL.GL_RENDERER) or b""):    # like the version, not through GLES3: it crashes on the Pi
            self._rehearsals = None     # drawn by the processor: seconds of compiling and no smoothness to protect
        version = version.decode("utf-8", "replace") if isinstance(version, bytes) else str(version)
        if "OpenGL ES" in version:
            from OpenGL import GLES3 as gl
        else:
            gl = GL
        self._gl = program_pool.PooledGL(gl)        # programs outlive their sources: see program_pool.py
        return self._gl

    def init(self, width, height, surfaces=None, canvas_size=None):
        self._width = width
        self._height = height
        self._canvas_width, self._canvas_height = canvas_size or (width, height)
        GL = self._ensure_gl()
        self._vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(self._vao)
        self._output = OutputPass(GL, width, height, self._vao)
        if surfaces is None:
            self._projections = [Projection(self.output_index, None, self._output)]
        else:
            self._projections = [Projection(i, bind, self._output if position == 0 else
                                           OutputPass(GL, width, height, self._vao))
                                 for position, (i, bind) in enumerate(surfaces)]
        # The decks create their FBOs and their sources lazily (the first time they are seen).
        self._decks = decks.Decks(GL, self._canvas_width, self._canvas_height)
        self._initialized = True
        if self._av_output is not None:
            self._av_output.set_source(width, height, self._projections[0].index)

    def _publicar_estado(self):
        """Passes the real state of the decks (/api/state) to the Store only when it changes."""
        if self._unseen:        # a stop of the walk is not on the wall, and its camera must not fire inputs
            return
        info = self._decks.estado()
        if not self._scene_active:
            for row in info.get("decks", {}).values():
                row["renderiza"] = False
        if info == self._estado_decks:
            return
        self._estado_decks = info
        try:
            self.store.set_render_status(info)
        except AttributeError:
            pass
        motion = None
        for row in info.get("decks", {}).values():
            if row.get("renderiza"):
                f = info.get("fuentes", {}).get(row.get("activa"))
                if isinstance(f, dict) and f.get("motion") is not None:
                    motion = max(motion, float(f["motion"])) if motion is not None else float(f["motion"])
        prev = getattr(self, "_motion_prev", None)
        if prev == motion:
            return
        self._motion_prev = motion
        _, x, y = camera.current().movement
        try:
            for source, value in (('camera.motion', motion or 0.0), ('camera.x', x), ('camera.y', y)):
                self.store.input({'source': source, 'value': round(min(1.0, max(0.0, value)), 3)})
        except AttributeError:
            pass

    def render(self, frame, time):
        if not self._initialized:
            return
        if self._compiler is not None and self._compiler.pending:
            self._compiler.service(self._gl)        # an imported shader waits for its compile check
        start = perf_counter()
        watch = getattr(self.store, "frame_watch", None)
        if watch is not None:
            watch.begin(start, getattr(self._gl, "program_pool", None))
        job = None
        if self._cover is not None and self.store.walk is not None:
            job = self.store.walk_frame(start, getattr(self._gl, "program_pool", None))
        if job is None:
            if self._cover is not None:
                self._end_walk()
            self._draw_show(frame, time, start)
            if not self._offline and getattr(self.store, "walk", None) is not None:
                self._take_cover()
        else:
            self._draw_unseen(job, frame, time)

        if self._preview is not None and self._preview.enabled:
            self._projections[0].select()
            self._preview.capture(frame, self._read_preview)
        if self._av_output is not None:
            capturing = self._av_output.capture(self._read_av_frame)
            if not capturing and self._av_capture is not None:
                self._av_capture.release()
                self._av_capture = None
        if self._frame % 8 == 0 and job is None:
            self._capture_staged(frame, time)
        self._serve_camera()
        # Last, after every capture: the banner only goes to the physical output, never into
        # recordings, the preview or the feedback history.
        self._projections[0].select()
        chart = None if job is not None else self._chart
        if self._game_pass is None and (chart is None or chart["output"] != self._projections[0].index):
            self._draw_banner()
        if watch is not None:
            watch.end()

    def _draw_show(self, frame, time, start):
        snapshot = self.store.snapshot()
        if self._offline:
            snapshot["_offline"] = True
        self._add_touch(snapshot)
        chart = snapshot.get("_zone_calibration")
        if chart is None and self._zone_calibration_pass is not None:
            self._zone_calibration_pass.release()
            self._zone_calibration_pass = None
        freeze = bool(snapshot.get("freeze"))
        blackout = bool(snapshot.get("blackout"))
        showing_held = freeze and self._held and not blackout
        game_on = getattr(getattr(self.store, "game", None), "on", False)
        if not game_on and self._game_pass is not None:
            self._game_pass.release()
            self._game_pass = None
        if not showing_held and not game_on:        # a held frame costs next to nothing: it would mislead the governor
            self._quality(snapshot, start)
        elif game_on and self._game_meter.record(start) and self._performance is not None:
            self._report_performance({**self._performance, **self._game_meter.stats})
        last = getattr(self, "_last_seconds", time)
        self._time += float(snapshot.get("speed", 0.0)) * (time - last)
        self._last_seconds = time
        self._frame = int(frame)

        game = getattr(self.store, "game", None)
        picture = game.picture() if game is not None and game.on and chart is None and not self._offline else None
        tank = getattr(self.store, "creatures", None)
        if picture is not None:
            self._draw_game(game, picture, snapshot, time)
        elif showing_held:
            self._draw_held()
        elif self._creatures is not None and tank is not None and self._creatures.covers(snapshot, tank):
            self._draw_covered(snapshot)        # a world hides it all: the scene underneath need not be drawn
        else:
            self._draw_scene(snapshot, time, thawed=self._held and not freeze)
            if freeze and not self._held and not blackout:
                self._hold()
        if not freeze and self._held:
            self._drop_hold()
        if self._creatures is not None or tank is not None and tank.on:
            self._draw_creatures(snapshot, tank, time)     # under the text and logo
        # Over everything, also over a frozen picture, and before the captures: the monitor and recordings show it.
        if snapshot.get("_overlay") or self._overlay is not None:
            self._draw_overlay(snapshot, time)
        self._rendered = True
        self._chart = chart

    def _add_touch(self, snapshot):
        """The fingers on the phones (touch.py), once per frame; nothing while nobody has ever touched."""
        board = getattr(self.store, "touch", None)
        fingers = board.frame() if board is not None else None
        if fingers is None:
            return
        outputs = snapshot.get("outputs") or ()
        if outputs:
            index = self._projections[0].index
            out = outputs[index if 0 <= index < len(outputs) else 0]
            if not out.get("zones"):        # zones are placed on the output picture itself
                fingers = fingers.through(_recorte_efectivo(out["crop"], snapshot), _region(outputs, index))
        snapshot["_touch"] = fingers

    def _draw_game(self, game, picture, snapshot, time):
        """A wall game takes the first output. The show is left as it is, so stopping brings it straight back."""
        try:
            if len(self._projections) > 1:
                self._draw_scene(snapshot, time, thawed=False)
            if self._game_pass is None:
                from game_gl import GamePass
                self._game_pass = GamePass(self._gl, self._width, self._height, self._vao)
            self._projections[0].select()
            self._game_pass.draw(picture, time)
        except Exception:       # a game must never take the picture down
            traceback.print_exc()
            game.stop("The game could not be drawn")

    # --- the walk that gets the show ready (prepare.py) ---
    def _take_cover(self):
        """Keeps what has just been drawn: it stays on the outputs while the stops are drawn under it."""
        if not self._cover_fades:
            self._cover_fades = [SceneFade(self._gl, self._width, self._height, self._vao) for _ in self._projections]
        for projection, fade in zip(self._projections, self._cover_fades):
            projection.select()
            fade.freeze(lambda: None)
        self._cover = self._cover_fades
        self._cover_time = self._time

    def _draw_unseen(self, job, frame, time):
        """A stop of the walk goes through the same framebuffer as the show, so that it builds the same programs,
        and is covered before the frame is shown."""
        snapshot = job["snapshot"]
        board = getattr(self.store, "touch", None)
        if board is not None and (untouched := board.quiet()) is not None:
            snapshot["_touch"] = untouched      # scene pictures are taken without fingers on them
        depth = self._governor.profile.text_depth
        if depth != 1 and "depth" in snapshot:
            snapshot["depth"] = max(.02, snapshot["depth"] * depth)
        self._time += float(snapshot.get("speed", 0.0)) * (time - getattr(self, "_last_seconds", time))
        self._last_seconds = time
        self._frame = int(frame)
        errors, jpeg = [], None
        self._unseen = True
        try:
            self._draw_scene(snapshot, time, thawed=False)
            if job["final"]:
                errors = self._walk_errors()
            if job["picture"]:
                self._projections[0].select()
                jpeg = encode_jpeg(*self._read_preview())
        except Exception as error:      # one broken stop never ends the walk, let alone the output
            traceback.print_exc()
            errors, jpeg = [str(error)], None
            self._gl.glBindFramebuffer(self._gl.GL_FRAMEBUFFER, 0)
        finally:
            self._unseen = False
        for projection, fade in zip(self._projections, self._cover):
            projection.select()
            self._gl.glViewport(0, 0, self._width, self._height)
            fade.overlay(1.0)
        self.store.walk_drawn(job, errors, jpeg)

    def _walk_errors(self):
        decks_used = [self._decks] if self._scene_active else []
        if self._zone_shaders is not None:
            decks_used += self._zone_shaders.decks()
        return list(dict.fromkeys(info["error"] for info in (d.estado() for d in decks_used) if info.get("error")))

    def _end_walk(self):
        for fade in self._cover:
            fade.release()
        self._cover = None
        for projection in self._projections:    # no trail of the last stop over the show
            post = getattr(projection.output, "_post", None)
            if post is not None:
                post.reset()
        self._decks.reset_layer_history()
        self._time = self._cover_time
        self._estado_decks = self._motion_prev = None

    def _quality(self, snapshot, start):
        governor = self._governor
        governor.configure(snapshot.get("quality", DEFAULT_QUALITY))
        updated = governor.record(start)
        profile = governor.profile
        width = max(1, round(self._canvas_width * profile.scale))
        height = max(1, round(self._canvas_height * profile.scale))
        if (width, height, profile.msaa) != (self._decks.ancho, self._decks.alto, self._decks.msaa):
            previous = self._decks
            self._decks = decks.Decks(self._gl, width, height, msaa=profile.msaa)
            previous.liberar()
        mode = governor.config["mode"]
        key = (mode, profile)
        if self._report_performance is not None and (updated or self._profile_key != key):
            self._profile_key = key
            self._performance = {
                "width": width, "height": height, "mode": mode, "msaa": profile.msaa,
                "canvasWidth": self._canvas_width, "canvasHeight": self._canvas_height,
                "projectionWidth": self._width, "projectionHeight": self._height,
                "textDepth": profile.text_depth, **(governor.stats or {"fps": None, "ms": None}),
            }
            self._report_performance(self._performance)
        if profile.text_depth != 1 and "depth" in snapshot:
            snapshot["depth"] = max(.02, snapshot["depth"] * profile.text_depth)

    def _draw_scene(self, snapshot, time, *, thawed):
        transition = snapshot.get("sceneTransition")
        revision = snapshot.get("sceneRevision", 0)
        # After a freeze the deck's own shader dissolve would start from a stale frame: cut instead.
        if revision != self._scene_revision or transition is not None or thawed:
            snapshot["_sceneCutShader"] = True
        self._scene_revision = revision

        if transition is None and self._scene_fade_id:
            for projection in self._projections:
                projection.fade.release()
            self._scene_fade_id = 0
        if transition is not None and not snapshot.get("blackout"):
            self._draw_transition(snapshot, transition, time, thawed)
        else:
            self._draw(snapshot, time)

    def _hold(self):
        """Keeps a copy of what has just been drawn on every output."""
        for projection in self._projections:
            projection.select()
            if projection.hold is None:
                projection.hold = SceneFade(self._gl, self._width, self._height, self._vao)
            projection.hold.freeze(lambda: None)
        self._held = True

    def _draw_held(self):
        for projection in self._projections:
            projection.select()
            self._gl.glViewport(0, 0, self._width, self._height)
            projection.hold.overlay(1.0)

    def _drop_hold(self):
        for projection in self._projections:
            if projection.hold is not None:
                projection.hold.release()
        self._held = False

    def _draw_transition(self, snapshot, transition, time, thawed=False):
        style = transition.get("style", "crossfade")
        if thawed:
            # What is on screen is the held picture: the transition starts from it.
            for projection in self._projections:
                projection.fade, projection.hold = projection.hold, projection.fade
        elif self._scene_fade_id != transition["id"]:
            previous = dict(transition["from"], outputs=snapshot.get("outputs"), _sceneCutShader=True,
                            _projection_time=snapshot.get("_projection_time", 0.0), _offline=self._offline,
                            _touch=snapshot.get("_touch"))
            if self._governor.profile.text_depth != 1 and "depth" in previous:
                previous["depth"] = max(.02, previous["depth"] * self._governor.profile.text_depth)
            interrupted = transition.get("interrupted")
            # A launch during a transition starts from the mix that was on screen.
            on_screen = ((self._scene_style, interrupted[1])
                         if interrupted and interrupted[0] == self._scene_fade_id else None)
            self._draw(previous, time, freeze=True, mix=on_screen)
        self._scene_fade_id, self._scene_style = transition["id"], style
        self._draw(snapshot, time, mix=(style, transition["progress"]))

    def _draw_plan(self, snapshot, freeze):
        """Limit work to this renderer's visible outputs and their sources."""
        outputs = snapshot.get("outputs")
        if not outputs:
            return True, []
        chart = None if freeze else snapshot.get("_zone_calibration")
        visible = []
        needs_scene = False
        for projection in self._projections:
            index = projection.index
            if chart and chart["output"] == index:
                continue
            if not 0 <= index < len(outputs):
                if projection.bind is not None:
                    continue
                index = 0
            output = outputs[index]
            zones = output.get("zones")
            if not output.get("enabled", True):
                # Single-output mode still draws an unzoned scene.
                needs_scene |= projection.bind is None and not zones
                continue
            visible.append(output)
            if not zones or any(z.get("enabled", True) and z.get("mode", "scene") == "scene" for z in zones):
                needs_scene = True
        return needs_scene, visible

    def _draw(self, snapshot, time, *, freeze=False, mix=None):
        GL = self._gl
        self._projections[0].select()
        blackout = bool(snapshot.get("blackout", False))
        GL.glBindVertexArray(self._vao)

        # Decks: each draws its source in its FBO (only those that are visible according to `mix`).
        # In blackout, no source is evaluated (as before with mainImage).
        needs_scene, visible = (False, []) if blackout else self._draw_plan(snapshot, freeze)
        contours, zone_contours = contour_field.prepare(
            visible, snapshot.get("_projection_time", 0.0), self._width / self._height,
            max(snapshot.get("iBand1", 0.0), snapshot.get("iBand2", 0.0)))
        snapshot = dict(snapshot, _contours=contours)
        if not needs_scene:
            if blackout:
                self._decks.reset_layer_history()
            elif self._scene_active and not freeze and not snapshot.get("_zone_calibration"):
                self._decks.liberar()
                self._scene_active = False
                self._publicar_estado()
            resultado = decks.Resultado("A", 0, 0, 0.0, 0)
            modo = 3
        else:
            resultado = self._decks.renderizar(snapshot, self._time, time, self._frame, self._vao)
            self._scene_active = True
            if not freeze:
                self._publicar_estado()
            modo = {"A": 0, "B": 1, "AB": 2}[resultado.modo]

        names = () if not visible else zone_shader_names(visible, self._width, self._height)
        if names:
            if self._zone_shaders is None:
                self._zone_shaders = ZoneShaders(self._gl)
            textures = self._zone_shaders.render(names, snapshot, self._decks.ancho, self._decks.alto,
                                                 self._decks.msaa, self._time, time, self._frame, self._vao,
                                                 zone_contours)
            snapshot = dict(snapshot, _zone_textures=textures)
        elif self._zone_shaders is not None:
            self._zone_shaders.release()
            self._zone_shaders = None

        for projection in self._projections:
            projection.select()
            self._draw_projection(projection, snapshot, resultado, modo, freeze, mix)

    def _draw_projection(self, projection, snapshot, resultado, modo, freeze, mix):
        """mix = (style, progress) draws the projection's still over the scene."""
        outputs = snapshot.get("outputs", ())
        if projection.bind is not None and (projection.index >= len(outputs)
                                            or not outputs[projection.index]["enabled"]):
            snapshot = dict(snapshot, blackout=True)
            mix = None
        output = projection.output
        if not freeze:
            chart = snapshot.get("_zone_calibration")
            if chart and chart["output"] == projection.index and not snapshot.get("blackout"):
                if self._zone_calibration_pass is None:
                    from zone_calibration_gl import ZoneCalibrationPass
                    self._zone_calibration_pass = ZoneCalibrationPass(self._gl, self._width, self._height, self._vao)
                crop = _recorte_efectivo(outputs[projection.index]["crop"], snapshot)
                self._zone_calibration_pass.draw(chart["points"], crop, chart["zone"] == "markers")
                output.finish(dict(snapshot, blackout=True))
                return
            if mix is not None and mix[0] in SURFACE_STYLES and not projection.fade.has_surface:
                projection.fade.surface(lambda: output.draw(
                    _surface_snapshot(snapshot), resultado, modo, self._frame, projection.index))
            if self._rehearsals is not None:
                self._rehearsals.setdefault(projection.index, Rehearsal()).run(
                    output, snapshot, self._frame,
                    lambda picture: output.draw(picture, resultado, modo, self._frame, projection.index))
            output.draw(snapshot, resultado, modo, self._frame, projection.index)
            if mix is not None:
                projection.fade.transition(*mix, _region(outputs, projection.index))
            output.finish(snapshot)
            return

        if projection.fade is None:
            projection.fade = SceneFade(self._gl, self._width, self._height, self._vao)

        def draw_previous():
            output.draw(snapshot, resultado, modo, self._frame, projection.index)
            if mix is not None:
                projection.fade.transition(*mix, _region(outputs, projection.index))

        projection.fade.freeze(draw_previous)

    def _draw_overlay(self, snapshot, time):
        if self._overlay_failed:
            return
        try:
            if self._overlay is None:
                from overlay_gl import OverlayLayer
                # What the desk starts with is simply there; what is shown later fades in.
                self._overlay = OverlayLayer(self._gl, self._width, self._height, instant=not self._rendered,
                                             offline=self._offline)
            chart = snapshot.get("_zone_calibration")
            self._overlay.draw(snapshot, self._projections, chart["output"] if chart else None, time)
            boxes = self._overlay.changed_boxes()
            report = getattr(self.store, "set_overlay_boxes", None)
            if boxes is not None and report is not None:
                report(boxes)
            if not snapshot.get("_overlay") and self._overlay.idle:
                self._overlay.release()
                self._overlay = None
        except Exception as error:  # words over the picture must never take the picture down
            print("text and logo disabled: %s: %s" % (type(error).__name__, error), flush=True)
            self._overlay_failed = True

    def _draw_covered(self, snapshot):
        GL = self._gl
        for projection in self._projections:
            projection.select()
            GL.glViewport(0, 0, self._width, self._height)
            GL.glClearColor(0.0, 0.0, 0.0, 1.0)
            GL.glClear(GL.GL_COLOR_BUFFER_BIT)
            projection.output.finish(dict(snapshot, blackout=True))     # no trails of it when the scene is back

    def _draw_creatures(self, snapshot, tank, time):
        if self._creatures_failed:
            return
        try:
            if self._creatures is None:
                from creatures_gl import CreatureLayer
                self._creatures = CreatureLayer(self._gl, self._width, self._height)
            chart = snapshot.get("_zone_calibration")
            address = self._netinfo.qr_url() if self._netinfo is not None else None
            if not self._creatures.draw(snapshot, self._projections, tank, address and address + "/draw",
                                        chart["output"] if chart else None, time,
                                        (self._decks.ancho, self._decks.alto), self._vao,
                                        instant=self._offline):
                self._creatures.release()
                self._creatures = None
        except Exception as error:  # guests' creatures must never take the picture down
            traceback.print_exc()
            print("creatures disabled: %s: %s" % (type(error).__name__, error), flush=True)
            self._creatures, self._creatures_failed = None, True
            self._gl.glBindFramebuffer(self._gl.GL_FRAMEBUFFER, 0)

    def _draw_banner(self):
        if self._banner is None or self._netinfo is None or not self._banner.visible():
            return
        if self._banner_pass is None:
            self._banner_pass = BannerPass(self._gl, self._width, self._height, self._vao)
        try:
            self._banner_pass.draw(self._netinfo.lines(), self._netinfo.qr_url())
        except Exception as error:  # the banner is a convenience: never take the output down
            print("banner disabled: %s" % error, flush=True)
            self._banner = None

    def _capture_staged(self, frame, time):
        if self._stage_preview is None:
            return
        staged = self.store.staged_snapshot()
        if staged is None:
            if self._stage_revision is not None:
                self._stage_preview.clear()
                if self._stage_capture is not None:
                    self._stage_capture.release()
                    self._stage_capture = None
                self._stage_revision = None
            return
        revision, snapshot = staged
        if revision != self._stage_revision:
            if self._stage_capture is not None:
                self._stage_capture.release()
                self._stage_capture = None
            self._stage_revision = revision
        if self._stage_capture is None:
            from stage_preview_gl import StagePreviewGL
            self._stage_capture = StagePreviewGL(self._gl, self._canvas_width, self._canvas_height)
        self._stage_preview.capture(revision, frame, lambda: self._stage_capture.read(snapshot, time))

    def _serve_camera(self):
        """The Camera page shows the camera also while no picture on the wall uses it."""
        if self._offline or not camera.current().views():
            return
        gl = self._gl
        framebuffer = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        gl.glBindVertexArray(self._vao)
        gl.glDisable(gl.GL_BLEND)
        if camera_gl.stage(gl).serve(lambda: gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)):
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, framebuffer)
            gl.glViewport(0, 0, self._width, self._height)

    def _read_preview(self):
        if self._preview_capture is None:
            from preview_gl import PreviewCapture
            self._preview_capture = PreviewCapture(self._gl)
        return self._preview_capture.read(self._width, self._height)

    def _read_av_frame(self, size):
        if self._av_capture is None:
            from preview_gl import PreviewCapture
            self._av_capture = PreviewCapture(self._gl)
        self._projections[0].select()
        _, _, pixels = self._av_capture.read(self._width, self._height, size)
        return pixels


def _region(outputs, index):
    """Canvas area of an output, chosen as OutputPass.draw chooses the output."""
    if not outputs:
        return (0.0, 0.0, 1.0, 1.0)
    region = outputs[index if 0 <= index < len(outputs) else 0]["region"]
    return tuple(float(region[key]) for key in "xywh")


def _surface_snapshot(snapshot):
    """The same outputs, lit flat white: geometry, zones, masks and blend without a picture."""
    outputs = []
    for output in snapshot.get("outputs") or ():
        flat = dict(output, calibrationPattern="white", testPattern=False)
        if flat.get("zones"):
            # A frame has its own brightness: a zone at level 0 keeps it lit.
            flat["zones"] = [zone if zone.get("level", 1) > 0 else
                             dict(zone, _dark=True) if "frame" in zone else dict(zone, enabled=False)
                             for zone in flat["zones"]]
        outputs.append(flat)
    return dict(snapshot, outputs=outputs)


@contextmanager
def _entrada_drm():
    if os.isatty(0):
        yield
        return

    # Shaderbang stops if select() marks stdin as readable, including /dev/null.
    original = os.dup(0)
    reader, writer = os.pipe()
    try:
        os.dup2(reader, 0)
        yield
    finally:
        os.dup2(original, 0)
        for fd in (original, reader, writer):
            os.close(fd)


def run(store, args):
    with _entrada_drm():
        _run_drm(store, args)


def _run_drm(store, args):
    from shaderbang import options

    observer = Renderer(
        "shaderbang",
        store,
        Path(args.shader),
        refresh=args.refresh or 60,
        output_index=getattr(args, "output", 0),
        rehearse=True,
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
            "shaderbang init failed: could not open DRM/KMS output. Check that there is a monitor "
            "or projector connected by HDMI (with correct --connector/--mode), that the user is in the "
            "video and render groups and no other process uses the screen. Without a screen, use --mesa (the rig does this by itself).")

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
