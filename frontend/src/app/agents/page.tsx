"use client";

import React, { useEffect, useState } from "react";
import {
  Ban,
  Bot,
  Check,
  Copy,
  KeyRound,
  Play,
  Plus,
  Terminal,
  Wrench,
  X,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useOperatingMode } from "@/components/OperatingModeContext";
import { StatusBadge } from "@/components/StatusBadge";
import { LoadError } from "@/components/LoadError";
import { api, ApiError } from "@/lib/api";
import type { Agent, AgentCreateResponse, ToolDefinition } from "@/lib/types";

const AVAILABLE_SCOPES = [
  "projects:read",
  "projects:write",
  "tasks:read",
  "tasks:write",
  "workflows:read",
  "workflows:trigger",
  "approvals:read",
  "audit:read",
];

export default function AgentsAndToolsPage() {
  const { mode } = useOperatingMode();

  const [tab, setTab] = useState<"identities" | "tools">(
    mode === "agent" ? "tools" : "identities"
  );
  const [agents, setAgents] = useState<Agent[]>([]);
  const [tools, setTools] = useState<ToolDefinition[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Create agent modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [agentName, setAgentName] = useState("");
  const [agentDesc, setAgentDesc] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<string[]>([
    "projects:read",
    "tasks:read",
    "tasks:write",
    "workflows:trigger",
  ]);
  const [createdAgent, setCreatedAgent] = useState<AgentCreateResponse | null>(
    null
  );
  const [copiedKey, setCopiedKey] = useState(false);

  // Tool tester state
  const [activeTool, setActiveTool] = useState<ToolDefinition | null>(null);
  const [toolArgsJson, setToolArgsJson] = useState("{}");
  const [testAgentKey, setTestAgentKey] = useState("");
  const [toolOutput, setToolOutput] = useState<string | null>(null);
  const [toolError, setToolError] = useState<string | null>(null);
  const [executingTool, setExecutingTool] = useState(false);

  useEffect(() => {
    if (mode === "agent") {
      setTab("tools");
    }
  }, [mode]);

  async function loadAll() {
    setLoading(true);
    setError(null);
    const [agentsRes, toolsRes] = await Promise.allSettled([
      api.agents.list(),
      api.tools.list(false),
    ]);
    if (agentsRes.status === "fulfilled") setAgents(agentsRes.value);
    if (toolsRes.status === "fulfilled") {
      setTools(toolsRes.value.tools);
      if (!activeTool && toolsRes.value.tools.length > 0) {
        setActiveTool(toolsRes.value.tools[0]);
      }
    }
    if (agentsRes.status === "rejected" && toolsRes.status === "rejected") {
      setError("Failed to load agents and tools.");
    }
    setLoading(false);
  }

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggleScope(scope: string) {
    setSelectedScopes((prev) =>
      prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]
    );
  }

  async function handleCreateAgent(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const created = await api.agents.create({
        name: agentName,
        description: agentDesc || undefined,
        scopes: selectedScopes,
      });
      setCreatedAgent(created);
      setCopiedKey(false);
      setAgentName("");
      setAgentDesc("");
      setShowCreateModal(false);
      await loadAll();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to create agent."
      );
    }
  }

  async function handleRevoke(agentId: string) {
    setError(null);
    try {
      await api.agents.revoke(agentId);
      await loadAll();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to revoke agent."
      );
    }
  }

  async function handleExecuteTool(e: React.FormEvent) {
    e.preventDefault();
    if (!activeTool) return;
    setToolOutput(null);
    setToolError(null);
    setExecutingTool(true);

    try {
      const parsed = JSON.parse(toolArgsJson || "{}") as Record<
        string,
        unknown
      >;
      const res = await api.tools.execute(
        activeTool.name,
        parsed,
        testAgentKey.trim() || undefined
      );
      setToolOutput(JSON.stringify(res, null, 2));
    } catch (err) {
      if (err instanceof SyntaxError) {
        setToolError("Invalid JSON in tool arguments.");
      } else if (err instanceof ApiError) {
        setToolError(`${err.status}: ${err.detail}`);
      } else {
        setToolError("Tool execution failed.");
      }
    } finally {
      setExecutingTool(false);
    }
  }

  function handleCopyKey(key: string) {
    navigator.clipboard.writeText(key);
    setCopiedKey(true);
  }

  return (
    <AppShell
      title="Agents & Tools"
      subtitle="Manage scoped AI agent credentials and inspect/execute machine-readable tools"
    >
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
              Agents & Tool Registry
            </h1>
            <p className="mt-0.5 text-sm text-[#6B7280]">
              Issue least-privilege <code className="font-mono">op_agent_</code>{" "}
              credentials and inspect OpenAPI/MCP-compatible tool schemas.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center rounded-lg border border-[#E5E7EB] bg-white p-1">
              <button
                type="button"
                onClick={() => setTab("identities")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  tab === "identities"
                    ? "bg-[#111827] text-white"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Bot className="h-3.5 w-3.5" />
                Agent Identities ({agents.length})
              </button>
              <button
                type="button"
                onClick={() => setTab("tools")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  tab === "tools"
                    ? "bg-[#F97316] text-white"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Wrench className="h-3.5 w-3.5" />
                Tool Registry ({tools.length})
              </button>
            </div>

            {tab === "identities" && (
              <button
                type="button"
                onClick={() => setShowCreateModal(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#F97316] px-3.5 py-2 text-xs font-medium text-white shadow-xs hover:bg-[#EA580C]"
              >
                <Plus className="h-3.5 w-3.5" />
                New Agent
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
            {error}
          </div>
        )}

        {tab === "identities" ? (
          <div className="tactile-card overflow-hidden rounded-xl">
            {loading ? (
              <div className="p-8 text-center text-sm text-[#6B7280]">
                Loading agents...
              </div>
            ) : error && agents.length === 0 ? (
              <LoadError what="agents" onRetry={() => window.location.reload()} />
            ) : agents.length === 0 ? (
              <div className="p-10 text-center">
                <Bot className="mx-auto h-8 w-8 text-[#9CA3AF]" />
                <p className="mt-2 text-sm font-medium text-[#111827]">
                  No AI agents registered yet
                </p>
                <p className="mt-1 text-xs text-[#6B7280]">
                  Create an agent identity to issue a scoped{" "}
                  <code className="font-mono">op_agent_...</code> key.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[#E5E7EB]">
                {agents.map((agent) => (
                  <div
                    key={agent.id}
                    className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center"
                  >
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-[#111827]">
                          {agent.name}
                        </span>
                        <StatusBadge value={agent.status} />
                        <span className="rounded bg-[#F8FAFC] px-2 py-0.5 font-mono text-[11px] text-[#6B7280] ring-1 ring-[#E5E7EB]">
                          {agent.api_key_prefix}…
                        </span>
                      </div>
                      {agent.description && (
                        <p className="text-xs text-[#6B7280]">
                          {agent.description}
                        </p>
                      )}
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {agent.scopes.map((s) => (
                          <span
                            key={s}
                            className="rounded-md bg-orange-50 px-2 py-0.5 font-mono text-[11px] text-[#EA580C] ring-1 ring-orange-200/70"
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <div className="text-right font-mono text-[11px] text-[#6B7280]">
                        <div>
                          last active:{" "}
                          {agent.last_active_at
                            ? new Date(agent.last_active_at).toLocaleString()
                            : "never"}
                        </div>
                      </div>
                      {agent.status !== "revoked" && (
                        <button
                          type="button"
                          onClick={() => handleRevoke(agent.id)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50"
                        >
                          <Ban className="h-3.5 w-3.5" />
                          Revoke
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          /* Tool Registry + Inline Tester */
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
            <div className="space-y-3 lg:col-span-3">
              {tools.map((tool) => {
                const isSelected = activeTool?.name === tool.name;
                return (
                  <div
                    key={tool.name}
                    onClick={() => {
                      setActiveTool(tool);
                      setToolOutput(null);
                      setToolError(null);
                    }}
                    className={`tactile-card cursor-pointer rounded-xl p-4 transition-all ${
                      isSelected
                        ? "border-[#F97316] ring-1 ring-[#F97316]/30"
                        : "hover:border-[#D1D5DB]"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-semibold text-[#111827]">
                          {tool.name}
                        </span>
                        <span className="rounded bg-[#F8FAFC] px-2 py-0.5 font-mono text-[11px] text-[#6B7280] ring-1 ring-[#E5E7EB]">
                          {tool.http_method} {tool.endpoint}
                        </span>
                      </div>
                      <span className="rounded-full bg-orange-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#EA580C] ring-1 ring-orange-200">
                        scope: {tool.required_scope}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs text-[#6B7280]">
                      {tool.description}
                    </p>
                    <details className="mt-3">
                      <summary className="cursor-pointer font-mono text-[11px] font-medium text-[#6B7280] hover:text-[#111827]">
                        input_schema (JSON Schema)
                      </summary>
                      <pre className="mt-2 overflow-x-auto rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] p-3 font-mono text-[11px] text-[#111827]">
                        {JSON.stringify(tool.input_schema, null, 2)}
                      </pre>
                    </details>
                  </div>
                );
              })}
            </div>

            {/* Inline Execute Tool Tester */}
            <div className="lg:col-span-2">
              <div className="tactile-card sticky top-20 rounded-xl p-5">
                <div className="flex items-center gap-2">
                  <Terminal className="h-4 w-4 text-[#F97316]" />
                  <h2 className="text-sm font-semibold text-[#111827]">
                    Execute Tool
                  </h2>
                </div>
                <p className="mt-1 text-xs text-[#6B7280]">
                  Test{" "}
                  <code className="font-mono text-[#111827]">
                    POST /api/v1/tools/{activeTool?.name ?? "..."}/execute
                  </code>{" "}
                  against live database state.
                </p>

                <form onSubmit={handleExecuteTool} className="mt-4 space-y-3">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-[#111827]">
                      Tool Name
                    </label>
                    <select
                      value={activeTool?.name ?? ""}
                      onChange={(e) => {
                        const found = tools.find(
                          (t) => t.name === e.target.value
                        );
                        setActiveTool(found ?? null);
                      }}
                      className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 font-mono text-xs focus:border-[#F97316] focus:outline-none"
                    >
                      {tools.map((t) => (
                        <option key={t.name} value={t.name}>
                          {t.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-[#111827]">
                      Optional X-Agent-API-Key (runs as agent instead of JWT)
                    </label>
                    <input
                      type="text"
                      value={testAgentKey}
                      onChange={(e) => setTestAgentKey(e.target.value)}
                      placeholder="op_agent_... (leave blank for signed-in human)"
                      className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 font-mono text-xs focus:border-[#F97316] focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-[#111827]">
                      Arguments (JSON)
                    </label>
                    <textarea
                      rows={5}
                      value={toolArgsJson}
                      onChange={(e) => setToolArgsJson(e.target.value)}
                      className="w-full rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] p-2.5 font-mono text-xs focus:border-[#F97316] focus:outline-none"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={executingTool || !activeTool}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white hover:bg-[#EA580C] disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" />
                    {executingTool ? "Executing..." : "Run Tool"}
                  </button>
                </form>

                {toolError && (
                  <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3 font-mono text-xs text-red-700">
                    {toolError}
                  </div>
                )}

                {toolOutput && (
                  <pre className="mt-3 max-h-64 overflow-auto rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] p-3 font-mono text-[11px] text-[#111827]">
                    {toolOutput}
                  </pre>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Create Agent Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-[1px]">
          <div className="tactile-card w-full max-w-md rounded-2xl p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#111827]">
                Create AI Agent Identity
              </h2>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="text-[#6B7280] hover:text-[#111827]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreateAgent} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Agent Name
                </label>
                <input
                  type="text"
                  required
                  value={agentName}
                  onChange={(e) => setAgentName(e.target.value)}
                  placeholder="triage-orchestrator"
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Description
                </label>
                <input
                  type="text"
                  value={agentDesc}
                  onChange={(e) => setAgentDesc(e.target.value)}
                  placeholder="Triages tasks and initiates approval workflows"
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-2 block text-xs font-medium text-[#111827]">
                  Granted Permission Scopes
                </label>
                <div className="grid grid-cols-2 gap-2">
                  {AVAILABLE_SCOPES.map((scope) => {
                    const checked = selectedScopes.includes(scope);
                    return (
                      <label
                        key={scope}
                        className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 font-mono text-[11px] ${
                          checked
                            ? "border-orange-300 bg-orange-50 text-[#EA580C]"
                            : "border-[#E5E7EB] bg-white text-[#6B7280]"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleScope(scope)}
                          className="accent-[#F97316]"
                        />
                        {scope}
                      </label>
                    );
                  })}
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="rounded-lg border border-[#E5E7EB] px-3.5 py-2 text-xs font-medium text-[#6B7280]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white hover:bg-[#EA580C]"
                >
                  Issue Agent Key
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* One-Time Key Reveal Modal */}
      {createdAgent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-[1px]">
          <div className="tactile-card w-full max-w-lg rounded-2xl p-6">
            <div className="flex items-center gap-2.5">
              <div className="rounded-lg bg-orange-100 p-2 text-[#F97316]">
                <KeyRound className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-[#111827]">
                  Agent API Key Issued
                </h2>
                <p className="text-xs text-[#6B7280]">
                  Copy this credential now — OperantOS stores only its SHA-256
                  hash and will never show it again.
                </p>
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between gap-2 rounded-xl border border-orange-200 bg-[#F8FAFC] p-3">
              <code className="overflow-x-auto font-mono text-xs text-[#111827]">
                {createdAgent.api_key}
              </code>
              <button
                type="button"
                onClick={() => handleCopyKey(createdAgent.api_key)}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-[#111827] px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                {copiedKey ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </>
                )}
              </button>
            </div>

            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setCreatedAgent(null)}
                className="rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white hover:bg-[#EA580C]"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
