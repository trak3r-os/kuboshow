import threading

from preview import Preview


class StagedPreview:
    """Adapter around Preview that tracks a committed stage revision."""

    def __init__(self):
        self._lock = threading.Lock()
        self._preview = Preview(cadence=8)
        self._revision = None
        self._closed = False

    def capture(self, revision, frame, reader):
        """Capture a frame for the given revision. Called only from the GL render thread."""
        if revision is None:
            return

        with self._lock:
            if self._closed:
                return
            if revision != self._revision:
                # New revision: disable and re-enable to drop stale jpeg and invalidate pending encoder results.
                self._preview.set_enabled(False)
                self._preview.set_enabled(True)
                self._revision = revision

        # Do not hold the adapter lock while the GL reader executes.
        # Retain local reference to prevent close() from setting self._preview to None
        # before capture is called, though close() uses underlying Preview.close() anyway.
        preview = self._preview
        if preview is not None:
            preview.capture(frame, reader)

    def clear(self):
        """Reset the underlying Preview and revision. Idempotent."""
        with self._lock:
            if self._closed:
                return
            # Disable only; do not re-enable an empty stage.
            self._preview.set_enabled(False)
            self._revision = None

    def status(self, revision):
        """Return status for the given revision. Called from HTTP threads."""
        with self._lock:
            if self._closed:
                return {"revision": revision, "version": 0, "error": None}
            if revision is None or revision != self._revision:
                return {"revision": revision, "version": 0, "error": None}
            underlying = self._preview.status()
            return {
                "revision": revision,
                "version": underlying["version"],
                "error": underlying["error"],
            }

    def jpeg(self, revision):
        """Return JPEG for the given revision, or None if mismatched. Called from HTTP threads."""
        with self._lock:
            if self._closed:
                return None
            if revision is None or revision != self._revision:
                return None
            return self._preview.jpeg()

    def close(self):
        """Close the adapter. Thread-safe and idempotent."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            preview = self._preview
            # Leave self._preview stored; underlying close stops captured work.
            # Do not set self._preview to None to avoid race with capture's local ref logic,
            # though capture checks for None anyway. The key is that close uses the underlying Preview.close().
            self._revision = None

        if preview is not None:
            preview.close()
