"""Machine IPv4 address discovery and KuboShow desk URL helpers (stdlib only)."""

import ipaddress
import os
import socket
import subprocess
import time


_VIRTUAL = ("docker", "br-", "veth", "virbr", "vboxnet", "lxc", "cni", "flannel", "kube")
MAX_BANNER_URLS = 4


def parse_ip_addr(text):
    """Parse `ip -4 -o addr show` output into [{'iface': ..., 'ip': ...}].

    Skips loopback, link-local (169.254.x.x), and invalid IPv4 addresses.
    Returns [] for None or garbage input.
    """
    if not text:
        return []
    result = []
    for line in text.splitlines():
        tokens = line.split()
        if "inet" not in tokens:
            continue
        idx = tokens.index("inet")
        if idx == 0 or idx + 1 >= len(tokens):
            continue
        iface = tokens[idx - 1]
        addr = tokens[idx + 1].split("/", 1)[0]
        if iface == "lo" or iface.startswith(_VIRTUAL):
            continue
        try:
            ip = ipaddress.IPv4Address(addr)
        except (ipaddress.AddressValueError, ValueError):
            continue
        if ip.is_link_local:
            continue
        result.append({"iface": iface, "ip": str(ip)})
    return result


def classify(iface, ip):
    """Classify an interface/address as cable, hotspot, wifi, or other."""
    name = (iface or "").lower()
    if name.startswith("eth") or name.startswith("en"):
        return "cable"
    if name.startswith("wlan") or name.startswith("wl"):
        if (ip or "").startswith("10.42.0."):
            return "hotspot"
        return "wifi"
    return "other"


def build_urls(addrs, port):
    """Build ordered, de-duplicated URL dicts: hotspot, cable, wifi, other."""
    order = ["hotspot", "cable", "wifi", "other"]
    buckets = {k: [] for k in order}
    seen = set()
    for a in addrs or []:
        ip = a.get("ip")
        if not ip or ip in seen:
            continue
        seen.add(ip)
        kind = classify(a.get("iface"), ip)
        buckets[kind].append({
            "kind": kind,
            "iface": a.get("iface"),
            "ip": ip,
            "url": f"http://{ip}:{port}",
        })
    return [u for k in order for u in buckets[k]]


def mdns_name(hostname, running):
    """`host.local` when avahi answers for this machine's plain hostname, else None."""
    name = (hostname or "").strip().lower()
    if not running or not name or "." in name or name == "localhost":
        return None
    return name + ".local"


def _hostname():
    try:
        return socket.gethostname()
    except OSError:
        return ""


def _avahi_running():
    return os.path.exists("/run/avahi-daemon/pid")


def banner_lines(urls):
    """Return banner text lines: title plus one labeled line per URL."""
    labels = {"cable": "Cable", "wifi": "Wi-Fi", "hotspot": "Hotspot", "other": "Other", "name": "Name"}
    if not urls:
        return ["KuboShow desk", "No addresses found"]
    lines = ["KuboShow desk"]
    for u in urls:
        lines.append(f"{labels[u['kind']]:<8} {u['url']}")
    return lines


def _default_runner():
    """Run `ip -4 -o addr show` with a 2 s timeout; return stdout or ''."""
    try:
        out = subprocess.run(
            ["ip", "-4", "-o", "addr", "show"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        return out.stdout
    except Exception:
        return ""


class NetInfo:
    """Cached IPv4 snapshot and banner lines for the KuboShow desk."""

    def __init__(self, port, runner=None, clock=time.monotonic, ttl=5.0, hostname=_hostname, mdns=_avahi_running):
        self.port = port
        self.hostname = hostname
        self.mdns = mdns
        self.runner = runner or _default_runner
        self.clock = clock
        self.ttl = ttl
        self._cache = None
        self._cached_at = None

    def snapshot(self):
        """Return {'urls': [...]} cached for ttl seconds; never raises."""
        now = self.clock()
        if self._cache is not None and self._cached_at is not None and now - self._cached_at < self.ttl:
            return self._cache
        try:
            text = self.runner()
        except Exception:
            text = ""
        urls = build_urls(parse_ip_addr(text), self.port)
        try:
            name = mdns_name(self.hostname(), self.mdns()) if urls else None
        except Exception:
            name = None
        if name:
            urls.append({"kind": "name", "iface": None, "ip": None, "url": f"http://{name}:{self.port}"})
        self._cache = {"urls": urls}
        self._cached_at = now
        return self._cache

    def lines(self):
        """Return banner lines: up to MAX_BANNER_URLS addresses, then the .local name if there is one."""
        urls = self.snapshot()["urls"]
        addresses = [u for u in urls if u["kind"] != "name"][:MAX_BANNER_URLS]
        return banner_lines(addresses + [u for u in urls if u["kind"] == "name"])

    def qr_url(self):
        """The address the banner's QR code opens: the first IP URL (phones resolve it more reliably than .local)."""
        for url in self.snapshot()["urls"]:
            if url["kind"] != "name":
                return url["url"]
        return None


class Banner:
    """Time-based visibility flag with explicit override."""

    def __init__(self, seconds=90, clock=time.monotonic):
        self.clock = clock
        self.deadline = clock() + seconds
        self._explicit = None

    def visible(self):
        """True until the deadline; explicit set(True) stays visible until set(False)."""
        if self._explicit is not None:
            return self._explicit
        return self.clock() < self.deadline

    def set(self, flag):
        """Explicitly show/hide the banner."""
        self._explicit = bool(flag)

    def state(self):
        """Return {'visible': bool}."""
        return {"visible": self.visible()}
