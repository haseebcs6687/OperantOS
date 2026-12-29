"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  Bot,
  CheckSquare,
  GitBranch,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  User as UserIcon,
  X,
} from "lucide-react";

import {
  api,
  clearStoredAuth,
  getStoredToken,
  getStoredUser,
} from "@/lib/api";
import type { User } from "@/lib/types";
import { useOperatingMode } from "./OperatingModeContext";

interface AppShellProps {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}

const NAV_ITEMS = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/tasks", label: "Tasks & Projects", icon: CheckSquare },
  { href: "/approvals", label: "Approvals Inbox", icon: ShieldCheck },
  { href: "/workflows", label: "Workflows", icon: GitBranch },
  { href: "/agents", label: "Agents & Tools", icon: Bot },
  { href: "/audit", label: "Audit Stream", icon: Activity },
];

export function AppShell({ title, subtitle, children }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { mode, setMode } = useOperatingMode();

  const [user, setUser] = useState<User | null>(null);
  const [pendingApprovals, setPendingApprovals] = useState<number>(0);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [checkedAuth, setCheckedAuth] = useState(false);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    setUser(getStoredUser());
    setCheckedAuth(true);

    api.approvals
      .list({ status: "pending" })
      .then((items) => setPendingApprovals(items.length))
      .catch(() => {
        // ignore badge error if scope doesn't allow approvals:read
      });
  }, [pathname, router]);

  function handleSignOut() {
    clearStoredAuth();
    router.push("/login");
  }

  if (!checkedAuth) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAFAF9]">
        <div className="flex items-center gap-2.5 text-sm text-[#6B7280]">
          <span className="h-2 w-2 animate-pulse rounded-full bg-[#F97316]" />
          Loading OperantOS workspace...
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#FAFAF9] text-[#111827]">
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/20 backdrop-blur-[1px] lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Left Rail */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-[#E5E7EB] bg-white transition-transform duration-150 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-[#E5E7EB] px-5">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#111827] text-white shadow-xs">
              <Layers className="h-4 w-4 text-[#F97316]" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-[#111827]">
                OperantOS
              </div>
              <div className="font-mono text-[10px] uppercase tracking-wider text-[#6B7280]">
                Command Canvas
              </div>
            </div>
          </Link>
          <button
            type="button"
            className="rounded-md p-1 text-[#6B7280] hover:bg-slate-100 lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`group flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-orange-50/80 text-[#111827] ring-1 ring-orange-200/80"
                    : "text-[#6B7280] hover:bg-[#F8FAFC] hover:text-[#111827]"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={`h-4 w-4 ${
                      active
                        ? "text-[#F97316]"
                        : "text-[#6B7280] group-hover:text-[#111827]"
                    }`}
                  />
                  {item.label}
                </span>
                {item.href === "/approvals" && pendingApprovals > 0 && (
                  <span className="rounded-full bg-[#F97316] px-2 py-0.5 font-mono text-[11px] font-semibold text-white">
                    {pendingApprovals}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-[#E5E7EB] p-4">
          <div
            className={`rounded-lg border p-3 text-xs ${
              mode === "agent"
                ? "border-orange-200 bg-orange-50/60"
                : "border-[#E5E7EB] bg-[#F8FAFC]"
            }`}
          >
            <div className="flex items-center justify-between font-medium text-[#111827]">
              <span className="flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    mode === "agent" ? "bg-[#F97316]" : "bg-emerald-500"
                  }`}
                />
                {mode === "agent" ? "Agent Native View" : "Human Operator View"}
              </span>
            </div>
            <p className="mt-1 text-[11px] leading-relaxed text-[#6B7280]">
              {mode === "agent"
                ? "Surfacing JSON schemas, agent scopes, and tool execution metadata."
                : "Focused on oversight, task orchestration, and HITL approvals."}
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-[#E5E7EB] bg-white/90 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-2 sm:gap-3">
            <button
              type="button"
              className="shrink-0 rounded-md border border-[#E5E7EB] p-1.5 text-[#6B7280] hover:bg-[#F8FAFC] lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-xs text-[#6B7280]">
                <span className="hidden sm:inline">OperantOS</span>
                <span className="hidden sm:inline">/</span>
                <span className="truncate font-medium text-[#111827]">{title}</span>
              </div>
              {subtitle && (
                <p className="hidden text-xs text-[#6B7280] sm:block">
                  {subtitle}
                </p>
              )}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            {/* Dual-Mode Switcher Pill */}
            <div
              className="flex items-center rounded-full border border-[#E5E7EB] bg-[#F8FAFC] p-0.5"
              role="group"
              aria-label="Dual-mode switcher"
            >
              <button
                type="button"
                onClick={() => setMode("human")}
                className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-all ${
                  mode === "human"
                    ? "bg-white text-[#111827] shadow-xs ring-1 ring-[#E5E7EB]"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <UserIcon className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Human Operator</span>
                <span className="sr-only sm:hidden">Human</span>
              </button>
              <button
                type="button"
                onClick={() => setMode("agent")}
                className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-all ${
                  mode === "agent"
                    ? "bg-[#F97316] text-white shadow-xs"
                    : "text-[#6B7280] hover:text-[#111827]"
                }`}
              >
                <Bot className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Agent Native</span>
                <span className="sr-only sm:hidden">Agent</span>
              </button>
            </div>

            {/* User Pill & Sign Out */}
            {user && (
              <div className="hidden items-center gap-2 rounded-full border border-[#E5E7EB] bg-white px-3 py-1 md:flex">
                <span className="text-xs font-medium text-[#111827]">
                  {user.full_name}
                </span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] uppercase text-[#6B7280]">
                  {user.role}
                </span>
              </div>
            )}

            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs font-medium text-[#6B7280] transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-700"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
