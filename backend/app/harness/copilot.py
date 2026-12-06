from __future__ import annotations

import asyncio
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

from app.portkey_client import build_portkey_client
from app.schemas import ChatMessage, Citation, Workspace


class OrchestratorChat:
    """Grounded SSE token-streaming Orchestrator powered by Portkey and workspace memory."""

    def __init__(self, portkey_client: Optional[Any] = None) -> None:
        self.client = portkey_client or build_portkey_client()

    def _build_grounding_context(self, workspace: Workspace) -> str:
        lines = [
            f"Workspace: {workspace.name} (id={workspace.workspace_id}, project_type={workspace.project_type})",
            f"Site evidence files: {workspace.site_evidence_files}",
            f"Vendor quote files: {workspace.vendor_quote_files}",
        ]
        if workspace.site_constraints:
            lines.append("Site constraints:")
            for c in workspace.site_constraints[:10]:
                lines.append(f"- [{c.category}/{c.severity}] {c.description}")
        if workspace.vendor_quotes:
            lines.append("Vendor quotes:")
            for q in workspace.vendor_quotes[:10]:
                lines.append(
                    f"- {q.vendor_name} ({q.source_file}): {len(q.line_items)} items, total={q.total_amount} {q.currency}"
                )
        if workspace.audit_report:
            rep = workspace.audit_report
            lines.append(
                f"AuditReport: gate={rep.gate_decision.value}, confidence={rep.confidence_score}, "
                f"summary={rep.summary}, traps={rep.traps_summary}"
            )
            for row in rep.leveled_rows[:12]:
                lines.append(
                    f"  * {row.scope_item}: prices={row.vendor_prices}, traps={[t.value for t in row.traps_detected]}, rec={row.recommended_vendor}"
                )
        return "\n".join(lines)

    def _build_grounded_fallback(
        self, workspace: Workspace, user_message: str, citations: list[Citation]
    ) -> str:
        if workspace.audit_report is None and not workspace.site_constraints:
            return (
                f"**{workspace.name}**\n\n"
                f"- **Site constraints:** {len(workspace.site_constraints)}\n"
                f"- **Vendor quotes:** {len(workspace.vendor_quotes)}\n"
                "- **Status:** No `AuditReport` yet. Run the agent plan to level bids and detect procurement traps."
            )

        lower = user_message.lower()
        rep = workspace.audit_report

        # 1. Unknown vendor / PO check: never fabricate missing evidence
        po_match = re.search(r"\bpo[-\s#]*\d+\b", lower)
        if po_match:
            po_ref = po_match.group(0).upper()
            known_text = " ".join(
                [q.source_file + " " + q.vendor_name for q in workspace.vendor_quotes]
                + workspace.site_evidence_files
            ).lower()
            if po_ref.lower() not in known_text:
                return (
                    f"**Missing Evidence — {workspace.name}**\n\n"
                    f"- No evidence or quote found for `{po_ref}` in the current workspace.\n"
                    f"- Loaded vendor quotes: {', '.join(q.vendor_name for q in workspace.vendor_quotes) or 'none'}."
                )

        if any(k in lower for k in ("award", "approve", "sign off", "winner", "select vendor")):
            if rep is None:
                return f"Workspace **{workspace.name}** has no `AuditReport` yet; cannot advise on award."
            gate = rep.gate_decision.value
            if gate in ("HUMAN_REVIEW", "ESCALATE"):
                traps_str = ", ".join(f"`{k}`: {v}" for k, v in rep.traps_summary.items()) or "none"
                return (
                    f"**Award Hold ({gate}) — {workspace.name}**\n\n"
                    f"- **Gate Decision:** `{gate}` (confidence `{rep.confidence_score}`)\n"
                    f"- **Award Advice:** Do **not** issue an unconditional award. Resolve open traps/clarifications first.\n"
                    f"- **Traps Detected:** {traps_str}\n"
                    f"- **Clarification RFQs:** {len(rep.clarification_rfqs)} pending."
                )

        if any(k in lower for k in ("site", "constraint", "evidence", "photo", "voice", "track 2")):
            items = [
                f"- **[{c.category.upper()} / {c.severity}]** {c.description}"
                for c in workspace.site_constraints[:6]
            ]
            body = "\n".join(items) if items else "- No site constraints extracted yet."
            return (
                f"**Track 2 Site Constraints — {workspace.name}**\n\n"
                f"{body}\n\n"
                f"*Grounded in {len(workspace.site_constraints)} extracted constraint(s).*"
            )

        if any(k in lower for k in ("rank", "flip", "delta", "v1", "v2", "level", "vendor", "price", "bid")):
            quote_lines = [
                f"- **{q.vendor_name}** (`{q.source_file}`): {len(q.line_items)} line item(s), total `{q.total_amount:,.2f} {q.currency}`"
                for q in workspace.vendor_quotes[:6]
            ]
            top_rows = []
            if rep:
                for row in rep.leveled_rows[:6]:
                    traps = ", ".join(t.value for t in row.traps_detected) or "none"
                    top_rows.append(
                        f"- **{row.scope_item}**: prices={row.vendor_prices}, recommended `{row.recommended_vendor or 'N/A'}` (traps: `{traps}`)"
                    )
            gate_note = (
                f"\n\n**Gate:** `{rep.gate_decision.value}` (confidence `{rep.confidence_score}`)"
                if rep
                else ""
            )
            return (
                f"**Bid Leveling, Rank-Flip & Delta Analysis — {workspace.name}**\n\n"
                + ("\n".join(quote_lines) if quote_lines else "- No vendor quotes loaded.")
                + ("\n\n**Key Leveled Items:**\n" + "\n".join(top_rows) if top_rows else "")
                + gate_note
            )

        if rep is None:
            return f"Workspace **{workspace.name}** is ready; run the DAG to generate an AuditReport."

        traps_str = ", ".join(f"`{k}`: {v}" for k, v in rep.traps_summary.items()) or "none"
        cit_refs = ", ".join(
            f"`{c.source_file}:{c.page_or_sheet or c.cell_ref or 'ref'}`"
            for c in citations[:4]
        )
        return (
            f"**Audit Summary — {workspace.name}**\n\n"
            f"- **Gate Decision:** `{rep.gate_decision.value}` (confidence `{rep.confidence_score}`)\n"
            f"- **Scope:** {rep.summary}\n"
            f"- **Traps Detected:** {traps_str}\n"
            f"- **Grounded In:** {cit_refs or 'workspace memory'}"
        )

    async def stream_response(
        self, workspace: Workspace, user_message: str
    ) -> AsyncIterator[dict[str, str]]:
        workspace.chat_history.append(
            ChatMessage(workspace_id=workspace.workspace_id, role="user", content=user_message)
        )

        citations: list[Citation] = []
        for c in workspace.site_constraints:
            citations.extend(c.citations)
        for q in workspace.vendor_quotes:
            citations.extend(q.citations)

        reply = ""
        model_name = os.getenv(
            "PORTKEY_MODEL", "@vertexai-aifoundry-global-001/gemini-4-hydrogen"
        )
        t0 = time.perf_counter()

        if self.client is not None:
            context = self._build_grounding_context(workspace)
            history_msgs = [
                {"role": m.role, "content": m.content}
                for m in workspace.chat_history[-8:-1]
                if m.role in ("user", "assistant")
            ]
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are Auron Orchestrator, a construction procurement & site-intelligence AI agent. "
                        "Answer strictly using the grounded workspace context below. "
                        "Never fabricate vendors, PO numbers, or prices: if evidence is missing, explicitly state that it is missing. "
                        "If gate_decision is HUMAN_REVIEW or ESCALATE, do not recommend unconditional award. "
                        "Use clean Markdown bullet points, cite source files and specific numbers when available, and be concise.\n\n"
                        f"{context}"
                    ),
                },
                *history_msgs,
                {"role": "user", "content": user_message},
            ]
            try:
                resp = await asyncio.to_thread(
                    self.client.chat.completions.create,
                    model=model_name,
                    messages=messages,
                )
                reply = (resp.choices[0].message.content or "").strip()
                latency_ms = int((time.perf_counter() - t0) * 1000)
                workspace.telemetry_logs.insert(
                    0,
                    {
                        "id": f"tel-{int(time.time() * 1000)}",
                        "source": "Portkey",
                        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                        "level": "info",
                        "message": f"Orchestrator completion via Portkey ({model_name})",
                        "latencyMs": latency_ms,
                        "model": model_name,
                    },
                )
            except Exception as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                workspace.telemetry_logs.insert(
                    0,
                    {
                        "id": f"tel-{int(time.time() * 1000)}",
                        "source": "Portkey",
                        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                        "level": "warn",
                        "message": f"Portkey call failed ({type(exc).__name__}); used grounded fallback",
                        "latencyMs": latency_ms,
                        "model": model_name,
                    },
                )
                reply = ""

        if not reply:
            reply = self._build_grounded_fallback(workspace, user_message, citations)

        workspace.chat_history.append(
            ChatMessage(
                workspace_id=workspace.workspace_id,
                role="assistant",
                content=reply,
                citations=citations[:5],
            )
        )

        import json

        for token in re.split(r"(\s+)", reply):
            if token:
                yield {"event": "token", "data": json.dumps({"token": token})}
        yield {"event": "done", "data": "[DONE]"}


# Backwards-compatible alias
CopilotChat = OrchestratorChat
