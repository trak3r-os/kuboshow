"""Runs on the Pi: fps.py show.json n...: frame time of some scenes, no previews."""
import copy, json, os, sys, time
sys.argv, picks = [sys.argv[0], sys.argv[1], "1", "0"], [int(x) for x in sys.argv[2:]]
exec(open(os.path.join(os.path.dirname(sys.argv[0]), "push.py")).read())
print(file=sys.stderr)
for n in picks:
    call("/api/scene", {"action": "launch", "name": show["cues"][n - 1]}); time.sleep(3.2); s = call("/api/state")
    print("%-30s %s  %s" % (show["cues"][n - 1], [i["value"] for i in s["health"]["items"] if i["label"] == "Frame rate"], {k: v for k, v in (s.get("performance") or {}).items() if "ms" in k or "fps" in k}), file=sys.stderr, flush=True)
