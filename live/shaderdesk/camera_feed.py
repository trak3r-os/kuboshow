"""The pictures of one camera: ffmpeg decodes them in its own process and a thread keeps the newest.

Frames are planar YUV 4:2:0 at full range (I420, the first row at the top): what a webcam sends, so the processor only
decodes the MJPEG and the GPU does the rest. Nobody ever waits for a frame, and only the newest one is kept: with a
camera, late is worse than missing.

A camera has one owner. Every user of a device shares its Feed, which lets go of it a few seconds after the last one
asked for a picture, so the light of the webcam goes off by itself. A camera that fails or is unplugged is tried again
for as long as somebody wants it.
"""
import collections
import subprocess
import threading
import time

from camera_devices import FFMPEG_FORMAT

IDLE = 4.0              # s without anybody asking: the device is closed
STALLED = 5.0           # s without a picture from a process that is still running
RETRY = 0.5, 2.0        # s before trying again: the first time (the device may be changing hands) and the rest
_STARTING = 8.0         # s a camera may take to send its first picture


class Feed:
    """`source`: a device path, or a video file played as if it were a camera. `mode`: (format, width, height, fps)."""

    def __init__(self, source, mode, *, file=False, clock=time.monotonic, popen=subprocess.Popen):
        self.source, self.mode, self.file = source, mode, file
        self.width, self.height = mode[1] // 2 * 2, mode[2] // 2 * 2
        self.error = None
        self.number = 0             # of the newest frame; 0 = none yet
        self.fps = 0.0              # measured
        self._clock, self._popen = clock, popen
        self._lock = threading.Condition()
        self._frame = None
        self._at = None
        self._wanted = clock()
        self._closed = False
        self._process = None
        self._thread = None

    # ---------- users ----------
    def newest(self, after=0):
        """(number, I420 bytes) of the newest frame if it is newer than `after`, else None. Asking keeps it open."""
        with self._lock:
            self._wanted = self._clock()
            if self._thread is None and not self._closed:
                self._thread = threading.Thread(target=self._run, name="camera", daemon=True)
                self._thread.start()
            return (self.number, self._frame) if self._frame is not None and self.number > after else None

    @property
    def age(self):
        """Seconds since the newest frame, or None before the first."""
        at = self._at
        return None if at is None else self._clock() - at

    @property
    def running(self):
        return self._thread is not None

    def close(self):
        with self._lock:
            self._closed = True
            self._lock.notify_all()
            process, thread = self._process, self._thread
        _kill(process)
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=3)

    # ---------- its thread ----------
    def _unwanted(self):
        return self._closed or self._clock() - self._wanted > IDLE

    def _run(self):
        failures = 0
        while not self._unwanted():
            before = self.number
            self._play()
            if self._unwanted():
                break
            failures = 0 if self.number > before else failures + 1
            with self._lock:
                self._lock.wait(RETRY[min(failures, 1)])
        with self._lock:
            self._thread = None
            self._frame = self._at = None       # the next user must not see a picture from a while ago
            self.fps = 0.0

    def command(self):
        fourcc, width, height, fps = self.mode
        if self.file:
            entry = ["-re", "-stream_loop", "-1", "-i", self.source]
        else:
            entry = ["-fflags", "nobuffer", "-flags", "low_delay", "-f", "v4l2", "-input_format", FFMPEG_FORMAT[fourcc],
                     "-video_size", "%dx%d" % (width, height), "-framerate", "%g" % fps, "-i", self.source]
        return (["ffmpeg", "-v", "error", "-nostdin"] + entry
                + ["-an", "-vf", "scale=%d:%d:out_range=full:flags=fast_bilinear" % (self.width, self.height),
                   "-pix_fmt", "yuv420p", "-f", "rawvideo", "-"])

    def _play(self):
        """One life of the process: ends when the camera fails, stalls or nobody wants it any more."""
        size = self.width * self.height * 3 // 2
        try:
            process = self._popen(self.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError:
            self.error = "ffmpeg is not installed on this desk."
            return
        self._process = process
        said = collections.deque(maxlen=3)
        listener = threading.Thread(target=lambda: said.extend(process.stderr), daemon=True)
        listener.start()
        started, frames = self._clock(), 0
        watchdog = threading.Thread(target=self._watch, args=(process, started), daemon=True)
        watchdog.start()
        try:
            while not self._closed:
                data = process.stdout.read(size)
                if not data or len(data) < size:
                    break
                now = self._clock()
                with self._lock:
                    if self._at is not None and frames:
                        gap = max(now - self._at, 1e-3)
                        self.fps = 1 / gap if frames == 1 else self.fps + (1 / gap - self.fps) * 0.05
                    self._frame, self._at, self.error = data, now, None
                    self.number += 1
                frames += 1
        except (OSError, ValueError):
            pass
        finally:
            _kill(process)
            listener.join(timeout=1)
            process.stdout.close()
            process.stderr.close()
            self._process = None
        if not self._unwanted():
            self.error = _reason(b" ".join(said).decode("utf-8", "replace"), frames)

    def _watch(self, process, started):
        while process.poll() is None:
            now, at = self._clock(), self._at
            fresh = at is not None and at >= started
            if self._unwanted() or now - (at if fresh else started) > (STALLED if fresh else _STARTING):
                _kill(process)
                return
            time.sleep(0.25)


def _reason(said, frames):
    low = said.lower()
    if "busy" in low:
        return "Another program is using the camera."
    if "permission" in low:
        return "This desk has no permission to open the camera."
    if "no such" in low or "no such device" in low or "input/output" in low and not frames:
        return "The camera does not answer. Unplug it and plug it in again."
    return "The camera stopped sending pictures." if frames else "The camera sent no picture."


def _kill(process):
    if process is None:
        return
    try:
        process.kill()
        process.wait(timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        pass
