"""KuboShow Live Ableton Link bridge.

Usage:
    python -m live.shaderdesk.link_bridge --url http://127.0.0.1:8080 --lib /path/to/libabl_link.so

The official Ableton Link C extension (abl_link) is an optional dependency.
It must be built from github.com/Ableton/link (GPLv2+ or commercial license,
see their docs) as a shared library (e.g. extensions/abl_link). Link uses
UDP multicast on the LAN for peer discovery.

Importing this module does not load any library; call load_library() to do so.
"""

import argparse
import ctypes
import ctypes.util
import json
import os
import time
import urllib.request


class LinkUnavailable(RuntimeError):
    """Raised when the abl_link shared library cannot be loaded."""


class _AblLinkHandle(ctypes.Structure):
    _fields_ = [("impl", ctypes.c_void_p)]


class _AblLinkSessionState(ctypes.Structure):
    _fields_ = [("impl", ctypes.c_void_p)]


def load_library(path=None):
    """Load the abl_link shared library.

    Resolution order: explicit path, $KUBOSHOW_LINK_LIB, ctypes.util.find_library('abl_link').
    Raises LinkUnavailable with a clear message on failure.
    """
    if path is None:
        path = os.environ.get("KUBOSHOW_LINK_LIB")
    if path is None:
        path = ctypes.util.find_library("abl_link")
    if path is None:
        raise LinkUnavailable(
            "abl_link shared library not found. Build it from the Ableton/link "
            "repository (extensions/abl_link) and set KUBOSHOW_LINK_LIB or pass --lib."
        )
    try:
        return ctypes.CDLL(path)
    except OSError as exc:
        raise LinkUnavailable(
            f"Failed to load abl_link library at {path!r}: {exc}. "
            "Build it from the Ableton/link repository (extensions/abl_link)."
        ) from exc


class AblLink:
    """Thin wrapper around the abl_link C API via ctypes."""

    def __init__(self, lib, bpm=120.0, quantum=4.0):
        self._lib = lib
        self._bpm = bpm
        self._quantum = quantum
        self._link = None
        self._state = None

    def open(self):
        """Configure prototypes, create link and session state, enable Link."""
        lib = self._lib
        lib.abl_link_create.argtypes = [ctypes.c_double]
        lib.abl_link_create.restype = _AblLinkHandle
        lib.abl_link_destroy.argtypes = [_AblLinkHandle]
        lib.abl_link_destroy.restype = None
        lib.abl_link_enable.argtypes = [_AblLinkHandle, ctypes.c_bool]
        lib.abl_link_enable.restype = None
        lib.abl_link_num_peers.argtypes = [_AblLinkHandle]
        lib.abl_link_num_peers.restype = ctypes.c_uint64
        lib.abl_link_clock_micros.argtypes = [_AblLinkHandle]
        lib.abl_link_clock_micros.restype = ctypes.c_int64
        lib.abl_link_create_session_state.argtypes = []
        lib.abl_link_create_session_state.restype = _AblLinkSessionState
        lib.abl_link_destroy_session_state.argtypes = [_AblLinkSessionState]
        lib.abl_link_destroy_session_state.restype = None
        lib.abl_link_capture_app_session_state.argtypes = [_AblLinkHandle, _AblLinkSessionState]
        lib.abl_link_capture_app_session_state.restype = None
        lib.abl_link_tempo.argtypes = [_AblLinkSessionState]
        lib.abl_link_tempo.restype = ctypes.c_double
        lib.abl_link_beat_at_time.argtypes = [_AblLinkSessionState, ctypes.c_int64, ctypes.c_double]
        lib.abl_link_beat_at_time.restype = ctypes.c_double

        self._link = lib.abl_link_create(self._bpm)
        self._state = lib.abl_link_create_session_state()
        lib.abl_link_enable(self._link, True)

    def sample(self):
        """Capture the current Link session state.

        Returns a dict with keys 'bpm', 'beat', 'peers'.
        Raises RuntimeError if the link is not open.
        """
        if self._link is None:
            raise RuntimeError("link is not open")
        lib = self._lib
        micros = lib.abl_link_clock_micros(self._link)
        lib.abl_link_capture_app_session_state(self._link, self._state)
        bpm = float(lib.abl_link_tempo(self._state))
        beat = float(lib.abl_link_beat_at_time(self._state, micros, self._quantum))
        peers = int(lib.abl_link_num_peers(self._link))
        return {"bpm": bpm, "beat": beat, "peers": peers}

    def close(self):
        """Disable Link and free resources. Idempotent."""
        if self._link is None:
            return
        lib = self._lib
        lib.abl_link_enable(self._link, False)
        lib.abl_link_destroy_session_state(self._state)
        lib.abl_link_destroy(self._link)
        self._link = None
        self._state = None


class Poster:
    """POSTs a Link sample to the KuboShow Live API. Never raises."""

    def __init__(self, url, token=None):
        self._url = url.rstrip("/") + "/api/link"
        self._token = token

    def __call__(self, sample):
        try:
            data = json.dumps(sample).encode("utf-8")
            req = urllib.request.Request(self._url, data=data, method="POST")
            req.add_header("Content-Type", "application/json")
            if self._token:
                req.add_header("Authorization", f"Bearer {self._token}")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                return 200 <= resp.status < 300
        except Exception:
            return False


def run(source, post, rate=20.0, stop=None, sleep=time.sleep):
    """Sample from source and post until stop() returns True.

    A failing post never stops the loop.
    """
    while stop is None or not stop():
        try:
            sample = source.sample()
        except Exception:
            sleep(1.0 / rate)
            continue
        try:
            post(sample)
        except Exception:
            pass
        sleep(1.0 / rate)


def main(argv=None):
    parser = argparse.ArgumentParser(description="KuboShow Live Ableton Link bridge")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--lib", default=None)
    parser.add_argument("--quantum", type=float, default=4.0)
    parser.add_argument("--rate", type=float, default=20.0)
    args = parser.parse_args(argv)

    try:
        lib = load_library(args.lib)
    except LinkUnavailable as exc:
        print(f"error: {exc}")
        return 2

    link = AblLink(lib, quantum=args.quantum)
    link.open()
    token = os.environ.pop("KUBOSHOW_OPERATOR_TOKEN", "")
    poster = Poster(args.url, token=token or None)
    try:
        run(link, poster, rate=args.rate)
    except KeyboardInterrupt:
        pass
    finally:
        link.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
