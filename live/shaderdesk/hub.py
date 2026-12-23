#!/usr/bin/env python3
"""hub.py — external inputs -> /api/input of shaderdesk (or of the original desk).

  python3 hub.py --url http://127.0.0.1:8080 --midi --audio default --osc 9000
  python3 hub.py --url http://127.0.0.1:8080 --simulate     # no hardware
  python3 hub.py --selftest

Sources published (all normalized 0..1):
  midi.cc.CH.N  midi.note.CH.N  midi.pitch.CH      (aseqdump, ALSA)
  audio.rms|level|bass|mid|high|beat|bpm           (arecord, FFT by bands)
  audio.b1..b8                                     (eight octave bands 40 Hz..10 kHz, auto-gain per band)
  osc.ruta.con.puntos                              (UDP, first numeric argument)
  gpio.N                                           (--gpio N[,N..] via pinctrl/raspi-gpio)
  pad.a.0..15  pad.b.0..31                         (--joystick: USB/Bluetooth gamepad, joystick API)
  dmx.1..512                                       (--artnet U / --sacn U: lighting desks, Resolume, QLC+)
  adc.0..3                                         (--adc: ADS1115 pots/faders over I2C, stdlib only)

A Novation Launchpad is found and lit by itself (--midi implies --midi-out auto; "off" leaves it dark).

Feedback (optional): with --midi-out MIDI_PORT the value of each linked parameter to
midi.cc|note|pitch returns to the controller (LED or motorized fader); with --osc-out HOST:PORT
emits /kuboshow/<parametro> (0..1) via UDP for lights or other software.
"""
import urllib.error
import argparse, json, math, os, re, signal, socket, struct, subprocess, sys, threading, time, urllib.request
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import source_ok  # single source of truth for valid names
from audio_bands import BandBank, BandTracker
from audio_pcm import BLOCK, PcmPublisher, RATE as SR, SAMPLE_BYTES
import feedback
import adc_ads1115
import inputs_extra
import launchpad
import pad_link

try:
    import numpy as np
except Exception:  # the Pi may not have it: falling to Goertzel
    np = None


def clamp01(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, v)) if math.isfinite(v) else 0.0


KEEPALIVE = 2.0  # seconds between re-sends of an unchanged but still-reporting source


def is_button(source, value):
    """Events that must all arrive, in order: every note, and a 0 or 127 from anything that can be a button."""
    return source.startswith("midi.note.") or (value in (0.0, 1.0)
                                               and source.startswith(("midi.cc.", "pad.b.", "gpio.")))


