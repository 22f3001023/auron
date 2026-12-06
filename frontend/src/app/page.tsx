"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ChatCenter } from "@/components/ChatCenter";
import { InspectorDrawer } from "@/components/InspectorDrawer";
import { KnowledgeBaseModal } from "@/components/KnowledgeBaseModal";
import { ProjectSettingsModal } from "@/components/ProjectSettingsModal";
import { Sidebar } from "@/components/Sidebar";
import { VerticalAgentsModal } from "@/components/VerticalAgentsModal";
import { SAMPLE_WORKSPACES } from "@/data/mockData";
import {
  createAgent,
  createKnowledgeBase,
  createProject,
  deleteAgent,
  deleteKnowledgeBase,
  deleteKnowledgeDocument,
  deleteProject,
  fetchWorkspaceWithFallback,
  listAgents,
  listCapabilities,
  listKnowledgeBases,
  listProjects,
  resumeWorkspacePlan,
  runPlainEnglishGoal,
  streamOrchestratorResponse,
  updateProject,
  uploadKnowledgeDocument,
  uploadWorkspaceFiles,
} from "@/lib/api";
import {
  AgentCapabilityMeta,
  ChatMessage,
  KnowledgeBase,
  PlanDagNode,
  SampleId,
  VerticalAgent,
  Workspace,
} from "@/types/auron";

