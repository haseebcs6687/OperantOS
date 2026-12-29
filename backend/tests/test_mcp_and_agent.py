"""The MCP server and the example agent, against a real API process over HTTP."""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time

import httpx
from mcp import Client, StdioServerParameters
import pytest

from examples.llm_agent import ToolCall, Turn, run_agent

BACKEND_DIR = Path(__file__).resolve().parents[1]
PASSWORD = "StrongPassword123!"


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    """uvicorn on a migrated temporary SQLite database."""
    database = (tmp_path_factory.mktemp("mcp") / "api.db").as_posix()
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database}"}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR, env=env, check=True, capture_output=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
        cwd=BACKEND_DIR, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            try:
                httpx.get(f"{url}/health", timeout=5)
                break
            except httpx.TransportError:
                time.sleep(0.5)
        else:
            raise RuntimeError("API did not start")
        yield url
    finally:
        server.terminate()
        server.wait(timeout=30)


@pytest.fixture(scope="module")
def workspace(api):
    http = httpx.Client(base_url=api, timeout=60)
    http.post("/api/v1/auth/register", json={"email": "admin@example.test", "full_name": "Admin", "password": PASSWORD})
    token = http.post("/api/v1/auth/login", json={"email": "admin@example.test", "password": PASSWORD}).json()["access_token"]
    admin = {"Authorization": f"Bearer {token}"}
    key = http.post("/api/v1/agents", headers=admin, json={"name": "mcp-bot", "scopes": [
        "projects:read", "projects:write", "tasks:read", "workflows:read", "workflows:trigger"]}).json()["api_key"]

    def new_project(name):
        return http.post("/api/v1/projects", headers=admin, json={"name": name}).json()["id"]

    def status(project_id):
        return http.get(f"/api/v1/projects/{project_id}", headers=admin).json()["status"]

    def decide(decision):
        """Wait for a pending approval, then decide it as the human."""
        for _ in range(120):
            pending = http.get("/api/v1/approvals", headers=admin, params={"status": "pending"}).json()
            if pending:
                return http.post(f"/api/v1/approvals/{pending[0]['id']}/decide", headers=admin, json={"decision": decision})
            time.sleep(0.25)
        raise AssertionError("no approval appeared")

    yield {"url": api, "key": key, "new_project": new_project, "status": status, "decide": decide}
    http.close()


def stdio_server(workspace):
    return StdioServerParameters(
        command=sys.executable, args=["-m", "app.mcp_server"], cwd=str(BACKEND_DIR),
        env={"OPERANTOS_AGENT_KEY": workspace["key"], "OPERANTOS_API_URL": workspace["url"]})


def test_mcp_lists_only_what_the_key_allows_and_no_way_to_decide(workspace):
    async def scenario():
        async with Client(stdio_server(workspace)) as mcp:
            return (await mcp.list_tools()).tools

    tools = {t.name: t for t in asyncio.run(scenario())}
    assert {"list_projects", "set_project_status", "trigger_workflow", "get_workflow_run"} <= set(tools)
    assert "get_audit_logs" not in tools  # no audit:read scope
    assert "create_task" not in tools  # no tasks:write scope
    assert not [n for n in tools if "decide" in n or "approve" in n]
    assert "[needs human approval]" in tools["set_project_status"].description
    assert "action" in tools["trigger_workflow"].input_schema["properties"]


def test_mcp_refuses_direct_gated_calls_and_odd_names(workspace):
    project = workspace["new_project"]("Direct call")

    async def scenario():
        async with Client(stdio_server(workspace)) as mcp:
            direct = await mcp.call_tool("set_project_status", {"project_id": project, "status": "archived"})
            odd = await mcp.call_tool("../approvals", {})
            return direct, odd

    direct, odd = asyncio.run(scenario())
    assert direct.is_error and "approval" in direct.content[0].text
    assert odd.is_error and "Unknown tool" in odd.content[0].text
    assert workspace["status"](project) == "active"


class ScriptedModel:
    """Stands in for the LLM: request a gated change, then report what came back."""

    def __init__(self, project_id):
        self.project_id = project_id
        self.seen = []

    async def start(self, goal, tools):
        return Turn(calls=[ToolCall("trigger_workflow", {
            "workflow_type": "project_launch_review",
            "action": {"tool": "set_project_status", "arguments": {"project_id": self.project_id, "status": "paused"}},
        })])

    async def reply(self, results):
        self.seen.extend(payload for _, payload in results)
        return Turn(text=f"finished: {self.seen[-1]['result']['status']}")


@pytest.mark.parametrize("decision, final_status, project_status", [
    ("approved", "completed", "paused"),
    ("rejected", "rejected", "active"),
])
def test_agent_waits_for_the_human(workspace, decision, final_status, project_status):
    project = workspace["new_project"](f"Gate {decision}")
    model = ScriptedModel(project)

    async def scenario():
        async with Client(stdio_server(workspace)) as mcp:
            agent = asyncio.create_task(run_agent("pause it", model, mcp, poll_seconds=0.2, wait_seconds=60, log=lambda *_: None))
            decided = await asyncio.to_thread(workspace["decide"], decision)
            return decided, await agent

    decided, answer = asyncio.run(scenario())
    assert decided.status_code == 200
    assert answer == f"finished: {final_status}"
    assert workspace["status"](project) == project_status


def test_agent_reports_honestly_when_nobody_answers(workspace):
    project = workspace["new_project"]("No answer")
    model = ScriptedModel(project)

    async def scenario():
        async with Client(stdio_server(workspace)) as mcp:
            return await run_agent("pause it", model, mcp, poll_seconds=0.1, wait_seconds=0.3, log=lambda *_: None)

    assert asyncio.run(scenario()) == "finished: awaiting_approval"
    assert "nothing has changed" in model.seen[-1]["note"]
    assert workspace["status"](project) == "active"
    workspace["decide"]("rejected")  # leave no pending request behind


class RefusingGemini(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        data = b'{"error": {"code": 400, "message": "API key not valid", "status": "INVALID_ARGUMENT"}}'
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def test_command_line_explains_an_api_error_without_a_traceback(workspace):
    pytest.importorskip("google.genai")
    server = ThreadingHTTPServer(("127.0.0.1", 0), RefusingGemini)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {
        **os.environ,
        "GEMINI_API_KEY": "stand-in-key",
        "OPERANTOS_AGENT_KEY": workspace["key"],
        "OPERANTOS_API_URL": workspace["url"],
        "GOOGLE_GEMINI_BASE_URL": f"http://127.0.0.1:{server.server_port}",
    }
    env.pop("GOOGLE_API_KEY", None)
    try:
        done = subprocess.run([sys.executable, "-m", "examples.llm_agent", "hello"],
                              cwd=BACKEND_DIR, env=env, capture_output=True, text=True, timeout=120)
    finally:
        server.shutdown()
        server.server_close()
    assert done.returncode == 1
    assert "Gemini API error 400 INVALID_ARGUMENT: API key not valid" in done.stderr
    assert "Traceback" not in done.stderr
