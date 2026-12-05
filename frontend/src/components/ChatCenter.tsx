"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Bot,
  PanelRightClose,
  PanelRightOpen,
  Send,
  Sparkles,
  User,
} from "lucide-react";
import { ChatMessage, PlanDagNode, Workspace } from "@/types/auron";
import { PlanDagCard } from "./PlanDagCard";
import { UploadDropzone } from "./UploadDropzone";

interface ChatCenterProps {
  workspace: Workspace;
  messages: ChatMessage[];
  dagNodes: PlanDagNode[];
  isStreaming: boolean;
  isSimulatingCrash: boolean;
  isInspectorOpen: boolean;
  onToggleInspector: () => void;
  onSendMessage: (prompt: string) => void;
  onSimulateCrashResume: () => void;
  onFilesUploaded: (files: File[]) => void;
}

const QUICK_PROMPTS = [
  "Explain the raw vs. landed rank flip",
  "Show v1 → v2 revision deltas",
  "Summarize Track 2 site constraints",
];

export function ChatCenter({
  workspace,
  messages,
  dagNodes,
  isStreaming,
  isSimulatingCrash,
  isInspectorOpen,
  onToggleInspector,
  onSendMessage,
  onSimulateCrashResume,
  onFilesUploaded,
}: ChatCenterProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;
    setInput("");
    onSendMessage(trimmed);
  };

  return (
    <main className="flex h-full min-w-0 flex-1 flex-col bg-zinc-950">
      {/* Top Bar */}
      <header className="flex items-center justify-between border-b border-zinc-800/80 px-5 py-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="truncate text-sm font-semibold text-zinc-100">
              {workspace.name}
            </h1>
            <span className="rounded-md bg-zinc-800 px-2 py-0.5 font-mono text-[10px] text-zinc-300">
              {workspace.sampleId}
            </span>
          </div>
          <p className="truncate text-xs text-zinc-400">{workspace.subtitle}</p>
        </div>
        <button
          onClick={onToggleInspector}
          className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs font-medium text-zinc-300 transition hover:bg-zinc-800 hover:text-zinc-100"
          title="Toggle Inspector Drawer"
        >
          {isInspectorOpen ? (
            <>
              <PanelRightClose className="h-4 w-4" />
              <span className="hidden sm:inline">Hide Inspector</span>
            </>
          ) : (
            <>
              <PanelRightOpen className="h-4 w-4" />
              <span className="hidden sm:inline">Open Inspector</span>
            </>
          )}
        </button>
      </header>

      {/* Streaming Chat Feed */}
      <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
        <div className="mx-auto max-w-3xl space-y-6">
          {messages.map((msg) => (
            <div key={msg.id} className="flex gap-3.5">
              <div
                className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${
                  msg.role === "assistant"
                    ? "bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30"
                    : "bg-zinc-800 text-zinc-300"
                }`}
              >
                {msg.role === "assistant" ? (
                  <Bot className="h-4 w-4" />
                ) : (
                  <User className="h-4 w-4" />
                )}
              </div>
              <div className="min-w-0 flex-1">
                <div className="mb-1 flex items-center gap-2">
                  <span className="text-xs font-semibold text-zinc-200">
                    {msg.role === "assistant" ? "Auron Copilot" : "You"}
                  </span>
                  <span className="text-[10px] text-zinc-500">
                    {msg.timestamp}
                  </span>
                </div>

                <div className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-200">
                  {msg.content}
                  {msg.isStreaming && (
                    <span className="ml-1 inline-block h-3.5 w-1.5 animate-pulse bg-emerald-400 align-middle" />
                  )}
                </div>

                {msg.showDagCard && (
                  <PlanDagCard
                    nodes={dagNodes}
                    isSimulatingCrash={isSimulatingCrash}
                    onSimulateCrashResume={onSimulateCrashResume}
                  />
                )}

                {msg.showUploadCard && (
                  <UploadDropzone onFilesSelected={onFilesUploaded} />
                )}
              </div>
            </div>
          ))}
          <div ref={endRef} />
        </div>
      </div>

      {/* Composer */}
      <div className="border-t border-zinc-800/80 bg-zinc-950 px-4 py-3.5 sm:px-8">
        <div className="mx-auto max-w-3xl">
          <div className="mb-2.5 flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                disabled={isStreaming}
                onClick={() => onSendMessage(q)}
                className="inline-flex items-center gap-1 rounded-full border border-zinc-800 bg-zinc-900/80 px-2.5 py-1 text-[11px] text-zinc-300 transition hover:border-zinc-700 hover:bg-zinc-800 disabled:opacity-50"
              >
                <Sparkles className="h-3 w-3 text-emerald-400" />
                {q}
              </button>
            ))}
          </div>

          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2 rounded-xl border border-zinc-800 bg-zinc-900 px-3 py-2 focus-within:border-emerald-500/50"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Auron about bid leveling, rank flips, citations, or crash recovery..."
              className="flex-1 bg-transparent text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!input.trim() || isStreaming}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500 text-zinc-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
