"""Encode the rendered projection and the audio hub's PCM as MPEG-TS."""

import ipaddress
import os
import select
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from collections import deque
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

from audio_pcm import BLOCK, RATE, SAMPLE_BYTES

FPS = 25
FRAME_INTERVAL = 1 / FPS
PCM_PER_FRAME = RATE // FPS * SAMPLE_BYTES
PCM_BLOCK_BYTES = BLOCK * SAMPLE_BYTES
RESOLUTIONS = {"360p": (640, 360), "720p": (1280, 720)}
MAX_QUEUED_FRAMES = 8


def _encoder(choice):
    if choice not in ("auto", "pi", "software"):
        raise ValueError("Choose Auto, Raspberry Pi hardware, or Software encoding.")
    if choice == "auto":
        try:
            choice = "pi" if b"brcm,bcm2711\0" in Path("/proc/device-tree/compatible").read_bytes() else "software"
        except OSError:
            choice = "software"
    return "h264_v4l2m2m" if choice == "pi" else "libx264"


def _target(payload):
    host, port = payload.get("host"), payload.get("port")
    try:
        if not isinstance(host, str) or "%" in host:
            raise ValueError
        address = ipaddress.ip_address(host.strip())
    except ValueError:
        raise ValueError("Enter the receiver's IPv4 or IPv6 address.") from None
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Enter a UDP port from 1 to 65535.")
    host = f"[{address}]" if address.version == 6 else str(address)
    return f"udp://{host}:{port}?pkt_size=1316"


