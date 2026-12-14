"""Direct MP4 downloads. Validate and pin each HTTPS destination before connecting."""
import ipaddress
import re
import socket
import ssl
import time
from contextlib import closing, contextmanager
from http.client import HTTPSConnection, HTTPException
from urllib.parse import unquote, urljoin, urlsplit

_INVALID = "Use a public HTTPS link to an MP4 file."
_FAILED = "Could not download the clip. Check the link and the desk's internet connection."


def _validate_url(url):
    if (not isinstance(url, str) or not 1 <= len(url) <= 4096 or not url.isascii()
            or not url.isprintable() or " " in url or "\\" in url):
        raise ValueError(_INVALID)
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
    except ValueError:
        raise ValueError(_INVALID) from None
    if (parts.scheme != "https" or not host or parts.username is not None or port not in (443, None)
            or not re.fullmatch(r"[a-z0-9.:-]{1,253}", host)):
        raise ValueError(_INVALID)
    return parts


def clip_name(url):
    path = unquote(_validate_url(url).path.rsplit("/", 1)[-1])
    stem = re.sub(r"(?i)\.mp4$", "", path)
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "-", stem).strip("._-")[:104]
    return (stem or "clip") + ".mp4"


def _addresses(host):
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses:
        raise ValueError(_FAILED)
    for family, _, _, _, address in addresses:
        ip = ipaddress.ip_address(address[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
                or ip.is_link_local or ip.is_unspecified
                or (ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip.is_site_local))):
            raise ValueError(_INVALID)
    return addresses


@contextmanager
def _response(parts, deadline):
    host = parts.hostname
    ctx = ssl.create_default_context()
    # Keep the original hostname for both TLS and Host. Connect to the checked
    # sockaddr directly so DNS cannot change between validation and the GET.
    with closing(HTTPSConnection(host, port=443, context=ctx, timeout=10)) as conn:
        for family, kind, proto, _, addr in _addresses(host):
            if time.monotonic() >= deadline:
                raise TimeoutError
            with socket.socket(family, kind, proto) as raw:
                raw.settimeout(10)
                try:
                    raw.connect(addr)
                except OSError:
                    continue
                conn.sock = ctx.wrap_socket(raw, server_hostname=host)
                break
        if conn.sock is None:
            raise OSError
        target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
        conn.request("GET", target, headers={"Accept": "video/mp4, application/octet-stream", "Connection": "close"})
        with conn.getresponse() as response:
            yield response


def _length(response):
    mime = response.getheader("Content-Type", "").partition(";")[0].strip().lower()
    if mime not in ("video/mp4", "application/mp4", "application/octet-stream", ""):
        raise ValueError("This link does not return an MP4. Use the direct file link.")
    if response.getheader("Content-Encoding", "identity").lower() != "identity":
        raise ValueError("The server returned a compressed response.")
    length = response.getheader("Content-Length")
    transfer = response.getheader("Transfer-Encoding", "").lower()
    if transfer and (transfer != "chunked" or length is not None):
        raise ValueError(_FAILED)
    if length is None:
        return None
    if not re.fullmatch(r"[0-9]{1,18}", length):
        raise ValueError(_FAILED)
    return int(length)


@contextmanager
def open_clip(url):
    deadline = time.monotonic() + 300
    try:
        for hop in range(4):
            parts = _validate_url(url)
            with _response(parts, deadline) as response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.getheader("Location")
                    if not location or hop == 3:
                        raise ValueError("Too many redirects. Use the direct MP4 link.")
                    try:
                        url = urljoin(url, location)
                    except ValueError:
                        raise ValueError(_INVALID) from None
                    continue
                if response.status != 200:
                    raise ValueError("The video server did not return a file. Check link access.")
                yield response, _length(response), deadline
                return
    except (HTTPException, OSError, UnicodeError, OverflowError):
        raise ValueError(_FAILED) from None
