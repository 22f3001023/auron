"use client";

import React, { useState } from "react";
import {
  BookOpen,
  Bot,
  Building2,
  CheckCircle2,
  Clock,
  Cpu,
  FolderPlus,
  HardHat,
  History,
  Layers,
  MessageSquarePlus,
  Settings,
  X,
  Zap,
} from "lucide-react";
import { ChatMessage, MultiDayRun, SampleId, Workspace } from "@/types/auron";

interface SidebarProps {
  workspaces: Workspace[];
  activeSampleId: string;
  activeRunId: string;
  isLiveBackend: boolean;
  chatMessages: ChatMessage[];
  kbCount?: number;
  agentCount?: number;
  isMobileOpen?: boolean;
  onCloseMobile?: () => void;
  onSelectSample: (sampleId: string) => void;
  onSelectRun: (runId: string) => void;
  onNewChat: () => void;
  onCreateProject: (name: string) => Promise<void>;
  onOpenProjectSettings: (workspace: Workspace) => void;
  onOpenKnowledgeBases: () => void;
  onOpenVerticalAgents: () => void;
}

const SAMPLE_ICON: Record<SampleId, React.ReactNode> = {
  dc_mep: <Zap className="h-3.5 w-3.5 text-emerald-400" />,
  civil_structural: <HardHat className="h-3.5 w-3.5 text-amber-400" />,
  mixed_gc: <Building2 className="h-3.5 w-3.5 text-sky-400" />,
};

