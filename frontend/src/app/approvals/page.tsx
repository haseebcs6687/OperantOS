"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useOperatingMode } from "@/components/OperatingModeContext";
import { StatusBadge } from "@/components/StatusBadge";
import { LoadError } from "@/components/LoadError";
import { api, ApiError, getStoredUser } from "@/lib/api";
import type { ApprovalRequest } from "@/lib/types";

export default function ApprovalsPage() {
  const { mode } = useOperatingMode();

  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("pending");
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [decidingId, setDecidingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [canDecide, setCanDecide] = useState(false);
  const [feedback, setFeedback] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  async function loadApprovals(filter = statusFilter) {
    setLoading(true);
    setLoadFailed(false);
    try {
      const items = await api.approvals.list({
        status: filter || undefined,
      });
      setApprovals(items);
    } catch {
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setCanDecide(getStoredUser()?.role !== "viewer");
    loadApprovals();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleDecision(
    approvalId: string,
    decision: "approved" | "rejected"
  ) {
    setDecidingId(approvalId);
    setFeedback(null);
    try {
      const res = await api.approvals.decide(approvalId, {
        decision,
        decision_note: notes[approvalId] || undefined,
      });
      setFeedback(
        res.workflow_run_status === "failed"
          ? {
              type: "error",
              text: "Approved, but the action failed and nothing was changed. See Workflows for the reason.",
            }
          : {
              type: "success",
              text: `Request ${res.status}. Workflow is now ${res.workflow_run_status}.`,
            }
      );
      await loadApprovals();
    } catch (err) {
      setFeedback({
        type: "error",
        text:
          err instanceof ApiError ? err.detail : "Failed to submit decision.",
      });
    } finally {
      setDecidingId(null);
    }
  }

  function togglePayload(id: string) {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  }

  return (
    <AppShell
      title="Approvals Inbox"
      subtitle="Human-in-the-loop governance gate for medium and high-risk workflow actions"
    >
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
              Approvals Inbox
            </h1>
            <p className="mt-0.5 text-sm text-[#6B7280]">
              Review paused agent or human workflow actions. Decisions
              immediately resume the underlying LangGraph run.
            </p>
          </div>

          <div className="flex items-center rounded-lg border border-[#E5E7EB] bg-white p-1">
            {(["pending", "approved", "rejected", ""] as const).map((tab) => (
              <button
                key={tab || "all"}
                type="button"
                onClick={() => {
                  setStatusFilter(tab);
                  loadApprovals(tab);
                }}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  statusFilter === tab
                    ? "bg-[#111827] text-white"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                {tab ? tab : "all"}
              </button>
            ))}
          </div>
        </div>

        {mode === "agent" && (
          <div className="rounded-xl border border-orange-200 bg-orange-50/50 px-4 py-3 text-xs text-[#111827]">
            <span className="font-semibold text-[#EA580C]">
              HITL Enforcement Rule:
            </span>{" "}
            Agents can discover approvals via{" "}
            <code className="font-mono">list_approvals</code>, but calling{" "}
            <code className="font-mono">POST /api/v1/approvals/&#123;id&#125;/decide</code>{" "}
            with an agent key returns <code className="font-mono">403 Forbidden</code>.
          </div>
        )}

        {feedback && (
          <div
            className={`rounded-xl border px-4 py-3 text-xs ${
              feedback.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-red-200 bg-red-50 text-red-800"
            }`}
          >
            {feedback.text}
          </div>
        )}

        {loading ? (
          <div className="tactile-card rounded-xl p-8 text-center text-sm text-[#6B7280]">
            Loading approval requests...
          </div>
        ) : loadFailed ? (
          <LoadError what="approval requests" onRetry={() => loadApprovals()} />
        ) : approvals.length === 0 ? (
          <div className="tactile-card rounded-xl p-10 text-center">
            <ShieldCheck className="mx-auto h-8 w-8 text-[#9CA3AF]" />
            <p className="mt-2 text-sm font-medium text-[#111827]">
              No {statusFilter || ""} approval requests
            </p>
            <p className="mt-1 text-xs text-[#6B7280]">
              Trigger a medium or high-risk workflow from Tasks & Projects to
              see an interactive Decision Card here.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {approvals.map((item) => {
              const isExpanded = !!expandedIds[item.id];
              const isPending = item.status === "pending";
              const details = item.payload_json as {
                requester_name?: string;
                requester_note?: string | null;
                task_title?: string | null;
                action?: { tool: string; arguments: Record<string, unknown> } | null;
              };
              return (
                <div
                  key={item.id}
                  className={`tactile-card rounded-2xl p-5 sm:p-6 ${
                    isPending ? "border-l-4 border-l-[#F97316]" : ""
                  }`}
                >
                  <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                    <div className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge value={item.risk_level} uppercase />
                        <StatusBadge value={item.status} />
                        <StatusBadge value={item.requested_by_type} />
                        {mode === "agent" && (
                          <span className="break-all font-mono text-[11px] text-[#6B7280]">
                            run: {item.workflow_run_id}
                          </span>
                        )}
                      </div>
                      <h3 className="text-base font-semibold text-[#111827]">
                        {item.action_summary}
                      </h3>
                      <dl className="space-y-1 text-xs text-[#6B7280]">
                        {details.task_title && (
                          <div>
                            <dt className="inline font-medium text-[#111827]">Task: </dt>
                            <dd className="inline">{details.task_title}</dd>
                          </div>
                        )}
                        <div>
                          <dt className="inline font-medium text-[#111827]">Runs on approval: </dt>
                          <dd className="inline break-all font-mono">
                            {details.action
                              ? `${details.action.tool} ${JSON.stringify(details.action.arguments)}`
                              : details.task_title
                                ? "no action, the task is only marked completed"
                                : "no action, nothing is changed"}
                          </dd>
                        </div>
                        {details.requester_note && (
                          <div>
                            <dt className="inline font-medium text-[#111827]">Requester&apos;s note (unverified): </dt>
                            <dd className="inline">{details.requester_note}</dd>
                          </div>
                        )}
                      </dl>
                      <p className="text-[11px] text-[#6B7280]">
                        Requested by {details.requester_name ?? item.requested_by_type} ·{" "}
                        {new Date(item.created_at).toLocaleString()}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={() => togglePayload(item.id)}
                      className="inline-flex items-center gap-1 self-start rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-2.5 py-1.5 text-xs font-medium text-[#6B7280] hover:text-[#111827]"
                    >
                      {isExpanded ? (
                        <ChevronDown className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5" />
                      )}
                      Payload JSON
                    </button>
                  </div>

                  {isExpanded && (
                    <pre className="mt-4 overflow-x-auto rounded-xl border border-[#E5E7EB] bg-[#F8FAFC] p-3.5 font-mono text-xs text-[#111827]">
                      {JSON.stringify(item.payload_json, null, 2)}
                    </pre>
                  )}

                  {isPending && !canDecide ? (
                    <div className="mt-4 border-t border-[#E5E7EB] pt-3 text-xs text-[#6B7280]">
                      Read-only account: an operator or admin decides this request.
                    </div>
                  ) : isPending ? (
                    <div className="mt-5 flex flex-col gap-3 border-t border-[#E5E7EB] pt-4 sm:flex-row sm:items-center">
                      <input
                        type="text"
                        value={notes[item.id] ?? ""}
                        onChange={(e) =>
                          setNotes((prev) => ({
                            ...prev,
                            [item.id]: e.target.value,
                          }))
                        }
                        placeholder="Optional decision note for audit trail..."
                        className="flex-1 rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs text-[#111827] placeholder-[#9CA3AF] focus:border-[#F97316] focus:outline-none"
                      />
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          disabled={decidingId === item.id}
                          onClick={() => handleDecision(item.id, "rejected")}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-3.5 py-2 text-xs font-medium text-red-700 transition-colors hover:bg-red-50 disabled:opacity-50"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Reject
                        </button>
                        <button
                          type="button"
                          disabled={decidingId === item.id}
                          onClick={() => handleDecision(item.id, "approved")}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white shadow-xs transition-colors hover:bg-[#EA580C] disabled:opacity-50"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {decidingId === item.id ? "Resuming..." : "Approve"}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-4 border-t border-[#E5E7EB] pt-3 text-xs text-[#6B7280]">
                      Decided {item.decided_at ? new Date(item.decided_at).toLocaleString() : ""}
                      {item.decision_note ? ` · Note: "${item.decision_note}"` : ""}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
