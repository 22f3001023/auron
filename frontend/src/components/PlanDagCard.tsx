"use client";

import React from "react";
import {
  AlertOctagon,
  CheckCircle2,
  GitBranch,
  GitMerge,
  Loader2,
  RotateCcw,
  Split,
  Workflow,
} from "lucide-react";
import { DagNodeKind, PlanDagNode } from "@/types/auron";

interface PlanDagCardProps {
  nodes: PlanDagNode[];
  isSimulatingCrash: boolean;
  onSimulateCrashResume: () => void;
}

const KIND_ICON: Record<DagNodeKind, React.ReactNode> = {
  decompose: <Split className="h-3.5 w-3.5 text-sky-400" />,
  branch: <GitBranch className="h-3.5 w-3.5 text-violet-400" />,
  chain: <Workflow className="h-3.5 w-3.5 text-amber-400" />,
  merge: <GitMerge className="h-3.5 w-3.5 text-emerald-400" />,
};

export function PlanDagCard({
  nodes,
  isSimulatingCrash,
  onSimulateCrashResume,
}: PlanDagCardProps) {
  return (
    <div className="my-2 rounded-xl border border-white/[0.08] bg-[#11141a] p-3.5 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-2 w-2 rounded-full bg-emerald-400" />
          <span className="text-xs font-semibold tracking-tight text-zinc-100">
            Execution Plan DAG (Checkpointed)
          </span>
        </div>
        <button
          onClick={onSimulateCrashResume}
          disabled={isSimulatingCrash}
          className="inline-flex items-center gap-1.5 rounded-lg border border-amber-500/35 bg-amber-500/10 px-2.5 py-1 text-[11px] font-medium text-amber-300 transition hover:bg-amber-500/20 disabled:opacity-50"
        >
          {isSimulatingCrash ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <RotateCcw className="h-3 w-3" />
          )}
          {isSimulatingCrash ? "Recovering from ckpt..." : "Simulate Crash & Resume"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {nodes.map((node) => {
          const isCrashed = node.state === "crashed";
          const isRunning = node.state === "running";
          const isResumed = node.state === "resumed";

          return (
            <div
              key={node.id}
              className={`min-w-0 overflow-hidden rounded-lg border p-2.5 transition-[background-color,border-color] duration-200 ease-[cubic-bezier(0.23,1,0.32,1)] ${
                isCrashed
                  ? "border-rose-500/45 bg-rose-500/10"
                  : isRunning
                  ? "border-amber-500/40 bg-amber-500/10"
                  : isResumed
                  ? "border-sky-500/40 bg-sky-500/10"
                  : "border-white/[0.06] bg-[#090a0d]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  {KIND_ICON[node.kind]}
                  <span className="font-mono text-[10px] uppercase text-zinc-400">
                    {node.kind}
                  </span>
                </div>
                <div className="flex items-center gap-1">
                  {node.checkpointId && (
                    <span className="rounded bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                      {node.checkpointId}
                    </span>
                  )}
                  {isCrashed ? (
                    <AlertOctagon className="h-3.5 w-3.5 text-rose-400" />
                  ) : isRunning ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-amber-400" />
                  ) : (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                  )}
                </div>
              </div>
              <div
                className="mt-1.5 truncate text-xs font-medium text-zinc-100"
                title={node.label}
              >
                {node.label.replace(/\/app\/samples\/[^/]+\//g, "")}
              </div>
              <div className="mt-0.5 line-clamp-2 break-words text-[11px] text-zinc-400">
                {node.detail}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
