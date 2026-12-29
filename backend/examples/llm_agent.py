"""Example agent: Gemini drives OperantOS over MCP and waits for human approval.

    OPERANTOS_AGENT_KEY=op_agent_...  GEMINI_API_KEY=...
    python -m examples.llm_agent "Pause the 'AI Customer Support Rollout' project"

The agent holds only its own scoped key. It can ask for a gated change; a person
decides in the Approvals Inbox, and only then does the server carry it out.
"""

import argparse
import asyncio
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import sys
from typing import Any, Protocol

from mcp import Client, StdioServerParameters

DEFAULT_MODEL = "gemini-3.8-flash"
SYSTEM_PROMPT = (
    "You operate an OperantOS workspace through the provided tools. Look up real IDs "
    "before acting; never invent them. Changes marked as needing human approval must "
    "be requested with trigger_workflow and an 'action'. If a human rejects a request, "
    "do not retry it or look for another way. Finish with a short factual summary of "
    "what actually happened."
)


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str | None = None


@dataclass(frozen=True)
class Turn:
    text: str = ""
    calls: list[ToolCall] = field(default_factory=list)


class Model(Protocol):
    """What the loop needs from an LLM. Tests substitute a scripted one."""

    async def start(self, goal: str, tools: list) -> Turn: ...

    async def reply(self, results: list[tuple[ToolCall, dict]]) -> Turn: ...


class GeminiModel:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        retry_delay: float = 2.0,
        timeout: float = 60.0,
    ):
        from google import genai
        from google.genai import types

        # By default the SDK neither retries nor gives up on a silent request. "High
        # demand" 503s are common, and a request can hang without any answer.
        retry = types.HttpRetryOptions(
            attempts=5,
            initial_delay=retry_delay,
            max_delay=30,
            http_status_codes=[429, 500, 502, 503, 504],
        )
        options = types.HttpOptions(retry_options=retry, timeout=int(timeout * 1000))  # ms
        self._client = genai.Client(api_key=api_key, http_options=options)
        self._model = model
        self._chat = None

    async def start(self, goal: str, tools: list) -> Turn:
        from google.genai import types

        declarations = [
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description,
                parameters_json_schema=tool.input_schema,
            )
            for tool in tools
        ]
        self._chat = self._client.aio.chats.create(
            model=self._model,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=[types.Tool(function_declarations=declarations)],
            ),
        )
        return self._turn(await self._chat.send_message(goal))

    async def reply(self, results: list[tuple[ToolCall, dict]]) -> Turn:
        from google.genai import types

        parts = [
            types.Part(
                function_response=types.FunctionResponse(
                    id=call.id, name=call.name, response=payload
                )
            )
            for call, payload in results
        ]
        return self._turn(await self._chat.send_message(parts))

    @staticmethod
    def _turn(response) -> Turn:
        calls = [
            ToolCall(name=c.name, arguments=dict(c.args or {}), id=c.id)
            for c in (response.function_calls or [])
        ]
        return Turn(text="" if calls else (response.text or ""), calls=calls)


async def _call(mcp: Client, name: str, arguments: dict) -> dict:
    """Run one MCP tool and return a JSON object the model can read."""
    result = await mcp.call_tool(name, arguments)
    text = "".join(getattr(block, "text", "") for block in result.content)
    try:
        value = json.loads(text)
    except ValueError:
        value = text
    return {"error": value} if result.is_error else {"result": value}


async def _wait_for_decision(
    mcp: Client, run_id: str, wait_seconds: float, poll_seconds: float
) -> dict:
    deadline = asyncio.get_running_loop().time() + wait_seconds
    while True:
        payload = await _call(mcp, "get_workflow_run", {"run_id": run_id})
        run = payload.get("result")
        if not isinstance(run, dict) or run["status"] != "awaiting_approval":
            return payload
        if asyncio.get_running_loop().time() >= deadline:
            payload["note"] = "Still waiting for a human decision; nothing has changed yet."
            return payload
        await asyncio.sleep(poll_seconds)


async def run_agent(
    goal: str,
    model: Model,
    mcp: Client,
    *,
    wait_seconds: float = 600,
    poll_seconds: float = 3,
    max_turns: int = 12,
    log=print,
) -> str:
    tools = (await mcp.list_tools()).tools
    turn = await model.start(goal, tools)
    for _ in range(max_turns):
        if not turn.calls:
            return turn.text
        results = []
        for call in turn.calls:
            log(f"-> {call.name} {json.dumps(call.arguments)}")
            payload = await _call(mcp, call.name, call.arguments)
            run = payload.get("result")
            if (
                call.name == "trigger_workflow"
                and isinstance(run, dict)
                and run.get("status") == "awaiting_approval"
            ):
                log("   Waiting for a human decision in the Approvals Inbox...")
                payload = await _wait_for_decision(mcp, run["id"], wait_seconds, poll_seconds)
                status = (payload.get("result") or {}).get("status", "unknown")
                log(f"   Workflow is now: {status}")
            elif "error" in payload:
                log(f"   refused: {payload['error']}")
            results.append((call, payload))
        turn = await model.reply(results)
    return "Stopped: the agent reached its turn limit."


async def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("goal", help="What the agent should do, in plain language")
    parser.add_argument("--wait", type=float, default=600, help="Seconds to wait for a decision")
    args = parser.parse_args()

    missing = [n for n in ("GEMINI_API_KEY", "OPERANTOS_AGENT_KEY") if not os.environ.get(n)]
    if missing:
        sys.exit(f"Set these environment variables first: {', '.join(missing)}")

    model = GeminiModel(os.environ["GEMINI_API_KEY"], os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
    # The MCP server is started as a child process and gets the agent key, not the Gemini key.
    server_env = {
        "OPERANTOS_AGENT_KEY": os.environ["OPERANTOS_AGENT_KEY"],
        "OPERANTOS_API_URL": os.environ.get("OPERANTOS_API_URL", "http://127.0.0.1:8000"),
    }
    server_file = Path(__file__).resolve().parents[1] / "app" / "mcp_server.py"
    server = StdioServerParameters(command=sys.executable, args=[str(server_file)], env=server_env)
    from google.genai import errors
    import httpx

    network_errors: tuple[type[Exception], ...] = (httpx.HTTPError, TimeoutError, ConnectionError)
    try:  # the SDK uses aiohttp instead of httpx when it is installed
        import aiohttp

        network_errors += (aiohttp.ClientError,)
    except ImportError:
        pass

    failure = None
    async with Client(server) as mcp:
        try:
            print(await run_agent(args.goal, model, mcp, wait_seconds=args.wait))
        except errors.APIError as exc:
            # Caught inside the client block, where it is not yet wrapped in a task group.
            failure = f"Gemini API error {exc.code} {exc.status}: {exc.message}"
        except network_errors as exc:
            failure = f"No answer from Gemini ({type(exc).__name__}) {exc}".rstrip()
    if failure:
        sys.exit(
            f"{failure}\nThe agent stopped. Steps listed above did happen; a request that "
            "is waiting for approval stays in the Approvals Inbox."
        )


if __name__ == "__main__":
    asyncio.run(_main())
