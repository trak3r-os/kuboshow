#!/usr/bin/env python3
"""Presenta el acceso de operador como QR, solo en el equipo que lo ejecuta."""
import argparse
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from operator_access import Access, _read_token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="dirección de la Mesa accesible desde el móvil")
    parser.add_argument("token_file", type=Path)
    parser.add_argument("--output", type=Path, help="guarda un PNG en vez de dibujar en el terminal")
    args = parser.parse_args()
    try:
        import qrcode
    except ImportError:
        parser.error("Esta herramienta opcional necesita el paquete qrcode")
    url = urlsplit(args.url)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.fragment:
        parser.error("Usa una URL HTTP(S) sin credenciales ni fragmento")
    token = Access(_read_token(args.token_file)).token
    target = urlunsplit(url._replace(fragment=urlencode({"operator": token})))
    qr = qrcode.QRCode(border=4)
    qr.add_data(target)
    if args.output:
        qr.make_image().save(args.output)
    else:
        qr.print_ascii(invert=True)


if __name__ == "__main__":
    main()
