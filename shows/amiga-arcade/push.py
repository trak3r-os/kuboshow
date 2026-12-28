"""Runs where the desk runs: push.py <folder> [--load "Amiga Arcade Recorded"] [--restart]

1. copies clips/aa_*.mp4 into the desk's assets folder (a shader can only sample videos from there, not from the
   media library). Only files called aa_*.mp4 are written there; they stay on this machine.
2. if the desk was started before they were there it has to restart to offer them: with --restart it is killed and
   its service brings it back; without it this stops here and says so.
3. saves "Amiga Arcade" and "Amiga Arcade Recorded" with the outputs of "Amiga Demo" (no zones) and loads one.
"""
import copy
import filecmp
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

B = os.environ.get("KUBOSHOW_URL", "http://127.0.0.1:8090")
DATA = os.path.expanduser(os.environ.get("KUBOSHOW_DATA", "~/kuboshow-data")) + "/"


def call(path, body=None, soft=False):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(r, timeout=40).read())
    except urllib.error.HTTPError as e:
        if soft:
            return {"failed": "%s %s: %s" % (path, e.code, e.read().decode()[:400])}
        sys.exit("%s %s: %s" % (path, e.code, e.read().decode()[:400]))


def desk_folder():
    """The folder of the desk.py that is running (KUBOSHOW_APP overrides)."""
    if os.environ.get("KUBOSHOW_APP"):
        return os.path.expanduser(os.environ["KUBOSHOW_APP"])
    for entry in glob.glob("/proc/[0-9]*"):
        try:
            args = open(entry + "/cmdline", "rb").read().decode(errors="ignore").split("\0")
            for arg in args[1:4]:
                if os.path.basename(arg) == "desk.py":
                    return os.path.dirname(os.path.normpath(os.path.join(os.readlink(entry + "/cwd"), arg)))
        except OSError:
            continue
    for guess in ("~/kuboshow/live/shaderdesk", "~/KuboShow-Live/live/shaderdesk"):
        if os.path.isdir(os.path.expanduser(guess)):
            return os.path.expanduser(guess)
    sys.exit("cannot find the desk's folder: set KUBOSHOW_APP=.../live/shaderdesk")


def restart():
    pid = subprocess.run(["systemctl", "show", "kuboshow", "-p", "MainPID", "--value"], capture_output=True,
                         text=True).stdout.strip()
    if not pid.isdigit() or int(pid) <= 0:
        sys.exit("no kuboshow service found: restart the desk by hand, then run push.py again")
    os.kill(int(pid), signal.SIGKILL)                # with TERM the service does not come back
    for _ in range(60):
        time.sleep(1)
        try:
            call("/api/state")
            return
        except (OSError, ValueError):
            pass
    sys.exit("the desk did not come back")


folder = sys.argv[1]
wanted = sys.argv[sys.argv.index("--load") + 1] if "--load" in sys.argv else "Amiga Arcade"
assets = desk_folder() + "/assets"
clips = sorted(glob.glob(folder + "/clips/aa_*.mp4"))
assert clips, "no clips in %s/clips" % folder
changed = 0
for clip in clips:
    target = os.path.join(assets, os.path.basename(clip))
    if not os.path.isfile(target) or not filecmp.cmp(clip, target, shallow=False):
        shutil.copyfile(clip, target + ".tmp")
        os.replace(target + ".tmp", target)
        changed += 1
print(len(clips), "clips in", assets, "(%d new)" % changed, file=sys.stderr)

call("/api/scene", {"action": "auto", "on": False}, soft=True)
old_path = DATA + "shows/Amiga Demo.json"
old = json.load(open(old_path)) if os.path.isfile(old_path) else {}
outputs = copy.deepcopy(old.get("outputs") or call("/api/state")["show"].get("outputs") or [{}])
for output in outputs:
    output["zones"] = []                      # any zone, even without acts, is work the show does not need
for filename in ("show.json", "recorded.json"):
    show = json.load(open(os.path.join(folder, filename)))
    show["outputs"] = outputs
    if "installation" in old:
        show["installation"] = old["installation"]
    os.makedirs(DATA + "shows", exist_ok=True)
    target = DATA + "shows/" + show["name"] + ".json"
    with open(target + ".tmp", "w") as f:
        json.dump(show, f, ensure_ascii=False, indent=1)
    os.replace(target + ".tmp", target)
    print("saved", target, file=sys.stderr)

before = call("/api/state")
print("was showing:", before.get("name"), "/", before["scene"]["current"], file=sys.stderr)
result = call("/api/project", {"action": "load", "name": wanted}, soft=True)
if "failed" in result and "--restart" in sys.argv:
    print("restarting the desk so that it sees the new clips (or the capture card)", file=sys.stderr)
    restart()
    result = call("/api/project", {"action": "load", "name": wanted}, soft=True)
if "failed" in result:
    sys.exit("could not load %s: %s\nThe desk lists videos and the capture card when it starts: run again with --restart "
             "(and have the capture card plugged in)." % (wanted, result["failed"]))
state = call("/api/state")
print("loaded", wanted, "- error:", (state.get("render") or {}).get("error"), file=sys.stderr)
