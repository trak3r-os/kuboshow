"""Song library storage for KuboShow. Owns song files only; no HTTP layer."""

import json
import os
import re
import secrets
import threading
from pathlib import Path

from song_analysis import analyze_song

ALLOWED_EXTENSIONS = {"wav", "mp3", "flac", "ogg", "m4a", "aac"}
MAX_LENGTH = 128 * 1024 * 1024
CHUNK_SIZE = 64 * 1024
ID_RE = re.compile(r"^[0-9a-f]{32}$")
NAME_RE = re.compile(r"^[\x20-\x7e]{1,120}$")

_analyze_lock = threading.Lock()


class SongLibrary:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    # ---------- helpers ----------

    def _sidecar_path(self, song_id):
        return self.root / f"{song_id}.json"

    def _song_path(self, song_id, suffix):
        return self.root / f"{song_id}.{suffix}"

    def _valid_id(self, song_id):
        return isinstance(song_id, str) and ID_RE.fullmatch(song_id) is not None

    def _valid_name(self, name):
        if not isinstance(name, str):
            return False
        if len(name) < 1 or len(name) > 120:
            return False
        if any(c in name for c in ("\\", "/", "\x00")):
            return False
        if not all(c.isprintable() for c in name):
            return False
        return True

    def _valid_length(self, length):
        return isinstance(length, int) and not isinstance(length, bool) and 0 < length <= MAX_LENGTH

    def _suffix_from_name(self, name):
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        return ext if ext in ALLOWED_EXTENSIONS else None

    def _read_metadata(self, song_id):
        """Read and validate sidecar metadata for a song id."""
        if not self._valid_id(song_id):
            return None
        sidecar = self._sidecar_path(song_id)
        try:
            if sidecar.is_symlink() or not sidecar.is_file():
                return None
            with open(sidecar, "r", encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):
            return None
        if not isinstance(meta, dict):
            return None
        if meta.get("id") != song_id:
            return None
        suffix = meta.get("suffix")
        if suffix not in ALLOWED_EXTENSIONS:
            return None
        name = meta.get("name")
        if not self._valid_name(name):
            return None
        length = meta.get("length")
        if not self._valid_length(length):
            return None
        duration = meta.get("duration")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration < 0:
            return None
        song_path = self._song_path(song_id, suffix)
        try:
            if song_path.is_symlink() or not song_path.is_file():
                return None
        except OSError:
            return None
        return meta

    def _public_metadata(self, meta):
        return {
            "id": meta["id"],
            "name": meta["name"],
            "suffix": meta["suffix"],
            "length": meta["length"],
            "duration": float(meta["duration"]),
        }

    # ---------- public API ----------

    def list(self):
        """Return metadata summaries sorted by display name."""
        results = []
        try:
            entries = list(self.root.iterdir())
        except OSError:
            return results
        for entry in entries:
            if entry.suffix != ".json":
                continue
            song_id = entry.stem
            meta = self._read_metadata(song_id)
            if meta is None:
                continue
            results.append(self._public_metadata(meta))
        results.sort(key=lambda m: (m["name"].lower(), m["id"]))
        return results

    def resolve(self, song_id):
        """Return the Path of the song file, or None."""
        meta = self._read_metadata(song_id)
        if meta is None:
            return None
        return self._song_path(meta["id"], meta["suffix"])

    def get(self, song_id):
        """Return full public metadata including waveform and beats, or None."""
        meta = self._read_metadata(song_id)
        if meta is None:
            return None
        public = self._public_metadata(meta)
        public["waveform"] = meta.get("waveform", [])
        public["beats"] = meta.get("beats", [])
        return public

    def upload(self, name, stream, length):
        """Store a song from a stream. Returns metadata dict on success."""
        if not self._valid_name(name):
            raise ValueError("invalid filename")
        suffix = self._suffix_from_name(name)
        if suffix is None:
            raise ValueError("unsupported extension")
        if not self._valid_length(length):
            raise ValueError("invalid length")

        song_id = secrets.token_hex(16)
        final_path = self._song_path(song_id, suffix)
        sidecar_path = self._sidecar_path(song_id)
        staging_path = self.root / f".staging-{song_id}.{suffix}"
        temp_sidecar = self.root / f".staging-{song_id}.json"

        written = 0
        try:
            with open(staging_path, "wb") as f:
                while written < length:
                    chunk = stream.read(min(CHUNK_SIZE, length - written))
                    if not chunk:
                        raise ValueError("stream ended before declared length")
                    f.write(chunk)
                    written += len(chunk)
            if written != length:
                raise ValueError("length mismatch")
            # Content-Length respected, no probing beyond declared length

            with _analyze_lock:
                analysis = analyze_song(staging_path)

            duration = analysis.get("duration")
            waveform = analysis.get("waveform", [])
            beats = analysis.get("beats", [])
            if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration < 0:
                raise ValueError("invalid analysis result")

            meta = {
                "id": song_id,
                "name": name,
                "suffix": suffix,
                "length": length,
                "duration": float(duration),
                "waveform": waveform,
                "beats": beats,
            }

            with open(temp_sidecar, "w", encoding="utf-8") as f:
                json.dump(meta, f, separators=(",", ":"))

            os.replace(staging_path, final_path)
            os.replace(temp_sidecar, sidecar_path)
        except Exception:
            for p in (staging_path, temp_sidecar):
                try:
                    p.unlink()
                except OSError:
                    pass
            raise

        return self._public_metadata(meta)
