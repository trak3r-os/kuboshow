import json
import threading
import urllib.request
import urllib.error

class Sink:
    def __init__(self, endpoint, dry_run=False):
        self.endpoint = endpoint
        self.dry_run = dry_run
        self._lock = threading.Lock()
        self._pending = {}
        self._running = threading.Event()
        self._error = None
        self._worker = threading.Thread(target=self._worker_loop, daemon=True)
        self._worker.start()

    def push(self, partial):
        with self._lock:
            if self._error:
                raise self._error
            self._pending.update(partial)

    def close(self):
        self._running.set()
        self._worker.join()
        self._flush_pending()
        if self._error:
            raise self._error

    def _worker_loop(self):
        while not self._running.wait(0.1):
            self._flush_pending()

    def _flush_pending(self):
        with self._lock:
            if not self._pending:
                return
            payload = self._pending.copy()
            self._pending.clear()
        if self.dry_run:
            print(json.dumps(payload), flush=True)
            return
        try:
            data = json.dumps(payload).encode()
            req = urllib.request.Request(
                self.endpoint, data=data,
                headers={'Content-Type': 'application/json'}
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                pass
        except Exception as e:
            with self._lock:
                self._error = e

