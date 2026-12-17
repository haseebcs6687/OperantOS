# OperantOS Architecture

OperantOS is designed around a single core invariant: **humans and AI agents are distinct, authenticated principals operating the exact same control plane**. Agents do not bypass business validation, RBAC permissions, approval gates, or audit logging through ad-hoc scripts.

---

## System Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Clients & Actors"]
        UI["Human Operator UI (Next.js 15)"]
        Agents["Authorized AI Agents (API Keys / Tool Clients)"]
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

### 3. Human-Only HITL Approval Gate (`403 Forbidden` for Agents)
- Sensitive workflows (`medium` or `high` risk, or `requires_approval=True`) pause at the `approval_gate` node in `backend/app/workflows/engine.py`, persisting full LangGraph state in `workflow_runs.state_json` and creating a `pending` `ApprovalRequest`.
- `POST /api/v1/approvals/{approval_id}/decide` explicitly verifies `actor.actor_type == "human"` and `approvals:decide` scope.
- Any agent attempting to approve or reject its own (or another agent's) approval request is blocked with **`403 Forbidden`**, and an `approval.decision_denied` record is appended to `audit_logs`.

### 4. Immutable Append-Only Audit Trail
- All state changes, agent lifecycle actions, tool executions, and approval decisions call `record_audit_log(...)` inside `backend/app/services/audit_service.py`.
- `AuditLog` registers SQLAlchemy `before_update` and `before_delete` event hooks that raise `ValueError`, blocking ORM mutations or deletions at runtime.

### 5. Resilient Event Bus
- `backend/app/services/event_service.py` publishes structured JSON events to Redis (`operantos:events` PubSub and `operantos:recent_events` capped list) using short socket timeouts and catching `RedisError` gracefully so offline Redis never crashes API or workflow execution.
