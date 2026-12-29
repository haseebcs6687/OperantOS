"""The Gemini adapter, against a local stand-in for the Gemini HTTP API.

This checks what the SDK sends and how replies are read. It does not show that the
real model behaves well; that takes a run with a real key.
"""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time

import pytest

pytest.importorskip("google.genai")

import mcp.types as types

from examples.llm_agent import GeminiModel


class Fake(BaseHTTPRequestHandler):
    requests: list[dict] = []
    replies: list[dict] = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        Fake.requests.append(json.loads(body))
        reply = Fake.replies.pop(0)
        if reply == "silent":  # take longer than the client is willing to wait
            time.sleep(3)
            self.close_connection = True
            return
        if isinstance(reply, int):  # answer with this HTTP error
            status, payload = reply, {"error": {"code": reply, "message": "busy", "status": "UNAVAILABLE"}}
        else:
            status, payload = 200, {"candidates": [{"content": {"role": "model", "parts": [reply]}, "finishReason": "STOP"}]}
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture()
def fake_gemini(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{server.server_port}")
    for name in ("GOOGLE_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GENAI_USE_ENTERPRISE"):
        monkeypatch.delenv(name, raising=False)
    Fake.requests, Fake.replies = [], []
    yield Fake
    server.shutdown()
    server.server_close()


def test_tools_are_declared_and_results_go_back(fake_gemini):
    fake_gemini.replies = [
        {"functionCall": {"id": "c1", "name": "list_projects", "args": {"limit": 5}}},
        {"text": "one project"},
    ]
    schema = {"type": "object", "properties": {"limit": {"type": "integer"}}}
    tool = types.Tool(name="list_projects", description="List projects", input_schema=schema)

    async def scenario():
        model = GeminiModel("stand-in-key", "gemini-3.8-flash")
        first = await model.start("how many projects?", [tool])
        second = await model.reply([(first.calls[0], {"result": [{"name": "Rollout"}]})])
        return first, second

    first, second = asyncio.run(scenario())
    assert [(c.name, c.arguments, c.id) for c in first.calls] == [("list_projects", {"limit": 5}, "c1")]
    assert second.text == "one project" and second.calls == []

    declared = fake_gemini.requests[0]["tools"][0]["functionDeclarations"][0]
    assert declared["name"] == "list_projects"
    assert schema in declared.values()
    sent_back = fake_gemini.requests[1]["contents"][-1]["parts"][0]["functionResponse"]
    assert sent_back["name"] == "list_projects" and sent_back["id"] == "c1"
    assert sent_back["response"] == {"result": [{"name": "Rollout"}]}


def test_a_busy_model_is_retried(fake_gemini):
    fake_gemini.replies = [503, {"text": "done"}]

    async def scenario():
        return await GeminiModel("stand-in-key", retry_delay=0.01).start("hello", [])

    assert asyncio.run(scenario()).text == "done"
    assert len(fake_gemini.requests) == 2


def test_a_silent_request_times_out_and_is_retried(fake_gemini):
    fake_gemini.replies = ["silent", {"text": "done"}]

    async def scenario():
        model = GeminiModel("stand-in-key", retry_delay=0.01, timeout=1)
        return await model.start("hello", [])

    assert asyncio.run(scenario()).text == "done"
    assert len(fake_gemini.requests) == 2
