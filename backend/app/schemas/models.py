from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class NodeStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class GateDecision(str, Enum):
    AUTO_APPROVE = "auto_approve"
    HUMAN_REVIEW = "human_review"
    ESCALATE = "escalate"


class TrapType(str, Enum):
    UNIT_MISMATCH = "unit_mismatch"
    SCOPE_GAP = "scope_gap"
    SITE_ACCESS_CONFLICT = "site_access_conflict"
    LEAD_TIME_VIOLATION = "lead_time_violation"
    HIDDEN_EXCLUSION = "hidden_exclusion"
    MATH_DISCREPANCY = "math_discrepancy"


class Citation(BaseModel):
    citation_id: str = Field(default_factory=lambda: new_id("cit"))
    source_file: str
    source_type: str  # pdf, excel, photo, voice, log
    page_or_sheet: Optional[str] = None
    bbox: Optional[list[float]] = None  # [x0, y0, x1, y1] for PDF coordinates
    cell_ref: Optional[str] = None  # e.g., "B14" for Excel
    timestamp_sec: Optional[float] = None  # for voice/audio
    snippet: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class SiteConstraint(BaseModel):
    constraint_id: str = Field(default_factory=lambda: new_id("sc"))
    category: str  # access, crane, power, schedule, safety, weather
    description: str
    severity: str = "medium"  # low, medium, high, critical
    metric_value: Optional[float] = None
    metric_unit: Optional[str] = None
    citations: list[Citation] = Field(default_factory=list)


class QuoteLineItem(BaseModel):
    item_id: str = Field(default_factory=lambda: new_id("qli"))
    description: str
    quantity: float
    unit: str
    unit_price: float
    total_price: float
    lead_time_days: Optional[int] = None
    exclusions: list[str] = Field(default_factory=list)
    citation: Optional[Citation] = None


class VendorQuote(BaseModel):
    quote_id: str = Field(default_factory=lambda: new_id("vq"))
    vendor_name: str
    source_file: str
    currency: str = "USD"
    subtotal: float = 0.0
    tax: float = 0.0
    total_amount: float = 0.0
    validity_days: Optional[int] = None
    line_items: list[QuoteLineItem] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class LeveledRow(BaseModel):
    row_id: str = Field(default_factory=lambda: new_id("lvl"))
    scope_item: str
    normalized_unit: str
    vendor_prices: dict[str, Optional[float]] = Field(default_factory=dict)
    vendor_normalized_unit_prices: dict[str, Optional[float]] = Field(default_factory=dict)
    traps_detected: list[TrapType] = Field(default_factory=list)
    trap_details: list[str] = Field(default_factory=list)
    recommended_vendor: Optional[str] = None
    citations: list[Citation] = Field(default_factory=list)


class PlanDAGNode(BaseModel):
    node_id: str
    name: str
    worker_type: str  # planner, track2_site, track3_quote, leveler, clarifier, auditor
    depends_on: list[str] = Field(default_factory=list)
    status: NodeStatus = NodeStatus.PENDING
    input_payload: dict[str, Any] = Field(default_factory=dict)
    output_payload: dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class AuditReport(BaseModel):
    report_id: str = Field(default_factory=lambda: new_id("rep"))
    workspace_id: str
    created_at: datetime = Field(default_factory=utc_now)
    summary: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    gate_decision: GateDecision
    gate_reasons: list[str] = Field(default_factory=list)
    site_constraints: list[SiteConstraint] = Field(default_factory=list)
    vendor_quotes: list[VendorQuote] = Field(default_factory=list)
    leveled_rows: list[LeveledRow] = Field(default_factory=list)
    traps_summary: dict[str, int] = Field(default_factory=dict)
    clarification_rfqs: list[dict[str, Any]] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    prompt_k: float = 0.0
    completion_k: float = 0.0
    total_k: float = 0.0
    estimated: bool = False
    cost_usd: Optional[float] = None
    model: Optional[str] = None


class ChatMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: new_id("msg"))
    workspace_id: str
    role: str  # user, assistant, system
    content: str
    citations: list[Citation] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    usage: Optional[TokenUsage] = None
    agent_id: Optional[str] = None
    agent_name: Optional[str] = None
    thread_id: Optional[str] = None


class ChatThread(BaseModel):
    thread_id: str = Field(default_factory=lambda: new_id("thr"))
    title: str = "New Thread"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    messages: list[ChatMessage] = Field(default_factory=list)


class KnowledgeChunk(BaseModel):
    chunk_id: str = Field(default_factory=lambda: new_id("chk"))
    doc_id: str
    kb_id: str
    source_file: str
    chunk_index: int = 0
    content: str
    embedding: Optional[list[float]] = None


class KnowledgeDocument(BaseModel):
    doc_id: str = Field(default_factory=lambda: new_id("doc"))
    filename: str
    content_type: str = "text/plain"
    char_count: int = 0
    chunk_count: int = 0
    uploaded_at: datetime = Field(default_factory=utc_now)


class KnowledgeBase(BaseModel):
    kb_id: str = Field(default_factory=lambda: new_id("kb"))
    name: str
    description: str = ""
    documents: list[KnowledgeDocument] = Field(default_factory=list)
    chunks: list[KnowledgeChunk] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AgentCapability(str, Enum):
    BID_LEVELER = "bid_leveler"
    TRAP_AUDITOR = "trap_auditor"
    OPENSANDBOX_VERIFY = "opensandbox_verify"
    PDF_REPORT = "pdf_report"
    KB_SEARCH = "kb_search"
    DAG_PLANNER = "dag_planner"
    MCP_TOOLS = "mcp_tools"


class VerticalAgent(BaseModel):
    agent_id: str = Field(default_factory=lambda: new_id("agt"))
    name: str
    slug: str
    vertical: str = "general"
    description: str = ""
    system_prompt: str = ""
    model: Optional[str] = None
    capabilities: list[AgentCapability] = Field(default_factory=list)
    knowledge_base_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Workspace(BaseModel):
    workspace_id: str = Field(default_factory=lambda: new_id("ws"))
    sample_id: Optional[str] = None
    name: str
    project_type: str = "commercial_construction"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    site_evidence_files: list[str] = Field(default_factory=list)
    vendor_quote_files: list[str] = Field(default_factory=list)
    dag_nodes: dict[str, PlanDAGNode] = Field(default_factory=dict)
    site_constraints: list[SiteConstraint] = Field(default_factory=list)
    vendor_quotes: list[VendorQuote] = Field(default_factory=list)
    audit_report: Optional[AuditReport] = None
    chat_history: list[ChatMessage] = Field(default_factory=list)
    telemetry_logs: list[dict[str, Any]] = Field(default_factory=list)
    instructions: str = ""
    knowledge_base_ids: list[str] = Field(default_factory=list)
    default_agent_id: Optional[str] = None
    threads: list[ChatThread] = Field(default_factory=list)
    active_thread_id: Optional[str] = None
    is_sample: bool = False

