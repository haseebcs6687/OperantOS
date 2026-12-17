# OperantOS

**An Agent-Native Business Operating System** where both humans and authorized AI agents operate the same underlying system through structured APIs, typed tools, resumable workflows, human-in-the-loop approvals, and an immutable audit trail.

---

## Core Principles

- **Unified Control Plane:** Humans and AI agents invoke the exact same authenticated APIs and domain services—no separate "bot backdoors."
- **Identity & Least-Privilege Authorization:** Every human and agent principal is authenticated and permission-checked on every action.
- **Human-in-the-Loop (HITL) Governance:** Sensitive or policy-gated operations pause cleanly and require explicit human approval before execution resumes.
- **Resumable Workflows:** Long-running processes persist state via LangGraph + PostgreSQL so executions survive restarts and await external decisions safely.
- **Immutable Audit Trail:** Every tool call, API mutation, workflow transition, and approval decision is recorded in an append-only audit log.

---

## Planned Architecture & Tech Stack

- **Backend API:** FastAPI + Pydantic (OpenAPI-first)
- **Persistence & Audit Store:** PostgreSQL 16 + SQLAlchemy (async)
- **Caching & Event State:** Redis 7
- **Workflow & Agent Orchestration:** LangGraph + OpenAPI / MCP tool interfaces
- **Frontend (Upcoming):** Operator dashboard for workflow monitoring, approval queues, and audit inspection (`frontend/`)

---

## Repository Structure

```text
OperantOS/
├── AGENT_CONTEXT.md        # Single source of truth for project context & progress
├── docker-compose.yml      # PostgreSQL 16 & Redis 7 local infrastructure
├── .env.example            # Environment variable template
├── backend/
│   ├── app/
│   │   ├── api/            # HTTP routers & endpoints
│   │   ├── core/           # Configuration, authentication, security
│   │   ├── models/         # Database models
│   │   ├── schemas/        # Pydantic schemas & tool contracts
│   │   ├── services/       # Domain services & audit logging
│   │   ├── workflows/      # Resumable LangGraph workflows & HITL gates
│   │   └── agents/         # Agent configurations & MCP/OpenAPI tool adapters
│   └── tests/              # Automated test suite
├── frontend/               # Operator UI (scaffolded in a later phase)
└── docs/                   # Architecture specs & API tool documentation
```

---

## Quickstart (Local Infrastructure)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/haseebcs6687/OperantOS.git
   cd OperantOS
   ```

2. **Create your local environment file:**
   ```bash
   cp .env.example .env
   ```

3. **Start PostgreSQL 16 and Redis 7:**
   ```bash
   docker compose up -d
   ```

4. **Verify container health:**
   ```bash
   docker compose ps
   ```

---

## Project Status

Currently in **Phase 1: Foundation, Structure & Context Setup**. See [AGENT_CONTEXT.md](./AGENT_CONTEXT.md) for the full roadmap and architectural rules.
