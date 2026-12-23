"""Stdio MCP server that lets an AI agent drive the KuboShow Shader Desk over its HTTP JSON API."""

import argparse
import copy
import json
import os
import sys
import urllib.error
import urllib.request

SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL = "2025-06-18"
INSTRUCTIONS = (
    "Call get_status first to see the current show. Use list_shaders and list_params before "
    "setting anything. Zones are edited with update_zone (full zone list is sent back). "
    "Values are validated by the desk; invalid values come back as tool errors."
)


class DeskError(Exception):
    """Raised when the desk cannot be reached or rejects a request."""


class DeskClient:
    """Minimal HTTP JSON client for the desk API."""

    def __init__(self, base_url, token=None, timeout=10.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _request(self, method, path, payload=None):
        url = self.base_url + path
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
                message = body.get("error")
            except Exception:
                message = None
            if message:
                raise DeskError(str(message)) from exc
            raise DeskError(f"HTTP {exc.code} {exc.reason}") from exc
        except (urllib.error.URLError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise DeskError(f"cannot reach the desk at {url}: {reason}") from exc

    def get(self, path):
        return self._request("GET", path)

    def post(self, path, payload):
        return self._request("POST", path, payload)


TOOLS = [
    {
        "name": "get_status",
        "description": "Summarise the show: playback, shader, scene, live control values and the zones of every output. Call this first.",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "list_shaders",
        "description": "Search the shader catalogue by id or title (case-insensitive substring). cost is the relative GPU weight; controls maps mando1..mando4 to what each knob does in that shader.",
        "inputSchema": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 30}},
            "required": [],
        },
    },
    {
        "name": "set_shader",
        "description": "Put a catalogue shader on the main output by id (from list_shaders).",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
    },
    {
        "name": "list_params",
        "description": "List the desk parameters with type, range, options and current value, optionally for one group. Live ones (hue, speed, level, mando1..4, deckA/B, mix, blend) are the performance controls.",
        "inputSchema": {
            "type": "object",
            "properties": {"group": {"type": "string"}},
            "required": [],
        },
    },
    {
        "name": "set_params",
        "description": "Set one or more parameters, e.g. {\"hue\": 0.3, \"speed\": 1.5, \"mando1\": 0.8}. Names and ranges come from list_params; zone shaders also read these values.",
        "inputSchema": {
            "type": "object",
            "properties": {"params": {"type": "object"}},
            "required": ["params"],
        },
    },
    {
        "name": "blackout",
        "description": "Turn the blackout (all outputs dark) on or off.",
        "inputSchema": {
            "type": "object",
            "properties": {"on": {"type": "boolean"}},
            "required": ["on"],
        },
    },
    {
        "name": "transport",
        "description": "Control the show playhead: play, pause, stop, or seek to position seconds. Zone keyframes, acts and outline motion follow it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["play", "pause", "stop", "seek"]},
                "position": {"type": "number"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "scene",
        "description": "Recall saved scenes: launch a scene by name, stage it and take it, or step through the cue list with next/previous.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["launch", "stage", "take", "next", "previous"]},
                "name": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "list_zones",
        "description": "List the projection zones of an output with every field (points, mode, shader, outline settings, keyframes).",
        "inputSchema": {
            "type": "object",
            "properties": {"output": {"type": "integer", "default": 0}},
            "required": [],
        },
    },
    {
        "name": "update_zone",
        "description": "Change a projection zone, found by index or name. patch can set enabled, level (0..1), mode (scene, color, gradient, pulse, outline, mask, shader), shader (catalogue id), color/color2 (#rrggbb) or outline {style: solid|chase|draw|dashes|lightning|echo|sparkle|rainbow|trace|breathe, width, halo, glow, pulse, speed (loops/s), length, phase, count, hold}, or frame {color, level (0..1), offset (px, + outwards), outline {as above}, times [{start, end, drawIn, drawOut}] in show seconds, [] = always lit}: an animated line around any zone; null removes it, or morph {shapes [{name, points [[x, y]]}] (0 to 6 outlines of 3 to 32 points, 0..1 inside the zone, visited in turn), period (s), hold (0..0.95), phase, ease smooth|linear|snap|elastic, order loop|bounce, motion none|breathe|wave|jelly|spin|swing|shiver, amount, speed, count, react (0..1, follows the bass)}: the outline changes shape; null removes it. outline, frame and morph are merged key by key. The facade_* shaders react to the outlines of the other zones.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output": {"type": "integer", "default": 0},
                "zone": {"type": ["integer", "string"]},
                "patch": {"type": "object"},
            },
            "required": ["zone", "patch"],
        },
    },
    {
        "name": "send_input",
        "description": "Inject control input as if from hardware, value 0..1: midi.cc.CH.N, midi.note.CH.N, audio.b1..b8, osc.<path>, lfo.1..4 ... Bindings mapped to that source react. Send source+value or up to 64 events.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "value": {"type": "number"},
                "events": {"type": "array"},
            },
            "required": [],
        },
    },
    {
        "name": "api_request",
        "description": "Escape hatch for anything else in the desk HTTP API: GET or POST a path under /api/ (e.g. GET /api/hub, POST /api/tempo {\"bpm\": 120}).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "method": {"type": "string", "enum": ["GET", "POST"]},
                "path": {"type": "string"},
                "body": {"type": "object"},
            },
            "required": ["method", "path"],
        },
    },
]
TOOL_NAMES = frozenset(tool["name"] for tool in TOOLS)


