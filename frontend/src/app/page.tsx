"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  Bot,
  CheckSquare,
  FolderKanban,
  GitBranch,
  RefreshCw,
  ShieldAlert,
  Terminal,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useOperatingMode } from "@/components/OperatingModeContext";
import { StatusBadge } from "@/components/StatusBadge";
import { LoadError } from "@/components/LoadError";
import { api } from "@/lib/api";
import type {
  Agent,
  ApprovalRequest,
  OperantEvent,
  Project,
  Task,
  WorkflowRun,
} from "@/lib/types";

export default function OverviewPage() {
  const { mode } = useOperatingMode();

  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [events, setEvents] = useState<OperantEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);

  async function loadOverview() {
    setLoading(true);
    const [projRes, taskRes, appRes, agentRes, runRes, evtRes] =
      await Promise.allSettled([
        api.projects.list(),
        api.tasks.list(),
        api.approvals.list({ status: "pending" }),
        api.agents.list(),
        api.workflows.list({ limit: 5 }),
        api.workflows.recentEvents(12),
      ]);

    if (projRes.status === "fulfilled") setProjects(projRes.value);
    if (taskRes.status === "fulfilled") setTasks(taskRes.value);
    if (appRes.status === "fulfilled") setApprovals(appRes.value);
    if (agentRes.status === "fulfilled") setAgents(agentRes.value);
    if (runRes.status === "fulfilled") setRuns(runRes.value);
    if (evtRes.status === "fulfilled") setEvents(evtRes.value.events);
    setLoadFailed([projRes, taskRes, appRes, runRes].some((r) => r.status === "rejected"));
    setLoading(false);
  }

  useEffect(() => {
    loadOverview();
  }, []);

  const activeProjectsCount = projects.filter(
    (p) => p.status === "active"
  ).length;
  const openTasksCount = tasks.filter(
    (t) => t.status !== "completed" && t.status !== "failed"
  ).length;
  const activeAgentsCount = agents.filter((a) => a.status === "active").length;

  const metrics = [
    {
      label: "Active Projects",
      value: activeProjectsCount,
      sub: `${projects.length} total workspaces`,
      href: "/tasks",
      icon: FolderKanban,
      accent: false,
    },
    {
      label: "Open Tasks",
      value: openTasksCount,
      sub: `${tasks.length} total tasks`,
      href: "/tasks",
      icon: CheckSquare,
      accent: false,
    },
    {
      label: "Pending Approvals",
      value: approvals.length,
      sub: approvals.length > 0 ? "Requires human decision" : "Inbox clear",
      href: "/approvals",
      icon: ShieldAlert,
      accent: approvals.length > 0,
    },
    {
      label: "Active Agents",
      value: activeAgentsCount,
      sub: `${agents.length} registered identities`,
      href: "/agents",
      icon: Bot,
      accent: false,
    },
  ];

  return (
    <AppShell
      title="Overview"
      subtitle="Unified operational pulse across human operators, AI agents, and resumable workflows"
    >
      {loadFailed && (
        <div className="mb-6">
          <LoadError what="the latest data" onRetry={loadOverview} />
        </div>
      )}
      <div className="space-y-6">
        {/* Header Row */}
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
              Command Overview
            </h1>
            <p className="mt-0.5 text-sm text-[#6B7280]">
              {mode === "agent"
                ? "Agent Native mode: inspecting machine-readable tool surfaces, active identities, and state transitions."
                : "Human Operator mode: monitor active execution, review HITL gates, and audit system mutations."}
            </p>
          </div>
          <button
            type="button"
            onClick={loadOverview}
            disabled={loading}
            className="inline-flex items-center gap-2 self-start rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs font-medium text-[#111827] shadow-2xs transition-colors hover:bg-[#F8FAFC]"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 text-[#6B7280] ${
                loading ? "animate-spin" : ""
              }`}
            />
            Refresh Pulse
          </button>
        </div>

        {/* Agent Native Banner */}
        {mode === "agent" && (
          <div className="tactile-card flex flex-col justify-between gap-3 rounded-xl border-orange-200 bg-orange-50/50 p-4 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 rounded-lg bg-[#F97316] p-2 text-white">
                <Terminal className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-semibold text-[#111827]">
                  Agent-Native Control Plane Active
                </div>
                <p className="mt-0.5 text-xs text-[#6B7280]">
                  Agents authenticate via{" "}
                  <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] text-[#111827] ring-1 ring-[#E5E7EB]">
                    X-Agent-API-Key: op_agent_...
                  </code>{" "}
                  and discover typed schemas at{" "}
                  <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] text-[#111827] ring-1 ring-[#E5E7EB]">
                    GET /api/v1/tools
                  </code>
                  .
                </p>
              </div>
            </div>
            <Link
              href="/agents"
              className="inline-flex items-center gap-1.5 self-start rounded-lg bg-[#F97316] px-3 py-2 text-xs font-medium text-white transition-colors hover:bg-[#EA580C] sm:self-center"
            >
              Open Tool Registry
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        )}

        {/* Metric Cards */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {metrics.map((m) => {
            const Icon = m.icon;
            return (
              <Link
                key={m.label}
                href={m.href}
                className={`tactile-card group rounded-xl p-5 transition-all hover:border-[#D1D5DB] hover:shadow-sm ${
                  m.accent ? "border-orange-300 bg-orange-50/25" : ""
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[#6B7280]">
                    {m.label}
                  </span>
                  <div
                    className={`rounded-lg p-2 ${
                      m.accent
                        ? "bg-orange-100 text-[#F97316]"
                        : "bg-[#F8FAFC] text-[#6B7280] group-hover:text-[#111827]"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                </div>
                <div className="mt-3 flex items-baseline justify-between">
                  <span className="text-2xl font-semibold tracking-tight text-[#111827]">
                    {m.value}
                  </span>
                  <ArrowUpRight className="h-4 w-4 text-[#9CA3AF] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-[#F97316]" />
                </div>
                <p className="mt-1 text-xs text-[#6B7280]">{m.sub}</p>
              </Link>
            );
          })}
        </div>

        {/* Main Split: Recent Events + Recent Workflows & Quick Links */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Event Feed */}
          <div className="tactile-card rounded-xl p-5 lg:col-span-2">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-[#F97316]" />
                <h2 className="text-sm font-semibold text-[#111827]">
                  Live Event Stream
                </h2>
              </div>
              <Link
                href="/audit"
                className="text-xs font-medium text-[#F97316] hover:text-[#EA580C]"
              >
                View Audit Log →
              </Link>
            </div>

            {events.length === 0 ? (
              <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#F8FAFC] p-8 text-center">
                <p className="text-sm font-medium text-[#111827]">
                  No recent Redis events yet
                </p>
                <p className="mt-1 text-xs text-[#6B7280]">
                  Trigger a workflow or decide an approval to stream real-time
                  events here (or start Redis via{" "}
                  <code className="font-mono">docker compose up -d</code>).
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[#E5E7EB]">
                {events.map((evt, idx) => (
                  <div
                    key={`${evt.timestamp}-${idx}`}
                    className="flex flex-col justify-between gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs font-medium text-[#111827]">
                          {evt.event_type}
                        </span>
                        <StatusBadge value={evt.actor.actor_type} />
                        <span className="text-xs text-[#6B7280]">
                          by {evt.actor.name}
                        </span>
                      </div>
                      {evt.resource_id && (
                        <p className="mt-0.5 truncate font-mono text-[11px] text-[#6B7280]">
                          resource: {evt.resource_id}
                        </p>
                      )}
                    </div>
                    <span className="shrink-0 font-mono text-[11px] text-[#6B7280]">
                      {new Date(evt.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Recent Workflows & Quick Links */}
          <div className="space-y-6">
            <div className="tactile-card rounded-xl p-5">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <GitBranch className="h-4 w-4 text-[#F97316]" />
                  <h2 className="text-sm font-semibold text-[#111827]">
                    Recent Workflows
                  </h2>
                </div>
                <Link
                  href="/workflows"
                  className="text-xs font-medium text-[#F97316] hover:text-[#EA580C]"
                >
                  All Runs →
                </Link>
              </div>
              {runs.length === 0 ? (
                <p className="text-xs text-[#6B7280]">
                  No workflow runs recorded yet.
                </p>
              ) : (
                <div className="space-y-3">
                  {runs.map((run) => (
                    <div
                      key={run.id}
                      className="rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate font-mono text-xs font-medium text-[#111827]">
                          {run.workflow_type}
                        </span>
                        <StatusBadge value={run.status} />
                      </div>
                      <div className="mt-1.5 flex items-center justify-between font-mono text-[11px] text-[#6B7280]">
                        <span>step: {run.current_step}</span>
                        <span>{run.triggered_by_type}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="tactile-card rounded-xl p-5">
              <h2 className="text-sm font-semibold text-[#111827]">
                Quick Actions
              </h2>
              <div className="mt-3 grid grid-cols-1 gap-2">
                <Link
                  href="/tasks"
                  className="flex items-center justify-between rounded-lg border border-[#E5E7EB] px-3 py-2 text-xs font-medium text-[#111827] hover:border-orange-300 hover:bg-orange-50/40"
                >
                  <span>Create Project or Task</span>
                  <ArrowUpRight className="h-3.5 w-3.5 text-[#F97316]" />
                </Link>
                <Link
                  href="/approvals"
                  className="flex items-center justify-between rounded-lg border border-[#E5E7EB] px-3 py-2 text-xs font-medium text-[#111827] hover:border-orange-300 hover:bg-orange-50/40"
                >
                  <span>Review Pending Approvals</span>
                  <ArrowUpRight className="h-3.5 w-3.5 text-[#F97316]" />
                </Link>
                <Link
                  href="/agents"
                  className="flex items-center justify-between rounded-lg border border-[#E5E7EB] px-3 py-2 text-xs font-medium text-[#111827] hover:border-orange-300 hover:bg-orange-50/40"
                >
                  <span>Issue Agent Key / Test Tools</span>
                  <ArrowUpRight className="h-3.5 w-3.5 text-[#F97316]" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
