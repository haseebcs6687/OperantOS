# OperantOS — Agent Context & Single Source of Truth

> **Purpose:** This file is the canonical source of truth for OperantOS architecture, project state, engineering rules, and recent changes. Read this first at the start of every session and update the **Last Updated / Recent Changes** section at the end of every task.

---

## 1. Project Overview & Vision

**OperantOS** is an **Agent-Native Business Operating System** where both humans and authorized AI agents operate the same underlying system through:
- **Structured APIs & Typed Tools** (OpenAPI & Model Context Protocol / MCP)
- **Resumable, Stateful Workflows** (long-running execution with checkpointing)
- **Human-in-the-Loop (HITL) Approvals** (explicit pause-and-approve gates for sensitive operations)
- **Immutable Audit Trail** (append-only, tamper-evident log of every human and agent action)

Rather than bolting AI onto legacy CRUD software or letting agents run unconstrained scripts, OperantOS treats AI agents as first-class, identity-bearing actors subject to the same authentication, RBAC/policy enforcement, workflow state machines, and audit guarantees as human operators.

---

## 2. Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| **Backend Framework** | FastAPI (Python 3.11+) | Async-first REST API & OpenAPI schema generation |
| **Database & ORM** | PostgreSQL 16 + SQLAlchemy 2.x (async) + Alembic | Primary transactional store, workflow checkpoints, and immutable audit log |
| **Cache / Queue / PubSub** | Redis 7 | Session/rate-limit state, event streaming, short-lived locks |
| **Agent & Workflow Engine** | LangGraph | Stateful, resumable multi-step agent graphs with HITL interrupts |
| **Tooling & Protocol Layer** | OpenAPI + MCP (Model Context Protocol) | Unified tool discovery & invocation for internal/external agents |
| **Frontend** | Next.js 15 (App Router) + TypeScript + Tailwind CSS v4 + Lucide React | Tactile Command Canvas UI in `frontend/` |
| **Infrastructure (Local)** | Docker Compose | PostgreSQL 16 and Redis 7 with named volumes & healthchecks |

---

## 3. Current Phase & Progress Checklist

**Current Phase:** Phase 6 — Demo Seed Script, Architecture Docs, Portfolio README & Final Verification (Complete)

- [x] **Phase 1: Foundation, Structure & Context Setup**
  - Git repository initialized on `main` and linked to `origin`
  - Directory skeleton (`backend/app/*`, `backend/tests/`, `frontend/`, `docs/`)
  - `AGENT_CONTEXT.md`, `docker-compose.yml`, `.env.example`, `.gitignore`, `README.md`
- [x] **Phase 2: Core Backend, Database, Auth & Immutable Audit Trail**
  - FastAPI application bootstrap (`app/main.py`), `pydantic-settings` config, `/health` & `/api/v1/whoami`
  - SQLAlchemy 2.x engine + `SessionLocal` + `get_db`, Redis helper, Alembic setup & initial migration
  - Core models (`User`, `Agent`, `Project`, `Task`, `AuditLog`) with append-only `AuditLog` ORM guards
  - Unified `Actor` model, human JWT + agent API key (`op_agent_*`) dual-identity auth (`get_current_actor`) and `require_scope` RBAC enforcement
- [x] **Phase 3: Core REST APIs, Audit Trail Service & Machine-Readable Tool Registry**
  - Reusable `audit_service` (`record_audit_log`, `list_audit_logs`) and shared `project_service` / `task_service`
  - Pydantic v2 schemas (`auth`, `agent`, `project`, `task`, `audit_log`, `tool`)
  - `/api/v1` routers (`auth`, `agents`, `projects`, `tasks`, `audit-logs`, `tools`) mounted via `api_router`
  - Machine-readable `TOOL_REGISTRY` (`GET /api/v1/tools`, `POST /api/v1/tools/{tool_name}/execute`) executing on the same DB state with scope checks and audit logging
