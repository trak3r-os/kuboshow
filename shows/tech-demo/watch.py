"""Runs on the Pi: watch.py show.json from to: plays the arrangement from each scene's start; frame rate and a picture (captions included) as JSON on stdout."""
import os, sys, time
picks = range(int(sys.argv[2]), int(sys.argv[3]) + 1); sys.argv[2:] = ["1", "0"]
src = open(os.path.join(os.path.dirname(sys.argv[0]), "push.py")).read(); exec(src[:src.index("json.dump(out")])
ev = show["performance"]["events"]
def picture():
    for _ in range(12):
        try: return urllib.request.urlopen(B + "/preview.jpg", timeout=20).read()
        except urllib.error.HTTPError: time.sleep(.25)
    sys.exit("no preview")
for n in picks:
    call("/api/transport", {"action": "seek", "position": ev[n - 1]["beat"] / 2 + .02}); call("/api/transport", {"action": "play"}); time.sleep(1.9); call("/api/preview", {"enabled": True}); time.sleep(.7)
    shot = picture(); call("/api/preview", {"enabled": False}); time.sleep(.9); s = call("/api/state"); v = s["performance"]["fps"]
    print("%-32s %.0f fps %s" % (s["scene"]["current"], v, s["render"]["error"] or ""), file=sys.stderr, flush=True); out.append([ev[n - 1]["scene"], base64.b64encode(shot).decode()])
json.dump(out, sys.stdout)
