"""KuboShow feedback: reverse bindings to MIDI/OSC controllers (stdlib only)."""

import fcntl
import math
import os
import re
import socket
import struct
import subprocess

DEVNULL = subprocess.DEVNULL


def _clamp01(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(v) or math.isinf(v):
        return 0.0
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def encode_midi(source, v):
    if not isinstance(source, str):
        return None
    parts = source.split(".")
    if len(parts) < 2 or parts[0] != "midi":
        return None
    kind = parts[1]
    v = _clamp01(v)
    try:
        if kind == "cc":
            if len(parts) != 4:
                return None
            ch = int(parts[2]); n = int(parts[3])
            if not (1 <= ch <= 16 and 0 <= n <= 127):
                return None
            return bytes([0xB0 | (ch - 1), n, round(v * 127)])
        if kind == "note":
            if len(parts) != 4:
                return None
            ch = int(parts[2]); n = int(parts[3])
            if not (1 <= ch <= 16 and 0 <= n <= 127):
                return None
            vel = round(v * 127)
            if vel == 0:
                return bytes([0x80 | (ch - 1), n, 0])
            return bytes([0x90 | (ch - 1), n, vel])
        if kind == "pitch":
            if len(parts) != 3:
                return None
            ch = int(parts[2])
            if not (1 <= ch <= 16):
                return None
            val = round(v * 16383)
            lsb = val & 0x7F
            msb = (val >> 7) & 0x7F
            return bytes([0xE0 | (ch - 1), lsb, msb])
    except (ValueError, TypeError):
        return None
    return None


def _osc_pad(b):
    pad = (-len(b)) % 4
    return b + b"\0" * pad


def encode_osc(address, v):
    if not isinstance(address, str) or not address.startswith("/"):
        return None
    for ch in address:
        if ch == " " or not (32 <= ord(ch) <= 126):
            return None
    v = _clamp01(v)
    addr = _osc_pad(address.encode("ascii") + b"\0")
    typetag = _osc_pad(b",f\0")
    payload = struct.pack(">f", v)
    return addr + typetag + payload


def normalize(binding, spec, value):
    if not isinstance(binding, dict):
        return 0.0
    btype = spec.get("type") if isinstance(spec, dict) else None
    low = binding.get("low", 0.0)
    high = binding.get("high", 1.0)
    if btype in ("bool", "enum"):
        return 1.0 if value == high else 0.0
    if btype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return 0.0
        try:
            low = float(low); high = float(high); value = float(value)
        except (TypeError, ValueError):
            return 0.0
        if low == high:
            return 0.0
        n = (value - low) / (high - low)
        if n < 0.0:
            return 0.0
        if n > 1.0:
            return 1.0
        return n
    return 0.0


class Tracker:
    def __init__(self, eps=0.004):
        self.eps = eps
        self._last = {}

    def reset(self):
        self._last.clear()

    def changes(self, state, recent=None):
        try:
            if not isinstance(state, dict):
                return []
            show = state.get("show")
            if not isinstance(show, dict):
                return []
            bindings = show.get("bindings")
            if not isinstance(bindings, list):
                return []
            values = state.get("values") or {}
            output_values = state.get("outputValues") or {}
            schema = state.get("schema") or {}
            output_schema = state.get("outputSchema") or {}
            if not isinstance(values, dict) or not isinstance(output_values, dict):
                return []
            if not isinstance(schema, dict) or not isinstance(output_schema, dict):
                return []
            recent = recent if isinstance(recent, dict) else {}
            out = []
            seen = set()
            for b in bindings:
                if not isinstance(b, dict):
                    continue
                source = b.get("source")
                param = b.get("param")
                if not isinstance(source, str) or not isinstance(param, str):
                    continue
                if not (source.startswith("midi.") or source.startswith("osc.")):
                    continue
                if param in values:
                    value = values[param]
                    spec = schema.get(param)
                elif param in output_values:
                    value = output_values[param]
                    spec = output_schema.get(param)
                else:
                    continue
                if not isinstance(spec, dict):
                    continue
                n = normalize(b, spec, value)
                key = (param, source)
                seen.add(key)
                last = self._last.get(key)
                if last is None or abs(n - last) > self.eps:
                    rv = recent.get(source)
                    if rv is not None and abs(n - rv) <= self.eps:
                        self._last[key] = n
                        continue
                    self._last[key] = n
                    out.append((param, source, n))
                # else: do not emit, and DO NOT update _last (compare with the last SENT)
            for key in self._last.keys() - seen:  # bindings that no longer exist
                del self._last[key]
            return out
        except Exception:
            return []


class LedTracker:
    """Launchpad-style pad LEDs: diffs state["launchpad"] and returns the raw MIDI that makes the device match it."""

    def __init__(self):
        self._last = None
        self._init = None

    def reset(self):
        self._last = self._init = None

    def messages(self, state):
        try:
            pads = state.get("launchpad") if isinstance(state, dict) else None
            if not isinstance(pads, dict) or not isinstance(pads.get("leds"), dict):
                return []
            out = []
            init = pads.get("init") or ""
            if init != self._init:  # first sight, or the model changed: (re)enter the device's pad mode
                self._init = init
                self._last = None
                if init:
                    out.append(bytes.fromhex(init))
            leds = {k: v for k, v in pads["leds"].items() if isinstance(v, int) and 0 <= v <= 127}
            last = self._last or {}
            for source in sorted(last.keys() - leds.keys()):  # pad removed from the map: switch it off
                m = encode_midi(source, 0.0)
                if m is not None:
                    out.append(m)
            for source, velocity in sorted(leds.items()):
                if last.get(source) != velocity:
                    m = encode_midi(source, velocity / 127.0)
                    if m is not None:
                        out.append(m)
            self._last = leds
            return out
        except Exception:
            return []


def messages(changes, midi=True, osc=True):
    midi_msgs = []
    osc_msgs = []
    seen_params = set()
    for c in changes or []:
        try:
            param, source, n = c
        except (TypeError, ValueError):
            continue
        if midi and isinstance(source, str) and source.startswith("midi."):
            m = encode_midi(source, n)
            if m is not None:
                midi_msgs.append(m)
        if osc and isinstance(param, str) and param not in seen_params:
            addr = "/kuboshow/" + param.replace(".", "/")
            m = encode_osc(addr, n)
            if m is not None:
                osc_msgs.append(m)
                seen_params.add(param)
    return midi_msgs, osc_msgs


class OscOut:
    def __init__(self, host, port, sock=None):
        self.host = host
        self.port = port
        self.sock = sock if sock is not None else socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.errors = 0

    def send(self, data):
        try:
            self.sock.sendto(data, (self.host, self.port))
        except Exception:
            self.errors += 1


# From <sound/asound.h>: _IOW('U', 0x42, int) on the card's control device and _IOR('W', 0x01, 268 bytes) on the
# raw MIDI device (struct snd_rawmidi_info: device, subdevice, stream, ...).
_PREFER_SUBDEVICE = 0x40045542
_RAWMIDI_INFO = 0x810C5701
_HW_PORT = re.compile(r"^hw:(\d+)(?:,(\d+)(?:,(\d+))?)?$")


def rawmidi_path(port, dev="/dev/snd"):
    """The device node behind hw:C[,D[,S]], or None for any other kind of port name."""
    m = _HW_PORT.match(str(port or ""))
    return "%s/midiC%sD%s" % (dev, m.group(1), m.group(2) or "0") if m else None


def open_rawmidi(port, dev="/dev/snd", open_=os.open, ioctl=fcntl.ioctl, close=os.close, blocking=os.set_blocking):
    """A write descriptor for hw:C,D,S, or None when it cannot be had (the caller then runs amidi).

    All subdevices share one node. As alsa-lib does, the wanted one is named through the card's control device,
    which the kernel matches by process, and then checked: the DAW and MIDI ports of a Launchpad differ only in it.
    """
    path = rawmidi_path(port, dev)
    if path is None:
        return None
    card, _, subdevice = _HW_PORT.match(port).groups()
    control = fd = None
    try:
        if subdevice is not None:
            control = open_("%s/controlC%s" % (dev, card), os.O_RDONLY)
            ioctl(control, _PREFER_SUBDEVICE, struct.pack("i", int(subdevice)))
        fd = open_(path, os.O_WRONLY | os.O_NONBLOCK)     # non-blocking: a busy port must not hang the open
        if subdevice is not None:
            info = bytearray(268)                           # stream 0 = output
            ioctl(fd, _RAWMIDI_INFO, info)
            if struct.unpack_from("I", info, 4)[0] != int(subdevice):
                raise OSError("opened another subdevice")
        blocking(fd, True)
        ready, fd = fd, None
        return ready
    except OSError:
        return None
    finally:
        for leftover in (control, fd):
            if leftover is not None:
                close(leftover)


class MidiOut:
    """Raw MIDI to a port: written straight to its device node, or through one `amidi` process per burst."""

    def __init__(self, port, run=subprocess.run, opener=open_rawmidi, write=os.write, close=os.close):
        self.port = port
        self.run = run
        self.errors = 0
        self.failed = False     # the device stopped taking data: whoever owns this should look for it again
        self._opener, self._write, self._close = opener, write, close
        self._fd = None

    def send(self, data):
        if not self.port:
            return
        if self._fd is None and self._opener is not None:
            self._fd = self._opener(self.port)
        if self._fd is not None:
            try:
                view = memoryview(data)
                while view:
                    view = view[self._write(self._fd, view):]
                self.failed = False
            except OSError:
                self.close()
                self.errors += 1
                self.failed = True
            return
        try:
            cmd = ["amidi", "-p", self.port, "-S", " ".join("%02X" % b for b in data)]
            done = self.run(cmd, stdout=DEVNULL, stderr=DEVNULL, timeout=1)
            self.failed = getattr(done, "returncode", 0) not in (0, None)
            self.errors += self.failed
        except Exception:
            self.errors += 1
            self.failed = True

    def close(self):
        if self._fd is not None:
            try:
                self._close(self._fd)
            except OSError:
                pass
            self._fd = None