- [x] **Phase 4: Resumable Workflows & Human-in-the-Loop (HITL) Approvals**
  - LangGraph (`StateGraph`) resumable workflow engine (`backend/app/workflows/engine.py`) with DB-persisted `state_json` checkpoints (`task_execution_with_approval`, `project_launch_review`)
  - `WorkflowRun` & `ApprovalRequest` models + Alembic migration `20261217_0002`
  - Graceful Redis PubSub/list event service (`event_service.py`) + `/api/v1/events/recent`
  - Workflow & human-only approval routers (`/api/v1/workflows/runs`, `/api/v1/approvals/{id}/decide`) + `trigger_workflow` & `list_approvals` tools
- [x] **Phase 5: Frontend Scaffolding, Design System & Dual-Mode Portfolio UI**
  - Enabled `CORSMiddleware` in `backend/app/main.py` for `localhost:3000` & `127.0.0.1:3000`
  - Scaffolded Next.js 15 + TypeScript + Tailwind CSS v4 + Lucide React app in `frontend/`
  - Implemented Tactile Command Canvas design system, typed `api.ts` client, and `AppShell` with Dual-Mode Switcher (`Human Operator` / `Agent Native`)
  - Built `/login`, `/` (Overview), `/tasks`, `/approvals`, `/workflows`, `/agents` (Agent Identities + Tool Registry tester), and `/audit`
- [x] **Phase 6: Demo Seed Script, Architecture Docs, Portfolio README & Final Verification**
  - Idempotent demo seed script (`backend/app/scripts/seed_demo.py`) creating admin, `OpsCopilot-Alpha` agent, 2 projects, 5 tasks, paused HITL workflow, and completed low-risk workflow
  - Architecture diagram & security model documented in `docs/ARCHITECTURE.md`
  - Portfolio-ready `README.md` with Mermaid flow diagram, Quickstart, API/tool table, and demo credentials
  - Complete backend test suite verified (`13 passed`) across Phases 2–6

---

## 4. Non-Negotiable Architecture Rules

1. **Unified Actor Model:** Humans and AI agents operate through the same API/service layer. Every request carries an explicit authenticated `Actor` (type: `human` or `agent`, with identity and delegation metadata).
2. **Authentication Required:** Every agent action must be authenticated with verifiable credentials (scoped API token / JWT). Unauthenticated or anonymous execution is forbidden.
3. **Explicit Permission Checks:** Every API endpoint and tool invocation must pass RBAC / policy authorization *before* side effects occur. Agents receive least-privilege scopes.
4. **Immutable Audit Trail:** Every state-changing action, tool call, workflow transition, and approval decision by a human or agent must be written to an append-only audit log (`INSERT` only — no `UPDATE` or `DELETE` paths).
5. **Human-in-the-Loop for Sensitive Actions:** Any action classified as sensitive (e.g., financial mutations, external communications, destructive operations, privilege changes, or policy-flagged tool calls) must suspend execution and require explicit human approval before proceeding.
6. **Resumable Execution:** Long-running and approval-gated workflows must persist state cleanly so they can pause, survive restarts, and resume deterministically upon human input.
7. **Schema-First Contracts:** All API endpoints and agent tools must expose strict Pydantic / OpenAPI schemas to guarantee predictable structured I/O.

---

## 5. Repository Structure

```text
OperantOS/
├── AGENT_CONTEXT.md        # Single source of truth for context & progress
├── README.md               # Project overview and quickstart
├── docker-compose.yml      # Local PostgreSQL 16 (port 5433) & Redis 7 services
├── start.ps1               # 1-command Windows PowerShell dev launcher
├── stop.ps1                # Stop Docker containers cleanly
├── .env.example            # Environment variable template
├── .gitignore              # Python, Node, env, IDE, and OS ignore rules
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers & HTTP endpoints
│   │   ├── core/           # Config, security, auth, dependencies, logging
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic request/response & tool schemas
│   │   ├── services/       # Business logic, audit service, event service
│   │   ├── workflows/      # LangGraph state machines & HITL flows
│   │   ├── agents/         # Tool registry & agent adapters
│   │   └── scripts/        # Idempotent demo seeding (seed_demo.py)
│   └── tests/              # Pytest suite across Phases 2–6
├── frontend/               # Next.js 15 Tactile Command Canvas UI
└── docs/                   # Architecture docs, Mermaid diagrams & UI screenshots
```

