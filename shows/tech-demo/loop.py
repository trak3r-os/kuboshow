"""Runs on the Pi: loop.py show.json [from seconds]: plays the arrangement in real time; frame rate per scene from the log, and every freeze with its scene."""
import json, subprocess, sys, time, urllib.request
B = "http://127.0.0.1:8090"
def call(p, b=None): return json.loads(urllib.request.urlopen(urllib.request.Request(B + p, None if b is None else json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=40).read())
show = json.load(open(sys.argv[1])); a = float(sys.argv[2]) if len(sys.argv) > 2 else 0; secs = float(sys.argv[3]) if len(sys.argv) > 3 else show["duration"] - a
call("/api/project", {"action": "load", "name": show["name"]}); call("/api/transport", {"action": "seek", "position": a}); call("/api/transport", {"action": "play"}); t0 = time.time(); seen = []; errors = set()
while time.time() - t0 < secs:
    s = call("/api/state"); seen.append((time.time(), s["scene"]["current"])); time.sleep(1)
    if s["render"]["error"]: errors.add((s["scene"]["current"], s["render"]["error"]))
log = subprocess.run(["journalctl", "-u", "kuboshow", "--no-pager", "-o", "short-unix", "--since", "@%d" % t0], capture_output=True, text=True).stdout.splitlines(); prev = None; per = {}
for line in log:
    if "Rendered" not in line: continue
    w = line.split(); i = w.index("Rendered"); at, n, up = float(w[0]), int(w[i + 1]), float(w[i + 4])
    if prev:
        dt = up - prev[1]; name = min(seen, key=lambda x: abs(x[0] - (at - dt / 2)))[1]; per.setdefault(name, []).append((n - prev[0], dt))
        if dt > 2.9: print("freeze about %.1f s in %s" % (dt - 2, name))
    prev = n, up
slow = sorted((sum(x[0] for x in v) / sum(x[1] for x in v), k) for k, v in per.items())
print("slowest:", ", ".join("%s %.0f" % (k, f) for f, k in slow[:14])); print("average %.1f fps over %d scenes; errors: %s" % (sum(f for f, _ in slow) / len(slow), len(slow), errors or "none"))