def _require(args, key, kind):
    if key not in args:
        raise ValueError(f"missing required argument '{key}'")
    value = args[key]
    if kind == "str" and not isinstance(value, str):
        raise ValueError(f"argument '{key}' must be a string")
    if kind == "bool" and not isinstance(value, bool):
        raise ValueError(f"argument '{key}' must be a boolean")
    if kind == "int" and (isinstance(value, bool) or not isinstance(value, int)):
        raise ValueError(f"argument '{key}' must be an integer")
    if kind == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
        raise ValueError(f"argument '{key}' must be a number")
    if kind == "object" and not isinstance(value, dict):
        raise ValueError(f"argument '{key}' must be an object")
    return value


def _optional(args, key, kind, default=None):
    if key not in args or args[key] is None:
        return default
    return _require(args, key, kind)


class McpServer:
    """JSON-RPC 2.0 MCP server dispatching tool calls to the desk."""

    def __init__(self, client):
        self.client = client

    def handle(self, message):
        if not isinstance(message, dict):
            return self._error(None, -32600, "invalid request")
        if "id" not in message:
            return None
        ident = message["id"]
        method = message.get("method")
        params = message.get("params") or {}
        if method == "initialize":
            return self._result(ident, self._initialize(params))
        if method == "ping":
            return self._result(ident, {})
        if method == "tools/list":
            return self._result(ident, {"tools": TOOLS})
        if method == "tools/call":
            return self._tools_call(ident, params)
        return self._error(ident, -32601, f"unknown method '{method}'")

    def _initialize(self, params):
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "kuboshow", "version": "1.0"},
            "instructions": INSTRUCTIONS,
        }

    def _tools_call(self, ident, params):
        name = params.get("name")
        if name not in TOOL_NAMES:
            return self._error(ident, -32602, f"unknown tool '{name}'")
        try:
            result = self.call(name, params.get("arguments") or {})
        except (DeskError, ValueError) as exc:
            return self._tool_error(ident, str(exc))
        except Exception as exc:  # an unexpected reply must not take the server down
            print(f"kuboshow mcp: {name} failed: {exc!r}", file=sys.stderr)
            return self._tool_error(ident, f"{name} failed: {exc}")
        return self._result(ident, {
            "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "isError": False,
        })

    def call(self, name, arguments):
        """Run one tool and return its result; raises LookupError, ValueError or DeskError."""
        if name not in TOOL_NAMES:
            raise LookupError(f"unknown tool '{name}'")
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be an object")
        return getattr(self, "_" + name)(arguments)

    def _get_status(self, args):
        state = self.client.get("/api/state")
        schema = state.get("schema", {})
        values = state.get("values", {})
        live_values = {
            key: value for key, value in values.items()
            if schema.get(key, {}).get("live") is True
        }
        outputs = []
        for index, output in enumerate(state.get("show", {}).get("outputs", [])):
            zones = []
            for zone_index, zone in enumerate(output.get("zones", [])):
                summary = {
                    "index": zone_index,
                    "name": zone.get("name"),
                    "mode": zone.get("mode"),
                    "enabled": zone.get("enabled"),
                    "level": zone.get("level"),
                }
                if zone.get("shader"):
                    summary["shader"] = zone["shader"]
                zones.append(summary)
            outputs.append({
                "index": index,
                "name": output.get("name"),
                "enabled": output.get("enabled"),
                "zones": zones,
            })
        return {
            "playing": state.get("playing"),
            "position": state.get("position"),
            "duration": state.get("show", {}).get("duration"),
            "shader": state.get("shader"),
            "scene": state.get("scene", {}).get("current"),
            "scenes": [s.get("name") for s in state.get("show", {}).get("scenes", [])],
            "blackout": values.get("blackout"),
            "values": live_values,
            "outputs": outputs,
        }

    def _list_shaders(self, args):
        query = _optional(args, "query", "str")
        limit = _optional(args, "limit", "int", 30)
        if limit < 0:
            raise ValueError("limit must be non-negative")
        shaders = self.client.get("/api/shaders").get("shaders", [])
        needle = query.lower() if query else None
        matched = []
        for shader in shaders:
            if needle is not None:
                haystack = (str(shader.get("id", "")) + " " + str(shader.get("title", ""))).lower()
                if needle not in haystack:
                    continue
            matched.append({
                "id": shader.get("id"),
                "title": shader.get("title"),
                "cost": shader.get("cost"),
                "controls": shader.get("controls"),
            })
        return {"total": len(matched), "shaders": matched[:limit]}

    def _set_shader(self, args):
        shader_id = _require(args, "id", "str")
        state = self.client.post("/api/shader", {"id": shader_id})
        return {"shader": state.get("shader")}

    def _list_params(self, args):
        group = _optional(args, "group", "str")
        state = self.client.get("/api/state")
        schema = state.get("schema", {})
        values = state.get("values", {})
        params = []
        for name, spec in schema.items():
            if group is not None and str(spec.get("group", "")).lower() != group.lower():
                continue
            entry = {
                "name": name,
                "label": spec.get("label"),
                "group": spec.get("group"),
                "type": spec.get("type"),
                "value": values.get(name),
            }
            if spec.get("type") == "number":
                entry["min"] = spec.get("min")
                entry["max"] = spec.get("max")
            if spec.get("type") == "choice":
                entry["options"] = spec.get("options")
            if spec.get("live") is True:
                entry["live"] = True
            params.append(entry)
        return {"params": params}

    def _set_params(self, args):
        params = _require(args, "params", "object")
        if not params:
            raise ValueError("params must be non-empty")
        state = self.client.post("/api/update", params)
        reply_values = state.get("values", {})
        return {"values": {key: reply_values.get(key) for key in params}}

    def _blackout(self, args):
        on = _require(args, "on", "bool")
        self.client.post("/api/update", {"blackout": on})
        return {"blackout": on}

    def _transport(self, args):
        action = _require(args, "action", "str")
        if action not in ("play", "pause", "stop", "seek"):
            raise ValueError("action must be one of play, pause, stop, seek")
        payload = {"action": action}
        if action == "seek":
            position = _require(args, "position", "number")
            if position < 0:
                raise ValueError("position must be >= 0")
            payload["position"] = position
        state = self.client.post("/api/transport", payload)
        return {"playing": state.get("playing"), "position": state.get("position")}

    def _scene(self, args):
        action = _require(args, "action", "str")
        if action not in ("launch", "stage", "take", "next", "previous"):
            raise ValueError("action must be one of launch, stage, take, next, previous")
        payload = {"action": action}
        if action in ("launch", "stage"):
            payload["name"] = _require(args, "name", "str")
        elif "name" in args and args["name"] is not None:
            payload["name"] = _require(args, "name", "str")
        state = self.client.post("/api/scene", payload)
        return {"scene": state.get("scene")}

    def _list_zones(self, args):
        output_index = _optional(args, "output", "int", 0)
        state = self.client.get("/api/state")
        outputs = state.get("show", {}).get("outputs", [])
        if output_index < 0 or output_index >= len(outputs):
            raise ValueError(f"output index {output_index} is out of range")
        zones = []
        for index, zone in enumerate(outputs[output_index].get("zones", [])):
            entry = dict(zone)
            entry["index"] = index
            zones.append(entry)
        return {"zones": zones}

    def _update_zone(self, args):
        output_index = _optional(args, "output", "int", 0)
        zone_ref = args.get("zone")
        if isinstance(zone_ref, bool) or not isinstance(zone_ref, (int, str)):
            raise ValueError("zone must be an integer index or a string name")
        patch = _require(args, "patch", "object")

        state = self.client.get("/api/state")
        outputs = state.get("show", {}).get("outputs", [])
        if output_index < 0 or output_index >= len(outputs):
            raise ValueError(f"output index {output_index} is out of range")
        zones = copy.deepcopy(outputs[output_index].get("zones", []))

        target = None
        if isinstance(zone_ref, int):
            if 0 <= zone_ref < len(zones):
                target = zone_ref
        else:
            needle = zone_ref.lower()
            for index, zone in enumerate(zones):
                if str(zone.get("name", "")).lower() == needle:
                    target = index
                    break
        if target is None:
            raise ValueError(f"zone '{zone_ref}' not found in output {output_index}")

        zone = zones[target]
        for key, value in patch.items():
            if key == "outline" and isinstance(value, dict) and isinstance(zone.get("outline"), dict):
                zone["outline"] = {**zone["outline"], **value}
            elif key in ("frame", "morph") and value is None:
                zone.pop(key, None)
            elif key == "morph" and isinstance(value, dict) and isinstance(zone.get("morph"), dict):
                zone["morph"] = {**zone["morph"], **value}
            elif key == "frame" and isinstance(value, dict) and isinstance(zone.get("frame"), dict):
                frame = {**zone["frame"], **value}
                if isinstance(value.get("outline"), dict):
                    frame["outline"] = {**zone["frame"].get("outline", {}), **value["outline"]}
                zone["frame"] = frame
            else:
                zone[key] = value

        reply = self.client.post("/api/output", {
            "action": "set",
            "index": output_index,
            "patch": {"zones": zones},
        })
        updated = reply.get("show", {}).get("outputs", [])[output_index].get("zones", [])
        result = dict(updated[target])
        result["index"] = target
        return result

    def _send_input(self, args):
        has_source = "source" in args and args["source"] is not None
        has_value = "value" in args and args["value"] is not None
        has_events = "events" in args and args["events"] is not None

        if has_events:
            if has_source or has_value:
                raise ValueError("provide either source+value or events, not both")
            events = args["events"]
            if not isinstance(events, list):
                raise ValueError("events must be an array")
            if not 1 <= len(events) <= 64:
                raise ValueError("events must contain between 1 and 64 items")
            return self.client.post("/api/input", {"events": events})

        if not (has_source and has_value):
            raise ValueError("provide either source+value or events")
        source = _require(args, "source", "str")
        value = _require(args, "value", "number")
        if not 0 <= value <= 1:
            raise ValueError("value must be between 0 and 1")
        return self.client.post("/api/input", {"source": source, "value": value})

    def _api_request(self, args):
        method = _require(args, "method", "str")
        if method not in ("GET", "POST"):
            raise ValueError("method must be GET or POST")
        path = _require(args, "path", "str")
        if not path.startswith("/api/"):
            raise ValueError("path must start with /api/")
        if ".." in path or any(ch.isspace() for ch in path):
            raise ValueError("path must not contain '..' or whitespace")
        if method == "GET":
            return self.client.get(path)
        body = _optional(args, "body", "object", {})
        return self.client.post(path, body)

    @staticmethod
    def _result(ident, result):
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    @staticmethod
    def _error(ident, code, message):
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": message}}

    @staticmethod
    def _tool_error(ident, message):
        return {
            "jsonrpc": "2.0",
            "id": ident,
            "result": {
                "content": [{"type": "text", "text": message}],
                "isError": True,
            },
        }


def run_stdio(server, stdin, stdout):
    """Read one JSON message per line from stdin and write one reply per line to stdout."""
    for line in stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError as exc:
            reply = {"jsonrpc": "2.0", "id": None,
                     "error": {"code": -32700, "message": f"parse error: {exc}"}}
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
            continue
        reply = server.handle(message)
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description="KuboShow Shader Desk MCP server over stdio.")
    parser.add_argument("--url", default=os.environ.get("KUBOSHOW_URL", "http://kshow.local:8090"))
    parser.add_argument("--token-file")
    args = parser.parse_args(argv)

    token = None
    if args.token_file:
        with open(args.token_file, "r", encoding="utf-8") as handle:
            token = handle.read().strip() or None
    else:
        token = os.environ.get("KUBOSHOW_OPERATOR_TOKEN") or None

    client = DeskClient(args.url, token)
    run_stdio(McpServer(client), sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
