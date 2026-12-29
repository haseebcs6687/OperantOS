import type {
  ActorIdentity,
  Agent,
  AgentCreateResponse,
  ApprovalDecisionResponse,
  ApprovalRequest,
  AuditLogListResponse,
  HealthResponse,
  OperantEvent,
  Project,
  Task,
  TokenResponse,
  ToolDefinition,
  ToolExecuteResponse,
  User,
  WorkflowRun,
} from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

const TOKEN_STORAGE_KEY = "operantos_access_token";
const USER_STORAGE_KEY = "operantos_user";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearStoredAuth(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  window.localStorage.removeItem(USER_STORAGE_KEY);
}

export function getStoredUser(): User | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_STORAGE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function setStoredUser(user: User): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
}

function buildQuery(
  params?: Record<string, string | number | boolean | undefined | null>
): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuthRedirect?: boolean; agentApiKey?: string } = {}
): Promise<T> {
  const { skipAuthRedirect, agentApiKey, headers, ...rest } = options;
  const requestHeaders = new Headers(headers);

  if (!requestHeaders.has("Content-Type") && rest.body) {
    requestHeaders.set("Content-Type", "application/json");
  }

  if (agentApiKey) {
    requestHeaders.set("X-Agent-API-Key", agentApiKey);
  } else {
    const token = getStoredToken();
    if (token && !requestHeaders.has("Authorization")) {
      requestHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: requestHeaders,
  });

  if (response.status === 401 && !skipAuthRedirect && !agentApiKey) {
    const hadSession = getStoredToken() !== null;
    clearStoredAuth();
    if (
      typeof window !== "undefined" &&
      !window.location.pathname.startsWith("/login")
    ) {
      // Say why: otherwise a click that was refused just looks like it worked.
      window.location.href = hadSession ? "/login?session=expired" : "/login";
    }
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      } else if (errBody?.detail) {
        detail = JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export const api = {
  health: () => apiFetch<HealthResponse>("/health", { skipAuthRedirect: true }),

  auth: {
    register: (payload: {
      email: string;
      full_name: string;
      password: string;
    }) =>
      apiFetch<User>("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
        skipAuthRedirect: true,
      }),

    login: (payload: { email: string; password: string }) =>
      apiFetch<TokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify(payload),
        skipAuthRedirect: true,
      }),

    whoami: () => apiFetch<ActorIdentity>("/api/v1/whoami"),
  },

  projects: {
    list: (params?: { status?: string; limit?: number; offset?: number }) =>
      apiFetch<Project[]>(`/api/v1/projects${buildQuery(params)}`),

    create: (payload: {
      name: string;
      description?: string;
      status?: string;
    }) =>
      apiFetch<Project>("/api/v1/projects", {
        method: "POST",
        body: JSON.stringify(payload),
      }),

    get: (projectId: string) =>
      apiFetch<Project>(`/api/v1/projects/${projectId}`),

    update: (
      projectId: string,
      payload: { name?: string; description?: string; status?: string }
    ) =>
      apiFetch<Project>(`/api/v1/projects/${projectId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
  },

  tasks: {
    list: (params?: {
      project_id?: string;
      status?: string;
      assigned_to_type?: string;
      limit?: number;
      offset?: number;
    }) => apiFetch<Task[]>(`/api/v1/tasks${buildQuery(params)}`),

    create: (payload: {
      project_id: string;
      title: string;
      description?: string;
      status?: string;
      priority?: string;
      assigned_to_type?: "human" | "agent" | null;
      assigned_to_id?: string | null;
      metadata_json?: Record<string, unknown>;
    }) =>
      apiFetch<Task>("/api/v1/tasks", {
        method: "POST",
        body: JSON.stringify(payload),
      }),

    get: (taskId: string) => apiFetch<Task>(`/api/v1/tasks/${taskId}`),

    update: (
      taskId: string,
      payload: {
        title?: string;
        description?: string;
        status?: string;
        priority?: string;
        assigned_to_type?: "human" | "agent" | null;
        assigned_to_id?: string | null;
        metadata_json?: Record<string, unknown>;
      }
    ) =>
      apiFetch<Task>(`/api/v1/tasks/${taskId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
  },

  workflows: {
    list: (params?: {
      status?: string;
      workflow_type?: string;
      limit?: number;
      offset?: number;
    }) => apiFetch<WorkflowRun[]>(`/api/v1/workflows/runs${buildQuery(params)}`),

    get: (runId: string) =>
      apiFetch<WorkflowRun>(`/api/v1/workflows/runs/${runId}`),

    trigger: (payload: {
      workflow_type?: string;
      task_id?: string | null;
      risk_level?: "low" | "medium" | "high";
      requires_approval?: boolean;
      action_summary?: string;
      input_json?: Record<string, unknown>;
    }) =>
      apiFetch<WorkflowRun>("/api/v1/workflows/runs", {
        method: "POST",
        body: JSON.stringify(payload),
      }),

    recentEvents: (limit = 25) =>
      apiFetch<{ events: OperantEvent[] }>(
        `/api/v1/events/recent${buildQuery({ limit })}`
      ),
  },

  approvals: {
    list: (params?: { status?: string; limit?: number; offset?: number }) =>
      apiFetch<ApprovalRequest[]>(`/api/v1/approvals${buildQuery(params)}`),

    decide: (
      approvalId: string,
      payload: { decision: "approved" | "rejected"; decision_note?: string }
    ) =>
      apiFetch<ApprovalDecisionResponse>(
        `/api/v1/approvals/${approvalId}/decide`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        }
      ),
  },

  agents: {
    list: () => apiFetch<Agent[]>("/api/v1/agents"),

    create: (payload: {
      name: string;
      description?: string;
      scopes: string[];
    }) =>
      apiFetch<AgentCreateResponse>("/api/v1/agents", {
        method: "POST",
        body: JSON.stringify(payload),
      }),

    revoke: (agentId: string) =>
      apiFetch<Agent>(`/api/v1/agents/${agentId}/revoke`, {
        method: "POST",
      }),
  },

  tools: {
    list: (onlyAuthorized = false) =>
      apiFetch<{ tools: ToolDefinition[] }>(
        `/api/v1/tools${buildQuery({
          only_authorized: onlyAuthorized ? "true" : undefined,
        })}`
      ),

    execute: (
      toolName: string,
      argumentsPayload: Record<string, unknown>,
      agentApiKey?: string
    ) =>
      apiFetch<ToolExecuteResponse>(`/api/v1/tools/${toolName}/execute`, {
        method: "POST",
        body: JSON.stringify({ arguments: argumentsPayload }),
        agentApiKey,
      }),
  },

  auditLogs: {
    list: (params?: {
      actor_type?: string;
      actor_id?: string;
      resource_type?: string;
      action?: string;
      status?: string;
      limit?: number;
      offset?: number;
    }) =>
      apiFetch<AuditLogListResponse>(
        `/api/v1/audit-logs${buildQuery(params)}`
      ),
  },
};
