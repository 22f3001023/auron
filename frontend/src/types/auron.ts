export type SampleId = "dc_mep" | "civil_structural" | "mixed_gc";

export type AuditStatus =
  | "VERIFIED"
  | "NORMALIZED"
  | "WARNING"
  | "NEEDS_HUMAN_REVIEW";

export type DagNodeKind = "decompose" | "branch" | "chain" | "merge";

export type DagNodeState =
  | "pending"
  | "running"
  | "completed"
  | "crashed"
  | "resumed";

export interface PlanDagNode {
  id: string;
  label: string;
  kind: DagNodeKind;
  state: DagNodeState;
  detail: string;
  checkpointId?: string;
  durationMs?: number;
}

export interface BidMatrixRow {
  id: string;
  boqCode: string;
  description: string;
  boqQty: string;
  vendorName: string;
  rawUnitRate: string;
  rawTotal: number;
  landedTotal: number;
  rawRank: number;
  landedRank: number;
  v1Total?: number;
  v2Delta?: number;
  status: AuditStatus;
  reason: string;
}

export interface ProvenanceCitation {
  id: string;
  vendor: string;
  file: string;
  location: string;
  rowRef: string;
  verbatimSnippet: string;
  status: AuditStatus;
}

export interface SiteEvidenceItem {
  id: string;
  type: "photo" | "audio" | "field_log";
  filename: string;
  timestamp: string;
  summary: string;
  extractedConstraint: string;
  impactedBoqItems: string[];
}

export interface TelemetryLog {
  id: string;
  source: "OpenSandbox" | "Portkey" | "AuronCore";
  timestamp: string;
  level: "info" | "warn" | "error";
  message: string;
  latencyMs?: number;
  costUsd?: number;
  model?: string;
}

export interface MultiDayRun {
  id: string;
  dayLabel: string;
  title: string;
  revision: "v1" | "v2";
  timestamp: string;
  status: "completed" | "active" | "checkpointed";
}

export interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  prompt_k: number;
  completion_k: number;
  total_k: number;
  estimated?: boolean;
  cost_usd?: number | null;
  model?: string | null;
}

export interface KnowledgeDocument {
  doc_id: string;
  filename: string;
  content_type?: string;
  size_bytes: number;
  chunk_count: number;
  uploaded_at: string;
}

export interface KnowledgeBase {
  kb_id: string;
  name: string;
  description: string;
  documents: KnowledgeDocument[];
  created_at: string;
  updated_at: string;
}

export interface AgentCapabilityMeta {
  id: string;
  label: string;
  track: string;
  description: string;
}

export interface VerticalAgent {
  agent_id: string;
  name: string;
  slug: string;
  vertical: string;
  description: string;
  system_prompt: string;
  model?: string | null;
  capabilities: string[];
  knowledge_base_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface ChatThread {
  thread_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface Workspace {
  id: string;
  sampleId: SampleId | string;
  name: string;
  subtitle: string;
  instructions?: string;
  knowledgeBaseIds?: string[];
  knowledge_base_ids?: string[];
  defaultAgentId?: string | null;
  default_agent_id?: string | null;
  threads?: ChatThread[];
  active_thread_id?: string | null;
  is_sample?: boolean;
  runs: MultiDayRun[];
  dagNodes: PlanDagNode[];
  bidMatrix: BidMatrixRow[];
  citations: ProvenanceCitation[];
  siteEvidence: SiteEvidenceItem[];
  telemetry: TelemetryLog[];
  chatHistory?: {
    id: string;
    role: "user" | "assistant";
    content: string;
    timestamp: string;
    usage?: TokenUsage | null;
    agent_id?: string | null;
    agent_name?: string | null;
    thread_id?: string | null;
  }[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  isStreaming?: boolean;
  showDagCard?: boolean;
  showUploadCard?: boolean;
  usage?: TokenUsage | null;
  agentId?: string | null;
  agentName?: string | null;
  threadId?: string | null;
}
