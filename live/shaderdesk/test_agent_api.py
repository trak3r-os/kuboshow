"""Tests for the in-process agent API: the MCP tools served straight from the desk over HTTP."""

import json
import unittest

from agent_api import LocalClient, call_tool, catalog, mcp_message
from mcp_server import TOOLS, DeskError
from show import Store

SHADERS = {"shaders": [{"id": "plasma", "title": "Plasma", "cost": "low", "controls": {}}]}


class Server:
    def __init__(self):
        self.store = Store()


def client_for(server):
    return LocalClient(server, {"/api/state": server.store.state, "/api/shaders": lambda: SHADERS})


class CatalogTest(unittest.TestCase):
    def test_catalog_lists_every_tool_in_mcp_and_openai_form(self):
        info = catalog()
        self.assertIsInstance(info["instructions"], str)
        self.assertEqual([t["name"] for t in info["tools"]], [t["name"] for t in TOOLS])
        first = info["tools"][0]
        self.assertEqual(set(first), {"name", "description", "input_schema"})
        self.assertEqual(first["input_schema"], TOOLS[0]["inputSchema"])
        openai = info["openai_tools"][0]
        self.assertEqual(openai["type"], "function")
        self.assertEqual(openai["function"], {"name": first["name"], "description": first["description"],
                                              "parameters": first["input_schema"]})
        self.assertEqual(info["endpoints"], {"call": "POST /api/agent/<tool>", "mcp": "POST /mcp"})


class LocalClientTest(unittest.TestCase):
    def setUp(self):
        self.server = Server()
        self.client = client_for(self.server)

    def test_get_uses_the_registered_readers_only(self):
        self.assertEqual(self.client.get("/api/shaders"), SHADERS)
        self.assertIn("values", self.client.get("/api/state"))
        with self.assertRaises(DeskError):
            self.client.get("/api/songs")

    def test_post_runs_the_desk_routes_in_process(self):
        state = self.client.post("/api/update", {"hue": 0.25})
        self.assertEqual(state["values"]["hue"], 0.25)
        self.assertEqual(self.server.store.state()["values"]["hue"], 0.25)

    def test_post_errors_and_unknown_routes_raise_desk_error(self):
        with self.assertRaises(DeskError) as raised:
            self.client.post("/api/update", {"hue": 9})
        self.assertIn("out of range", str(raised.exception))
        with self.assertRaises(DeskError):
            self.client.post("/api/nope", {})


class CallToolTest(unittest.TestCase):
    def setUp(self):
        self.server = Server()
        self.client = client_for(self.server)

    def test_successful_call_returns_200_and_result(self):
        status, body = call_tool(self.client, "set_params", {"params": {"speed": 2}})
        self.assertEqual((status, body), (200, {"result": {"values": {"speed": 2.0}}}))
        status, body = call_tool(self.client, "get_status", {})
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["values"]["speed"], 2.0)

    def test_errors_map_to_http_codes(self):
        self.assertEqual(call_tool(self.client, "nope", {})[0], 404)
        self.assertIn("error", call_tool(self.client, "nope", {})[1])
        self.assertEqual(call_tool(self.client, "transport", {"action": "explode"})[0], 400)
        self.assertEqual(call_tool(self.client, "set_params", {"params": {"hue": 9}})[0], 400)
        self.assertEqual(call_tool(self.client, "get_status", [])[0], 400)

    def test_unexpected_failure_is_a_500_without_details(self):
        class Broken:
            def get(self, path):
                raise KeyError("secret internals")

        with self.assertLogs("agent_api", "ERROR"):
            status, body = call_tool(Broken(), "get_status", {})
        self.assertEqual(status, 500)
        self.assertNotIn("secret", body["error"])


class McpMessageTest(unittest.TestCase):
    def setUp(self):
        self.client = client_for(Server())

    def test_requests_get_replies_and_notifications_none(self):
        reply = mcp_message(self.client, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(len(reply["result"]["tools"]), len(TOOLS))
        self.assertIsNone(mcp_message(self.client, {"jsonrpc": "2.0", "method": "notifications/initialized"}))
        reply = mcp_message(self.client, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                          "params": {"name": "blackout", "arguments": {"on": True}}})
        self.assertFalse(reply["result"]["isError"])


class AgentHttpTest(unittest.TestCase):
    def setUp(self):
        import http.client
        import threading
        from http.server import ThreadingHTTPServer

        from desk import Handler
        from operator_access import Access
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.store = Store()
        self.server.access = Access(None)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01})
        self.thread.start()
        self.conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)

    def tearDown(self):
        self.conn.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None, headers=None):
        self.conn.request(method, path, None if body is None else json.dumps(body), headers or {})
        res = self.conn.getresponse()
        raw = res.read()
        return res.status, json.loads(raw) if raw and res.getheader("Content-Type") == "application/json" else None

    def test_catalog_tool_calls_and_mcp_over_http(self):
        status, info = self.request("GET", "/api/agent")
        self.assertEqual(status, 200)
        self.assertEqual(len(info["tools"]), len(TOOLS))
        status, body = self.request("POST", "/api/agent/set_params", {"params": {"level": 0.4}})
        self.assertEqual((status, body), (200, {"result": {"values": {"level": 0.4}}}))
        status, body = self.request("POST", "/api/agent/get_status")  # no body at all
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["values"]["level"], 0.4)
        self.assertEqual(self.request("POST", "/api/agent/nope", {})[0], 404)
        status, body = self.request("POST", "/mcp", {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                                     "params": {"name": "list_zones", "arguments": {}}})
        self.assertEqual((status, body["id"], body["result"]["isError"]), (200, 7, False))
        self.assertEqual(self.request("POST", "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}),
                         (202, None))
        self.assertEqual(self.request("GET", "/mcp")[0], 405)

    def test_cross_site_requests_are_refused(self):
        status, _ = self.request("POST", "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                                 {"Origin": "http://evil.example"})
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
