"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  ChevronDown,
  ChevronRight,
  GitBranch,
  Play,
  X,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { LoadError } from "@/components/LoadError";
import { api, ApiError } from "@/lib/api";
import type { Task, WorkflowRun } from "@/lib/types";

const BASE_STEPS = [
  { key: "validate_input", label: "Validate Input" },
  { key: "prepare_execution", label: "Prepare Plan" },
  { key: "approval_gate", label: "Approval Gate" },
  { key: "execute_action", label: "Execute Action" },
];

export default function WorkflowsPage() {
  const [runs, setRuns] = useState<WorkflowRun[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Launch modal
  const [showLaunch, setShowLaunch] = useState(false);
  const [workflowType, setWorkflowType] = useState(
    "task_execution_with_approval"
  );
  const [selectedTaskId, setSelectedTaskId] = useState("");
  const [riskLevel, setRiskLevel] = useState<"low" | "medium" | "high">("high");
  const [actionSummary, setActionSummary] = useState("");

  async function loadRuns(filter = statusFilter) {
    setLoading(true);
    try {
      const [runList, taskList] = await Promise.all([
        api.workflows.list({ status: filter || undefined }),
        api.tasks.list().catch(() => [] as Task[]),
      ]);
      setRuns(runList);
      setTasks(taskList);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to load workflows."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadRuns();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleLaunchWorkflow(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.workflows.trigger({
        workflow_type: workflowType,
        task_id: selectedTaskId || null,
        risk_level: riskLevel,
        action_summary: actionSummary || undefined,
      });
      setShowLaunch(false);
      setActionSummary("");
      setSelectedTaskId("");
      await loadRuns();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to launch workflow."
      );
    }
  }

  function renderStepProgression(run: WorkflowRun) {
    const completedSteps = Array.isArray(run.state_json?.completed_steps)
      ? (run.state_json.completed_steps as string[])
      : [];
    const isRejected = run.status === "rejected";
    const steps = isRejected
      ? [
          ...BASE_STEPS.slice(0, 3),
          { key: "handle_rejection", label: "Rejected" },
        ]
      : BASE_STEPS;

    return (
      <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {steps.map((step, index) => {
          const isDone = completedSteps.includes(step.key);
          const isPausedHere =
            run.status === "awaiting_approval" &&
            step.key === "approval_gate";
          const isRejectedEnd =
            isRejected && step.key === "handle_rejection";

          return (
            <div
              key={step.key}
              className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-xs ${
                isRejectedEnd
                  ? "border-red-200 bg-red-50 text-red-700"
                  : isPausedHere
                    ? "border-orange-300 bg-orange-50 text-[#EA580C]"
                    : isDone
                      ? "border-emerald-200 bg-emerald-50/70 text-emerald-800"
                      : "border-[#E5E7EB] bg-[#F8FAFC] text-[#6B7280]"
              }`}
            >
              <span
                className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full font-mono text-[10px] font-semibold ${
                  isRejectedEnd
                    ? "bg-red-600 text-white"
                    : isPausedHere
                      ? "bg-[#F97316] text-white"
                      : isDone
                        ? "bg-emerald-600 text-white"
                        : "bg-slate-200 text-[#6B7280]"
                }`}
              >
                {isDone && !isPausedHere && !isRejectedEnd ? (
                  <Check className="h-3 w-3" />
                ) : (
                  index + 1
                )}
              </span>
              <span className="truncate font-medium">{step.label}</span>
            </div>
          );
        })}
      </div>
    );
  }

  return (
    <AppShell
      title="Workflows"
      subtitle="Resumable LangGraph state machines persisted in PostgreSQL"
    >
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
              Workflow Runs
            </h1>
            <p className="mt-0.5 text-sm text-[#6B7280]">
              Inspect execution progress, checkpointed state, and approval gate
              transitions.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              value={statusFilter}
              onChange={(e) => {
                const val = e.target.value;
                setStatusFilter(val);
                loadRuns(val);
              }}
              className="rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs font-medium text-[#111827] focus:border-[#F97316] focus:outline-none"
            >
              <option value="">All Statuses</option>
              <option value="pending">pending</option>
              <option value="running">running</option>
              <option value="awaiting_approval">awaiting_approval</option>
              <option value="completed">completed</option>
              <option value="rejected">rejected</option>
              <option value="failed">failed</option>
            </select>

            <button
              type="button"
              onClick={() => setShowLaunch(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#F97316] px-3.5 py-2 text-xs font-medium text-white shadow-xs hover:bg-[#EA580C]"
            >
              <Play className="h-3.5 w-3.5" />
              Start Workflow
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
            {error}
          </div>
        )}

        {loading ? (
          <div className="tactile-card rounded-xl p-8 text-center text-sm text-[#6B7280]">
            Loading workflow runs...
          </div>
        ) : error && runs.length === 0 ? (
          <LoadError what="workflow runs" onRetry={() => window.location.reload()} />
        ) : runs.length === 0 ? (
          <div className="tactile-card rounded-xl p-10 text-center">
            <GitBranch className="mx-auto h-8 w-8 text-[#9CA3AF]" />
            <p className="mt-2 text-sm font-medium text-[#111827]">
              No workflow runs found
            </p>
            <p className="mt-1 text-xs text-[#6B7280]">
              Click &ldquo;Start Workflow&rdquo; or trigger one from any task.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {runs.map((run) => {
              const isOpen = !!expanded[run.id];
              return (
                <div key={run.id} className="tactile-card rounded-2xl p-5">
                  <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-sm font-semibold text-[#111827]">
                          {run.workflow_type}
                        </span>
                        <StatusBadge value={run.status} />
                        <StatusBadge value={run.triggered_by_type} />
                      </div>
                      <p className="font-mono text-[11px] text-[#6B7280]">
                        run_id: {run.id} · created{" "}
                        {new Date(run.created_at).toLocaleString()}
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      {run.status === "awaiting_approval" && (
                        <Link
                          href="/approvals"
                          className="rounded-lg bg-orange-50 px-3 py-1.5 text-xs font-medium text-[#EA580C] ring-1 ring-orange-200 hover:bg-orange-100"
                        >
                          Decide in Inbox →
                        </Link>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          setExpanded((prev) => ({
                            ...prev,
                            [run.id]: !prev[run.id],
                          }))
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-2.5 py-1.5 text-xs font-medium text-[#6B7280] hover:text-[#111827]"
                      >
                        {isOpen ? (
                          <ChevronDown className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronRight className="h-3.5 w-3.5" />
                        )}
                        state_json
                      </button>
                    </div>
                  </div>

                  {renderStepProgression(run)}

                  {run.error_message && (
                    <div className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                      {run.error_message}
                    </div>
                  )}

                  {isOpen && (
                    <pre className="mt-4 overflow-x-auto rounded-xl border border-[#E5E7EB] bg-[#F8FAFC] p-3.5 font-mono text-xs text-[#111827]">
                      {JSON.stringify(run.state_json, null, 2)}
                    </pre>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {showLaunch && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-[1px]">
          <div className="tactile-card w-full max-w-md rounded-2xl p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#111827]">
                Start Resumable Workflow
              </h2>
              <button
                type="button"
                onClick={() => setShowLaunch(false)}
                className="text-[#6B7280] hover:text-[#111827]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleLaunchWorkflow} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Workflow Type
                </label>
                <select
                  value={workflowType}
                  onChange={(e) => setWorkflowType(e.target.value)}
                  className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 font-mono text-xs focus:border-[#F97316] focus:outline-none"
                >
                  <option value="task_execution_with_approval">
                    task_execution_with_approval
                  </option>
                  <option value="project_launch_review">
                    project_launch_review
                  </option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Linked Task (optional)
                </label>
                <select
                  value={selectedTaskId}
                  onChange={(e) => setSelectedTaskId(e.target.value)}
                  className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs focus:border-[#F97316] focus:outline-none"
                >
                  <option value="">No task linked</option>
                  {tasks.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.title} ({t.status})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Risk Level
                </label>
                <select
                  value={riskLevel}
                  onChange={(e) =>
                    setRiskLevel(e.target.value as "low" | "medium" | "high")
                  }
                  className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs focus:border-[#F97316] focus:outline-none"
                >
                  <option value="low">low (skips approval gate)</option>
                  <option value="medium">medium (pauses for approval)</option>
                  <option value="high">high (pauses for approval)</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Action Summary
                </label>
                <input
                  type="text"
                  value={actionSummary}
                  onChange={(e) => setActionSummary(e.target.value)}
                  placeholder="Deploy production billing update"
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-xs focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowLaunch(false)}
                  className="rounded-lg border border-[#E5E7EB] px-3.5 py-2 text-xs font-medium text-[#6B7280]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white hover:bg-[#EA580C]"
                >
                  Launch Run
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