class AVOutput:
    """The render thread only samples pixels. A session owns all encoding and I/O."""

    def __init__(self, directory, *, create_directory=False):
        self.directory = Path(directory).absolute()
        self.create_directory = create_directory
        self.ffmpeg = shutil.which("ffmpeg")
        self._socket_dir = tempfile.TemporaryDirectory(prefix="kuboshow-pcm-")
        self.pcm_socket = os.path.join(self._socket_dir.name, "input.sock")
        self._lock = threading.Lock()
        self._source = self._session = None
        self._closed = False

    def set_source(self, width, height, output_index):
        with self._lock:
            self._source = (width, height, output_index)

    def start(self, payload, *, audio_enabled):
        with self._lock:
            if self._closed or self._source is None or self.ffmpeg is None:
                raise ValueError("A/V output requires an active renderer and FFmpeg.")
            if self._session is not None and not self._session.finished.is_set():
                raise ValueError("An A/V output session is already active.")
            record = payload.get("record", False)
            stream = payload.get("stream", False)
            audio = payload.get("audio", audio_enabled)
            if any(type(value) is not bool for value in (record, stream, audio)):
                raise ValueError("Record, stream, and audio must be true or false.")
            if not record and not stream:
                raise ValueError("Choose recording, streaming, or both.")
            if audio and not audio_enabled:
                raise ValueError("Enable the audio input under Devices first.")
            resolution = payload.get("resolution", "360p")
            if not isinstance(resolution, str) or resolution not in RESOLUTIONS:
                raise ValueError("Choose 360p or 720p.")
            width, height, _ = self._source
            max_width, max_height = RESOLUTIONS[resolution]
            scale = min(1, max_width / width, max_height / height)
            size = (max(2, int(width * scale) // 2 * 2), max(2, int(height * scale) // 2 * 2))
            encoder = _encoder(payload.get("encoder", "auto"))
            target = _target(payload) if stream else None
            self._session = _Session(self, size, encoder, record, target, audio)
            self._session.thread.start()
        return self.status()

    def stop(self):
        with self._lock:
            if self._session is not None:
                self._session.stop.set()
        return self.status()

    def capture(self, read_pixels):
        session = self._session
        if session is None or session.finished.is_set() or session.stop.is_set():
            return False
        now = time.monotonic()
        if now >= session.next_capture:
            intervals = int((now - session.next_capture) * FPS) + 1
            session.next_capture += intervals * FRAME_INTERVAL
            try:
                pixels = read_pixels(session.size)
                if not session.stop.is_set():
                    session.frame = pixels
            except Exception as exc:
                session.capture_error = f"Could not read the projection: {exc}"
                session.stop.set()
        return True

    def status(self):
        with self._lock:
            session = self._session
            state = {"available": self._source is not None and self.ffmpeg is not None,
                     "output": self._source[2] + 1 if self._source else None,
                     "directory": str(self.directory), "phase": "idle"}
            if session is not None:
                phase = session.phase
                if phase in ("starting", "running") and session.stop.is_set():
                    phase = "stopping"
                state.update(phase=phase, file=session.filename, stream=session.target,
                             encoder=session.encoder, size=session.size, fps=FPS,
                             audio=session.audio, silentFrames=session.silent_frames,
                             error=session.error)
            return state

    def close(self):
        with self._lock:
            self._closed = True
            session = self._session
            if session is not None:
                session.stop.set()
        if session is not None:
            session.thread.join(timeout=8)
        self._socket_dir.cleanup()


class _Session:
    def __init__(self, output, size, encoder, record, target, audio):
        self.output, self.size, self.encoder = output, size, encoder
        self.record, self.target, self.audio = record, target, audio
        self.phase = "starting"
        self.error = self.capture_error = self.filename = self.frame = None
        self.next_capture = time.monotonic()
        self.silent_frames = 0
        self.stop = threading.Event()
        self.finished = threading.Event()
        self.thread = threading.Thread(target=self._run, name="av-output", daemon=True)

    def _command(self, audio_fd, file_fd):
        width, height = self.size
        args = [self.output.ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
                "-filter_threads", "1", "-thread_queue_size", "8", "-probesize", "32", "-analyzeduration", "1",
                "-f", "rawvideo",
                "-pixel_format", "rgba", "-video_size", f"{width}x{height}",
                "-framerate", str(FPS), "-i", "pipe:0"]
        if audio_fd is not None:
            args += ["-thread_queue_size", "16", "-probesize", "32", "-analyzeduration", "1",
                     "-f", "s16le", "-ar", str(RATE), "-ac", "1",
                     "-i", f"pipe:{audio_fd}"]
        args += ["-map", "0:v:0", "-vf", "vflip,format=yuv420p", "-c:v", self.encoder,
                 "-b:v", "4M" if width > 640 or height > 360 else "2M", "-g", str(FPS)]
        if self.encoder == "libx264":
            args += ["-preset", "ultrafast", "-tune", "zerolatency", "-threads:v", "2"]
        if audio_fd is not None:
            args += ["-map", "1:a:0", "-c:a", "aac", "-b:a", "96k"]
        destinations = [self.target] if self.target else []
        if file_fd is not None:
            destinations.append(f"pipe:{file_fd}")
        # Both destinations receive the same encoded packets. A failed write ends the session.
        return args + ["-f", "tee", "|".join(f"[f=mpegts:flush_packets=1]{dest}" for dest in destinations)]

    def _run(self):
        path = None
        try:
            with ExitStack() as stack:
                pcm = None
                if self.audio:
                    pcm = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM))
                    pcm.bind(self.output.pcm_socket)
                    stack.callback(Path(self.output.pcm_socket).unlink, missing_ok=True)
                    pcm.setblocking(False)
                samples = bytearray()
                self._wait_for_inputs(pcm, samples)
                if self.stop.is_set():
                    return
                file_fd = None
                if self.record:
                    if self.output.create_directory:
                        self.output.directory.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
                    path = self.output.directory / f"kuboshow-{stamp}.ts"
                    try:
                        recording = stack.enter_context(path.open("xb", buffering=0))
                    except FileNotFoundError:
                        raise RuntimeError(f"Recording folder is unavailable: {self.output.directory}") from None
                    self.filename = path.name
                    file_fd = recording.fileno()
                self._encode(pcm, samples, file_fd)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            self.error = str(exc)
        finally:
            if not self.error:
                self.error = self.capture_error
            if self.error and path is not None and self.filename:
                try:
                    if path.stat().st_size == 0:
                        path.unlink()
                        self.filename = None
                except OSError:
                    pass
            self.phase = "error" if self.error else "idle"
            self.frame = None
            self.finished.set()

    @staticmethod
    def _read_audio(pcm, samples):
        for _ in range(8):
            try:
                block = pcm.recv(PCM_BLOCK_BYTES + 1)
            except BlockingIOError:
                break
            if len(block) == PCM_BLOCK_BYTES:
                samples.extend(block)
        del samples[:max(0, len(samples) - PCM_BLOCK_BYTES * 3)]

    def _wait_for_inputs(self, pcm, samples):
        deadline = time.monotonic() + 4
        while not self.stop.is_set():
            if pcm is not None:
                self._read_audio(pcm, samples)
            if self.frame is not None and (pcm is None or len(samples) >= PCM_BLOCK_BYTES * 2):
                return
            if time.monotonic() >= deadline:
                if self.frame is None:
                    raise RuntimeError("The renderer did not deliver a video frame.")
                raise RuntimeError("The audio input delivered no PCM. Check the ALSA device in Devices.")
            self.stop.wait(.01)

    def _encode(self, pcm, samples, file_fd):
        audio_read, audio_write = os.pipe() if pcm is not None else (None, None)
        try:
            try:
                process = subprocess.Popen(
                    self._command(audio_read, file_fd), stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                    bufsize=0, pass_fds=tuple(fd for fd in (audio_read, file_fd) if fd is not None),
                )
            finally:
                if audio_read is not None:
                    os.close(audio_read)
        except OSError:
            if audio_write is not None:
                os.close(audio_write)
            raise

        errors = deque(maxlen=6)

        def log_errors():
            with process.stderr:
                for line in process.stderr:
                    errors.append(line.decode("utf-8", "replace").strip())

        log = threading.Thread(target=log_errors, name="av-ffmpeg-log", daemon=True)
        log.start()
        failure = None
        try:
            self.phase = "running"
            self._pump(process, audio_write, pcm, samples)
        except (OSError, RuntimeError) as exc:
            failure = exc
        finally:
            process.stdin.close()
            if audio_write is not None:
                os.close(audio_write)
            try:
                code = process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                code = process.wait(timeout=2)
                failure = failure or RuntimeError("FFmpeg did not finish after its inputs were closed.")
            log.join(timeout=1)
        if failure or code != 0:
            detail = " ".join(errors)[-1000:]
            label = str(failure or f"FFmpeg exited with status {code}.")
            raise RuntimeError(f"{label} {detail}".strip())

    def _pump(self, process, audio_fd, pcm, samples):
        video_fd = process.stdin.fileno()
        pending = {fd: deque() for fd in (video_fd, audio_fd) if fd is not None}
        for fd in pending:
            os.set_blocking(fd, False)
        deadline = time.monotonic()
        drain_until = None
        while process.poll() is None:
            now = time.monotonic()
            if self.stop.is_set():
                if not any(pending.values()):
                    return
                if drain_until is None:
                    drain_until = now + 2
                if now >= drain_until:
                    raise RuntimeError("FFmpeg stopped consuming queued frames.")
                wait = .02
            else:
                if now - deadline > 1.5:
                    raise RuntimeError("The encoder or destination cannot keep up with real time.")
                if now >= deadline and all(len(queue) < MAX_QUEUED_FRAMES for queue in pending.values()):
                    pending[video_fd].append(memoryview(self.frame))
                    if audio_fd is not None:
                        self._read_audio(pcm, samples)
                        block = bytes(samples[:PCM_PER_FRAME])
                        del samples[:PCM_PER_FRAME]
                        if len(block) < PCM_PER_FRAME:
                            self.silent_frames += 1
                        pending[audio_fd].append(memoryview(block.ljust(PCM_PER_FRAME, b"\0")))
                    deadline += FRAME_INTERVAL
                wait = min(.02, max(.001, deadline - now))
            _, writable, _ = select.select([], [fd for fd, queue in pending.items() if queue], [], wait)
            for fd in writable:
                queue = pending[fd]
                try:
                    num_written = os.write(fd, queue[0])
                except BlockingIOError:
                    continue
                if num_written == len(queue[0]):
                    queue.popleft()
                else:
                    queue[0] = queue[0][num_written:]
        if not self.stop.is_set():
            raise RuntimeError("FFmpeg ended before the session was stopped.")
