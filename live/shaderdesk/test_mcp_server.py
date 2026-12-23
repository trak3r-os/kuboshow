"""Tests for the stdio MCP server that lets an agent drive the desk over its HTTP API."""

import copy
import io
import json
import unittest

from mcp_server import DeskError, McpServer, run_stdio

STATE = {
    "playing": False,
    "position": 1.5,
    "shader": "neon_a",
    "scene": {"current": "Intro", "cue": 0, "staged": None},
    "values": {"hue": 0.5, "speed": 1.0, "level": 0.7, "mix": 0.0, "deckA": "neon", "blackout": False,
               "gamma": 1.0},
    "schema": {
        "hue": {"label": "Hue", "group": "Global", "type": "number", "default": 0.5, "min": 0.0, "max": 1.0,
                "step": 0.01, "live": True},
        "deckA": {"label": "Deck A", "group": "Decks", "type": "choice", "default": "neon",
                  "options": ["neon", "texture"], "live": True},
        "gamma": {"label": "Gamma", "group": "Color", "type": "number", "default": 1.0, "min": 0.3, "max": 4.0,
                  "step": 0.01},
    },
    "show": {
        "name": "demo", "duration": 10.0,
        "scenes": [{"name": "Intro"}, {"name": "Drop"}],
        "outputs": [{
            "name": "main", "enabled": True,
            "zones": [
                {"name": "Door", "mode": "outline", "enabled": True, "level": 1.0, "shader": "",
                 "points": [[0, 0], [1, 0], [1, 1]], "outline": {"style": "chase", "speed": 0.5}},
                {"name": "Wall", "mode": "shader", "enabled": True, "level": 0.8, "shader": "plasma",
                 "points": [[0, 0], [1, 0], [0, 1]]},
            ],
        }],
    },
}

SHADERS = {"shaders": [
    {"id": "plasma", "title": "Plasma Waves", "cost": 2, "controls": {}, "author": "x", "url": "u"},
    {"id": "fire_procedural", "title": "Fire", "cost": 3, "controls": {"mando1": "Heat"}, "author": "y", "url": "v"},
    {"id": "neon_a", "title": "Neon A", "cost": 1, "controls": {}, "author": "z", "url": "w"},
]}


class FakeClient:
    def __init__(self, fail=None):
        self.calls = []
        self.state = json.loads(json.dumps(STATE))
        self.fail = fail

    def get(self, path):
        self.calls.append(("GET", path, None))
        if self.fail:
            raise DeskError(self.fail)
        if path == "/api/state":
            return self.state
        if path == "/api/shaders":
            return SHADERS
        return {"path": path}

    def post(self, path, payload):
        self.calls.append(("POST", path, payload))
        if self.fail:
            raise DeskError(self.fail)
        if path == "/api/output":
            self.state["show"]["outputs"][payload["index"]].update(payload["patch"])
        return self.state


def call(server, tool, arguments=None, ident=1):
    reply = server.handle({"jsonrpc": "2.0", "id": ident, "method": "tools/call",
                           "params": {"name": tool, "arguments": arguments or {}}})
    return reply


def payload(reply):
    result = reply["result"]
    assert result["content"][0]["type"] == "text"
    return json.loads(result["content"][0]["text"])


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.server = McpServer(self.client)

    def test_initialize_reports_tools_capability_and_echoes_known_protocol(self):
        reply = self.server.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                               "clientInfo": {"name": "t", "version": "1"}}})
        result = reply["result"]
        self.assertEqual(reply["id"], 0)
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertIn("tools", result["capabilities"])
        self.assertEqual(result["serverInfo"]["name"], "kuboshow")
        self.assertIsInstance(result.get("instructions"), str)

    def test_initialize_with_unknown_protocol_answers_with_a_supported_one(self):
        reply = self.server.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize",
                                    "params": {"protocolVersion": "1999-01-01", "capabilities": {}}})
        self.assertIn(reply["result"]["protocolVersion"], ("2025-06-18", "2025-03-26", "2024-11-05"))

    def test_notifications_get_no_reply(self):
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_ping_and_unknown_method(self):
        self.assertEqual(self.server.handle({"jsonrpc": "2.0", "id": 3, "method": "ping"}),
                         {"jsonrpc": "2.0", "id": 3, "result": {}})
        reply = self.server.handle({"jsonrpc": "2.0", "id": 4, "method": "nope"})
        self.assertEqual(reply["error"]["code"], -32601)

    def test_tools_list_has_schemas_for_every_tool(self):
        tools = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        names = {tool["name"] for tool in tools}
        self.assertEqual(names, {"get_status", "list_shaders", "set_shader", "list_params", "set_params",
                                 "blackout", "transport", "scene", "list_zones", "update_zone", "send_input",
                                 "api_request"})
        for tool in tools:
            self.assertTrue(tool["description"])
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_unknown_tool_is_a_protocol_error(self):
        self.assertEqual(call(self.server, "rm_rf")["error"]["code"], -32602)

    def test_desk_errors_become_tool_errors_not_protocol_errors(self):
        server = McpServer(FakeClient(fail="parameter 'hue' out of range"))
        reply = call(server, "set_params", {"params": {"hue": 9}})
        self.assertTrue(reply["result"]["isError"])
        self.assertIn("out of range", reply["result"]["content"][0]["text"])

    def test_bad_arguments_become_tool_errors(self):
        reply = call(self.server, "transport", {"action": "explode"})
        self.assertTrue(reply["result"]["isError"])
        self.assertEqual(self.client.calls, [])

    def test_stdio_loop_reads_lines_and_writes_one_reply_per_request(self):
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n\nnot json\n")
        stdout = io.StringIO()
        run_stdio(self.server, stdin, stdout)
        lines = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual([line.get("id") for line in lines], [1, 2, None])
        self.assertEqual(lines[2]["error"]["code"], -32700)


