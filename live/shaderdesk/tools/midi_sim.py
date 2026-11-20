#!/usr/bin/env python3
"""Controlador MIDI simulado: inyecta CC, notas y pitch bend en un puerto ALSA sin hardware.

Genera un .mid (formato 0, solo stdlib) y lo reproduce con `aplaymidi`. El destino típico es
`Midi Through` (14:0): el hub lo lee con `hub.py --midi 14:0`, igual que leería el UA-25 real.

Uso:
  python3 tools/midi_sim.py --lista                      # puertos de escritura disponibles
  python3 tools/midi_sim.py --puerto 14:0 --demo         # barridos de CC, notas y pitch bend (~4 s)
  python3 tools/midi_sim.py --puerto 14:0 --cc 1:7:127   # un solo evento: canal:controlador:valor
  python3 tools/midi_sim.py --puerto 14:0 --nota 10:36:100  # canal:nota:velocidad (note on, luego off)
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

TICKS = 480          # por negra; a 120 BPM (por defecto en SMF) son 960 ticks por segundo
TICKS_POR_S = 960


def _vlq(n):
    """Cantidad de longitud variable de SMF."""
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
    """valor14: 0..16383, 8192 = centro."""
    return bytes([0xE0 | ((canal - 1) & 0x0F), valor14 & 0x7F, (valor14 >> 7) & 0x7F])


def crear_mid(eventos, ruta):
    """eventos: lista de (segundos, bytes_del_mensaje) en cualquier orden."""
    pista = bytearray()
    t_prev = 0
    for seg, msg in sorted(eventos, key=lambda e: e[0]):
        tick = int(round(seg * TICKS_POR_S))
        pista += _vlq(tick - t_prev) + msg
        t_prev = tick
    pista += _vlq(0) + b"\xff\x2f\x00"   # fin de pista
    with open(ruta, "wb") as fh:
        fh.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, TICKS))
        fh.write(b"MTrk" + struct.pack(">I", len(pista)) + bytes(pista))


def demo():
    """Cuatro segundos de actividad típica de una mesa: faders, pads y pitch wheel."""
    ev = []
    for i in range(41):                                   # CC1/7 sube y CC1/1 baja (faders)
        s = i * 0.1
        ev.append((s, evento_cc(1, 7, round(127 * i / 40))))
        ev.append((s, evento_cc(1, 1, round(127 * (1 - i / 40)))))
    for k, s in enumerate((0.5, 1.0, 1.5, 2.0, 2.5, 3.0)):  # pads del canal 10 (batería GM)
        nota = 36 + k % 3
        ev.append((s, evento_nota(10, nota, 60 + 10 * k)))
        ev.append((s + 0.2, evento_nota(10, nota, 0, activa=False)))
    for i in range(21):                                   # pitch bend de un extremo a otro
        ev.append((i * 0.2, evento_pitch(1, round(16383 * i / 20))))
    return ev


def puertos_escritura():
    r = subprocess.run(["aplaymidi", "-l"], capture_output=True, text=True, timeout=5)
    return r.stdout


def reproducir(eventos, puerto):
    """Escribe el .mid temporal y lo envía a `puerto` (cliente:puerto ALSA); espera a que acabe."""
    if not shutil.which("aplaymidi"):
        raise RuntimeError("falta aplaymidi (paquete alsa-utils)")
    with tempfile.TemporaryDirectory() as tmp:
        ruta = os.path.join(tmp, "sim.mid")
        crear_mid(eventos, ruta)
        r = subprocess.run(["aplaymidi", "-p", puerto, ruta], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise RuntimeError("aplaymidi falló: " + r.stderr.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto", default="14:0", help="cliente:puerto ALSA de destino (por defecto Midi Through)")
    ap.add_argument("--lista", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--cc", metavar="CANAL:CC:VALOR")
    ap.add_argument("--nota", metavar="CANAL:NOTA:VELOCIDAD")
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
