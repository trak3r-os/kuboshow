"""
HTTP POST routes of the desk, separated from the handler to reuse business logic.
"""
import os
import re

import brand_assets
import camera
import catalog
import creatures_http
import launchpad
import shader_import
import user_images
import user_shaders

SHADERS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
BUILTIN_SHADER = "neon"     # neon.glsl, next to the code: the default, not in the catalog


class HttpError(Exception):
    def __init__(self, status, mensaje):
        super().__init__(mensaje)
        self.status = status
        self.mensaje = mensaje


RUTAS_POST = {}
# Posts that leave the picture alone: they do not stop the walk that gets the show ready (prepare.py).
WALK_GOES_ON = {"prepare", "preview", "input_", "banner", "hub", "midi_clock", "link", "timecode", "amiga", "camera_command",
                "av_output", "exports_submit", "pads_route", "triggers", "launchpad_config", "import_shader",
                "image_delete", "brand_delete", "touch"}


def ruta_post(ruta):
    def decorador(funcion):
        RUTAS_POST[ruta] = funcion
        return funcion
    return decorador


def ejecutar(funcion, server, payload):
    store = getattr(server, "store", None)
    if getattr(store, "walk", None) is not None and funcion.__name__ not in WALK_GOES_ON:
        store.walk_stop("Somebody used the desk.")      # what a person does stops the walk and wins
    try:
        resultado = funcion(server, payload)
    except HttpError as e:
        return e.status, {"error": e.mensaje}
    except ValueError as e:
        return 400, {"error": str(e)}
    except Exception:
        return 500, {"error": "internal error"}
    tank = getattr(store, "creatures", None)
    if tank is not None and creatures_http.launches(funcion.__name__, payload):
        tank.launched()                                 # launching something always wins over the creatures' world
    return 200, resultado


@ruta_post("/api/update")
def update(server, payload):
    server.store.update(payload)
    return server.store.state()


@ruta_post("/api/touch")
def touch(server, payload):
    return server.store.touch.message(payload)          # about 20 a second from each phone: never the state


@ruta_post("/api/morph")
def morph(server, payload):
    return server.store.morph(payload)


@ruta_post("/api/layers")
def layers(server, payload):
    return server.store.layers(payload)


@ruta_post("/api/transport")
def transport(server, payload):
    server.store.transport(payload)
    return server.store.state()


@ruta_post("/api/configure")
def configure(server, payload):
    server.store.configure(payload)
    return server.store.state()


@ruta_post("/api/project")
def project(server, payload):
    server.store.project(payload)
    return server.store.state()


@ruta_post("/api/output")
def output(server, payload):
    server.store.output(payload)
    return server.store.state()


@ruta_post("/api/zone-cue")
def zone_cue(server, payload):
    return server.store.zone_cue(payload)


MAX_BATCH = 64


@ruta_post("/api/input")
def input_(server, payload):
    """One event {"source","value"}, or a batch {"events": [event, ...]} (one request, one rate-limit hit)."""
    if not (isinstance(payload, dict) and "events" in payload):
        return server.store.input(payload)
    events = payload["events"]
    if not isinstance(events, list) or not 0 < len(events) <= MAX_BATCH:
        raise ValueError("events must be a list of 1..%d events" % MAX_BATCH)
    applied = 0
    for event in events:
        try:
            server.store.input(event)
            applied += 1
        except ValueError:
            pass  # a bad event never blocks the rest of the batch
    if not applied:
        raise ValueError("no valid events")
    return {"ok": True, "applied": applied, "rejected": len(events) - applied}


@ruta_post("/api/overlay")
def overlay(server, payload):
    return server.store.overlay(payload)


@ruta_post("/api/history")
def history(server, payload):
    return server.store.history(payload)


@ruta_post("/api/recovery")
def recovery(server, payload):
    if server.store.recovery is None:
        raise HttpError(503, "This desk runs without autosave.")
    return server.store.recovery.command(payload)


@ruta_post("/api/quality")
def quality(server, payload):
    return server.store.quality(payload)


@ruta_post("/api/record")
def record(server, payload):
    return server.store.record(payload)


@ruta_post("/api/tempo")
def tempo(server, payload):
    return server.store.tempo(payload)


