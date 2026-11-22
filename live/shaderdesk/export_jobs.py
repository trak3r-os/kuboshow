import os
import re
import uuid
import threading
import json
import subprocess
import sys
from pathlib import Path
from render_export import export_video

_NAME_RE = re.compile(r"^kuboshow-\d{8}T\d{6}\.\d{6}Z\.ts$")
_ASPECTS = ("landscape", "vertical")
_FPS = (25, 30)
_MAX_JOBS = 32


def _is_finite_number(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return value == value and value not in (float("inf"), float("-inf"))


class ExportJobs:
    def __init__(self, output, songs=None):
        self._output = output
        self._songs = songs
        self._lock = threading.Lock()
        self._jobs = {}
        self._active_job_id = None

    def _exports_dir(self):
        exports = self._output.directory / "exports"
        if exports.is_symlink():
            raise ValueError("Exports directory must not be a symlink")
        return exports

    def _recordings(self):
        recordings = []
        try:
            for p in sorted(self._output.directory.iterdir()):
                if p.is_symlink():
                    continue
                if p.is_file() and _NAME_RE.fullmatch(p.name):
                    recordings.append(p.name)
        except (OSError, FileNotFoundError):
            pass
        return recordings

    def state(self):
        with self._lock:
            recordings = self._recordings()
            status = self._output.status()
            phase = status.get("phase") if isinstance(status, dict) else None
            active_file = status.get("file") if isinstance(status, dict) else None
            if phase in ("starting", "running", "stopping") and active_file:
                recordings = [r for r in recordings if r != active_file]

            jobs = []
            for jid, meta in reversed(list(self._jobs.items())):
                jobs.append({
                    "id": jid,
                    "name": meta["name"],
                    "status": meta["status"],
                    "error": meta.get("error"),
                })

            return {"recordings": recordings, "jobs": jobs}

    def submit(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("Invalid payload")

        name = payload.get("name")
        if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
            raise ValueError("Invalid recording name")

        song_id = payload.get("song")
        aspect = payload.get("aspect", "landscape")
        start = payload.get("start", 0)
        duration = payload.get("duration")
        fps = payload.get("fps", 25)
        keep_recording_audio = payload.get("keep_recording_audio", False)

        if aspect not in _ASPECTS:
            raise ValueError("Invalid aspect")

        if not _is_finite_number(start) or start < 0:
            raise ValueError("Invalid start")

        if duration is not None and (not _is_finite_number(duration) or duration <= 0 or duration > 3600):
            raise ValueError("Invalid duration")

        if not isinstance(fps, int) or isinstance(fps, bool) or fps not in _FPS:
            raise ValueError("Invalid fps")

        if not isinstance(keep_recording_audio, bool):
            raise ValueError("Invalid keep_recording_audio")

        song_path = None
        if song_id is not None:
            if self._songs is None:
                raise ValueError("Songs not available")
            try:
                song_path = self._songs.resolve(song_id)
            except Exception:
                raise ValueError("Invalid song")
            if song_path is None:
                raise ValueError("Song not found")

        status = self._output.status()
        if status.get('file') == name and status.get('phase') in ('starting', 'running', 'stopping'):
            raise ValueError('Finish the recording before exporting it.')
        source = self._output.directory / name
        if source.is_symlink() or not source.is_file():
            raise ValueError("Recording not found")

        return self._enqueue(name, lambda dest: export_video(source, dest, song=song_path, aspect=aspect, start=start, duration=duration, fps=fps, keep_recording_audio=keep_recording_audio))

    def _enqueue(self, name, encode):
        exports_dir = self._exports_dir()
        job_id = str(uuid.uuid4())
        dest = exports_dir / f"{job_id}.mp4"

        with self._lock:
            if self._active_job_id is not None:
                raise ValueError("Another export is already running")

            if len(self._jobs) >= _MAX_JOBS:
                oldest_id = next(iter(self._jobs))
                del self._jobs[oldest_id]

            self._jobs[job_id] = {
                "name": name,
                "status": "running",
                "error": None,
            }
            self._active_job_id = job_id

        def worker():
            try:
                exports_dir.mkdir(parents=True, exist_ok=True)
                if dest.exists():
                    raise FileExistsError()

                encode(dest)

                with self._lock:
                    if job_id in self._jobs:
                        self._jobs[job_id]["status"] = "done"
                        self._jobs[job_id]["error"] = None
                    if self._active_job_id == job_id:
                        self._active_job_id = None

            except Exception as e:
                err_msg = "Export failed"
                if isinstance(e, (FileNotFoundError, NotADirectoryError)):
                    err_msg = "Source not found"
                elif isinstance(e, FileExistsError):
                    err_msg = "Destination already exists"
                elif isinstance(e, PermissionError):
                    err_msg = "Permission denied"

                with self._lock:
                    if job_id in self._jobs:
                        self._jobs[job_id]["status"] = "error"
                        self._jobs[job_id]["error"] = err_msg
                    if self._active_job_id == job_id:
                        self._active_job_id = None

        t = threading.Thread(target=worker, daemon=True)
        t.start()

        return {"ok": True, "id": job_id}

    def submit_show(self, payload, doc, media):
        if not isinstance(payload, dict):
            raise ValueError("Invalid payload")

        mode = payload.get("mode")
        if mode not in ("show", "loop"):
            raise ValueError("Invalid mode")

        if not isinstance(doc, dict):
            raise ValueError("Invalid show snapshot")

        name = doc.get('name', 'Show')

        aspect = payload.get("aspect", "landscape")
        if aspect not in _ASPECTS:
            raise ValueError("Invalid aspect")

        fps = payload.get("fps", 25)
        if not isinstance(fps, int) or isinstance(fps, bool) or fps not in _FPS:
            raise ValueError("Invalid fps")

        start = payload.get("start", 0)
        if not _is_finite_number(start) or start < 0:
            raise ValueError("Invalid start")

        duration = payload.get("duration")
        if duration is not None and (not _is_finite_number(duration) or duration <= 0 or duration > 3600):
            raise ValueError("Invalid duration")

        output_index = payload.get("output_index", 0)
        if not isinstance(output_index, int) or isinstance(output_index, bool) or output_index < 0:
            raise ValueError("Invalid output index")

        clean = payload.get("clean", False)
        if not isinstance(clean, bool):
            raise ValueError("Invalid clean flag")

        loop = payload.get("loop", False)
        if not isinstance(loop, bool):
            raise ValueError("Invalid loop flag")

        if not isinstance(doc, dict):
            raise ValueError("Invalid show snapshot")

        song_path = None
        song_id = payload.get("song")
        if song_id is not None:
            if self._songs is None:
                raise ValueError("Songs not available")
            try:
                song_path = self._songs.resolve(song_id)
            except Exception:
                raise ValueError("Invalid song")
            if song_path is None:
                raise ValueError("Song not found")

        frames = int(round(duration * fps)) if duration is not None else int(round(doc["duration"] * fps))
        if frames is not None and frames <= 0:
            raise ValueError("Invalid duration")

        def encode(dest):
            tmp = dest.with_suffix(".json")
            try:
                tmp.write_text(json.dumps(doc), encoding="utf-8")
                argv = [
                    sys.executable,
                    str(Path(__file__).resolve().parent / "tools" / "render_show.py"),
                    str(tmp.resolve()),
                    str(dest.resolve()),
                    "--start", str(int(round(start * fps))),
                    "--frames", str(frames),
                    "--fps", str(fps),
                    "--orientation", aspect,
                    "--output-index", str(output_index),
                ]
                if clean:
                    argv.append("--clean")
                if mode == 'loop':
                    argv.append("--verify-loop")
                if media is not None and getattr(media, "root", None) is not None:
                    argv.extend(["--data", str(Path(media.root).resolve())])
                if song_path is not None:
                    argv.extend(["--song", str(Path(song_path).resolve())])
                subprocess.run(argv, check=True, capture_output=True, timeout=300)
            finally:
                try:
                    tmp.unlink()
                except FileNotFoundError:
                    pass

        return self._enqueue(name, encode)

    def download(self, id):
        with self._lock:
            meta = self._jobs.get(id)
            if meta is None or meta["status"] != "done":
                return None

        exports_dir = self._exports_dir()
        dest = exports_dir / f"{id}.mp4"
        if dest.is_file() and not dest.is_symlink():
            return dest
        return None
