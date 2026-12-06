"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Bot,
  ChevronDown,
  ChevronUp,
  Menu,
  PanelRightClose,
  PanelRightOpen,
  Paperclip,
  Play,
  Send,
  Settings,
  Upload,
} from "lucide-react";
import {
  ChatMessage,
  PlanDagNode,
  TokenUsage,
  VerticalAgent,
  Workspace,
} from "@/types/auron";
import { PlanDagCard } from "./PlanDagCard";
import { UploadDropzone } from "./UploadDropzone";

interface ChatCenterProps {
  workspace: Workspace;
  messages: ChatMessage[];
  dagNodes: PlanDagNode[];
  agents: VerticalAgent[];
  selectedAgentId: string | null;
  onSelectAgent: (agentId: string | null) => void;
  isStreaming: boolean;
  isSimulatingCrash: boolean;
  isRunningGoal: boolean;
  isInspectorOpen: boolean;
  onOpenMobileSidebar?: () => void;
  onOpenProjectSettings?: () => void;
  onToggleInspector: () => void;
  onSendMessage: (prompt: string) => void;
  onSimulateCrashResume: () => void;
  onRunTrack1Goal: () => void;
  onFilesUploaded: (files: File[]) => void;
}

const QUICK_PROMPTS = [
  "Explain the raw vs. landed rank flip",
  "Show v1 → v2 revision deltas",
  "Audit hidden exclusions & unit traps",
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
          className="rounded bg-white/[0.07] px-1.5 py-0.5 font-mono text-[12px] text-emerald-300"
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
          className="my-2.5 overflow-x-auto rounded-xl border border-white/[0.08] bg-[#090a0d] p-3.5 font-mono text-xs leading-relaxed text-emerald-200"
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
          <div key={`${segIdx}-${lineIdx}`} className="flex gap-2.5 pl-1">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400/80" />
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

function formatK(k: number, tokens: number): string {
  if (k > 0) return `${k.toFixed(1).replace(/\.0$/, "")}k`;
  return `${(tokens / 1000).toFixed(1)}k`;
}

function formatUsageTooltip(usage: TokenUsage): string {
  const parts = [
    `Exact: ${usage.total_tokens.toLocaleString()} tokens (${usage.prompt_tokens.toLocaleString()} in / ${usage.completion_tokens.toLocaleString()} out)`,
  ];
  if (usage.model) parts.push(`Model: ${usage.model}`);
  if (typeof usage.cost_usd === "number") {
    parts.push(`Cost: $${usage.cost_usd.toFixed(4)}`);
  }
  if (usage.estimated) parts.push("Estimated (offline/fallback)");
  return parts.join(" • ");
}

export function ChatCenter({
  workspace,
  messages,
  dagNodes,
  agents,
  selectedAgentId,
  onSelectAgent,
  isStreaming,
  isSimulatingCrash,
  isRunningGoal,
  isInspectorOpen,
  onOpenMobileSidebar,
  onOpenProjectSettings,
  onToggleInspector,
  onSendMessage,
  onSimulateCrashResume,
  onRunTrack1Goal,
  onFilesUploaded,
}: ChatCenterProps) {
  const [input, setInput] = useState("");
  const [showUploadPanel, setShowUploadPanel] = useState(false);
  const [showDagPanel, setShowDagPanel] = useState(true);
  const endRef = useRef<HTMLDivElement | null>(null);
  const attachRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "auto" });
  }, [messages.length, isStreaming]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  const submitPrompt = () => {
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;
    setInput("");
    onSendMessage(trimmed);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitPrompt();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitPrompt();
    }
  };

  const attachedKbCount =
    (workspace.knowledge_base_ids ?? workspace.knowledgeBaseIds ?? []).length;
  const hasInstructions = Boolean(workspace.instructions?.trim());
  const selectedAgent = agents.find((a) => a.agent_id === selectedAgentId);

  return (
    <main className="flex h-full min-w-0 flex-1 flex-col bg-[#0c0e12]">
      {/* Top Header */}
      <header className="flex items-center justify-between gap-3 border-b border-white/[0.075] bg-[#0c0e12]/95 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-2.5">
          {onOpenMobileSidebar && (
            <button
              type="button"
              onClick={onOpenMobileSidebar}
              className="rounded-lg border border-white/10 bg-white/[0.03] p-1.5 text-zinc-300 hover:bg-white/[0.08] md:hidden"
              aria-label="Open projects navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
          )}
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="truncate text-sm font-semibold tracking-tight text-zinc-100">
                {workspace.name}
              </h1>
              {workspace.sampleId && (
                <span className="rounded-md bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                  {workspace.sampleId}
                </span>
              )}
              {attachedKbCount > 0 && (
                <span className="inline-flex items-center gap-1 rounded-md bg-sky-500/12 px-1.5 py-0.5 text-[10px] font-medium text-sky-300 ring-1 ring-sky-500/25">
                  <BookOpen className="h-2.5 w-2.5" />
                  {attachedKbCount} KB
                </span>
              )}
              {hasInstructions && (
                <span className="rounded-md bg-emerald-500/12 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300 ring-1 ring-emerald-500/25">
                  Custom Instructions
                </span>
              )}
            </div>
            <p className="truncate text-xs text-zinc-400">
              {workspace.subtitle}
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {onOpenProjectSettings && (
            <button
              type="button"
              onClick={onOpenProjectSettings}
              className="btn-press inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-[#13161c] px-2.5 py-1.5 text-xs font-medium text-zinc-300 hover:border-white/15 hover:text-zinc-100"
              title="Project instructions & knowledge bases"
            >
              <Settings className="h-3.5 w-3.5" />
              <span className="hidden lg:inline">Project Settings</span>
            </button>
          )}
          <button
            type="button"
            onClick={onToggleInspector}
            className="btn-press inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-[#13161c] px-2.5 py-1.5 text-xs font-medium text-zinc-300 hover:border-white/15 hover:text-zinc-100"
            title="Toggle Inspector Drawer"
          >
            {isInspectorOpen ? (
              <>
                <PanelRightClose className="h-4 w-4" />
                <span className="hidden sm:inline">Inspector</span>
              </>
            ) : (
              <>
                <PanelRightOpen className="h-4 w-4" />
                <span className="hidden sm:inline">Inspector</span>
              </>
            )}
          </button>
        </div>
      </header>

      {/* Streaming Chat Feed */}
      <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-8">
        <div className="mx-auto max-w-3xl space-y-6">
          {messages.map((msg) => {
            const isUser = msg.role === "user";

            if (isUser) {
              return (
                <div key={msg.id} className="motion-reveal flex justify-end">
                  <div className="max-w-[82%] rounded-2xl rounded-br-sm border border-white/[0.08] bg-[#161a23] px-4 py-2.5 text-sm leading-relaxed text-zinc-100 shadow-sm">
                    <div className="whitespace-pre-wrap">{msg.content}</div>
                    <div className="mt-1 text-right text-[10px] text-zinc-500">
                      {msg.timestamp}
                    </div>
                  </div>
                </div>
              );
            }

            return (
              <div key={msg.id} className="motion-reveal flex gap-3.5">
                <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-emerald-500/12 text-emerald-400 ring-1 ring-emerald-500/30">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="mb-1.5 flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-zinc-100">
                      {msg.agentName || "Auron Orchestrator"}
                    </span>
                    {msg.agentName && (
                      <span className="rounded-md bg-emerald-500/12 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300 ring-1 ring-emerald-500/25">
                        Vertical Agent
                      </span>
                    )}
                    <span className="text-[10px] text-zinc-500">
                      {msg.timestamp}
                    </span>
                  </div>

                  <div className="space-y-1.5 text-[14px] leading-relaxed text-zinc-200">
                    {renderFormattedContent(msg.content)}
                    {msg.isStreaming && (
                      <span className="ml-1 inline-block h-3.5 w-1.5 animate-pulse bg-emerald-400 align-middle" />
                    )}
                  </div>

                  {msg.usage && !msg.isStreaming && (
                    <div className="motion-fade mt-2.5 flex items-center">
                      <span
                        title={formatUsageTooltip(msg.usage)}
                        className="inline-flex items-center gap-1 rounded-md border border-white/[0.07] bg-[#13161c] px-2 py-0.5 font-mono text-[10px] tabular-nums text-zinc-400"
                      >
                        {msg.usage.estimated ? "~" : ""}
                        {formatK(msg.usage.total_k, msg.usage.total_tokens)}{" "}
                        tokens (↑
                        {formatK(msg.usage.prompt_k, msg.usage.prompt_tokens)} ↓
                        {formatK(
                          msg.usage.completion_k,
                          msg.usage.completion_tokens
                        )}
                        )
                      </span>
                    </div>
                  )}

                  {msg.showDagCard && dagNodes.length > 0 && (
                    <div className="mt-3">
                      <button
                        type="button"
                        onClick={() => setShowDagPanel((v) => !v)}
                        className="mb-1.5 inline-flex items-center gap-1.5 text-[11px] font-medium text-zinc-400 hover:text-zinc-200"
                      >
                        {showDagPanel ? (
                          <ChevronUp className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronDown className="h-3.5 w-3.5" />
                        )}
                        {showDagPanel
                          ? `Hide Plan DAG (${dagNodes.length} stages)`
                          : `Show Plan DAG (${dagNodes.length} stages)`}
                      </button>
                      {showDagPanel && (
                        <div className="motion-reveal">
                          <PlanDagCard
                            nodes={dagNodes}
                            isSimulatingCrash={isSimulatingCrash}
                            onSimulateCrashResume={onSimulateCrashResume}
                          />
                        </div>
                      )}
                    </div>
                  )}

                  {msg.showUploadCard && (
                    <div className="mt-2.5">
                      <button
                        type="button"
                        onClick={() => setShowUploadPanel((v) => !v)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.08] bg-[#13161c] px-2.5 py-1 text-[11px] font-medium text-zinc-300 transition hover:border-white/15 hover:text-zinc-100"
                      >
                        <Upload className="h-3 w-3 text-emerald-400" />
                        {showUploadPanel
                          ? "Hide BOQ / Quote Uploader"
                          : "Upload BOQ, Vendor Quotes, or Specs"}
                      </button>
                      {showUploadPanel && (
                        <div className="motion-reveal">
                          <UploadDropzone onFilesSelected={onFilesUploaded} />
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
          <div ref={endRef} />
        </div>
      </div>

      {/* Floating Composer Dock */}
      <div className="border-t border-white/[0.075] bg-[#0c0e12] px-4 py-3 sm:px-8">
        <div className="mx-auto max-w-3xl">
          {/* Quick Actions Row */}
          <div className="mb-2.5 flex items-center gap-1.5 overflow-x-auto pb-0.5">
            <button
              type="button"
              disabled={isStreaming || isRunningGoal}
              onClick={onRunTrack1Goal}
              className="btn-press inline-flex shrink-0 items-center gap-1.5 rounded-full border border-emerald-500/35 bg-emerald-500/12 px-3 py-1 text-[11px] font-medium text-emerald-300 hover:bg-emerald-500/20 disabled:opacity-50"
            >
              <Play className="h-3 w-3 fill-current" />
              {isRunningGoal ? "Running Track 1 Plan..." : "Run Track 1 Plan"}
            </button>
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                type="button"
                disabled={isStreaming}
                onClick={() => onSendMessage(q)}
                className="shrink-0 rounded-full border border-white/[0.08] bg-[#13161c] px-3 py-1 text-[11px] text-zinc-300 transition hover:border-white/20 hover:text-zinc-100 disabled:opacity-50"
              >
                {q}
              </button>
            ))}
          </div>

          {/* 2-Tier Composer Card */}
          <form
            onSubmit={handleSubmit}
            className="rounded-2xl border border-white/10 bg-[#13161c] px-3.5 pt-3 pb-2.5 shadow-lg transition focus-within:border-emerald-500/50"
          >
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={
                selectedAgent
                  ? `Message @${selectedAgent.slug} (${selectedAgent.name})...`
                  : "Ask Auron about bid leveling, rank flips, or type @agent-slug..."
              }
              className="max-h-40 w-full resize-none bg-transparent text-sm leading-relaxed text-zinc-100 placeholder-zinc-500 focus:outline-none"
            />

            <div className="mt-2 flex items-center justify-between gap-2 border-t border-white/[0.06] pt-2">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={isStreaming}
                  onClick={() => attachRef.current?.click()}
                  title="Upload BOQ, Quote, Spec, or Log"
                  className="btn-press inline-flex h-7 items-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.03] px-2.5 text-[11px] font-medium text-zinc-300 hover:bg-white/[0.08] hover:text-zinc-100 disabled:opacity-40"
                >
                  <Paperclip className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Attach</span>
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

                <div className="inline-flex h-7 items-center gap-1.5 rounded-lg border border-white/[0.08] bg-white/[0.03] px-2">
                  <Bot className="h-3.5 w-3.5 text-emerald-400" />
                  <select
                    value={selectedAgentId ?? ""}
                    onChange={(e) => onSelectAgent(e.target.value || null)}
                    disabled={isStreaming}
                    title="Select Vertical Agent (or type @agent-slug in prompt)"
                    className="max-w-[165px] bg-transparent text-[11px] font-medium text-zinc-200 focus:outline-none disabled:opacity-50"
                  >
                    <option value="" className="bg-[#13161c]">
                      General Auron
                    </option>
                    {agents.map((a) => (
                      <option
                        key={a.agent_id}
                        value={a.agent_id}
                        className="bg-[#13161c]"
                      >
                        @{a.slug}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <span className="hidden text-[10px] text-zinc-500 sm:inline">
                  Enter to send · Shift+Enter newline
                </span>
                <button
                  type="submit"
                  disabled={!input.trim() || isStreaming}
                  className="btn-press inline-flex h-7 items-center gap-1.5 rounded-lg bg-emerald-500 px-3 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Send className="h-3.5 w-3.5" />
                  <span>Send</span>
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    </main>
  );
}
