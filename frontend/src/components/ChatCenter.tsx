"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Bot,
  PanelRightClose,
  PanelRightOpen,
  Paperclip,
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
  isRunningGoal: boolean;
  isInspectorOpen: boolean;
  onToggleInspector: () => void;
  onSendMessage: (prompt: string) => void;
  onSimulateCrashResume: () => void;
  onRunTrack1Goal: () => void;
  onFilesUploaded: (files: File[]) => void;
}

const QUICK_PROMPTS = [
  "Explain the raw vs. landed rank flip",
  "Show v1 → v2 revision deltas",
  "Summarize Track 2 site constraints",
];

function renderInline(text: string): React.ReactNode {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={i} className="font-semibold text-zinc-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={i}
          className="rounded bg-zinc-800/90 px-1.5 py-0.5 font-mono text-xs text-emerald-300"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

function renderFormattedContent(content: string): React.ReactNode {
  const segments = content.split(/(```[\s\S]*?```)/g);
  return segments.map((seg, segIdx) => {
    if (seg.startsWith("```") && seg.endsWith("```")) {
      const inner = seg.slice(3, -3).replace(/^[a-zA-Z0-9_-]+\n/, "");
      return (
        <pre
          key={`code-${segIdx}`}
          className="my-2 overflow-x-auto rounded-lg border border-zinc-800 bg-zinc-900/90 p-3 font-mono text-xs leading-relaxed text-emerald-200"
        >
          <code>{inner}</code>
        </pre>
      );
    }

    return seg.split("\n").map((line, lineIdx) => {
      const trimmed = line.trim();
      const isBullet = trimmed.startsWith("- ") || trimmed.startsWith("* ");
      const text = isBullet ? trimmed.slice(2) : line;
      const parts = renderInline(text);

      if (isBullet) {
        return (
          <div key={`${segIdx}-${lineIdx}`} className="flex gap-2 pl-1">
            <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400/80" />
            <span className="flex-1">{parts}</span>
          </div>
        );
      }

      if (!trimmed) {
        return <div key={`${segIdx}-${lineIdx}`} className="h-2" />;
      }

      return <div key={`${segIdx}-${lineIdx}`}>{parts}</div>;
    });
  });
}

export function ChatCenter({
  workspace,
  messages,
  dagNodes,
  isStreaming,
  isSimulatingCrash,
  isRunningGoal,
  isInspectorOpen,
  onToggleInspector,
  onSendMessage,
  onSimulateCrashResume,
  onRunTrack1Goal,
  onFilesUploaded,
}: ChatCenterProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);
  const attachRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "auto" });
  }, [messages.length, isStreaming]);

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
                    {msg.role === "assistant" ? "Auron Orchestrator" : "You"}
                  </span>
                  <span className="text-[10px] text-zinc-500">
                    {msg.timestamp}
                  </span>
                </div>

                <div className="space-y-1 text-sm leading-relaxed text-zinc-200">
                  {renderFormattedContent(msg.content)}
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
            <button
              type="button"
              disabled={isStreaming || isRunningGoal}
              onClick={onRunTrack1Goal}
              className="inline-flex items-center gap-1 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-[11px] font-medium text-emerald-300 transition hover:border-emerald-400/60 hover:bg-emerald-500/25 disabled:opacity-50"
            >
              <Sparkles className="h-3 w-3 text-emerald-400" />
              {isRunningGoal
                ? "Running Track 1 Plan..."
                : "Run Track 1: Site Safety & Crane Readiness Plan"}
            </button>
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
            <button
              type="button"
              disabled={isStreaming}
              onClick={() => attachRef.current?.click()}
              title="Upload Excel, PDF, Word, Photo, Audio, or Log"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-700/80 bg-zinc-800/70 text-zinc-300 transition hover:bg-zinc-700 hover:text-zinc-100 disabled:opacity-40"
            >
              <Paperclip className="h-4 w-4" />
            </button>
            <input
              ref={attachRef}
              type="file"
              multiple
              accept=".xlsx,.xls,.csv,.pdf,.docx,.doc,.png,.jpg,.jpeg,.webp,.wav,.mp3,.m4a,.ogg,.txt,.md,.json"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files.length > 0) {
                  onFilesUploaded(Array.from(e.target.files));
                  e.target.value = "";
                }
              }}
            />
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Auron about bid leveling, rank flips, citations, or upload docs..."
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
