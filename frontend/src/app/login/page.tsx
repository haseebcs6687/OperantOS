"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Layers, Lock, Mail, User as UserIcon } from "lucide-react";

import {
  api,
  ApiError,
  setStoredToken,
  setStoredUser,
} from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("session") === "expired") {
      setError("Your session expired, so the last request was not carried out. Sign in again.");
    }
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      if (mode === "register") {
        await api.auth.register({
          email,
          full_name: fullName,
          password,
        });
      }
      const tokenRes = await api.auth.login({ email, password });
      setStoredToken(tokenRes.access_token);
      setStoredUser(tokenRes.user);
      router.push("/");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError("Unable to reach OperantOS backend API.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#FAFAF9] px-4 py-12">
      <div className="w-full max-w-md">
        {/* Brand Header */}
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#111827] text-white shadow-sm">
            <Layers className="h-5 w-5 text-[#F97316]" />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-[#111827]">
            OperantOS
          </h1>
          <p className="mt-1 text-sm text-[#6B7280]">
            Agent-Native Business Operating System
          </p>
        </div>

        {/* Auth Card */}
        <div className="tactile-card rounded-2xl p-6 sm:p-8">
          <div className="mb-6 grid grid-cols-2 rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] p-1">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`rounded-md py-1.5 text-xs font-medium transition-all ${
                mode === "login"
                  ? "bg-white text-[#111827] shadow-xs"
                  : "text-[#6B7280] hover:text-[#111827]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`rounded-md py-1.5 text-xs font-medium transition-all ${
                mode === "register"
                  ? "bg-white text-[#111827] shadow-xs"
                  : "text-[#6B7280] hover:text-[#111827]"
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="mb-1.5 block text-xs font-medium text-[#111827]">
                  Full Name
                </label>
                <div className="relative">
                  <UserIcon className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#6B7280]" />
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Ada Lovelace"
                    className="w-full rounded-lg border border-[#E5E7EB] bg-white py-2 pr-3 pl-9 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#F97316] focus:outline-none focus:ring-2 focus:ring-orange-500/15"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#111827]">
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#6B7280]" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="operator@operantos.dev"
                  className="w-full rounded-lg border border-[#E5E7EB] bg-white py-2 pr-3 pl-9 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#F97316] focus:outline-none focus:ring-2 focus:ring-orange-500/15"
                />
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#111827]">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-[#6B7280]" />
                <input
                  type="password"
                  required
                  minLength={mode === "register" ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-lg border border-[#E5E7EB] bg-white py-2 pr-3 pl-9 text-sm text-[#111827] placeholder-[#9CA3AF] focus:border-[#F97316] focus:outline-none focus:ring-2 focus:ring-orange-500/15"
                />
              </div>
              {mode === "register" && (
                <p className="mt-1 text-[11px] text-[#6B7280]">
                  First registered account becomes <code className="font-mono">admin</code>; later sign-ups are read-only <code className="font-mono">viewer</code> accounts until an admin changes the role.
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-[#F97316] px-4 py-2.5 text-sm font-medium text-white shadow-xs transition-colors hover:bg-[#EA580C] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading
                ? "Authenticating..."
                : mode === "login"
                  ? "Sign In to Command Canvas"
                  : "Register & Sign In"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>
        </div>

        <p className="mt-6 text-center font-mono text-[11px] text-[#6B7280]">
          Unified Human + Agent Control Plane · FastAPI + LangGraph
        </p>
      </div>
    </div>
  );
}
