"use client";

import React, { useState } from "react";
import { BookOpen, FileText, Plus, Trash2, Upload, X } from "lucide-react";
import { KnowledgeBase } from "@/types/auron";

interface KnowledgeBaseModalProps {
  isOpen: boolean;
  knowledgeBases: KnowledgeBase[];
  onClose: () => void;
  onCreateKb: (name: string, description: string) => Promise<void>;
  onDeleteKb: (kbId: string) => Promise<void>;
  onUploadDoc: (kbId: string, file: File) => Promise<void>;
  onDeleteDoc: (kbId: string, docId: string) => Promise<void>;
}

export function KnowledgeBaseModal({
  isOpen,
  knowledgeBases,
  onClose,
  onCreateKb,
  onDeleteKb,
  onUploadDoc,
  onDeleteDoc,
}: KnowledgeBaseModalProps) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [uploadingKbId, setUploadingKbId] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    try {
      await onCreateKb(name.trim(), description.trim());
      setName("");
      setDescription("");
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="motion-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="motion-modal flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-white/[0.1] bg-[#0c0e12] text-zinc-100 shadow-2xl">
        <div className="flex items-center justify-between border-b border-white/[0.075] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <BookOpen className="h-4 w-4 text-sky-400" />
            <h2 className="text-sm font-semibold">
              Knowledge Bases (Optional RAG)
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
          {/* Create KB */}
          <form
            onSubmit={handleCreate}
            className="rounded-xl border border-white/[0.07] bg-[#11141a] p-3.5"
          >
            <div className="mb-2 text-xs font-semibold text-zinc-300">
              Create New Knowledge Base
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="KB Name (e.g. MEP Standards 2026)"
                required
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 text-xs text-zinc-100 focus:border-sky-500/60 focus:outline-none"
              />
              <input
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Description (optional)"
                className="rounded-lg border border-white/[0.08] bg-[#161a23] px-3 py-1.5 text-xs text-zinc-100 focus:border-sky-500/60 focus:outline-none"
              />
            </div>
            <div className="mt-2.5 flex justify-end">
              <button
                type="submit"
                disabled={creating}
                className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-semibold text-zinc-950 hover:bg-sky-400 disabled:opacity-50"
              >
                <Plus className="h-3.5 w-3.5" />
                {creating ? "Creating..." : "Create KB"}
              </button>
            </div>
          </form>

          {/* List KBs */}
          {knowledgeBases.length === 0 ? (
            <div className="rounded-xl border border-dashed border-zinc-800 py-8 text-center text-xs text-zinc-500">
              No Knowledge Bases yet. Create one above and upload PDF, XLSX,
              CSV, MD, or TXT files.
            </div>
          ) : (
            <div className="space-y-3">
              {knowledgeBases.map((kb) => (
                <div
                  key={kb.kb_id}
                  className="rounded-xl border border-white/[0.07] bg-[#11141a] p-4"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="text-xs font-semibold text-zinc-100">
                        {kb.name}
                      </div>
                      {kb.description && (
                        <div className="mt-0.5 text-[11px] text-zinc-400">
                          {kb.description}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/10 px-2.5 py-1 text-[11px] font-medium text-sky-300 hover:bg-sky-500/20">
                        <Upload className="h-3 w-3" />
                        {uploadingKbId === kb.kb_id
                          ? "Uploading..."
                          : "Upload Doc"}
                        <input
                          type="file"
                          accept=".pdf,.xlsx,.xls,.csv,.md,.txt"
                          className="hidden"
                          onChange={async (e) => {
                            const file = e.target.files?.[0];
                            if (!file) return;
                            setUploadingKbId(kb.kb_id);
                            try {
                              await onUploadDoc(kb.kb_id, file);
                            } finally {
                              setUploadingKbId(null);
                              e.target.value = "";
                            }
                          }}
                        />
                      </label>
                      <button
                        onClick={() => onDeleteKb(kb.kb_id)}
                        className="rounded-lg p-1.5 text-zinc-500 hover:bg-rose-500/10 hover:text-rose-400"
                        title="Delete Knowledge Base"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  {/* Documents */}
                  <div className="mt-3 space-y-1.5">
                    {kb.documents.length === 0 ? (
                      <div className="text-[11px] text-zinc-500">
                        No documents uploaded yet.
                      </div>
                    ) : (
                      kb.documents.map((doc) => (
                        <div
                          key={doc.doc_id}
                          className="flex items-center justify-between rounded-lg border border-zinc-800/80 bg-zinc-950/70 px-3 py-1.5 text-[11px]"
                        >
                          <div className="flex items-center gap-2 truncate">
                            <FileText className="h-3.5 w-3.5 shrink-0 text-sky-400" />
                            <span className="truncate text-zinc-200">
                              {doc.filename}
                            </span>
                            <span className="text-zinc-500">
                              ({doc.chunk_count} chunks)
                            </span>
                          </div>
                          <button
                            onClick={() => onDeleteDoc(kb.kb_id, doc.doc_id)}
                            className="ml-2 text-zinc-500 hover:text-rose-400"
                            title="Remove document"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
