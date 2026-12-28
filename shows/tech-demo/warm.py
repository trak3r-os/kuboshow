"""Runs on the Pi: warm.py show.json from to: visits scenes once so that every effect is compiled and kept on disk; prints the freezes that are left."""
import json, subprocess, sys, time, urllib.request
B = "http://127.0.0.1:8090"
def call(p, b=None): return json.loads(urllib.request.urlopen(urllib.request.Request(B + p, None if b is None else json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=40).read())
ev = json.load(open(sys.argv[1]))["performance"]["events"][int(sys.argv[2]) - 1:int(sys.argv[3])]
def frames():
    line = [x for x in subprocess.run(["journalctl", "-u", "kuboshow", "--no-pager", "-n", "12", "-o", "cat"], capture_output=True, text=True).stdout.splitlines() if x.startswith("Rendered")][-1].split(); return int(line[1]), float(line[4])
for e in ev:
    a = frames(); call("/api/transport", {"action": "seek", "position": e["beat"] / 2 + .02}); call("/api/transport", {"action": "play"}); t = time.time(); time.sleep(3.2)
    while True:      # until the picture moves again
        b = frames(); s = call("/api/state")
        if b[0] - a[0] > 45 or time.time() - t > 25: break
        time.sleep(.5)
    gap = time.time() - t; print("%-30s %s %.0f fps %s" % (e["scene"], "waited %.1f s" % gap if gap > 5 else "smooth", s["performance"]["fps"], s["render"]["error"] or ""), flush=True)
