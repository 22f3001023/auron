import { SAMPLE_WORKSPACES } from "@/data/mockData";
import {
  AgentCapabilityMeta,
  ChatThread,
  KnowledgeBase,
  SampleId,
  TokenUsage,
  VerticalAgent,
  Workspace,
} from "@/types/auron";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export async function fetchWorkspaceWithFallback(
  sampleId: SampleId
): Promise<{ workspace: Workspace; isLiveBackend: boolean }> {
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);
    const res = await fetch(`${API_BASE}/workspaces/${sampleId}`, {
      signal: controller.signal,
    });
    clearTimeout(timeout);
    if (res.ok) {
      const data = await res.json();
      return { workspace: data, isLiveBackend: true };
    }
  } catch {
    // Graceful fallback to demo/mock data
  }
  return { workspace: SAMPLE_WORKSPACES[sampleId], isLiveBackend: false };
}

export async function uploadWorkspaceFiles(
  sampleId: string,
  files: File[]
): Promise<Workspace | null> {
  try {
    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }
    const res = await fetch(`${API_BASE}/workspaces/${sampleId}/upload`, {
      method: "POST",
      body: formData,
    });
    if (res.ok) {
      return await res.json();
    }
  } catch {
    // Ignore and let caller handle fallback
  }
  return null;
}

export function getReportPdfUrl(sampleId: string): string {
  return `${API_BASE}/workspaces/${sampleId}/report.pdf`;
}

export async function runPlainEnglishGoal(
  sampleId: string,
  goal: string
): Promise<Workspace | null> {
  try {
    const res = await fetch(`${API_BASE}/workspaces/${sampleId}/plan-goal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ goal }),
    });
    if (res.ok) {
      return await res.json();
    }
  } catch {
    // Ignore and let caller handle fallback
  }
  return null;
}

export async function resumeWorkspacePlan(
  sampleId: string
): Promise<Workspace | null> {
  try {
    const res = await fetch(`${API_BASE}/workspaces/${sampleId}/resume`, {
      method: "POST",
    });
    if (res.ok) {
      return await res.json();
    }
  } catch {
    // Ignore and let caller handle fallback
  }
  return null;
}

export async function streamOrchestratorResponse(
  prompt: string,
  workspace: Workspace,
  onToken: (token: string) => void,
  onDone: () => void,
  options?: {
    agentId?: string | null;
    threadId?: string | null;
    onUsage?: (usage: TokenUsage) => void;
  }
): Promise<void> {
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 15000);
    const res = await fetch(`${API_BASE}/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        workspace_id: workspace.id,
        sample_id: workspace.sampleId,
        prompt,
        agent_id: options?.agentId ?? undefined,
        thread_id: options?.threadId ?? undefined,
      }),
      signal: controller.signal,
    });
    clearTimeout(timeout);

    if (res.ok && res.body) {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let currentEvent = "message";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        for (const line of chunk.split("\n")) {
          if (line.startsWith("event: ")) {
            currentEvent = line.slice(7).trim();
            continue;
          }
          if (line === "") {
            currentEvent = "message";
            continue;
          }
          if (line.startsWith("data: ")) {
            const payload = line.slice(6);
            if (payload === "[DONE]") {
              onDone();
              return;
            }
            if (currentEvent === "usage") {
              try {
                const usageData = JSON.parse(payload) as TokenUsage;
                options?.onUsage?.(usageData);
              } catch {
                // Ignore malformed usage frame
              }
              continue;
            }
            try {
              const parsed = JSON.parse(payload);
              if (parsed && typeof parsed.token === "string") {
                onToken(parsed.token);
                continue;
              }
            } catch {
              // Plain text fallback
            }
            onToken(payload);
          }
        }
      }
      onDone();
      return;
    }
  } catch {
    // Fallback to simulated token-by-token SSE streaming
  }

  const lower = prompt.toLowerCase();
  let reply = "";

  if (lower.includes("rank") || lower.includes("flip") || lower.includes("level")) {
    reply = `**Landed Cost Rank Flip Detected (${workspace.name})**\n\n- **Vendor A** appears #1 on raw subtotal (₹34.08L), but after normalizing **MT → kg**, adding **18% GST**, and **4.5% Ex-Works freight**, landed cost rises to **₹42.02L** (Rank #2).\n- **Vendor B** is **FOR Site** inclusive of GST & installation at **₹40.32L** (Rank #1).\n- **Action Required:** \`MEP-04\` is flagged \`NEEDS_HUMAN_REVIEW\` due to an arithmetic mismatch (10 × 45,000 = 450,000 ≠ 425,000) and IP54 vs. IP65 site photo constraint.`;
  } else if (lower.includes("crash") || lower.includes("resume") || lower.includes("dag")) {
    reply = `**Crash-Recoverable Plan DAG**\n\nAll 4 DAG stages (\`decompose\` → \`branch\` → \`chain\` → \`merge\`) are checkpointed in PostgreSQL. You can click **"Simulate Crash & Resume"** on the Plan DAG card above to test idempotent recovery from \`ckpt_02b\` without re-running completed nodes.`;
  } else if (lower.includes("site") || lower.includes("evidence") || lower.includes("photo")) {
    reply = `**Track 2 Multimodal Site Evidence**\n\n- \`site_photo.png\`: Monsoon water ingress on east-wing pad → enforces **IP65** on \`MEP-04\`.\n- \`site_voice_memo.wav\`: 18m crane boom clearance at Gate 3 → flags \`MEP-09\` rigging exclusion.\n\nOpen the **Track 2 Site Evidence** tab in the right Inspector Drawer for full details.`;
  } else {
    reply = `Analyzed **${workspace.name}** (${workspace.subtitle}).\n\nI have leveled the BOQ against all vendor revisions, cross-checked Track 2 site constraints, and logged provenance citations. Inspect the **Leveled Bid Matrix** and **Provenance Citations** in the right drawer, or ask me about rank flips, v1→v2 deltas, or crash recovery.`;
  }

  const tokens = reply.split(/(\s+)/);
  for (const token of tokens) {
    await new Promise((r) => setTimeout(r, 18));
    onToken(token);
  }
  const promptTokens = Math.max(1, Math.floor(prompt.length / 4));
  const completionTokens = Math.max(1, Math.floor(reply.length / 4));
  const totalTokens = promptTokens + completionTokens;
  options?.onUsage?.({
    prompt_tokens: promptTokens,
    completion_tokens: completionTokens,
    total_tokens: totalTokens,
    prompt_k: Number((promptTokens / 1000).toFixed(2)),
    completion_k: Number((completionTokens / 1000).toFixed(2)),
    total_k: Number((totalTokens / 1000).toFixed(2)),
    estimated: true,
    model: "offline-fallback",
  });
  onDone();
}