---

## 6. Last Updated / Recent Changes

- **2026-12-18 — Automated Portfolio Screenshots & README UI Showcase:**
  - Added reusable Playwright script `docs/scripts/capture_screenshots.py` and captured 7 desktop screenshots (`1440×900` PNG) in `docs/screenshots/` (`01_login.png` through `07_audit_stream.png`) against the running Docker Postgres + Redis + FastAPI + Next.js stack.
  - Added a **UI Showcase (Tactile Command Canvas)** section to `README.md` embedding all 7 screenshots with concise captions.
- **2026-12-18 — Local Postgres Port Fix & 1-Command Launchers:**
  - Updated `docker-compose.yml` to map PostgreSQL on `127.0.0.1:${POSTGRES_PORT:-5433}:5432` to avoid host port `5432` conflicts, and updated `.env.example`, local `.env`, and `backend/app/core/config.py` default to `127.0.0.1:5433`.
  - Added `start.ps1` (auto-creates `.env` / `frontend/.env.local`, starts Docker Compose, waits for `operantos_postgres` healthcheck, runs `alembic upgrade head` + `seed_demo`, and launches Backend + Frontend in separate titled PowerShell windows) and `stop.ps1`.
  - Added **1-Command Quickstart (Windows PowerShell)** to `README.md`.
- **2026-12-17 — Phase 6 Completed (Demo Seed, Architecture Docs & Portfolio README):**
  - Created idempotent demo seed script `backend/app/scripts/seed_demo.py` populating `admin@operantos.ai`, `OpsCopilot-Alpha`, 2 sample projects, 5 tasks across statuses/assignees, 1 paused `high`-risk workflow (`awaiting_approval`), and 1 auto-completed `low`-risk workflow.
  - Created `docs/ARCHITECTURE.md` with Mermaid architecture diagram and security model documentation (dual-identity auth, one-time SHA-256 agent keys, human-only HITL 403 enforcement, immutable `AuditLog` ORM guards, graceful Redis failover).
  - Upgraded `README.md` with system flow Mermaid diagram, step-by-step Quickstart, demo credentials, API/tool reference, and test/build commands.
  - Added `backend/tests/test_phase6_seed_demo.py` and ran full `pytest -v` suite (`13 passed`).
- **2026-12-17 — Phase 5 Completed (Frontend Scaffolding & Tactile Command Canvas UI):**
  - Enabled `CORSMiddleware` in `backend/app/main.py` allowing `http://localhost:3000` and `http://127.0.0.1:3000`.
  - Scaffolded Next.js 15 (App Router) + React 19 + TypeScript + Tailwind CSS v4 + `lucide-react` in `frontend/` with `.env.local.example`.
  - Built `frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`, `OperatingModeContext.tsx`, `StatusBadge.tsx`, and `AppShell.tsx` (left rail with live pending approvals badge, top bar with `Human Operator` / `Agent Native` switcher).
  - Implemented all core views: `/login`, `/` (Overview), `/tasks` (Projects & Tasks + workflow launcher), `/approvals` (HITL Decision Cards), `/workflows` (step progression + `state_json` viewer), `/agents` (Agent Identities + Tool Registry inline executor), and `/audit` (filterable immutable Audit Stream).
  - Verified `npm run build` inside `frontend/` compiled and type-checked all 10 routes cleanly with exit code `0`.
