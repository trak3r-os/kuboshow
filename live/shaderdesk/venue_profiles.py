import os
import json
import tempfile
from pathlib import Path
from model import _validate_outputs


class VenueProfiles:
    def __init__(self, root=None, *, normalize=_validate_outputs):
        self.root = Path(root) if root else None
        self._normalize = normalize
        self._memory = {}

    def _validate_name(self, name):
        if not isinstance(name, str) or not (1 <= len(name) <= 64):
            raise ValueError("name must be 1-64 characters")
        if not name.isprintable():
            raise ValueError("name must be printable")
        if name in (".", ".."):
            raise ValueError("invalid name")
        if "/" in name or "\\" in name:
            raise ValueError("name must not contain slashes")

    def _path(self, name):
        return (self.root / f"{name}.json") if self.root else None

    def save(self, name, outputs):
        self._validate_name(name)
        validated = self._normalize(outputs)
        profile = {"name": name, "outputs": validated}
        if self.root is None:
            self._memory[name] = json.loads(json.dumps(profile))
            return json.loads(json.dumps(profile))
        self.root.mkdir(parents=True, exist_ok=True)
        final = self._path(name)
        if final.exists() and final.is_symlink():
            raise ValueError("target is a symlink")
        if final.exists() and not final.is_file():
            raise ValueError("target is not a regular file")
        try:
            fd, tmp_name = tempfile.mkstemp(dir=self.root, suffix=".tmp", prefix=".tmp_")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(profile, f, ensure_ascii=False)
            os.replace(tmp_name, final)
        except Exception:
            if 'tmp_name' in locals() and os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
        return json.loads(json.dumps(profile))

    def load(self, name):
        self._validate_name(name)
        if self.root is None:
            if name in self._memory:
                return json.loads(json.dumps(self._memory[name]))
            raise ValueError("profile not found")
        path = self._path(name)
        if not path.exists() or path.is_symlink() or not path.is_file():
            raise ValueError("profile not found")
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ValueError("invalid profile file")
        if not isinstance(data, dict) or data.get("name") != name:
            raise ValueError("name mismatch")
        outputs = self._normalize(data.get("outputs", []))
        return {"name": name, "outputs": outputs}

    def list(self):
        if self.root is None:
            return sorted(self._memory)
        names = []
        for p in self.root.glob("*.json"):
            if p.is_symlink() or not p.is_file():
                continue
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and "name" in data and "outputs" in data:
                    self._normalize(data["outputs"])
                    names.append(data["name"])
            except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                continue
        return sorted(names)
