#!/usr/bin/env python3
"""Exercise a running desk the way a night of use would, and record memory and frame time.

Standard library only, so it runs on the 1 GB Raspberry Pi next to the desk:

    python3 tools/pisoak.py --url http://127.0.0.1:8090 --token-file ~/kuboshow-data/.operator-token \
        [--minutes 5] [--json report.json]

Phases: every demo, every post-processing effect, layers / XY Morph / stage preview / scenes API
calls, then a timed loop mixing all of them. After each step it samples the desk process RSS,
system MemAvailable, SoC temperature, the throttle flags and the desk's own fps / frame ms.
Exit status is 1 when a request failed unexpectedly, the desk disappeared or MemAvailable dropped
under --min-available MB.
"""
import argparse
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEMOS = ("apertura audio_reactivo cenit_nocturno diffusion_regimes dos_proyectores espectro_de_apertura "
         "event_rundown flow_ribbons generative_studies glitch_chain history_remix kinetic_type "
         "live_camera_remix marea_y_cristal midi_live moire_gratings motion_installation print_lab pulsar_night "
         "song_visualizer terrain_loops trama_de_cobre truchet_connections").split()
EFFECTS = ("bloom aberration kaleidoscope pixelate feedback feedback_warp slit_scan vignette grain "
           "ink_edges screen_print stipple crosshatch duotone thermal pixel_sort "
           "mirror swirl ripple fluted glitch vhs crt led_wall neon_edges blueprint posterize one_bit "
           "night_vision solarize hologram strobe").split()


class Desk:
    def __init__(self, url, token):
        self.url, self.token, self.failures = url.rstrip("/"), token, []

    def call(self, path, body=None, expect_ok=True):
        data = None if body is None else json.dumps(body).encode()
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        try:
            with urlopen(Request(self.url + path, data, headers), timeout=30) as response:
                return json.loads(response.read() or b"{}")
        except HTTPError as error:
            detail = error.read()[:160].decode("utf-8", "replace")
            if expect_ok:
                self.failures.append((path, error.code, detail))
            return {"_error": error.code, "_detail": detail}
        except (URLError, OSError) as error:
            self.failures.append((path, "unreachable", str(error)))
            return {"_error": "unreachable"}


def read_int(path, key):
    for line in Path(path).read_text().splitlines():
        if line.startswith(key):
            return int(line.split()[1])
    return 0


def pids(pattern):
    out = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True).stdout.split()
    return [int(p) for p in out]


def rss_mb(pid):
    try:
        return read_int(f"/proc/{pid}/status", "VmRSS:") / 1024
    except OSError:
        return 0.0


