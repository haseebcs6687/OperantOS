"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  FolderPlus,
  Play,
  Plus,
  X,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useOperatingMode } from "@/components/OperatingModeContext";
import { StatusBadge } from "@/components/StatusBadge";
import { LoadError } from "@/components/LoadError";
import { api, ApiError } from "@/lib/api";
import type { Agent, Project, Task } from "@/lib/types";

export default function TasksPage() {
  const { mode } = useOperatingMode();

  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [banner, setBanner] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Modals
  const [showProjectModal, setShowProjectModal] = useState(false);
  const [showTaskModal, setShowTaskModal] = useState(false);

  // New Project form
  const [projName, setProjName] = useState("");
  const [projDesc, setProjDesc] = useState("");

  // New Task form
  const [taskProjectId, setTaskProjectId] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [taskDesc, setTaskDesc] = useState("");
  const [taskPriority, setTaskPriority] = useState("medium");
  const [assigneeType, setAssigneeType] = useState<"" | "human" | "agent">("");
  const [assigneeId, setAssigneeId] = useState("");

  // Trigger workflow risk level
  const [triggeringTaskId, setTriggeringTaskId] = useState<string | null>(null);
  const [riskChoice, setRiskChoice] = useState<"low" | "medium" | "high">(
    "high"
  );

  async function loadData(projectFilter = selectedProjectId, status = statusFilter) {
    setLoading(true);
    setLoadFailed(false);
    try {
      const [projList, taskList, agentList] = await Promise.all([
        api.projects.list(),
        api.tasks.list({
          project_id: projectFilter || undefined,
          status: status || undefined,
        }),
        api.agents.list().catch(() => [] as Agent[]),
      ]);
      setProjects(projList);
      setTasks(taskList);
      setAgents(agentList);
      if (!taskProjectId && projList.length > 0) {
        setTaskProjectId(projList[0].id);
      }
    } catch {
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleCreateProject(e: React.FormEvent) {
    e.preventDefault();
    try {
      const created = await api.projects.create({
        name: projName,
        description: projDesc || undefined,
      });
      setProjName("");
      setProjDesc("");
      setShowProjectModal(false);
      setTaskProjectId(created.id);
      setBanner({ type: "success", text: `Project "${created.name}" created.` });
      await loadData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof ApiError ? err.detail : "Failed to create project.",
      });
    }
  }

  async function handleCreateTask(e: React.FormEvent) {
    e.preventDefault();
    try {
      const created = await api.tasks.create({
        project_id: taskProjectId,
        title: taskTitle,
        description: taskDesc || undefined,
        priority: taskPriority,
        assigned_to_type: assigneeType || null,
        assigned_to_id: assigneeType === "agent" && assigneeId ? assigneeId : null,
      });
      setTaskTitle("");
      setTaskDesc("");
      setAssigneeType("");
      setAssigneeId("");
      setShowTaskModal(false);
      setBanner({ type: "success", text: `Task "${created.title}" created.` });
      await loadData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof ApiError ? err.detail : "Failed to create task.",
      });
    }
  }

  async function handleTriggerWorkflow(task: Task) {
    setTriggeringTaskId(task.id);
    try {
      const run = await api.workflows.trigger({
        workflow_type: "task_execution_with_approval",
        task_id: task.id,
        risk_level: riskChoice,
        action_summary: `Execute task "${task.title}" (${riskChoice} risk)`,
      });
      setBanner({
        type: "success",
        text:
          run.status === "awaiting_approval"
            ? `Workflow paused at HITL approval gate for "${task.title}". Review it in Approvals Inbox.`
            : `Workflow completed automatically (${run.status}) for "${task.title}".`,
      });
      await loadData();
    } catch (err) {
      setBanner({
        type: "error",
        text:
          err instanceof ApiError ? err.detail : "Failed to trigger workflow.",
      });
    } finally {
      setTriggeringTaskId(null);
    }
  }

  const projectNameById = new Map(projects.map((p) => [p.id, p.name]));

  return (
    <AppShell
      title="Tasks & Projects"
      subtitle="Shared work queue operated by both human teammates and authorized AI agents"
    >
      <div className="space-y-6">
        {/* Top Bar */}
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-[#111827]">
              Projects & Tasks
            </h1>
            <p className="mt-0.5 text-sm text-[#6B7280]">
              Create projects, assign tasks to humans or agents, and launch
              resumable workflows.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => setShowProjectModal(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-xs font-medium text-[#111827] shadow-2xs hover:bg-[#F8FAFC]"
            >
              <FolderPlus className="h-3.5 w-3.5 text-[#6B7280]" />
              New Project
            </button>
            <button
              type="button"
              onClick={() => setShowTaskModal(true)}
              disabled={projects.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#F97316] px-3.5 py-2 text-xs font-medium text-white shadow-xs hover:bg-[#EA580C] disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" />
              New Task
            </button>
          </div>
        </div>

        {banner && (
          <div
            className={`flex items-center justify-between rounded-xl border px-4 py-3 text-xs ${
              banner.type === "success"
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-red-200 bg-red-50 text-red-800"
            }`}
          >
            <span>{banner.text}</span>
            <button
              type="button"
              onClick={() => setBanner(null)}
              className="ml-4 opacity-70 hover:opacity-100"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Filter Bar */}
        <div className="tactile-card flex flex-wrap items-center justify-between gap-3 rounded-xl p-4">
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={selectedProjectId}
              onChange={(e) => {
                const val = e.target.value;
                setSelectedProjectId(val);
                loadData(val, statusFilter);
              }}
              className="rounded-lg border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#F97316] focus:outline-none"
            >
              <option value="">All Projects ({projects.length})</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.status})
                </option>
              ))}
            </select>

            <select
              value={statusFilter}
              onChange={(e) => {
                const val = e.target.value;
                setStatusFilter(val);
                loadData(selectedProjectId, val);
              }}
              className="rounded-lg border border-[#E5E7EB] bg-white px-3 py-1.5 text-xs font-medium text-[#111827] focus:border-[#F97316] focus:outline-none"
            >
              <option value="">All Statuses</option>
              <option value="todo">todo</option>
              <option value="in_progress">in_progress</option>
              <option value="awaiting_approval">awaiting_approval</option>
              <option value="completed">completed</option>
              <option value="failed">failed</option>
            </select>
          </div>

          <div className="flex items-center gap-2 text-xs text-[#6B7280]">
            <span>Workflow risk preset:</span>
            <select
              value={riskChoice}
              onChange={(e) =>
                setRiskChoice(e.target.value as "low" | "medium" | "high")
              }
              className="rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-2.5 py-1 font-mono text-xs text-[#111827] focus:border-[#F97316] focus:outline-none"
            >
              <option value="low">low (auto-run)</option>
              <option value="medium">medium (HITL gate)</option>
              <option value="high">high (HITL gate)</option>
            </select>
          </div>
        </div>

        {/* Agent Native hint */}
        {mode === "agent" && (
          <div className="rounded-xl border border-orange-200 bg-orange-50/50 px-4 py-3 font-mono text-xs text-[#111827]">
            Tools mapped here: <span className="text-[#EA580C]">list_projects</span> ·{" "}
            <span className="text-[#EA580C]">create_task</span> ·{" "}
            <span className="text-[#EA580C]">update_task_status</span> ·{" "}
            <span className="text-[#EA580C]">trigger_workflow</span>
          </div>
        )}

        {/* Task Table */}
        <div className="tactile-card overflow-hidden rounded-xl">
          {loading ? (
            <div className="p-8 text-center text-sm text-[#6B7280]">
              Loading tasks...
            </div>
          ) : loadFailed ? (
            <LoadError what="tasks" onRetry={() => loadData()} />
          ) : tasks.length === 0 ? (
            <div className="p-10 text-center">
              <p className="text-sm font-medium text-[#111827]">
                No tasks match your current filters
              </p>
              <p className="mt-1 text-xs text-[#6B7280]">
                {projects.length === 0
                  ? "Start by creating a Project, then add Tasks for humans or agents."
                  : "Create a new task or clear your status/project filters."}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[#E5E7EB] bg-[#F8FAFC] text-xs font-medium text-[#6B7280]">
                  <tr>
                    <th className="px-4 py-3">Task</th>
                    <th className="px-4 py-3">Project</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Priority</th>
                    <th className="px-4 py-3">Assignee</th>
                    <th className="px-4 py-3 text-right">Workflow Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB]">
                  {tasks.map((task) => (
                    <tr
                      key={task.id}
                      className="transition-colors hover:bg-[#FAFAF9]"
                    >
                      <td className="px-4 py-3.5">
                        <div className="font-medium text-[#111827]">
                          {task.title}
                        </div>
                        {task.description && (
                          <div className="mt-0.5 line-clamp-1 text-xs text-[#6B7280]">
                            {task.description}
                          </div>
                        )}
                        {mode === "agent" && (
                          <div className="mt-1 font-mono text-[11px] text-[#6B7280]">
                            id: {task.id}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-[#6B7280]">
                        {projectNameById.get(task.project_id) ?? "Unknown"}
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge value={task.status} />
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge value={task.priority} />
                      </td>
                      <td className="px-4 py-3.5">
                        {task.assigned_to_type ? (
                          <StatusBadge value={task.assigned_to_type} />
                        ) : (
                          <span className="text-xs text-[#9CA3AF]">
                            unassigned
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <div className="inline-flex items-center gap-2">
                          {task.status === "awaiting_approval" && (
                            <Link
                              href="/approvals"
                              className="text-xs font-medium text-[#F97316] hover:text-[#EA580C]"
                            >
                              Review Gate
                            </Link>
                          )}
                          <button
                            type="button"
                            disabled={triggeringTaskId === task.id}
                            onClick={() => handleTriggerWorkflow(task)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-[#E5E7EB] bg-white px-2.5 py-1.5 text-xs font-medium text-[#111827] hover:border-orange-300 hover:bg-orange-50/50 disabled:opacity-50"
                          >
                            <Play className="h-3 w-3 text-[#F97316]" />
                            {triggeringTaskId === task.id
                              ? "Starting..."
                              : "Trigger Workflow"}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Create Project Modal */}
      {showProjectModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-[1px]">
          <div className="tactile-card w-full max-w-md rounded-2xl p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#111827]">
                Create Project
              </h2>
              <button
                type="button"
                onClick={() => setShowProjectModal(false)}
                className="text-[#6B7280] hover:text-[#111827]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreateProject} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Project Name
                </label>
                <input
                  type="text"
                  required
                  value={projName}
                  onChange={(e) => setProjName(e.target.value)}
                  placeholder="Q1 Customer Onboarding Automation"
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Description
                </label>
                <textarea
                  rows={3}
                  value={projDesc}
                  onChange={(e) => setProjDesc(e.target.value)}
                  placeholder="Operational goals and scope..."
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowProjectModal(false)}
                  className="rounded-lg border border-[#E5E7EB] px-3.5 py-2 text-xs font-medium text-[#6B7280]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white hover:bg-[#EA580C]"
                >
                  Create Project
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Create Task Modal */}
      {showTaskModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-[1px]">
          <div className="tactile-card w-full max-w-lg rounded-2xl p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#111827]">
                Create Task
              </h2>
              <button
                type="button"
                onClick={() => setShowTaskModal(false)}
                className="text-[#6B7280] hover:text-[#111827]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreateTask} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Project
                </label>
                <select
                  required
                  value={taskProjectId}
                  onChange={(e) => setTaskProjectId(e.target.value)}
                  className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Title
                </label>
                <input
                  type="text"
                  required
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  placeholder="Reconcile vendor invoices"
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-[#111827]">
                  Description
                </label>
                <textarea
                  rows={2}
                  value={taskDesc}
                  onChange={(e) => setTaskDesc(e.target.value)}
                  className="w-full rounded-lg border border-[#E5E7EB] px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#111827]">
                    Priority
                  </label>
                  <select
                    value={taskPriority}
                    onChange={(e) => setTaskPriority(e.target.value)}
                    className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                  >
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                    <option value="urgent">urgent</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#111827]">
                    Assignee Type
                  </label>
                  <select
                    value={assigneeType}
                    onChange={(e) => {
                      setAssigneeType(
                        e.target.value as "" | "human" | "agent"
                      );
                      setAssigneeId("");
                    }}
                    className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                  >
                    <option value="">Unassigned</option>
                    <option value="human">human</option>
                    <option value="agent">agent</option>
                  </select>
                </div>
              </div>
              {assigneeType === "agent" && agents.length > 0 && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#111827]">
                    Assign Specific Agent (optional)
                  </label>
                  <select
                    value={assigneeId}
                    onChange={(e) => setAssigneeId(e.target.value)}
                    className="w-full rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-sm focus:border-[#F97316] focus:outline-none"
                  >
                    <option value="">Any authorized agent</option>
                    {agents
                      .filter((a) => a.status === "active")
                      .map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.name} ({a.api_key_prefix}...)
                        </option>
                      ))}
                  </select>
                </div>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowTaskModal(false)}
                  className="rounded-lg border border-[#E5E7EB] px-3.5 py-2 text-xs font-medium text-[#6B7280]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#F97316] px-4 py-2 text-xs font-medium text-white hover:bg-[#EA580C]"
                >
                  Create Task
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
