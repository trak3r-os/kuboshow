#!/usr/bin/env python3
"""Rig: starts and *supervises* the desk (or the video player) and offers a tiny selector page on :8079.

The desk needs a projector for its DRM/KMS output. When there is none (venue not set up yet, HDMI->VGA converter
not detected, projector off at boot) the rig does not give up: it starts the desk without a screen (``--mesa``) so
the web UI is there to prepare the show, watches the HDMI connectors and moves the desk onto the projector when one
shows up. If the desk dies it is restarted with a growing delay (never in a tight loop).
"""
import argparse, collections, os, re, signal, socket, subprocess, sys, threading, time, urllib.request
from pathlib import Path

from shaderdesk.operator_access import OperatorMixin, load_access

DESK_PORT = 8090
VIDEO_PORT = 8080
DRM_DIR = "/sys/class/drm"
TICK = 2.0             # seconds between checks while everything is quiet
TICK_BUSY = 0.5        # ... while the desk is starting or waiting to be restarted
START_TIMEOUT = 25.0   # seconds a new desk may take to answer on HTTP
SCREEN_SETTLE = 4.0    # a desk on the projector counts as running only after surviving this long (DRM opens late)
QUICK_EXIT = 10.0      # a desk on the screen that dies sooner than this failed to start on the screen
STABLE = 30.0          # a desk that ran this long is healthy again: the restart backoff starts over
MAX_BACKOFF = 30.0
SCREEN_COOLDOWN = 60.0  # after a failed attempt on the screen, wait this long (doubling, max 10 min) before retrying
DEBOUNCE = 2           # ticks a projector must stay detected before the desk is moved onto it
DRM_MARK = "could not open DRM"

R_NO_SCREEN = "No projector detected."
R_DRM = "The projector output could not be opened."
R_EARLY = "The desk stopped as soon as it started on the projector."


def port_free(host, port):
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port)); return True
        except OSError:
            return False

def http_ok(url, timeout=1.0):
    if url.startswith("http://0.0.0.0"):
        url = url.replace("http://0.0.0.0", "http://127.0.0.1", 1)
    try:
        return urllib.request.urlopen(url, timeout=timeout).status == 200
    except Exception:
        return False

