"""QR matrix for the banner. Needs the optional `qrcode` package; without it the banner simply has no QR."""


def qr_matrix(url):
    """Square list of lists of bools (True = dark module, no quiet zone), or None if it cannot be made."""
    if not url:
        return None
    try:
        import qrcode
        code = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_L)
        code.add_data(url)
        code.make(fit=True)
        return [[bool(cell) for cell in row] for row in code.get_matrix()]
    except Exception:
        return None
