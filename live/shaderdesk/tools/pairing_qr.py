#!/usr/bin/env python3
"""Presents the operator access as QR, only on the machine that runs it."""
import argparse
import sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from operator_access import Access, _read_token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Desk address accessible from the mobile")
    parser.add_argument("token_file", type=Path)
    parser.add_argument("--output", type=Path, help="saves a PNG instead of drawing in the terminal")
    args = parser.parse_args()
    try:
        import qrcode
    except ImportError:
        parser.error("This optional tool requires the qrcode package")
    url = urlsplit(args.url)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.fragment:
        parser.error("Uses an HTTP(S) URL without credentials or fragment")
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
