import copy
import time
import threading
from model import checked, source_ok
from scenes import scene_name


class Triggers:
    MAX_RULES = 64
    MAX_ID_LEN = 32

    def __init__(self, apply=None, clock=time.monotonic):
        self._apply = apply if apply is not None else (lambda a: None)
        self._clock = clock
        self._lock = threading.RLock()
        self._rules = []
        self._last_value = {}
        self._last_fire = {}
        self._count = {}
        self._edges = {}
        self._revert_pending = {}
        self._quantized = {}

    # ---------- validation helpers ----------
    @staticmethod
    def _is_number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def _validate_cond(self, cond):
        if not isinstance(cond, dict):
            raise ValueError("cond must be a dict")
        t = cond.get("type")
        if t not in ("rise", "fall", "above", "below", "every"):
            raise ValueError("invalid cond type: %r" % (t,))
        if t == "every":
            n = cond.get("n")
            if not isinstance(n, int) or isinstance(n, bool) or n < 1 or n > 64:
                raise ValueError("invalid n for every")
            return {"type": "every", "n": n}
        level = cond.get("level", 0.5)
        if not self._is_number(level) or level < 0.0 or level > 1.0:
            raise ValueError("invalid level")
        return {"type": t, "level": float(level)}

    def _validate_action(self, action):
        if not isinstance(action, dict):
            raise ValueError("action must be a dict")
        t = action.get("type")
        if t == "set":
            param = action.get("param")
            value = action.get("value")
            try:
                checked(param, value)
            except ValueError:
                raise
            except Exception as e:
                raise ValueError(str(e))
            return {"type": "set", "param": param, "value": value}
        if t == "shader":
            sid = action.get("id")
            if not isinstance(sid, str) or not sid or len(sid) > 64:
                raise ValueError("invalid shader id")
            return {"type": "shader", "id": sid}
        if t == "layer":
            layer = action.get("layer")
            show = action.get("show")
            if layer not in ("deckA", "deckB"):
                raise ValueError("invalid layer")
            if not isinstance(show, bool):
                raise ValueError("invalid show")
            return {"type": "layer", "layer": layer, "show": show}
        if t == "object":
            name = action.get("name")
            if not isinstance(name, str) or not name or len(name) > 64:
                raise ValueError("invalid object name")
            return {"type": "object", "name": name}
        if t == "image":
            name = action.get("name")
            if not isinstance(name, str) or not name or len(name) > 64:
                raise ValueError("invalid image name")
            return {"type": "image", "name": name}
        if t == "scene":
            return {"type": "scene", "name": scene_name(action.get("name"))}
        if t == "amiga":
            from amiga import effect_name
            return {"type": "amiga", "effect": effect_name(action.get("effect"))}
        if t == "text":
            value = action.get("value")
            if not isinstance(value, str) or len(value) > 64:
                raise ValueError("invalid text value")
            return {"type": "text", "value": value}
        raise ValueError("invalid action type: %r" % (t,))

    def _validate_rule(self, r):
        if not isinstance(r, dict):
            raise ValueError("rule must be a dict")
        rid = r.get("id")
        if not isinstance(rid, str) or not rid or len(rid) > self.MAX_ID_LEN:
            raise ValueError("invalid id")
        name = r.get("name", "")
        if not isinstance(name, str):
            raise ValueError("invalid name")
        enabled = r.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError("invalid enabled")
        source = r.get("source")
        if not isinstance(source, str) or not source_ok(source):
            raise ValueError("invalid source")
        cond = self._validate_cond(r.get("cond"))
        action = self._validate_action(r.get("action"))
        cooldown = r.get("cooldown", 0.0)
        if not self._is_number(cooldown) or cooldown < 0.0 or cooldown > 60.0:
            raise ValueError("invalid cooldown")
        duration = r.get("duration", 0.0)
        if not self._is_number(duration) or duration < 0.0 or duration > 60.0:
            raise ValueError("invalid duration")
        quantize = r.get("quantize", "off")
        if quantize not in ("off", "beat"):
            raise ValueError("Invalid quantization")
        result = {
            "id": rid,
            "name": name,
            "enabled": enabled,
            "source": source,
            "cond": cond,
            "action": action,
            "cooldown": float(cooldown),
            "duration": float(duration),
        }
        if quantize == "beat":
            result["quantize"] = quantize
        return result

    # ---------- public API ----------
    def configure(self, rules):
        if not isinstance(rules, list):
            raise ValueError("rules must be a list")
        if len(rules) > self.MAX_RULES:
            raise ValueError("too many rules")
        normalized = []
        seen = set()
        for r in rules:
            nr = self._validate_rule(r)
            if nr["id"] in seen:
                raise ValueError("duplicate id: %r" % nr["id"])
            seen.add(nr["id"])
            normalized.append(nr)
        with self._lock:
            self._rules = normalized
            self._last_value = {}
            self._last_fire = {}
            self._count = {nr["id"]: 0 for nr in normalized}
            self._edges = {nr["id"]: 0 for nr in normalized}
            self._revert_pending = {}
            self._quantized.clear()

    def rules(self):
        with self._lock:
            return copy.deepcopy(self._rules)

    def feed(self, source, value):
        if not isinstance(source, str) or not source_ok(source):
            raise ValueError("invalid source")
        if not self._is_number(value):
            raise ValueError("value must be a number")
        value = float(value)
        out = []
        with self._lock:
            prev = self._last_value.get(source, 0.0)
            self._last_value[source] = value
            now = self._clock()
            for r in self._rules:
                if not r["enabled"] or r["source"] != source:
                    continue
                cond = r["cond"]
                t = cond["type"]
                fired = False
                if t == "rise":
                    lvl = cond["level"]
                    fired = prev < lvl and value >= lvl
                elif t == "fall":
                    lvl = cond["level"]
                    fired = prev >= lvl and value < lvl
                elif t == "above":
                    fired = value >= cond["level"]
                elif t == "below":
                    fired = value < cond["level"]
                elif t == "every":
                    lvl = 0.5
                    if prev < lvl and value >= lvl:
                        self._edges[r["id"]] += 1
                        if self._edges[r["id"]] % cond["n"] == 0:
                            fired = True
                if not fired:
                    continue
                last = self._last_fire.get(r["id"])
                if last is not None and (now - last) < r["cooldown"]:
                    continue
                if r.get("quantize") == "beat":
                    self._quantized.setdefault(r["id"], r)
                else:
                    out.append(self._fire(r, now))
        for a in out:
            self._apply(a)
        return out

    def _fire(self, rule, now):
        rid = rule["id"]
        self._last_fire[rid] = now
        self._count[rid] += 1
        if rule["duration"] > 0:
            self._revert_pending[rid] = now + rule["duration"]
        return dict(rule["action"], rule=rid)

    def on_beat(self):
        out = []
        with self._lock:
            now = self._clock()
            for rid, rule in self._quantized.items():
                last = self._last_fire.get(rid)
                if last is None or now - last >= rule["cooldown"]:
                    out.append(self._fire(rule, now))
            self._quantized.clear()
        for action in out:
            self._apply(action)
        return out

    def clear_quantized(self):
        with self._lock:
            self._quantized.clear()

    def tick(self):
        out = []
        with self._lock:
            now = self._clock()
            for rid, deadline in list(self._revert_pending.items()):
                if now >= deadline:
                    del self._revert_pending[rid]
                    out.append({"type": "revert", "rule": rid})
        for a in out:
            self._apply(a)
        return out

    def state(self):
        with self._lock:
            return [
                {
                    "id": r["id"],
                    "count": self._count.get(r["id"], 0),
                    "last": self._last_fire.get(r["id"]),
                }
                for r in self._rules
            ]
