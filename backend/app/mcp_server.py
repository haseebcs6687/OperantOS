"""OperantOS MCP server (stdio).

A thin client of the REST API: every call goes through the same authentication,
scope checks, approval rules and audit log as any other agent request. It holds
no database connection, and it offers no tool that can decide an approval.

    OPERANTOS_AGENT_KEY=op_agent_...  python -m app.mcp_server

OPERANTOS_API_URL defaults to http://127.0.0.1:8000.
"""

import asyncio
import json
import os
import re
import sys

import httpx
import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

DEFAULT_API_URL = "http://127.0.0.1:8000"
_TOOL_NAME = re.compile(r"[a-z][a-z0-9_]*")


def _result(payload: object, *, is_error: bool = False) -> types.CallToolResult:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)], is_error=is_error
    )


def build_server(api: httpx.AsyncClient) -> Server:
    """Create an MCP server that forwards to an authenticated API client."""

    async def list_tools(_ctx, _params) -> types.ListToolsResult:
        response = await api.get("/api/v1/tools", params={"only_authorized": True})
        response.raise_for_status()
        tools = []
        for tool in response.json()["tools"]:
            description = tool["description"]
            if tool["risk_level"] != "low":
                description += " [needs human approval]"
            tools.append(
                types.Tool(
                    name=tool["name"],
                    description=description,
                    input_schema=tool["input_schema"],
                )
            )
        return types.ListToolsResult(tools=tools)

    async def call_tool(_ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
        # The name becomes part of a URL, so accept nothing but a plain identifier.
        if not _TOOL_NAME.fullmatch(params.name):
            return _result(f"Unknown tool: {params.name!r}", is_error=True)
        try:
            response = await api.post(
                f"/api/v1/tools/{params.name}/execute",
                json={"arguments": params.arguments or {}},
            )
        except httpx.HTTPError as exc:
            return _result(f"OperantOS API unreachable: {exc}", is_error=True)
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            return _result(
                {"status_code": response.status_code, "error": detail}, is_error=True
            )
        return _result(response.json()["result"])

    return Server(
        "operantos",
        instructions=(
            "Operate an OperantOS workspace. Low-risk changes apply directly. Anything "
            "marked as needing approval must be requested with trigger_workflow using "
            "an 'action'; then read get_workflow_run until a human has decided."
        ),
        on_list_tools=list_tools,
        on_call_tool=call_tool,
    )


def api_client(api_url: str, agent_key: str, **kwargs) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=api_url, headers={"X-Agent-API-Key": agent_key}, timeout=30, **kwargs
    )


async def serve() -> None:
    agent_key = os.environ.get("OPERANTOS_AGENT_KEY")
    if not agent_key:
        sys.exit("OPERANTOS_AGENT_KEY is not set (create an agent in OperantOS first).")
    async with api_client(os.environ.get("OPERANTOS_API_URL", DEFAULT_API_URL), agent_key) as api:
        server = build_server(api)
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(serve())