@ruta_post("/api/performance")
def musical(server, payload):
    return server.store.musical(payload)


@ruta_post("/api/midi-clock")
def midi_clock(server, payload):
    return server.store.midi_clock(payload)


@ruta_post("/api/link")
def link(server, payload):
    return server.store.link(payload)


@ruta_post("/api/timecode")
def timecode(server, payload):
    return server.store.timecode(payload)


@ruta_post("/api/scene")
def scene(server, payload):
    return server.store.scene(payload)


@ruta_post("/api/prepare")
def prepare(server, payload):
    """{"action": "start" | "stop" | "dismiss"}: the walk that gets the show ready."""
    mgr = getattr(server, "hubctl", None)
    return server.store.prepare_command(payload, getattr(mgr, "config", None))


@ruta_post("/api/play")
def play(server, payload):
    return server.store.play(payload)


@ruta_post("/api/demo")
def demo(server, payload):
    return server.store.demo(payload.get("name"))


@ruta_post("/api/demo-stage")
def demo_stage(server, payload):
    name = payload.get("name")
    return server.store.stage_demo(name)


@ruta_post("/api/audio-preset")
def audio_preset(server, payload):
    return server.store.audio_preset(payload.get("id"))


@ruta_post("/api/venue")
def venue(server, payload):
    return server.store.venue(payload)


@ruta_post("/api/facade")
def facade(server, payload):
    return server.store.facade(payload)


@ruta_post("/api/escaletas")
def escaletas(server, payload):
    return server.store.import_video_project(payload.get("id"))


@ruta_post("/api/triggers")
def triggers(server, payload):
    if "rules" not in payload:
        raise HttpError(400, "missing rules")
    return server.store.set_triggers(payload["rules"])


@ruta_post("/api/launchpad")
def launchpad_config(server, payload):
    if "config" not in payload:
        raise HttpError(400, "missing config")
    return server.store.set_launchpad(payload["config"])


ruta_post("/api/pads")(launchpad.pads_route)


@ruta_post("/api/amiga")
def amiga(server, payload):
    """The connection and live control of the Amiga; {"action": "show"} edits what the open show asks of it."""
    if isinstance(payload, dict) and payload.get("action") == "show":
        return server.store.set_amiga(payload.get("config"))
    link = getattr(server.store, "amiga", None)
    if link is None:
        raise HttpError(503, "The Amiga link is not available on this desk.")
    return link.command(payload)


@ruta_post("/api/camera")
def camera_command(server, payload):
    """Which camera is used and what cuts people out of it (camera.py lists the actions). Never part of a show."""
    return camera.current().command(payload)


@ruta_post("/api/creatures")
def creatures(server, payload):
    """The operator's "Drawings" card (creatures.py lists the actions)."""
    tank = getattr(server.store, "creatures", None)
    if tank is None:
        raise HttpError(503, "Drawings are not available on this desk.")
    summary = tank.command(payload)
    game = getattr(server.store, "game", None)
    if game is not None and payload.get("action") == "start":
        game.stop("The creatures were put on the wall")
    return summary


@ruta_post("/api/banner")
def banner(server, payload):
    visible = payload.get("visible")
    if type(visible) is not bool:
        raise HttpError(400, "visible must be a boolean")
    try:
        return {"banner": server.store.set_banner(visible)}
    except ValueError as error:
        raise HttpError(409, str(error))


@ruta_post("/api/preview")
def preview(server, payload):
    enabled = payload.get("enabled")
    if type(enabled) is not bool:
        raise HttpError(400, "enabled must be a boolean")
    server.store.preview.set_enabled(enabled)
    return server.store.state()


@ruta_post("/api/av-output")
def av_output(server, payload):
    output = getattr(server.store, "av_output", None)
    if output is None:
        raise HttpError(503, "A/V output is unavailable.")
    action = payload.get("action")
    if action == "start":
        return output.start(payload, audio_enabled=server.hubctl.config["audio"]["enabled"])
    if action == "stop":
        return output.stop()
    raise ValueError("Choose start or stop.")


@ruta_post("/api/exports")
def exports_submit(server, payload):
    exports = getattr(server.store, "exports", None)
    if exports is None:
        raise HttpError(503, "Export service is unavailable.")
    if isinstance(payload, dict) and payload.get("mode") in ("show", "loop"):
        doc = server.store.state()["show"]
        media = getattr(server.store, "media", None)
        return exports.submit_show(payload, doc, media)
    return exports.submit(payload)


