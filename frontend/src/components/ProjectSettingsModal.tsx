"use client";

import React, { useEffect, useState } from "react";
import { BookOpen, Bot, Settings, Trash2, X } from "lucide-react";
import { KnowledgeBase, VerticalAgent, Workspace } from "@/types/auron";

interface ProjectSettingsModalProps {
  isOpen: boolean;
  workspace: Workspace | null;
  knowledgeBases: KnowledgeBase[];
  agents: VerticalAgent[];
  onClose: () => void;
  onSave: (
    workspaceId: string,
    payload: {
      name: string;
      subtitle: string;
      instructions: string;
      knowledge_base_ids: string[];
      default_agent_id: string | null;
    }
  ) => Promise<void>;
  onDelete?: (workspaceId: string) => Promise<void>;
}

export function ProjectSettingsModal({
  isOpen,
  workspace,
  knowledgeBases,
  agents,
  onClose,
  onSave,
  onDelete,
}: ProjectSettingsModalProps) {
  const [name, setName] = useState("");
  const [subtitle, setSubtitle] = useState("");
  const [instructions, setInstructions] = useState("");
  const [selectedKbIds, setSelectedKbIds] = useState<string[]>([]);
  const [defaultAgentId, setDefaultAgentId] = useState<string>("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (workspace) {
      setName(workspace.name || "");
      setSubtitle(workspace.subtitle || "");
      setInstructions(workspace.instructions || "");
      setSelectedKbIds(
        workspace.knowledge_base_ids ?? workspace.knowledgeBaseIds ?? []
      );
      setDefaultAgentId(
        workspace.default_agent_id ?? workspace.defaultAgentId ?? ""
      );
    }
  }, [workspace]);

  if (!isOpen || !workspace) return null;

  const toggleKb = (kbId: string) => {
    setSelectedKbIds((prev) =>
      prev.includes(kbId) ? prev.filter((id) => id !== kbId) : [...prev, kbId]
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    try {
      await onSave(workspace.id, {
        name: name.trim(),
        subtitle: subtitle.trim(),
        instructions: instructions.trim(),
        knowledge_base_ids: selectedKbIds,
        default_agent_id: defaultAgentId || null,
      });
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const isSample =
    workspace.is_sample ||
    ["dc_mep", "civil_structural", "mixed_gc"].includes(
      String(workspace.sampleId)
    );

  return (
    <div className="motion-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="motion-modal w-full max-w-xl rounded-2xl border border-white/[0.1] bg-[#0c0e12] text-zinc-100 shadow-2xl">
        <div className="flex items-center justify-between border-b border-white/[0.075] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Settings className="h-4 w-4 text-emerald-400" />
            <h2 className="text-sm font-semibold">Project Settings</h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-4 p-5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-zinc-400">
                Project Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                className="w-full rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-2 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-zinc-400">
                Subtitle / Scope
              </label>
              <input
                type="text"
                value={subtitle}
                onChange={(e) => setSubtitle(e.target.value)}
                placeholder="e.g. Data Center MEP • Phase 2"
                className="w-full rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-2 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-zinc-400">
              Custom Project Instructions
            </label>
            <textarea
              rows={4}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="System-level instructions applied to every chat in this project (e.g. currency, compliance rules, output format)..."
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-emerald-500/60 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-zinc-400">
              <Bot className="h-3.5 w-3.5 text-emerald-400" />
              Default Vertical Agent (Optional)
            </label>
            <select
              value={defaultAgentId}
              onChange={(e) => setDefaultAgentId(e.target.value)}
              className="w-full rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-2 text-xs text-zinc-100 focus:border-emerald-500/60 focus:outline-none"
            >
              <option value="">General Auron Orchestrator (Default)</option>
              {agents.map((a) => (
                <option key={a.agent_id} value={a.agent_id}>
                  @{a.slug} — {a.name} ({a.vertical})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-zinc-400">
              <BookOpen className="h-3.5 w-3.5 text-sky-400" />
              Attached Knowledge Bases (Optional)
            </label>
            {knowledgeBases.length === 0 ? (
              <div className="rounded-lg border border-dashed border-zinc-800 px-3 py-2.5 text-xs text-zinc-500">
                No Knowledge Bases created yet. You can create one from the
                sidebar.
              </div>
            ) : (
              <div className="max-h-36 space-y-1.5 overflow-y-auto rounded-lg border border-white/[0.07] bg-[#11141a] p-2.5">
                {knowledgeBases.map((kb) => {
                  const checked = selectedKbIds.includes(kb.kb_id);
                  return (
                    <label
                      key={kb.kb_id}
                      className="flex cursor-pointer items-center justify-between rounded-md px-2 py-1.5 text-xs hover:bg-zinc-800/70"
                    >
                      <span className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleKb(kb.kb_id)}
                          className="rounded border-zinc-700 bg-zinc-900 text-emerald-500 focus:ring-0"
                        />
                        <span className="font-medium text-zinc-200">
                          {kb.name}
                        </span>
                      </span>
                      <span className="text-[11px] text-zinc-500">
                        {kb.documents.length} docs
                      </span>
                    </label>
                  );
                })}
              </div>
            )}
          </div>

          <div className="flex items-center justify-between border-t border-white/[0.075] pt-4">
            {!isSample && onDelete ? (
              <button
                type="button"
                onClick={async () => {
                  await onDelete(workspace.id);
                  onClose();
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete Project
              </button>
            ) : (
              <span className="text-[11px] text-zinc-500">
                Starter sample workspace
              </span>
            )}

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg border border-zinc-800 px-3.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-900"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-emerald-500 px-4 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-emerald-400 disabled:opacity-50"
              >
                {saving ? "Saving..." : "Save Settings"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
