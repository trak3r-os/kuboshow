"""Runs on the Pi: moves.py scene [n] [gap]: previews of one scene in a row, to see whether it moves."""
import base64, json, sys, time, urllib.request
B = "http://127.0.0.1:8090"
def call(path, body=None, raw=False):
    r = urllib.request.Request(B + path, None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"}); d = urllib.request.urlopen(r, timeout=10).read(); return d if raw else json.loads(d)
call("/api/scene", {"action": "launch", "name": sys.argv[1]}); call("/api/preview", {"enabled": True}); time.sleep(2.5); out = []
for i in range(int((sys.argv[2:] or ["4"])[0])):
    out.append(["%s %.1fs" % (sys.argv[1], time.time() % 1000), base64.b64encode(call("/preview.jpg", raw=True)).decode()]); time.sleep(float((sys.argv[3:] or [".7"])[0]))
s = call("/api/state"); print({k: s["values"].get(k) for k in ("speed", "freeze")}, "playing", s["playing"], file=sys.stderr); call("/api/preview", {"enabled": False}); json.dump(out, sys.stdout)