class ToolTest(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.server = McpServer(self.client)

    def test_get_status_summarises_the_show(self):
        status = payload(call(self.server, "get_status"))
        self.assertEqual(status["playing"], False)
        self.assertEqual(status["position"], 1.5)
        self.assertEqual(status["duration"], 10.0)
        self.assertEqual(status["shader"], "neon_a")
        self.assertEqual(status["scene"], "Intro")
        self.assertEqual(status["scenes"], ["Intro", "Drop"])
        self.assertEqual(status["blackout"], False)
        self.assertEqual(status["values"]["hue"], 0.5)
        self.assertNotIn("gamma", status["values"])  # only the live controls
        zone = status["outputs"][0]["zones"][1]
        self.assertEqual(zone, {"index": 1, "name": "Wall", "mode": "shader", "enabled": True, "level": 0.8,
                                "shader": "plasma"})
        self.assertNotIn("points", status["outputs"][0]["zones"][0])
        self.assertNotIn("shader", status["outputs"][0]["zones"][0])  # the desk stores "" for no shader

    def test_list_shaders_filters_and_limits(self):
        found = payload(call(self.server, "list_shaders", {"query": "FIRE"}))
        self.assertEqual([s["id"] for s in found["shaders"]], ["fire_procedural"])
        self.assertEqual(found["shaders"][0], {"id": "fire_procedural", "title": "Fire", "cost": 3,
                                               "controls": {"mando1": "Heat"}})
        self.assertEqual(found["total"], 1)
        some = payload(call(self.server, "list_shaders", {"limit": 2}))
        self.assertEqual(len(some["shaders"]), 2)
        self.assertEqual(some["total"], 3)

    def test_set_shader_posts_the_id(self):
        call(self.server, "set_shader", {"id": "plasma"})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/shader", {"id": "plasma"}))

    def test_list_params_joins_schema_and_values_and_filters_by_group(self):
        params = payload(call(self.server, "list_params"))["params"]
        hue = next(p for p in params if p["name"] == "hue")
        self.assertEqual(hue, {"name": "hue", "label": "Hue", "group": "Global", "type": "number",
                               "min": 0.0, "max": 1.0, "value": 0.5, "live": True})
        deck = next(p for p in params if p["name"] == "deckA")
        self.assertEqual(deck["options"], ["neon", "texture"])
        color = payload(call(self.server, "list_params", {"group": "color"}))["params"]
        self.assertEqual([p["name"] for p in color], ["gamma"])

    def test_set_params_and_blackout(self):
        result = payload(call(self.server, "set_params", {"params": {"hue": 0.2, "speed": 2}}))
        self.assertEqual(self.client.calls[-1], ("POST", "/api/update", {"hue": 0.2, "speed": 2}))
        self.assertEqual(set(result["values"]), {"hue", "speed"})
        call(self.server, "blackout", {"on": True})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/update", {"blackout": True}))
        self.assertTrue(call(self.server, "set_params", {"params": {}})["result"]["isError"])

    def test_transport(self):
        call(self.server, "transport", {"action": "play"})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/transport", {"action": "play"}))
        call(self.server, "transport", {"action": "seek", "position": 4})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/transport", {"action": "seek", "position": 4}))
        self.assertTrue(call(self.server, "transport", {"action": "seek"})["result"]["isError"])

    def test_scene(self):
        call(self.server, "scene", {"action": "launch", "name": "Drop"})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/scene", {"action": "launch", "name": "Drop"}))
        call(self.server, "scene", {"action": "next"})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/scene", {"action": "next"}))
        self.assertTrue(call(self.server, "scene", {"action": "launch"})["result"]["isError"])

    def test_list_zones_keeps_points_and_outline(self):
        zones = payload(call(self.server, "list_zones", {"output": 0}))["zones"]
        self.assertEqual(zones[0]["index"], 0)
        self.assertEqual(zones[0]["points"], [[0, 0], [1, 0], [1, 1]])
        self.assertEqual(zones[0]["outline"]["style"], "chase")
        self.assertTrue(call(self.server, "list_zones", {"output": 5})["result"]["isError"])

    def test_update_zone_by_name_merges_patch_and_outline(self):
        zone = payload(call(self.server, "update_zone",
                            {"zone": "door", "patch": {"level": 0.5, "outline": {"style": "trace", "hold": 0.3}}}))
        method, path, body = self.client.calls[-1]
        self.assertEqual((method, path, body["action"], body["index"]), ("POST", "/api/output", "set", 0))
        sent = body["patch"]["zones"]
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0]["level"], 0.5)
        self.assertEqual(sent[0]["outline"], {"style": "trace", "speed": 0.5, "hold": 0.3})
        self.assertEqual(sent[1], STATE["show"]["outputs"][0]["zones"][1])
        self.assertEqual(zone["name"], "Door")
        self.assertEqual(zone["level"], 0.5)

    def test_update_zone_adds_merges_and_removes_a_frame(self):
        def patch(frame):
            call(self.server, "update_zone", {"zone": "Door", "patch": {"frame": frame}})
            return self.client.calls[-1][2]["patch"]["zones"][0]

        self.assertEqual(patch({"color": "#ff0000"})["frame"], {"color": "#ff0000"})
        framed = copy.deepcopy(STATE)
        framed["show"]["outputs"][0]["zones"][0]["frame"] = {
            "color": "#ff0000", "offset": 4, "outline": {"style": "chase", "speed": 0.5}}
        self.client.state = framed
        self.assertEqual(patch({"offset": -2, "outline": {"speed": 1}})["frame"],
                         {"color": "#ff0000", "offset": -2, "outline": {"style": "chase", "speed": 1}})
        self.assertNotIn("frame", patch(None))

    def test_update_zone_by_index_and_unknown_zone(self):
        call(self.server, "update_zone", {"zone": 1, "patch": {"shader": "fire_procedural"}})
        self.assertEqual(self.client.calls[-1][2]["patch"]["zones"][1]["shader"], "fire_procedural")
        self.assertTrue(call(self.server, "update_zone", {"zone": "Roof", "patch": {}})["result"]["isError"])
        self.assertTrue(call(self.server, "update_zone", {"zone": 7, "patch": {"level": 1}})["result"]["isError"])

    def test_send_input_single_and_batch(self):
        call(self.server, "send_input", {"source": "midi.cc1", "value": 0.4})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/input", {"source": "midi.cc1", "value": 0.4}))
        events = [{"source": "audio.b1", "value": 1}, {"source": "audio.b2", "value": 0}]
        call(self.server, "send_input", {"events": events})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/input", {"events": events}))
        self.assertTrue(call(self.server, "send_input", {"source": "midi.cc1", "value": 3})["result"]["isError"])

    def test_api_request_is_limited_to_the_api(self):
        self.assertEqual(payload(call(self.server, "api_request", {"method": "GET", "path": "/api/hub"})),
                         {"path": "/api/hub"})
        call(self.server, "api_request", {"method": "POST", "path": "/api/tempo", "body": {"bpm": 120}})
        self.assertEqual(self.client.calls[-1], ("POST", "/api/tempo", {"bpm": 120}))
        for bad in ({"method": "GET", "path": "/etc/passwd"}, {"method": "GET", "path": "/api/../x"},
                    {"method": "DELETE", "path": "/api/state"}):
            self.assertTrue(call(self.server, "api_request", bad)["result"]["isError"], bad)


