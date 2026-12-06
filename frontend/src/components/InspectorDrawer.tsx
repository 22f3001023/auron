"use client";

import React, { useState } from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  Camera,
  Download,
  FileSearch,
  FileText,
  Mic,
  Table2,
} from "lucide-react";
import { getReportPdfUrl } from "@/lib/api";
import { AuditStatus, Workspace } from "@/types/auron";

interface InspectorDrawerProps {
  workspace: Workspace;
  isOpen: boolean;
}

type InspectorTab = "matrix" | "citations" | "evidence" | "telemetry";

const STATUS_BADGE: Record<AuditStatus, string> = {
  VERIFIED: "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30",
  NORMALIZED: "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30",
  WARNING: "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30",
  NEEDS_HUMAN_REVIEW:
    "bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/30",
};

function formatINR(val: number): string {
  return `₹${(val / 100000).toFixed(2)}L`;
}

export function InspectorDrawer({ workspace, isOpen }: InspectorDrawerProps) {
  const [activeTab, setActiveTab] = useState<InspectorTab>("matrix");

  if (!isOpen) return null;

  return (
    <aside className="flex h-full w-[440px] shrink-0 flex-col border-l border-zinc-800/80 bg-zinc-950 text-zinc-200">
      {/* Tab Bar */}
      <div className="grid grid-cols-4 border-b border-zinc-800/80 bg-zinc-900/40 p-1.5 gap-1">
        <button
          onClick={() => setActiveTab("matrix")}
          className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
            activeTab === "matrix"
              ? "bg-zinc-800 text-zinc-100"
              : "text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <Table2 className="h-3.5 w-3.5" />
          Matrix
        </button>
        <button
          onClick={() => setActiveTab("citations")}
          className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
            activeTab === "citations"
              ? "bg-zinc-800 text-zinc-100"
              : "text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <FileSearch className="h-3.5 w-3.5" />
          Citations
        </button>
        <button
          onClick={() => setActiveTab("evidence")}
          className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
            activeTab === "evidence"
              ? "bg-zinc-800 text-zinc-100"
              : "text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <Camera className="h-3.5 w-3.5" />
          Site Ev.
        </button>
        <button
          onClick={() => setActiveTab("telemetry")}
          className={`flex items-center justify-center gap-1 rounded-lg py-1.5 text-[11px] font-medium transition ${
            activeTab === "telemetry"
              ? "bg-zinc-800 text-zinc-100"
              : "text-zinc-400 hover:text-zinc-200"
          }`}
        >
          <Activity className="h-3.5 w-3.5" />
          Logs
        </button>
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-y-auto p-4">
        {activeTab === "matrix" && (
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Leveled Bid Matrix ({workspace.bidMatrix.length})
                </h2>
                <span className="text-[11px] text-zinc-500">
                  Raw → Landed Rank
                </span>
              </div>
              <a
                href={getReportPdfUrl(workspace.sampleId)}
                target="_blank"
                rel="noopener noreferrer"
                download
                className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-300 transition hover:bg-emerald-500/20"
              >
                <Download className="h-3 w-3" />
                Download Audit PDF
              </a>
            </div>

            {workspace.bidMatrix.map((row) => {
              const rankFlipped = row.rawRank !== row.landedRank;
              return (
                <div
                  key={row.id}
                  className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] font-semibold text-emerald-400">
                          {row.boqCode}
                        </span>
                        <span className="text-xs font-medium text-zinc-100">
                          {row.vendorName}
                        </span>
                      </div>
                      <div className="mt-0.5 text-xs text-zinc-400">
                        {row.description} ({row.boqQty})
                      </div>
                    </div>
                    <span
                      className={`shrink-0 rounded-md px-2 py-0.5 font-mono text-[10px] font-medium ${STATUS_BADGE[row.status]}`}
                    >
                      {row.status}
                    </span>
                  </div>

                  <div className="mt-3 grid grid-cols-3 gap-2 rounded-lg bg-zinc-950/80 p-2 text-[11px]">
                    <div>
                      <div className="text-zinc-500">Raw Total</div>
                      <div className="font-mono font-medium text-zinc-300">
                        {formatINR(row.rawTotal)}
                      </div>
                    </div>
                    <div>
                      <div className="text-zinc-500">Landed Total</div>
                      <div className="font-mono font-semibold text-zinc-100">
                        {formatINR(row.landedTotal)}
                      </div>
                    </div>
                    <div>
                      <div className="text-zinc-500">Rank</div>
                      <div className="flex items-center gap-1 font-mono font-semibold">
                        <span className="text-zinc-400">#{row.rawRank}</span>
                        <ArrowRight className="h-3 w-3 text-zinc-500" />
                        <span
                          className={
                            rankFlipped ? "text-amber-400" : "text-emerald-400"
                          }
                        >
                          #{row.landedRank}
                        </span>
                      </div>
                    </div>
                  </div>

                  {row.v2Delta !== undefined && (
                    <div className="mt-2 inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2 py-0.5 font-mono text-[11px] text-emerald-300">
                      <ArrowDownRight className="h-3 w-3" />
                      v1→v2 Delta: {formatINR(row.v2Delta)}
                    </div>
                  )}

                  <div className="mt-2 text-[11px] leading-relaxed text-zinc-400">
                    {row.reason}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {activeTab === "citations" && (
          <div className="space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Provenance Citations ({workspace.citations.length})
            </h2>
            {workspace.citations.map((cit) => (
              <div
                key={cit.id}
                className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-zinc-100">
                    {cit.vendor} • {cit.file}
                  </span>
                  <span
                    className={`rounded-md px-1.5 py-0.5 font-mono text-[10px] ${STATUS_BADGE[cit.status]}`}
                  >
                    {cit.status}
                  </span>
                </div>
                <div className="mt-1 font-mono text-[11px] text-zinc-400">
                  {cit.location} • {cit.rowRef}
                </div>
                <blockquote className="mt-2 rounded-lg border-l-2 border-emerald-500/60 bg-zinc-950/80 px-3 py-2 font-mono text-[11px] leading-relaxed text-zinc-300">
                  &ldquo;{cit.verbatimSnippet}&rdquo;
                </blockquote>
              </div>
            ))}
          </div>
        )}

        {activeTab === "evidence" && (
          <div className="space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Track 2 Site Evidence ({workspace.siteEvidence.length})
            </h2>
            {workspace.siteEvidence.length === 0 ? (
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-xs text-zinc-500">
                No multimodal site evidence attached to this workspace yet.
              </div>
            ) : (
              workspace.siteEvidence.map((ev) => (
                <div
                  key={ev.id}
                  className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-3"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      {ev.type === "photo" ? (
                        <Camera className="h-4 w-4 text-sky-400" />
                      ) : ev.type === "audio" ? (
                        <Mic className="h-4 w-4 text-amber-400" />
                      ) : (
                        <FileText className="h-4 w-4 text-emerald-400" />
                      )}
                      <span className="font-mono text-xs font-medium text-zinc-100">
                        {ev.filename}
                      </span>
                    </div>
                    <span className="text-[10px] text-zinc-500">
                      {ev.timestamp}
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-zinc-300">{ev.summary}</p>
                  <div className="mt-2 rounded-lg bg-amber-500/10 px-2.5 py-1.5 text-[11px] text-amber-200 ring-1 ring-amber-500/20">
                    <strong>Constraint:</strong> {ev.extractedConstraint}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {ev.impactedBoqItems.map((code) => (
                      <span
                        key={code}
                        className="rounded bg-zinc-800 px-1.5 py-0.5 font-mono text-[10px] text-zinc-300"
                      >
                        {code}
                      </span>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === "telemetry" && (
          <div className="space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              OpenSandbox & Portkey Telemetry
            </h2>
            {workspace.telemetry.map((log) => (
              <div
                key={log.id}
                className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-3 font-mono text-[11px]"
              >
                <div className="flex items-center justify-between">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      log.source === "OpenSandbox"
                        ? "bg-sky-500/15 text-sky-300"
                        : log.source === "Portkey"
                        ? "bg-violet-500/15 text-violet-300"
                        : "bg-emerald-500/15 text-emerald-300"
                    }`}
                  >
                    {log.source}
                  </span>
                  <span className="text-zinc-500">{log.timestamp}</span>
                </div>
                <div className="mt-1.5 text-zinc-200">{log.message}</div>
                <div className="mt-1.5 flex flex-wrap gap-3 text-[10px] text-zinc-400">
                  {log.latencyMs !== undefined && (
                    <span>latency: {log.latencyMs}ms</span>
                  )}
                  {log.costUsd !== undefined && (
                    <span>cost: ${log.costUsd.toFixed(4)}</span>
                  )}
                  {log.model && <span>model: {log.model}</span>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
