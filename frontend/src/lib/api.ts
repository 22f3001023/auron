import { SAMPLE_WORKSPACES } from "@/data/mockData";
import { SampleId, Workspace } from "@/types/auron";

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
  sampleId: SampleId,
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

export function getReportPdfUrl(sampleId: SampleId): string {
  return `${API_BASE}/workspaces/${sampleId}/report.pdf`;
}

export async function runPlainEnglishGoal(
  sampleId: SampleId,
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
  sampleId: SampleId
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
  onDone: () => void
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
      }),
      signal: controller.signal,
    });
    clearTimeout(timeout);

    if (res.ok && res.body) {
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        for (const line of chunk.split("\n")) {
          if (line.startsWith("data: ")) {
            const payload = line.slice(6);
            if (payload === "[DONE]") {
              onDone();
              return;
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
  onDone();
}
