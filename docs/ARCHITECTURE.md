# OperantOS Architecture

Humans and AI agents are distinct, authenticated principals using the same control plane. Agents reach it over REST, directly or through the MCP server, so validation, scopes, the approval rule and the audit log apply to every route in.

---

## System Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Clients & Actors"]
        UI["Human Operator UI (Next.js 15)"]
        Agents["AI Agents (REST tool clients)"]
        MCP["MCP clients via app/mcp_server.py"]
    end

    subgraph API["FastAPI Control Plane"]
        Auth["Dual-Identity Auth (Bearer JWT & X-Agent-API-Key)"]
        RBAC["Scope & Policy Enforcement (require_scope)"]
        Tools["Machine-Readable Tool Registry (/api/v1/tools)"]
        Services["Shared Domain Services (Projects, Tasks, Audit)"]
    end

    subgraph Orchestration["Workflow & Governance Layer"]
        LG["LangGraph Resumable Engine (StateGraph)"]
        HITL["Human-Only HITL Gate (/approvals/{id}/decide)"]
    end

    subgraph Data["Persistence & Event Infrastructure"]
        PG["PostgreSQL 16 (State, Checkpoints & Append-Only AuditLog)"]
        Redis["Redis 7 (PubSub Channel & Recent Events List)"]
    end

    UI -->|"Bearer JWT"| Auth
    Agents -->|"X-Agent-API-Key"| Auth
    MCP -->|"X-Agent-API-Key"| Auth
    Auth --> RBAC
    RBAC --> Services
    RBAC --> Tools
    Tools --> Services
    Services --> LG
    LG -->|"Medium / High Risk"| HITL
    UI -->|"Human Decision (403 for Agents)"| HITL
    HITL -->|"Resume StateGraph"| LG
    Services --> PG
    LG -->|"Persist state_json"| PG
    LG -->|"Publish Events"| Redis
    Services -->|"AuditLog INSERT"| PG
```

---

## Security & Governance Model

### 1. Dual-Identity Authentication (`get_current_actor`)
- **Human Operators** authenticate with `Authorization: Bearer <jwt>` signed via `SECRET_KEY`.
- **AI Agents** authenticate with `X-Agent-API-Key: op_agent_<token>`.
- Sending both headers simultaneously is rejected (`400 Bad Request`) to prevent ambiguous actor attribution.
- Both paths resolve to a unified `Actor(actor_type, id, name, role_or_scopes)` dataclass checked by `require_scope(scope)`.

### 2. One-Time Agent API Key Storage
- Raw keys (`op_agent_...`) are generated using `secrets.token_urlsafe(32)` and returned **once** upon creation (`AgentCreateResponse`).
- Only `api_key_prefix` (for display) and the SHA-256 hex digest (`api_key_hash`) are stored in PostgreSQL.
- Verification uses `hmac.compare_digest` and rejects `suspended` or `revoked` agents immediately (`401 Unauthorized`).

### 3. Approval gate (`backend/app/workflows/engine.py`)
- The server computes the risk of a run: the tool's risk when an action is attached; otherwise at least `medium` for an agent. A caller can raise it, not lower it.
- The action's arguments are validated when the run is requested and stored on the `ApprovalRequest`, with a summary written by the server. On approval those stored arguments are executed as the requester, after re-checking that the requester is still active and still holds the scope.
- A failed action marks the run `failed`; rejection runs nothing.
- While a decision is pending the task cannot be edited (`409`), and each request is claimed with a conditional update so it is decided once.
- `POST /api/v1/approvals/{id}/decide` requires a human with `approvals:decide`; attempts by agents are refused and audited.
- Agents cannot change a project's status directly, by tool or REST.

### 4. Append-only audit trail
- State changes, agent lifecycle actions, tool executions and approval decisions call `record_audit_log(...)`.
- ORM hooks reject edits to loaded rows, and database triggers (migration `20261229_0003`) reject `UPDATE`, `DELETE` and, on PostgreSQL, `TRUNCATE` from any query. A database owner can still remove the triggers.

### 5. Resilient Event Bus
- `backend/app/services/event_service.py` publishes structured JSON events to Redis (`operantos:events` PubSub and `operantos:recent_events` capped list) using short socket timeouts and catching `RedisError` gracefully so offline Redis never crashes API or workflow execution.
