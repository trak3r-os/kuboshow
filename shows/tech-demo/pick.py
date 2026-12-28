"""Runs on the Pi: pick.py show.json n...: frame rate of some scenes while the arrangement plays, counted from the log's frame numbers."""
import json, subprocess, sys, time
sys.argv, picks = [sys.argv[0], sys.argv[1], "1", "0"], [int(x) for x in sys.argv[2:]]
src = open(__file__.rsplit("/", 1)[0] + "/push.py").read(); exec(src[:src.index("json.dump(out")])
def frames():
    w = [x for x in subprocess.run(["journalctl", "-u", "kuboshow", "--no-pager", "-n", "15", "-o", "cat"], capture_output=True, text=True).stdout.splitlines() if x.startswith("Rendered")][-1].split(); return int(w[1]), float(w[4])
ev = show["performance"]["events"]; row = []
for n in picks:
    call("/api/transport", {"action": "seek", "position": ev[n - 1]["beat"] / 2 + .05}); call("/api/transport", {"action": "play"}); time.sleep(1.2); a = frames(); time.sleep(4); b = frames()
    row.append("%d:%.0f" % (n, (b[0] - a[0]) / max(.1, b[1] - a[1])))
print("scale", show["quality"]["scale"], " ".join(row))