- **2026-12-17 — Phase 4 Completed (Resumable LangGraph Workflows, HITL Approval Gate & Redis Events):**
  - Added `langgraph` (`1.3.4`) to `backend/requirements.txt` and installed in `backend/.venv`.
  - Added `WorkflowRun` and `ApprovalRequest` SQLAlchemy models (`backend/app/models/workflow_run.py`, `approval_request.py`) and Alembic migration `20261217_0002_phase4_workflows_and_approvals.py` (verified via offline Postgres DDL + SQLite `upgrade`/`check`/`downgrade`).
  - Implemented `backend/app/services/event_service.py` publishing structured JSON events to `operantos:events` and `operantos:recent_events` in Redis with graceful fallback when Redis is offline.
  - Implemented `backend/app/workflows/engine.py` using LangGraph `StateGraph` (`validate_input` -> `prepare_execution` -> `approval_gate` -> `execute_action` / `handle_rejection`) with `start_workflow` and `resume_workflow` backed by persisted `state_json`.
  - Added `workflow.py` and `approval.py` schemas, `/api/v1/workflows/*`, `/api/v1/events/recent`, and human-only `/api/v1/approvals/*` endpoints, plus registered `trigger_workflow` and `list_approvals` in `tool_registry.py`.
  - Added `backend/tests/test_phase4_workflows_and_approvals.py` and verified all 12 tests passing across Phases 2–4.
- **2026-12-17 — Phase 3 Completed (Core REST APIs, Audit Service & Tool Registry):**
  - Added `backend/app/services/audit_service.py` (`record_audit_log`, `list_audit_logs`), `project_service.py`, and `task_service.py` so REST endpoints and agent tools share the same business logic and DB state.
  - Added Pydantic schemas in `backend/app/schemas/` (`auth.py`, `agent.py`, `project.py`, `task.py`, `audit_log.py`, `tool.py`).
  - Added `/api/v1` routers in `backend/app/api/v1/` (`auth.py`, `agents.py`, `projects.py`, `tasks.py`, `audit_logs.py`, `tools.py`, `router.py`) and mounted `api_router` in `backend/app/main.py`.
  - Implemented `backend/app/agents/tool_registry.py` exposing `list_projects`, `create_project`, `list_tasks`, `create_task`, `update_task_status`, and `get_audit_logs` via `GET /api/v1/tools` and `POST /api/v1/tools/{tool_name}/execute`.
  - Added `backend/tests/test_phase3_apis_and_tools.py` and verified full suite (`9 passed` across Phase 2 + Phase 3).
- **2026-12-17 — Phase 2 Completed (Backend Foundation, Data Layer & Dual-Identity Auth):**
  - Added `backend/requirements.txt` and core infrastructure (`config.py`, `database.py` with `SessionLocal`/`Base`/`get_db`, `redis_client.py`).
  - Implemented SQLAlchemy 2.x models in `backend/app/models/`: `User`, `Agent`, `Project`, `Task`, and append-only `AuditLog` (with `before_update`/`before_delete` immutability guards).
  - Implemented `backend/app/core/security.py` (bcrypt password hashing via `pwdlib`, JWT tokens, `op_agent_` API key generation + SHA-256 hashing, unified `Actor` dataclass with scope matching) and `backend/app/api/deps.py` (`get_current_actor`, `require_scope`).
  - Initialized Alembic (`backend/alembic.ini`, `backend/alembic/env.py`) and created initial migration `20261217_0001` for all 5 tables.
  - Added `backend/app/main.py` (`OperantOS API` v0.1.0, graceful `/health`, protected `/api/v1/whoami`) and verified with 6 passing tests in `backend/tests/test_phase2_auth_and_health.py` plus Alembic offline SQL and temporary SQLite `upgrade`/`check`/`downgrade` verification.
- **2026-12-17 — Phase 1 Initialized:**
  - Initialized Git repository on branch `main` with remote `https://github.com/haseebcs6687/OperantOS.git`.
  - Created directory structure across `backend/app/` (`api`, `core`, `models`, `schemas`, `services`, `workflows`, `agents`), `backend/tests/`, `frontend/`, and `docs/`.
  - Added `AGENT_CONTEXT.md`, `docker-compose.yml` (PostgreSQL 16 + Redis 7 with named volumes and healthchecks), `.env.example`, `.gitignore`, and `README.md`.