class Sender:
    """Queue + HTTP thread: a continuous source is coalesced (only the last value) and changes <0.4% are
    dropped; button edges are all kept, so a tap shorter than one cycle is not lost."""
    def __init__(self, url, eps=0.004):
        self.url = url.rstrip("/") + "/api/input"
        self.clock_url = url.rstrip("/") + "/api/midi-clock"
        self.pending_clock = deque(maxlen=256)
        self.headers = {"Content-Type": "application/json"}
        token = os.environ.pop("KUBOSHOW_OPERATOR_TOKEN", "")
        if token:
            self.headers["Authorization"] = "Bearer " + token
        self.eps, self.sent, self.pending, self.batch = eps, {}, {}, True
        self.sent_at, self.keepalive = {}, KEEPALIVE
        self.lock, self.stop, self.errors = threading.Lock(), False, 0
        self.edges, self.last = [], {}              # button events in order; last value pushed per source
        self.foreign = set()                        # MIDI sources coming from a controller that is no Launchpad
        self.wake, self.on_buttons = threading.Event(), None
        threading.Thread(target=self._run, daemon=True).start()

    def push(self, source, value, launchpad=True):
        if not source_ok(source):
            return
        v = clamp01(value)
        with self.lock:
            (self.foreign.discard if launchpad else self.foreign.add)(source)
            if is_button(source, v) and self.last.get(source) != v:
                self.pending.pop(source, None)      # a knob arriving at an end: the end supersedes the way there
                self.edges.append((source, v))
                self.wake.set()
            else:
                self.pending[source] = v
            self.last[source] = v

    def push_clock(self, port, kind, value):
        with self.lock:
            event = {'port': port, 'kind': kind, 'at': time.monotonic()}
            if kind == 'position' and value is not None:
                event['value'] = value
            self.pending_clock.append(event)

    def _post_clock(self, events):
        if not events:
            return True
        body = json.dumps({'events': events}).encode('utf-8')
        req = urllib.request.Request(self.clock_url, data=body, headers=self.headers, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=0.3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def _run(self):
        while not self.stop:
            now = time.monotonic()
            with self.lock:
                # A source that keeps reporting (audio bands) is re-sent now and then even when unchanged, so the
                # desk's Inputs list shows a live-but-quiet source instead of letting it age out.
                batch, self.edges = self.edges, []
                buttons = dict(batch)
                for k, v in self.pending.items():
                    if k in buttons:
                        if abs(buttons[k] - v) <= self.eps:
                            continue
                    elif (k in self.sent and abs(self.sent[k] - v) <= self.eps
                          and now - self.sent_at.get(k, 0.0) < self.keepalive):
                        continue
                    batch.append((k, v))
                self.pending.clear()
                clock = list(self.pending_clock)
                self.pending_clock.clear()
            if clock and not self._post_clock(clock):
                self.errors += 1
                cutoff = time.monotonic() - 2.0
                with self.lock:
                    queued = [event for event in clock if event["at"] > cutoff]
                    room = self.pending_clock.maxlen - len(self.pending_clock)
                    if room:
                        self.pending_clock.extendleft(reversed(queued[-room:]))
            for i in range(0, len(batch), 64):  # one request per chunk keeps us under the desk rate limit
                chunk = batch[i:i + 64]
                if not self._post(chunk):
                    self.errors += 1
            if buttons and self.on_buttons:
                self.on_buttons()
            self.wake.wait(0.02)        # a button cuts the wait short
            self.wake.clear()

    def _event(self, source, value):
        event = {"source": source, "value": value}
        if source in self.foreign:
            event["launchpad"] = False      # so that it does not work the default pad map
        return event

    def _post(self, chunk):
        """Send a chunk as one batch; fall back to single events if the desk predates /api/input batches."""
        if self.batch:
            body = {"events": [self._event(k, v) for k, v in chunk]}
            try:
                urllib.request.urlopen(urllib.request.Request(self.url, json.dumps(body).encode(), self.headers),
                                       timeout=1.0).read()
                self.sent.update(chunk)
                self.sent_at.update((k, time.monotonic()) for k, _ in chunk)
                return True
            except urllib.error.HTTPError as e:
                if e.code != 400:
                    return False
                self.batch = False  # older desk: "source must be ..." -> use one event per request
            except Exception:
                return False
        ok = True
        for k, v in chunk:
            try:
                req = urllib.request.Request(self.url, json.dumps(self._event(k, v)).encode(), self.headers)
                urllib.request.urlopen(req, timeout=0.5).read()
                self.sent[k] = v
                self.sent_at[k] = time.monotonic()
            except Exception:
                ok = False
        return ok


# ---------------- MIDI (aseqdump) ----------------
# " 20:0   Control change          0, controller 7, value 100"
_MIDI = re.compile(r"^\s*\S+\s+(Note on|Note off|Control change|Pitch bend)\s+(\d+),\s*(.*)$")


def parse_midi_line(line):
    m = _MIDI.match(line)
    if not m:
        return None
    kind, ch, rest = m.group(1), int(m.group(2)) + 1, m.group(3)
    nums = dict(re.findall(r"(note|velocity|controller|value)\s+(-?\d+)", rest))
    try:
        if kind == "Note on":
            v = int(nums["velocity"]) / 127.0
            return "midi.note.%d.%s" % (ch, nums["note"]), v
        if kind == "Note off":
            return "midi.note.%d.%s" % (ch, nums["note"]), 0.0
        if kind == "Control change":
            return "midi.cc.%d.%s" % (ch, nums["controller"]), int(nums["value"]) / 127.0
        if kind == "Pitch bend":
            return "midi.pitch.%d" % ch, (int(nums["value"]) + 8192) / 16383.0
    except (KeyError, ValueError):
        pass
    return None


_MIDI_CLOCK_RE = re.compile(
    r'^\s*(?P<port>[0-9]{1,3}:[0-9]{1,3})\s+'
    r'(?:Group\s+\d+,\s+)?'
    r'(?P<kind>Timing clock|Clock|Start|Stop|Continue|Song\s+position\s+pointer)\s*'
    r'(?:value\s+(?P<value>\d+))?\s*$'
)

def parse_midi_clock_line(line):
    match = _MIDI_CLOCK_RE.fullmatch(line)
    if match is None:
        return None
    port, label, raw = match.group("port", "kind", "value")
    if label.startswith("Song"):
        if raw is None or len(raw) > 5 or int(raw) >= 16384:
            return None
        return port, "position", int(raw)
    if raw is None:
        return port, "clock" if label in ("Clock", "Timing clock") else label.lower(), None
    return None


_PUERTO_MIDI = re.compile(r"^\s*(\d+):(\d+)\s{2,}(.+?)\s{2,}(.+?)\s*$")
_CLIENTES_IGNORADOS = ("System", "Midi Through")


def puertos_midi(listado):
    """Real input 'client:port' ports in the output of `aseqdump -l`.

    Without `-p`, aseqdump creates its own port and does not subscribe to any
    device, so the hub would not hear anything: you have to tell it the ports."""
    return list(input_ports(listado))


def input_ports(listing):
    """{"client:port": is a Launchpad} for the real input ports in the output of `aseqdump -l`."""
    out = {}
    for line in listing.splitlines():
        m = _PUERTO_MIDI.match(line)
        if m and int(m.group(1)) < 128 and m.group(3) not in _CLIENTES_IGNORADOS:
            out["%s:%s" % (m.group(1), m.group(2))] = launchpad.device_kind(m.group(3) + " " + m.group(4)) is not None
    return out


class MidiReader:
    """One aseqdump on one port. What is still held when it ends (the cable was pulled) is released."""

    def __init__(self, sender, port, is_launchpad, popen=subprocess.Popen):
        self.sender, self.port, self.launchpad = sender, port, is_launchpad
        self.process = popen(["aseqdump", "-p", port],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.held = set()
        self.thread = threading.Thread(target=self.read, daemon=True)

    def read(self):
        try:
            for line in self.process.stdout:
                if "Port unsubscribed" in line:     # the device left, maybe to come back under the same number
                    break
                clock = parse_midi_clock_line(line)
                if clock is not None:
                    self.sender.push_clock(*clock)
                    continue
                ev = parse_midi_line(line)
                if not ev:
                    continue
                source, value = ev
                if source.startswith("midi.note.") or (self.launchpad and source.startswith("midi.cc.")):
                    (self.held.add if value > 0 else self.held.discard)(source)
                self.sender.push(source, value, self.launchpad)
        except (OSError, ValueError):
            pass
        finally:
            for source in sorted(self.held):
                self.sender.push(source, 0.0, self.launchpad)
            self.held.clear()
            self.stop()

    def stop(self):
        try:
            if self.process.poll() is None:
                self.process.terminate()
            self.process.wait(timeout=2)
        except Exception:
            pass

    def alive(self):
        return self.thread.is_alive()


class MidiInputs:
    """A reader per input port, so that a device can come or go at any time without disturbing the others."""

    def __init__(self, sender, port=None, run=subprocess.run, popen=subprocess.Popen):
        self.sender, self.port, self.run, self.popen = sender, port, run, popen
        self.readers = {}

    def wanted(self):
        try:
            listing = self.run(["aseqdump", "-l"], capture_output=True, text=True, timeout=5).stdout or ""
        except (OSError, subprocess.SubprocessError):
            listing = ""
        ports = input_ports(listing)
        if not self.port:
            return ports
        return {self.port: ports.get(self.port, launchpad.device_kind(self.port) is not None)}

    def scan(self):
        wanted = self.wanted()
        for port, reader in list(self.readers.items()):
            if port not in wanted or not reader.alive():
                reader.stop()
                del self.readers[port]
        for port, is_launchpad in wanted.items():
            if port not in self.readers:
                reader = self.readers[port] = MidiReader(self.sender, port, is_launchpad, self.popen)
                reader.thread.start()


def midi_thread(sender, port=None):
    inputs = MidiInputs(sender, port)
    while True:
        try:
            inputs.scan()
        except Exception:
            pass
        time.sleep(1.0)


# ---------------- OSC (UDP) ----------------
def _pad(n):
    return (n + 4) & ~3


def parse_osc(data):
    try:
        return _parse_osc(data)
    except (ValueError, struct.error):
        return []


def _parse_osc(data):
    """Returns [(source, valor_float)] from an OSC message or bundle."""
    out = []
    if data.startswith(b"#bundle"):
        i = 16
        while i + 4 <= len(data):
            (n,) = struct.unpack(">i", data[i:i + 4]); i += 4
            out += _parse_osc(data[i:i + n]); i += n
        return out
    if not data.startswith(b"/"):
        return out
    e = data.index(b"\0")
    addr = data[:e].decode("ascii", "ignore")
    i = _pad(e)
    if i >= len(data) or data[i:i + 1] != b",":
        return out
    e = data.index(b"\0", i)
    tags = data[i + 1:e].decode("ascii", "ignore")
    i += _pad(e - i)
    vals = []
    for t in tags:
        if t == "f" and i + 4 <= len(data):
            vals.append(struct.unpack(">f", data[i:i + 4])[0]); i += 4
        elif t == "i" and i + 4 <= len(data):
            vals.append(float(struct.unpack(">i", data[i:i + 4])[0])); i += 4
        elif t == "d" and i + 8 <= len(data):
            vals.append(struct.unpack(">d", data[i:i + 8])[0]); i += 8
        elif t == "T":
            vals.append(1.0)
        elif t == "F":
            vals.append(0.0)
        else:
            break
    if vals:
        name = "osc." + re.sub(r"[^a-z0-9_.]", "_", addr.strip("/").lower().replace("/", "."))
        out.append((name, vals[0]))
    return out


def osc_thread(sender, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", port))
    while True:
        try:
            data, _ = s.recvfrom(2048)
            for src, v in parse_osc(data):
                sender.push(src, v)  # OSC usually comes 0..1; out of range is clipped
        except Exception:
            continue


# ---------------- Audio (arecord) ----------------
BANDS = {"bass": (30, 160), "mid": (160, 2000), "high": (2000, 9000)}


def band_levels(x):
    """x: list/array of BLOCK float samples (-1..1) -> dict band -> energy 0..1 approx."""
    if np is not None:
        a = np.asarray(x, dtype=np.float64) * np.hanning(len(x))
        spec = np.abs(np.fft.rfft(a)) / (len(a) / 4.0)
        freqs = np.fft.rfftfreq(len(a), 1.0 / SR)
        return {k: float(spec[(freqs >= lo) & (freqs < hi)].max()) for k, (lo, hi) in BANDS.items()}
    out = {}
    for k, (lo, hi) in BANDS.items():  # Goertzel in few frequencies (8 per band)
        best = 0.0
        for j in range(8):
            f = lo * (hi / lo) ** (j / 7.0)
            c = 2 * math.cos(2 * math.pi * f / SR)
            s1 = s2 = 0.0
            for v in x:
                s1, s2 = v + c * s1 - s2, s1
            best = max(best, math.sqrt(max(0.0, s1 * s1 + s2 * s2 - c * s1 * s2)) / (len(x) / 4.0))
        out[k] = best
    return out


class Beat:
    def __init__(self):
        self.avg, self.last, self.env, self.ints = 0.0, -math.inf, 0.0, deque(maxlen=8)

    MAX_INTERVAL = 2.0  # a longer gap is a pause or a new song, not a beat (< 30 BPM)

    def feed(self, bass, now):
        self.avg = self.avg * 0.93 + bass * 0.07
        if bass > self.avg * 1.5 + 0.02 and now - self.last > 0.25:
            if self.last > -math.inf:
                gap = now - self.last
                if gap > self.MAX_INTERVAL:
                    self.ints.clear()  # restart tempo estimation after a pause
                else:
                    self.ints.append(gap)
            self.last, self.env = now, 1.0
        self.env *= 0.88
        bpm = 60.0 / (sum(self.ints) / len(self.ints)) if self.ints else 0.0
        return self.env, clamp01((bpm - 60) / 120.0)


def choose_capture(listing):
    """Pick an ALSA capture device from `arecord -l` text for the "auto" setting.

    Prefers a real audio interface over HDMI/video-capture dongles (MS2109...), falls
    back to the first capture card, and returns None when there is none.
    """
    cards = []
    for line in listing.splitlines():
        m = re.match(r"card\s+(\d+):\s+(\S+)\s+\[([^\]]*)\],\s+device\s+(\d+):", line.strip())
        if m:
            cards.append((m.group(1), m.group(2) + " " + m.group(3), m.group(4)))
    if not cards:
        return None
    for card, name, dev in cards:
        if not re.search(r"ms2109|hdmi|video|capture|camera|cam", name, re.I):
            return "plughw:%s,%s" % (card, dev)
    return "plughw:%s,%s" % (cards[0][0], cards[0][2])


def _audio_cmd(dev):
    if dev == "auto":
        try:
            listing = subprocess.run(["arecord", "-l"], capture_output=True, text=True, timeout=5).stdout
        except (OSError, subprocess.SubprocessError):
            listing = ""
        dev = choose_capture(listing) or "default"
    return ["arecord", "-q", "-f", "S16_LE", "-r", str(SR), "-c", "1", "-t", "raw"] + \
           ([] if dev in ("default", "", None) else ["-D", dev])


def audio_thread(sender, dev, pcm_socket=None):
    peak, smooth, beat = 0.05, {}, Beat()
    bank, tracker = BandBank(SR), BandTracker(8)
    publisher = PcmPublisher(pcm_socket) if pcm_socket else None
    while True:
        try:
            p = subprocess.Popen(_audio_cmd(dev), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            while True:
                raw = p.stdout.read(BLOCK * SAMPLE_BYTES)
                if len(raw) < BLOCK * SAMPLE_BYTES:
                    break
                if publisher is not None:
                    publisher.send(raw)
                x = [v / 32768.0 for v in struct.unpack("<%dh" % BLOCK, raw)]
                rms = math.sqrt(sum(v * v for v in x) / BLOCK)
                lv = band_levels(x)
                peak = max(peak * 0.999, rms, *lv.values(), 0.02)  # auto-gain with slow decay
                vals = {"rms": rms / peak, "level": rms / peak, **{k: v / peak for k, v in lv.items()}}
                for k, v in vals.items():  # fast attack, soft decay
                    smooth[k] = v if v > smooth.get(k, 0) else smooth.get(k, 0) * 0.8 + v * 0.2
                    sender.push("audio." + k, smooth[k])
                now = time.time()
                smoothed, onsets = tracker.feed(bank.process(x), now)
                for i, (v, o) in enumerate(zip(smoothed, onsets), 1):
                    sender.push("audio.b%d" % i, v)
                    sender.push("audio.o%d" % i, o)
                env, bpm = beat.feed(vals["bass"], now)
                sender.push("audio.beat", env)
                sender.push("audio.bpm", bpm)
        except Exception:
            pass
        time.sleep(1.0)


# ---------------- GPIO ----------------
def gpio_thread(sender, pins):
    while True:
        for pin in pins:
            try:
                out = subprocess.run(["pinctrl", "get", str(pin)], capture_output=True, text=True, timeout=1).stdout
                sender.push("gpio.%d" % pin, 1.0 if " hi " in out else 0.0)
            except Exception:
                pass
        time.sleep(0.05)


# ---------------- simulation ----------------
def simulate_thread(sender):
    t0 = time.time()
    while True:
        t = time.time() - t0
        beat = max(0.0, 1.0 - ((t * 2.0) % 1.0) * 3.0)
        for k, v in {"audio.bass": beat, "audio.mid": 0.5 + 0.4 * math.sin(t * 1.3),
                     "audio.high": 0.5 + 0.5 * math.sin(t * 3.1), "audio.rms": 0.4 + 0.3 * math.sin(t * 0.7) + beat * 0.3,
                     "audio.beat": beat, "midi.cc.1.1": 0.5 + 0.5 * math.sin(t * 0.5),
                     "midi.cc.1.2": 0.5 + 0.5 * math.sin(t * 0.8 + 1), "osc.fader1": 0.5 + 0.5 * math.cos(t * 1.1),
                     **{"audio.b%d" % i: 0.5 + 0.5 * math.sin(t * (0.6 + 0.35 * i) + i) for i in range(1, 9)},
                     **{"audio.o%d" % i: max(0.0, math.sin(t * (0.6 + 0.35 * i) + i)) ** 6 for i in range(1, 9)}}.items():
            sender.push(k, v)
        time.sleep(0.04)


# ---------------- Feedback (state -> MIDI/OSC) ----------------
def feedback_step(tracker, state, sent, midi_out=None, osc_out=None):
    """A step: what changed in the state returns to the controller. `sent` is Sender.sent (the last received)."""
    changes = tracker.changes(state, recent=dict(sent))
    midi, osc = feedback.messages(changes, midi=midi_out is not None, osc=osc_out is not None)
    if midi:
        midi_out.send(b"".join(midi))
    for m in osc:
        osc_out.send(m)
    for _, source, n in changes:
        sent[source] = n  # the controller is already there: it is not returned what it itself emits
    return changes


def feedback_thread(sender, midi_out, osc_out, period=0.1, is_launchpad=lambda: False):
    """Linked parameters back to motorized faders, knob rings and OSC. It reads the whole state (large), so it
    only runs for an explicitly chosen port or for OSC; a Launchpad is lit by pad_link instead."""
    tracker, base = feedback.Tracker(), sender.url.rsplit("/api/input", 1)[0]
    while True:
        try:
            out = None if is_launchpad() else midi_out
            if out is None and osc_out is None:
                tracker.reset()
            else:
                with urllib.request.urlopen(base + "/api/state", timeout=1) as r:
                    state = json.loads(r.read())
                feedback_step(tracker, state, sender.sent, out, osc_out)
        except Exception:
            tracker.reset()     # server down or restarted: everything is resent when returning
        time.sleep(period)


def selftest():
    ok = []
    def check(name, cond):
        ok.append(cond); print(("ok   " if cond else "FAIL ") + name)
    lst = (" Port    Client name                      Port name\n"
           "  0:0    System                           Timer\n"
           " 14:0    Midi Through                     Midi Through Port-0\n"
           " 32:0    UA-25                            UA-25 MIDI 1\n"
           "128:0    aseqdump                         aseqdump\n")
    check("puertos midi reales", puertos_midi(lst) == ["32:0"])
    r = parse_midi_line(" 20:0   Control change          0, controller 7, value 127")
    check("midi cc", r == ("midi.cc.1.7", 1.0))
    r = parse_midi_line(" 20:0   Note on                 9, note 36, velocity 64")
    check("midi note (canal 1-based)", r and r[0] == "midi.note.10.36" and abs(r[1] - 64 / 127) < 1e-9)
    check("midi note off", parse_midi_line(" 20:0   Note off                0, note 60, velocity 0") == ("midi.note.1.60", 0.0))
    r = parse_midi_line(" 20:0   Pitch bend              2, value -8192")
    check("midi pitch", r and r[0] == "midi.pitch.3" and r[1] == 0.0)
    check("midi noise", parse_midi_line("Waiting for data. Press Ctrl+C to end.") is None)
    msg = b"/fader/1\0\0\0\0" + b",f\0\0" + struct.pack(">f", 0.25)
    check("osc float", parse_osc(msg) == [("osc.fader.1", 0.25)])
    msg = b"/Mix/Bass\0\0\0" + b",i\0\0" + struct.pack(">i", 1)
    check("osc int + normalized name", parse_osc(msg) == [("osc.mix.bass", 1.0)])
    b = b"#bundle\0" + b"\0" * 8 + struct.pack(">i", len(msg)) + msg
    check("osc bundle", parse_osc(b) == [("osc.mix.bass", 1.0)])
    check("osc basura", parse_osc(b"hola") == [] and parse_osc(b"/x\0\0,") == [])
    t = [math.sin(2 * math.pi * 100 * i / SR) * 0.5 for i in range(BLOCK)]
    lv = band_levels(t); check("fft 100 Hz -> bass", lv["bass"] > 5 * max(lv["mid"], lv["high"]))
    t = [math.sin(2 * math.pi * 4000 * i / SR) * 0.5 for i in range(BLOCK)]
    lv = band_levels(t); check("fft 4 kHz -> high", lv["high"] > 5 * max(lv["bass"], lv["mid"]))
    global np
    saved, np = np, None
    t = [math.sin(2 * math.pi * 100 * i / SR) * 0.5 for i in range(BLOCK)]
    lv = band_levels(t); np = saved
    check("goertzel (no numpy) 100 Hz -> bass", lv["bass"] > 5 * max(lv["mid"], lv["high"]))
    check("valid model names", all(source_ok(s) for s in
          ("midi.cc.1.7", "midi.pitch.3", "audio.beat", "audio.bpm", "osc.mix.bass", "gpio.17")))
    return 0 if all(ok) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--midi", nargs="?", const="", default=None, metavar="PUERTO", help="aseqdump (opcional: cliente:puerto)")
    ap.add_argument("--audio", nargs="?", const="default", default=None, metavar="DEVICE")
    ap.add_argument("--osc", type=int, default=None, metavar="PUERTO_UDP")
    ap.add_argument("--gpio", default=None, metavar="N,N,...")
    ap.add_argument("--joystick", nargs="?", const="", default=None, metavar="/dev/input/jsN",
                    help="USB or Bluetooth gamepad via the joystick API -> pad.a.N / pad.b.N (default: first js device)")
    ap.add_argument("--artnet", type=int, default=None, metavar="UNIVERSE", help="listen for Art-Net (UDP 6454) -> dmx.1..512")
    ap.add_argument("--sacn", type=int, default=None, metavar="UNIVERSE", help="listen for sACN / E1.31 (UDP 5568) -> dmx.1..512")
    ap.add_argument("--adc", nargs="?", const="1:0x48", default=None, metavar="BUS:ADDR",
                    help="ADS1115 knobs/faders over I2C (default 1:0x48) -> adc.0..3")
    ap.add_argument("--midi-out", default=None, metavar="PORT",
                    help="lights: auto (a Launchpad, the default with --midi), off, or an amidi -l port, which also "
                         "gets the linked parameters back")
    ap.add_argument("--osc-out", default=None, metavar="HOST:PUERTO", help="emits /kuboshow/<parametro> via UDP")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--pcm-socket", help="Local socket for sharing captured PCM with the A/V output")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    s = Sender(a.url)
    jobs = []
    if a.simulate: jobs.append((simulate_thread, (s,)))
    if a.midi is not None: jobs.append((midi_thread, (s, a.midi or None)))
    if a.audio is not None: jobs.append((audio_thread, (s, a.audio, a.pcm_socket)))
    if a.osc: jobs.append((osc_thread, (s, a.osc)))
    if a.gpio: jobs.append((gpio_thread, (s, [int(p) for p in a.gpio.split(",")])))
    if a.joystick is not None: jobs.append((inputs_extra.joystick_thread, (s, a.joystick or None)))
    if a.artnet is not None: jobs.append((inputs_extra.dmx_thread, (s, "artnet", a.artnet)))
    if a.sacn is not None: jobs.append((inputs_extra.dmx_thread, (s, "sacn", a.sacn)))
    if a.adc is not None:
        bus, _, addr = a.adc.partition(":")
        try:
            jobs.append((adc_ads1115.ads_thread, (s, int(bus), int(addr or "0x48", 0))))
        except ValueError:
            ap.error("--adc expects BUS:ADDR, e.g. 1:0x48")
    out = a.midi_out or ("auto" if a.midi is not None else None)
    midi_out = feedback.MidiOut(out) if out and out not in ("auto", "off") else None
    link = None
    if out:
        link = pad_link.PadLink(a.url, s.headers, out)
        s.on_buttons = link.wake.set
        jobs.append((link.run, ()))
    osc_out = None
    if a.osc_out:
        host, _, port = a.osc_out.rpartition(":")
        if not host or not port.isdigit():
            ap.error("--osc-out espera HOST:PUERTO")
        osc_out = feedback.OscOut(host, int(port))
    if midi_out or osc_out:
        jobs.append((feedback_thread, (s, midi_out, osc_out, 0.1, link.is_launchpad if link else lambda: False)))
    if not jobs:
        ap.error("pick a source: --midi --audio --osc --gpio --joystick --artnet --sacn --adc --simulate")
    for f, args in jobs:
        threading.Thread(target=f, args=args, daemon=True).start()
    names = ["pads" if link and f == link.run else f.__name__.replace("_thread", "") for f, _ in jobs]
    print("hub -> %s  (%s)" % (s.url, ", ".join(names)), flush=True)
    if link:
        def leave(*_):
            link.close()
            sys.exit(0)
        signal.signal(signal.SIGTERM, leave)
    try:
        while True:
            time.sleep(5)
            if s.errors:
                print("warning: %d failed sends (is desk.py running?)" % s.errors, file=sys.stderr, flush=True); s.errors = 0
    except KeyboardInterrupt:
        if link:
            link.close()


if __name__ == "__main__":
    main()
