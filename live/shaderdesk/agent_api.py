"""In-process agent API for the KuboShow Shader Desk.

Endpoints:
- GET /api/agent: catalog of MCP tools (MCP and OpenAI function forms).
- POST /api/agent/<tool>: call one tool; the JSON body is the tool arguments.
- POST /mcp: MCP JSON-RPC 2.0 over HTTP.

The tools are served straight from the desk process via LocalClient, so no
network round-trip to the desk HTTP API is needed.
"""

import logging

import mcp_server
import rutas

log = logging.getLogger("agent_api")


class LocalClient:
    """In-process stand-in for mcp_server.DeskClient."""

    def __init__(self, server, readers):
        self.server = server
        self.readers = readers

    def get(self, path):
        reader = self.readers.get(path)
        if reader is None:
            raise mcp_server.DeskError(f"GET {path} is not available to agents")
        return reader()

    def post(self, path, payload):
        route = rutas.RUTAS_POST.get(path)
        if route is None:
            raise mcp_server.DeskError(f"unknown route {path}")
        status, body = rutas.ejecutar(route, self.server, payload)
        if status == 200:
            return body
        raise mcp_server.DeskError(body.get("error") or f"HTTP {status}")


def catalog():
    tools = [{"name": tool["name"], "description": tool["description"], "input_schema": tool["inputSchema"]}
             for tool in mcp_server.TOOLS]
    return {
        "instructions": mcp_server.INSTRUCTIONS,
        "tools": tools,
        "openai_tools": [{"type": "function", "function": {"name": tool["name"], "description": tool["description"],
                                                            "parameters": tool["input_schema"]}} for tool in tools],
        "endpoints": {"call": "POST /api/agent/<tool>", "mcp": "POST /mcp"},
    }


def call_tool(client, name, arguments):
    if name not in mcp_server.TOOL_NAMES:
        return 404, {"error": f"unknown tool '{name}'"}
    try:
        result = mcp_server.McpServer(client).call(name, arguments)
    except (ValueError, mcp_server.DeskError) as exc:
        return 400, {"error": str(exc)}
    except Exception:
        log.exception("tool %s failed", name)
        return 500, {"error": f"{name} failed"}
    return 200, {"result": result}


def mcp_message(client, message):
    return mcp_server.McpServer(client).handle(message)
