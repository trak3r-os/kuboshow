#!/usr/bin/env python3
"""Simulated MIDI controller: injects CC, notes, and pitch bend into an ALSA port without hardware.

Generates a .mid (format 0, only stdlib) and plays it with `aplaymidi`. The typical destination is
`Midi Through` (14:0): the hub reads it with `hub.py --midi 14:0`, just like it would read a real UA-25.

Usage:
  python3 tools/midi_sim.py --lista                      # available output ports
  python3 tools/midi_sim.py --puerto 14:0 --demo         # CC, note, and pitch bend sweeps (~4 s)
  python3 tools/midi_sim.py --puerto 14:0 --cc 1:7:127   # a single event: channel:controller:value
  python3 tools/midi_sim.py --puerto 14:0 --nota 10:36:100  # channel:note:velocity (note on, then off)
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

TICKS = 480          # by black; at 120 BPM (default in SMF) there are 960 ticks per second
TICKS_POR_S = 960


def _vlq(n):
    """Variable length quantity of SMF."""
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def evento_cc(canal, controlador, valor):
    return bytes([0xB0 | ((canal - 1) & 0x0F), controlador & 0x7F, valor & 0x7F])


def evento_nota(canal, nota, velocidad, activa=True):
    return bytes([(0x90 if activa else 0x80) | ((canal - 1) & 0x0F), nota & 0x7F, velocidad & 0x7F])


def evento_pitch(canal, valor14):
    """value14: 0..16383, 8192 = center."""
    return bytes([0xE0 | ((canal - 1) & 0x0F), valor14 & 0x7F, (valor14 >> 7) & 0x7F])


def crear_mid(eventos, ruta):
    """events: list of (seconds, bytes_del_mensaje) in any order."""
    pista = bytearray()
    t_prev = 0
    for seg, msg in sorted(eventos, key=lambda e: e[0]):
        tick = int(round(seg * TICKS_POR_S))
        pista += _vlq(tick - t_prev) + msg
        t_prev = tick
    pista += _vlq(0) + b"\xff\x2f\x00"   # end of track
    with open(ruta, "wb") as fh:
        fh.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS))
        fh.write(b"MTrk" + struct.pack(">I", len(pista)) + bytes(pista))


def demo():
    """Four seconds of typical desk activity: faders, pads, and pitch wheel."""
    ev = []
    for i in range(41):                                   # CC1/7 goes up and CC1/1 goes down (faders)
        s = i * 0.1
        ev.append((s, evento_cc(1, 7, round(127 * i / 40))))
        ev.append((s, evento_cc(1, 1, round(127 * (1 - i / 40)))))
    for k, s in enumerate((0.5, 1.0, 1.5, 2.0, 2.5, 3.0)):  # pads of channel 10 (GM drum)
        nota = 36 + k % 3
        ev.append((s, evento_nota(10, nota, 60 + 10 * k)))
        ev.append((s + 0.2, evento_nota(10, nota, 0, activa=False)))
    for i in range(21):                                   # pitch bend from one end to the other
        ev.append((i * 0.2, evento_pitch(1, round(16383 * i / 20))))
    return ev


def puertos_escritura():
    r = subprocess.run(["aplaymidi", "-l"], capture_output=True, text=True, timeout=5)
    return r.stdout


def reproducir(eventos, puerto):
    """Writes the temporary .mid and sends it to `puerto` (client:port ALSA); waits for it to finish."""
    if not shutil.which("aplaymidi"):
        raise RuntimeError("missing aplaymidi (alsa-utils package)")
    with tempfile.TemporaryDirectory() as tmp:
        ruta = os.path.join(tmp, "sim.mid")
        crear_mid(eventos, ruta)
        r = subprocess.run(["aplaymidi", "-p", puerto, ruta], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise RuntimeError("aplaymidi failed: " + r.stderr.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default="14:0", help="client:ALSA destination port (default Midi Through)")
    ap.add_argument("--lista", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--cc", metavar="CHANNEL:CC:VALUE")
    ap.add_argument("--nota", metavar="CHANNEL:NOTE:VELOCITY")
    a = ap.parse_args()
    if a.lista:
        print(puertos_escritura(), end="")
        return 0
    ev = []
    if a.demo:
        ev += demo()
    if a.cc:
        c, n, v = (int(x) for x in a.cc.split(":"))
        ev.append((0.0, evento_cc(c, n, v)))
    if a.nota:
        c, n, v = (int(x) for x in a.nota.split(":"))
        ev += [(0.0, evento_nota(c, n, v)), (0.2, evento_nota(c, n, 0, activa=False))]
    if not ev:
        ap.error("indica --demo, --cc, --nota o --lista")
    reproducir(ev, a.puerto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
