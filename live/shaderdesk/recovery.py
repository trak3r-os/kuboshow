"""Autosave of the running session and its recovery after a crash or a power cut.

The desk keeps edits in memory until the operator saves the project. `Recovery` writes the whole session (show,
shader, scene on air, transport) to <data>/recovery/session.json a couple of seconds after it changes, and `boot`
puts it back at the next start. The project files are never touched: saving stays the operator's decision.

    session.json   the session on screen, rewritten when it changes
    offer.json     a session that was not put back by itself (see `boot`); the web UI offers it
    boot.json      how many starts in a row went down soon after restoring: a show that crashes the desk must not
                   be restored for ever
"""
import copy
import json
import os
import tempfile
import threading
import time

from history import document_edit
from layers import validate_layers
from model import checked, validate
from overlay import validate_overlay

FORMAT = 1
INTERVAL = 2.0          # s between looks at the session
PLAYING_INTERVAL = 30.0  # while it plays only the position changes: refresh it this often
STABLE = 20.0           # a desk that ran this long after restoring did not crash because of the show
MAX_ATTEMPTS = 3
MAX_BYTES = 32 * 1024 * 1024


def _dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class SessionState:
    """What the Store adds to a project so that a restart can carry on where it was. Blackout and freeze stay out,
    as in saved projects: a desk never starts dark or frozen."""

    recovery = None         # Recovery, attached by desk.py
    _saved_text = None      # the show as it was last saved or opened; None: not known to be saved
    _moved = {}             # {key: [the document's value, what a scene launch wrote over it]}; replaced, never edited

    def _show_text(self):
        return _dump(self._doc)

    def _launch_base(self, values):
        """Put the look of a launched scene into the document. Moving through a show is not an edit: remember what
        the document held, so that saving compares against that."""
        base, moved = self._doc["base"], dict(self._moved)
        for key, value in values.items():
            old = base.get(key)
            if old == value:
                continue
            before = moved[key][0] if key in moved and moved[key][1] == old else old
            moved.pop(key, None)
            if before != value:
                moved[key] = [before, value]
        base.update(values)
        self._moved = moved

    def _moved_before(self):
        """{key: value} of what only launching scenes changed in the document."""
        base = self._doc["base"]
        return {key: before for key, (before, after) in self._moved.items() if base.get(key) == after}

    def _edit_text(self):
        """The document without what launching scenes changed: what "unsaved" is judged by."""
        before, overlay = self._moved_before(), self._overlay_before()
        if not before and overlay is None:
            return self._show_text()
        doc = dict(self._doc, base={**self._doc["base"], **before})
        if overlay is not None:
            doc["overlay"] = overlay[0]
            if overlay[0] is None:
                del doc["overlay"]
        return _dump(doc)

    def _mark_saved(self):
        """The show on screen was just saved or opened: no edits to lose, nothing left to say about a restored one."""
        self._moved, self._overlay_moved = {}, None
        self._saved_text = self._show_text()
        if self.recovery is not None:
            self.recovery.dismiss()

    def session(self):
        """(JSON text of the show, everything else). One serialisation, so it is cheap to call under the lock."""
        with self._lock:
            text = self._show_text()
            scene, auto = self._scenes.state(), self._scenes.auto
            return text, {
                "name": self._doc["name"],
                "unsaved": self._edit_text() != self._saved_text,
                "moved": self._moved,
                "movedOverlay": self._overlay_moved,
                "shader": self._shader,
                "scene": scene["current"],
                "cue": scene["cue"],
                "auto": {"on": auto.on, "unit": auto.unit, "interval": auto.interval},
                "layers": copy.deepcopy(self._live_layers),
                "overrides": dict(self._overrides),
                "play": self._player.session(),
                "playing": self._playing,
                "position": round(self._current_position(), 3),
            }

    @document_edit()
    def restore_session(self, data):
        """Put a stored session back. Everything is validated before anything changes."""
        with self._lock:
            show = copy.deepcopy(data["show"])
            show.get("base", {}).pop("blackout", None)
            doc = validate(show)
            shader = data["shader"]
            if not isinstance(shader, str) or not shader:
                raise ValueError("invalid shader")
            layers = data.get("layers")
            layers = None if layers is None else validate_layers(layers, checked)
            overrides = {key: checked(key, value) for key, value in data.get("overrides", {}).items()
                         if key not in ("blackout", "freeze")}
            position = min(max(0.0, float(data.get("position", 0.0))), doc["duration"])
            moved = {key: [checked(key, before), checked(key, after)]
                     for key, (before, after) in data.get("moved", {}).items() if key in doc["base"]}
            overlay = data.get("movedOverlay")
            if overlay is not None:
                overlay = tuple(None if item is None else validate_overlay(item) for item in overlay)
                if len(overlay) != 2:
                    raise ValueError("invalid movedOverlay")
            self._open_document(doc)
            self._moved, self._overlay_moved = moved, overlay
            self._shader = shader
            self._live_layers = layers
            self._overrides = overrides
            self._player.resume(data.get("play"))
            self._scenes.resume(data.get("scene"), data.get("cue"), doc, data.get("auto"))
            self._position = position
            self._playing = data.get("playing") is True
            self._anchor = self._clock() - position
            self._saved_text = None if data.get("unsaved", True) else self._edit_text()
            return self._state()

    @document_edit()
    def open_saved(self):
        """Drop the edits on screen: open the saved project of the same name, or an empty show without one."""
        with self._lock:
            name = self._doc["name"]
            if name in self._projects():
                return self.project({"action": "load", "name": name})
            self._shader = "neon"
            self._open_document(validate({}))
            self._mark_saved()
            return self._state()


