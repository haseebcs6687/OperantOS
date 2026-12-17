"use client";

import React from "react";

const BADGE_STYLES: Record<string, string> = {
  // General & Lifecycle
  active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",

  // In-flight / Attention / Warm Orange
  in_progress: "bg-orange-50 text-orange-700 border-orange-200",
  running: "bg-orange-50 text-orange-700 border-orange-200",
  awaiting_approval: "bg-amber-50 text-amber-800 border-amber-200",
  pending: "bg-amber-50 text-amber-800 border-amber-200",
  paused: "bg-slate-100 text-slate-700 border-slate-200",
  todo: "bg-slate-100 text-slate-700 border-slate-200",

  // Negative / Revoked / High Risk
  failed: "bg-red-50 text-red-700 border-red-200",
  rejected: "bg-red-50 text-red-700 border-red-200",
  denied: "bg-red-50 text-red-700 border-red-200",
  revoked: "bg-red-50 text-red-700 border-red-200",
  suspended: "bg-amber-50 text-amber-700 border-amber-200",
  high: "bg-red-50 text-red-700 border-red-200",
  urgent: "bg-red-50 text-red-700 border-red-200",
  medium: "bg-orange-50 text-orange-700 border-orange-200",
  low: "bg-slate-100 text-slate-700 border-slate-200",

  // Actor types
  human: "bg-sky-50 text-sky-700 border-sky-200",
  agent: "bg-orange-50 text-orange-700 border-orange-200",
  system: "bg-slate-100 text-slate-600 border-slate-200",
};

export function StatusBadge({
  value,
  uppercase = false,
}: {
  value: string;
  uppercase?: boolean;
}) {
  const key = value.toLowerCase();
  const classes =
    BADGE_STYLES[key] ?? "bg-slate-100 text-slate-700 border-slate-200";
  const label = uppercase
    ? value.replaceAll("_", " ").toUpperCase()
    : value.replaceAll("_", " ");

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-tight ${classes}`}
    >
      {key === "agent" || key === "running" || key === "in_progress" ? (
        <span className="h-1.5 w-1.5 rounded-full bg-orange-500" />
      ) : null}
      {label}
    </span>
  );
}
