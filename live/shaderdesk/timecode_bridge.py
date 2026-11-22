"""KuboShow Live timecode bridge.

Usage:
    python3 timecode_bridge.py --url http://127.0.0.1:8080 --port 9100

This module listens for OSC timecode messages over UDP and forwards them to the
KuboShow Live HTTP API.

Documented HTTP alternative (no bridge required):
    POST /api/timecode
    Headers: Authorization: Bearer <operator token>
    Body: {"seconds": 12.5, "running": true}
"""

import argparse
import json
import math
import os
import socket
import struct
import sys
import threading
import time
import urllib.request


def parse_timecode_osc(data: bytes) -> list[dict]:
    """Parse OSC data and return a list of timecode samples.

    Returns a list of dicts with keys 'seconds' (float) and 'running' (bool).
    Only messages addressed to '/kuboshow/timecode' are processed.
    Bundles are walked recursively. Invalid or truncated data yields an empty list.
    """
    if not data:
        return []

    try:
        if data.startswith(b"#bundle"):
            # Skip the 4-byte bundle marker and 8-byte timestamp
            pos = 12
            samples = []
            while pos + 4 <= len(data):
                size = struct.unpack_from(">i", data, pos)[0]
                pos += 4
                if pos + size > len(data):
                    break
                child_data = data[pos:pos + size]
                samples.extend(parse_timecode_osc(child_data))
                pos += size
            return samples

        # Parse a single OSC message
        # Address tag (null-terminated string, padded to 4 bytes)
        null_idx = data.find(b"\0")
        if null_idx == -1:
            return []
        address = data[:null_idx].decode("ascii", errors="ignore")

        pos = null_idx + 1
        # Pad address to 4-byte boundary
        while pos % 4 != 0 and pos < len(data):
            pos += 1

        if address != "/kuboshow/timecode":
            return []

        # Argument types (null-terminated string, padded to 4 bytes)
        if pos >= len(data):
            return []
        null_idx = data.find(b"\0", pos)
        if null_idx == -1:
            return []
        type_string = data[pos:null_idx].decode("ascii", errors="ignore")

        pos = null_idx + 1
        # Pad type string to 4-byte boundary
        while pos % 4 != 0 and pos < len(data):
            pos += 1

        # Parse arguments based on type string
        # First char is always ','
        if not type_string.startswith(","):
            return []

        tags = type_string[1:]
        if not tags:
            return []

        seconds = None
        running = True  # Default to true

        for i, tag in enumerate(tags):
            if tag == "T":
                if i == 0:
                    # First arg is running? Unlikely, but handle it. Actually spec says args are (seconds) or (seconds, running).
                    # So first arg should be seconds. If first is T/F, it's invalid per spec "args (seconds) or (seconds, running)".
                    # But let's look at test: message("/kuboshow/timecode", "T") -> []
                    # So if first tag is T, it's not seconds. Return empty.
                    return []
                else:
                    running = True
            elif tag == "F":
                if i == 0:
                    return []
                else:
                    running = False
            elif tag in ("f", "d", "i", "h"):
                if i == 0:
                    # Parse seconds
                    if tag == "f":
                        if pos + 4 > len(data):
                            return []
                        seconds = struct.unpack_from(">f", data, pos)[0]
                        pos += 4
                    elif tag == "d":
                        if pos + 8 > len(data):
                            return []
                        seconds = struct.unpack_from(">d", data, pos)[0]
                        pos += 8
                    elif tag == "i":
                        if pos + 4 > len(data):
                            return []
                        seconds = float(struct.unpack_from(">i", data, pos)[0])
                        pos += 4
                    elif tag == "h":
                        if pos + 8 > len(data):
                            return []
                        seconds = float(struct.unpack_from(">q", data, pos)[0])
                        pos += 8

                    # Validate seconds
                    if seconds is None or not math.isfinite(seconds) or seconds < 0:
                        return []

                elif i == 1:
                    # Parse running
                    if tag in ("i", "f"):
                        if tag == "i":
                            if pos + 4 > len(data):
                                return []
                            val = struct.unpack_from(">i", data, pos)[0]
                            pos += 4
                        else:
                            if pos + 4 > len(data):
                                return []
                            val = struct.unpack_from(">f", data, pos)[0]
                            pos += 4
                        running = val != 0
                    # If tag is T/F, handled above. If other, ignore? Spec says running may be T, F, i or f.
                    # If it's something else, we might just ignore or fail. Let's assume valid tags only.

            else:
                # Unknown tag, stop parsing
                break

        if seconds is None:
            return []

        return [{"seconds": seconds, "running": running}]

    except Exception:
        return []


class TimecodeReceiver:
    """Receives OSC timecode messages over UDP and forwards them via a callback."""

    def __init__(self, post, host="127.0.0.1", port=0):
        self._post = post
        self._host = host
        self._port = port
        self._socket = None
        self._thread = None
        self._stop_event = threading.Event()

    @property
    def port(self):
        """Returns the bound port."""
        if self._socket:
            return self._socket.getsockname()[1]
        return self._port

    def start(self):
        """Starts the receiver thread."""
        self._stop_event.clear()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._socket.bind((self._host, self._port))
        self._socket.settimeout(0.2)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        """Stops the receiver thread and closes the socket."""
        self._stop_event.set()
        if self._thread:
            self._thread.join()
            self._thread = None
        if self._socket:
            try:
                self._socket.close()
            except Exception:
                pass
            self._socket = None

    def _run(self):
        """Main loop for the receiver thread."""
        while not self._stop_event.is_set():
            try:
                data, _ = self._socket.recvfrom(4096)
                samples = parse_timecode_osc(data)
                for sample in samples:
                    try:
                        self._post(sample)
                    except Exception:
                        pass
            except socket.timeout:
                continue
            except Exception:
                break


def post_timecode(url, sample, token=""):
    """POSTs a timecode sample to the KuboShow Live API.

    Returns True on success, False otherwise. Never raises.
    """
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    payload = json.dumps(sample).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=1.0) as response:
            return 200 <= response.status < 300
    except Exception:
        return False


def main(argv=None):
    """Main entry point for the timecode bridge script."""
    parser = argparse.ArgumentParser(description="KuboShow Live timecode bridge")
    parser.add_argument("--url", required=True, help="Base URL of the KuboShow Live server")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind UDP socket to")
    parser.add_argument("--port", type=int, default=9100, help="Port to listen on for OSC")
    args = parser.parse_args(argv)

    url = args.url.rstrip("/") + "/api/timecode"
    token = os.environ.pop("KUBOSHOW_OPERATOR_TOKEN", "")

    def post(sample):
        return post_timecode(url, sample, token=token)

    receiver = TimecodeReceiver(post, host=args.host, port=args.port)
    receiver.start()
    print(f"Timecode bridge listening on {args.host}:{receiver.port}")

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        receiver.stop()


if __name__ == "__main__":
    main()
