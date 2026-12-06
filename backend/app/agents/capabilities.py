from __future__ import annotations

from typing import Any

from app.knowledge.retriever import retrieve_chunks
from app.knowledge.store import KnowledgeBaseStore
from app.schemas import AgentCapability, Citation, VerticalAgent, Workspace

CAPABILITY_CATALOG: list[dict[str, str]] = [
    {
        "id": AgentCapability.BID_LEVELER.value,
        "label": "Bid Leveler",
        "track": "Track 3",
        "description": "Normalize vendor quote units, quantities, and pricing across leveled scope rows.",
    },
    {
        "id": AgentCapability.TRAP_AUDITOR.value,
        "label": "Trap Auditor",
        "track": "Track 3",
        "description": "Detect unit mismatches, hidden exclusions, math discrepancies, and site access conflicts.",
    },
    {
        "id": AgentCapability.OPENSANDBOX_VERIFY.value,
        "label": "OpenSandbox Verify",
        "track": "Track 3",
        "description": "Run deterministic Python verification over quote math and constraint thresholds.",
    },
    {
        "id": AgentCapability.PDF_REPORT.value,
        "label": "PDF Report",
        "track": "Track 3",
        "description": "Summarize audit findings and reference the generated PDF report endpoint.",
    },
    {
        "id": AgentCapability.KB_SEARCH.value,
        "label": "Knowledge Base Search",
        "track": "Track 1",
        "description": "Retrieve relevant chunks from Knowledge Bases attached to the agent or project.",
    },
    {
        "id": AgentCapability.DAG_PLANNER.value,
        "label": "Plan DAG Orchestrator",
        "track": "Track 1",
        "description": "Inspect and summarize durable Plan DAG nodes, dependencies, and execution status.",
    },
    {
        "id": AgentCapability.MCP_TOOLS.value,
        "label": "MCP Tools",
        "track": "Track 1",
        "description": "Expose Amber MCP server tool capabilities for external workspace actions.",
    },
]


async def execute_mapped_capabilities(
    agent: VerticalAgent,
    workspace: Workspace,
    user_message: str,
    kb_store: KnowledgeBaseStore | None = None,
) -> tuple[str, list[Citation]]:
    """Execute only the capabilities mapped onto `agent.capabilities`.
    If `agent.capabilities` is empty, returns ("", []) so the agent runs as a pure chat persona.
    """
    if not agent.capabilities:
        return "", []

    sections: list[str] = []
    citations: list[Citation] = []
    caps = set(agent.capabilities)

    if AgentCapability.KB_SEARCH in caps and kb_store is not None:
        kb_ids = list(dict.fromkeys([*agent.knowledge_base_ids, *workspace.knowledge_base_ids]))
        chunks = await retrieve_chunks(user_message, kb_ids, kb_store, top_k=5)
        if chunks:
            lines = ["[Capability: kb_search]"]
            for c in chunks:
                lines.append(f"- ({c.source_file}#{c.chunk_index}): {c.content}")
                citations.append(
                    Citation(
                        source_file=c.source_file,
                        source_type="kb",
                        snippet=c.content[:220],
                        confidence=0.9,
                    )
                )
            sections.append("\n".join(lines))

    if AgentCapability.BID_LEVELER in caps:
        if workspace.audit_report and workspace.audit_report.leveled_rows:
            rows = workspace.audit_report.leveled_rows[:8]
            lines = [f"[Capability: bid_leveler] {len(workspace.audit_report.leveled_rows)} leveled rows:"]
            for r in rows:
                lines.append(
                    f"- {r.scope_item} ({r.normalized_unit}): prices={r.vendor_prices}, rec={r.recommended_vendor or 'TBD'}"
                )
            sections.append("\n".join(lines))
        elif workspace.vendor_quotes:
            lines = [f"[Capability: bid_leveler] {len(workspace.vendor_quotes)} vendor quotes loaded:"]
            for q in workspace.vendor_quotes:
                lines.append(f"- {q.vendor_name}: {q.currency} {q.total_amount:,.2f} ({len(q.line_items)} items)")
            sections.append("\n".join(lines))
        else:
            sections.append("[Capability: bid_leveler] No vendor quotes loaded in this project yet.")

    if AgentCapability.TRAP_AUDITOR in caps:
        if workspace.audit_report:
            rep = workspace.audit_report
            lines = [
                f"[Capability: trap_auditor] Gate={rep.gate_decision.value}, Confidence={rep.confidence_score:.2f}",
                f"Traps summary: {rep.traps_summary}",
            ]
            for r in rep.leveled_rows:
                if r.traps_detected:
                    lines.append(f"- {r.scope_item}: {[t.value for t in r.traps_detected]} -> {r.trap_details}")
            sections.append("\n".join(lines))
        else:
            sections.append("[Capability: trap_auditor] No audit report generated yet.")

    if AgentCapability.OPENSANDBOX_VERIFY in caps:
        quote_count = len(workspace.vendor_quotes)
        constraint_count = len(workspace.site_constraints)
        sections.append(
            f"[Capability: opensandbox_verify] Deterministic check ready: {quote_count} quotes, {constraint_count} site constraints."
        )

    if AgentCapability.PDF_REPORT in caps:
        sections.append(
            f"[Capability: pdf_report] Report endpoint: /workspaces/{workspace.workspace_id}/report.pdf"
        )

    if AgentCapability.DAG_PLANNER in caps:
        if workspace.dag_nodes:
            lines = [f"[Capability: dag_planner] {len(workspace.dag_nodes)} DAG nodes:"]
            for node in workspace.dag_nodes.values():
                lines.append(f"- {node.node_id} ({node.name}): {node.status.value}")
            sections.append("\n".join(lines))
        else:
            sections.append("[Capability: dag_planner] No Plan DAG nodes initialized for this project.")

    if AgentCapability.MCP_TOOLS in caps:
        sections.append(
            "[Capability: mcp_tools] Amber MCP tools available: list_workspaces, run_audit, query_knowledge_base."
        )

    return "\n\n".join(sections), citations
