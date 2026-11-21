"""Exercise both A/V destinations with real FFmpeg and the hub's PCM format."""

import json
import math
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path

from audio_pcm import BLOCK, PcmPublisher, RATE
from av_output import AVOutput


class AVOutputTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = AVOutput(directory.name)
        self.addCleanup(self.output.close)

    def test_start_validates_source_audio_and_receiver(self):
        with self.assertRaisesRegex(ValueError, "active renderer"):
            self.output.start({"record": True}, audio_enabled=False)
        self.output.set_source(320, 180, 1)
        self.output.ffmpeg = "/test/ffmpeg"
        with self.assertRaisesRegex(ValueError, "Enable the audio input"):
            self.output.start({"record": True, "audio": True}, audio_enabled=False)
        with self.assertRaisesRegex(ValueError, "receiver"):
            self.output.start({"stream": True, "host": "udp://localhost", "port": 5000}, audio_enabled=False)
        self.assertEqual(self.output.status()["output"], 2)
        self.assertEqual(self.output.status()["phase"], "idle")

    def test_missing_custom_folder_is_reported_and_left_absent(self):
        self.output.directory /= "missing-share"
        self.output.ffmpeg = "/test/ffmpeg"
        self.output.set_source(320, 180, 0)
        self.output.start({"record": True}, audio_enabled=False)
        self.output.capture(lambda size: b"\0" * (size[0] * size[1] * 4))
        self.output._session.thread.join(timeout=2)
        status = self.output.status()
        self.assertEqual(status["phase"], "error", status)
        self.assertIn("Recording folder is unavailable", status["error"])
        self.assertFalse(self.output.directory.exists())

    def test_record_and_stream_the_same_video_and_audio(self):
        ffprobe = shutil.which("ffprobe")
        if not (self.output.ffmpeg and ffprobe):
            self.skipTest("FFmpeg and ffprobe are required")
        encoders = subprocess.check_output([self.output.ffmpeg, "-hide_banner", "-encoders"], text=True)
        if "libx264" not in encoders:
            self.skipTest("libx264 is required for the software test")

        self.output.set_source(160, 90, 0)
        receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(receiver.close)
        receiver.bind(("127.0.0.1", 0))
        receiver.settimeout(.05)
        packets = bytearray()
        received = threading.Event()

        def receive():
            while True:
                try:
                    packets.extend(receiver.recv(65536))
                except TimeoutError:
                    if received.is_set():
                        return

        thread = threading.Thread(target=receive)
        thread.start()
        publisher = PcmPublisher(self.output.pcm_socket)
        self.addCleanup(publisher.socket.close)
        try:
            self.output.start({"record": True, "stream": True, "host": "127.0.0.1",
                               "port": receiver.getsockname()[1], "encoder": "software"}, audio_enabled=True)
            with self.assertRaisesRegex(ValueError, "already active"):
                self.output.start({"record": True}, audio_enabled=True)
            frame = bytes((20, 140, 80, 255)) * (160 * 90)
            tone = struct.pack(f"<{RATE}h", *(int(10000 * math.sin(2 * math.pi * 440 * sample / RATE))
                                               for sample in range(RATE)))
            cycle = tone * 2
            now = next_audio = time.monotonic()
            end = now + 2.5
            offset = 0
            while now < end and self.output.status()["phase"] != "error":
                self.output.capture(lambda size: frame)
                if now >= next_audio:
                    chunk = cycle[offset:offset + BLOCK * 2]
                    publisher.send(chunk)
                    offset = (offset + BLOCK * 2) % len(tone)
                    next_audio += BLOCK / RATE
                time.sleep(.004)
                now = time.monotonic()
            self.output.stop()
            deadline = time.monotonic() + 5
            while self.output.status()["phase"] == "stopping" and time.monotonic() < deadline:
                time.sleep(.01)
        finally:
            received.set()
            thread.join(timeout=1)
        status = self.output.status()
        self.assertEqual(status["phase"], "idle", status)
        path = Path(status["directory"], status["file"])
        recording = path.read_bytes()
        self.assertGreater(len(recording), 18000)
        self.assertEqual(recording, packets)
        stats = json.loads(subprocess.check_output([
            ffprobe, "-v", "error", "-show_entries", "stream=codec_name,width,height,duration,r_frame_rate",
            "-of", "json", str(path),
        ], timeout=5))["streams"]
        video, audio = stats
        self.assertEqual((video["codec_name"], video["width"], video["height"], video["r_frame_rate"]),
                         ("h264", 160, 90, "25/1"))
        self.assertEqual(audio["codec_name"], "aac")
        self.assertLess(abs(float(video["duration"]) - float(audio["duration"])), .15)
        decoded = subprocess.check_output([self.output.ffmpeg, "-v", "error", "-i", "pipe:0", "-vn",
                                           "-f", "s16le", "pipe:1"], input=recording, timeout=5)
        self.assertGreater(max(value for value, in struct.iter_unpack("<h", decoded)), 3000)
