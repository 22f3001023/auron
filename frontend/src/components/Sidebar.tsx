"use client";

import React from "react";
import {
  Building2,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  FolderKanban,
  HardHat,
  History,
  Layers,
  MessageSquarePlus,
  Zap,
} from "lucide-react";
import { ChatMessage, MultiDayRun, SampleId, Workspace } from "@/types/auron";

interface SidebarProps {
  workspaces: Workspace[];
  activeSampleId: SampleId;
  activeRunId: string;
  isLiveBackend: boolean;
  chatMessages: ChatMessage[];
  onSelectSample: (sampleId: SampleId) => void;
  onSelectRun: (runId: string) => void;
  onNewChat: () => void;
}

const SAMPLE_META: Record<
  SampleId,
  { label: string; badge: string; icon: React.ReactNode }
> = {
  dc_mep: {
    label: "dc_mep",
    badge: "15 BOQ • v2",
    icon: <Zap className="h-3.5 w-3.5 text-emerald-400" />,
  },
  civil_structural: {
    label: "civil_structural",
    badge: "5 BOQ • v1",
    icon: <HardHat className="h-3.5 w-3.5 text-amber-400" />,
  },
  mixed_gc: {
    label: "mixed_gc",
    badge: "5 BOQ • v1",
    icon: <Building2 className="h-3.5 w-3.5 text-sky-400" />,
  },
};

export function Sidebar({
  workspaces,
  activeSampleId,
  activeRunId,
  isLiveBackend,
  chatMessages,
  onSelectSample,
  onSelectRun,
  onNewChat,
}: SidebarProps) {
  const activeWorkspace =
    workspaces.find((w) => w.sampleId === activeSampleId) || workspaces[0];
  const userQueries = chatMessages.filter((m) => m.role === "user");

  return (
    <aside className="flex h-full w-72 shrink-0 flex-col border-r border-zinc-800/80 bg-zinc-950 text-zinc-200">
      {/* Brand Header */}
      <div className="flex items-center justify-between border-b border-zinc-800/80 px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15 ring-1 ring-emerald-500/30">
            <Cpu className="h-4 w-4 text-emerald-400" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-zinc-100">
              Auron
            </div>
            <div className="text-[11px] text-zinc-400">
              Procurement Command
            </div>
          </div>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ${
            isLiveBackend
              ? "bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30"
              : "bg-zinc-800 text-zinc-400 ring-1 ring-zinc-700"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              isLiveBackend ? "bg-emerald-400" : "bg-amber-400"
            }`}
          />
          {isLiveBackend ? "LIVE" : "DEMO"}
        </span>
      </div>

      <div className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
        <button
          onClick={onNewChat}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs font-medium text-emerald-300 transition hover:bg-emerald-500/20"
        >
          <MessageSquarePlus className="h-3.5 w-3.5" />
          New Chat
        </button>

        {/* Workspaces List */}
        <div>
          <div className="mb-2 flex items-center gap-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            <FolderKanban className="h-3.5 w-3.5" />
            Workspaces
          </div>
          <div className="space-y-1">
            {workspaces.map((ws) => {
              const isActive = ws.sampleId === activeSampleId;
              return (
                <button
                  key={ws.id}
                  onClick={() => onSelectSample(ws.sampleId)}
                  className={`w-full rounded-lg px-2.5 py-2 text-left transition ${
                    isActive
                      ? "bg-zinc-800/90 text-zinc-100 ring-1 ring-zinc-700"
                      : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                  }`}
                >
                  <div className="truncate text-xs font-medium">{ws.name}</div>
                  <div className="mt-0.5 truncate text-[11px] text-zinc-500">
                    {ws.subtitle}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Multi-Day Runs */}
        <div>
          <div className="mb-2 flex items-center gap-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            <Layers className="h-3.5 w-3.5" />
            Multi-Day Runs
          </div>
          <div className="space-y-1.5">
            {activeWorkspace.runs.map((run: MultiDayRun) => {
              const isActive = run.id === activeRunId;
              return (
                <button
                  key={run.id}
                  onClick={() => onSelectRun(run.id)}
                  className={`flex w-full items-start gap-2.5 rounded-lg px-2.5 py-2 text-left transition ${
                    isActive
                      ? "bg-emerald-500/10 text-zinc-100 ring-1 ring-emerald-500/30"
                      : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
                  }`}
                >
                  <div className="mt-0.5">
                    {run.status === "completed" ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                    ) : (
                      <Clock className="h-3.5 w-3.5 text-amber-400" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-xs font-semibold text-zinc-200">
                        {run.dayLabel}
                      </span>
                      <span className="rounded bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px] text-zinc-300">
                        {run.revision}
                      </span>
                    </div>
                    <div className="truncate text-[11px] text-zinc-400">
                      {run.title}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Chat History */}
        <div>
          <div className="mb-2 flex items-center gap-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            <History className="h-3.5 w-3.5" />
            Chat History ({userQueries.length})
          </div>
          {userQueries.length === 0 ? (
            <div className="px-2 text-[11px] text-zinc-500">
              No prompts yet for this workspace.
            </div>
          ) : (
            <div className="space-y-1">
              {userQueries.slice(-6).reverse().map((q) => (
                <div
                  key={q.id}
                  className="rounded-lg border border-zinc-800/70 bg-zinc-900/50 px-2.5 py-1.5"
                >
                  <div className="truncate text-[11px] text-zinc-200">
                    {q.content}
                  </div>
                  <div className="mt-0.5 text-[10px] text-zinc-500">
                    {q.timestamp}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 1-Click Sample Loaders */}
        <div>
          <div className="mb-2 flex items-center gap-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            <Database className="h-3.5 w-3.5" />
            1-Click Sample Loaders
          </div>
          <div className="grid grid-cols-1 gap-1.5">
            {(Object.keys(SAMPLE_META) as SampleId[]).map((sampleId) => {
              const meta = SAMPLE_META[sampleId];
              const isActive = sampleId === activeSampleId;
              return (
                <button
                  key={sampleId}
                  onClick={() => onSelectSample(sampleId)}
                  className={`flex items-center justify-between rounded-lg border px-2.5 py-2 text-xs transition ${
                    isActive
                      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                      : "border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 hover:bg-zinc-900"
                  }`}
                >
                  <span className="flex items-center gap-2 font-mono text-[11px]">
                    {meta.icon}
                    {meta.label}
                  </span>
                  <span className="text-[10px] text-zinc-500">{meta.badge}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="border-t border-zinc-800/80 px-4 py-2.5 text-[11px] text-zinc-500">
        Auron Core • Rust + Next.js + OpenSandbox
      </div>
    </aside>
  );
}
