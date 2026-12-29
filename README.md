# OperantOS

[![CI](https://github.com/haseebcs6687/OperantOS/actions/workflows/ci.yml/badge.svg)](https://github.com/haseebcs6687/OperantOS/actions/workflows/ci.yml)

A small business workspace (projects, tasks, workflows) that people and AI agents operate through the same API, where **an agent cannot make a gated change until a person approves it**. Agents connect over REST or MCP with their own scoped keys; every action is written to an append-only audit log.

---

## What it does

- **Two kinds of identity, one set of rules.** People sign in with a JWT, agents with an `X-Agent-API-Key`. Both go through the same services and scope checks. Keys are stored as SHA-256 hashes and shown once.
- **Server-enforced approval gate.** A workflow run can carry an *action* (a tool call). The server decides its risk; a caller can raise it, never lower it. Above low risk, nothing runs until a person with `approvals:decide` approves, and then exactly the stored action runs.
- **MCP server.** [`backend/app/mcp_server.py`](backend/app/mcp_server.py) exposes the tools an agent's key allows. It has no tool for deciding approvals.
- **Example LLM agent.** [`backend/examples/llm_agent.py`](backend/examples/llm_agent.py) lets Gemini work through MCP, request a gated change and wait for your decision.
- **Append-only audit log**, enforced by database triggers, and a Redis event stream that the app runs without if Redis is down.

### What the gate covers

| Who | Change | What happens |
|---|---|---|
| Agent | Pause, archive or reactivate a project (tool or REST) | Refused (`403`); must be requested as a workflow action |
| Agent | A workflow run with no action attached | Waits for a person, whatever risk level it asked for |
| Agent | Create projects and tasks, update task status | Runs directly, scope-checked and audited |
| Anyone | Edit a task with a pending approval | Refused (`409`) until it is decided |
| Self-registered account | Decide an approval | Refused: new accounts are read-only viewers |

The project status change is currently the only high-risk action. To gate another tool, give it a `risk` in [`tool_registry.py`](backend/app/agents/tool_registry.py) and apply the same rule to its REST route.

---

## System Flow

```mermaid
flowchart LR
    Human["Human Operator (Next.js UI)"] -->|"Bearer JWT"| FastAPI["FastAPI + RBAC"]
    Agent["AI Agent (API Key)"] -->|"X-Agent-API-Key"| FastAPI
    FastAPI --> Tools["Tool Registry & Domain Services"]
    Tools --> Graph["LangGraph Workflow Engine"]
    Graph -->|"Low Risk"| Complete["Auto-Execute & Complete"]
    Graph -->|"Medium / High Risk"| Gate["Pause: Approval Gate"]
    Gate -->|"Human Approves / Rejects"| Resume["Resume Workflow"]
    Tools --> PG["PostgreSQL 16 + Immutable AuditLog"]
    Graph --> Redis["Redis 7 Event Stream"]
```

For deeper architectural details and security guarantees, see [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md).

---

## UI Showcase (Tactile Command Canvas)

### 1. Sign In & Registration
![OperantOS Login](./docs/screenshots/01_login.png)
*Minimalist Sign In / Registration portal for human operators.*

### 2. Command Overview & Live Event Stream
![OperantOS Command Overview](./docs/screenshots/02_overview.png)
*Workspace metrics, Redis event stream, recent workflow runs and the Human Operator / Agent Native switcher.*

### 3. Tasks & Projects
![OperantOS Tasks and Projects](./docs/screenshots/03_tasks.png)
*Shared project & task queue assigned across human operators and AI agents with one-click workflow triggering.*

### 4. Human-in-the-Loop (HITL) Approvals Inbox
![OperantOS Approvals Inbox](./docs/screenshots/04_approvals.png)
*Each card shows the action that will run, written by the server, with the requester's own note marked as unverified.*

### 5. Resumable LangGraph Workflows
![OperantOS Workflow Runs](./docs/screenshots/05_workflows.png)
*Visual 4-step workflow progression (`Validate Input` → `Prepare Plan` → `Approval Gate` → `Execute Action`) with persisted `state_json` inspection.*

### 6. Agents & Machine-Readable Tool Registry (`Agent Native` View)
![OperantOS Agents and Tool Registry](./docs/screenshots/06_agents_tools.png)
*Agent-Native mode showing the scoped tools, their JSON Schemas and an inline tool tester.*

### 7. Immutable Audit Stream
![OperantOS Audit Stream](./docs/screenshots/07_audit_stream.png)
*Append-only audit ledger capturing every human, agent, and system action with filterable outcome and payload inspection.*

---

## Tech Stack

- **Backend:** FastAPI, SQLAlchemy 2.x, Alembic, `psycopg[binary]`, Pydantic v2, `pwdlib[bcrypt]`, `python-jose`, LangGraph, official MCP Python SDK (`google-genai` for the example agent)
- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4, Lucide React
- **Infrastructure:** PostgreSQL 16, Redis 7, Docker Compose

---

## Quickstart Guide

### 1-Command Quickstart (Windows PowerShell)

Start PostgreSQL 16 (host port `127.0.0.1:5433`), Redis 7, database migrations, idempotent demo seeding, FastAPI backend (`8000`), and Next.js frontend (`3000`) with one command:

```powershell
.\start.ps1
```

To stop the Docker containers when finished:

```powershell
.\stop.ps1
```

*(Then close the titled Backend and Frontend PowerShell windows or press `Ctrl+C` in each.)*

---

### Manual Setup

#### 1. Start PostgreSQL & Redis (Optional Docker Compose)

```bash
cp .env.example .env
# The API will not start without a private SECRET_KEY. Put the output of this in .env:
python -c "import secrets; print(secrets.token_urlsafe(48))"
docker compose up -d
```

*(Note: For local exploration without Docker, you can point `DATABASE_URL` in `.env` to a local SQLite database such as `sqlite:///./operantos_dev.db`; Redis event publishing degrades gracefully when offline.)*

### 2. Backend Setup, Migrations & Demo Seed

```bash
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
python -m app.scripts.seed_demo
uvicorn app.main:app --reload
```

Upgrading an existing checkout: run `alembic upgrade head` again, and replace the old example `SECRET_KEY` in your `.env`.

`seed_demo` is idempotent and outputs the one-time `op_agent_...` key for `OpsCopilot-Alpha` on first run, along with sample projects, tasks, a paused high-risk workflow in the **Approvals Inbox**, and a completed low-risk workflow.

### 3. Frontend Setup

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

### 4. Demo Login Credentials

- **Email:** `admin@operantos.ai`
- **Password:** `OperantOS!2026`

---

## Connect an agent

Create an agent in the UI or with `POST /api/v1/agents` and give it only the scopes it needs. The seed script creates `OpsCopilot-Alpha` and prints its key once.

### MCP client

Any MCP client that can start a stdio server can use this configuration. Use the full paths to the Python in `backend/.venv` and to the server file:

```json
{
  "mcpServers": {
    "operantos": {
      "command": "/path/to/OperantOS/backend/.venv/bin/python",
      "args": ["/path/to/OperantOS/backend/app/mcp_server.py"],
      "env": { "OPERANTOS_AGENT_KEY": "op_agent_...", "OPERANTOS_API_URL": "http://127.0.0.1:8000" }
    }
  }
}
```

### Example Gemini agent

```bash
cd backend
pip install -r examples/requirements.txt
export GEMINI_API_KEY=...          # PowerShell: $env:GEMINI_API_KEY = "..."
export OPERANTOS_AGENT_KEY=op_agent_...
python -m examples.llm_agent "Pause the AI Customer Support Rollout project"
```

It stops at the approval gate and waits while you decide in the Approvals Inbox (`--wait` sets how long, 600 seconds by default). `GEMINI_MODEL` overrides the default (`gemini-3.8-flash`). Busy or silent requests are retried.

#### One real run (29 December 2026)

One task ("pause the Q4 project") on the seeded demo data, once per model:

| Model | What happened |
|---|---|
| `gemini-3.8-flash` | Accepted the tool schemas, listed the projects, requested the pause as a workflow action and waited. One reply took about six minutes, and the closing summary failed with `503 UNAVAILABLE`. |
| `gemini-3.5-flash-lite` | Listed the projects, made the same request, waited 15 minutes and reported it as still pending. |

A person approved the second request afterwards and the server paused the project. The agent had already stopped by then, so a real model receiving the approval while waiting has not been observed. One task is not an evaluation of how well a model plans.

---

## API

| Area | Endpoints |
|---|---|
| System & identity | `GET /health`, `GET /api/v1/whoami` |
| Auth & users | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/users`, `PATCH /api/v1/users/{id}/role` *(admin)* |
| Agents *(human only)* | `POST /api/v1/agents`, `GET /api/v1/agents`, `POST /api/v1/agents/{id}/revoke` |
| Projects & tasks | `POST/GET /api/v1/projects`, `GET/PATCH /api/v1/projects/{id}`, `POST/GET /api/v1/tasks`, `GET/PATCH /api/v1/tasks/{id}` |
| Workflows & events | `POST/GET /api/v1/workflows/runs`, `GET /api/v1/workflows/runs/{id}`, `GET /api/v1/events/recent` |
| Approvals | `GET /api/v1/approvals`, `POST /api/v1/approvals/{id}/decide` *(human only)* |
| Audit & tools | `GET /api/v1/audit-logs`, `GET /api/v1/tools`, `POST /api/v1/tools/{tool_name}/execute` |

Tools: `list_projects` · `create_project` · `set_project_status` · `list_tasks` · `create_task` · `update_task_status` · `trigger_workflow` · `get_workflow_run` · `list_approvals` · `get_audit_logs`

---

## Tests

```bash
cd backend
pip install -r examples/requirements.txt
pytest
# also exercise the audit-log triggers on PostgreSQL (point it at an empty database)
TEST_POSTGRES_URL=postgresql+psycopg://user:password@127.0.0.1:5433/operantos_audit pytest -k audit

cd ../frontend
npm run build
```

The tests cover the gate from the attacker's side (lowering risk, editing a pending task, self-registration, weak keys, double decisions), run the real MCP server against a running API, and drive the agent loop with a scripted model. The Gemini adapter is checked against a local stand-in: **no test calls the real model**, so how well an LLM plans these tasks is not measured here (see the one real run above). CI runs the suite with PostgreSQL 16 and Redis 7, and builds the frontend.

---

## Limitations

- One shared workspace: no tenants, and any account with `projects:read` sees every project.
- The first account to register becomes admin, so create it before exposing the API. Anyone who can reach the API can still create a read-only viewer account.
- There is no UI for changing roles (use `PATCH /api/v1/users/{id}/role`), no rate limiting and no token revocation before expiry.
- The audit log is append-only for the application, not tamper-proof: a database owner can drop the triggers.
- A workflow runs a single action; a task run without an action only marks the task completed.
- With Redis down, each published event waits about a second or two for the connection to time out.
- Not deployed anywhere; `docker-compose.yml` covers local PostgreSQL and Redis only.