@ruta_post("/api/hub")
def hub(server, payload):
    mgr = getattr(server, "hubctl", None)
    if mgr is None:
        raise HttpError(503, "device management not available")
    if "config" in payload:
        return mgr.set_config(payload["config"])
    action = payload.get("action")
    if action == "start":
        mgr.start()
    elif action == "stop":
        mgr.stop()
    elif action == "restart":
        mgr.restart()
    else:
        raise HttpError(400, "unknown action (start|stop|restart) or missing config")
    return mgr.status()


@ruta_post("/api/shader")
def shader(server, payload):
    if "id" not in payload:
        raise HttpError(400, "missing id")
    shader_id = payload["id"]
    if not isinstance(shader_id, str) or not re.fullmatch(r"[a-z0-9_]+", shader_id):
        raise ValueError("id must be a string of lowercase letters, digits, and underscores")
    if shader_id != BUILTIN_SHADER:
        entry = catalog.find_entry(SHADERS_DIR, shader_id)
        if entry is None:
            raise HttpError(404, f"shader «{shader_id}» is not in the catalog")
        if not catalog.runnable(entry):
            raise ValueError(f"shader «{shader_id}» is not executable")
    server.store.set_shader(shader_id)
    return server.store.state()


@ruta_post("/api/shader/import")
def import_shader(server, payload):
    """{"code", "title", "author"?, "license"?, "overwrite"?}: converts, compiles on the renderer and saves."""
    if set(payload) - {"code", "title", "author", "license", "overwrite"}:
        raise ValueError("unknown field (code, title, author, license, overwrite)")
    overwrite = payload.get("overwrite", False)
    if type(overwrite) is not bool:
        raise ValueError("overwrite must be a boolean")
    if catalog.user_dir() is None:
        raise HttpError(503, "This desk has no directory for imported shaders.")
    converted = shader_import.convert(payload.get("code"), payload.get("title"),
                                      payload.get("author", ""), payload.get("license", ""))
    conflict = HttpError(409, f"An imported shader called «{converted.id}» already exists.")
    if not overwrite and user_shaders.exists(converted.id):
        raise conflict
    compiler = getattr(server.store, "shader_compiler", None)
    result = None if compiler is None else compiler.check(converted.source)
    if result is not None and not result[0]:
        raise HttpError(400, "The shader does not compile.\n"
                        + shader_import.explain_log(result[1], converted.lines))
    try:
        user_shaders.save(converted.id, converted.source, overwrite)
    except FileExistsError:
        raise conflict
    except OSError:
        raise HttpError(500, "Could not save the shader.")
    if result is not None:
        message = "Saved and compiled."
    elif compiler is None:
        message = "Saved, but not compiled: this desk runs without a renderer (--headless)."
    else:
        message = "Saved, but not compiled: the renderer did not answer in time."
    return {"id": converted.id, "title": converted.title, "format": converted.format,
            "compiled": result is not None, "message": message, "notes": converted.notes}


@ruta_post("/api/shader/delete")
def delete_shader(server, payload):
    if catalog.user_dir() is None or not user_shaders.delete(payload.get("id")):
        raise HttpError(404, "There is no imported shader with that id.")
    return {"deleted": payload["id"]}


@ruta_post("/api/brand/zones")
def brand_zones(server, payload):
    try:
        return brand_assets.add_zones(server, payload)
    except brand_assets.Unavailable as error:
        raise HttpError(503, str(error))


@ruta_post("/api/brand/delete")
def brand_delete(server, payload):
    try:
        found = brand_assets.delete(payload.get("id"))
    except brand_assets.Unavailable as error:
        raise HttpError(503, str(error))
    if not found:
        raise HttpError(404, "There is no uploaded logo or font with that id.")
    return {"deleted": payload["id"]}


@ruta_post("/api/images/delete")
def image_delete(server, payload):
    try:
        found = user_images.delete(payload.get("id"))
    except user_images.Unavailable as error:
        raise HttpError(503, str(error))
    if not found:
        raise HttpError(404, "There is no uploaded picture with that id.")
    return {"deleted": payload["id"]}