class Recovery:
    def __init__(self, folder, store, *, clock=time.monotonic, wall=time.time, log=lambda text: None):
        self._folder = str(folder)
        self._store, self._clock, self._wall, self._log = store, clock, wall, log
        self._io = threading.RLock()        # one writer at a time; never taken while holding the Store lock
        self._stop = threading.Event()
        self._thread = None
        self._started = clock()
        self._attempt = False               # boot.json exists
        self._last = self._written_at = None
        self._saved_at = self._error = None
        self._unsaved = False
        self._restored = None               # notice for the web UI: what was put back
        self._offer = None                  # notice for the web UI: what could be put back

    def _path(self, name):
        return os.path.join(self._folder, name)

    # ----- files -----
    def _write(self, name, text):
        os.makedirs(self._folder, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=self._folder, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self._path(name))
        except BaseException:
            try:
                os.unlink(temp)
            except OSError:
                pass
            raise
        folder = os.open(self._folder, os.O_RDONLY)     # the rename itself must survive the power cut too
        try:
            os.fsync(folder)
        finally:
            os.close(folder)

    def _read(self, name):
        """A stored session, or None. A file that cannot be read is set aside, never deleted."""
        path = self._path(name)
        try:
            if os.path.getsize(path) > MAX_BYTES:
                raise ValueError("too big")
            with open(path, encoding="utf-8") as stream:
                data = json.load(stream)
            if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("show"), dict):
                raise ValueError("not a session")
            return data
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as error:
            self._set_aside(name, error)
            return None

    def _set_aside(self, name, error):
        self._log("the stored session could not be used (%s); kept as %s.bad" % (error, name))
        try:
            os.replace(self._path(name), self._path(name + ".bad"))
        except OSError:
            pass

    def _remove(self, name):
        try:
            os.unlink(self._path(name))
        except OSError:
            pass

    def _attempts(self):
        try:
            with open(self._path("boot.json"), encoding="utf-8") as stream:
                count = json.load(stream)["attempts"]
            return count if type(count) is int and count >= 0 else 0
        except (OSError, ValueError, KeyError, TypeError):
            return 0

    # ----- start -----
    @staticmethod
    def _notice(data, **extra):
        return {"name": data["show"].get("name") or "Untitled", "scene": data.get("scene"),
                "savedAt": data.get("savedAt"), "unsaved": data.get("unsaved", True) is True, **extra}

    def boot(self, project=None, fallback=False):
        """Restore the last session. True if it did; otherwise the caller opens `project`, if there is one.

        `project` is the show asked for at start: a session of another show does not replace it, it is offered.
        With `fallback` it is only what to open when there is no session (the rig restarting the desk)."""
        with self._io:
            data = self._read("session.json")
            attempts = self._attempts()
            restored = False
            if data is not None:
                same = project is None or fallback or data["show"].get("name") == project
                if attempts < MAX_ATTEMPTS and same:
                    restored = self._put_back(data, attempts)
                elif attempts >= MAX_ATTEMPTS or data.get("unsaved", True):
                    self._make_offer(data, "crash" if attempts >= MAX_ATTEMPTS else "other")
            if not restored:
                self._remove("boot.json")
                if self._error is None:
                    self._remove("session.json")    # offered or not wanted: the next start must not find it
            if self._offer is None:
                offer = self._read("offer.json")
                if offer is not None:
                    self._offer = self._notice(offer, reason=offer.get("reason", "other"))
            self._started = self._clock()
            return restored

    def _put_back(self, data, attempts):
        try:
            self._write("boot.json", _dump({"attempts": attempts + 1}))
            self._attempt = True
        except OSError as error:            # a full or read-only disk must not cost the show
            self._error = _reason(error)
        try:
            self._store.restore_session(data)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            self._set_aside("session.json", error)
            return False
        notice = self._notice(data)
        if notice["unsaved"] or notice["name"] != "Untitled":
            self._restored = notice
        self._saved_at = data.get("savedAt")
        self._unsaved = notice["unsaved"]
        self._log("restored the last session: %s" % notice["name"])
        return True

    def _make_offer(self, data, reason):
        try:
            self._write("offer.json", _dump(dict(data, reason=reason)))
        except OSError as error:
            self._error = _reason(error)
            return
        self._offer = self._notice(data, reason=reason)
        self._log("the last session (%s) was not restored: %s" % (self._offer["name"], reason))

    # ----- autosave -----
    def start(self):
        self._thread = threading.Thread(target=self._run, name="autosave", daemon=True)
        self._thread.start()

    def _run(self):
        while not self._stop.wait(INTERVAL):
            try:
                self.tick()
            except Exception as error:      # the autosave must outlive any surprise in the session
                self._error = _reason(error)

    def tick(self, force=False):
        """Write the session if it changed. Returns True when it wrote."""
        if getattr(self._store, "walk", None) is not None:
            return False            # what stands still for a walk is not the session to restore
        with self._io:
            now = self._clock()
            if self._attempt and now - self._started >= STABLE:
                self._remove("boot.json")
                self._attempt = False
            text, rest = self._store.session()
            self._unsaved = rest["unsaved"]
            seen = (text, _dump(dict(rest, position=None) if rest["playing"] else rest))
            moved = rest["playing"] and (force or now - (self._written_at or 0) >= PLAYING_INTERVAL)
            if seen == self._last and not moved:
                return False
            saved_at = self._wall()
            head = _dump(dict(rest, format=FORMAT, savedAt=saved_at))
            try:
                self._write("session.json", head[:-1] + ',"show":' + text + "}")
            except OSError as error:
                if self._error is None:
                    self._log("autosave failed: %s" % error)
                self._error = _reason(error)
                return False
            self._last, self._written_at, self._saved_at, self._error = seen, now, saved_at, None
            return True

    def close(self, clean=True):
        """Last write before leaving. `clean`: the desk was asked to stop, so the show did not bring it down."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(5.0)
        self.tick(force=True)
        if clean and self._attempt:
            self._remove("boot.json")

    # ----- web UI -----
    def status(self):
        return {"savedAt": self._saved_at, "unsaved": self._unsaved, "error": self._error,
                "restored": self._restored, "offer": self._offer}

    def dismiss(self):
        self._restored = None

    def command(self, cmd):
        action = cmd.get("action") if isinstance(cmd, dict) else None
        if action == "keep":
            self.dismiss()
        elif action == "discard":
            self._store.open_saved()
            self.dismiss()
        elif action in ("restore-offer", "drop-offer"):
            with self._io:
                if self._offer is None:
                    raise ValueError("There is no stored session.")
                if action == "restore-offer":
                    data = self._read("offer.json")
                    if data is None:
                        self._offer = None
                        raise ValueError("The stored session cannot be read.")
                    try:
                        self._store.restore_session(data)
                    except (TypeError, KeyError, AttributeError) as error:
                        raise ValueError("The stored session is not valid: %s" % error)
                self._remove("offer.json")
                self._offer = None
        else:
            raise ValueError("Unknown recovery command.")
        return self._store.state()


def _reason(error):
    return (getattr(error, "strerror", None) or str(error) or type(error).__name__)[:200]