def wait_http(url, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        if http_ok(url):
            return True
        time.sleep(0.2)
    return False

def get_json(url, timeout=1.0):
    import json
    if url.startswith("http://0.0.0.0"):
        url = url.replace("http://0.0.0.0", "http://127.0.0.1", 1)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None

def stop_group(proc):
    if not proc or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

def reap_group(proc):
    """The leader is gone: stop whatever it left behind in its process group (hub.py and friends)."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except Exception:
        pass


# ---------- display detection ----------

def screen_state(drm_dir=DRM_DIR):
    """'connected' | 'disconnected' | 'unknown' from /sys/class/drm/card*-HDMI-A-*/status."""
    seen = []
    for path in sorted(Path(drm_dir).glob("card*-HDMI-A-*/status")):
        try:
            seen.append(path.read_text().strip())
        except OSError:
            continue
    if "connected" in seen:
        return "connected"
    if seen and all(s == "disconnected" for s in seen):
        return "disconnected"
    return "unknown"


# ---------- child process with its stderr tail ----------

class Tail:
    """Last lines of a child's stderr (kept so the reason a desk died is not lost)."""
    def __init__(self, size=40):
        self._lines = collections.deque(maxlen=size)
        self._lock = threading.Lock()
    def add(self, line):
        with self._lock:
            self._lines.append(line.rstrip())
    def lines(self):
        with self._lock:
            return list(self._lines)
    def text(self):
        return "\n".join(self.lines())

def summarize(tail_text, limit=240):
    """One short line for humans: the last non-empty line of the tail (the exception message of a traceback)."""
    for line in reversed(tail_text.splitlines()):
        line = line.strip()
        if line:
            return line if len(line) <= limit else line[:limit - 1] + "…"
    return ""

class Child:
    def __init__(self, proc, tail, thread=None):
        self.proc, self.tail, self.thread = proc, tail, thread
        self.kind = None
        self.screen = False
        self.project = None
        self.started = 0.0
        self.ready_at = None
    def finish(self):
        if self.thread is not None:
            self.thread.join(1.0)

def spawn_child(cmd):
    """Popen in its own session with stderr piped: forwarded to our stderr (journald) and kept in a Tail."""
    proc = subprocess.Popen(cmd, start_new_session=True, stderr=subprocess.PIPE)
    tail = Tail()
    def pump():
        sink = getattr(sys.stderr, "buffer", None)
        for raw in iter(proc.stderr.readline, b""):
            tail.add(raw.decode("utf-8", "replace"))
            try:
                if sink is not None:
                    sink.write(raw); sink.flush()
            except Exception:
                pass
        proc.stderr.close()
    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    return Child(proc, tail, thread)


# ---------- the supervisor ----------

class Rig:
    """Keeps one desk (or video player) running and says, in plain data, what is going on.

    Everything outside the process (starting, probing, sysfs, the desk's /api/state, the clock) is injected, so
    the decisions can be tested with fake processes and a fake clock. ``tick()`` is the whole policy.
    """
    def __init__(self, *, build_cmd, spawn=spawn_child, stop=stop_group, reap=reap_group, ready=http_ok,
                 detect=screen_state, desk_state=lambda: None, project_exists=lambda name: False,
                 port_ok=lambda kind: True, clock=time.monotonic, headless=False, log=lambda msg: None):
        self.build_cmd, self.spawn, self.stop, self.reap, self.ready = build_cmd, spawn, stop, reap, ready
        self.detect, self.desk_state, self.project_exists = detect, desk_state, project_exists
        self.port_ok, self.clock, self.headless, self.log = port_ok, clock, headless, log
        self.lock = threading.RLock()
        self.want = None            # "shader" | "video" | None (nothing asked for yet)
        self.child = None
        self.phase = "stopped"      # stopped | starting | running | waiting
        self.screen_mode = False    # whether the current / next desk goes to the projector
        self.reason = None          # why there is no projector
        self.last_error = None
        self.failures = 0           # consecutive short runs: drives the restart backoff
        self.screen_failures = 0    # failed attempts on the screen: drives the cooldown
        self.next_start = 0.0
        self.block_until = 0.0      # no automatic move to the projector before this
        self.screen = "unknown"     # last sysfs reading
        self.conn_ticks = 0
        self.switch_blocked = None  # why a detected projector has not been used yet: "unsaved" | "unknown"
        self.edit_check_at = 0.0
        self.restarts = 0
        self.closing = False
        self.last_project = None    # saved show loaded in the desk when last looked at (reloaded after a crash)
        self.project_check_at = 0.0

    # ----- commands -----
    def request(self, kind, force_screen=False):
        """Start ``kind`` now (stopping what runs). ``force_screen`` skips the "no projector detected" shortcut."""
        with self.lock:
            if self.closing:
                return
            project = self._saved_project() if kind == "shader" else None
            self.last_project = project
            self._stop_child()
            self.want = kind
            self.failures = 0
            self.last_error = None
            self.switch_blocked = None
            if kind == "shader" and not self.headless:
                self.screen = self.detect()
                self.conn_ticks = DEBOUNCE if self.screen == "connected" else 0
                screen = force_screen or self.screen != "disconnected"
                if force_screen:
                    self.screen_failures = 0
                    self.block_until = 0.0
                self._start(screen, None if screen else R_NO_SCREEN, project)
            else:
                self._start(kind == "video" and not self.headless, None, project)

    def close(self):
        with self.lock:
            self.closing = True
            self.want = None
            self._stop_child()
            self.phase = "stopped"

    def wait_settled(self, timeout=30.0):
        """Block until the desk answers, is waiting out a real backoff, or the timeout passes. Returns the phase."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            phase = self.phase
            if phase == "running" or self.want is None:
                break
            if phase == "waiting" and self.next_start - self.clock() > 1.0:
                break  # failed and will retry later; an immediate fallback start (no wait) keeps us waiting
            time.sleep(0.1)
        return self.phase

    # ----- the policy -----
    def tick(self):
        with self.lock:
            now = self.clock()
            self._watch_screen()
            if self.closing or self.want is None:
                return
            child = self.child
            if child is None:
                if now >= self.next_start:
                    self._start(self.screen_mode, self.reason, self.last_project)
                return
            code = child.proc.poll()
            if code is not None:
                self._exited(child, code, now)
            elif self.phase == "starting":
                if self.ready(self._url()) and (not child.screen or now - child.started >= SCREEN_SETTLE):
                    self.phase, child.ready_at = "running", now
                    self.log("%s is up (pid %s, %s)" % (self.want, child.proc.pid,
                                                        "projector" if child.screen else "no projector"))
                elif now - child.started > START_TIMEOUT:
                    self.log("%s did not answer in %.0f s: restarting it" % (self.want, START_TIMEOUT))
                    self.stop(child.proc)
                    self._exited(child, child.proc.poll(), now, note="The desk did not answer in time.")
            elif self.phase == "running":
                if child.ready_at is not None and now - child.ready_at >= STABLE:
                    self.failures = 0
                    if child.screen:
                        self.screen_failures = 0
                if self.want == "shader" and now >= self.project_check_at:
                    self.project_check_at = now + 30.0
                    self.last_project = self._saved_project() or self.last_project
                self._maybe_switch(now)

    def _watch_screen(self):
        self.screen = self.detect()
        self.conn_ticks = self.conn_ticks + 1 if self.screen == "connected" else 0
        if self.screen != "connected":
            self.switch_blocked = None

    def _maybe_switch(self, now):
        child = self.child
        if self.want != "shader" or self.headless or child.screen:
            return
        if self.conn_ticks < DEBOUNCE or now < self.block_until or now < self.edit_check_at:
            return
        state = self.desk_state()
        recovery = (state or {}).get("recovery")
        kept = bool(recovery) and not recovery.get("error")     # the autosave puts the edits back after a restart
        edited = bool(state and (state.get("history") or {}).get("undo")) and not kept
        if state is None or edited:
            # Without the autosave, edits live only in the desk's memory: a restart would throw them away.
            self.switch_blocked = "unsaved" if edited else "unknown"
            self.edit_check_at = now + 10.0
            return
        self.log("projector detected: moving the desk onto it")
        self.switch_blocked = None
        project = self._saved_project(state)
        self.last_project = project
        self._stop_child()
        self._start(True, None, project)

    def _exited(self, child, code, now, note=None):
        child.finish()
        self.reap(child.proc)
        tail = child.tail.text()
        if note:
            self.last_error = note
        elif code is not None and code < 0:
            self.last_error = "The desk crashed (signal %d)." % -code
        else:
            self.last_error = summarize(tail) or "The desk stopped (exit code %s)." % code
        self.child = None
        ran = now - child.started
        if child.project and ran < QUICK_EXIT and DRM_MARK not in tail:
            self.last_project = None  # a show that keeps the desk from starting is not worth reloading
        self.log("%s exited with code %s after %.1f s: %s" % (child.kind, code, ran, self.last_error))
        if child.kind == "shader" and child.screen and not self.headless:
            drm = DRM_MARK in tail
            if drm or ran < QUICK_EXIT:
                # It could not start on the projector. Keep the web UI available without one.
                self.screen_failures += 1
                self.block_until = now + min(600.0, SCREEN_COOLDOWN * 2 ** (self.screen_failures - 1))
                self.screen_mode, self.reason = False, (R_DRM if drm else R_EARLY)
                self.phase, self.next_start = "waiting", now
                self._start(False, self.reason, self.last_project)  # no delay: the web UI must come back at once
                return
            if self.detect() == "disconnected":
                self.screen_mode, self.reason = False, R_NO_SCREEN
        self.failures = 0 if ran >= STABLE else self.failures + 1
        self.next_start = now + min(MAX_BACKOFF, 2.0 ** self.failures)  # 1 s after a long run, then 2, 4, 8 ... 30
        self.phase = "waiting"

    # ----- helpers -----
    def _url(self):
        port = DESK_PORT if self.want == "shader" else VIDEO_PORT
        return "http://127.0.0.1:%d/" % port

    def _saved_project(self, state=None):
        """Name of the show loaded in the running desk, if it is a saved one (so a restart can load it again)."""
        state = state if state is not None else self.desk_state()
        name = ((state or {}).get("show") or {}).get("name")
        return name if isinstance(name, str) and self.project_exists(name) else None

    def _stop_child(self):
        child, self.child = self.child, None
        if child is not None:
            self.phase = "stopped"
            self.stop(child.proc)
            self.reap(child.proc)
            child.finish()

    def _start(self, screen, reason, project=None):
        now = self.clock()
        self.screen_mode, self.reason = screen, reason
        if not self.port_ok(self.want):
            self.last_error = "Port %d is already in use by another program." % (
                DESK_PORT if self.want == "shader" else VIDEO_PORT)
            self.failures += 1
            self.next_start = now + min(MAX_BACKOFF, 2.0 ** self.failures)
            self.phase = "waiting"
            return
        cmd = self.build_cmd(self.want, screen, reason, project)
        try:
            child = self.spawn(cmd)
        except Exception as error:
            self.last_error = "Could not start the desk: %s" % error
            self.failures += 1
            self.next_start = now + min(MAX_BACKOFF, 2.0 ** self.failures)
            self.phase = "waiting"
            return
        child.kind, child.screen, child.started, child.ready_at = self.want, screen, now, None
        child.project = project
        self.child, self.phase = child, "starting"
        self.restarts += 1
        self.log("started %s (pid %s, %s)" % (self.want, child.proc.pid, "projector" if screen else "no projector"))

    # ----- what the page and /status say -----
    def status(self):
        child = self.child
        alive = bool(child and child.proc.poll() is None)
        want, phase = self.want, self.phase
        if want == "shader":
            display = "screen" if self.screen_mode and not self.headless else "none"
        else:
            display = "screen" if want == "video" and not self.headless else "none"
        detected = self.screen == "connected"
        return {
            "active": want,
            "alive": alive,
            "pid": child.proc.pid if child else None,
            "phase": phase,
            "display": display,
            "screenDetected": detected,
            "headless": self.headless,
            "reason": self.reason if display == "none" and want == "shader" and not self.headless else None,
            "lastError": self.last_error,
            "retrying": phase == "waiting" and want is not None,
            "nextRetryIn": round(max(0.0, self.next_start - self.clock()), 1) if phase == "waiting" else None,
            "needsRestart": bool(want == "shader" and display == "none" and not self.headless and detected
                                 and phase == "running"),
            "switchBlocked": self.switch_blocked,
            "restarts": self.restarts,
        }


# ---------- the page ----------

def describe(st):
    """Plain-language summary of a status dict: (headline, details, kind) with kind in ok | wait | warn | bad."""
    want, phase = st.get("active"), st.get("phase")
    err = st.get("lastError")
    if want is None:
        return ("Nothing is running.", "Start the desk below.", "warn")
    name = "The desk" if want == "shader" else "The video player"
    if phase == "starting":
        return ("%s is starting…" % name, "This takes a few seconds.", "wait")
    if phase == "waiting" or st.get("retrying"):
        wait = st.get("nextRetryIn")
        more = " Trying again in %d s." % round(wait) if wait else " Trying again now."
        return ("%s stopped and is being restarted." % name, (err or "") + more, "bad")
    if phase != "running":
        return ("%s is not running." % name, err or "", "bad")
    if want == "video":
        return ("The video player is running.", "", "ok")
    if st.get("headless"):
        return ("The desk is running without video output (headless mode).", "", "ok")
    if st.get("display") == "screen":
        extra = "" if st.get("screenDetected") else (
            "The projector looks disconnected. If the picture is gone, check the cable and that it is switched on.")
        return ("The desk is running on the projector.", extra, "ok" if not extra else "warn")
    if st.get("needsRestart"):
        if st.get("switchBlocked") == "unsaved":
            return ("A projector was detected, but the desk has changes that are not saved.",
                    "Save your show first, then press the button below to move the desk to the projector. "
                    "Anything not saved is lost when it moves.", "warn")
        if st.get("switchBlocked") == "unknown":
            return ("A projector was detected.", "Press the button below to move the desk to it.", "warn")
        return ("A projector was detected.", "The desk is moving to it by itself.", "wait")
    return ("The desk is running without a projector.",
            "Connect or switch on the projector — it will move to it by itself. "
            "You can already prepare the show on the desk; nothing is projected yet." +
            (" (%s)" % st["reason"] if st.get("reason") else ""), "warn")


def html(host, port, st, notice=None):
    import html as _h
    host = _h.escape(host)
    base = f"http://{host}:{port}"
    active = st.get("active")
    headline, details, kind = describe(st)
    colors = {"ok": "#1b7f3b", "wait": "#8a6d00", "warn": "#8a6d00", "bad": "#b3261e"}
    def btn(name, label, primary=False, disabled=False):
        style = ("font-size:1.2em;padding:.8em 1.2em;background:#1b7f3b;color:#fff;border:0;border-radius:6px;"
                 if primary else "font-size:1em;padding:.6em 1em;")
        return (f'<form method="post" action="{base}/{name}" style="margin:.6em 0"><button type="submit" '
                f'style="{style}" {"disabled" if disabled else ""}>{label}</button></form>')
    running = st.get("phase") == "running"
    open_link = ""
    if running and active == "shader":
        open_link = (f'<p><a href="http://{host}:{DESK_PORT}/" style="display:block;text-align:center;font-size:1.5em;'
                     'padding:.8em;background:#1b7f3b;color:#fff;text-decoration:none;border-radius:8px">'
                     'Open the desk</a></p>')
    elif running and active == "video":
        open_link = (f'<p><a href="http://{host}:{VIDEO_PORT}/" style="display:block;text-align:center;font-size:1.5em;'
                     'padding:.8em;background:#1b7f3b;color:#fff;text-decoration:none;border-radius:8px">'
                     'Open the video player</a></p>')
    switch = ""
    if active == "shader" and running and st.get("display") == "none" and not st.get("headless"):
        switch = btn("shader", "Start it on the projector now", primary=bool(st.get("needsRestart")))
    note = f'<p style="background:#fde8e8;padding:.6em;border-radius:6px">{_h.escape(notice)}</p>' if notice else ""
    esc = _h.escape
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Rig</title></head>
<body style="font-family:sans-serif;max-width:600px;margin:40px auto;padding:0 12px">
<h1>Rig</h1><div id="access-actions"></div>
{note}
<div role="status" style="border-left:6px solid {colors[kind]};padding:.6em 1em;margin:1em 0;background:#f4f4f4">
<p style="font-size:1.3em;margin:.2em 0"><b>{esc(headline)}</b></p>
{('<p style="margin:.2em 0">' + esc(details) + '</p>') if details else ''}
</div>
{open_link}
{switch}
{('<details style="margin:1em 0"><summary>Details</summary><p>Last problem: ' + esc(st["lastError"]) + '</p></details>') if st.get("lastError") else ''}
<h2>Start something else</h2>
<p>Active: <b>{esc(active or "none")}</b></p>
{btn("shader", "Start desk" if not (active == "shader" and running) else "Restart desk")}
{btn("video", "Start video", disabled=(active == "video" and running))}
<p><a href="{base}/status">View status</a></p>
<script src="/operator_access.js"></script>
<script>OperatorAccess.init();
for(const form of document.forms) form.addEventListener('submit', e => {{
  if (!OperatorAccess.guard()) e.preventDefault();
}});
// Reload by itself when something changes (the desk comes up, a projector is detected, a restart happens).
let last = null;
setInterval(async () => {{
  try {{
    const s = await (await fetch('/status', {{cache: 'no-store'}})).json();
    delete s.nextRetryIn;
    const now = JSON.stringify(s);
    if (last !== null && now !== last) location.replace('/');
    last = now;
  }} catch (e) {{}}
}}, 3000);
</script></body></html>"""


def make_build_cmd(args, host, access):
    here = os.path.dirname(os.path.abspath(__file__))
    def build(kind, screen, reason, project=None):
        if kind == "video":
            mode = "headless" if args.headless else "drm"
            return [sys.executable, os.path.join(here, "server.py"), "--host", host, "--port", str(VIDEO_PORT),
                    "--mode", mode, "--data", os.path.abspath(args.data)] + (
                        ["--token-file", str(access.path)] if access.enabled else [])
        cmd = [args.shader_python, os.path.join(here, "shaderdesk", "desk.py"), "--host", host, "--port", str(DESK_PORT),
               "--mode", args.mode, "--data", os.path.join(os.path.abspath(args.data), "shows"),
               "--video-data", os.path.abspath(args.data), "--autoplay"]
        if args.headless:
            cmd.append("--headless")
        elif not screen:
            cmd.append("--mesa")
            if reason:
                cmd += ["--no-screen-reason", reason]
        elif args.dual_drm:
            cmd.append("--dual-drm")
        if project:
            cmd += ["--project", project, "--resume"]   # its autosaved session, if there is one, is newer
        # the hub (MIDI/audio/OSC/GPIO) is managed by desk.py and is configured from the web (Devices panel)
        if args.midi is not None: cmd += ["--midi"] + ([args.midi] if args.midi else [])
        if args.audio is not None: cmd += ["--audio", args.audio]
        if args.osc is not None: cmd += ["--osc", str(args.osc)]
        if args.gpio: cmd += ["--gpio", args.gpio]
        if args.simulate: cmd.append("--simulate")
        if args.recording_dir is not None:
            cmd.extend(("--recording-dir", str(args.recording_dir.absolute())))
        if access.enabled:
            cmd += ["--token-file", str(access.path)]
        else:
            cmd.append("--no-auth")
        return cmd
    return build


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8079)
    ap.add_argument("--shader-python", default=sys.executable)
    ap.add_argument("--data", default="data")
    ap.add_argument("--recording-dir", type=Path, help="Existing Shader Desk recording directory")
    ap.add_argument("--token-file", type=Path, help="file 0600 shared by the selector and the desks")
    displays = ap.add_mutually_exclusive_group()
    displays.add_argument("--headless", action="store_true")
    displays.add_argument("--dual-drm", action="store_true",
                          help="use two HDMI from the same Pi for the Shader Desk profile")
    ap.add_argument("--start", choices=["video", "shader"], default="shader")
    ap.add_argument("--mode", default="1280x720", metavar="WxH", help="output resolution passed to the shader desk (for example 800x600)")
    ap.add_argument("--midi", nargs="?", const="", default=None, metavar="PUERTO", help="activates MIDI in the shader desk hub (saved and changed from the web)")
    ap.add_argument("--audio", nargs="?", const="default", default=None, metavar="DEVICE", help="hub.py with ALSA audio input")
    ap.add_argument("--osc", type=int, default=None, metavar="PUERTO_UDP", help="hub.py listening to OSC over UDP")
    ap.add_argument("--gpio", default=None, metavar="N,N,...", help="hub.py with GPIO buttons")
    ap.add_argument("--simulate", action="store_true", help="hub.py with simulated sources (rehearsal without hardware)")
    args = ap.parse_args()

    host = args.host
    access = load_access(host, args.data, args.token_file)
    shows = Path(os.path.abspath(args.data)) / "shows"
    def log(msg):
        print("rig: " + msg, file=sys.stderr, flush=True)
    rig = Rig(build_cmd=make_build_cmd(args, host, access), headless=args.headless, log=log,
              desk_state=lambda: get_json(f"http://127.0.0.1:{DESK_PORT}/api/state"),
              project_exists=lambda name: "/" not in name and (shows / (name + ".json")).is_file(),
              port_ok=lambda kind: port_free(host, DESK_PORT if kind == "shader" else VIDEO_PORT))

    def supervise():
        while not rig.closing:
            try:
                rig.tick()
            except Exception as error:  # the supervisor must never die
                log("supervisor error: %r" % (error,))
            time.sleep(TICK_BUSY if rig.phase in ("starting", "waiting") else TICK)
    threading.Thread(target=supervise, daemon=True).start()

    def shutdown(signum, frame):
        rig.close()
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import json

    class H(OperatorMixin, BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def _send(self, code, body, ctype="text/html; charset=utf-8", cors=False):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if cors:  # only /status: the desk UI (another port) reads it to explain what is going on
                self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data)
        def _page(self, code=200, notice=None):
            self._send(code, html(self.headers.get("Host", f"{host}:{args.port}").split(":")[0], args.port,
                                  rig.status(), notice))
        def do_GET(self):
            if self.path == "/api/access":
                self._operator_state()
            elif self.path == "/operator_access.js":
                script = Path(__file__).resolve().parent / "shaderdesk/ui/operator_access.js"
                self._send(200, script.read_text(encoding="utf-8"), "text/javascript; charset=utf-8")
            elif self.path == "/status":
                self._send(200, json.dumps(rig.status()), "application/json", cors=True)
            else:
                self._page()
        def do_POST(self):
            # The desk UI (port 8090) posts here to move the desk onto the projector: same host, other port.
            # Its origin is accepted for that; the operator session still has to be valid.
            origin = self.headers.get("Origin")
            if origin and origin == "http://%s:%d" % (self.headers.get("Host", "").rsplit(":", 1)[0], DESK_PORT):
                del self.headers["Origin"]
            if self._operator_session(self.path) or not self._permit_write(self.path):
                return
            if self.path in ("/video", "/shader"):
                kind = "video" if self.path == "/video" else "shader"
                rig.request(kind, force_screen=True)
                phase = rig.wait_settled(30)
                if phase == "running":
                    self.send_response(303)
                    self.send_header("Location", "/")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                else:
                    self._page(503, "It did not start yet: %s The rig keeps trying; this page refreshes by itself."
                               % (rig.last_error or ""))
            else:
                self._send(404, "not found", "text/plain")

    srv = ThreadingHTTPServer((host, args.port), H)
    srv.daemon_threads = True
    srv.access = access
    rig.request(args.start)
    try:
        srv.serve_forever()
    finally:
        rig.close()

if __name__ == "__main__":
    main()
