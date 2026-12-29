export type UserRole = "admin" | "operator" | "viewer";
export type ActorType = "human" | "agent" | "system";
export type AgentStatus = "active" | "suspended" | "revoked";
export type ProjectStatus = "active" | "paused" | "archived";
export type TaskStatus =
  | "todo"
  | "in_progress"
  | "awaiting_approval"
  | "completed"
  | "failed";
export type TaskPriority = "low" | "medium" | "high" | "urgent";
export type WorkflowStatus =
  | "pending"
  | "running"
  | "awaiting_approval"
  | "completed"
  | "rejected"
  | "failed";
export type RiskLevel = "low" | "medium" | "high";
export type ApprovalStatus = "pending" | "approved" | "rejected";
export type AuditStatus = "success" | "denied" | "failed";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole | string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface ActorIdentity {
  actor_type: "human" | "agent";
  id: string;
  name: string;
  role_or_scopes: string | string[];
}

export interface Agent {
  id: string;
  name: string;
  description: string | null;
  api_key_prefix: string;
  scopes: string[];
  status: AgentStatus | string;
  created_by_user_id: string;
  created_at: string;
  last_active_at: string | null;
}

export interface AgentCreateResponse extends Agent {
  api_key: string;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  status: ProjectStatus | string;
  owner_id: string;
  created_at: string;
  updated_at: string;
}

export interface Task {
  id: string;
  project_id: string;
  title: string;
  description: string | null;
  status: TaskStatus | string;
  priority: TaskPriority | string;
  assigned_to_type: "human" | "agent" | null;
  assigned_to_id: string | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface ApprovalRequest {
  id: string;
  workflow_run_id: string;
  requested_by_type: ActorType | string;
  requested_by_id: string | null;
  action_summary: string;
  risk_level: RiskLevel | string;
  payload_json: Record<string, unknown>;
  status: ApprovalStatus | string;
  decided_by_user_id: string | null;
  decision_note: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface ApprovalDecisionResponse extends ApprovalRequest {
  workflow_run_status: string;
}

export interface WorkflowRun {
  id: string;
  workflow_type: string;
  status: WorkflowStatus | string;
  input_json: Record<string, unknown>;
  state_json: Record<string, unknown>;
  current_step: string;
  error_message: string | null;
  triggered_by_type: "human" | "agent" | string;
  triggered_by_id: string;
  task_id: string | null;
  created_at: string;
  updated_at: string;
  approval_requests: ApprovalRequest[];
}

export interface OperantEvent {
  event_type: string;
  actor: {
    actor_type: string;
    id: string | null;
    name: string;
  };
  resource_id: string | null;
  payload: Record<string, unknown>;
  timestamp: string;
}

export interface AuditLog {
  id: string;
  actor_type: ActorType | string;
  actor_id: string | null;
  actor_name: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: AuditStatus | string;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLog[];
  total: number;
  limit: number;
  offset: number;
}

export interface ToolDefinition {
  name: string;
  description: string;
  required_scope: string;
  risk_level: RiskLevel | string;
  http_method: string;
  endpoint: string;
  input_schema: Record<string, unknown>;
  authorized: boolean;
}

export interface ToolExecuteResponse {
  tool_name: string;
  status: string;
  result: unknown;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  dependencies: {
    database: string;
    redis: string;
  };
}
