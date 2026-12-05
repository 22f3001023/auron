"use client";

import React, { useState } from "react";
import { ChatCenter } from "@/components/ChatCenter";
import { InspectorDrawer } from "@/components/InspectorDrawer";
import { Sidebar } from "@/components/Sidebar";
import { SAMPLE_WORKSPACES } from "@/data/mockData";
import {
  fetchWorkspaceWithFallback,
  streamCopilotResponse,
} from "@/lib/api";
import { ChatMessage, PlanDagNode, SampleId, Workspace } from "@/types/auron";

function buildInitialMessages(workspace: Workspace): ChatMessage[] {
  return [
    {
      id: `init-${workspace.sampleId}`,
      role: "assistant",
      timestamp: "Just now",
      content: `Loaded **${workspace.name}** (${workspace.subtitle}).\n\nAll ${workspace.dagNodes.length} Plan DAG stages are checkpointed. You can inspect the **Leveled Bid Matrix** on the right, upload additional BOQ/site files below, or click **Simulate Crash & Resume** to test idempotent recovery.`,
      showDagCard: true,
      showUploadCard: true,
    },
  ];
}

export default function CommandCenterPage() {
  const allWorkspaces = Object.values(SAMPLE_WORKSPACES);
  const [activeSampleId, setActiveSampleId] = useState<SampleId>("dc_mep");
  const [workspace, setWorkspace] = useState<Workspace>(
    SAMPLE_WORKSPACES.dc_mep
  );
  const [activeRunId, setActiveRunId] = useState<string>(
    SAMPLE_WORKSPACES.dc_mep.runs[SAMPLE_WORKSPACES.dc_mep.runs.length - 1].id
  );
  const [dagNodes, setDagNodes] = useState<PlanDagNode[]>(
    SAMPLE_WORKSPACES.dc_mep.dagNodes
  );
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    buildInitialMessages(SAMPLE_WORKSPACES.dc_mep)
  );
  const [isStreaming, setIsStreaming] = useState(false);
  const [isSimulatingCrash, setIsSimulatingCrash] = useState(false);
  const [isInspectorOpen, setIsInspectorOpen] = useState(true);
  const [isLiveBackend, setIsLiveBackend] = useState(false);

  const handleSelectSample = async (sampleId: SampleId) => {
    setActiveSampleId(sampleId);
    const { workspace: nextWs, isLiveBackend: live } =
      await fetchWorkspaceWithFallback(sampleId);
    setIsLiveBackend(live);
    setWorkspace(nextWs);
    setDagNodes(nextWs.dagNodes);
    setActiveRunId(nextWs.runs[nextWs.runs.length - 1]?.id || "");
    setMessages(buildInitialMessages(nextWs));
  };

  const handleSendMessage = async (prompt: string) => {
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: prompt,
      timestamp: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
    };
    const assistantId = `a-${Date.now() + 1}`;
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      timestamp: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
      isStreaming: true,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setIsStreaming(true);

    await streamCopilotResponse(
      prompt,
      workspace,
      (token) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, content: m.content + token } : m
          )
        );
      },
      () => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, isStreaming: false } : m
          )
        );
        setIsStreaming(false);
      }
    );
  };

  const handleSimulateCrashResume = async () => {
    if (isSimulatingCrash) return;
    setIsSimulatingCrash(true);

    // 1. Simulate crash on node 2/3
    setDagNodes((prev) =>
      prev.map((n, idx) =>
        idx === 2
          ? { ...n, state: "crashed", detail: "Simulated worker crash at ckpt!" }
          : n
      )
    );
    await new Promise((r) => setTimeout(r, 900));

    // 2. Resume from checkpoint
    setDagNodes((prev) =>
      prev.map((n, idx) =>
        idx === 2
          ? {
              ...n,
              state: "running",
              detail: "Resuming from PostgreSQL checkpoint...",
            }
          : n
      )
    );
    await new Promise((r) => setTimeout(r, 900));

    // 3. Mark resumed
    setDagNodes((prev) =>
      prev.map((n, idx) =>
        idx === 2
          ? {
              ...n,
              state: "resumed",
              detail: "Recovered idempotently from checkpoint (0 duplicate work).",
            }
          : n
      )
    );
    setIsSimulatingCrash(false);
  };

  const handleFilesUploaded = (files: File[]) => {
    const names = files.map((f) => f.name).join(", ");
    setMessages((prev) => [
      ...prev,
      {
        id: `up-${Date.now()}`,
        role: "assistant",
        timestamp: "Just now",
        content: `Queued **${files.length}** file(s) for multimodal ingestion: \`${names}\`. Ready to re-level.`,
      },
    ]);
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-zinc-950 text-zinc-100">
      <Sidebar
        workspaces={allWorkspaces}
        activeSampleId={activeSampleId}
        activeRunId={activeRunId}
        isLiveBackend={isLiveBackend}
        onSelectSample={handleSelectSample}
        onSelectRun={setActiveRunId}
      />
      <ChatCenter
        workspace={workspace}
        messages={messages}
        dagNodes={dagNodes}
        isStreaming={isStreaming}
        isSimulatingCrash={isSimulatingCrash}
        isInspectorOpen={isInspectorOpen}
        onToggleInspector={() => setIsInspectorOpen((v) => !v)}
        onSendMessage={handleSendMessage}
        onSimulateCrashResume={handleSimulateCrashResume}
        onFilesUploaded={handleFilesUploaded}
      />
      <InspectorDrawer workspace={workspace} isOpen={isInspectorOpen} />
    </div>
  );
}