def soc():
    def run(*cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    return run("vcgencmd", "measure_temp").replace("temp=", ""), run("vcgencmd", "get_throttled").replace("throttled=", "")


class Sampler:
    def __init__(self, desk, desk_pid, hub_pid, floor):
        self.desk, self.desk_pid, self.hub_pid, self.floor = desk, desk_pid, hub_pid, floor
        self.rows, self.min_available = [], 1e9

    def sample(self, label):
        state = self.desk.call("/api/state")
        perf = state.get("performance", {}) if isinstance(state, dict) else {}
        available = read_int("/proc/meminfo", "MemAvailable:") / 1024
        self.min_available = min(self.min_available, available)
        temp, throttled = soc()
        row = {"label": label, "fps": round(perf.get("fps") or 0, 1), "ms": round(perf.get("ms") or 0, 1),
               "desk_mb": round(rss_mb(self.desk_pid)), "hub_mb": round(rss_mb(self.hub_pid)),
               "available_mb": round(available), "temp": temp, "throttled": throttled}
        self.rows.append(row)
        return row


def phase_demos(sampler, desk, settle):
    for name in DEMOS:
        desk.call("/api/demo", {"name": name})
        time.sleep(settle)
        sampler.sample("demo:" + name)


def phase_effects(sampler, desk, settle):
    base = {"deckA": "neon", "deckB": "object", "mix": 0.3, "blackout": False, **{key: 0.0 for key in EFFECTS}}
    desk.call("/api/update", base)
    for key in EFFECTS:
        desk.call("/api/update", {**base, key: 0.8})
        time.sleep(settle)
        sampler.sample("effect:" + key)
    desk.call("/api/update", base)


def layer(index, source="neon", blend="normal", opacity=1.0):
    return {"id": f"soak{index}", "name": f"Soak {index}", "source": source, "enabled": True,
            "opacity": opacity, "blend": blend, "mask": None, "params": {}}


def phase_api(sampler, desk, settle):
    """Layers, XY Morph, staged preview and scenes: the new control surfaces."""
    desk.call("/api/preview", {"enabled": True})
    stack = [layer(1), layer(2, "particles", "add", 0.6), layer(3, "grid", "screen", 0.5)]
    desk.call("/api/layers", {"action": "stage", "layers": stack})
    time.sleep(settle)
    sampler.sample("layers:staged-3")
    desk.call("/api/layers", {"action": "apply", "layers": stack})
    time.sleep(settle)
    sampler.sample("layers:applied-3")
    desk.call("/api/layers", {"action": "apply", "layers": []})
    for corner in range(4):
        desk.call("/api/update", {"hue": corner / 4, "level": 0.3 + corner * 0.2})
        desk.call("/api/morph", {"action": "capture", "corner": corner, "name": f"look {corner}"})
    for step in range(20):
        desk.call("/api/morph", {"action": "move", "x": random.random(), "y": random.random()})
        time.sleep(0.05)
    sampler.sample("morph:20-moves")
    desk.call("/api/morph", {"action": "release"})
    desk.call("/api/scene", {"action": "save", "name": "soak scene", "fade": 0.5})
    desk.call("/api/scene", {"action": "stage", "name": "soak scene"}, expect_ok=False)
    time.sleep(settle)
    sampler.sample("scene:staged")
    desk.call("/api/scene", {"action": "take"}, expect_ok=False)
    time.sleep(settle)
    sampler.sample("scene:taken")


def phase_loop(sampler, desk, minutes, settle, every):
    end, last = time.time() + minutes * 60, 0.0
    while time.time() < end:
        desk.call("/api/demo", {"name": random.choice(DEMOS)})
        desk.call("/api/update", {random.choice(EFFECTS): round(random.random(), 2), "mix": round(random.random(), 2)})
        time.sleep(settle)
        if time.time() - last >= every:
            sampler.sample("loop")
            last = time.time()
    sampler.sample("loop:end")


def report(rows, desk, sampler, hub_alive):
    print(f"{'step':34} {'fps':>5} {'ms':>6} {'desk MB':>8} {'hub MB':>7} {'avail MB':>9} {'temp':>7} throttle")
    for row in rows:
        print(f"{row['label'][:34]:34} {row['fps']:>5} {row['ms']:>6} {row['desk_mb']:>8} {row['hub_mb']:>7} "
              f"{row['available_mb']:>9} {row['temp']:>7} {row['throttled']}")
    desk_mb = [row["desk_mb"] for row in rows]
    print(f"\ndesk RSS first/last/max: {desk_mb[0]} / {desk_mb[-1]} / {max(desk_mb)} MB; "
          f"min MemAvailable {sampler.min_available:.0f} MB; hub alive: {hub_alive}")
    for path, code, detail in desk.failures:
        print("FAILED", path, code, detail)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://127.0.0.1:8090")
    parser.add_argument("--token-file")
    parser.add_argument("--desk-match", default="shaderdesk/desk.py", help="pgrep pattern of the desk (main one: the oldest match)")
    parser.add_argument("--minutes", type=float, default=5.0, help="length of the final mixed loop")
    parser.add_argument("--settle", type=float, default=2.0)
    parser.add_argument("--every", type=float, default=30.0, help="seconds between loop samples")
    parser.add_argument("--min-available", type=float, default=80.0)
    parser.add_argument("--json")
    args = parser.parse_args()
    token = Path(args.token_file).expanduser().read_text().strip() if args.token_file else None
    desk = Desk(args.url, token)
    port = args.url.rsplit(":", 1)[-1]
    desk_pids = [p for p in pids(f"[d]esk.py.*--port {port}")] or pids("[d]esk.py")
    hub_pids = pids(f"[h]ub.py.*{port}")
    if not desk_pids:
        print("no desk process found", file=sys.stderr)
        return 1
    sampler = Sampler(desk, min(desk_pids), min(hub_pids or [0]), args.min_available)
    sampler.sample("start")
    for phase in (phase_demos, phase_effects, phase_api):
        phase(sampler, desk, args.settle)
    phase_loop(sampler, desk, args.minutes, args.settle, args.every)
    hub_alive = bool(hub_pids) and rss_mb(hub_pids[0]) > 0
    report(sampler.rows, desk, sampler, hub_alive)
    if args.json:
        Path(args.json).write_text(json.dumps({"rows": sampler.rows, "failures": desk.failures,
                                               "min_available_mb": sampler.min_available}, indent=1))
    bad = desk.failures or rss_mb(sampler.desk_pid) == 0 or sampler.min_available < args.min_available
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
