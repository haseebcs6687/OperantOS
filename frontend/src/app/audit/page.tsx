"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  ChevronDown,
  ChevronRight,
  Lock,
  RefreshCw,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import { LoadError } from "@/components/LoadError";
import { api, ApiError } from "@/lib/api";
import type { AuditLog } from "@/lib/types";

export default function AuditPage() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [total, setTotal] = useState(0);
  const [actorType, setActorType] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [actionQuery, setActionQuery] = useState("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadLogs(
    nextActorType = actorType,
    nextStatus = statusFilter,
    nextAction = actionQuery
  ) {
    setLoading(true);
    setError(null);
    try {
      const res = await api.auditLogs.list({
        actor_type: nextActorType || undefined,
        status: nextStatus || undefined,
        action: nextAction.trim() || undefined,
        limit: 50,
      });
      setLogs(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Failed to load audit logs."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadLogs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <AppShell
      title="Audit Stream"
      subtitle="Append-only, immutable ledger of every human, agent, and system action"
    >
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
                Immutable Audit Stream
              </h1>
              <span className="inline-flex items-center gap-1 rounded-full border border-[#E5E7EB] bg-white px-2.5 py-0.5 font-mono text-[11px] text-[#6B7280]">
                <Lock className="h-3 w-3 text-[#F97316]" />
                APPEND-ONLY
              </span>
            </div>
            <p className="mt-0.5 text-sm text-[#6B7280]">
              {total} recorded events across API mutations, tool executions, and
              HITL approval decisions.
            </p>
          </div>

          <button
            type="button"
            onClick={() => loadLogs()}
            className="inline-flex items-center gap-2 self-start rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs font-medium text-[#111827] hover:bg-[#F8FAFC]"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 text-[#6B7280] ${
                loading ? "animate-spin" : ""
              }`}
            />
            Refresh
          </button>
        </div>

        {/* Filters */}
        <div className="tactile-card flex flex-wrap items-center gap-3 rounded-xl p-4">
          <select
            value={actorType}
            onChange={(e) => {
              const val = e.target.value;
              setActorType(val);
              loadLogs(val, statusFilter, actionQuery);
            }}
            className="rounded-lg border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#F97316] focus:outline-none"
          >
            <option value="">All Actors</option>
            <option value="human">human</option>
            <option value="agent">agent</option>
            <option value="system">system</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              const val = e.target.value;
              setStatusFilter(val);
              loadLogs(actorType, val, actionQuery);
            }}
            className="rounded-lg border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#F97316] focus:outline-none"
          >
            <option value="">All Outcomes</option>
            <option value="success">success</option>
            <option value="denied">denied</option>
            <option value="failed">failed</option>
          </select>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadLogs(actorType, statusFilter, actionQuery);
            }}
            className="flex flex-1 items-center gap-2"
          >
            <input
              type="text"
              value={actionQuery}
              onChange={(e) => setActionQuery(e.target.value)}
              placeholder="Filter exact action (e.g. task.created, tool.executed)..."
              className="w-full min-w-[200px] rounded-lg border border-[#E5E7EB] bg-white px-3 py-1.5 font-mono text-xs text-[#111827] placeholder-[#9CA3AF] focus:border-[#F97316] focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-lg bg-[#111827] px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
            >
              Apply
            </button>
          </form>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-800">
            {error}
          </div>
        )}

        <div className="tactile-card overflow-hidden rounded-xl">
          {loading ? (
            <div className="p-8 text-center text-sm text-[#6B7280]">
              Loading audit stream...
            </div>
          ) : error ? (
            <div className="p-4">
              <LoadError what="the audit log" onRetry={() => window.location.reload()} />
            </div>
          ) : logs.length === 0 ? (
            <div className="p-10 text-center">
              <Activity className="mx-auto h-8 w-8 text-[#9CA3AF]" />
              <p className="mt-2 text-sm font-medium text-[#111827]">
                No audit entries match these filters
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E5E7EB] bg-[#F8FAFC] font-medium text-[#6B7280]">
                  <tr>
                    <th className="px-4 py-3">Timestamp</th>
                    <th className="px-4 py-3">Actor</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Resource</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Payload</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB]">
                  {logs.map((entry) => {
                    const isOpen = !!expanded[entry.id];
                    return (
                      <React.Fragment key={entry.id}>
                        <tr className="hover:bg-[#FAFAF9]">
                          <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-[#6B7280]">
                            {new Date(entry.created_at).toLocaleString()}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-2">
                              <StatusBadge value={entry.actor_type} />
                              <span className="font-medium text-[#111827]">
                                {entry.actor_name}
                              </span>
                            </div>
                          </td>
                          <td className="px-4 py-3 font-mono font-medium text-[#111827]">
                            {entry.action}
                          </td>
                          <td className="px-4 py-3 font-mono text-[11px] text-[#6B7280]">
                            <span>{entry.resource_type}</span>
                            {entry.resource_id && (
                              <span className="ml-1 text-[#111827]">
                                #{entry.resource_id.slice(0, 8)}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <StatusBadge value={entry.status} />
                          </td>
                          <td className="px-4 py-3 text-right">
                            <button
                              type="button"
                              onClick={() =>
                                setExpanded((prev) => ({
                                  ...prev,
                                  [entry.id]: !prev[entry.id],
                                }))
                              }
                              className="inline-flex items-center gap-1 rounded border border-[#E5E7EB] bg-white px-2 py-1 font-mono text-[11px] text-[#6B7280] hover:text-[#111827]"
                            >
                              {isOpen ? (
                                <ChevronDown className="h-3 w-3" />
                              ) : (
                                <ChevronRight className="h-3 w-3" />
                              )}
                              JSON
                            </button>
                          </td>
                        </tr>
                        {isOpen && (
                          <tr className="bg-[#F8FAFC]">
                            <td colSpan={6} className="px-4 py-3">
                              <pre className="overflow-x-auto rounded-lg border border-[#E5E7EB] bg-white p-3 font-mono text-[11px] text-[#111827]">
                                {JSON.stringify(entry.payload_json, null, 2)}
                              </pre>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
