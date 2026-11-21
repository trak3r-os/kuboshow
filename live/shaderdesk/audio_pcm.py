"""Shared format for the audio hub's local PCM feed."""

import os
import socket

RATE = 22050
BLOCK = 1024
SAMPLE_BYTES = 2


class PcmPublisher:
    def __init__(self, path):
        self.path = path
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.socket.setblocking(False)

    def send(self, block):
        if os.path.exists(self.path):
            try:
                self.socket.sendto(block, self.path)
            except OSError:
                pass  # Export can stop or fall behind without interrupting audio analysis.