export function Sidebar({
  workspaces,
  activeSampleId,
  activeRunId,
  isLiveBackend,
  chatMessages,
  kbCount = 0,
  agentCount = 0,
  isMobileOpen = false,
  onCloseMobile,
  onSelectSample,
  onSelectRun,
  onNewChat,
  onCreateProject,
  onOpenProjectSettings,
  onOpenKnowledgeBases,
  onOpenVerticalAgents,
}: SidebarProps) {
  const [showNewProject, setShowNewProject] = useState(false);
  const [newProjectName, setNewProjectName] = useState("");
  const [creatingProject, setCreatingProject] = useState(false);

  const activeWorkspace =
    workspaces.find(
      (w) => w.sampleId === activeSampleId || w.id === activeSampleId
    ) || workspaces[0];
  const userQueries = chatMessages.filter((m) => m.role === "user");

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newProjectName.trim()) return;
    setCreatingProject(true);
    try {
      await onCreateProject(newProjectName.trim());
      setNewProjectName("");
      setShowNewProject(false);
    } finally {
      setCreatingProject(false);
    }
  };

  const sidebarContent = (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-white/[0.075] bg-[#090a0d] text-zinc-200">
      {/* Brand Header */}
      <div className="flex items-center justify-between border-b border-white/[0.075] px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/12 ring-1 ring-emerald-500/30">
            <Cpu className="h-4 w-4 text-emerald-400" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-zinc-100">
              Auron
            </div>
            <div className="text-[11px] text-zinc-400">
              Track 1 &amp; 3 Command
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-medium tracking-wide ${
              isLiveBackend
                ? "bg-emerald-500/12 text-emerald-300 ring-1 ring-emerald-500/30"
                : "bg-zinc-800/90 text-zinc-400 ring-1 ring-white/10"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isLiveBackend ? "bg-emerald-400" : "bg-amber-400"
              }`}
            />
            {isLiveBackend ? "LIVE" : "DEMO"}
          </span>
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              className="rounded-md p-1 text-zinc-400 hover:bg-white/5 hover:text-zinc-200 md:hidden"
              aria-label="Close navigation"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Primary Action */}
      <div className="px-3 pt-3">
        <button
          onClick={() => {
            onNewChat();
            onCloseMobile?.();
          }}
          className="btn-press flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-500/12 px-3 py-2 text-xs font-medium text-emerald-300 ring-1 ring-emerald-500/30 hover:bg-emerald-500/20"
        >
          <MessageSquarePlus className="h-3.5 w-3.5" />
          New Chat Thread
        </button>
      </div>

      {/* Scrollable Navigation */}
      <div className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {/* Projects */}
        <section>
          <div className="mb-1.5 flex items-center justify-between px-1.5">
            <span className="text-[11px] font-medium text-zinc-400">
              Projects
            </span>
            <button
              onClick={() => setShowNewProject((v) => !v)}
              className="btn-press inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-emerald-400 hover:bg-emerald-500/10"
              title="Create New Project"
            >
              <FolderPlus className="h-3 w-3" />
              New
            </button>
          </div>

          {showNewProject && (
            <form
              onSubmit={handleCreateProject}
              className="mb-2 flex items-center gap-1.5 rounded-lg border border-white/10 bg-[#13161c] p-1.5"
            >
              <input
                type="text"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="Project name..."
                autoFocus
                className="min-w-0 flex-1 bg-transparent px-1.5 text-xs text-zinc-100 placeholder-zinc-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={creatingProject || !newProjectName.trim()}
                className="rounded-md bg-emerald-500 px-2 py-1 text-[11px] font-semibold text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-40"
              >
                Create
              </button>
            </form>
          )}

          <div className="space-y-0.5">
            {workspaces.map((ws) => {
              const isActive =
                ws.sampleId === activeSampleId || ws.id === activeSampleId;
              const sampleIcon =
                ws.sampleId && SAMPLE_ICON[ws.sampleId as SampleId];
              const kbAttachedCount =
                (ws.knowledge_base_ids ?? ws.knowledgeBaseIds ?? []).length;

              return (
                <div
                  key={ws.id}
                  className={`group flex items-center gap-1.5 rounded-lg px-2 py-1.5 transition ${
                    isActive
                      ? "bg-[#151922] text-zinc-100 ring-1 ring-white/10"
                      : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
                  }`}
                >
                  <button
                    onClick={() => {
                      onSelectSample(String(ws.sampleId || ws.id));
                      onCloseMobile?.();
                    }}
                    className="flex min-w-0 flex-1 items-center gap-2 text-left"
                  >
                    <span className="shrink-0 opacity-90">
                      {sampleIcon || (
                        <span className="inline-block h-2 w-2 rounded-full bg-emerald-400/80" />
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <span className="truncate text-xs font-medium">
                          {ws.name}
                        </span>
                        {kbAttachedCount > 0 && (
                          <span className="shrink-0 rounded bg-sky-500/15 px-1 text-[9px] font-medium text-sky-300">
                            {kbAttachedCount} KB
                          </span>
                        )}
                      </div>
                      <div className="truncate text-[10px] text-zinc-500">
                        {ws.subtitle}
                      </div>
                    </div>
                  </button>
                  <button
                    onClick={() => onOpenProjectSettings(ws)}
                    className="hover-reveal shrink-0 rounded-md p-1 text-zinc-500 transition hover:bg-white/10 hover:text-zinc-200"
                    title="Project Settings"
                    aria-label={`Settings for ${ws.name}`}
                  >
                    <Settings className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })}
          </div>
        </section>

        {/* Knowledge & Vertical Agents */}
        <section>
          <div className="mb-1.5 px-1.5 text-[11px] font-medium text-zinc-400">
            Workspace Tools
          </div>
          <div className="space-y-1">
            <button
              onClick={onOpenKnowledgeBases}
              className="btn-press flex w-full items-center justify-between rounded-lg border border-white/[0.06] bg-[#11141a] px-2.5 py-2 text-xs text-zinc-200 hover:border-sky-500/40 hover:bg-sky-500/10"
            >
              <span className="flex items-center gap-2">
                <BookOpen className="h-3.5 w-3.5 text-sky-400" />
                <span>Knowledge Bases</span>
              </span>
              <span className="rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-400">
                {kbCount}
              </span>
            </button>
            <button
              onClick={onOpenVerticalAgents}
              className="btn-press flex w-full items-center justify-between rounded-lg border border-white/[0.06] bg-[#11141a] px-2.5 py-2 text-xs text-zinc-200 hover:border-emerald-500/40 hover:bg-emerald-500/10"
            >
              <span className="flex items-center gap-2">
                <Bot className="h-3.5 w-3.5 text-emerald-400" />
                <span>Vertical Agents</span>
              </span>
              <span className="rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] tabular-nums text-zinc-400">
                {agentCount}
              </span>
            </button>
          </div>
        </section>

        {/* Multi-Day Runs */}
        {activeWorkspace && activeWorkspace.runs.length > 0 && (
          <section>
            <div className="mb-1.5 flex items-center gap-1.5 px-1.5 text-[11px] font-medium text-zinc-400">
              <Layers className="h-3 w-3 text-zinc-500" />
              <span>Multi-Day Runs</span>
            </div>
            <div className="space-y-1">
              {activeWorkspace.runs.map((run: MultiDayRun) => {
                const isActive = run.id === activeRunId;
                return (
                  <button
                    key={run.id}
                    onClick={() => onSelectRun(run.id)}
                    className={`flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left transition ${
                      isActive
                        ? "bg-emerald-500/10 text-zinc-100 ring-1 ring-emerald-500/30"
                        : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-200"
                    }`}
                  >
                    {run.status === "completed" ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    ) : (
                      <Clock className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-1">
                        <span className="text-[11px] font-medium text-zinc-200">
                          {run.dayLabel}
                        </span>
                        <span className="rounded bg-white/[0.06] px-1 font-mono text-[10px] text-zinc-400">
                          {run.revision}
                        </span>
                      </div>
                      <div className="truncate text-[10px] text-zinc-500">
                        {run.title}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        )}

        {/* Recent Prompts */}
        <section>
          <div className="mb-1.5 flex items-center justify-between px-1.5 text-[11px] font-medium text-zinc-400">
            <span className="flex items-center gap-1.5">
              <History className="h-3 w-3 text-zinc-500" />
              Recent Prompts
            </span>
            <span className="font-mono text-[10px] tabular-nums text-zinc-500">
              {userQueries.length}
            </span>
          </div>
          {userQueries.length === 0 ? (
            <div className="px-2 py-1 text-[11px] text-zinc-500">
              No prompts yet in this project.
            </div>
          ) : (
            <div className="space-y-1">
              {userQueries.slice(-5).reverse().map((q) => (
                <div
                  key={q.id}
                  className="rounded-lg bg-white/[0.03] px-2.5 py-1.5 ring-1 ring-white/[0.05]"
                >
                  <div className="truncate text-[11px] text-zinc-300">
                    {q.content}
                  </div>
                  <div className="mt-0.5 text-[10px] text-zinc-500">
                    {q.timestamp}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Footer */}
      <div className="border-t border-white/[0.075] px-4 py-2.5 text-[11px] text-zinc-500">
        Auron Core • Rust + Next.js
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden h-full md:block">{sidebarContent}</div>
      {isMobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div
            className="motion-backdrop fixed inset-0 bg-black/65 backdrop-blur-xs"
            onClick={onCloseMobile}
          />
          <div className="motion-drawer-left relative z-50 h-full">{sidebarContent}</div>
        </div>
      )}
    </>
  );
}
