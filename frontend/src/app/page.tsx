"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ChatCenter } from "@/components/ChatCenter";
import { InspectorDrawer } from "@/components/InspectorDrawer";
import { Sidebar } from "@/components/Sidebar";
import { SAMPLE_WORKSPACES } from "@/data/mockData";
import {
  fetchWorkspaceWithFallback,
  resumeWorkspacePlan,
  runPlainEnglishGoal,
  streamOrchestratorResponse,
  uploadWorkspaceFiles,
} from "@/lib/api";
import { ChatMessage, PlanDagNode, SampleId, Workspace } from "@/types/auron";

function buildInitialMessages(workspace: Workspace): ChatMessage[] {
  const historyMsgs: ChatMessage[] = (workspace.chatHistory || []).map((m) => ({
    id: m.id,
    role: m.role,
    content: m.content,
    timestamp: m.timestamp,
  }));

  return [
    {
      id: `init-${workspace.sampleId}`,
      role: "assistant",
      timestamp: "Just now",
      content: `Loaded **${workspace.name}** (${workspace.subtitle}).\n\nAll ${workspace.dagNodes.length} Plan DAG stages are checkpointed. You can inspect the **Leveled Bid Matrix** on the right, upload additional BOQ/site files below, or click **Simulate Crash & Resume** to test idempotent recovery.`,
      showDagCard: true,
      showUploadCard: true,
    },
    ...historyMsgs,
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
  const [isRunningGoal, setIsRunningGoal] = useState(false);
  const [isInspectorOpen, setIsInspectorOpen] = useState(true);
  const [isLiveBackend, setIsLiveBackend] = useState(false);

  const handleSelectSample = useCallback(async (sampleId: SampleId) => {
    setActiveSampleId(sampleId);
    const { workspace: nextWs, isLiveBackend: live } =
      await fetchWorkspaceWithFallback(sampleId);
    setIsLiveBackend(live);
    setWorkspace(nextWs);
    setDagNodes(nextWs.dagNodes);
    setActiveRunId(nextWs.runs[nextWs.runs.length - 1]?.id || "");
    setMessages(buildInitialMessages(nextWs));
  }, []);

  useEffect(() => {
    void handleSelectSample("dc_mep");
  }, [handleSelectSample]);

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

    await streamOrchestratorResponse(
      prompt,
      workspace,
      (token) => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, content: m.content + token } : m
          )
        );
      },
      async () => {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId ? { ...m, isStreaming: false } : m
          )
        );
        setIsStreaming(false);
        const { workspace: refreshed, isLiveBackend: live } =
          await fetchWorkspaceWithFallback(activeSampleId);
        if (live) {
          setIsLiveBackend(true);
          setWorkspace(refreshed);
          setDagNodes(refreshed.dagNodes);
        }
      }
    );
  };

  const handleSimulateCrashResume = async () => {
    if (isSimulatingCrash) return;
    setIsSimulatingCrash(true);

    // 1. Simulate crash on node
    const crashIdx = Math.min(2, Math.max(0, dagNodes.length - 1));
    setDagNodes((prev) =>
      prev.map((n, idx) =>
        idx === crashIdx
          ? { ...n, state: "crashed", detail: "Simulated worker crash at ckpt!" }
          : n
      )
    );
    await new Promise((r) => setTimeout(r, 700));

    // 2. Resume from checkpoint (real backend when live)
    setDagNodes((prev) =>
      prev.map((n, idx) =>
        idx === crashIdx
          ? {
              ...n,
              state: "running",
              detail: "Resuming from checkpoint...",
            }
          : n
      )
    );
    const resumed = isLiveBackend
      ? await resumeWorkspacePlan(activeSampleId)
      : null;

    if (resumed) {
      setWorkspace(resumed);
      setDagNodes(
        resumed.dagNodes.map((n, idx) =>
          idx === crashIdx
            ? {
                ...n,
                state: "resumed",
                detail: "Recovered idempotently from backend checkpoint.",
              }
            : n
        )
      );
    } else {
      await new Promise((r) => setTimeout(r, 700));
      setDagNodes((prev) =>
        prev.map((n, idx) =>
          idx === crashIdx
            ? {
                ...n,
                state: "resumed",
                detail: "Recovered idempotently from checkpoint (0 duplicate work).",
              }
            : n
        )
      );
    }
    setIsSimulatingCrash(false);
  };

  const handleRunTrack1Goal = async () => {
    if (isRunningGoal || isStreaming) return;
    const goal = "Site Safety & Crane Readiness Plan";
    setIsRunningGoal(true);

    const updated = await runPlainEnglishGoal(activeSampleId, goal);
    if (updated) {
      setIsLiveBackend(true);
      setWorkspace(updated);
      setDagNodes(updated.dagNodes);
      setMessages((prev) => [
        ...prev,
        {
          id: `goal-${Date.now()}`,
          role: "assistant",
          timestamp: "Just now",
          content: `Executed **Track 1 Plain-English Goal**: \`${goal}\`.\n\nUpdated **${updated.dagNodes.length}** Plan DAG nodes and refreshed the **Leveled Bid Matrix** & **Inspector** live.`,
          showDagCard: true,
        },
      ]);
    } else {
      setMessages((prev) => [
        ...prev,
        {
          id: `goal-${Date.now()}`,
          role: "assistant",
          timestamp: "Just now",
          content: `Could not reach live backend for **Track 1**: \`${goal}\`. Ensure the Auron API server is running.`,
        },
      ]);
    }
    setIsRunningGoal(false);
  };

  const handleFilesUploaded = async (files: File[]) => {
    const names = files.map((f) => f.name).join(", ");
    if (isLiveBackend) {
      const updated = await uploadWorkspaceFiles(activeSampleId, files);
      if (updated) {
        setWorkspace(updated);
        setDagNodes(updated.dagNodes);
        setMessages((prev) => [
          ...prev,
          {
            id: `up-${Date.now()}`,
            role: "assistant",
            timestamp: "Just now",
            content: `Uploaded and processed **${files.length}** file(s) in Auron backend: \`${names}\`. Bid matrix and citations updated.`,
          },
        ]);
        return;
      }
    }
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
        chatMessages={messages}
        onSelectSample={handleSelectSample}
        onSelectRun={setActiveRunId}
        onNewChat={() => setMessages(buildInitialMessages({ ...workspace, chatHistory: [] }))}
      />
      <ChatCenter
        workspace={workspace}
        messages={messages}
        dagNodes={dagNodes}
        isStreaming={isStreaming}
        isSimulatingCrash={isSimulatingCrash}
        isRunningGoal={isRunningGoal}
        isInspectorOpen={isInspectorOpen}
        onToggleInspector={() => setIsInspectorOpen((v) => !v)}
        onSendMessage={handleSendMessage}
        onSimulateCrashResume={handleSimulateCrashResume}
        onRunTrack1Goal={handleRunTrack1Goal}
        onFilesUploaded={handleFilesUploaded}
      />
      <InspectorDrawer workspace={workspace} isOpen={isInspectorOpen} />
    </div>
  );
}