// ---------------------------------------------------------------------------
// Projects API (Track 1 & 3)
// ---------------------------------------------------------------------------

export async function listProjects(): Promise<Workspace[]> {
  try {
    const res = await fetch(`${API_BASE}/projects`);
    if (res.ok) return await res.json();
  } catch {
    // Fallback to empty
  }
  return [];
}

export async function createProject(payload: {
  name: string;
  subtitle?: string;
  instructions?: string;
  knowledge_base_ids?: string[];
  default_agent_id?: string | null;
}): Promise<Workspace | null> {
  try {
    const res = await fetch(`${API_BASE}/projects`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

export async function updateProject(
  workspaceId: string,
  payload: {
    name?: string;
    subtitle?: string;
    instructions?: string;
    knowledge_base_ids?: string[];
    default_agent_id?: string | null;
  }
): Promise<Workspace | null> {
  try {
    const res = await fetch(`${API_BASE}/projects/${workspaceId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

export async function deleteProject(workspaceId: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/projects/${workspaceId}`, {
      method: "DELETE",
    });
    return res.ok;
  } catch {
    return false;
  }
}

export async function createProjectThread(
  workspaceId: string,
  title = "New Thread"
): Promise<ChatThread | null> {
  try {
    const res = await fetch(`${API_BASE}/projects/${workspaceId}/threads`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title }),
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

// ---------------------------------------------------------------------------
// Knowledge Bases API
// ---------------------------------------------------------------------------

export async function listKnowledgeBases(): Promise<KnowledgeBase[]> {
  try {
    const res = await fetch(`${API_BASE}/knowledge-bases`);
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return [];
}

export async function createKnowledgeBase(payload: {
  name: string;
  description?: string;
}): Promise<KnowledgeBase | null> {
  try {
    const res = await fetch(`${API_BASE}/knowledge-bases`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

export async function deleteKnowledgeBase(kbId: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/knowledge-bases/${kbId}`, {
      method: "DELETE",
    });
    return res.ok;
  } catch {
    return false;
  }
}

export async function uploadKnowledgeDocument(
  kbId: string,
  file: File
): Promise<KnowledgeBase | null> {
  try {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(`${API_BASE}/knowledge-bases/${kbId}/documents`, {
      method: "POST",
      body: formData,
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

export async function deleteKnowledgeDocument(
  kbId: string,
  docId: string
): Promise<KnowledgeBase | null> {
  try {
    const res = await fetch(
      `${API_BASE}/knowledge-bases/${kbId}/documents/${docId}`,
      { method: "DELETE" }
    );
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

// ---------------------------------------------------------------------------
// Vertical Agents & Capabilities API
// ---------------------------------------------------------------------------

export async function listCapabilities(): Promise<AgentCapabilityMeta[]> {
  try {
    const res = await fetch(`${API_BASE}/capabilities`);
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return [];
}

export async function listAgents(): Promise<VerticalAgent[]> {
  try {
    const res = await fetch(`${API_BASE}/agents`);
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return [];
}

export async function createAgent(payload: {
  name: string;
  slug?: string;
  vertical?: string;
  description?: string;
  system_prompt?: string;
  model?: string | null;
  capabilities?: string[];
  knowledge_base_ids?: string[];
}): Promise<VerticalAgent | null> {
  try {
    const res = await fetch(`${API_BASE}/agents`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

export async function updateAgent(
  agentId: string,
  payload: Partial<{
    name: string;
    slug: string;
    vertical: string;
    description: string;
    system_prompt: string;
    model: string | null;
    capabilities: string[];
    knowledge_base_ids: string[];
  }>
): Promise<VerticalAgent | null> {
  try {
    const res = await fetch(`${API_BASE}/agents/${agentId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) return await res.json();
  } catch {
    // Ignore
  }
  return null;
}

export async function deleteAgent(agentId: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/agents/${agentId}`, {
      method: "DELETE",
    });
    return res.ok;
  } catch {
    return false;
  }
}
