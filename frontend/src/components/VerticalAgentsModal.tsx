"use client";

import React, { useState } from "react";
import { Bot, Plus, Trash2, X } from "lucide-react";
import {
  AgentCapabilityMeta,
  KnowledgeBase,
  VerticalAgent,
} from "@/types/auron";

interface VerticalAgentsModalProps {
  isOpen: boolean;
  agents: VerticalAgent[];
  capabilities: AgentCapabilityMeta[];
  knowledgeBases: KnowledgeBase[];
  onClose: () => void;
  onCreateAgent: (payload: {
    name: string;
    slug: string;
    vertical: string;
    description: string;
    system_prompt: string;
    model: string | null;
    capabilities: string[];
    knowledge_base_ids: string[];
  }) => Promise<void>;
  onDeleteAgent: (agentId: string) => Promise<void>;
}

export function VerticalAgentsModal({
  isOpen,
  agents,
  capabilities,
  knowledgeBases,
  onClose,
  onCreateAgent,
  onDeleteAgent,
}: VerticalAgentsModalProps) {
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [vertical, setVertical] = useState("Construction & Procurement");
  const [description, setDescription] = useState("");
  const [systemPrompt, setSystemPrompt] = useState("");
  const [model, setModel] = useState("");
  const [selectedCaps, setSelectedCaps] = useState<string[]>([]);
  const [selectedKbs, setSelectedKbs] = useState<string[]>([]);
  const [creating, setCreating] = useState(false);

  if (!isOpen) return null;

  const toggleCap = (id: string) => {
    setSelectedCaps((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id]
    );
  };

  const toggleKb = (id: string) => {
    setSelectedKbs((prev) =>
      prev.includes(id) ? prev.filter((k) => k !== id) : [...prev, id]
    );
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    try {
      const computedSlug =
        slug.trim() ||
        name
          .trim()
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/(^-|-$)/g, "");
      await onCreateAgent({
        name: name.trim(),
        slug: computedSlug,
        vertical: vertical.trim() || "General",
        description: description.trim(),
        system_prompt: systemPrompt.trim(),
        model: model.trim() || null,
        capabilities: selectedCaps,
        knowledge_base_ids: selectedKbs,
      });
      setName("");
      setSlug("");
      setDescription("");
      setSystemPrompt("");
      setModel("");
      setSelectedCaps([]);
      setSelectedKbs([]);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="motion-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="motion-modal flex max-h-[88vh] w-full max-w-3xl flex-col rounded-2xl border border-white/[0.1] bg-[#0c0e12] text-zinc-100 shadow-2xl">
        <div className="flex items-center justify-between border-b border-white/[0.075] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Bot className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-semibold">
              Custom Vertical Agents & Capability Mapping
            </h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {/* Create Agent Form */}
          <form
            onSubmit={handleCreate}
            className="space-y-3 rounded-xl border border-white/[0.07] bg-[#11141a] p-4"
          >
            <div className="text-xs font-semibold text-zinc-200">
              Create Vertical Agent
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Name (e.g. MEP Bid Auditor)"
                required
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
              <input
                type="text"
                value={slug}
                onChange={(e) => setSlug(e.target.value)}
                placeholder="@slug (auto if empty)"
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 font-mono text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
              <input
                type="text"
                value={vertical}
                onChange={(e) => setVertical(e.target.value)}
                placeholder="Vertical (e.g. Data Center MEP)"
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <input
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Short description"
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
              <input
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="Model override (optional, e.g. gpt-4o)"
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 font-mono text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
            </div>

            <textarea
              rows={2}
              value={systemPrompt}
              onChange={(e) => setSystemPrompt(e.target.value)}
              placeholder="Agent system prompt / persona instructions..."
              className="w-full rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
            />

            {/* Capability Mapping */}
            <div>
              <div className="mb-1.5 text-[11px] font-medium text-zinc-400">
                Mapped Capabilities (Track 1 & Track 3)
              </div>
              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {capabilities.map((cap) => (
                  <label
                    key={cap.id}
                    className="flex cursor-pointer items-start gap-2 rounded-lg border border-zinc-800/80 bg-zinc-950/70 px-2.5 py-1.5 text-[11px] hover:border-zinc-700"
                  >
                    <input
                      type="checkbox"
                      checked={selectedCaps.includes(cap.id)}
                      onChange={() => toggleCap(cap.id)}
                      className="mt-0.5 rounded border-zinc-700 bg-zinc-900 text-emerald-500 focus:ring-0"
                    />
                    <div>
                      <div className="flex items-center gap-1.5 font-medium text-zinc-200">
                        {cap.label}
                        <span className="rounded bg-zinc-800 px-1 py-0.5 text-[9px] text-zinc-400">
                          {cap.track}
                        </span>
                      </div>
                      <div className="text-[10px] text-zinc-500">
                        {cap.description}
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            </div>

            {/* Optional KBs */}
            {knowledgeBases.length > 0 && (
              <div>
                <div className="mb-1 text-[11px] font-medium text-zinc-400">
                  Attach Knowledge Bases (Optional)
                </div>
                <div className="flex flex-wrap gap-2">
                  {knowledgeBases.map((kb) => (
                    <label
                      key={kb.kb_id}
                      className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1 text-[11px]"
                    >
                      <input
                        type="checkbox"
                        checked={selectedKbs.includes(kb.kb_id)}
                        onChange={() => toggleKb(kb.kb_id)}
                        className="rounded border-zinc-700 bg-zinc-900 text-sky-500 focus:ring-0"
                      />
                      <span>{kb.name}</span>
                    </label>
                  ))}
                </div>
              </div>
            )}

            <div className="flex justify-end pt-1">
              <button
                type="submit"
                disabled={creating}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
              >
                <Plus className="h-3.5 w-3.5" />
                {creating ? "Creating..." : "Create Vertical Agent"}
              </button>
            </div>
          </form>

          {/* Existing Agents */}
          <div className="space-y-2.5">
            <div className="text-xs font-semibold text-zinc-400">
              Registered Vertical Agents ({agents.length})
            </div>
            {agents.map((agent) => (
              <div
                key={agent.agent_id}
                className="flex items-start justify-between gap-3 rounded-xl border border-white/[0.07] bg-[#11141a] p-3.5"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-zinc-100">
                      {agent.name}
                    </span>
                    <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                      @{agent.slug}
                    </span>
                    <span className="rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] text-zinc-400">
                      {agent.vertical}
                    </span>
                  </div>
                  {agent.description && (
                    <div className="mt-1 text-[11px] text-zinc-400">
                      {agent.description}
                    </div>
                  )}
                  {agent.capabilities.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {agent.capabilities.map((cap) => (
                        <span
                          key={cap}
                          className="rounded border border-zinc-700/80 bg-zinc-950 px-1.5 py-0.5 font-mono text-[10px] text-zinc-300"
                        >
                          {cap}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <button
                  onClick={() => onDeleteAgent(agent.agent_id)}
                  className="rounded-lg p-1.5 text-zinc-500 hover:bg-rose-500/10 hover:text-rose-400"
                  title="Delete Agent"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