class DeskClientTest(unittest.TestCase):
    def test_http_client_sends_json_token_and_reads_errors(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        from mcp_server import DeskClient
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _reply(self, code, data):
                raw = json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                seen.append(("GET", self.path, self.headers.get("Authorization"), None))
                self._reply(200, {"ok": True})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append(("POST", self.path, self.headers.get("Authorization"), body))
                if body.get("bad"):
                    self._reply(400, {"error": "parameter 'hue' out of range"})
                else:
                    self._reply(200, {"echo": body})

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d/" % httpd.server_address[1]
            client = DeskClient(url, token="s3cret")
            self.assertEqual(client.get("/api/state"), {"ok": True})
            self.assertEqual(client.post("/api/update", {"hue": 0.1}), {"echo": {"hue": 0.1}})
            with self.assertRaises(DeskError) as raised:
                client.post("/api/update", {"bad": 1})
            self.assertIn("out of range", str(raised.exception))
            self.assertEqual(seen[0][:3], ("GET", "/api/state", "Bearer s3cret"))
            self.assertEqual(seen[1][3], {"hue": 0.1})
            self.assertIsNone(DeskClient(url).get("/api/x") and seen[-1][2])
            with self.assertRaises(DeskError):
                DeskClient("http://127.0.0.1:9/", timeout=1).get("/api/state")
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