function buildInitialMessages(workspace: Workspace): ChatMessage[] {
  const historyMsgs: ChatMessage[] = (workspace.chatHistory || []).map((m) => ({
    id: m.id,
    role: m.role,
    content: m.content,
    timestamp: m.timestamp,
    usage: m.usage ?? null,
    agentId: m.agent_id ?? null,
    agentName: m.agent_name ?? null,
    threadId: m.thread_id ?? null,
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
  const [projects, setProjects] = useState<Workspace[]>([]);
  const [knowledgeBases, setKnowledgeBases] = useState<KnowledgeBase[]>([]);
  const [agents, setAgents] = useState<VerticalAgent[]>([]);
  const [capabilities, setCapabilities] = useState<AgentCapabilityMeta[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);

  const [settingsWorkspace, setSettingsWorkspace] = useState<Workspace | null>(
    null
  );
  const [isKbModalOpen, setIsKbModalOpen] = useState(false);
  const [isAgentsModalOpen, setIsAgentsModalOpen] = useState(false);

  const sampleList = Object.values(SAMPLE_WORKSPACES);
  const allWorkspaces = [
    ...projects.filter(
      (p) => !sampleList.some((s) => s.id === p.id || s.sampleId === p.sampleId)
    ),
    ...sampleList,
  ];

  const [activeSampleId, setActiveSampleId] = useState<string>("dc_mep");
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
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isLiveBackend, setIsLiveBackend] = useState(false);

  const refreshPlatformData = useCallback(async () => {
    const [projList, kbList, agentList, capList] = await Promise.all([
      listProjects(),
      listKnowledgeBases(),
      listAgents(),
      listCapabilities(),
    ]);
    setProjects(projList);
    setKnowledgeBases(kbList);
    setAgents(agentList);
    setCapabilities(capList);
  }, []);

  const handleSelectSample = useCallback(
    async (sampleId: string) => {
      setActiveSampleId(sampleId);
      const customProject = projects.find(
        (p) => p.id === sampleId || p.sampleId === sampleId
      );
      if (customProject && !["dc_mep", "civil_structural", "mixed_gc"].includes(sampleId)) {
        setWorkspace(customProject);
        setDagNodes(customProject.dagNodes || []);
        setActiveRunId(customProject.runs?.[customProject.runs.length - 1]?.id || "");
        setMessages(buildInitialMessages(customProject));
        setSelectedAgentId(
          customProject.default_agent_id ?? customProject.defaultAgentId ?? null
        );
        return;
      }
      const { workspace: nextWs, isLiveBackend: live } =
        await fetchWorkspaceWithFallback(sampleId as SampleId);
      setIsLiveBackend(live);
      setWorkspace(nextWs);
      setDagNodes(nextWs.dagNodes);
      setActiveRunId(nextWs.runs[nextWs.runs.length - 1]?.id || "");
      setMessages(buildInitialMessages(nextWs));
      setSelectedAgentId(
        nextWs.default_agent_id ?? nextWs.defaultAgentId ?? null
      );
    },
    [projects]
  );

  useEffect(() => {
    void handleSelectSample("dc_mep");
    void refreshPlatformData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
    const mentionMatch = prompt.match(/@([a-zA-Z0-9_-]+)/);
    const mentionedAgent = mentionMatch
      ? agents.find((a) => a.slug === mentionMatch[1])
      : undefined;
    const effectiveAgent =
      mentionedAgent ||
      agents.find((a) => a.agent_id === selectedAgentId) ||
      null;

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
      agentId: effectiveAgent?.agent_id ?? null,
      agentName: effectiveAgent?.name ?? null,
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
          await fetchWorkspaceWithFallback(activeSampleId as SampleId);
        if (live) {
          setIsLiveBackend(true);
          setWorkspace(refreshed);
          setDagNodes(refreshed.dagNodes);
        }
      },
      {
        agentId: effectiveAgent?.agent_id ?? null,
        onUsage: (usage) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, usage } : m))
          );
        },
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
    <div className="flex h-screen w-screen overflow-hidden bg-[#0c0e12] text-zinc-100">
      <Sidebar
        workspaces={allWorkspaces}
        activeSampleId={activeSampleId}
        activeRunId={activeRunId}
        isLiveBackend={isLiveBackend}
        chatMessages={messages}
        kbCount={knowledgeBases.length}
        agentCount={agents.length}
        isMobileOpen={isMobileSidebarOpen}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onSelectSample={handleSelectSample}
        onSelectRun={setActiveRunId}
        onNewChat={() =>
          setMessages(buildInitialMessages({ ...workspace, chatHistory: [] }))
        }
        onCreateProject={async (name) => {
          const created = await createProject({ name });
          if (created) {
            setProjects((prev) => [created, ...prev]);
            setActiveSampleId(created.id);
            setWorkspace(created);
            setDagNodes(created.dagNodes || []);
            setMessages(buildInitialMessages(created));
          }
        }}
        onOpenProjectSettings={(ws) => setSettingsWorkspace(ws)}
        onOpenKnowledgeBases={() => setIsKbModalOpen(true)}
        onOpenVerticalAgents={() => setIsAgentsModalOpen(true)}
      />
      <ChatCenter
        workspace={workspace}
        messages={messages}
        dagNodes={dagNodes}
        agents={agents}
        selectedAgentId={selectedAgentId}
        onSelectAgent={setSelectedAgentId}
        isStreaming={isStreaming}
        isSimulatingCrash={isSimulatingCrash}
        isRunningGoal={isRunningGoal}
        isInspectorOpen={isInspectorOpen}
        onOpenMobileSidebar={() => setIsMobileSidebarOpen(true)}
        onOpenProjectSettings={() => setSettingsWorkspace(workspace)}
        onToggleInspector={() => setIsInspectorOpen((v) => !v)}
        onSendMessage={handleSendMessage}
        onSimulateCrashResume={handleSimulateCrashResume}
        onRunTrack1Goal={handleRunTrack1Goal}
        onFilesUploaded={handleFilesUploaded}
      />
      <InspectorDrawer
        workspace={workspace}
        isOpen={isInspectorOpen}
        onClose={() => setIsInspectorOpen(false)}
      />

      <ProjectSettingsModal
        isOpen={Boolean(settingsWorkspace)}
        workspace={settingsWorkspace}
        knowledgeBases={knowledgeBases}
        agents={agents}
        onClose={() => setSettingsWorkspace(null)}
        onSave={async (wsId, payload) => {
          const updated = await updateProject(wsId, payload);
          if (updated) {
            setProjects((prev) =>
              prev.map((p) => (p.id === wsId ? updated : p))
            );
            if (workspace.id === wsId) {
              setWorkspace(updated);
              setSelectedAgentId(
                updated.default_agent_id ?? updated.defaultAgentId ?? null
              );
            }
          }
        }}
        onDelete={async (wsId) => {
          const ok = await deleteProject(wsId);
          if (ok) {
            setProjects((prev) => prev.filter((p) => p.id !== wsId));
            if (workspace.id === wsId) {
              void handleSelectSample("dc_mep");
            }
          }
        }}
      />

      <KnowledgeBaseModal
        isOpen={isKbModalOpen}
        knowledgeBases={knowledgeBases}
        onClose={() => setIsKbModalOpen(false)}
        onCreateKb={async (name, description) => {
          const created = await createKnowledgeBase({ name, description });
          if (created) setKnowledgeBases((prev) => [created, ...prev]);
        }}
        onDeleteKb={async (kbId) => {
          const ok = await deleteKnowledgeBase(kbId);
          if (ok) {
            setKnowledgeBases((prev) => prev.filter((k) => k.kb_id !== kbId));
          }
        }}
        onUploadDoc={async (kbId, file) => {
          const updated = await uploadKnowledgeDocument(kbId, file);
          if (updated) {
            setKnowledgeBases((prev) =>
              prev.map((k) => (k.kb_id === kbId ? updated : k))
            );
          }
        }}
        onDeleteDoc={async (kbId, docId) => {
          const updated = await deleteKnowledgeDocument(kbId, docId);
          if (updated) {
            setKnowledgeBases((prev) =>
              prev.map((k) => (k.kb_id === kbId ? updated : k))
            );
          }
        }}
      />

      <VerticalAgentsModal
        isOpen={isAgentsModalOpen}
        agents={agents}
        capabilities={capabilities}
        knowledgeBases={knowledgeBases}
        onClose={() => setIsAgentsModalOpen(false)}
        onCreateAgent={async (payload) => {
          const created = await createAgent(payload);
          if (created) setAgents((prev) => [...prev, created]);
        }}
        onDeleteAgent={async (agentId) => {
          const ok = await deleteAgent(agentId);
          if (ok) {
            setAgents((prev) => prev.filter((a) => a.agent_id !== agentId));
            if (selectedAgentId === agentId) setSelectedAgentId(null);
          }
        }}
      />
    </div>
  );
}
