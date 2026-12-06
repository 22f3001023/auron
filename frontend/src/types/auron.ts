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

export interface Workspace {
  id: string;
  sampleId: SampleId;
  name: string;
  subtitle: string;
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
}
