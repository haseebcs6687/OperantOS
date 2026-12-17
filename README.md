# OperantOS

**An Agent-Native Business Operating System** where both humans and authorized AI agents operate the same underlying system through structured REST APIs, machine-readable tools, resumable LangGraph workflows, human-in-the-loop (HITL) approvals, and an immutable audit trail.

---

## Core Highlights

- **Unified Dual-Identity Control Plane:** Humans (`Authorization: Bearer <jwt>`) and AI agents (`X-Agent-API-Key: op_agent_...`) resolve to a single `Actor` identity and share the exact same domain services and PostgreSQL state.
- **Least-Privilege Scope Enforcement:** Every endpoint and tool validates RBAC/scopes (`require_scope`) before performing side effects; agent keys are SHA-256 hashed at rest and shown only once at issuance.
- **Machine-Readable Tool Registry:** Agents dynamically discover schemas via `GET /api/v1/tools` and execute typed actions via `POST /api/v1/tools/{tool_name}/execute`.
- **Resumable Workflows + Human-Only HITL Gate:** Built on LangGraph `StateGraph` with persisted `state_json` checkpoints. Medium/high-risk runs pause at `awaiting_approval` until a human decides (`POST /api/v1/approvals/{id}/decide`; agents receive `403 Forbidden`).
- **Immutable Audit Trail & Event Stream:** Append-only `audit_logs` (with ORM update/delete guards) plus graceful Redis PubSub/list streaming (`operantos:events`).
- **Tactile Command Canvas UI:** Next.js 15 + TypeScript + Tailwind CSS v4 operator interface with a live **Human Operator / Agent Native** Dual-Mode Switcher.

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
*Operational pulse with workspace metrics, live Redis event stream, recent workflow runs, and the Human Operator / Agent Native switcher.*

### 3. Tasks & Projects
![OperantOS Tasks and Projects](./docs/screenshots/03_tasks.png)
*Shared project & task queue assigned across human operators and AI agents with one-click workflow triggering.*

### 4. Human-in-the-Loop (HITL) Approvals Inbox
![OperantOS Approvals Inbox](./docs/screenshots/04_approvals.png)
*Risk-badged Decision Cards pausing high-risk agent actions until a human operator approves or rejects.*

### 5. Resumable LangGraph Workflows
![OperantOS Workflow Runs](./docs/screenshots/05_workflows.png)
*Visual 4-step workflow progression (`Validate Input` → `Prepare Plan` → `Approval Gate` → `Execute Action`) with persisted `state_json` inspection.*

### 6. Agents & Machine-Readable Tool Registry (`Agent Native` View)
![OperantOS Agents and Tool Registry](./docs/screenshots/06_agents_tools.png)
*Agent-Native mode displaying scoped OpenAPI/MCP-compatible tools, JSON Schemas, and an inline tool execution tester.*

### 7. Immutable Audit Stream
![OperantOS Audit Stream](./docs/screenshots/07_audit_stream.png)
*Append-only audit ledger capturing every human, agent, and system action with filterable outcome and payload inspection.*

---

## Tech Stack

- **Backend:** FastAPI, SQLAlchemy 2.x, Alembic, `psycopg[binary]`, Pydantic v2, `pwdlib[bcrypt]`, `python-jose`, LangGraph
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

## Key API Routes & Tools

### REST Endpoints
| Area | Endpoints |
|---|---|
| **System & Identity** | `GET /health`, `GET /api/v1/whoami` |
| **Auth** | `POST /api/v1/auth/register`, `POST /api/v1/auth/login` |
| **Agents (Human-Only)** | `POST /api/v1/agents`, `GET /api/v1/agents`, `POST /api/v1/agents/{id}/revoke` |
| **Projects & Tasks** | `POST/GET /api/v1/projects`, `GET/PATCH /api/v1/projects/{id}`, `POST/GET /api/v1/tasks`, `GET/PATCH /api/v1/tasks/{id}` |
| **Workflows & Events** | `POST/GET /api/v1/workflows/runs`, `GET /api/v1/workflows/runs/{id}`, `GET /api/v1/events/recent` |
| **Approvals (HITL)** | `GET /api/v1/approvals`, `POST /api/v1/approvals/{id}/decide` *(Human-Only)* |
| **Audit & Tools** | `GET /api/v1/audit-logs`, `GET /api/v1/tools`, `POST /api/v1/tools/{tool_name}/execute` |

### Machine-Readable Tools (`/api/v1/tools`)
`list_projects` · `create_project` · `list_tasks` · `create_task` · `update_task_status` · `get_audit_logs` · `trigger_workflow` · `list_approvals`

---

## Running Tests & Builds

```bash
# Backend test suite (Phases 2–4 + demo seed)
cd backend
pytest -v

# Frontend production build
cd frontend
npm run build
```
